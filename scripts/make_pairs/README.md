# make_pairs: whole-section ABC → single-page (PDF, ABC) pairs

Builds `data/<set>/processed_pairs/` from `data/<set>/full_abc/`. Every page PDF is the
**standalone render of exactly its page ABC**, so image and label agree by construction. The
QA checks then verify that the page looks like a normal engraved page.

## Run

```bash
cd omr_agent/scripts
# needs: Python with PyMuPDF (fitz) + numpy; abcm2ps 8.14.12 (EasyABC, or set OMR_ABCM2PS)
python -m make_pairs.build --src ../data/Romantic/full_abc --out ../data/Romantic/processed_pairs --prefix R --workers 12
#   --only <substring>   restrict to sources whose path contains it (repeatable)
#   --previews           also write page-NNN.png (110 dpi) next to each PDF
#   --no-manifest        pilot run: write pilot_manifest.jsonl only
```

The original build used Python with PyMuPDF 1.26.7. The full Romantic set (722 units) takes about 2 minutes on 12 workers. The build is
deterministic: pair ids come from the sorted source paths.

## Pipeline (per `NN-full.abc`)

1. **Header**: text-only fields (`T: C: O: Z: N: …`) are dropped. Many gold titles are long or
   noisy and would run off the page, and they are not music. Nothing in the music is changed.
2. **Layout**: abcm2ps renders the whole section to SVG (`layout.fmt`). Systems and
   bars-per-system are read from the barlines (`svg_layout.py` from pdf2abc, plus `layout.py`
   for the phantom bar that a system-initial `|:` creates). The system breaks are written as `$`
   after the barline (fapvar rule R66 style: `|$`, `|1$`, same bar in all voices). The section is
   rendered again until the layout is a fixed point. Pages are abcm2ps' page breaks.
   `layout.fmt` has 0.6 cm more bottom and right margin than `render.fmt`, so every page still
   fits when rendered alone. A continuation page repeats the key and time signature, and a tune
   start costs a few px.
3. **Page ABC** (`abc_pages.py`):
   - The page holds its own measures, plus the state needed to make it self-contained.
   - On continuation pages the current key, meter and unit length go into the header, and each
     voice's current clef goes into its `V:` line.
   - `[I:staff ±n]` and `[I:tuplets …]` state is carried as an inline prefix.
   - Tempo `Q:` is printed only on page 1.
   - A start-repeat on the page break moves to the start of the next page, as engraved music does
     (`|:` → `|` + next page `|:`).
4. **Boundary completion** (`boundary.py`, from pdf2abc `page_boundary.py`):
   - Dangling slurs, hairpins and 8va brackets are closed.
   - A tie into the next page is dropped.
   - New: a dangling slur or hairpin that covers a single note (the first or last note of the
     page) is dropped instead of being closed into a one-note slur. Octave brackets are always
     closed.
5. **Page PDF** (`render.py`):
   - abcm2ps renders the page ABC alone (`render.fmt`: A4, margins 1.5 / 1.5 / 1.8 / 1.8 cm, scale 0.75,
     staff height 6.35 mm).
   - The SVG goes to a vector PDF through PyMuPDF. The CSS line styles are inlined first,
     because MuPDF ignores them, and the page is placed on a true 210 × 297 mm page.
6. **QA** (`qa.py`). Hard checks: one page; same systems / bars-per-system as planned; no
   abcm2ps message the whole-section render did not have, and no "Line too much shrunk"; no ink
   outside the page and ≥ 5 mm from every edge; ≥ 1 mm completely empty band between any two
   systems; staff height 5.5–8 mm; PDF exactly A4. Soft flags are recorded only: `staves_bridged`,
   `tight_systems`, `strip_inexact`, `overfull`.
7. **Round trip**: the pre-completion page texts (kept in `meta.json`) are joined back after the
   prefixes, `$` and repeat moves are removed. The result must equal the source measure by
   measure, or the unit fails.
