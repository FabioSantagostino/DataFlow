import csv
import io
import os
import re
import tempfile
from datetime import date, time, timedelta
from decimal import Decimal
from itertools import chain
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile
import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from .core import convert_value

# XML 1.0 Char production, including the supplementary planes.
_INVALID_XML = re.compile(r'[^\x09\x0A\x0D\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]')

def sheets(path):
    with pd.ExcelFile(path, engine='openpyxl') as book:
        return book.sheet_names

def _possible_formulas(row):
    return (c.coordinate for c in row if c.value is None
            and c.data_type != 'inlineStr' and hasattr(c, 'coordinate'))

def _check_formula_cache(path, title, blanks):
    # data_only=True cannot distinguish a formula without a cached value from
    # a formatted blank. Check the formula view only for ambiguous cells.
    book = load_workbook(path, read_only=True, data_only=False)
    try:
        ws = book[title]
        ws.reset_dimensions()
        for row in ws:
            for cell in row:
                if cell.data_type == 'f' and cell.coordinate in blanks:
                    raise ValueError(f'{cell.coordinate} has no cached formula result. Recalculate and save the workbook before importing.')
    finally:
        book.close()

def _load_excel(path, sheet):
    # Read cells directly. The pandas parser can merge booleans with numbers
    # and removes trailing empty records even with dtype=object.
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        ws = book.worksheets[sheet] if isinstance(sheet, int) else book[sheet]
        ws.reset_dimensions()
        rows = ws.iter_rows()
        header = next(rows, ())
        blanks = set(_possible_formulas(header))
        if blanks:
            _check_formula_cache(path, ws.title, blanks)
            blanks.clear()
        headers = [c.value for c in header]
        while headers and headers[-1] is None:
            headers.pop()
        if (not headers or any(h is None or not str(h).strip() for h in headers)
                or len(set(headers)) != len(headers)):
            raise ValueError('Missing or duplicate Excel headers')
        data = []
        width = len(headers)
        for index, row in enumerate(rows):
            blanks.update(_possible_formulas(row))
            if any(c.value is not None for c in row[width:]):
                raise ValueError('Missing Excel header above a data column')
            # An explicitly written empty string marks a real blank record.
            # Ignore trailing rows containing only formatting.
            if not any(c.value is not None or c.data_type == 'inlineStr' for c in row):
                continue
            while len(data) < index:
                data.append([''] * width)
            values = ['' if c.value is None else c.value for c in row[:width]]
            data.append(values + [''] * (width - len(values)))
        if blanks:
            _check_formula_cache(path, ws.title, blanks)
        return pd.DataFrame(data, columns=headers, dtype=object)
    finally:
        book.close()

def _csv_error(exc):
    if 'field larger than field limit' in str(exc):
        return ValueError(f'CSV fields including headers are limited to {csv.field_size_limit():,} characters. Shorten the field.')
    return ValueError(f'Invalid CSV: {exc}')

def _valid_quotes(record, sep):
    field = f'(?:[^{sep}"\r\n]*|"(?:""|[^"])*")'
    return re.fullmatch(f'{field}(?:[{sep}]{field})*', record.rstrip('\r\n'))

