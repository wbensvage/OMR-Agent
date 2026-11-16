# C feasibility validation — 2026-11-13

首轮本机可行性验证已完成。当前版本的 self-judge 尚未通过 H1/H3，完整 H5
受独立页数据丢失边界信息的限制；优先完善音乐结构比较和连续页基准，再考虑 RLVR。

Status: all fixed local probes complete, including 273 genuine page predictions,
96 actual rokot candidates, community metrics and constructed reward counterexamples.
These are scoped feasibility results, not proof of all Paper A contributions.

## What is supported so far

| Question | Validation evidence | Interpretation |
|---|---|---|
| H1: reference-free signal tracks true error | Symbolic on three page models: rho .505 / AUROC .600; current combination on actual rokot pools: rho .062 / AUROC .624 | Overall gate not met. Global correlation is insufficient evidence for candidate selection. |
| H2: cross-engine representation | Pixel rho .095 vs visual-symbol proxy .348; difference CI .026–.490 | Specific symbol proxy is better across these two engines, but absolute signal remains weak. |
| H3: actual best-of-N | N=4 fixed combination recovers 10.8% event-metric oracle gain / 33.1% OMR-NED gain | Proposed >=50% point gate not met. Intervals are wide; this is not a universal rejection of the approach. |
| H4: executable repairs | 317 compatibility injections + 135 R51 structural injections recovered exactly; 274 unique clean pages unchanged | Works for these targeted subsets. Does not establish general structural repair or <=1% population damage. |
| H5: full boundary recovery | Header omissions >=99.3%; original boundary ties only 1/32 recovered in val full-score join | Full H5 is not supported by current standalone-page data. |

All intervals are work-cluster bootstrap (500 resamples); dev/val are observed,
test page contents remain untouched. Inputs here are independently engraved synthetic
pages (Verovio), not certified real-scan pairs or the 70 MuseScore PDF candidates.

## Three findings that change the next implementation priorities

1. **Validity and accuracy need different evidence.** Syntactically valid pitch,
   accidental and tie omissions are nearly invisible to the symbolic judge. Real
   within-page ranking is substantially weaker than global correlation.
2. **The adapter is part of the measured system.** Of 48 validation copista candidates,
   32 preserve event semantics exactly through XML→ABC→XML; one becomes unreadable.
   Mean conversion drift .0584 is not the same as a .0584 increase in error: mean
   native event error .1801 becomes .1894 after conversion. Both are reported.
   On the lossless subset, symbolic rho is .405 with a wide interval. Homr has .1925
   mean strict event drift in val; inspection of dev cases found empty zero-content
   measures removed by the converter, shifting later measure indices. This is not
   equivalent to losing that fraction of notes. The diagnostic is sensitive to
   representation/segmentation changes, not an authoritative semantic loss metric.
   All-three-model adapted OMR-NED rho is .352 and within-page ranking is .500.
3. **Independent page labels erase some long-range information.** The full-score
   negative control has only .12% mean event error in val yet retains just 1/32
   matched same-staff cross-page ties. Overall error can conceal boundary failures.
   Existing page-completion undo records are evaluation oracles, not inference inputs.

## C1/C2/C3 status

- C1: minimal multi-page reset/step environment, explicit state, proposal/repair/accept
  actions and decomposed experimental rewards implemented. A real registry action
  improves the real toolchain judge in an integration test. Reward accuracy is not
  established merely because the interface runs.
- C2: shared registry exports four compatibility operators and a conservative R51
  duration operator. State tracks K/M/L/clef and handles independent-page staff
  prefixes. Header carry works; lost marks and unknown voice mappings are unresolved.
- C3: symbolic judge, cross-engine pixel baseline, visual-symbol proxy and fixed
  combination implemented and tested. The visual proxy is a bag of detected
  symbols/attributes, not a full graph of musical events. Current reward is not ready
  for direct RLVR optimisation.

## Actual best-of-N (E3)

24 first-system crops, one/work (12 dev, 12 val), 4 candidates each: greedy + 3 samples.
All 96 generations completed, one validation candidate hit the 1,200-token limit and
remained counted. Validation has 3.67 distinct texts/pool on average, but only 4/12
systems have any oracle improvement over greedy. No scoring weights were fitted.

| Val N=4 method | Mean event error | Mean OMR-NED |
|---|---:|---:|
| Greedy baseline | 26.293% | 38.585% |
| Symbolic selection | 27.951% | 39.211% |
| Visual-symbol selection | 25.386% | 37.552% |
| Fixed equal-weight combination (primary) | 26.073% | 38.014% |
| Oracle (evaluation only) | 24.265% | 36.861% |

