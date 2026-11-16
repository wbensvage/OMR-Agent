import pytest
from omr_agent.agent.best_of_n import select
from omr_agent.exp.e3 import analyse,extract_abc
from omr_agent.judge.render_compare import symbol_distance,symbol_features


def test_selector_cannot_use_oracle_error_and_ties_are_stable():
    assert select([{'score':0,'err':1},{'score':0,'err':0}])==0
    assert select([{'score':2,'err':0},{'score':1,'err':1}])==1


def test_oracle_gain_uses_aggregate_improvement():
    rows=[]
    for work,errors,scores in [('a',[.4,.1],[.5,.1]),('b',[.6,.2],[.1,.8])]:
        for i,(error,score) in enumerate(zip(errors,scores)):
            rows.append({'page':work,'work':work,'split':'val','candidate':i,'err':error,
                         'combined':score,'symbolic':score,'visual':score})
    result=analyse(rows,{'splits':['val'],'candidate_counts':[2]})['val']['N2/combined']
    assert result['baseline']==pytest.approx(.5)
    assert result['chosen']==pytest.approx(.35)
    assert result['oracle']==pytest.approx(.15)
    assert result['gain_fraction']==pytest.approx(3/7)


def test_visual_symbol_metric_is_layout_invariant_but_keeps_attributes():
    a=[{'cls':'note_quarter','conf':.9,'attrs':{'staff_position':'1'},'xyxy':[1,2,3,4]}]
    b=[{**a[0],'xyxy':[100,200,300,400]}]
    assert symbol_distance(symbol_features(a),symbol_features(b))==0
    b[0]['attrs']={'staff_position':'2'}
    assert symbol_distance(symbol_features(a),symbol_features(b))==1
    assert symbol_distance({}, {})==1


def test_abc_extraction_does_not_rewrite_music():
    assert extract_abc('Here is the score:\n```abc\nX:1\nK:C\nC4 |\n```')=='X:1\nK:C\nC4 |\n'
