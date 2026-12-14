from zipfile import ZipFile
from xml.etree import ElementTree

import pandas as pd
import pytest

from dataflow.io import export, load


@pytest.mark.parametrize('bad', ['\ufffe', '\uffff', '\x00', '\x08', '\x0b', '\x0c', '\x1f', '\ud800', '\udfff'])
@pytest.mark.parametrize('prefix', ['part', 'part\r'])
@pytest.mark.parametrize('header', [True, False])
def test_xml_rejection_before_save(tmp_path, monkeypatch, bad, prefix, header):
    dest = tmp_path / 'valid.xlsx'
    original = pd.DataFrame({'id': ['001']})
    export(original, dest)
    saved = dest.read_bytes()
    text = prefix + bad + 'number'
    frame = pd.DataFrame({'id': ['001'], text if header else 'comment': ['ok' if header else text]})
    coord = 'B1' if header else 'B2'
    monkeypatch.setattr('dataflow.io._save_excel', lambda *args: pytest.fail('invalid text reached serialization'))
    with pytest.raises(ValueError, match=rf'{coord}.*U\+{ord(bad):04X}.*Correct'):
        export(frame, dest, overwrite=True)
    assert dest.read_bytes() == saved
    pd.testing.assert_frame_equal(load(dest), original)
    assert list(tmp_path.iterdir()) == [dest]


@pytest.mark.parametrize('line', ['\t\n', '\r', '\r\n\n'])
def test_valid_xml_boundaries(tmp_path, line):
    text = ' \x7f\x85\ud7ff\ue000\ufdd0\ufffd\U00010000\U0001f600\U0010ffff' + line + '終'
    frame = pd.DataFrame({text: [text, 'è & <漢字>']})
    dest = tmp_path / 'valid.xlsx'
    export(frame, dest)
    with ZipFile(dest) as book:
        root = ElementTree.fromstring(book.read('xl/worksheets/sheet1.xml'))
        assert [node.text for node in root.iterfind('.//{*}t')] == [text, text, 'è & <漢字>']
    pd.testing.assert_frame_equal(load(dest), frame)


@pytest.mark.parametrize('headers', [[1, '1'], [True, 'True'], [1.25, '1.25']])
def test_csv_header_collision(tmp_path, headers):
    path = tmp_path / 'out.csv'
    path.write_bytes(b'id\n001\n')
    with pytest.raises(ValueError, match='Duplicate CSV headers.*Rename'):
        export(pd.DataFrame([[2, 3]], columns=headers), path, overwrite=True)
    assert path.read_bytes() == b'id\n001\n'
    assert list(tmp_path.iterdir()) == [path]
    export(pd.DataFrame([[2, 3]], columns=[1, '01']), path, overwrite=True)
    assert load(path).to_dict('records') == [{'1': '2', '01': '3'}]


@pytest.mark.parametrize('sep', [';', '|', '\t'])
def test_csv_competing_delimiter_body(tmp_path, sep):
    path = tmp_path / 'bad.csv'
    path.write_bytes(f'id{sep}Name,EUR\nA{sep}"broken,12\n'.encode())
    with pytest.raises(ValueError, match='Invalid CSV quoting'):
        load(path)
    path.write_bytes(f'id{sep}Name,EUR\n"A{sep}B\n""quoted""",12\n'.encode())
    frame = load(path)
    assert frame.to_dict('records') == [{f'id{sep}Name': f'A{sep}B\n"quoted"', 'EUR': '12'}]
