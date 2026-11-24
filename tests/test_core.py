from fractions import Fraction
import random
import pytest

from omr_agent.abc import musicxml, text, tools
from omr_agent.data.pairs import load_pages, work_split
from omr_agent.eval.metrics import note_error, auroc, spearman, omr_ned
from omr_agent.models.corrupt import corrupt


ABC = "X:1\nL:1/4\nM:4/4\nK:C\nV:1 treble\nV:1\nCDEF | G4- | G4 | c4 |\n"


def view(t):
    r = tools.abc2xml(t)
    assert r.ok, r.messages
    return musicxml.parse(r.output)


def test_duration_and_ties_are_measured():
    gold = view(ABC)
    assert note_error(view(ABC.replace("c4", "c2")), gold) > 0
    assert note_error(view(ABC.replace("G4-", "G4")), gold) > 0
    assert note_error(gold, gold) == 0


def test_text_and_annotation_safety():
    assert text.serialize(text.split(ABC)) == ABC
    body = '"CDE" !fermata! [K:G] % ABC\nC [CEG]2 |'
    assert [body[t.start:t.end] for t in text.tokens(body) if t.kind == 'note'] == ['C', 'C', 'E', 'G']
    for d in range(7, 70):
        s = text.from_diatonic(d)
        assert text.to_diatonic(s[0], s[1:]) == d


def test_readers_are_deterministic():
    for version in ('v238', 'v245'):
        r = tools.abc2xml(ABC, version)
        tools.abc2xml(ABC.replace('CDEF', 'CDEFGABC'), version)
        again = tools.abc2xml(ABC, version)
        assert r.output == again.output
        assert r.messages == again.messages


def test_instrumentation_converter_reports_roundtrip():
    xml=tools.abc2xml(ABC).output
    converted=tools.xml2abc(xml)
    assert converted.ok
    assert note_error(view(converted.output),view(ABC))==0


def test_community_metric_adapter_uses_actual_pair():
    xml=tools.abc2xml(ABC).output
    assert omr_ned(xml,xml)==0
    assert omr_ned(tools.abc2xml(ABC.replace('CDEF','DDEF')).output,xml)>0


def test_corruption_is_reproducible():
    assert corrupt(ABC, 4, random.Random(7)) == corrupt(ABC, 4, random.Random(7))


def test_inline_voice_profile_is_lossless_and_editable():
    abc='X:1\nM:4/4\nL:1/4\nK:C\nV:1 treble\nV:2 bass\n[V:1] CDEF |\n[V:2] C,4 |\n[V:1] G4 |\n[V:2] C,4 |\n'
    doc=text.split(abc)
    assert text.serialize(doc)==abc
    assert set(doc.voices)=={'1','2'}
    assert text.bar_count(doc.body('1'))==text.bar_count(doc.body('2'))==2
    doc.set_body('1',doc.body('1').replace('CDEF','DDEF'))
    blocks=text.serialize(doc)
    assert '[V:' not in blocks
    assert note_error(view(blocks),view(abc.replace('CDEF','DDEF')))==0
    for version in ('v238','v245'):
        a,b=tools.abc2xml(blocks,version),tools.abc2xml(abc.replace('CDEF','DDEF'),version)
        assert a.ok and b.ok
        assert note_error(musicxml.parse(a.output),musicxml.parse(b.output))==0


def test_partition_and_stats(tmp_path, monkeypatch):
    import json
    from omr_agent.data import pairs
    manifest = [{
        "status": "ok", "composer": "Synthetic composer", "work": "Fixture work",
        "pair_id": "fixture", "source_sha256": "0" * 64,
        "pages": [{"ok": True, "page": 1, "abc": "one.abc", "pdf": "one.pdf"},
                  {"ok": False, "page": 2, "abc": "two.abc", "pdf": "two.pdf"}],
    }]
    (tmp_path / "manifest.jsonl").write_text(json.dumps(manifest[0]) + "\n", encoding="utf8")
    (tmp_path / "romantic.json").write_text(
        json.dumps({"works": {"Synthetic composer/Fixture work": "dev"}}), encoding="utf8"
    )
    monkeypatch.setattr(pairs, "paths", lambda: {"pairs_romantic": str(tmp_path), "splits_root": str(tmp_path)})
    pages = load_pages()
    assert len(pages) == 1
    assert pages[0].pair_id == "fixture"
    assert work_split(pages[0].work_key) == "dev"
    assert auroc([0, 1, 2], [0, 1, 1]) == 1
    assert auroc([1, 1], [0, 1]) == .5
    assert spearman([1, 2, 3], [3, 2, 1]) == pytest.approx(-1)


def test_cross_staff_voice_duration_is_not_split():
    xml = '''<score-partwise><part id="P1"><measure number="1">
    <attributes><divisions>1</divisions><staves>2</staves><time><beats>4</beats><beat-type>4</beat-type></time></attributes>
    <note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><voice>1</voice><staff>1</staff></note>
    <note><pitch><step>C</step><octave>3</octave></pitch><duration>2</duration><voice>1</voice><staff>2</staff></note>
    </measure></part></score-partwise>'''
    v = musicxml.parse(xml)
    assert v.voice_bar_dur == {(1, '1', 1): Fraction(4)}
