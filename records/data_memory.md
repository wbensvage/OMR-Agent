# Data memory

## Layout (agreed 2026-11-12; root location to be decided)
```
data/
  Romantic/   full_abc/{RomanticGold,TAVERN}/<Composer>/<Work>/NN-full.abc   (gold: theme 00 + variations)
              processed_pairs/<pair_id>/page-NNN.{pdf,abc} + manifest
  PDMX/       same layout (to do)
  private/    same layout (MetaScore ~1M, not yet received)
```
Proposed additions (not yet confirmed): `splits/` (**split by work** to avoid leakage between variations); separate rendered from real-engraved images (a manifest field or subfolders).

## Data sources (as of 2026-11-12)
- Gold: fapvar/data/{RomanticGold,TAVERN}/processed. 722 files = 466 + 256 (the user's "622" refers to this set). Raw has the full PDF / mscz / mxl.
- ~100 more works: pdf2abc/data/pdfs/stage1, one-page real scans (French sight-singing book, voice + piano). The user does not have the ABC yet.
- PDMX: full set local at fapvar/data/PDMX/raw (254,035 pdf / mxl / mid, no mscz). pdf2abc already selected 42,071 two-staff piano works → converted to ABC (pdf2abc/data/external/pdmx-abc) → 41,320 passed the gate → 62,834 pages split (pdf2abc/data/external/pdmx-pages; images are abcm2ps renders). **This ABC has not been through fapvar's abcstd standardiser.**
- MetaScore: pdf2abc/data/external/metascore has 249,651 mscz; only 2,128 are new two-staff piano works relative to PDMX.

## Verified: can real PDF pages be aligned to ABC? (2026-11-12)
MusicXML exported by MuseScore carries `<print new-page="yes">` / `new-system="yes"`, so which bars sit on each page and system can be read from the XML.
- RomanticGold raw: 30 of 36 works match the PDF page count exactly (new-page + 1 = PDF pages). Mismatches: bwv988, k331, k488, op42 off by 1 (probably a title page or blank page); op35 (134 vs 21) and op13 (61 vs 31) clearly need separate handling.
- PDMX random sample of 400: 316 match (79%); among 105 multi-page PDFs, most mismatches are multi-part scores (new-page is repeated in every part, so counting needs to be per part). For single-part piano scores the expected match is higher (to be measured).
- Conclusion: the real-PDF page ↔ ABC route is feasible. Next: read the bar range per page by part, slice the gold / PDMX ABC by bar, and check with page count + system count (staff detection on the image).

## Romantic page pairs, status (2026-11-13)
- Gold `$` = real system breaks: 596/722 (RomanticGold 447/466 from the MuseScore mxl new-system; TAVERN 149/256 from the Sibelius full-score export). Ignoring `$`, every file is identical to the fapvar original; the NotaGen gate passes. Record: full_abc/layout_manifest.jsonl. (A grep finds 601 files containing `$`; the extra 5 are original files left unchanged that already had S35 line breaks.)
- **The MuseScore export layout ≠ the PDF in raw for some files**: comparing the measure number printed at the start of each system, 280 match, 94 differ, 64 can't be checked, 9 mixed. So "real layout" has to be split into "the source MuseScore layout" and "the layout of this PDF".
- processed_pairs: 717/722 sections, 1,343 pages; 528 sections also keep the original page breaks (945 pages). Of the complete original pages that keep page breaks, 70 match the PDF (direct candidates for pairing with real PDF pages).
- Rejected 5: Beethoven op120/31, op120/32, op35/02, Mozart K398/06, Hamelin Paganini/11.
- Code: scripts/layout/ (source_breaks.py, pdf_check.py), scripts/make_pairs/; rerun steps in make_pairs/README.md.
- Open decisions: what to do with the 94 files that differ from the PDF; whether TAVERN can use the Sibelius layout; 30 sections had extra line breaks added because a system was too wide; looser matching for the 14 heavily hand-edited files.

## Known gold defects (found 2026-11-13 by the Legato-vs-gold comparison, not yet fixed)
- Octave clefs (`treble+8` / `treble+15`) lost: Mozart k488/08, 15, 16, 20; dk29/02, 04 → gold pitches 1–2 octaves too low (the source MIDI confirms it).
- `!mf!` / `!mp!` lost in bulk: op120 source 47 → gold 0, Katsaris 7 → 0, etc.; cause not found.
- Stock xml2abc crashes on the sources of Chopin op12, Chopin op2 and Schumann op13.
- Details: legato_vs_gold.md; scripts: scratchpad legato_vs_gold\.

## Tasks
- [x] Copy the gold NN-full.abc (722)
- [ ] Romantic processed_pairs (rendered: abcm2ps), in progress
- [ ] Romantic real-PDF page pairs (align by new-page)
- [ ] PDMX: standardise (abcstd) → pairs (rendered + real PDF)
- [x] splits (by work; frozen for local C validation)

## C validation update (2026-11-13)

- Work splits frozen in splits/romantic.json (60/20/20 dev/val/test). Test contents
  were not read by the local validation experiments.
- Independent-engine subset: 92 dev/val pages selected, 91 fit single-page Verovio
  renders. These are synthetic engravings; the 70 real-PDF candidates remain unused.
- Standalone page boundary completion is an intentional limitation for long-score
  evaluation: a no-oracle join retains only 1/32 matched val cross-page ties, despite
  low average event error. Continuous episodes need original boundary evidence;
  source undo metadata cannot be an inference input.
- Detailed new results: [C_validation_results.md](C_validation_results.md).
