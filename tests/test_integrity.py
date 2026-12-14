import os
from datetime import datetime

import pandas as pd
import pytest
from openpyxl import Workbook, load_workbook

from dataflow.core import convert_value, merge, statistics, transform
from dataflow.io import export, load, sheets


@pytest.mark.parametrize('value', [9007199254740993, 1.0000000000000002, float('inf')])
def test_unsafe_excel_number(tmp_path, value):
    dest = tmp_path / 'numbers.xlsx'
    with pytest.raises(ValueError, match='A2.*XLSX number'):
        export(pd.DataFrame({'value': [value]}), dest)
    assert not list(tmp_path.iterdir())


def test_excel_shape_limit(tmp_path):
    with pytest.raises(ValueError, match='16,384 columns'):
        export(pd.DataFrame(columns=range(16385)), tmp_path / 'wide.xlsx')
    assert not list(tmp_path.iterdir())


def test_union_preserves_native_integer():
    frame = pd.DataFrame({'n': [9007199254740993]})
    result = merge([('a', frame), ('b', pd.DataFrame({'x': ['other']}))], 'union')
    assert type(result.n.iloc[0]) is int and result.n.iloc[0] == 9007199254740993
    assert pd.isna(result.n.iloc[1])


@pytest.mark.parametrize('header', [True, False])
def test_excel_text_limit(tmp_path, header):
    source = tmp_path / 'input.csv'
    dest = tmp_path / 'output.xlsx'
    for length in (32767, 32768, 33000):
        text = 'x' * length
        source.write_text(f'id,{text}\n1,ok\n' if header else f'id,name\n1,{text}\n')
        frame = load(source)
        if length == 32767:
            export(frame, dest)
            pd.testing.assert_frame_equal(load(dest), frame)
            original = dest.read_bytes()
        else:
            coord = 'B1' if header else 'B2'
            with pytest.raises(ValueError, match=coord + '.*32,767'):
                export(frame, dest, overwrite=True)
            assert dest.read_bytes() == original
            assert set(tmp_path.iterdir()) == {source, dest}


@pytest.mark.parametrize('ext', ['.XLSX', '.XlsX'])
def test_excel_literals(tmp_path, ext):
    path = tmp_path / ('text' + ext)
    values = ['#N/A', '#REF!', '#VALUE!', '#DIV/0!', '#NAME?', '#NUM!', '#NULL!', '=2+2', '001']
    frame = pd.DataFrame({'#REF!': values, '=header': values[::-1]})
    export(frame, path)
    book = load_workbook(path)
    try:
        assert all(cell.data_type == 's' for row in book.active for cell in row)
    finally:
        book.close()
    result = load(path)
    pd.testing.assert_frame_equal(result, frame)
    assert statistics(result) == (len(values), 2, 0, 0)


def test_native_excel_errors_and_multiple_sheets(tmp_path):
    path = tmp_path / 'workbook.xlsx'
    book = Workbook()
    book.active.append(['id', 'amount'])
    ws = book.create_sheet('Errors')
    ws.append(['code'])
    ws.append(['#DIV/0!'])
    assert ws['A2'].data_type == 'e'
    ws['D8'].number_format = '0.00'
    book.save(path)
    book.close()
    assert sheets(path) == ['Sheet', 'Errors']
    assert load(path).shape == (0, 2)
    assert list(load(path).columns) == ['id', 'amount']
    assert load(path, 'Errors').code.tolist() == ['#DIV/0!']
    assert statistics(load(path, 1)) == (1, 1, 0, 0)


@pytest.mark.parametrize('extra_column', [False, True])
def test_boolean_duplicate_keys_and_roundtrip(tmp_path, extra_column):
    path = tmp_path / 'types.xlsx'
    book = Workbook()
    ws = book.active
    ws.append(['v'])
    for value in [True, 1, False, 0, True, 0, '1', 'True']:
        ws.append([value])
    book.save(path)
    book.close()
    df = load(path)
    assert list(map(type, df.v[:4])) == [bool, int, bool, int]
    if extra_column:
        df['other'] = 'same'
    assert statistics(df)[3] == 2
    result, _ = transform(df, 'duplicates')
    assert result.v.tolist() == [True, 1, False, 0, '1', 'True']
    assert statistics(result)[3] == 0
    dest = tmp_path / 'roundtrip.xlsx'
    export(result, dest)
    restored = load(dest)
    pd.testing.assert_frame_equal(restored, result)
    assert list(map(type, restored.v)) == [bool, int, bool, int, str, str]
    assert statistics(pd.DataFrame({'v': [True, 1, 1.0]}, dtype=object))[3] == 1


@pytest.mark.parametrize('sep', [',', ';', '\t', '|'])
@pytest.mark.parametrize('last', ['3', '3;4;5'])
def test_ragged_csv(tmp_path, sep, last):
    path = tmp_path / 'bad.csv'
    path.write_text(f'a;b\n1;2\n{last}\n'.replace(';', sep))
    with pytest.raises(ValueError, match='row width'):
        load(path)


