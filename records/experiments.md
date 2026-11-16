# C1–C3 local validation protocol

Registered 2026-11-13 before the first successful experiment run. Exploratory code
debugging is not a hypothesis test. No weights have been downloaded.

## Hypotheses and gates

| ID | Experiment | Proposed success criterion |
|---|---|---|
| H1 | E1-syn, then E1-real | validation Spearman >= .5, error/no-error AUROC >= .8; within-page ranking >= .75 is an additional engineering gate |
| H2 | E2 | symbolic-feature image comparison has higher correlation than pixel comparison across engraving engines; report paired work bootstrap CI for the difference |
| H3 | E3 | judge-selected best-of-N recovers >= 50% of oracle improvement over the fixed baseline; undefined if oracle has no improvement |
| H4 | E4 | targeted structural violations decrease; damage <= 1% of clean inputs; report repair coverage, abstention, and work-cluster CI |
| H5 | E5 | >= 90% recovery of injected, observable cross-page state errors; also report damage and unsupported/ambiguous cases |

Thresholds are proposed feasibility gates, not established scientific standards.
Report estimates and confidence intervals, including failures; do not tune on val/test.
Only dev can inform changes. Test remains untouched during Phase 1.

## Data and interpretation

- Frozen whole-work split: `splits/romantic.json`, deterministic seed 20261113,
  60/20/20 dev/val/test by composer/work. All sections/variations/pages stay together.
- E1 excludes Mozart/k488 and Samuel Kubik/dk29 pending octave-clef fixes.
  Other existing defects remain possible; references are not source-certified.
- Stage 1 measures *injected* errors relative to the page ABC, not real scan OMR accuracy.
- Corruptions are uniform controlled stress tests, NOT an empirical real-model error distribution.
  Real distribution calibration requires Stage 2 outputs.
- Error metric: event multiset symmetric difference / total events, including measure,
  onset, staff, spelled pitch, grace, duration, and tie endpoints. This is a local metric,
  not the community OMR-NED. Directions, slurs, voice identity require separate metrics.
- Invalid/unreadable candidates receive maximal event error. Ineffective edits are reported.
- Judge never receives gold. Gold is used only by evaluator / synthetic error generator.
- Clean-page false alarms and per-family detection are mandatory. A nonzero clean score
  is disagreement with the reference, not proof the reference is correct.
- Work-cluster bootstrap: 500 resamples, fixed seed. Larger score means more error evidence.
- Preserve config, selection, page hashes, candidate text, edits, raw checks, and metrics.
- E4: targeted rules only; semantic preservation checks are distinct from structural recovery.
- E5 must not read page-generation undo metadata as its inference input. Metadata-based
  reconstruction is an oracle/data integrity test, not evidence for C2.

## Phase order

0. package/config/data/toolchain fixtures and regression tests.
1. E1-syn, E4, E5. No model downloads.
2. List download sizes/licenses/hashes before obtaining copista/homr/rokot weights;
   isolated conda environments, subprocess adapters. Hardware feasibility still to be measured.
3. E1-real/E2/E3 on independent-engine inputs (MuseScore/Verovio).

Same-engine renders cannot establish H2. Synthetic H1 does not establish real H1,
and an environment interface alone does not establish a useful reward or trained agent.

## Runs and conclusions

Failed first smoke attempt: Windows sandbox denied multiprocessing named-pipe creation;
no metrics produced. Retried outside sandbox with identical code/data.

| Run | Scope | Status |
|---|---|---|
| E1_syn/20261113-144911_nogit-dirty | 46-page smoke, reduced variants | complete; exploratory |
| E1_syn/20261113-145733_nogit-dirty | 274 pages / 46 works / 6,988 variants | complete; superseded only for cross-staff duration accounting |
| E1_syn_crossstaff_fix/20261113-150757_nogit-dirty | same candidates, same weights, corrected part/voice duration grouping | complete; primary synthetic H1 result |
| E4/20261113-145756_nogit-dirty | 274 clean inputs and 317 targeted corrupted inputs | complete; four compatibility rules only |
| E5/20261113-150019_nogit-dirty | 485 actual continuation boundaries | complete; omitted header state only |

