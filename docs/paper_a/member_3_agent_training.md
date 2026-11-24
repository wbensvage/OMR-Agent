# 成员3：音乐状态、行动与策略学习

角色P3，主责M3/M4，A-E2/E3/E5。你负责回答：**有了诊断和历史，系统下一步怎样做；训练之后能否比固定流程更会做？**

## 今天先做什么

先读[合同](contracts.md)中ActionRequest/StateSnapshot/Trajectory，以及[覆盖](coverage_and_experiments.md)的历史错误/回退/停止场景。

```powershell
python -S scripts/paper_d_team.py --help
```

第一份产物是**S1.P1的状态/动作样例**：一个合成连续段，包含已知状态、未知状态、显式变化、错误前文和rollback请求；写出前后StateSnapshot与ActionRequest，使用P1目标合同的工具替身。真实任务到达后换实际执行口。

你可独立校验开发包，不等待另外两人完成：

```powershell
$paperAData = "D:/research_data/paper_d_data"
python -S scripts/paper_d_team.py verify "$paperAData/papera_development_v1"
```

包及依赖见[现有索引](../paper_d/PACKAGE_INDEX.md)。首批用途是开发加载/审计，新的策略rollout和训练在对应任务固定输入/用途与预算后启动。

## 先读哪些代码

|入口|重点|
|---|---|
|`env/episode.py`、`env/state.py`|旧动作、K/M/L/clef继承、稳定voice前提|
|`agent/{operators,stitch,best_of_n}.py`|有限规则执行、拼接、固定候选选择|
|`judge/base.py`|旧score方向和反馈对象|
|`records/C_validation_results.md`|header结果、跨页tie负对照、奖励漏洞|
|`tests/test_state.py`|旧状态/环境行为及可复用fixture|

源码环境安装与音乐工具配置按[engineering](../engineering.md)。可选择现有纯状态用例先确认继承行为：

```powershell
$env:PYTHONPATH = "src"
python -m pytest tests/test_state.py -k restore_missing_and_respect_explicit_change -q -p no:cacheprovider
```

旧实现不包含完整未知/冲突、历史依赖、rollback和学习策略；你的后继状态解释放`agent/`，快照持久化与回滚由P1实现。

## Stage 1：三项自己的任务

### S1.P1（4分）：音乐状态与动作决策定义

状态保存预测clef/key/meter/L、voice-staff关系、受支持的开放tie/slur/ottava事件，及证据、unknown/conflict、版本和依赖。区分书写音高/发声音高/谱号八度；状态从图像、候选与可见前文估计。

动作使用合同v1，不把“时值不足”固定映射到补休止。先定义可执行动作的条件和失败后的下一步。前文修正后，标记受影响的后文范围，给P1回滚/失效请求。

验收：正确继承、真实显式变化、错误历史、未知映射、跨界事件、过期动作分别有结果；不能用源真实状态代替预测状态。

### S1.P2（4分）：固定闭环与真实多步骤行为

实现可运行固定策略：识别→请求诊断→选动作→复查→保留/回退→接受与推进→终止。P2先交最小报告即可接入。P1执行、保存版本/费用与partial结果；你负责音乐判断与策略。

至少在获准真实连续段运行，并包含重读/替换/适用修复中的实际行动、一次可判无效/失败、一次回退和预算停止；支持A-E2开发比较。动作失败保留原candidate，停止不吞尾页，open事件按支持范围处理。

验收固定策略的独立质量、误改、覆盖和成本；至少两类非header边界机制有真实执行结果，按G1覆盖标准核对。

### S1.P3（5分）：真实轨迹与初版监督策略

用训练任务探索有限动作，P1保存transition和独立监督join，P2给固定诊断。构造示范/偏好：每条标输入、动作机会集合、参考辅助监督来源、执行后结果和成本。

训练第一版会读历史/状态/预算的策略；优先较小决策模型，基础OMR固定。策略可选择动作类型、区域、候选和停止，完整保存history输入。候选/区域可用受限合法动作表，减少无效输出。

验收真实optimizer更新、checkpoint重载、独立开发作品上的多步骤运行，以及同动作/预算固定策略对照。仅动作分类的离线准确率不代完整episode评价。训练数据规模先由动作机会覆盖与实际成本决定。

## Stage 2：三项自己的任务

### S2.P1（5分）：正式监督策略与重复训练

在P1扩展的冻结训练任务上构造轨迹，保留不同动作、无效操作、正常输入和边界。固定初始化、tokenizer/图像处理、动作空间、history长度、训练步数/预算和共同seed，默认关键条件3 seeds。

交训练曲线、模型/数据版本、checkpoint及可运行策略。P1在冻结独立测试做A-E4/E5评分，开发反馈用于方法选择，测试不调参。比较固定策略、SFT及同预算继续SFT。

### S2.P2（6分）：固定无参考反馈下的策略优化

从共同SFT起点，用P2冻结反馈与成本优化策略；按策略形式选择适当的多步RL算法，先用小吞吐/显存预检，再冻结正式配置。记录trajectory credit、episode终态、reward分量、无效动作、回退/停止及真实费用。

无参考反馈优化的runtime/reward不读取目标参考；参考只在独立评价。先确保可运行训练与失败记录，再检验相对同起点SFT、继续SFT/适用的筛选训练的质量—成本增量。reward上涨与独立质量下降同时报告并交P2审漏洞。

算法、配置和资源在训练前与stages一次固定；不默认要求训练新识别基座或大规模全参VLM。

### S2.P3（4分）：状态、回退与学习作用

主责A-E3/E5：无状态、文本上下文、显式状态、二者结合；有/无回退、固定/学习策略，同预算比较。测试错误/未知历史、不同谱长、依赖重算、动作分配与停止。

交边界分项、传播长度、误改与未解决情况、质量—成本和seed变异。P1统一独立评分，你给策略分析与失败机理。真正的状态收益要有连续多步骤结果。

## 谁承担哪些训练工作

你维护决策策略、SFT/RL训练、checkpoint与推理；P2维护judge表示/校准训练、奖励分量与漏洞；P1维护任务/轨迹存储/回放、数据批处理、工具执行和独立评价。反馈开发与监督轨迹可以并行，正式RL使用冻结反馈。

先用替身/合成任务开发循环和训练输入，随后接真实任务验收。动作空间和轨迹合同尽早交P1/P2，避免训练末期才发现记录缺字段。

## 共同任务、所有权与交回

共同完成S1.I1、F1/F2/F3。你写状态/策略/训练方法、A-E2/E3/E5分析；牵头课程proposal方法和live demo流程，P1/P2分别配合环境与诊断。

写入`agent/`、后继`training/`及其配置/测试；不同时改P1的EpisodeStore或P2的JudgeReport实现。分支与合并见[合同](contracts.md)。提交task ID、commit、输入/模型/feedback版本、全部run/seed终态、质量/成本和checkpoint路径，用户在stages统一合并。
