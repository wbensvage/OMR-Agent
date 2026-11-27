# 三方接口、版本与合并约定 v2

日期：2026-11-25。先读自己的成员指南。本页由P1维护接口实现，P2/P3提交消费者用例；接口变更在stages集中合并。

## 现有入口与新接口分开

已存在：`scripts/paper_d_team.py` 的 verify/list/smoke/pack-results；`delivery.Bundle/PortableDataset`；`env.episode.Action/TranscriptionEnv`；`env.state.ScoreState`；`judge.base.JudgeReport`；`agent.operators.apply_operator`。具体定义以当前源码为准。

现有Action仅propose/repair/accept；环境没有完整rollback/reread/budget轨迹。旧JudgeReport的score越大表示错误证据越多。新报告和奖励必须明示方向。

下面是**各成员需要实现的目标合同 papera.v1**，并非已有同名类/CLI已可运行。新增类用于状态、配置与生命周期；纯比较/转换沿用函数。共享逻辑进入`src/omr_agent/`，薄CLI进入`scripts/`；不复制日期脚本中的另一套音乐parser。

## 共同身份与版本

所有对象含`schema_version="papera.v1"`、`task_id`、`run_id`、`profile_id/version`、数据/模型/代码/工具版本。资产记录相对路径、SHA256、字节数和producer；物理staff、逻辑voice、ABC voice及reader voice为不同命名空间。

区域用`page_id/system_id/region_id`与原图坐标；局部重读有裁图变换，可映回原图。音乐位置保原始坐标与经证据支持的映射，未知记unknown，不按音高相似强配。Fraction写作`[numerator,denominator]`，原始ABC保持主记录。

## 数据对象与作者

|对象|维护人→消费者|最少字段/行为|
|---|---|---|
|TaskVisible|P1→P2/P3|任务/作品候选组/页序，图像asset，公开profile和预算，允许工具；无参考正文/源真状态/undo|
|ReferencePrivate|P1评价侧|参考asset、字段范围、authority、版本/曝光/用途，局部判据与NA；不序列化进runtime对象|
|Candidate|P1执行产出→P2/P3|candidate_id/version，原生格式/asset、适配ABC、适配损失、source action、失败/截断|
|StateSnapshot|P3产出/P1保存|state_version，预测clef/key/meter/L/voice-staff/边界事件，证据candidate/region，unknown/conflict，依赖与更新理由|
|ActionRequest|P3→P1|action_id/type，parent_candidate/state_version，目标region/candidate/operator，参数，预期scope和预算上限|
|ToolResult|P1→P3|动作前后版本、实际变化、工具消息、status/reason，耗时/费用，读写资产，未完成范围|
|JudgeRequest/Report|P1→P2→P3|图像/候选/预测状态；问题ID、定位/音乐上下文、类型、证据、分量/方向/置信、abstain、成本、judge版本|
|Transition/Trajectory|P1存储，P3用于学习|可见观察/动作/结果/诊断/奖励分量、前后状态与候选、预算、终态；训练监督单独join|
|PolicyCheckpoint|P3→P1运行侧|参数/config，训练数据/初始化/seed/feedback/action-schema版本、history输入、decode与预算|
|EvaluationReport|P1→全组|全分母与共同可测集、独立质量/边界/完整性/误改/失败、分层/区间、成本与覆盖|
|KnowledgeBinding|P1→P2/P3|知识ID/修订版本、处置、D代码/工具绑定、允许用途/可见字段、task/region、已支持或缺口及证据；静态清单不自动授运行权限|
|KnowledgeSpec|P2→P3/P1|适用条件、图像/预测上下文证据、诊断/反例、unknown、建议动作、禁止推断、非目标保护及成本；共享语义继承D版本|

P2的连续性检查读取P3的预测状态并给诊断；P3决定是否改状态。P1提供持久化、回滚与失效标记设施，音乐依赖重算规则由P3给出。

知识对象是新增目标合同，仍使用`papera.v1`，实现时随schema演进校验。StateSnapshot、ActionRequest、JudgeReport和Trajectory增加`knowledge_refs`及使用/不使用原因，关联KnowledgeSpec版本与可见证据ID；不能附入参考真状态。知识ID分别继承R/O/S/T命名空间，不能因文字相似视为同一版本。完整字段、作用域和D/A分工见[知识接入](knowledge_integration.md)。

## 动作与原子性

v1动作：recognize/reread、get_candidates、replace_candidate、repair、judge、accept、rollback、advance、stop。P1公布当前可执行动作和前提；P3只请求允许动作。

