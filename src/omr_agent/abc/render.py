"""Rasterise Verovio SVG through MuPDF with explicit nested viewBox scaling/CSS.

MuPDF does not implement Verovio's nested SVG viewBox or CSS stroke cascade.
Without this adaptation the raster can silently lose staves/stems or show huge glyphs.
"""
from lxml import etree
import pymupdf
from pathlib import Path
import subprocess

from omr_agent.config import paths, REPO_ROOT


def verovio_png(svg: str, target, factor=2):
    root = etree.fromstring(svg.encode())
    _, _, width, height = map(float, root.get('viewBox').split())
    root.set('width', str(width)); root.set('height', str(height))
    ns = '{http://www.w3.org/2000/svg}'
    for nested in root.findall(ns+'svg'):
        _, _, nw, nh = map(float, nested.get('viewBox').split())
        nested.tag = ns+'g'
        nested.attrib.pop('viewBox')
        nested.set('transform', f'scale({width/nw},{height/nh})')
    for el in list(root.iter()):
        tag = etree.QName(el).localname
        if tag in ('path','ellipse','polygon','polyline','rect') and el.get('stroke') is None:
            el.set('stroke','black')
        if tag == 'g' and 'placeholder' in el.get('class','').split():
            el.getparent().remove(el)
    doc = pymupdf.open(stream=etree.tostring(root),filetype='svg')
    pdf = pymupdf.open('pdf',doc.convert_to_pdf())
    pdf[0].get_pixmap(matrix=pymupdf.Matrix(factor,factor),alpha=False).save(str(target))


def abcm2ps_png(abc: str, folder, target):
    """Render all pages; vertically join if a corrupted candidate overflows."""
    from PIL import Image
    folder=Path(folder).resolve(); folder.mkdir(parents=True,exist_ok=True)
    source=folder/'input.abc'; source.write_text(abc,encoding='utf8')
    cmd=[paths()['abcm2ps'],'-k','32768','-g','-F',str(REPO_ROOT/'scripts/make_pairs/render.fmt'),
         '-O',str(folder/'score.svg'),str(source)]
    result=subprocess.run(cmd,capture_output=True,text=True,encoding='utf8',errors='replace',cwd=folder,timeout=120)
    svgs=sorted(folder.glob('score*.svg'))
    if not svgs:
        raise ValueError('abcm2ps produced no SVG: '+result.stderr[-500:])
    images=[]
    for svg in svgs:
        text=svg.read_text(encoding='utf8').replace('class="stroke"','class="stroke" stroke="black" fill="none"')
        text=text.replace('class="fill"','class="fill" fill="black"').replace('currentColor','black')
        doc=pymupdf.open(stream=text.encode(),filetype='svg')
        pdf=pymupdf.open('pdf',doc.convert_to_pdf())
        pix=pdf[0].get_pixmap(matrix=pymupdf.Matrix(2,2),alpha=False)
        images.append(Image.frombytes('RGB',(pix.width,pix.height),pix.samples))
    combined=Image.new('RGB',(max(i.width for i in images),sum(i.height for i in images)),'white')
    y=0
    for im in images:
        combined.paste(im,(0,y)); y+=im.height
    combined.save(target)
    return {'pages':len(images),'returncode':result.returncode,'messages':result.stdout+result.stderr}
