"""Strict SVG drawing-tree comparison; not independent source correctness.
Ignore only root-level SVG title (non-rendered document description).
XML comments are not drawing nodes. Visible text/style/paths/attributes remain.
"""
import hashlib,json,xml.etree.ElementTree as ET
NS="http://www.w3.org/2000/svg"
def drawing_fingerprint(svg):
    root=ET.fromstring(svg)
    if root.tag!="{"+NS+"}svg":raise ValueError("Not an SVG document")
    def encode(e):
        return [e.tag,sorted(e.attrib.items()),e.text or "",
                [encode(c) for c in e]]
    children=[c for c in root if c.tag!="{"+NS+"}title"]
    data=[root.tag,sorted(root.attrib.items()),root.text or "",[encode(c) for c in children]]
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
def compare_svg(before,after):
    a,b=drawing_fingerprint(before),drawing_fingerprint(after)
    return dict(drawing_tree_equal=a==b,before_sha256=a,after_sha256=b,
        ignored="root SVG title and XML comments only; visible text/styles/geometry preserved",
        source_correctness_accepted=False)
