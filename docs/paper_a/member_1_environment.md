# 成员1：连续任务、执行平台与独立评价

你负责让另外两人拿到可信任务、实际执行动作，并独立检查整首结果。角色P1，对应M1。两个stage都沿此主线；研究协调和合并在 **paper A stages**。

v2增加知识主线：先读[知识接入](knowledge_integration.md)和[可移植清单](knowledge_inventory.json)。你维护知识—任务—实现—结果绑定，D Part1维护共享音乐语义，P2/P3实现知识消费者。

## 知识任务怎样落到你现有的任务ID

|任务|明确交付与验收|
|---|---|
|S1.E1|接收185项处置种子与D修订SHA，交一条`knowledge_bindings.jsonl`；原登记时状态与当前核查分列。原skill/案例缺少则列获取/权限项，Git摘要足以先接fixture|
|S1.E2|KA01–KA06映射到现有12族同一案例；绑定知识/新处置、正确保护、歧义和图像证据；参考XML、mscz visibility及旧人工答案留私有侧|
|S1.E3|显式绑定operator/checker与知识版本；核验faithful兼容范围，不因旧默认便利启用删courtesy、R51或编辑profile。共享缺陷交D Part1最小复现，跟踪至关闭|
|S1.E4|轨迹记录知识检索/触发/拒绝及成本；训练监督join记录历史案例状态、修订版本和参考依赖。提供K0/K1/K2同checkpoint/动作工具/预算开发评价入口|
|S2.E1/E2|冻结知识及训练暴露；做K0通用、K1文本知识、K2条件/证据约束的正式独立比较，学习方法获得同版知识；原生/适配损失及全部成本单列|
|S2.E3/E4|验证知识适用范围在新作品/排版/异构base是否成立；另一环境实际加载知识与策略绑定，不依赖本机兄弟仓库路径|

你的第一份环境/资产交付同时附最小知识绑定：ID、新处置、D版本/代码、可见字段、task/region、私有参考范围和实际终态。核查Cecilia等外部方案时将论文报告、近似基线和本地实跑分列。当前清单不是运行allowlist，知识是否被调用与是否改善质量分别验收。

## 今天先做什么

先读本页，再查[接口](contracts.md)和[覆盖](coverage_and_experiments.md)。已有入口无需GPU：

```powershell
python -S scripts/paper_d_team.py --help
$paperAData = "D:/research_data/paper_d_data"
python -S scripts/paper_d_team.py verify "$paperAData/papera_development_v1"
python -S scripts/paper_d_team.py list "$paperAData/papera_development_v1"
python -S scripts/paper_d_team.py smoke "$paperAData/papera_development_v1" --output "D:/paper_a_runs/p1_first_smoke"
```

先按[包索引](../paper_d/PACKAGE_INDEX.md)取得A开发包和common_blobs依赖，解压并排，路径替换为自己的。缺文件按verify结果补齐，不修改manifest SHA。

预期29条demo实际加载：16个官方案例＋13段首页面；完整Gold材料为同一作品13段/44页，另有16对官方PNG/ABC。其余候选只有索引。smoke产出run、queue、terminals、verification、config和log；核对实际加载、未选、失败数量，不把smoke称音乐质量结果。

**首交付：S1.E1的环境/资产记录、smoke结果与缺料清单。** 同时给P2/P3一条允许的图像ID/asset描述和一条候选合同样例；开发label留训练/评价侧。没有数据时先交具名synthetic fixture与阻碍，收到真实包后补真实加载验收。

## 先读哪些现有代码

|代码|你要理解什么|
|---|---|
|`scripts/paper_d_team.py`、`delivery/{bundle,dataset,results}.py`|现有加载与smoke，不复制一套loader|
|`env/episode.py`|旧reset/step和propose/repair/accept、限制与兼容|
|`abc/tools.py`、`scripts/model_workers/`|外部工具隔离与原生输出|
|`eval/metrics.py`|现有指标、字段覆盖与失败政策|
|`scripts/make_pairs/README.md`及`boundary.py`|单页补闭/删除，连续任务必须另建|
|`tests/test_team_delivery.py`、`tests/test_state.py`|已存在的加载和环境用例|

完整源码环境按[engineering](../engineering.md)安装。已有轻量验证：

```powershell
$env:PYTHONPATH = "src"
python -S -m unittest discover -s tests -p test_team_delivery.py -v
```

新环境涉及音乐解析后使用源码安装与适当集成测试，renderer路径放个人配置。外部模型依赖留独立环境。

## Stage 1：四项自己的任务

### S1.E1（4分）：可移植开工与资产入口

