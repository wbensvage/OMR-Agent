# 数据下载后，怎样开始工作

先读[任务总入口](<paper D tasks.md>)。本文所有命令在 Git 仓库根目录运行。

2026-12-01更新的是main代码和交接说明；原v1四个开发ZIP没有换版，已有同SHA包直接复用。包的实际位置、依赖与尚未交付的大规模raw状态见[数据交付状态](DATA_DELIVERY_STATUS.md)。Part2当前具体准备工作见[M3推进说明](paper_d_stage2_part2_user_actions.md)；正式M3不是此次pull后的自动下一步。

## 一、准备代码和数据

1. 获取本次交付的 Git 版本。
2. 按[数据包索引](PACKAGE_INDEX.md)下载任务需要的 ZIP，包括其依赖包。
3. Python 使用 3.11 或 3.12。第一遍校验、浏览和加载试验只用标准库，不需要 GPU、模型权重或音乐工具。

网盘链接在协调者上传后填写。Git 中不存真实数据 ZIP。

首批四个ZIP合计约22 MB，可以一起下载；后续大数据包再按任务选择。Part 2成员也可以使用Paper A开发包里的Gold材料做数据加载和工具开发，不需要再复制一份。

```powershell
git clone --branch main https://github.com/wbensvage/OMR-Agent.git
cd OMR-Agent
python --version
python -S scripts/paper_d_team.py --help
```

已有仓库先保存自己的修改，再更新到交付版本。不要先运行历史 `freeze_splits` 或 `run_models` 来初始化。

按2026-11-25用户约定，本仓库只维护main。保存本地修改后获取最新代码：

```powershell
git switch main
git pull --ff-only
```

不新建topic分支。共享工作区由统一作者协调修改；独立审核只读新diff，审核通过后提交并同步main，不强推、不覆盖他人未提交修改。

## 二、解压到哪里

将各 ZIP 解压到同一个父目录，保留包内目录层级：

```text
D:/research_data/
└─paper_d_data/
  ├─<package_id>/
  │ ├─manifest.json
  │ └─assets/...
  └─<other_package_id>/...
```

例如 manifest 在 `D:/research_data/paper_d_data/example_v1/manifest.json`，下文的“包目录”就是 `D:/research_data/paper_d_data/example_v1`。

共同素材包与消费包并排放在 `paper_d_data` 下。索引列出依赖；不要只取 manifest、漏取素材。不同版本放不同目录，不覆盖在用数据。

## 三、第一次实际运行

把 `<package_id>` 换成索引中的真实包名；索引还提供每包可复制的命令。

```powershell
python -S scripts/paper_d_team.py verify "D:/research_data/paper_d_data/<package_id>"
python -S scripts/paper_d_team.py list "D:/research_data/paper_d_data/<package_id>"
python -S scripts/paper_d_team.py diagnose "D:/research_data/paper_d_data/<package_id>"
python -S scripts/paper_d_team.py smoke "D:/research_data/paper_d_data/<package_id>" --output "D:/paper_d_runs/first_run"
```

- **verify**：核对缺失、额外文件、大小、SHA、路径和依赖，回答“文件是否完整、版本是否正确”。
- **list**：显示来源、记录/段/页、资产角色与用途，分清声明计数和实际携带数量。
- **diagnose**：把文件完整性、依赖、用途、曝光、held、外部载荷和身份桥声明合并成逐记录入口诊断；所有记录保留状态和原因码，不读取受控reference正文。
- **smoke**：实际读取允许的开发输入和标签，生成任务输入队列与逐记录终态；它不运行 OMR、音乐转换或训练。

如果素材不与包目录并排，显式指定共同数据根：

```powershell
python -S scripts/paper_d_team.py verify "<包目录>" --data-root "<paper_d_data目录>"
```

输出使用新目录。失败结果保留；修正配置或补齐文件后换一个 run 名称。纯元数据包可能没有 smoke 样本；用索引中标明“实际开发数据”的包完成首任务。

### 跑完后应该看到什么

输出目录应有 `run.json`、`queue.jsonl`、`terminals.jsonl`、`verification.json`、`config.json` 和 `run.log`。

