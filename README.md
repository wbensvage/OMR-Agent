# omr_agent

Verifiable long-horizon piano OMR, sharing a rule/verification foundation with Paper D.
The current research plans are [Paper A](<paper A.md>) and [Paper D](<paper D.md>).
Existing code implements local feasibility probes; the complete planned system is
still under development. Historical probe numbers are distinct from A-E*/D-E*.

For a fresh clone, environment setup, asset handoff and collaboration conventions,
start with [CONTRIBUTING.md](CONTRIBUTING.md). Engineering boundaries, local history
and validation are described in [docs/engineering.md](docs/engineering.md). Data, weights, model checkouts and raw
run artifacts are distributed separately; cloning Git alone does not reproduce the
historical experiments.

## Run locally

Use the independent `omr_agent` conda environment. From this repository in PowerShell:

```powershell
conda activate omr_agent
$env:PYTHONPATH = Join-Path (Get-Location) src
python scripts/freeze_splits.py
python -m pytest -q --disable-warnings -p no:cacheprovider
python scripts/run_exp.py E1_syn
python scripts/run_exp.py E4
python scripts/run_exp.py E5
python scripts/run_exp.py E4_structure
python scripts/run_exp.py E5_full
```

Shared defaults are in `configs/paths.yaml`; copy `configs/paths.local.example.yaml`
to ignored `configs/paths.local.yaml` for machine-specific overrides. Work-level splits are frozen and cannot
be silently overwritten. Phase 1 never reads test page contents. Each run saves config,
raw rows and metrics under `runs/`; new runs also preserve source snapshots, dataset/split
hashes, tool hashes and exact installed package versions, including for an uncommitted checkout.

The error metric includes note duration and tie endpoints but is not OMR-NED and does
not measure all notation. E1-syn is a controlled uniform stress test, not a real-model
error distribution. E4 initially covers four toolchain repair rules only. E5 covers
missing continuation K/M/L/clef fields with correct previous-page transcriptions;
it does not reconstruct missing ties/slurs or undo artificial page completions.

The minimal environment exposes experimental reward components, not a validated scalar
music-accuracy reward. External models belong in isolated environments and are invoked
through subprocesses. Weights, generated outputs and external checkouts stay out of Git.

## Real-output probes

```powershell
python scripts/prepare_real_subset.py
python scripts/run_models.py copista
python scripts/run_models.py homr
python scripts/run_exp.py E1_real
python scripts/run_exp.py E2
python scripts/prepare_rokot_systems.py
python scripts/run_exp.py E3
```

Model dependencies live in `.envs/{copista,homr,rokot}`; exact dependency locks are in
`configs/requirements-*-lock.txt`. Public model revisions, licenses and weight hashes
are recorded in `third_party/VERSIONS.md` and `weights/*/SHA256.json`. The 2080 GPU
uses fp16 inference (native bf16 is unavailable). No Legato weights were downloaded.

E1-real default config evaluates the two copista sizes. Add homr explicitly through
the config/override once its predictions are ready; missing outputs are counted as
full errors, not silently dropped. The actual sampling probe E3 uses 24 first-system
crops, 4 candidates each; it is not a full-page rokot benchmark.

Final feasibility findings: `records/C_validation_results.md`; protocol and raw run
index: `records/experiments.md`. Completed standalone page pairs cannot establish recovery
of boundary marks which their independent rendering removed.