8. **Retries**: if systems touch, the unit is re-laid with `staffsep` 60 / 76 / 92 pt. Next come
   wider pagination slack (1.2 cm), then no slack, then scale 0.68 (variants in `build.py`).
   Units that still fail are moved to `_rejected/`, with the reason in `qa_report.md`.

## Output

```
processed_pairs/
  manifest.jsonl     one record per unit: ids, source path + sha256, status, render settings,
                     attempts, per-page measure range, systems, bars per system, QA details
  manifest.csv       one row per page (quick filtering)
  qa_report.md       totals, variants, soft flags, every rejected unit with its reason
  R00001/page-001.pdf, page-001.abc, … , meta.json (pre-completion page ABC + undo records)
  _rejected/         best failing attempt of rejected units, for inspection only
```

## Provenance

`svg_layout.py` and `boundary.py` are copied from `Ma/pdf2abc/src/pdf2abc` (commit 3c25b88e).
`parse_abc` / `split_measures` in `abc_pages.py` come from pdf2abc `page_dataset.py`. Changes
are marked in each module's docstring.

## Known limits

- **Measures longer than one line** (cadenza-like, e.g. Beethoven op120/31): abcm2ps breaks
  inside the measure, which bar-level `$` cannot express. These units are rejected.
- **Engraving quality is abcm2ps'**: dense multi-voice or cross-staff passages can have touching
  beams or heads inside one system. Those pages carry the `staves_bridged` soft flag.
- **No page numbers, measure numbers or titles are printed.** Continuation pages show the time
  signature again, and their page ABC carries `M:` too, so they stay consistent.

## Source layout (2026-11-13)

The gold `NN-full.abc` now carry `$` at the **real** system breaks (`scripts/layout/`):

```bash
cd omr_agent/scripts
# 1. map source system breaks onto the gold ABC (fapvar conda env: abctoolkit + NotaGen gate)
conda run -n fapvar python -m layout.source_breaks --gold ../data/Romantic/full_abc \
    --fapvar ../../Audio2PianoScore/fapvar --collections RomanticGold TAVERN --write \
    --manifest ../data/Romantic/full_abc/layout_manifest.jsonl
# 2. does that layout equal the raw PDF's? (base Anaconda, PyMuPDF)
python -m layout.pdf_check --raw ../../Audio2PianoScore/fapvar/data/RomanticGold/raw \
    --manifest ../data/Romantic/full_abc/layout_manifest.jsonl
# 3. pairs
python -m make_pairs.build --src ../data/Romantic/full_abc \
    --out ../data/Romantic/processed_pairs --prefix R --workers 12
```

- **Breaks from the source.** RomanticGold breaks come from the MusicXML slice's `<print new-system/new-page>` (MuseScore export). TAVERN slices lost them, so each slice is aligned into the whole-work Sibelius export from `tavern_index.csv`. Every break is verified bar by bar: the alignment is DP over per-bar pitch multisets, octave-blind for 8va, and both bars at a break must have similarity ≥ 0.75. Otherwise the file is left unchanged and gets `layout_source=none`. A rewrite only moves `$`: the text with `$` removed is byte-identical to the original, and the NotaGen gate still passes.
- **How the build uses them.** Units with a source layout never change their systems. The build tries in order:
  1. source page breaks (`page_layout=source`);
  2. abcm2ps page filling (`reflowed`);
  3. smaller scale, 0.70 or 0.66 (staff height ≥ 5.5 mm);
  4. if a source system is still too wide, abcm2ps adds breaks inside it while keeping every source `$` (`abcm2ps-split`).
- **Extra hard check.** `layout_match` requires the rendered systems and bars per system to equal the `$` layout.
- **Fixes made in this pass:**
  - `svg_layout.py` and `layout.repeat_dots` now map coordinates through `<g transform>`. abcm2ps wraps any scale other than 0.75 in `scale(f)`, so earlier geometry at 0.68 was unscaled. All v1-accepted units were at 0.75, so v1 is unaffected.
  - The repeat sign of a page prefix now goes before the carried state fields.