- `run.json` 是本次总结果，成功时 `status` 为 `complete_development_smoke`。
- `queue.jsonl` 是允许交给后续程序的输入队列，含资产定位和SHA，不夹带标签正文。
- `terminals.jsonl` 给每条清单记录一个状态，未选入加载的也在。
- Part 2包预期16条开发加载成功，另12条metadata-only不选入。
- Paper A包预期29条加载：16个PNG案例，加13个完整Gold段的首个页面；44页Gold全量文件另在包中，不把29误当全部图文数。

这一步只验证数据交接和真实读取。音乐质量判断使用后续独立实验，不由 `verify` 或 `smoke` 代替。

Linux/macOS 使用 `python3` 和自己的路径。轻量入口不依赖第三方 Python 包；音乐工具的完整环境另按具体平台核验。

## 四、两种成员分别怎样用

### Paper D Part 2

先完成上述三步，然后做资源入口、逐条终态、恢复、分片和结果导出。拿到固定 operator/profile 后再调用实际处理。每个输入有终态，处理成功与字段验证通过分开记录。缺身份桥仍记未知。

开发包用于调试与开发；正式保留输入和参考在实验设计冻结后另发。

### Paper A

先用图像与开发 label 建设数据队列、识别器输入适配和任务环境。连续段按 manifest 的 `section`、`page_context` 与页序组织。

无参考模型/agent 输入只拿允许的 ID 与图像；开发 label 由监督或私有评价接口读取，不放进无参考推理 prompt。`reference_scope` 和已知问题说明哪些内容得到核验，不能把标签一律视作整谱正确答案。

模型、GPU 与训练配置是后续独立任务。首批开发包不自动授权正式训练或最终测试。

### 程序里怎样取一个开发样本

安装下节的source checkout环境后，可以这样接现有loader（路径换成自己的）：

```python
from pathlib import Path
from omr_agent.delivery.bundle import Bundle
from omr_agent.delivery.dataset import PortableDataset

bundle = Bundle(Path("D:/research_data/paper_d_data/papera_development_v1"))
verification = bundle.verify()
if not verification["ok"]:
    raise RuntimeError("数据包不完整，请先按verify结果补齐")
dataset = PortableDataset(bundle)
item = dataset[0]
image_or_pdf_bytes = item["input_bytes"]
development_label = item.get("development_label_text")
print(item["record"]["record_id"], item["input_summary"])
```

PNG/JPEG字节可交模型自己的图像适配器；Gold PDF需要单独的PDF栅格化步骤，本入口没有替你渲染。开发label交监督/私有评价，别与输入图像一起传入无参考agent。`dataset`只枚举清单明确允许的smoke开发记录，其它实际页面仍可由你按manifest另建任务。

## 五、需要完整研究库时再装环境

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

POSIX 激活用 `source .venv/bin/activate`。PowerShell 激活被策略阻止时，可直接调用 `.venv/Scripts/python.exe`，无需改系统策略。

Arrow/HF 任务才需要 `research-data` 扩展。`configs/requirements-*-lock.txt` 是既有环境快照，模型环境保持分开。abcm2ps、PDF 工具按具体任务安装，在本机配置路径。工程细节见[engineering](../engineering.md)。

## 六、怎么读数据状态

|字段/角色|意思|
|---|---|
|input|允许作为任务输入的资产|
|development_label|明确用于开发或监督的标签|
|reference|受控评价参考，smoke 不读取|
|metadata/context/report|索引、上下文和报告，不自动是正确答案|
|held|当前有使用限制|
|heldout|研究保留划分，与 held 不同|
|cleared_for_team|本次指定内部团队用途明确允许；并非全部底层权利已清理|

`rights_basis`、`upstream_rights_status` 保留具体依据和未知项；公开分发、训练、最终测试分别看用途约定。原出版 PDF 与自产合成图像的资格分开。`external` 中的项目没有随包提供。

## 七、结果怎样交回来

保存代码 commit、运行配置、输入包/manifest 版本、工具版本、逐条终态、日志、统计和新产物。

