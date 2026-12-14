"""Data integrity across actual CSV and XLSX serialization boundaries."""
import csv
from decimal import Decimal
from fractions import Fraction
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest
from openpyxl import Workbook, load_workbook

from dataflow.core import convert_value, merge, statistics, transform
from dataflow.io import export, load

SHEET = 'xl/worksheets/sheet1.xml'


def assert_rejected(frame, path, message):
    path.write_bytes(b'original destination')
    with pytest.raises(ValueError, match=message):
        export(frame, path, overwrite=True)
    assert path.read_bytes() == b'original destination'
    assert list(path.parent.iterdir()) == [path]


def test_xlsx_newlines_in_xml_and_records(tmp_path):
    header = 'description\r\nline 2'
    texts = ['first' + sep + 'second' for sep in ('\r\n', '\n', '\r', '\n\n', '\r\n\r\n', '\r\r')]
    texts += ['\r<&>"\n', 'literal &#13; and _x000D_', 'end\r', 'start\n\n']
    original = pd.DataFrame({header: texts})
    csv_path = tmp_path / 'windows.csv'
    with csv_path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
        writer.writerows([[header]] + [[v] for v in texts])
    frame = load(csv_path)
    pd.testing.assert_frame_equal(frame, original)
    for cycle in range(2):
        path = tmp_path / f'cycle{cycle}.xlsx'
        export(frame, path)
        with ZipFile(path) as book:
            xml = book.read(SHEET)
        assert b'&#13;' in xml and b'\r\r\n' not in xml
        assert [node.text for node in ElementTree.fromstring(xml).iterfind('.//{*}t')] == [header] + texts
        frame = load(path)
        pd.testing.assert_frame_equal(frame, original)
        assert statistics(frame) == (len(texts), 1, 0, 0)
        pd.testing.assert_frame_equal(transform(frame, 'duplicates')[0], original)


@pytest.mark.parametrize('width', [1, 2])
@pytest.mark.parametrize('sep', [',', ';', '|', '\t', '"', '\r', '\n', '\r\n'])
def test_csv_quoted_structure_and_values(tmp_path, sep, width):
    name = f'city{sep}region'
    original = pd.DataFrame({name: [f'Rome{sep}IT', 'a;b,c\td|e"f\r\ng', '', '"quoted"']})
    if width == 2:
        original['amount'] = ['1,25', '2|3', '4;5', 'six\nlines']
    frame = original
    for cycle in range(2):
        path = tmp_path / f'cycle{cycle}.csv'
        export(frame, path)
        with path.open(encoding='utf-8-sig', newline='') as stream:
            assert list(csv.reader(stream, strict=True)) == [list(original)] + original.values.tolist()
        frame = load(path)
        pd.testing.assert_frame_equal(frame, original)


@pytest.mark.parametrize('sep', [',', ';', '|', '\t'])
def test_broken_header_cannot_fall_back(tmp_path, sep):
    path = tmp_path / 'broken.csv'
    other = ';' if sep == ',' else ','
    for suffix in ('', other + 'amount'):
        path.write_bytes(f'id{sep}"description{suffix}\n001{sep}chair{suffix}\n'.encode())
        with pytest.raises(ValueError, match='Invalid CSV'):
            load(path)


@pytest.mark.parametrize('content,columns,values', [
    ('key\n001\n', ['key'], [['001']]),
    ('"city|region"\n"Rome|IT"\n', ['city|region'], [['Rome|IT']]),
    ('"key;""name"\n"one\nline"\n', ['key;"name'], [['one\nline']]),
    ('"country|region";"amount"\n"IT|Lazio";1,50\n', ['country|region', 'amount'], [['IT|Lazio', '1,50']]),
    ('id|"s;""t"\n1|"x,y"\n', ['id', 's;"t'], [['1', 'x,y']]),
])
def test_valid_header_quoting(tmp_path, content, columns, values):
    path = tmp_path / 'valid.csv'
    path.write_bytes(content.encode())
    df = load(path)
    assert list(df) == columns and df.values.tolist() == values


@pytest.mark.parametrize('header', [True, False])
def test_csv_field_limit(tmp_path, header):
    limit = csv.field_size_limit()
    path = tmp_path / 'large.csv'
    for length in (limit, limit + 1):
        field = '"' * length
        df = pd.DataFrame({field: ['x']} if header else {'x': [field]})
        if length == limit:
            export(df, path)
            pd.testing.assert_frame_equal(load(path), df)
        else:
            assert_rejected(df, path, f'{limit:,} characters')
            path.write_bytes((('' if header else 'x\n') + 'x' * length + '\n').encode())
            with pytest.raises(ValueError, match=f'{limit:,} characters'):
                load(path)
    assert csv.field_size_limit() == limit


@pytest.mark.parametrize('dtype,value', [
    ('Int64', 9007199254740993), ('UInt64', 9007199254740993),
    ('Float64', 1.0000000000000002), ('Float32', float('inf')),
    (object, np.int64(9007199254740993)), (object, np.uint64(9007199254740993)),
    (object, np.float64(1.0000000000000002)), (object, np.float32(1e15)),
    (object, Decimal('12345678901234567.89')), (object, Decimal('0.1234567890123456')),
    (object, Decimal('Infinity')), (object, 1e15), (object, Decimal('-1e15')),
])
def test_numeric_guard_all_scalar_types(tmp_path, dtype, value):
    df = pd.DataFrame({'a': ['ok'], 'b': pd.Series([value], dtype=dtype)})
    assert_rejected(df, tmp_path / 'unsafe.xlsx', 'B2.*XLSX number')


