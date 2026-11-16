# C validation: Phase 1 results (2026-11-13)

This is the Phase 1 checkpoint. Completed real-output experiments and final local
assessment are in [C_validation_results.md](C_validation_results.md).

## Decision

The current symbolic judge is useful as a structural constraint, but is insufficient
as a standalone transcription-accuracy reward. H1 is not met overall. A small set of
deterministic compatibility repairs and observable continuation-state carry work in
controlled tests. This does not yet validate the complete C1/C2/C3 research claims.

## Synthetic judge (E1-syn)

274 pages, 46 whole works (202/34 dev, 72/12 val), 6,988 candidates including clean
references. Frozen partitions, uniform controlled corruptions. No threshold/weight
fitting. Known octave-clef works quarantined. No model weights needed for this phase.

| Metric | Dev | Val | Proposed gate |
|---|---:|---:|---:|
| Spearman | .459 [.398,.530] | .512 [.409,.630] | >= .5 |
| Error/no-error AUROC | .654 [.628,.682] | .692 [.658,.735] | >= .8 |
| Within-page ordering | .770 [.760,.778] | .765 [.749,.780] | >= .75 |
| Uncorrupted references with score > 0 | 31.7% | 25.0% | report |

Brackets are 500-resample work-cluster bootstrap 95% intervals. Main H1 gate fails
because AUROC is below .8. Ranking meets the point gate but its val interval crosses .75.

Val single-edit detection (score higher than the same page's clean baseline):

| Error | Detection |
|---|---:|
| Pitch step | 6.25% |
| Octave | 11.1% |
| Accidental | 0% |
| Duration | 59.0% |
| Drop note | 45.8% |
| Insert note | 83.3% |
| Drop barline | 100% |
| Insert barline | 97.1% |
| Drop tie | 0% |

These describe this injection distribution, not actual OMR error prevalence. The
judge can miss musically plausible mistakes. Reader agreement is tool consistency,
not correctness against the input image. Nonzero clean scores can reflect legitimate
notation, reference defects or heuristic false positives.

An implementation bug split a cross-staff voice's duration by staff; it was corrected
to part/voice grouping. Only that check was recomputed, preserving original candidates,
weights and results. This correction raised val rho from .430 to .512 but did not
resolve the main blind spots. Dev/val have been observed; subsequent work must not
describe them as untouched confirmation data.

Primary: `runs/E1_syn_crossstaff_fix/20261113-150757_nogit-dirty/metrics.json`.
Original: `runs/E1_syn/20261113-145733_nogit-dirty/metrics.json`.

## Repair operators (E4)

R21 unsupported courtesy decoration; S21 tie/slur order; S22 slur/decoration order;
S24 tie/decoration order. Migrated from fapvar with protected quotes/comments/fields.
They repair toolchain compatibility, not arbitrary wrong musical content.

| Case | Dev n | Val n | Exact recovery |
|---|---:|---:|---:|
| R21 | 202 | 72 | 100% |
| S21 | 12 | 3 | 100% |
| S22 | 18 | 6 | 100% |
| S24 | 3 | 1 | 100% |
| Clean | 202 | 72 | 100% unchanged |

All target violations removed; all repairs reached a fixed point. No event damage
observed. H4 is supported for these controlled transformations only. Inverse-rule
injections are a coverage test, not evidence of real-world error prevalence or
generalisation. The clean sample cannot statistically certify a <=1% population
damage rate, especially with work clustering and only 12 validation works.

Raw and audited results: `runs/E4/20261113-145756_nogit-dirty/`.

## Continuation state (E5)

485 actual page boundaries from dev/val, correct previous pages, independently omit
K, M, L, clefs, or all four. Evaluate restored headers against held-back original
page headers. No generation undo metadata is exposed to the operator.

| Condition | Dev recovery (333 boundaries) | Val recovery (152 boundaries) |
|---|---:|---:|
| K | 99.7% | 100% |
| M | 100% | 99.3% |
| L | 100% | 100% |
| Clefs | 100% | 100% |
| Mixed | 99.7% | 99.3% |

Four failures across two boundaries are conservative abstentions on inconsistent
voice states (Mozart K613; Brahms op35). Every music body remained identical and
every uncorrupted continuation page remained unchanged.

H5 is supported only for this omission subset. Explicit wrong vs genuine new fields
cannot be distinguished without visual evidence. Missing boundary ties/slurs,
ambiguous voice mappings, artificial page completions and accumulated model errors
are not solved by this test. The stitch implementation preserves observed boundary
ties/slurs and is checked against a continuous-score fixture; this is not evidence
that it can recover marks absent from the observations.

Results: `runs/E5/20261113-150019_nogit-dirty/`.

## Engineering and remaining work

18 regression tests passed, including duration/ties in the event metric, cross-staff
duration aggregation, protected text, repair fixed points, stitching, explicit state
changes, unknown-voice abstention, environment lifecycle, and rasterisation.
Run provenance includes source/config snapshots and hashes, package versions,
dataset/split/tool hashes; repository still has no commits, so snapshots are essential.

C1 has a minimal reset/step interface and decomposed experimental reward signals;
no claim of a trained or validated scalar-reward agent is made.

Next evidence required: E1-real, cross-engine visual comparison (E2/H2), actual sampled
candidate reranking (E3/H3), broader E4/E5 coverage and real boundary-error outputs.
