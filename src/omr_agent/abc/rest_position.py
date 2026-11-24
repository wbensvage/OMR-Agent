"""Hash-bound one-node engraving correction, never a semantic ABC transform."""
import hashlib,re,xml.etree.ElementTree as ET

def reposition_rest(svg_text, *, expected_sha256, x, old_y, new_y, chord_y):
    if hashlib.sha256(svg_text.encode("utf-8")).hexdigest()!=expected_sha256:
        raise ValueError("Input SVG hash mismatch")
    if new_y<=max(chord_y) or new_y-old_y>60 or new_y-old_y<=0:
        raise ValueError("Invalid below-chord displacement")
    hits=[];chords=[]
    for m in re.finditer(r"<use\b[^>]*?/>",svg_text):
        e=ET.fromstring(m.group().replace("xlink:href","href"))
        px=float(e.get("x","0"));py=float(e.get("y","0"));href=e.get("href")
        if abs(px-x)<.01:
            if href=="#r4" and abs(py-old_y)<.01:hits.append(m)
            if href=="#Hd":chords.append(py)
    if len(hits)!=1 or sorted(chords)!=sorted(chord_y):
        raise ValueError("Rest or same-onset sustained chord binding is ambiguous")
    m=hits[0]
    replacement=re.sub(r'\by="[^"]+"',f'y="{new_y:.2f}"',m.group())
    result=svg_text[:m.start()]+replacement+svg_text[m.end():]
    if result==svg_text:raise ValueError("Nothing moved")
    # Exact reverse replacement proves every other byte is unchanged.
    if result[:m.start()]+m.group()+result[m.start()+len(replacement):]!=svg_text:
        raise ValueError("Unexpected drawing mutation")
    return result