### Bug correction after initial E1 (no tuning)

Inspection found voice durations were grouped by staff, incorrectly penalising a
voice that crosses staves. Corrected to part/voice grouping; regression fixture added.
`scripts/rescore_e1.py` reused all 6,988 candidate texts, unchanged ground-truth errors,
weights and other checks. Only bar_dur and its aggregate score changed (774 rows).
Both original and corrected runs are retained. Dev/val are now observed; later
iterations are development evidence, not a fresh untouched confirmation set.

### Phase 1 conclusion

H1 overall NOT met by symbolic judge alone: corrected val rho=.512 (CI .409–.630),
AUROC=.692 (.658–.735), within-page ranking=.765 (.749–.780). Nonzero scores on
25% of uncorrupted val references; not proof those references contain errors.
Pitch-step detection 6.25%, accidental and tie-drop detection 0%.

H4 supported only for the four targeted compatibility rules: all injected cases
recovered exactly, all 274 clean pages unchanged. Rare rule coverage is tiny
(S24: only 4 pages total). Zero empirical damage does not establish <=1% population
damage; audit.json includes a conservative zero-failure work-level upper bound.

H5 supported only for missing K/M/L/clef fields with correct history. 485 actual
boundaries, 5 corruption conditions each; 4 failures across 2 boundaries, all due
to explicit abstention on divergent voice states. No body edits and no clean-input
changes. Missing ties/slurs, wrong explicit fields, voice remapping and cumulative
recognition errors remain unvalidated.

Full findings: [C_validation_phase1.md](C_validation_phase1.md).

### Stage 2 preparation

Frozen 92 selected dev/val pages (2/work); 91 fit a single Verovio page. One render
failure is retained in the manifest, not silently replaced. Verovio 6.4.1;
SVG rasterisation required nested-viewBox flattening, explicit strokes and removal
of nonprinting editor placeholders, checked against an isolated native Edge render.
Raw MuPDF conversion was invalid and was never used for model inference.

Copista weights downloaded (about 131 MB), pinned and SHA256-verified. External
source commits in third_party/VERSIONS.md. Separate workspace conda environment.
RTX 2080 lacks native bf16; detector autocast shim uses fp16, recorded in each status.
Torch/cu118 + dependencies require about 2.9 GB download in addition to model weights.
At this preparation checkpoint, real-model results, H2 and H3 were still pending;
completed outcomes are recorded below.

### E2/E3 concrete probe definitions (fixed before seeing their results)

- E2: one selected independent-Verovio page per dev/val work (46 total), clean plus
  4 same-family edits for pitch-step, accidental, duration, drop-note, drop-barline.
  Candidate images use abcm2ps. Same-engine control uses the clean abcm2ps image.
  Pixel baseline is ink-box-normalised symmetric chamfer distance. Symbol proxy is
  a copista-28m visual-symbol multiset (confidence >=.3), including note staff position,
  dots and grace attributes; excludes layout/meter/clef repeat tokens. This is an
  initial representation probe, not a complete musical symbolic comparison.
  Paired work-bootstrap CI for rho(symbol)-rho(pixel). No thresholds fitted.
- E3: first-system crops from 12 dev works and all 12 val works, exact SVG/MEI/ABC
  measure alignment required. Reference is boundary-completed for evaluation only.
  This is a system-level feasibility test, not full-page/full-score validation.
  4 actual rokot candidates: greedy then 3 samples (temperature .7, top_p .95),
  seeds fixed, max_new_tokens 1200; truncated/failed outputs remain counted.
  Pools N=1/2/4 include greedy as candidate 0. Primary score is fixed equal-weight
  symbolic+visual distance; both individual signals are reported as ablations.
  Ties choose the earlier candidate. Gain fraction is ratio of aggregate mean
  improvement to aggregate oracle improvement (not mean of per-page ratios).
  Undefined when oracle has no improvement. Report cluster bootstrap CI.
