import json,xml.etree.ElementTree as E
from pathlib import Path
import pytest
from omr_agent.data.pdmx_reader_accidental_profile import abc2xml_explicit_accidental_profile
ROOT=Path(__file__).resolve().parents[1]
PROTO=json.loads((ROOT/'tests/fixtures/explicit_accidental_controls.json').read_text(encoding='utf8'))
@pytest.mark.parametrize('version',['v238','v245'])
@pytest.mark.parametrize('control',PROTO['controls'],ids=lambda x:x['name'])
def test_explicit_accidental_bar_state(version,control,tmp_path):
    text='X:1\nM:4/4\nL:1/4\nK:'+control['key']+'\n'+control['body']+'\n'
    result=abc2xml_explicit_accidental_profile(text,version,tmp_path,enable_profile=True)
    assert result.ok,result.messages
    actual=[int(p.findtext('alter','0')) for p in E.fromstring(result.output).findall('.//note/pitch')]
    assert actual==control['expected']
def test_optin_required(tmp_path):
    with pytest.raises(ValueError,match='explicit enable'):abc2xml_explicit_accidental_profile('', 'v238',tmp_path)
def test_formal_purpose_rejected(tmp_path):
    with pytest.raises(ValueError,match='diagnostic purpose'):abc2xml_explicit_accidental_profile('', 'v238',tmp_path,enable_profile=True,purpose='training')