@pytest.mark.parametrize('encoding', ['utf-8-sig', 'utf-16', 'cp1252'])
def test_csv_decimal_commas_and_quotes(tmp_path, encoding):
    path = tmp_path / 'data.csv'
    path.write_bytes('name;amount\n"café;shop";1,50\n"two\nlines";0,12\n'.encode(encoding))
    assert load(path).values.tolist() == [['café;shop', '1,50'], ['two\nlines', '0,12']]
    path.write_bytes('a;b,c\n1;2,30\n'.encode(encoding))
    with pytest.raises(ValueError, match='Ambiguous CSV delimiter'):
        load(path)
    path.write_bytes(b'a;b\n1;"unterminated\n')
    with pytest.raises(ValueError, match='Invalid CSV'):
        load(path)


def test_union_trim_filter_export(tmp_path):
    source = tmp_path / 'orders.xlsx'
    export(pd.DataFrame({'n': [10], 'name': ['  Sam ']}), source)
    df = merge([('a', load(source)), ('b', pd.DataFrame({'name': [' Bob ']}))], 'union')
    trimmed, _ = transform(df, 'trim')
    assert trimmed.name.tolist() == ['Sam', 'Bob']
    assert type(trimmed.n.iloc[0]) is int and pd.isna(trimmed.n.iloc[1])
    selected, _ = transform(trimmed, 'filter', column='n', value='10')
    assert selected.name.tolist() == ['Sam']
    dest = tmp_path / 'out.csv'
    export(trimmed, dest)
    assert load(dest).n.tolist() == ['10', '']
    assert df.name.tolist() == ['  Sam ', ' Bob ']


def test_trim_preserves_mixed_objects():
    values = [9007199254740993, None, datetime(2026, 1, 1), False, ' x ']
    df = pd.DataFrame({'x': values, 'n': [values[0], None, None, None, None]}, dtype=object)
    result, _ = transform(df, 'trim')
    assert result.x.tolist() == values[:-1] + ['x']
    assert list(map(type, result.x)) == list(map(type, values))
    assert type(result.n.iloc[0]) is int and result.n.iloc[0] == values[0]
    assert result.n.iloc[1] is None


@pytest.mark.parametrize('ascending,order', [(True, [2, 4, 5, 3, 1, 0]), (False, [0, 1, 3, 4, 5, 2])])
def test_exact_stable_sort(ascending, order):
    values = ['9007199254740993', '9007199254740992', '0.5', '1.0000000000000001', '1.0', '01', None, ' ']
    df = pd.DataFrame({'x': values})
    result, _ = transform(df, 'sort', column='x', numeric=True, ascending=ascending)
    assert result.x.tolist() == [values[i] for i in order] + [None, ' ']
    assert df.x.tolist() == values


@pytest.mark.parametrize('bad', ['1__2', '_1', '1_', '1e_1', '1_000', 'NaN', 'Infinity', '1,2', '1e', True])
def test_invalid_numbers_cancel_whole_operation(bad):
    df = pd.DataFrame({'x': ['2', bad]}, dtype=object)
    for op, options in [('convert', {'target': 'Integer'}), ('convert', {'target': 'Decimal'}), ('sort', {'numeric': True})]:
        with pytest.raises(ValueError, match='valid number|Boolean'):
            transform(df, op, column='x', **options)
        assert df.x.tolist() == ['2', bad]


def test_valid_numeric_syntax():
    assert convert_value(' +1.25e+2 ', 'Integer') == 125
    assert convert_value('-.5', 'Decimal') == -0.5
    assert convert_value('3.', 'Integer') == 3


@pytest.mark.parametrize('suffix', ['.xlsx', '.csv'])
def test_new_destination_and_competing_creator(tmp_path, monkeypatch, suffix):
    dest = tmp_path / ('target' + suffix)
    frame = pd.DataFrame({'x': ['001']})
    if os.name == 'nt':
        def no_links(*args):
            pytest.fail('Windows export requested a hard link')
        monkeypatch.setattr(os, 'link', no_links)
    export(frame, dest)
    assert load(dest).x.tolist() == ['001']
    other = tmp_path / ('other' + suffix)
    operation = 'rename' if os.name == 'nt' else 'link'
    publish = getattr(os, operation)

    def race(src, dst):
        other.write_bytes(b'other writer')
        publish(src, dst)

    monkeypatch.setattr(os, operation, race)
    with pytest.raises(FileExistsError):
        export(frame, other)
    assert other.read_bytes() == b'other writer'
    assert set(tmp_path.iterdir()) == {dest, other}


def test_replace_failure(tmp_path, monkeypatch):
    dest = tmp_path / 'locked.xlsx'
    dest.write_bytes(b'original')

    def locked(src, dst):
        raise PermissionError('locked file')

    monkeypatch.setattr(os, 'replace', locked)
    with pytest.raises(PermissionError, match='locked file'):
        export(pd.DataFrame({'x': ['ok']}), dest, overwrite=True)
    assert dest.read_bytes() == b'original'
    assert list(tmp_path.iterdir()) == [dest]


@pytest.mark.parametrize('content', ['a,b\n1,2\n,\n\n', 'a,b\n,\n,\n', 'a,b\n', 'a\n1\n\n\n'])
def test_explicit_blank_rows(tmp_path, content):
    path = tmp_path / 'source.csv'
    path.write_text(content)
    df = load(path)
    dest = tmp_path / 'roundtrip.xlsx'
    export(df, dest)
    restored = load(dest)
    pd.testing.assert_frame_equal(restored, df)
    assert statistics(restored) == statistics(df)
