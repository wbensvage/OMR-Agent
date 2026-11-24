import zipfile

import pytest

from omr_agent.data.pdmx import (metadata_group, preservation_signature,
                                read_mxl, relative_asset, source_profile)


def score(name="Piano", program=1, staves=2, direction=""):
    return f'''<score-partwise><part-list><score-part id="P1"><part-name>{name}</part-name>
    <midi-instrument><midi-program>{program}</midi-program></midi-instrument></score-part></part-list>
    <part id="P1"><measure number="1"><attributes><divisions>1</divisions><staves>{staves}</staves></attributes>
    {direction}<note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration>
    <voice>1</voice><staff>1</staff></note></measure></part></score-partwise>'''.encode()


def test_default_gm_program_does_not_certify_piano():
    assert metadata_group({"tracks":"0-0"}) == "gm0_candidate"
    assert metadata_group({"tracks":"6"}) == "keyboard_family_other"
    assert source_profile(score("Soprano"))["source_group"] == "instrument_unconfirmed"
    assert source_profile(score())["source_group"] == "source_piano_solo_2staff"
    assert source_profile(score("Harpsichord", 7))["source_group"] == "other_keyboard"
    assert source_profile(score("Violin", 41, 1))["source_group"] == "source_nonpiano"


def test_declared_mxl_root_used_instead_of_first_xml(tmp_path):
    path = tmp_path / "source.mxl"
    with zipfile.ZipFile(path,"w") as z:
        z.writestr("unrelated.xml", "<other/>")
        z.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="music/score.musicxml"/></rootfiles></container>')
        z.writestr("music/score.musicxml", score())
    name, xml = read_mxl(path)
    assert name == "music/score.musicxml"
    assert source_profile(xml)["total_staves"] == 2


@pytest.mark.parametrize("value", ["../source.mxl", "C:/source.mxl", "/source.mxl", "mxl/../../outside"])
def test_corpus_paths_cannot_escape_root(value):
    with pytest.raises(ValueError):
        relative_asset(value)


def test_preservation_checks_directions_voices_and_duration():
    original = score(direction="<direction><direction-type><dynamics><mf/></dynamics></direction-type></direction>")
    assert preservation_signature(original) != preservation_signature(score())
    assert preservation_signature(original) != preservation_signature(original.replace(b"<voice>1",b"<voice>2"))
    assert preservation_signature(original) != preservation_signature(original.replace(b"<duration>1",b"<duration>2"))