def _csv_rows(content):
    # A ragged file can defeat Sniffer or make it choose punctuation in
    # the data. Only consider separators that split the logical header.
    candidates = []
    errors = []
    for sep in ',;\t|':
        stream = io.StringIO(content, newline='')
        try:
            header = next(csv.reader(stream, delimiter=sep, strict=True), [])
        except csv.Error as exc:
            errors.append(exc)
            continue
        if len(header) > 1:
            candidates.append((sep, stream.tell()))
    if errors:
        # A rival reader can treat a broken quoted field as bare text. Only
        # accept alternatives whose header quotes are themselves well formed.
        candidates = [(sep, end) for sep, end in candidates if _valid_quotes(content[:end], sep)]
        if not candidates:
            raise _csv_error(errors[0]) from errors[0]
    valid = None
    body_error = None
    for sep, _ in candidates or [(',', 0)]:
        try:
            rows = list(csv.reader(io.StringIO(content, newline=''), delimiter=sep, strict=True))
        except csv.Error as exc:
            if len(candidates) <= 1:
                raise _csv_error(exc) from exc
            body_error = exc
            continue
        if any(len(r) != len(rows[0]) for r in rows[1:] if r):
            continue
        if valid is not None:
            raise ValueError('Ambiguous CSV delimiter. Quote punctuation in column names or values.')
        valid = rows
        selected = sep
    if valid is None:
        raise ValueError('Inconsistent CSV row width')
    if body_error:
        # A competing parser failed. Check the surviving interpretation for
        # bare quotes, using logical records so quoted line breaks stay valid.
        stream = io.StringIO(content, newline='')
        start = 0
        for _ in csv.reader(stream, delimiter=selected, strict=True):
            end = stream.tell()
            if not _valid_quotes(content[start:end], selected):
                raise ValueError('Invalid CSV quoting. Check delimiters and escape embedded quotes.') from body_error
            start = end
    return valid

def load(path, sheet=0):
    path=Path(path)
    if path.suffix.lower()=='.xlsx':
        return _load_excel(path, sheet)
    if path.suffix.lower()!='.csv': raise ValueError('Unsupported file format')
    raw=path.read_bytes()
    for encoding in (('utf-16',) if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else ('utf-8-sig','cp1252','latin1')):
        try: content=raw.decode(encoding); break
        except UnicodeError: continue
    else: raise ValueError('Unknown encoding')
    rows = _csv_rows(content)
    if not rows or not rows[0] or len(set(rows[0]))!=len(rows[0]) or any(not x.strip() for x in rows[0]): raise ValueError('Missing or duplicate headers')
    return pd.DataFrame([r or ['']*len(rows[0]) for r in rows[1:]],columns=rows[0])

def _write_csv(df, tmp):
    df.to_csv(tmp, index=False, encoding='utf-8-sig', quoting=csv.QUOTE_ALL)
    # Check the serialized fields using the same bounded parser as import.
    with open(tmp, encoding='utf-8-sig', newline='') as stream:
        try:
            reader = csv.reader(stream, strict=True)
            headers = next(reader, [])
            if len(set(headers)) != len(headers):
                raise ValueError('Duplicate CSV headers after conversion to text. Rename the conflicting columns.')
            for _ in reader:
                pass
        except csv.Error as exc:
            raise _csv_error(exc) from exc

def _excel_value(value, coordinate):
    if value is None or value is pd.NA or value is pd.NaT:
        return ''
    if isinstance(value, (str, date, time, timedelta)):
        return value
    if pd.api.types.is_bool(value):
        return bool(value)
    if pd.api.types.is_integer(value) or pd.api.types.is_float(value) or isinstance(value, Decimal):
        try:
            if pd.api.types.is_integer(value):
                return convert_value(int(value), 'Integer')
            if isinstance(value, Decimal):
                if value.is_nan():
                    return ''
            else:
                # Check the full binary value, not NumPy's shortened display.
                if pd.isna(value):
                    return ''
                expanded = float(value)
                if expanded != value or Decimal(str(expanded)) != Decimal(str(value)):
                    raise ValueError('Lossy floating-point conversion')
                value = expanded
            number = convert_value(value, 'Decimal')
            # XLSX can read integral decimals back as integers. Enforce both
            # limits on the first write, before the stored type can change.
            return convert_value(number, 'Integer') if number.is_integer() else number
        except (ValueError, OverflowError) as exc:
            raise ValueError(f'{coordinate} cannot be stored safely as an XLSX number. Convert to Text or use CSV.') from exc
    raise ValueError(f'{coordinate} has unsupported XLSX type {type(value).__name__}. Convert it to Text first.')