- recognize/reread：目标区域与实际模型输入绑定，返回原生/适配输出和完整成本。
- replace/repair：创建后继候选，保留原件；operator必须具有无参考运行资格。
- accept/advance：提交候选和预测状态，记录覆盖页/system/区域；open事件在支持范围内可继续携带。
- rollback：恢复指定已存在版本；撤销其后依赖结果的有效性，保留历史与已花费用。
- stop：写原因、已覆盖/未解决区域和全谱终态。预算耗尽也保存partial输出。

使用`expected_parent_version`阻止过期写入。动作失败不更新已接受版本；有中间产物以partial记录。物理工具失败、音乐诊断和独立质量分轴。

## 状态与失败枚举

操作：`succeeded/failed/refused/timed_out/truncated/not_started`。内容变化：`unchanged/changed/unknown`。字段评价：`equal/diff/unknown/not_applicable`。任务：`complete/partial/failed/not_started`。judge问题：`suspected/supported_by_visible_evidence/abstain`，不自授参考正确性。

每个选择输入都有终态；比较保留全体失败，并对共同可测集合给条件质量。NA不填0；无输出也不能从统计消失。缓存复用要求输入、代码、工具与配置均同且校验SHA，恢复使用同run的冻结配置；变更建新run。

预算至少含wall_seconds、model_calls、generated_tokens、judge_calls、render_calls；实际耗时从调用前含启动计，超时预留回收。GPU峰值和API费用可测则记，不能测填unknown。rollback不退还预算。两方法既报同预算结果，也报全部实际成本；候选离线缓存的生成成本仍计科学比较。

## 参考权限与训练数据

运行时数据队列只导出TaskVisible、Candidate、可见诊断与预测状态。监督轨迹由P1在训练split中把独立动作后质量join到trajectory ID，明确`supervision_origin`；该参考辅助轨迹与纯无参考奖励轨迹分开。

开发可读参考的分析与运行组件分进程/目录，runtime导出采用允许字段表，测试缺字段/参考夹带的拒绝。采用显式数据契约，不将同进程隔离称安全沙箱。最终保留参考在方法/分析冻结后由评价侧打开；曝光转开发并保旧轮。

## 首次交接的最小样例

P1在`runs/paper_a/stage1/contracts/<run_id>/`交一个教学合成任务和一个获准真实开发任务，分别含可见观察、候选、诊断请求、动作、ToolResult和提交后评价。两者身份明确。

P2/P3不等真实数据即可用自己的fixture构造上述对象；接入真实任务时同时保留两套结果。合同测试至少含：错误SHA、未知region/mapping、过期版本、超时/无输出、回滚恢复、参考夹带、已完成缓存与配置漂移。

## 文件所有权与合并

|成员|主要写入范围|
|---|---|
|P1|`env/`执行设施、`data/`A任务构建、`eval/`、共享合同实现、任务/评测CLI|
|P2|`judge/`、`configs/judge/`、诊断/反馈训练入口与其测试|
|P3|`agent/`状态解释/规划/策略，新增`training/`（拟建）、训练配置及其测试|

旧`env/state.py`由P1维持兼容；P3的后继音乐状态解释放`agent/`，通过Snapshot接入，避免双方同时改旧状态类。`abc/`、`rules/`和D历史绑定接口由其原维护者拥有；A通过固定版本调用，需要修改先向stages提出具体diff和作用域。

共享修改按含义分配：通用音乐语义/规则取舍、reader/转换和确定性工具由D Part1主责；A P1绑定/执行/评价，P2诊断，P3状态/决策/训练。简单共享修复可由用户已授权作者在同一模块提交，附最小复现与消费者测试后协调一次合并；不复制另一套parser，不经过已收口Stage1审批。`shared_changes.jsonl`跟踪owner、阻塞A任务和关闭结果，同SHA/同范围审核继承。

从用户指定共同基线建立`codex/paper-a-p1-<topic>`、p2、p3分支；本机现有未提交文件先保留，不切走别人的工作。若各人在独立机器可用独立clone；本机共目录并发者不同时checkout不同分支，先由stages分配目录/合并时段。用户在 **paper A stages** review/merge，成员不自行push main。已有用户特殊操作要求按最新指示执行。

新结果写`runs/paper_a/<stage>/<owner>/<run_id>/`，不覆写D目录或旧freeze。结果包包含config、版本/输入manifest、terminals、trajectory/结果索引、质量/费用表、日志及复现说明；大原始数据只引用已知SHA。只有现有smoke回执使用`paper_d_team.py pack-results`，研究结果不塞进该v1打包命令。
