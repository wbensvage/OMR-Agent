# omr_agent — Master record

Records the project's key milestones and decisions. Details go in the sub-files:

| File | Contents |
|---|---|
| [data_memory.md](data_memory.md) | Data: sources, layout, processing tasks, verified facts |
| [model_memory.md](model_memory.md) | Model: routes, experiments, results |
| [abcstd_memory.md](abcstd_memory.md) | The ABC standardisation system (code / skill / rule / guideline): roles, positioning, things to watch when moving it over |
| [contributions.md](contributions.md) | Contribution assessment (novelty / evidence / feasibility / risk), living document |
| [related_work.md](related_work.md) | 37 related-work entries: methods, data, resources, A/D relationships, comparison plans and adapter status (rewritten 2026-11-15) |
| [learnt.md](learnt.md) | What we learned from outside: related work (especially **Legato**), tools, pitfalls |

## Project goals
- Main line: piano score PDF → page-level OMR → page ABC → agent checks / repairs / stitches → full-score ABC + rendered PDF.
- Outputs: course final project (verifiable environment + harness + long-horizon agent + self-judge); dataset paper (ACM MM / NeurIPS D&B 2027); method paper (ACM MM / ICLR, etc.); course report.

## Draft contributions (to be confirmed; see learnt.md for the Legato comparison)
- a. We collected the problems common in real piano scores that stock xml2abc can't handle, and built code / rules / skill / guidelines that fix piano ABC automatically. **Needs verification: that Legato and other existing work really can't handle these.**
- b. An agent approach that can run OMR on piano scores of any length.
- c. A large improvement in piano OMR accuracy.

### Verification status (2026-11-13)
- a: **partly holds** (learnt.md §"Verifying contribution a" F). Stock xml2abc keeps note-level semantics well (F1 ≥ 0.979), but it often outputs ABC that downstream tools reject or misread: 9.4% of Legato's released PDMX-Synth test labels raise abcm2ps errors (20.9% of grand-staff scores). Some of our rules are convention choices, not fixes, and must be reported separately in the paper. The voice-count hypothesis is still being checked (legato_vs_gold.md, in progress).
- b: partly covered by Legato 2 (system-by-system, any length, rule-based merge, no verifier) and 2604.20522 (rule evaluator + agent, for annotation). Not covered: verify / repair while transcribing, cross-page state, RLVR (related_work.md).
- c: has to be shown by experiment.

## Milestones
| Date | Event |
|---|---|
| 2026-11-12 | Project created. Reviewed the two predecessor projects (Ma/pdf2abc, Audio2PianoScore/fapvar). Defined the data tiers: Romantic / PDMX / private |
| 2026-11-12 | Copied the 722 gold NN-full.abc files (RomanticGold 466 / 37 works, TAVERN 256 / 24 works) to data/Romantic/full_abc |
| 2026-11-12 | Started building data/Romantic/processed_pairs (page PDF + page ABC + manifest) |
| 2026-11-12 | Research: MuSViT baselines, Legato, scaling estimate → model_memory.md / learnt.md |
| 2026-11-13 | Legato-vs-gold comparison done (legato_vs_gold.md); contributions reorganised to v2 for A-tier venues (contributions.md) |
| 2026-11-13 | Local C feasibility probes complete: 273 real-model page outputs, 96 actual sampled system candidates; current H1/H3 reward gates unmet, boundary-data limitation identified → C_validation_results.md |

## Open questions waiting on the user
- Data location (paths differ across remote environments): to be discussed.
- Compute: a server will be available later; for now we only stockpile code routes.
- ~100 more gold works on the pdf2abc side (one-page real scans, voice + piano): ABC not yet available. Proposed: keep them as a separate real-scan test set (awaiting confirmation).
