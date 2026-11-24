import pytest
from omr_agent.abc.svg_compare import compare_svg
A='<svg xmlns="http://www.w3.org/2000/svg" width="100"><title>input A</title><path d="M0 0 L10 10"/><text x="2">Title</text></svg>'
def test_root_provenance_title_does_not_change_drawing():
    assert compare_svg(A,A.replace("input A","input B"))["drawing_tree_equal"]
def test_comments_not_drawing():
    assert compare_svg(A,A.replace("<path","<!-- Generated later --><path"))["drawing_tree_equal"]
def test_visible_title_text_is_not_ignored():
    assert not compare_svg(A,A.replace(">Title<",">Other<"))["drawing_tree_equal"]
def test_geometry_not_ignored():
    assert not compare_svg(A,A.replace("L10 10","L10 11"))["drawing_tree_equal"]
def test_canvas_not_ignored():
    assert not compare_svg(A,A.replace('width="100"','width="101"'))["drawing_tree_equal"]
def test_non_svg_rejected():
    with pytest.raises(ValueError):compare_svg("<xml/>",A)
