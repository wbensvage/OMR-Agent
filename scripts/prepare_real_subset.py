"""Freeze 2 pages/work from dev/val and render them with independent Verovio.

Every source page must fit in a single Verovio page; failures are retained in manifest.
This is engraved synthetic input, not an authentic scan dataset.
"""
import collections
import hashlib
import json
import random
from pathlib import Path

import pymupdf
import verovio

from omr_agent.abc import tools
from omr_agent.abc.render import verovio_png
from omr_agent.data.pairs import load_pages, work_split
from omr_agent.config import paths


def main():
    root = Path(paths()['data_root'])/'C_validation/verovio'
    root.mkdir(parents=True, exist_ok=True)
    selected = collections.defaultdict(list)
    for p in load_pages():
        if work_split(p.work_key) in ('dev','val') and p.work_key not in ('Mozart/k488','Samuel Kubik/dk29'):
            selected[p.work_key].append(p)
    rng = random.Random(20261113)
    rows = []
    for work, pages in sorted(selected.items()):
        rng.shuffle(pages)
        for page in pages[:2]:
            uid=f'{page.pair_id}_p{page.page:03d}'
            text=page.abc_path.read_text(encoding='utf8')
            row={'id':uid,'work':work,'split':work_split(work),
                 'abc_path':str(page.abc_path),'pdf_abcm2ps':str(page.pdf_path),
                 'abc_sha256':hashlib.sha256(text.encode()).hexdigest(),
                 'engine':'verovio','version':verovio.toolkit().getVersion()}
            result=tools.abc2xml(text)
            if not result.ok:
                row['skip']='abc2xml_failed'; rows.append(row); continue
            (root/f'{uid}.musicxml').write_text(result.output,encoding='utf8')
            tk=verovio.toolkit()
            for scale in (35,30,25,20):
                tk.setOptions({'pageWidth':2100,'pageHeight':2970,'scale':scale,'breaks':'auto',
                               'adjustPageHeight':False,'header':'none','footer':'none','svgViewBox':True})
                loaded=tk.loadData(result.output)
                if loaded and tk.getPageCount()==1:
                    break
            if not loaded or tk.getPageCount()!=1:
                row['skip']='cannot_fit_single_page'; rows.append(row); continue
            svg=tk.renderToSVG(1)
            (root/f'{uid}.svg').write_text(svg,encoding='utf8')
            image=root/f'{uid}.png'
            verovio_png(svg,image)
            row.update(image=str(image),scale=scale,image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                       rasterizer='MuPDF with nested viewBox/CSS/placeholder adaptation; checked against Edge')
            rows.append(row)
            print(uid,flush=True)
    manifest=root/'manifest.jsonl'
    manifest.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
    print(manifest)


if __name__=='__main__':
    main()