```powershell
python -S scripts/paper_d_team.py pack-results "D:/paper_d_runs/first_run" --output "D:/paper_d_runs/first_run_results.zip"
```

本版 `pack-results` 只打包本CLI生成的固定开工smoke回执：run.json，以及固定的verification、queue、terminals、config和run.log。不要往run目录添加其他文件或标签正文后打包；校验会拒绝。

提交代码 PR、smoke回执 ZIP 和一句简明说明：做了什么、输入多少、失败多少、产物在哪。结果引用输入 SHA，不来回复制原始大数据。后续真正研究实验的图表、派生数据和其他日志使用另行明确的结果合同；它们目前不由这个v1命令接收。

Stage 2统一审核新代码与实际证据，已审相同版本直接继承。

### Stage 2小批开发处理

激活项目环境后，可对清单中允许的已曝光开发ABC标签运行固定processor：

```bash
python scripts/paper_d_team.py process-development \
  /path/to/paper_d_data/part2_development_v1 \
  --data-root /path/to/paper_d_data \
  --output /path/to/paper_d_runs/development_batch_v1 \
  --source-group source_piano_solo_2staff
```

相同输入、代码、profile、flags和分片参数中断后使用`--resume`；任一配置变化都使用新的输出目录。可用`--shard-index`与`--shard-count`分片，`--max-records`只用于开发先导。运行目录保存配置、环境、实现文件SHA、输入账本、逐条C0/C1/C2与终态、全分母汇总和日志。这里处理的是已曝光开发标签，不是从PNG执行图像OMR，也不是独立保留评价或训练资格证明。

完成后用以下命令校验并打包内部开发结果：

```bash
python scripts/paper_d_team.py pack-development-results \
  /path/to/paper_d_runs/development_batch_v1 \
  --output /path/to/paper_d_runs/development_batch_v1.zip
```

结果包包含已曝光开发标签的C0/C1/C2，供内部核对；不重复复制源PNG，不能作为公开数据发布包。

### M3正式冻结前检查

先生成候选规则集清单。清单绑定规则定义、开关、双reader字段门和实现文件SHA；输出仍是候选状态，不能单独授权正式实验：

```bash
python scripts/paper_d_team.py m3-ruleset-manifest \
  --output /path/to/paper_d_runs/m3_ruleset_candidate_v1.json \
  --profile pdmx-conservative-development-v5-rest-preserving \
  --source-group source_piano_solo_2staff
```

生成需要由研究负责人或独立保管人填写的交接模板：

```bash
python scripts/paper_d_team.py m3-authority-handoff-template \
  --output /path/to/paper_d_runs/m3_authority_handoff_v1.json
```

收到独立保留候选包后，必须先与所有M1/M2开发包比较record key、record ID、原始来源行和资产SHA：

```bash
python scripts/paper_d_team.py m3-holdout-overlap-audit \
  /path/to/paper_d_data/part2_holdout_candidate_v1 \
  --against-package /path/to/paper_d_data/part2_development_v1 \
  --data-root /path/to/paper_d_data \
  --output /path/to/paper_d_runs/m3_holdout_overlap_audit_v1.json
```

该审计只能排除精确重叠，不能排除音乐内容近重复；通过也不会自动授予正式保留集或评价资格。

先生成逐记录登记模板。模板只登记身份关系、SHA、reader字段锚点、独立参考的权威与隔离状态，不读取独立参考正文：

```bash
python scripts/paper_d_team.py m3-registration-template \
  /path/to/paper_d_data/part2_development_v1 \
  --data-root /path/to/paper_d_data \
  --output /path/to/paper_d_runs/m3_registration_v1.json
```

登记要求：

- `identity_bridge` 必须同时绑定原始图像/PDF SHA、对应ABC SHA，以及逐个reader字段的印刷/符号锚点和登记权威；未知映射保持`missing`，不能用文件名猜配。
- `independent_reference` 只登记SHA、范围、权威、保管人、事前冻结和operator隔离；`content_opened`必须为`false`。
- `development_only`、`metadata_only`和`unseen_reserved`逐条隔离；登记文件不能授予训练或正式评价资格。
- metadata-only或外部载荷缺失记录仍保留在全分母，不进入生产输入队列。

