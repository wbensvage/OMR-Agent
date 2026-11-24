from omr_agent.data.pdmx_semantic_state_audit import compare_semantic_state
P={"reader_to_source_staff":[{"part":"P1","staff":"1","source_staff":"1"},{"part":"P1","staff":"2","source_staff":"2"}],"reader_to_source_voice":[{"part":"P1","voice":"1","source_voice":"1"},{"part":"P1","voice":"2","source_voice":"2"}]}
def score(*,meter="4",direction=True,change_clef=False):
 attrs='<attributes><divisions>1</divisions><key><fifths>0</fifths></key><time><beats>'+meter+'</beats><beat-type>4</beat-type></time><staves>2</staves><clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef></attributes>'
 d='<direction><direction-type><dynamics><p/></dynamics></direction-type><staff>1</staff></direction>' if direction else ''
 note='<note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><voice>1</voice><staff>1</staff></note>'
 change='<attributes><clef number="1"><sign>F</sign><line>4</line></clef></attributes>' if change_clef else ''
 return '<score-partwise><part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list><part id="P1"><measure number="1">'+attrs+d+note+'</measure><measure number="2">'+change+note+'</measure><measure number="3">'+note+'</measure></part></score-partwise>'
def result(a,b):return compare_semantic_state(a,b,P)["fields"]
def test_identity_and_redundant_clef_carry():
 a=score();b=a.replace('<measure number="2">','<measure number="2"><attributes><clef number="1"><sign>G</sign><line>2</line></clef></attributes>')
 r=result(a,b);assert r["clef_signature"]["status"]=="EQUAL";assert r["meter_signature"]["status"]=="EQUAL"
def test_meter_damage_detected():
 assert result(score(),score(meter="3"))["meter_signature"]["status"]=="DIFF"
def test_missing_clef_carry_detected():
 assert result(score(change_clef=True),score())["clef_signature"]["status"]=="DIFF"
def test_wrong_staff_direction_detected():
 a=score();b=a.replace('</direction-type><staff>1</staff>','</direction-type><staff>2</staff>')
 assert result(a,b)["direction_semantic_events"]["status"]=="DIFF"
def test_deleted_direction_detected():
 assert result(score(),score(direction=False))["direction_semantic_events"]["status"]=="DIFF"
def test_unknown_attribute_is_coverage_gap_not_pass():
 a=score().replace('<staves>2</staves>','<staves>2</staves><measure-style><multiple-rest>2</multiple-rest></measure-style>')
 r=compare_semantic_state(a,a,P);assert r["fields"]["other_attribute_coverage"]["status"]=="NA";assert not r["all_declared_components_complete_equal"]
def test_visible_hidden_rest_change_detected():
 a=score().replace('</note></measure>','</note><note><rest/><duration>1</duration><voice>1</voice><staff>1</staff></note></measure>',1)
 b=a.replace('<note><rest/>','<note print-object="no"><rest/>')
 assert result(a,b)["rest_intervals"]["status"]=="DIFF"
