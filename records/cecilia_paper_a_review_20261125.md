# Cecilia 与 Paper A：实现证据及音乐知识核查

核查日期：2026-11-25。当前仓库观察版本：`25fa3440603edf37e05847f3111e2f28591ce087`。

这份记录替代讨论中把作者描述直接称为“已经做了”的判断。本文保存该轮可查到的证据与调整建议。随后用户授权文档升级：已由[知识接入v2](../docs/paper_a/knowledge_integration.md)落实到三人指南、合同与同权重任务表，原始核查结论和下文当时状态保留。

## 1. 实际检查了什么

- [Cecilia arXiv v1 正文与附录](https://arxiv.org/html/2611.27465v1)、[作者提交的源文件包](https://arxiv.org/src/2611.27465v1)，并检查第一作者公开仓库及 GitHub/Hugging Face 检索结果。
- 本机原始知识：`../Audio2PianoScore/fapvar/docs/{edit_rules,omr_rules,edit_log}.jsonl`，`scripts/abcstd/{std_one,stage_check,test_omr_rules,cross_voice}.py`、`scripts/format_abc.py`。
- 原始人工审核流程：`../Audio2PianoScore/.claude/skills/abc-std-audit/SKILL.md`、`.claude/memory_data_process.md`。这次把它们作为研究对象读取，没有执行其安装、重生成或全库编辑流程。
- 当前 `src/omr_agent/{rules,abc,agent,judge,env,data}` 中对应实现、相关测试；Stage 2 Gold 逐条修订注册表、B4 实际验收结果、复杂状态结果、自然200例与 R51 103例的落盘证据。

原始 R/O、std_one、stage_check、format_abc 五份文件的 SHA 均与 Stage 2 Gold 注册表记录相符。当前实现另查当前文件，未把注册表旧 SHA 当作最新实现。

本次检查材料及机器核查结果保存在本机 `tmp/cecilia_review_20261125/`，不包含于 Git 数据交付：

- `paper.html`，SHA256 `d4a809fd7a520329c41dcc91bf17922b67f56065d1a739b2fc71a4202a3d3813`。
- `paper_source.tar`，SHA256 `c31f5725d8fac166df9539135a897ad2f954cf85a3b5c90dd12a0c5f661d6702`。
- `SOURCE_INSPECTION.json`：包成员、样例解析、表格算术与待查问题。
- `LOCAL_EVIDENCE.json`：本次读取的关键文件SHA、B4结果SHA核对和测试结果。

## 2. Cecilia：声明与验证分列

下面的 reported 表示论文有相应描述/结果，independently reproduced 才表示独立复现；本次没有取得可运行模型或 codec。

|Item|Public evidence checked|Assessment|
|---|---|---|
|Compact representation|Canonical-tree codec and paired length study reported.|Tokenizer/codec unavailable; not independently reproduced.|
|Segmentation|Measure-bounded decoding described.|No executable implementation obtained.|
|Boundary state|Carrier contains divisions, excluding clef/key/meter.|Narrow duration context; not our full state mechanism.|
|SFT/GRPO|Objectives, settings and stage scores reported.|No weights/logs; training not independently verified.|
|Candidate selection|Validity/probability ranking and controlled comparison reported.|Relevant baseline; no raw predictions obtained.|
|Recovery|Parsed-subtree/declaration/divisions recovery described.|Not demonstrated expert musical repair.|
|Expert knowledge|Notation-aware constraints described.|No public counterpart to our R/O/S/T/skill/case chain found.|

上述判断依据为论文方法、附录 B/C/F/I；它们区分“有具体论文证据”和“可核查运行实现”。没有找到公开实现不推导作者没有实现，也不推导其方法无效。

本次独立执行的检查：

1. 下载包有19个成员（含目录）；是 TeX、图、样式和三份展示样例，没有训练/推理/codec代码、模型或训练配置。
2. 展示 XML 原字节不能由 ElementTree 解析；仅移除全部换行后可解析出12小节、47音符、34个 lyric 元素。展示折行足以解释这一现象；不是核心 codec 失败证据。未声称进行了编码往返。
3. 由公开表格单元格重算宏平均及长度比，算术相符；这不核实其底层预测或统计记录。
4. 六位差分精度的文字与七位小数示例之间有待查问题：若只按普通差分四舍五入，计算无法得到声明的第二坐标；缺少 codec 的 fallback/特殊路径，登记问题，不定性为实现错误。

训练和候选实验的存在值得认真对待；是否有与我们同等强度的音乐机制，须有相应规则、caller、案例与结果，不能从总分或模型名称推定。

“能保存某个MusicXML字段”“能从图上正确识别它”“能诊断并修正相应关系”是三种能力。对方可能通过训练获得隐式音乐知识；本次未测出其隐式能力上限。比较的是可查的显式知识机制，不宣称只有我们懂音乐。

## 3. 我们究竟拥有什么

### 3.1 知识不是只有几个正则

已实际读取的知识链包含：

|层|实际材料|用途|
|---|---|---|
|R|78条编辑规则，含来源、用户意见和检查要求|描述语义要求、工具问题、编辑政策与操作约束|
|O|61条、10类看谱转写指南|把图上音乐现象映射到ABC及上下文|
|S|注册表列38个具名标准化步骤；原实现及辅助模块存在|执行有限的拼写、状态、结构和显示处理|
|T|8类具名检查|检查不同工具解释及转换往返；参考依赖逐项区别|
|skill|原谱核对、定位、提出修改、复查、安装的工作流程|组织证据和人工判断，包含“不算问题”的反例|
|案例|40批记录、241项编辑，以及逐作品 memory|保留成功、拒绝、返工和用户纠正过程|

40批记录的现有 outcome 为：accepted 9、accepted_after_user_edit 8、redone 1、rejected 1、pending 21；26批请求标为原文。它们是混合质量的历史材料，不能整包当作40批已验收正确示范。原 `test_omr_rules.py` 是有限最小例测试脚本，不能从文件名或注释推定61条均完成当前独立验证。

### 3.2 用户知识的具体内容与价值

1. **实际谱表与逻辑声部分开。** `[I:staff]` 有累计位移；不能凭声部编号猜物理谱表。跨谱表不等于换旋律角色，反过来旋律连续也不唯一确定源文件的 voice ID。原 R22、R34、R61/R75 与当前映射/拓扑检查分别覆盖事实、编辑解释和工具实现。
2. **谱号八度、八度线和发声音高分开。** 历史 B030 记录了误删次声部8va后被用户纠正的过程；当前复杂状态测试区分 clef-octave-change、octave-shift 和 transpose，并检查变化发生的精确时刻。
3. **临时记号依赖谱表、声部、小节和延音上下文。** R45、O20–O22包含跨声部作用域、跨小节延音及重升回单升；这类错误可以语法合法、拍数正确，仍然读错音乐。
4. **连线要检查关系和端点。** R33/R34与历史病例涉及部分和弦延音、跨声部承接和重复起音。当前 notation graph 能区分单纯重编号与端点移动，保留未闭合状态，而不是只数连线符号。
5. **精确时间与休止身份。** 当前检查使用 Fraction，区分同一声部内等价休止分段、移动到另一声部/谱表、可见/隐藏休止以及与实音重叠。未知映射不会自动判等。
6. **图上可见与文件中存在分开。** 原 skill 明确 PDF、MusicXML、mscz visibility 的关系与例外；方向/力度/踏板应记录出现位置和身份，不能因源文件有隐藏播放标记就认作图上应有。
7. **合法结果也可能不好。** 用户历史反馈要求保留线条、避免为闭合延音机械拆长音、检查重复音型的一致处理。这些材料能支持如何诊断、选动作和否决错误方案。

这些是可定位的知识资产。它们为构造有证据的诊断、动作前置条件、反例、示范和拒判提供具体内容。

### 3.3 以修订后的知识为当前依据

已读取 `data/PDMX/paper_d_stage2_Gold_registry_20261124_v1/GOLD_RULE_SCOPE_REGISTRY.json`，不是直接把旧Gold规范全部当作图像真值。

- R63 的8音上限来自后端限制；当前修订拒绝将删音当作默认保真处理。
- R27 两倚音不画连奏线、R61 的25%稀疏度/近距离合并、R64 连音数字显示习惯属于需限定的编辑政策。
- R66 自适应换行可用于合成排版，不覆盖原PDF换行事实。
- R78 踏板移动/删除/重复压缩退出默认保真处理。
- R12 保留实际谱号变化时刻；R21 不再无条件删 courtesy；当前 faithful profile 已有对应保护代码，不能沿用旧注册表把它继续说成完全未实现。

知识优势包括这些逐条修订及其理由。Paper A 应让策略知道何时某条知识适用、缺什么证据，而非把所有经验设为无条件强制改写。

## 4. 哪些已实现，哪些仍需 Paper A 实现

|当前可查实现|本次核对到的能力|不能混为同一结果的内容|
|---|---|---|
|`rules/registry.py` + `agent/operators.py`|4个工具兼容规则与R51入口|不是全部R/O/S的可调用集合|
|`data/pdmx_processor.py`|版本化profile、可选F01–F03、保留门与快照；faithful规则选择|不是通用视觉修谱agent|
|`data/pdmx_semantic_state_audit.py`|有效谱号/调号/拍号等状态、映射、方向与休止比较|是有源比较工具；不能给无参考judge直接提供真状态|
|`data/pdmx_notation_graph.py`|具名端点/关系、未闭合与属性差异|不是自动看图恢复所有连线|
|`data/pdmx_source_repair.py`|绑定输入与证据的明确编辑计划重放、字段限制|不是自动发现正确方案|
|`data/pdmx_rollback.py`|版本绑定和精确快照恢复|与agent自主决定回退的能力分列|
|`env/state.py`|K/M/L/clef观察与缺失继承，未知voice拒绝|尚非完整的错误历史修正和开放连线状态|
|`judge/symbolic.py`、`judge/render_compare.py`|工具/时值/一致性检查与初版视觉代理|尚未覆盖全部专家知识与音乐关系|

已核对落盘结果：

- 自然200例研究：171可测、29 NA；6个改变输出中4个按原契约接受、2个held，C2无额外改变。它证明有限表示处理，不是自然错谱全面修好。
- R51固定103例：实际0原生提案、0编辑，不能用合成注入恢复结果替换自然触发证据。
- 最新B4：F01一例两处改变；S21/S22/S24三例提案均因连线字段变化held；回滚有实际结果。这里已有知识约束起作用、否决候选的证据，也保留了未成功改写的事实。
- 既有 C 验证显示，合法错音和边界信息丢失可绕过初版judge；这些失败应进入A的机制题，而非继续使用总体合法率替代纠错质量。

本次在项目支持的 Python 3.11.18 环境执行6个相关测试文件：**53 passed，42 subtests passed**。涉及状态、拓扑/端点、faithful政策、有源编辑与回滚；是代码行为验证，不增加语料级纠正数量。

首次误用了默认Python3.10.9：46 passed、7项因缺少 `hashlib.file_digest` 失败。随后切换项目已有 `omr_agent` 环境，同范围通过；没有修改实现以绕过错误。

## 5. 对“有没有我们强”的当前回答

- **可审计的显式钢琴知识、来源、用户纠正及操作条件：在本次可查材料范围，我们的知识链更具体、更完整。** 已找到实际文件、代码和局部执行证据。
- **识别准确率、完整自主纠错或泛化性能：当前没有共同数据/预算下的双方实跑结果。** 不从规则数量推断模型性能，也不把无法取得的对方实现判为弱。
- **我们的主要未兑现环节**：把已有知识在无参考运行时真正用于看图定位、选择动作、修正状态、保护正确输入，并测出对真实OMR错误的增量。
- **竞争判断**：保留既定问题，优先验证知识的机制作用。当前证据不要求转向开发新的乐谱压缩格式或重训新的OMR基座。

## 6. 建议的最小调整，尚未冻结进任务表

把A的方法问题写清楚：**专家知识如何成为可核验的诊断、状态约束和行动条件；如何通过学习在有限预算内正确调用它们。** D交付知识/工具及数据资格，A研究其运行时使用与决策收益，两个论文的贡献分开记。

三人不换岗，各增加一条明确主线：

- P1：从已修订注册表取具名版本，做“知识项→输入证据→任务→独立结果”的映射；保管参考与原生输出；登记外部系统实际可运行版本。
- P2：将优先知识项整理为可定位诊断：依据、前置条件、反例、unknown、适用动作、禁止推断；区分图像事实、音乐语义、工具适配、编辑政策。
- P3：按诊断选择局部读取、候选替换、受限编辑、回退和停止；保留所用规则版本与证据。历史示范按 accepted/rejected/pending 和参考依赖筛选，不整包当正确轨迹。

Stage1先选上述六类高价值机制的小批真实错误/正确保护/歧义案例，保留原计划12族覆盖清单。优先测“原识别器、通用固定/学习流程、加入同版专家知识的匹配流程”，再拆文本知识、可执行约束与反馈贡献。关键对照保持相同基础模型、动作机会及预算，记录知识检索和工具成本；学习对照使用同一可见知识，避免把知识优势误算为训练算法优势。

Stage2补独立作品、错误历史与长程传播、异构base和质量—成本。上述实验没有实跑前，不据此上调接收度；最终>80目标继续由具名证据验收。

本轮没有改成员指南、tasks.json、数据或D执行状态；本记录供下一轮研究讨论和实际调整使用。
