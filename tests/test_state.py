import pytest
from omr_agent.agent.stitch import stitch
from omr_agent.env.state import ScoreState
from omr_agent.env.episode import Action, TranscriptionEnv
from omr_agent.exp.e5 import signature, omit
from omr_agent.abc import tools, musicxml
from omr_agent.eval.metrics import note_error
from omr_agent.judge.base import JudgeReport

P1 = 'X:1\nM:4/4\nL:1/4\nK:C\nV:1 treble\nV:1\nCDEF | [K:G][M:3/4][L:1/8][K:bass] G,6 |\n'
P2 = 'X:1\nM:3/4\nL:1/8\nK:G\nV:1 bass\nV:1\nG,6 | B,6 |\n'


def test_restore_missing_and_respect_explicit_change():
    state = ScoreState()
    state.observe(P1)
    restored, log = state.restore_missing(omit(P2, ['K', 'M', 'L', 'clefs']))
    assert signature(restored) == signature(P2)
    assert len(log) == 4
    changed = P2.replace('K:G', 'K:D').replace('M:3/4', 'M:2/4')
    assert state.restore_missing(changed) == (changed, [])


def test_stitch_matches_continuous_score():
    combined, _ = stitch([P1, omit(P2, ['K', 'M', 'L', 'clefs'])])
    expected = P1.rstrip() + '\nG,6 | B,6 |\n'
    a, b = tools.abc2xml(combined), tools.abc2xml(expected)
    assert a.ok and b.ok
    assert note_error(musicxml.parse(a.output), musicxml.parse(b.output)) == 0


def test_observed_ties_and_slurs_survive_join():
    one = 'X:1\nM:4/4\nL:1/4\nK:C\nV:1 treble\nV:1\n(C4- |'
    two = 'X:1\nM:4/4\nL:1/4\nK:C\nV:1 treble\nV:1\nC4) |'
    out, _ = stitch([one, two])
    assert '(C4-' in out and 'C4)' in out
    r = tools.abc2xml(out)
    assert r.ok and not any('tie between' in m for m in r.messages)
    assert sum(bool(ev.ties) for ev in musicxml.parse(r.output).notes) == 2


def test_standalone_staff_prefix_does_not_accumulate_twice():
    header='X:1\n%%score {* 1 | 2 }\nM:4/4\nL:1/4\nK:C\nV:1 treble\nV:2 bass\n'
    one=header+'V:1\n[I:staff +1] C4 |\nV:2\nx4 |\n'
    two=header+'V:1\n[I:staff +1] D4 |\nV:2\nx4 |\n'
    combined,_=stitch([one,two])
    expected=header+'V:1\n[I:staff +1] C4 | D4 |\nV:2\nx4 | x4 |\n'
    a,b=tools.abc2xml(combined),tools.abc2xml(expected)
    assert a.ok and b.ok
    assert note_error(musicxml.parse(a.output),musicxml.parse(b.output))==0


def test_unknown_mapping_abstains():
    state = ScoreState(); state.observe(P1)
    changed = P2.replace('V:1', 'V:2')
    result, log = state.restore_missing(changed)
    assert result == changed and log[0]['abstain'] == 'unknown_voice_mapping'
    with pytest.raises(ValueError):
        stitch([P1, changed])


def test_environment_lifecycle_without_gold():
    class DummyJudge:
        def judge(self, abc, image=None, state=None):
            return JudgeReport(0., {'parse_fail': 0.})
    env = TranscriptionEnv(DummyJudge(), max_steps=2)
    env.reset(['image1', 'image2'])
    with pytest.raises(ValueError):
        env.step(Action('accept'))
    env.step(Action('propose', P1))
    env.step(Action('accept'))
    assert env.state.voices['1'].key == 'G'
    env.step(Action('propose', P2))
    _, _, done, _ = env.step(Action('accept'))
    assert done and len(env.accepted) == 2
    with pytest.raises(RuntimeError):
        env.step(Action('accept'))


def test_real_judge_and_registry_operator_close_the_loop():
    env=TranscriptionEnv(max_steps=3)
    abc='X:1\nL:1/4\nM:4/4\nK:C\nV:1 treble\nV:1\n!courtesy!CDEF |\n'
    env.reset(['image-placeholder'])
    env.step(Action('propose',abc))
    observation,reward,done,info=env.step(Action('repair',rule_id='R21'))
    assert reward['symbolic_delta']>0
    assert '!courtesy!' not in observation['candidate']
    assert info['repair_log'] and env.state.pages_seen==0 and not done
    _,_,done,_=env.step(Action('accept'))
    assert done and env.state.pages_seen==1
