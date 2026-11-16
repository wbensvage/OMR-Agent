import numpy as np
from PIL import Image
from omr_agent.abc.render import verovio_png


def test_nested_svg_strokes_and_hidden_placeholders(tmp_path):
    svg='''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
    <svg viewBox="0 0 1000 1000"><g class="placeholder"><ellipse cx="100" cy="100" rx="50" ry="50"/></g>
    <path d="M100 500 L900 500" stroke-width="10"/></svg></svg>'''
    target=tmp_path/'render.png'
    verovio_png(svg,target,factor=1)
    image=np.array(Image.open(target).convert('L'))
    assert image[:25].min()==255  # nonprinting editor placeholder cannot become visible
    assert image[49:52,20:80].min()<128  # CSS-only staff line gets an explicit stroke