@pytest.mark.parametrize('value', [Fraction(1, 3), complex(1, 2), np.complex64(2j), object()])
def test_unsupported_excel_scalar(tmp_path, value):
    assert_rejected(pd.DataFrame({'x': [value]}, dtype=object), tmp_path / 'bad.xlsx',
                    'A2.*unsupported XLSX type')


def test_xlsx_numeric_cycles(tmp_path):
    rejected = pd.DataFrame({'value': [convert_value('1e15', 'Decimal')]})
    assert_rejected(rejected, tmp_path / 'rejected.xlsx', 'A2.*XLSX number')
    df = pd.DataFrame({
        'signed': pd.array([-999999999999999, None], dtype='Int64'),
        'unsigned': pd.array([999999999999999, None], dtype='UInt64'),
        'small': pd.array([1.25, None], dtype='Float32'),
        'decimal': [Decimal('1.23456789012345'), None],
        'integral': [convert_value('1e14', 'Decimal'), None],
        'native': pd.Series([np.int32(42), None], dtype=object),
        'boolean': pd.array([True, None], dtype='boolean'),
    })
    expected = [-999999999999999, 999999999999999, 1.25, 1.23456789012345, 10**14, 42, True]
    for cycle in range(3):
        path = tmp_path / f'numbers{cycle}.xlsx'
        export(df, path)
        book = load_workbook(path)
        try:
            assert [c.data_type for c in book.active[2]] == ['n'] * 6 + ['b']
            assert [c.value for c in book.active[2]] == expected
        finally:
            book.close()
        df = load(path)
        assert df.iloc[0].tolist() == expected
        assert list(map(type, df.iloc[0])) == list(map(type, expected))
        assert df.iloc[1].tolist() == [''] * len(expected)


@pytest.mark.parametrize('suffix', ['.csv', '.xlsx'])
def test_missing_union_roundtrip(tmp_path, suffix):
    explicit = pd.DataFrame({'id': ['A'], 'n': ['']})
    omitted = pd.DataFrame({'id': ['A']})
    frame = merge([('a', explicit), ('b', omitted)], mode='union')
    assert pd.isna(frame.n.iloc[1])
    for cycle in range(3):
        assert statistics(frame) == (2, 2, 2, 1)
        pd.testing.assert_frame_equal(transform(frame, 'duplicates')[0], explicit)
        path = tmp_path / f'union{cycle}{suffix}'
        export(frame, path)
        frame = load(path)
        assert frame.n.tolist() == ['', '']


def test_missing_keys_keep_actual_first_value():
    blanks = [None, '', pd.NA, np.nan, pd.NaT, '  ', '\t']
    nonblank = [False, 0, '0', 'NA', 'nan', 'None', 'False', ' x', 'x']
    frame = pd.DataFrame({'v': blanks + nonblank}, dtype=object)
    assert statistics(frame)[2:] == (len(blanks), len(blanks) - 1)
    result, _ = transform(frame, 'duplicates')
    assert result.v.tolist() == [None] + nonblank
    assert list(map(type, result.v)) == list(map(type, [None] + nonblank))
    assert statistics(result)[2:] == (1, 0)


def sheet_variant(tmp_path, cell_xml):
    original = tmp_path / 'base.xlsx'
    book = Workbook()
    for value in ('id', '001', 'placeholder'):
        book.active.append([value])
    book.save(original)
    book.close()
    variant = tmp_path / 'other.xlsx'
    with ZipFile(original) as source, ZipFile(variant, 'w') as target:
        for entry in source.infolist():
            content = source.read(entry)
            if entry.filename == SHEET:
                start = content.index(b'<c r="A3"')
                end = content.index(b'</c>', start) + len(b'</c>')
                content = content[:start] + cell_xml + content[end:]
            target.writestr(entry, content)
    return variant


@pytest.mark.parametrize('cell,expected', [
    (b'<c r="A3" t="inlineStr"/>', ['001', '']),
    (b'<c r="A3" t="inlineStr"><is><t/></is></c>', ['001', '']),
    (b'<c r="A3" t="n"/>', ['001']),
    (b'<c r="A3"><f>1+2</f><v>3</v></c>', ['001', 3]),
])
def test_alternate_trailing_cells(tmp_path, cell, expected):
    frame = load(sheet_variant(tmp_path, cell))
    assert frame.id.tolist() == expected
    assert list(map(type, frame.id)) == list(map(type, expected))


@pytest.mark.parametrize('cache', [b'', b'<v/>'])
def test_uncached_trailing_formula(tmp_path, cache):
    path = sheet_variant(tmp_path, b'<c r="A3"><f>1+2</f>' + cache + b'</c>')
    with pytest.raises(ValueError, match='A3.*cached formula.*Recalculate'):
        load(path)
