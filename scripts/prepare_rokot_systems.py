"""First-system crops for a bounded local E3 feasibility experiment (12 works/split).

Crop from independent Verovio SVG; map SVG measure IDs through the same toolkit's
MEI and require exact ABC/MEI measure-count agreement before slicing the reference.
The recognizer never reads the reference. Boundary-completed ABC is evaluation-only.
"""
import collections
import copy
import json
import hashlib
from pathlib import Path
import sys

from lxml import etree
from PIL import Image,ImageChops
import verovio

from omr_agent.config import REPO_ROOT,paths
from omr_agent.abc.render import verovio_png

sys.path.insert(0,str(REPO_ROOT/'scripts'))
from make_pairs.abc_pages import parse_abc,build_page,clean_preamble,PagePlan
from make_pairs.boundary import complete_page


def main():
    root=Path(paths()['data_root'])/'C_validation/rokot_systems'
    root.mkdir(parents=True,exist_ok=True)
    source=[json.loads(s) for s in Path(paths()['real_subset']).read_text(encoding='utf8').splitlines()]
    used=set(); count=collections.Counter(); rows=[]; skipped=[]
    for row in source:
        if 'skip' in row or row['work'] in used or count[row['split']]>=12:
            continue
        try:
            tk=verovio.toolkit()
            tk.setOptions({'pageWidth':2100,'pageHeight':2970,'scale':row['scale'],
                           'breaks':'auto','header':'none','footer':'none','svgViewBox':True})
            xml=Path(row['image']).with_suffix('.musicxml').read_text(encoding='utf8')
            if not tk.loadData(xml) or tk.getPageCount()!=1:
                raise ValueError('Verovio import changed')
            svg=etree.fromstring(tk.renderToSVG(1).encode())
            mei=etree.fromstring(tk.getMEI().encode())
            measures=mei.xpath('//*[local-name()="measure"]')
            index={m.get('{http://www.w3.org/XML/1998/namespace}id'):i+1 for i,m in enumerate(measures)}
            abc=Path(row['abc_path']).read_text(encoding='utf8'); doc=parse_abc(abc)
            if len(measures)!=doc.measure_count:
                raise ValueError(f'MEI/ABC measure mismatch {len(measures)}/{doc.measure_count}')
            systems=svg.xpath('//*[local-name()="g" and @class="system"]')
            ids=[m.get('id') for m in systems[0].xpath('./*[local-name()="g" and @class="measure"]')]
            mapped=[index[i] for i in ids]
            if not mapped or mapped!=list(range(1,max(mapped)+1)):
                raise ValueError('Noncontiguous first-system measures')
            for system in systems[1:]:
                system.getparent().remove(system)
            uid=row['id']+'_s001'
            image=root/f'{uid}.png'
            verovio_png(etree.tostring(svg).decode(),image)
            im=Image.open(image).convert('RGB')
            bbox=ImageChops.difference(im,Image.new('RGB',im.size,'white')).getbbox()
            if not bbox:
                raise ValueError('Empty system')
            x0,y0,x1,y1=bbox
            im.crop((max(0,x0-25),max(0,y0-25),min(im.width,x1+25),min(im.height,y1+25))).save(image)
            plan=PagePlan(index=1,count=1,start=1,end=max(mapped))
            label,_=build_page(doc,clean_preamble(doc.preamble),plan)
            label,fixes=complete_page(label)
            label_path=root/f'{uid}.abc'; label_path.write_text(label,encoding='utf8')
            rows.append({**row,'id':uid,'image':str(image),'abc_path':str(label_path),
                         'source_page_abc_path':row['abc_path'],
                         'source_page_abc_sha256':row['abc_sha256'],
                         'abc_sha256':hashlib.sha256(label.encode()).hexdigest(),
                         'image_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),
                         'measure_start':1,'measure_end':max(mapped),'boundary_fixes':fixes,
                         'scope':'first system only; evaluation reference boundary-completed'})
            used.add(row['work']); count[row['split']]+=1
        except Exception as error:
            skipped.append({'id':row['id'],'reason':repr(error)})
    (root/'manifest.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
    (root/'skipped.json').write_text(json.dumps(skipped,indent=2),encoding='utf8')
    print(dict(count)); print(root/'manifest.jsonl')


if __name__=='__main__':
    main()
