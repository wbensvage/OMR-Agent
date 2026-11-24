"""Explicit abcm2ps layout-variant geometry. Old A4 pipeline stays unchanged.
SVG units must be native abcm2ps 96px/in. Separate process recommended for QA.
"""
from pathlib import Path
import hashlib,json,math,re
import fitz,numpy as np
from scripts.make_pairs import qa,render
from scripts.make_pairs.svg_layout import SIZE_RE
from scripts.make_pairs.abc_pages import parse_abc,norm_measure,unpage
from scripts.make_pairs.build import _source_systems

def _positive_pair(values, message):
    try:
        if isinstance(values, (str, bytes)):
            raise ValueError(message)
        pair = tuple(float(value) for value in values)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(message) from error
    if len(pair) != 2 or any(not math.isfinite(value) or value <= 0 for value in pair):
        raise ValueError(message)
    return pair


def svg_dimensions(svg,*,paper_mm,engine):
    if engine!='abcm2ps':raise ValueError('unsupported_engine_geometry_contract')
    declared = _positive_pair(paper_mm, 'invalid_declared_paper')
    text=Path(svg).read_text(encoding='utf8');m=SIZE_RE.search(text)
    if not m:raise ValueError('missing_explicit_svg_dimensions')
    w,h=_positive_pair(m.groups(), 'invalid_svg_dimensions');actual=[w*25.4/96,h*25.4/96]
    if any(abs(a-float(b))>.5 for a,b in zip(actual,declared)):raise ValueError('declared_paper_mismatches_actual_svg')
    return w,h

def expanded_raster(svg_path,dpi=100,pad_px=150.):
    text=render._inline_styles(Path(svg_path).read_text(encoding='utf8'));m=SIZE_RE.search(text)
    if not m:raise ValueError('missing_explicit_svg_dimensions')
    w,h=_positive_pair(m.groups(), 'invalid_svg_dimensions')
    if 'viewBox=' in text[m.start():text.find('>',m.start())]:raise ValueError('unexpected_existing_root_viewbox')
    text=SIZE_RE.sub(lambda q:q.group(0).replace(f'width="{m.group(1)}px"',f'width="{w+2*pad_px:.2f}px"').replace(f'height="{m.group(2)}px"',f'height="{h+2*pad_px:.2f}px"')+f' viewBox="{-pad_px} {-pad_px} {w+2*pad_px} {h+2*pad_px}"',text,count=1)
    doc=fitz.open('pdf',fitz.open(stream=text.encode(),filetype='svg').convert_to_pdf());scale=dpi/96.;pix=doc[0].get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY,alpha=False)
    return np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width),pad_px*scale,scale

def convert_svg(svg,pdf,*,paper_mm,engine,variant_id):
    if not variant_id or not re.fullmatch(r'[A-Za-z0-9_.-]+',variant_id):raise ValueError('explicit_safe_variant_id_required')
    w,h=svg_dimensions(svg,paper_mm=paper_mm,engine=engine)
    doc=fitz.open('pdf',fitz.open(stream=render._inline_styles(Path(svg).read_text(encoding='utf8')).encode(),filetype='svg').convert_to_pdf());out=fitz.open();pg=out.new_page(width=w*.75,height=h*.75);pg.show_pdf_page(pg.rect,doc,0);out.set_metadata({'title':variant_id,'creator':'omr_agent explicit layout variant'});out.save(pdf,deflate=True)
    with fitz.open(pdf) as document:
        if len(document) != 1 or not all(
            abs(actual * 25.4 / 72 - expected) < .5
            for actual, expected in zip(
                [document[0].rect.width, document[0].rect.height], paper_mm
            )
        ):
            raise ValueError("converted_pdf_geometry_mismatch")
    return {'variant_id':variant_id,'paper_mm':list(paper_mm),'svg_sha256':hashlib.sha256(Path(svg).read_bytes()).hexdigest(),'pdf_sha256':hashlib.sha256(Path(pdf).read_bytes()).hexdigest()}

def check_svg(svg,*,paper_mm,engine,abc_text,planned,actual,page_messages=(),full_messages=()):
    svg_dimensions(svg,paper_mm=paper_mm,engine=engine)
    doc=parse_abc(abc_text)
    if _source_systems(doc)!=planned:raise ValueError('ABC_dollar_systems_do_not_match_declared_layout')
    if doc.measure_count!=sum(actual):raise ValueError('actual_barcount_mismatch')
    result = qa.check_page(
        Path(svg), planned, actual, 1, list(page_messages), list(full_messages),
        rasterizer=expanded_raster,
    )
    result['hard']['actual_paper_bounds']=True;result['hard']['dollar_systems']=True;result['ok']=all(result['hard'].values());return result

def verify_precompletion_roundtrip(source_text,meta):
    doc=parse_abc(source_text);rebuilt={v.voice_id:[] for v in doc.voices}
    for p in meta['pages']:
        for vid,ms in unpage(p['raw_abc'],p['undo']).items():rebuilt[vid].extend(ms)
    expected={v.voice_id:[norm_measure(m) for m in v.measures] for v in doc.voices}
    if expected != {k: [norm_measure(m) for m in ms] for k, ms in rebuilt.items()}:
        raise ValueError("precompletion_music_roundtrip_failed")
    return {'precompletion_music_roundtrip':True,'boundary_completion_is_separate_logged_edit':True,'measures':doc.measure_count,'voices':len(doc.voices)}
