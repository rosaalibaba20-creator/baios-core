from zipfile import ZipFile
import pytest
from domains.import_preview import read_rows


@pytest.mark.parametrize('index', ['-1','1','abc','99999999999',''])
def test_invalid_shared_string_index(tmp_path,index):
    path=tmp_path/'synthetic.xlsx'
    ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    with ZipFile(path,'w') as z:
        z.writestr('xl/sharedStrings.xml',f'<sst xmlns="{ns}"><si><t>safe</t></si></sst>')
        z.writestr('xl/worksheets/sheet1.xml',f'<worksheet xmlns="{ns}"><sheetData><row><c r="A1" t="s"><v>{index}</v></c></row></sheetData></worksheet>')
    with pytest.raises(ValueError,match='INVALID_SHARED_STRING_INDEX'):
        read_rows(path)


def test_valid_shared_string_index(tmp_path):
    path=tmp_path/'synthetic.xlsx'
    ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    with ZipFile(path,'w') as z:
        z.writestr('xl/sharedStrings.xml',f'<sst xmlns="{ns}"><si><t>safe</t></si></sst>')
        z.writestr('xl/worksheets/sheet1.xml',f'<worksheet xmlns="{ns}"><sheetData><row><c r="A1" t="s"><v>0</v></c></row></sheetData></worksheet>')
    assert read_rows(path)[0][0][0]=='safe'