def _save_excel(wb, tmp, carriage_returns):
    if not carriage_returns:
        wb.save(tmp)
        return
    # XML normalizes literal CR and CRLF. On Windows et_xmlfile may also
    # translate LF to CRLF. Restore the original text at the affected cells
    # and emit carriage returns as XML character references.
    with tempfile.TemporaryFile() as staging:
        wb.save(staging)
        with ZipFile(staging) as source, ZipFile(tmp, 'w') as dest:
            for entry in source.infolist():
                xml = source.read(entry)
                if entry.filename == 'xl/worksheets/sheet1.xml':
                    root = ElementTree.fromstring(xml)
                    for cell in root.iterfind('.//{*}c'):
                        coord = cell.get('r')
                        if coord in carriage_returns:
                            text = cell.find('{*}is/{*}t')
                            if text is not None:
                                text.text = carriage_returns.pop(coord)
                    xml = ElementTree.tostring(root, encoding='utf-8').replace(b'\r', b'&#13;')
                dest.writestr(entry, xml)
    if carriage_returns:
        raise ValueError('Could not preserve XLSX line breaks. Use CSV instead.')

def _write_excel(df, tmp):
    if len(df) > 1048575 or len(df.columns) > 16384:
        raise ValueError('XLSX allows 1,048,575 data rows plus headers and 16,384 columns. Use CSV.')
    wb = Workbook()
    try:
        ws = wb.active
        ws.title = 'Sheet1'
        carriage_returns = {}
        rows = chain([df.columns], df.itertuples(index=False, name=None))
        for i, row in enumerate(rows, 1):
            for j, value in enumerate(row, 1):
                cell = ws.cell(i, j)
                value = _excel_value(value, cell.coordinate)
                if isinstance(value, str):
                    invalid = _INVALID_XML.search(value)
                    if invalid:
                        code = ord(invalid.group())
                        kind = 'control character' if code < 32 else 'character'
                        raise ValueError(f'{cell.coordinate} contains XML-invalid {kind} U+{code:04X}. '
                                         'Correct the source text before exporting to XLSX.')
                    if len(value) > 32767:
                        raise ValueError(f'{cell.coordinate} exceeds the XLSX limit of 32,767 characters. Shorten the text or use CSV.')
                    if '\r' in value:
                        carriage_returns[cell.coordinate] = value
                cell.value = value
                # Preserve text beginning with '=' as literal text, not formulas.
                # This also prevents Excel error strings from becoming error cells.
                if isinstance(value, str):
                    cell.data_type = 's'
        ws.freeze_panes='A2'
        ws.auto_filter.ref=ws.dimensions
        for cell in ws[1]:
            cell.fill=PatternFill('solid',fgColor='233B56'); cell.font=Font(color='FFFFFF',bold=True); cell.alignment=Alignment(vertical='center')
        ws.row_dimensions[1].height=24
        for i,column in enumerate(ws.iter_cols(),1):
            width=max((len(str(c.value)) for c in column[:1001] if c.value is not None),default=0)
            ws.column_dimensions[get_column_letter(i)].width=min(60,max(16,width+6))
        _save_excel(wb, tmp, carriage_returns)
    finally:
        wb.close()

def export(df,path,overwrite=False):
    path=Path(path)
    if path.suffix.lower() not in ('.csv','.xlsx'): raise ValueError('Choose CSV or XLSX')
    if path.exists() and not overwrite: raise FileExistsError(path)
    fd,tmp=tempfile.mkstemp(dir=path.parent,suffix=path.suffix.lower()); os.close(fd)
    try:
        if path.suffix.lower()=='.csv': _write_csv(df, tmp)
        else: _write_excel(df,tmp)
        if overwrite: os.replace(tmp,path)
        elif os.name == 'nt': os.rename(tmp,path)  # Windows refuses existing targets.
        else: os.link(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
