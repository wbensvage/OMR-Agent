# Engineering and source delivery

## Supported installation

This release is a **source checkout**, installed with `python -m pip install -e ".[dev]"`.
Run commands at the repository root with `PYTHONPATH=src` (Windows) or `src:.`
(POSIX). A standalone wheel is not the supported delivery format: configuration,
vendored converters, renderer formats and `scripts.make_pairs` live beside `src`.
The repository deliberately includes these runtime dependencies.

For Hugging Face dataset/Arrow loaders, install `.[dev,research-data]`.
Model environments remain separate; their version snapshots are under `configs/`.
External datasets, original PDF files, model weights and signed local receipts
are separate assets. The unit suite creates synthetic fixtures. Two original-score integration
cases skip explicitly when their separately supplied local assets are absent. Full historical experiments require their original assets.

## Code boundaries and reuse

| Location | Responsibility |
|---|---|
| `src/omr_agent/abc` | ABC parsing, spelling, tool wrappers and rendering |
| `src/omr_agent/data` | Intake, field comparison, provenance, policy and dataset adapters |
| `src/omr_agent/rules` | Rule registry, checks and repairs |
| `src/omr_agent/agent`, `judge`, `env`, `eval` | Search, judging, execution state and evaluation |
| `src/omr_agent/exp` | Historical experiment implementations |
| `scripts/make_pairs`, `scripts/layout` | Existing layout/pairing implementation used by library callers |
| `scripts/model_workers` | Separate model environment entry points |
| `scripts/pdmx_*.py` in Git | Maintained intake/layout/adapter entry points or tested compatibility code |
| `tests` | Synthetic unit and regression fixtures; no corpus download |

Pure field comparison and deterministic transforms remain functions. Objects
are appropriate for owned state, configuration and lifecycle; existing Rule,
ToolResult, environment and judge abstractions serve these roles. Adding a class
around every runner would not create reuse. New processing logic belongs in a
module with explicit inputs, not a dated report-writing script. CLI code should
parse arguments and call library functions. Avoid importing launchers from library
modules; `scripts.make_pairs` is an existing compatibility dependency, retained
until an independently tested migration can preserve all callers.

The two `pdmx_research_*` loader modules are historical receipt-bound interfaces.
Their SHA constants and fixed denominators are versioned checks, not tunable
configuration. Editing them requires a new compatible receipt and review. They
are not a generic current-data API. Formatting alone can invalidate their
normalized AST receipts. Current research execution stays in Stage 2 versioned
local directories; completed receipts keep their original bytes.

## Shared music semantics for Papers D and A

Paper D Stage 2 Part 1 owns shared ABC/reader semantics, versioned rule decisions,
deterministic checks/edits and their rollback contracts. Paper A consumes named
versions: P1 owns knowledge/task/execution/evaluation bindings, P2 owns runtime
diagnosis and applicability, P3 owns predicted state, decisions and policy learning.
The executable split and issue handoff are in
[`paper_a/knowledge_integration.md`](paper_a/knowledge_integration.md).

Review every inherited item; implement and validate the adopted scope. A guideline
or human workflow need not become an automatic edit. Specific-score conventions
must be revised, scoped, made optional or removed where inappropriate. Keep
objective octave, staff displacement and timing semantics accurate. Preserve
historical profiles and receipts; fix shared defects once in the owning module,
bind a successor version and add consumer evidence rather than copying parsers.
The portable A inventory contains reviewed decision seeds, not a runtime allowlist.

## Local history and Git scope

Dated scripts, progress writers and evolving research records remain at their
existing local paths and are ignored explicitly. They contain historical callers,
failed attempts and recovery evidence; naming alone does not make them safe to
delete. `pdmx_legato_token_audit_20261121.py` is a deliberate exception because the
unit suite directly imports its implementation. Data/output/runs/tmp directories
are local assets, not distributable source. `src/omr_agent/data` is source code
and is versioned. Existing tracked research documents remain in history.

Disposable Python bytecode caches were removed. Research source/receipts/logs
were preserved. Before this cleanup, source, scripts, tests, configuration,
records, converter code and the Git index were backed up with file hashes in
`.local/repository_cleanup_20261124/`. This ignored recovery archive is local.
The same directory contains the per-file classification and validation logs.

## Validation and recovery

Run `python -m pytest -q --disable-warnings -p no:cacheprovider`. CI runs this
suite from a clean source checkout on Python 3.11 and 3.12 with the renderer
installed. CI configuration is not evidence of a completed remote run.
The repository review also validates an export of the exact Git index without
local data, outputs, ignored scripts or personal path overrides.

The 2026-11-24 changes bound abcm2ps execution time, preserve layout validation
under `python -O`, and allow an explicit renderer runtime directory. Layout QA accepts an injected
rasterizer instead of copying and executing its own function source. Default
Windows runtime lookup is retained when the historical MSYS directory exists.
These changes do not migrate old frozen receipts: future executions involving
changed source must bind its new SHA. Previous results keep their original
meaning and original source hashes.

Use `git revert <cleanup-commit>` to reverse the committed cleanup. For local
uncommitted state, restore specific files from the pre-cleanup ZIP; do not unpack
its saved Git index over ongoing work. Research assets were not moved or deleted.
A change is accepted only after the synthetic suite and exact-tree review pass;
corpus-level musical validity remains a separate research evaluation.