填写后先审计结构与全分母覆盖：

```bash
python scripts/paper_d_team.py m3-registration-audit \
  /path/to/paper_d_data/part2_development_v1 \
  /path/to/paper_d_runs/m3_registration_v1.json \
  --data-root /path/to/paper_d_data
```

生成 M3 实验配置模板，把样本、规则集、实现版本、预算和权限集中到一个可审计文件。模板默认关闭生产、正式评价和训练权限，不能直接启动运行：

```bash
python scripts/paper_d_team.py m3-experiment-config-template \
  /path/to/paper_d_data/part2_development_v1 \
  --data-root /path/to/paper_d_data \
  --output /path/to/paper_d_runs/m3_experiment_config_v1.json \
  --profile pdmx-conservative-development-v5-rest-preserving \
  --source-group source_piano_solo_2staff \
  --frame-kind complex_targeted \
  --budget-seconds 3600 \
  --target-yield 16

python scripts/paper_d_team.py m3-experiment-config-audit \
  /path/to/paper_d_data/part2_development_v1 \
  /path/to/paper_d_runs/m3_experiment_config_v1.json \
  --data-root /path/to/paper_d_data
```

只有正式样本ID冻结、规则集ID/SHA、实现revision和书面权限记录都补齐后，配置审计才允许进入正式冻结。`training_authorized`在此流程中必须始终为`false`，独立参考访问保持`declaration_only`。

已有开发批处理只能补充ABC在两版reader中的C0到C2字段保持证据，不能证明图像/PDF与ABC的音乐身份。使用以下命令把这类证据附到登记草案，身份桥状态仍保持`missing`：

```bash
python scripts/paper_d_team.py m3-registration-enrich-development \
  /path/to/paper_d_data/part2_development_v1 \
  /path/to/paper_d_runs/m3_registration_v1.json \
  /path/to/paper_d_runs/m2_development_batch_all16_v4 \
  --data-root /path/to/paper_d_data \
  --output /path/to/paper_d_runs/m3_registration_development_evidence_v1.json
```

正式自然、复杂专项或开发后保留验证之前，先生成全分母frame和逐条阻断账本：

```bash
python scripts/paper_d_team.py m3-freeze-preflight \
  /path/to/paper_d_data/part2_development_v1 \
  --data-root /path/to/paper_d_data \
  --output /path/to/paper_d_runs/m3_complex_preflight_v1 \
  --source-group source_piano_solo_2staff \
  --frame-kind complex_targeted \
  --registration /path/to/paper_d_runs/m3_registration_v1.json \
  --experiment-config /path/to/paper_d_runs/m3_experiment_config_v1.json \
  --budget-seconds 3600 \
  --target-yield 16
```

自然路线使用`natural_stratified`，开发后独立保留路线使用`post_development_heldout`，分别生成自己的实验配置。配置与预检的frame-kind、profile、source-group、预算和target-yield必须一致。预检不打开独立参考、不开始生产；缺身份桥、独立参考、用途或外部载荷时保留`blocked`和原因，不能把开发样本改名为保留验证。

## 八、更新和排错

首批用于开工，后续按版本提供增量。旧包不覆盖；索引说明新增、修订、隔离和依赖。raw 只读，derived 按 producer/profile 保存，outputs 按 run_id 保存。

- **缺文件/SHA不符**：核对包 ID、依赖和解压位置，补齐指定版本，不手改 SHA。
- **有素材却不进 smoke**：用 list 查用途、split、held 和 demo 关联。受限或未选入 demo 会有明确状态。
- **需要逐条解释为什么没有进入**：运行`diagnose`，查看`record_status_counts`、`reason_counts`和`records`。`development_io_ready`仅表示开发I/O入口就绪；`identity_bridge_status=not_declared`必须保留为缺口，不能据此声称字段映射已经完成。
- **原谱没有随包**：看 external 和来源获取说明，不照搬作者电脑的 D 盘路径。
- **音乐事实核验**：优先 ABC，写清 M/L/K、clef/staff 和位置；原话保存为主参考，音名/Fraction 另作派生说明。