Primary recovered gain: event .108 [−.234,.882], OMR-NED .331 [−.451,.832]. Visual
alone is promising but unstable: event .447 [0,1], OMR-NED .599 [−.255,.976]. Its NED
point value must not be substituted post hoc as a successful primary outcome.
More samples did not give monotonic improvement: the combination is worse at N=2.
Gain fractions can be very negative when the oracle denominator is tiny; raw error
differences and the complete curves are retained for interpretation.

On all 48 validation rokot candidates, the combination has rho .062, AUROC .624 and
within-pool ordering .632. Visual alone has rho .411, AUROC .864 and ordering .772;
the intervals are wide. This reinforces the need for a stronger calibrated signal,
rather than treating symbolic consistency as accuracy.

[Validation best-of-N curve](../runs/E3_audit/20261113-170041_nogit-dirty/best_of_n.png).
Shading is the combined mean-error work-bootstrap 95% interval (12 validation works).

## Constructed reward loopholes

Three deliberately constructed examples, not a prevalence estimate:

| Candidate | True event error | Symbolic error score | Visual-symbol distance |
|---|---:|---:|---:|
| Correct transcription | 0 | 0 | 0 |
| Replace all notes with rests | 1 | 0 | 1 |
| Change clef + transpose notes to preserve staff positions | 1 | 0 | 0 |

The visual signal blocks the crude deletion shortcut, but the current representation
omits clef/key interpretation and can certify completely wrong pitches as a perfect
match. A zero combined score therefore cannot serve as a correctness certificate.
This is a direct obstacle to using the current reward for RLVR.

## Next implementation priorities

1. Upgrade visual comparison to ordered musical structure: clef/key-conditioned
   absolute pitch, durations/onsets, staff/voice assignment and boundary events;
   maintain layout invariance and explicit abstention/uncertainty.
2. Build continuous-page episodes with original boundary marks and state. Keep
   standalone page labels for page OMR, and do not give generation undo metadata
   to the inference agent. The current independent-page images erase needed evidence.
3. Audit conversion/normalisation against source semantics, separating empty-measure
   representation changes from actual lost/changed music.
4. Re-register the next judge version, develop on dev/observed val, then use the
   reserved test only for final confirmation. Do not tune weights on this val result
   and describe it as a fresh successful test.

## Reproducibility

Protocol and run index: [experiments.md](experiments.md).
Phase 1 details: [C_validation_phase1.md](C_validation_phase1.md).

- E1-syn primary: `runs/E1_syn_crossstaff_fix/20261113-150757_nogit-dirty/`.
- E1-real copista: `runs/E1_real/20261113-161530_nogit-dirty/`.
- Conversion audit: `runs/E1_real_audit/20261113-162711_nogit-dirty/`.
- Homr E1-real: `runs/E1_real_homr/20261113-164625_nogit-dirty/`.
- All-three-model audit: `runs/E1_real_audit/20261113-165439_nogit-dirty/`.
- E2: `runs/E2/20261113-153051_nogit-dirty/` (also `finish_snapshot/`).
- Compatibility E4: `runs/E4/20261113-145756_nogit-dirty/`.
- Structural E4: `runs/E4_structure/20261113-161729_nogit-dirty/`.
- Header E5: `runs/E5/20261113-150019_nogit-dirty/`.
- Full-score negative control: `runs/E5_full/20261113-162457_nogit-dirty/`.
- Actual E3: `runs/E3/20261113-161855_nogit-dirty/`.
- E3 audit/curves: `runs/E3_audit/20261113-170041_nogit-dirty/`.
- Reward counterexamples: `runs/C3_reward_counterexamples/20261113-170111_nogit-dirty/`.

Source/config snapshots, input hashes, tool/model hashes, external commits and exact
environment locks are retained. The repository has no commits yet; run snapshots
provide the immutable executable record. Pretrained models' overlap with public
score sources is unknown, so these are feasibility probes, not leakage-certified
benchmark scores or leaderboard claims. OMR-NED summaries are page/system macro means.
The local event metric omits voice identity, slurs and directions; musicdiff AllObjects
does not enable its optional Voicing comparison. Structural conclusions are limited
to the explicitly tested operators and boundary events. The 70 candidate real-PDF
pairs remain an expansion step after the reward representation and boundary-data
issues are addressed; this run does not establish real-scan generalisation.

28 regression tests passed. Main package is installed editable in the dedicated
omr_agent environment. Rokot's 96 generations used 2,320 s total generation time,
peak allocated GPU memory 4.53 GB; no quantisation or Legato weights were used.