- E1-real AUROC for any error is undefined if every natural output contains an error;
  report this rather than adding gold references as if they were model outputs.
  Raw XML error and XML->ABC->XML drift are reported separately.

### Additional diagnostic experiments

- E4_structure / 20261113-161729_nogit-dirty: R51 (narrow S17) uses agreeing visible
  peer voices to repair one invisible-rest bar. No gold supplied to repair. Both
  abc2xml readers must preserve pitched events. 135 injected cases recovered exactly
  (93 dev / 42 val); 274 clean inputs and 135 visible-rest controls unchanged.
  Disagreeing peers, tuplets, unsupported spellings and boundary bars abstain.
  abc2xml may omit all-x voice-bars, so converted-XML checks alone miss these errors.
- E5_full / 20261113-162457_nogit-dirty: negative control joins completed standalone
  page labels without undo metadata and evaluates against full source ABC. 322
  multi-page sections, no measure-count mismatch. Same-staff cross-boundary ties:
  dev 2/37 recovered, val 1/32 recovered. Complete H5 is NOT established; header
  recovery must not be presented as recovery of missing boundary marks. The present
  independently rendered page pairs discard information required for this test.
- E1_real / 20261113-161530_nogit-dirty: 182 genuine copista outputs, all scored;
  val event rho .606, AUROC .761, within-page ranking .568. Community OMR-NED rho
  .448. Conversion mean drift .0584; 1 val candidate unreadable after conversion.
  Secondary conversion audit: E1_real_audit/20261113-162711_nogit-dirty. Native XML
  errors are distinct from errors after conversion; no adapter tuning on val.
- E2 / 20261113-153051_nogit-dirty: initial H2 proxy probe complete. Val cross-engine
  pixel rho .095, symbol-proxy rho .348, difference .252 (work CI .026–.490).
  Same-engine pixel rho .584. Supports this specific representation comparison;
  symbol proxy is still weak in absolute terms. Finish code snapshot saved separately.
- Rokot hardware smoke: 264 tokens in 25.8 s, peak allocated GPU memory 4.40 GB;
  native full fp16 inference on RTX 2080 (no quantisation). Its inline [V:] profile
  required lossless voice-text support; both-reader semantic regression added.
  Copista CPU/GPU environments use verified OpenCV 4.13.0.92 due stalled full-wheel
  HTTP responses; official PyPI range download and SHA256 verification preserved.
- All three page models completed 91/91 outputs each (273 total), no inference failures.
  Copista 28m/2m inference sums 212/204 seconds; homr CPU 1,516 seconds.
  Homr E1-real: 20261113-164625_nogit-dirty; all-model audit:
  E1_real_audit/20261113-165439_nogit-dirty. Val event rho .505, AUROC .600,
  within-page ranking .530; adapted OMR-NED rho .352, ranking .500.
  Community metric coverage 273/273. Homr strict event drift is .1925 in val;
  dev inspection shows removal of spurious empty measures changes indices. Do not
  interpret strict drift as the fraction of lost notes or as an authoritative
  semantic-loss measure.
- E3/20261113-161855_nogit-dirty and E3_audit/20261113-170041_nogit-dirty complete:
  96/96 generated, one truncated; validation only 4/12 pools oracle-improvable.
  Primary N4 combination: event error .26293→.26073, oracle .24265; gain fraction
  .1084 (CI −.234,.882). OMR-NED .38585→.38014, oracle .36861; gain .3309
  (CI −.451,.832). H3 point gate not met. Visual-only NED gain .5989 has CI
  −.255–.976 and is an ablation, not a replacement primary result. Combination
  validity on actual val pools: rho .0623, AUROC .6237, pair order .6316.
- Constructive reward audit C3_reward_counterexamples/20261113-170111_nogit-dirty:
  all-rest candidate has error 1 / symbolic 0 / visual 1; clef change + transposition
  preserving staff positions has error 1 / symbolic 0 / visual 0. No prevalence
  claim; demonstrates a loophole in the current fixed reward representation.
- All fixed local runs complete. Final assessment and limitations:
  [C_validation_results.md](C_validation_results.md). 28 regression tests pass.