输入：指定Git版本、两个开发包、当前用途说明。输出：环境/包版本、实际加载结果、缺料/用途拒绝记录和最小task样例。允许用途先是开发加载/审计；内容运行批另固定用途、输入和费用。验收：另一成员能按你的命令加载，路径不依赖作者电脑。

### S1.E2（4分）：连续任务与参考分离

从完整段ABC和具名图像构建页/system有序任务，保留边界证据、区域映射及private reference字段范围。维护12族coverage表，补充其它作品组和获准真实错误；13个op35段保同组。

输出TaskVisible、ReferencePrivate两个出口、split/exposure/asset版本、区域与边界报告。验收：运行组件只收到允许字段；至少真实连续段可以加载；边界未被单页完成流程删改；缺配对/参考字段留unknown。新任务是否符合源PDF或指定ABC光学参考要显式说明。

### S1.E3（3分）：工具执行、预算、候选版本与回滚

实现[合同](contracts.md)中ToolExecutor、EpisodeStore的最小可调用版本；适配已有worker而非重写识别器。保存动作前后candidate/state、超时、失败、费用和partial输出。回滚恢复P3指定快照、标记后继依赖失效，已花预算不回退。

验收真实工具调用和受控失败；旧propose/accept兼容或有明确迁移；过期版本拒绝；失败不改accepted版本。先交最小执行口，P3可用替身并行，随后换真实worker。

### S1.E4（3分）：独立评价与轨迹存储

建立提交后私有评价路径，分清native与adapted输出；保存trajectory，允许P3在训练split请求监督join。评价音符/节奏、具名边界、声部/谱表与整谱覆盖；未核验字段NA。对不修改输入、回滚恢复、漏行/重复/截断和parse失败给结果。

验收：真实段的闭环结果可被评价；同候选参考版本固定；误差变化可追到识别/适配/动作；全选择输入有终态，成功交集与失败全集均保留。

## Stage 2：四项自己的任务

### S2.E1（5分）：扩展训练与独立保留任务

与P2/P3用pilot成本、方差、覆盖缺口决定规模。在读保留参考前冻结作品/内容关联、曝光、split、参考范围与预算；交实际可加载版本。D数据按具名用途接入，A连续episode单独验收。自然、复杂专项与保留集分开。

### S2.E2（6分）：完整长谱与强基线主实验

主责A-E4和基线运行；支持A-E0/E2/E5的私有评分。同图、同base、同预算，比较原流程、强固定流程、固定闭环、学习策略，至少两类可运行异构base。基线原有上下文/后处理能力保留。读当前直接相关系统与官方版本，冻结模型/工具/权重/解码。

输出完整原生预测、终态、参考覆盖、共同可测主表、整谱完整性与成本。没有输出的case保留。模型与数据成本先测后排队，不为形式数量重复近似模型。

### S2.E3（4分）：泛化与质量—成本

主责A-E6：独立排版/原PDF、长短谱/结构分层、预算和停止曲线。保持同一任务比较和实际费用，包括缓存候选原生成费、judge和render。支持扫描主张时提供对应核验集合。

### S2.E4（3分）：可移植复现与成果加载

把任务、运行器、模型/策略绑定和评价入口交给另一成员，在不同cwd/机器实际复现代表性任务和关键表。数据/模型另取，配置使用相对路径/个人覆盖。提供所需权利、获取步骤和失败示例，保留原始研究证据。

## 与别人怎么接

- 给P2：允许的图像/候选、预测状态快照、JudgeRequest、固定候选池；私有参考仅独立开发分析/校准用途按split另开。
- 给P3：TaskVisible、可执行动作列表、ToolResult、状态快照存取、trajectory和训练监督join。
- 从P2收JudgeReport/奖励分量和版本；从P3收ActionRequest、StateSnapshot和PolicyCheckpoint；在提交后评价。

你有全局参考保管责任，评价公式与参考不能随P2/P3结果调成更有利的版本。反馈优化和独立评分的代码/配置分别保存。

## 共同任务、所有权与交回

与另外两人完成S1.I1、F1课程、F2论文/资源、F3独立验收。你写M1、数据/评测、主表/成本与复现章节；牵头课程中期材料。

写入：env执行、A任务data/eval、共享合同和CLI。音乐状态含义由P3维护；D的abc/rules和冻结接口按原维护范围消费。分支、并发文件与结果目录见[合同](contracts.md)。

每次交：任务ID＋commit＋命令/config＋输入/工具版本＋全终态＋结果/费用＋产物位置。stages合并后再验收加分。核心验收不靠“创建了目录/读到了字节”。
