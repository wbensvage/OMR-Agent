from omr_agent.data.pdmx_source_policy import inspect_source
def xml(work="",creator="",credits=""):
    return f"<score-partwise><work><work-title>{work}</work-title></work><identification><creator type='composer'>{creator}</creator></identification>{credits}<part-list><score-part id='P1'><part-name>Violin</part-name></score-part></part-list></score-partwise>"
def test_typed_credits_resolve_placeholders_without_promoting_tempo_to_title():
    credits="<credit><credit-type>title</credit-type><credit-words>Actual work</credit-words></credit><credit><credit-type>composer</credit-type><credit-words>Real composer</credit-words></credit><credit><credit-words>Allegro</credit-words></credit>"
    r=inspect_source(xml("Title","Composer",credits))
    assert r["proposed_title"]=="Actual work"
    assert r["proposed_composer"]=="Real composer"
    assert r["untyped_page_text"]==["Allegro"]
    assert not r["automatic_edit_accepted"]
def test_real_title_and_creator_are_not_stripped():
    r=inspect_source(xml("Sonata","Example"))
    assert r["proposed_title"]=="Sonata" and r["proposed_composer"]=="Example"
    assert r["parts"][0]["name"]=="Violin"
def test_conflicting_sources_require_review():
    r=inspect_source(xml("First","", "<credit><credit-type>title</credit-type><credit-words>Second</credit-words></credit>"))
    assert "title_sources_disagree" in r["flags"]
    assert not r["automatic_edit_accepted"]
def test_missing_title_is_not_invented():
    assert inspect_source(xml())["proposed_title"] is None
def test_multiple_typed_titles_do_not_choose_arbitrarily():
    r=inspect_source(xml("","", "<credit><credit-type>title</credit-type><credit-words>First</credit-words></credit><credit><credit-type>title</credit-type><credit-words>Second</credit-words></credit>"))
    assert r["proposed_title"] is None
