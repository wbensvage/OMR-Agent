# OMR-Agent / Paper D

我们整理和验证乐谱数据，并为长篇乐谱转写研究提供工具。新成员按这个顺序开始：

1. **[Paper D任务总入口](<docs/paper_d/paper D tasks.md>)**：目标、Stage 1背景、数据来源与两人分工。
2. **[Part 2实施指南](<docs/paper_d/paper D stage 2 part 2.md>)**：新成员的工作顺序和验收。
3. **[数据使用说明](<docs/paper_d/paper D data guide.md>)**：下载、解压、核验和首个可运行任务。
4. **[数据包索引](docs/paper_d/PACKAGE_INDEX.md)**：实际ZIP、大小、SHA、数量、用途和依赖。
5. **[Part 1职责](<docs/paper_d/paper D stage 2 part 1.md>)**：规范、核心处理与整体统筹。

Git提供代码、文档和合成测试；真实数据ZIP由协调者通过网盘另发，模型权重另取。团队轻量入口无需GPU或第三方Python依赖：

```powershell
python -S scripts/paper_d_team.py --help
```

具体可复制命令见数据使用说明。**新成员不要先运行下面的历史 `freeze_splits` 或 `run_models` 命令来初始化。**

完整库安装与协作见 [CONTRIBUTING.md](CONTRIBUTING.md) 和 [工程说明](docs/engineering.md)。原Paper A/D方案作为背景保留，当前团队任务以新的任务入口和Stage 2验收记录为准。

## Paper A：三人、两阶段执行

从 [Paper A执行入口](docs/paper_a/README.md) 开始。三位成员分别负责环境/执行/独立评价、诊断反馈、音乐状态/决策/策略训练；每位成员有独立开工指南，两个stage贯穿同一模块。v2包含9份Markdown、可移植的185项知识处置种子及25项/100分任务基线；[知识修订与接入](docs/paper_a/knowledge_integration.md)明确D/A共享代码分工，对应高级机器学习final project的环境、harness、训练和self-judge闭环及课程交付。

人话说明见 [tmp_paper_A.md](tmp_paper_A.md)。成员成果在用户指定的 **paper A stages** 统一合并、集成与验收；历史Paper A方案保留为背景。

## 历史试验入口：复现旧实验时再看

以下保留前序开发实验的命令和局限；它们不构成新成员开工步骤，也不描述Stage 2当前进度。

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
