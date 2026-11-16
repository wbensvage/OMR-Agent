# OMR 相关工作总览：Paper A / Paper D 的研究、写作与实验手册

> 重写日期：2026-11-15。取代此前逐次追加的笔记；这是研究工作手册，不是已完成实验或已确定贡献的声明。
> 范围：原记录涉及的识别器、长谱处理、结构修复、agent、奖励训练、表示、数据与评测，以及影响定位的公开项目。重点为 Paper A，同时说明与 D 的关系；不是整个 OMR 领域的穷尽综述。
> 每个正式条目按 a–g 记录：名称、资源、方法、数据、贡献、与我们的关系、比较方案。论文事实与我们的判断分别表述。
> 核查依据：论文全文、作者仓库/模型卡/数据卡；可变资产以访问日为准。没有读到的材料不补猜测；“未核实”不等于作者没做。“公开仓库”“权重可下载”“数据可下载”“完整可复现”分别判断。

## 0. 怎么使用这份文档

1. **理解已有工作**：先读 §1 的能力边界，再看 §2–§6 的逐项资料。
2. **设计实验**：用 §7 的比较清单；模型分数必须在相同数据、输出范围、适配器与评测版本下重跑才能直接比较。
3. **写 related work**：§8 提供可改写的段落；引用具体论文，社区模型引用带版本的项目或模型卡。
4. **准备代码**：§9 记录本项目已接入/未接入及所需接口。本次只整理，没有新装识别器或下载大权重。

编号 RW01–RW37 为本文稳定引用键，不是发表优先级。正式 BibTeX 的作者、年份、venue 从对应论文导出；未核实的会议录用不按模板或旧笔记推断。

| 快速查找 | 条目 |
|---|---|
| 长谱/端到端识别 | RW01 Legato、RW02 Legato2、RW03 GrandStaff、RW04 SMT++、RW05 Transcoda、RW36 SMT原论文 |
| 可运行社区系统 | RW06 copista、RW07 homr、RW08 rokot、RW11 Audiveris |
| 扫描微调及未开放系统 | RW09 NSOMR、RW10 k111、RW35榜单其他系统 |
| 结构/修复/agent | RW13 Starry、RW14 MuseAgent、RW15概率节奏修复、RW16节奏图、RW17四重奏工具、RW18早期反馈 |
| RL/生成 | RW20 MusicRLVR、RW21 SSMR、RW22 MuScriptor、RW23 olmOCR2、RW24 MuPT、RW25 NotaGen |
| 视觉特征与域适配 | RW12 MuSViT、RW31手稿合成 |
| 数据 | RW26 PDMX、RW27 OSSQ、RW28 OLiMPiC、RW29 SMB、RW30 MusiCorpus |
| 指标/标准/历史 | RW19 Bellini、RW32 musicdiff/TEDn、RW33转换工具、RW37评估指标的人类偏好校验 |
| 未复核的相近规划 | RW34 hcoona |

数据单位约定：work/score 是作品或源谱文件，page 是整页，system 是一行包含各谱表的系统，staff 是单谱表，crop 是裁剪片段，pair 是图文对，token 是某个 tokenizer 的单位。这些数量不能互换；同作品多种渲染也不是新增独立作品。

## 1. 首先明确：谁已经做了哪一部分

| 工作 | 主要任务 | 已有能力 | 对 A 的具体边界 |
|---|---|---|---|
| Legato | 图像→ABC | 多系统/高图输入、ABC 目标、预训练视觉编码器 | 多页主要靠拼高图；不能把“支持多页”算我们的首创 |
| Legato 2 | 图像→逐系统 ABC→整谱 | 前文文本上下文、system 分割和规则合并 | 是长谱直接相关工作；论文主流程未描述我们的图像回比对驱动迭代修复训练 |
| copista | 检测→上下文读数→MusicXML | 学习式上下文纠错、结构与节奏解码 | “上下文纠错”已有；不能称它完全不使用音乐状态/约束 |
| Starry / BeadSolver | 候选符号→声部/时序结构 | 学习引导搜索；另有 agent 提交 patch、检查、重试的辅助标注实验 | **agent 试验用于辅助标注，不等于本文计划中的推理时整首转写 agent**；但结构化 patch + 检查 + 重试已有先例 |
| Church / Jin–Raphael | 节奏后纠错或结构解释 | 音乐重复先验、声部/同时性图 | 规则、图结构和音乐约束纠错不是新概念 |
| MuseAgent-1 | 乐谱/音频理解与问答 | 调用 OMR、AMT、对齐和检索工具 | “音乐 agent”已有；评估目标不是我们拟做的完整转写修复 |
| MusicRLVR / SSMR | 音乐生成 / 乐理 QA | 程序验证奖励与 GRPO | “音乐领域 RLVR”已有；需区分生成、问答和图像转写 |
| MuScriptor | 音频→MIDI | 用高质量参考转写计算奖励的 RL 后训练 | 音频转写，不是图像 OMR；也不是仅靠无参考结构检查 |
| olmOCR 2 | 文档→文本 | 单元测试奖励训练 OCR；含公式渲染等价测试 | RLVR 用于视觉转写已有；已知源生成的测试与无参考 self-judge 不相同 |
| Transcoda | 图像→规范 kern | 目标规范化、合成数据引擎、可选语法约束解码 | 对 D 是直接先例；对 A 是合法性约束基线，合法不等于图像转写正确 |

这里没有“所有模块都已经被同一篇完成”的结论。也不从本次检索推出“全球没有其他人做过”。A 的潜在空间要落在具体方法及证据上：推理期闭环、可定位的图像证据、跨边界状态、动作与预算分配，以及训练是否带来稳定收益。

## 2. 图像转写模型、实际系统与视觉基座

### RW01. LEGATO: Large-scale End-to-end Generalizable Approach to Typeset OMR

- **a 名称/版本**：LEGATO；本条读 arXiv **2506.19065v3**。v3 更新了评测管线，会议版、v3、排行榜数字不能混用。
- **b 资源**：[论文](https://arxiv.org/html/2506.19065v3)；[代码](https://github.com/guang-yng/legato)；[模型](https://huggingface.co/guangyangmusic/legato)；[small](https://huggingface.co/guangyangmusic/legato-small)；[PDMX-Synth](https://huggingface.co/datasets/guangyangmusic/PDMX-Synth)；[IMSLP 图像](https://huggingface.co/datasets/guangyangmusic/IMSLP-Piano-Scores)。部分资产 gated，访问条件应单独核对。
- **c 做什么/怎么做**：印刷谱图像→ABC。使用冻结的预训练视觉编码器及较小解码器，长图分成重叠视觉片段；ABC 做 BPE。多页可纵向拼接成高图，仍受上下文和输出长度限制。数据由 MusicXML 转 ABC，再从 MusicXML/ABC 两条路线渲染。见论文 §3–§4。
- **d 数据**：PDMX 源谱；论文称 **238,386 image–ABC pairs**，摘要使用“超过 214K”的口径。项目 11-13 的 HF 元数据核查为 train 214,547 / val 800 / test 800，与论文总数不一致；本次 gated 页面未暴露细分，正式取数须读下载版 manifest，不把差额自行解释为页数。外部评测：OpenScore 四重奏 252 页、Lieder 钢琴伴奏 64 页，各有扫描/重渲染；IMSLP 钢琴 32 页。格式：图像、ABC，外部参考为 MusicXML。这些外部集合不是新的独立训练语料。[数据管线和评测出处：论文 §3、§6](https://arxiv.org/html/2506.19065v3)。
- **e 原工作贡献**：大规模多编制合成 OMR、ABC+BPE 目标与可迁移视觉编码器的组合，跨视觉域评测；不宜把论文贡献简化为“大模型识谱”。**纠正旧计划：它不是完整 11B 语言模型做 OMR**；使用来自 Llama-3.2-11B-Vision 的视觉部分，本项目旧精读统计约 943M 总参数、约 107M 可训练参数。实际显存仍须按加载实现测量。[架构依据](https://arxiv.org/html/2506.19065v3#S4)。
- **f 与我们关系**：A 的直接转写基线；D 的 ABC 目标、转换与公开标签审计对象。它已经做近规范化，不能说“没有规范化”；它的格式清理也不等于我们的完整验证修复闭环。
- **g 比不比/怎么比**：要比，优先在服务器做冻结 checkpoint 的 baseline / baseline+agent；短页与连续长谱分开，报告 OMR-NED、事件/边界错误、失败和截断、时延。D 比发布标签和同源转换管线，二者分别记账。不为 A 重训全部预训练。接入时固定 ABC cleanup→abc2xml→MusicXML 流程，适配损失单列。

### RW02. LEGATO 2: Toward Multimodal Sheet Music Recognition and Understanding

- **a 名称/版本**：LEGATO 2，arXiv 2607.05769；与 RW01 分开。
- **b 资源**：[论文](https://arxiv.org/html/2607.05769)；[权重与 segmenter 模型卡](https://huggingface.co/guangyangmusic/legato-2)；[Legato 仓库入口](https://github.com/guang-yng/legato)。模型卡提供 `Legato2` API 和 `run_legato2.py` 示例；本次没有验证 gated 文件是否足以跑通整个环境，不把示例当成已接入。数据沿用 RW01 并增加 system 标注/长谱设置。
- **c 方法**：YOLO 切 system；当前 system 图像+前文 ABC 自回归生成 system-level ABC；规则转换器还原标准 ABC。前文左截断至 1,024 tokens，模型上下文 2,048；文字采用 byte fallback。**上下文文本不是“完全无状态”**，与显式、可检查的状态字段是不同设计。[§2、附录 A](https://arxiv.org/html/2607.05769#S2)。
- **d 数据**：VLM 基于 PDMX-Synth；YOLO 微调 **1,024 页：512 PDMX-Synth、512 IMSLP**。页级 PDMX-Synth 测试是 **411 页**，不要套 RW01 的 800 条口径。长谱测试为 **500 份 OpenScore Lieder、1–37 页**，按累计宽高比分箱；主要是渲染长文档。格式：页面/system 图像、system-level ABC、合并后的 ABC/MusicXML；另做乐谱 QA，不是边界事件基准。[§3–4](https://arxiv.org/html/2607.05769)。
- **e 贡献**：逐系统条件生成与长文档扩展、文本识别和转写辅助理解。论文表中 IMSLP OMR-NED 34.2% 为该评测版本结果，不代表当前所有开源模型排名。
- **f 关系**：A 必须精读的长程基线。不能再把“任意长度/逐系统/前文信息/规则拼接”单独当新贡献；本次所读方法未给出与我们拟做相同的渲染自评驱动修复和 RL 训练。论文附录存在合并失败丢弃后续系统的处理，比较时完整性不能只看已输出部分。
- **g 比较**：优先做原 pipeline 对照；再用同一基座消融“前文文本 / 显式状态 / 两者结合”，比较边界 tie/slur/谱号/拍号等可核验字段、长度退化和错误传播。暂时拿不到完整运行条件时，论文结果只能作引用；自做近似策略标成“Legato 2 风格上下文基线”，不得冒充官方复现。

### RW03. End-to-end Optical Music Recognition for Pianoform Sheet Music / GrandStaff

- **a 名称**：Ríos-Vila 等的钢琴式 system 端到端识别与 GrandStaff，IJDAR 2023。
- **b 资源**：[论文 DOI](https://doi.org/10.1007/s10032-023-00432-z)；[原模型实现](https://github.com/multiscore/e2e-pianoform)；[作者数据展示入口](https://grfia.dlsi.ua.es/sheet-music-transformer/)；[GrandStaff 数据副本](https://huggingface.co/datasets/PRAIG/grandstaff)。SMT 后续方法见 RW36/RW04；不要把这一篇和后续同名相近论文合为一个版本。
- **c 方法**：把复调钢琴大谱表作为 image-to-sequence 任务，提供适合序列训练的 kern 派生编码与神经基线。
- **d 数据**：**53,882 个单 system 合成图文样本**；源自 KernScores。OLiMPiC 原文说明来源为 474 份完整源谱、六位作曲家，转调并截成 3–6 小节片段；有 clean 和 Camera 扭曲图。格式 kern 及其序列化变体，**不是 53,882 首独立作品**。许多表情/布局字段不在目标内；连续性不能从独立 system 自动推出。[来源细节：OLiMPiC §3](https://arxiv.org/html/2403.13763#S3)。
- **e 贡献**：复调大谱表端到端识别的可训练数据与实证起点。
- **f 关系**：A 可用成熟小模型/数据作开发和消融；D 可比较标签编码和转换覆盖。它不是完整钢琴记谱字段金标。
- **g 比较**：可选模型基线，数据很有用；只比较双方共同支持的目标，明确删了哪些字段。按源作品与转调组去重，避免随机 system 划分被误称作品级独立。

### RW04. End-to-End Full-Page Optical Music Recognition for Pianoform Sheet Music / SMT++

- **a 名称/版本**：arXiv 2405.12105，本文按 v4；全页 SMT/SMT++ 路线。
- **b 资源**：[论文](https://arxiv.org/html/2405.12105)；[官方代码](https://github.com/antoniorv6/SMT)；[作者项目与数据入口](https://grfia.dlsi.ua.es/sheet-music-transformer/)；[公开 checkpoint](https://huggingface.co/PRAIG/smt-fp-grandstaff)；[Polish 源编码](https://github.com/pl-wnifc/humdrum-polish-scores)。不同 checkpoint 的数据域要单独标明。
- **c 方法**：CNN/ConvNeXt 编码器+自回归 Transformer；从 system 预训练到逐渐增加系统数的课程训练，识别整页；比较 kern、ekern、bekern。
- **d 数据**：**FP-GrandStaff 688 个合成整页**；**Mozarteum 101 页、Polish Digital Scores 117 页**为该论文使用的真实域集合。原页级实验 60/20/20 划分，正式去重仍需看源作品 ID；训练还有在线合成页。标签 kern 系列，图像域和支持符号不等同于我们的 ABC 数据。[表1和§6](https://arxiv.org/html/2405.12105)。
- **e 贡献**：不依赖先切 system 的全页序列识别、渐进课程和适合学习的编码粒度。
- **f 关系**：A 是全页路线对照，D 是固定架构训练实验候选；“更长输入更难”已有充分研究。不同排版可表示同一内容，不能用未对齐像素差当正确性真值。
- **g 比较**：建议作为可选第二类神经架构；共同数据上重跑，固定 checkpoint 的微调域，报告转换失败。D 若采用它作受控训练，只更换标签处理，不同时换训练课程/图像增强。无需重做所有 backbone。

### RW05. Transcoda: End-to-End Zero-Shot Optical Music Recognition via Data-Centric Synthetic Training

- **a 名称/版本**：arXiv 2605.10835v1。旧笔记的“NeurIPS 2026”未在本轮核实，不据此填写 venue。
- **b 资源**：[论文](https://arxiv.org/html/2605.10835v1)；[代码](https://github.com/btrkeks/transcoda)；[59M 模型](https://huggingface.co/btrkeks/transcoda-59M-zeroshot-v1)；[Verovio 基准](https://huggingface.co/datasets/btrkeks/verovio-synth-omr)；[Polish 派生基准](https://huggingface.co/datasets/btrkeks/polish-scores)。
- **c 方法**：紧凑视觉序列模型；修补 MusicXML→kern 转换、规范目标、随机排版/退化/多段拼页；可选 GBNF+xgrammar 和全局 spine 状态约束。**它同时做目标规范化和约束解码**，不能只说在解码时保证语法。
- **d 数据**：源为 PDMX、GrandStaff、MuseTrainer、Lieder、Quartets；论文规范后源池 **216,298**，最终训练图文 **310,554 examples**，held-out 合成 **7,583**；不是三个数字相加。Polish 原始117，过滤后102。公开 Verovio HF 数据本次页面显示约 **2,000 rows**，不等于论文7,583内部集合；格式 image+kern+MusicXML。原文把 Polish 编码纳入验证源，真实扫描又称 zero-shot，引用时必须保留“无目标扫描图训练”与“未见目标作品内容”之间的区别，不自动声明后者。[§4.2](https://arxiv.org/html/2605.10835v1#S4.SS2)。
- **e 贡献**：消除目标非唯一性及视觉/长度域差的系统设计。作者消融：合成 OMR-NED 不做规范化82.51% vs基线18.71%；加约束解码18.74%；这是作者该设置下的证据，不是任意规范化的普遍因果结论。[表3](https://arxiv.org/html/2605.10835v1#S4.SS6)。
- **f 关系**：D 不能以“规范化改善训练”本身声称首次；A 的合法性约束、beam 和数据增强基线。其 logits processor 已维护结构状态，不能声称“只有我们显式维护状态”；我们要限定为跨系统/页的音乐状态及闭环作用。
- **g 比较**：值得接入现成 checkpoint；同图像比较原解码/约束解码/agent，并报告合法率与准确率分别变化。D 对照处理类别、信息保持和难样本覆盖，不把 ABC 与 kern 原始 SER 直接横比。

### RW06. copisteria / copista-28m / copista-2m

- **a 名称**：KobiMusic 的公开 OMR 软件和两个检测器规格；本轮未发现独立方法论文，以代码/模型卡为一手资料。
- **b 资源**：[代码](https://github.com/kobimusic/copisteria)；[本项目固定版本架构](https://github.com/kobimusic/copisteria/blob/c685f280914d91a694494588d9f6a376d7917eba/docs/ARCHITECTURE.md)；[28m 权重](https://huggingface.co/kobimusic/copista-28m)；[2m 权重](https://huggingface.co/kobimusic/copista-2m)。代码和权重标 Apache-2.0；没有公开完整训练数据下载入口。
- **c 方法**：符号检测→几何前端→system 与邻居窗口的2.03M evidence Transformer→结构/节奏 writer→MusicXML；另出每符号读数 JSON 和 viewer。28m 检测器28.7M、全 reader约30.7M；2m 检测器1.94M、全 reader约4M。可选 refinement 实验不等于发布模型已有多轮 agent。[模型卡](https://huggingface.co/kobimusic/copista-28m)。
- **d 数据**：检测器卡片称 **87K pages**，精确来源/划分未充分说明；evidence 模型文档称 **28,000 PDMX scores→31,800 rendered pages**，2%源谱按 hash 留作验证，训练在线腐蚀符号读数、去连音标记等；标签包括符号类别/几何/属性和音乐结构。两部分不能当一个同源训练集。渲染器及完整生成数据未公开。[固定版训练说明](https://github.com/kobimusic/copisteria/blob/c685f280914d91a694494588d9f6a376d7917eba/docs/ARCHITECTURE.md#6-training)。
- **e 特色**：将视觉检测证据与上下文修正分开，用小模型纠正属性并输出可追溯读数；这已覆盖“利用上下文修错”的一部分。
- **f 关系**：A 必须保留的强基础系统及可用视觉证据源；D 的独立识别基线。用 copista 检测器评判 copista 输出有相关错误/自我偏好风险，不能把它叫独立真值。对 rokot 的选择实验与对 copista 的选择实验分开。
- **g 比较**：必须跑28m，2m做速度/能力消融；均比较 base vs +agent，修复率/改坏率/成本。另比较原上下文读数与我们的增量，而非只和裸检测器比。已接入本地独立环境；已有各91页输出。文字 OCR 外部输入必须各组一致；XML→ABC适配损失单列。

### RW07. homr

- **a 名称**：liebharc/homr，持续更新的软件，不把某个排行榜旧提交等同于当前版本。
- **b 资源**：[代码](https://github.com/liebharc/homr)；[发布权重入口](https://github.com/liebharc/homr/releases)；[训练记录](https://github.com/liebharc/homr/blob/main/Training.md)；[许可与数据声明](https://github.com/liebharc/homr/blob/main/LICENSE_FAQ.md)。本项目固定 commit `f6d0111bbe2c8a7b4868578607d0444bf71b4146`；代码 AGPL-3.0。
- **c 方法**：oemer 系分割、谱表检测/合并和去畸变，Transformer识别符号序列，再写 MusicXML；保留 attention 推定的图像坐标注释。多图合并存在，但不能因此认定含我们拟做的跨页状态验证。
- **d 数据**：本项目固定版 FAQ：分割用 DeepScoresV2；识别用 Lieder、StringQuartets、GrandStaff、Camera-PrIMuS、PDMX no_license_conflict、MuseTrainer。不同 checkpoint 范围不同，总独立作品/图像数未统一披露。**本次远程 main FAQ 已与固定版不同**，不能拿最新列表覆盖旧权重训练史；模型/数据许可按固定版本记录。[固定版 FAQ](https://github.com/liebharc/homr/blob/f6d0111bbe2c8a7b4868578607d0444bf71b4146/LICENSE_FAQ.md)。输入图像，输出 MusicXML；训练内部多流符号不等于 ABC。
- **e 特色**：可用的模块化神经流水线、真实图像去畸变、开放训练和工程迭代；未支持符号以固定版本说明为准。
- **f 关系**：A 的异构基础模型和真实错误源，D 的 MusicXML输出对照。不能把 beam/8va 等不支持字段当作它声称能完成却做错的同一目标。
- **g 比较**：必须保留一版上游 checkpoint；本地已CPU跑91页。基准同时报告完整任务分数和共同支持字段；native XML与经ABC适配后的结果均留存，防止空小节删除/重新分段造成指标错判。k111 是另一模型，见 RW10。

### RW08. rokot-omr-2b / rokot-ABC

- **a 名称**：社区权重与受限 ABC profile，非已核实的独立论文。
- **b 资源**：[模型卡/权重](https://huggingface.co/rokotmidi/rokot-omr-2b)；[基础模型](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct)。未找到正式独立 profile 规范、训练集或完整训练代码的发布入口；卡片的“无损转换”是作者声明，不是我们的已验证保证。
- **c 方法**：全量微调 Qwen3-VL-2B，读取**单个裁好的 system**，输出 rokot-ABC；整页榜单结果还包含外部分割与拼接流程。
- **d 数据**：v2卡片称 **1.5M合成样本、47,532 steps**；包含退化印刷谱、lead sheet、歌词及钢琴式织体；不是1.5M独立作品。输入一part、最多两staff、每staff最多两voice；nested tuplet、多part、TAB/打击乐、手稿在声明范围外。输出ABC后可转MusicXML；原始源谱构成、划分/去重及字段分布未公开。[模型卡范围](https://huggingface.co/rokotmidi/rokot-omr-2b)。许可CC BY-NC 4.0。
- **e 特色**：可本地运行的专用小VLM、确定式ABC目标；模型卡中的历史第一名仅对应当时日期。
- **f 关系**：A 最方便的采样/迭代生成基座；D 的另一种 ABC profile 先例。其覆盖范围限制与“完整钢琴织体”分开评价。
- **g 比较**：必须做greedy、随机选、置信度/规则选、visual选、combined选和oracle上界；候选池固定，所有生成/判别/渲染成本计入。本地已有24个system×4候选，不能当长谱结论。正式加入连续前文需独立验证模型接口，不默认单system模型天然支持跨页上下文。

### RW09. Next-Step-OMR / NSOMR-AR8

- **a 名称**：项目介绍，未核实独立论文。
- **b 资源**：[较新HF项目页](https://huggingface.co/Arpeggiate/next-step-omr)；[GitHub介绍](https://github.com/weselyj/nsomr)。HF明确写尚未发布代码/权重；数据无下载入口。
- **c 方法**：按system切分，ConvNeXt V2+fusion+2D位置编码，生成紧凑token，再由writer写MusicXML并合并。较早GitHub曾提kern、约束解码、reranking/RL post-training；缺细节，不把这些词当已复现方法或OMR-RLVR证据。
- **d 数据**：声称在KernScores/PDMX/GrandStaff合成谱预训练，IMSLP人工核验system和OpenScore Lieder对齐扫描微调；数量未充分公开。作者声明排除IMSLP榜单测试曲，未有可独立核验的完整训练清单。144页Lieder是自报held-out评估，不是公开训练数据。[数据与限制](https://huggingface.co/Arpeggiate/next-step-omr)。
- **e 特色**：专用视觉序列模型、真实扫描适配和确定性writer；不是凭榜单成绩就能还原算法创新。
- **f 关系**：A 的system处理/拼接先例，D 提醒writer会影响记谱指标。A2-SB与A2仅writer补secondary beam即改变分数，说明必须固定输出范围。
- **g 比较**：暂作相关工作和同榜背景，不列必须复现基线。若后续开放再接入；不能自行实现猜测架构后标成NSOMR。作者自报0.1991等只在其指定榜单协议中引用。

### RW10. k111-homr-ft / k-series

- **a 名称**：Evanguo12 的homr微调研究发布；不等于上游homr。
- **b 资源**：[模型卡及受限权重](https://huggingface.co/Evanguo12/k111-homr-ft)。训练曲目表/文件受访问限制；模型卡不是公开训练数据集。AGPL并有非商业训练数据血统声明。
- **c 方法**：在homr checkpoint465基础上，用人工逐小节核对的钢琴扫描微调；每次读system。卡片还讨论多识别器一致性、规则及人工复核的生产经验，不据此认定已发布自治agent。
- **d 数据**：卡片报告新增 **93首**，84train/9val；**21,038 system图**为其训练配置所报样本口径，含公共数据混合时不能全当新增人工扫描。混入GrandStaff、OLiMPiC、Lieder等。输出MusicXML，训练内部符号格式有覆盖限制；声明逐作品排除32页榜单对应曲，独立核验仍需曲目表。[数据/训练段](https://huggingface.co/Evanguo12/k111-homr-ft)。
- **e 特色**：真实扫描细粒度人工核验与可用微调；作者指出整谱单分数和实际编辑劳动可能不一致，这是观察，未自动证明所有指标失效。
- **f 关系**：A 可研究修复是否减少实际返工；D 可借鉴字段核验与支持范围。卡片报告beam/slur等痛点，不能直接当作我们的发生率估计。
- **g 比较**：有权限后可作扫描增强基线；优先级低于已跑通的上游。native XML、版本、特例writer补丁全部记录，避免把对某个测试页的补丁作为通用改进。未获权重时只引用自报结果。

### RW11. Audiveris

- **a 名称**：长期维护的开源OMR引擎；软件条目，不假定有与当前版本一一对应的论文。
- **b 资源**：[代码与releases](https://github.com/Audiveris/audiveris)；[官方手册](https://audiveris.github.io/audiveris/)。下载按正式实验冻结版本；本次未安装。许可见该版本仓库，当前项目标AGPL-3.0。
- **c 方法**：图形原语、符号解释和关系图等模块化流水线，支持人工编辑及MusicXML导出；headless批处理需按手册设置。
- **d 数据**：不对应一个可报告的统一seq2seq训练集；各分类器和测试资源不宜汇成虚构训练页数。输入扫描/PDF，内部工程文件与输出MusicXML分开；失败和人工交互依赖要保留。
- **e 特色**：成熟、可解释、可编辑的完整OMR系统；规则和关系结构已有长期实践。
- **f 关系**：A 的传统/模块化路线对照；D 的工具可用性与MusicXML输出样本。不能声称我们首次使用规则或结构图。
- **g 比较**：建议补一个冻结的无人干预批处理基线，统一分辨率、超时和导出规则；手工修过的结果单列。报告拒识/失败，不仅成功页平均分。初期无需修改其内部引擎。

### RW12. MuSViT: A Foundation Vision Model for Sheet Music Representation

- **a 名称**：arXiv2606.31811；作者项目页标ECCV2026。
- **b 资源**：[论文](https://arxiv.org/html/2606.31811)；[官方项目](https://grfia.dlsi.ua.es/musvit/)；[代码/下游训练脚本](https://github.com/OMR-PRAIG-UA-ES/MuSViT)；[encoder权重](https://huggingface.co/PRAIG/musvit)。仓库含全页/staff/检测/embedding实验；encoder卡标CC BY-NC-SA4.0。从入口区分encoder权重与某个完整OMR decoder，不能看到encoder即声称完整识别器可跑。
- **c 方法**：MAE视觉预训练，合成warm-up再真实谱页；用于整页/staff识别、符号检测和难度分类，另研究embedding与转写的一致性。
- **d 数据**：**9.7M IMSLP页，约400K作品**；主预训练无需逐页符号标签。全页下游用Mozarteum/Polish，检测用DeepScoresV2；不是9.7M图文配对。原始IMSLP图像、派生预训练集、下游标注的获取许可分别处理。[项目规模与任务](https://grfia.dlsi.ua.es/musvit/)。
- **e 贡献**：乐谱专用视觉表示及跨任务迁移；不是推理时修复agent。
- **f 关系**：A 可选视觉judge特征/基础编码器，D 可固定编码器做训练对照。embedding相关性启发视觉评判，但不证明能检测一个临时记号或跨页tie的错误。
- **g 比较**：若采用其特征，应比较像素、通用视觉特征、MuSViT特征、符号/事件比较，重点看局部错误敏感性、跨排版及作弊反例。无必要复现9.7M预训练；使用大规模IMSLP预训练时披露测试作品可能被视觉预训练见过。

## 3. 音乐结构、纠错与 agent 先例

### RW13. From Image to Music Language: A Two-Stage Structure Decoding Approach for Complex Polyphonic OMR / Starry–BeadSolver

- **a 名称/版本**：arXiv2604.20522；本轮全文为v3。Starry是系统，BeadSolver为结构解码部分，二者不再写成两篇。
- **b 资源**：[论文全文](https://arxiv.org/html/2604.20522)；[作者方法介绍](https://huggingface.co/blog/k-l-lambda/starry)；[官方仓库](https://github.com/FindLab-org/starry)；[在线demo](https://huggingface.co/spaces/k-l-lambda/starry)。**仓库README仍写核心代码将整理发布**，不能把有仓库和demo写成完整核心代码已开放。完整实验数据的可下载版本本轮未确认；原文对lilypond-topology仍使用考虑发布的表述。
- **c 方法**：第一阶段视觉符号候选；第二阶段用学习的BeadPicker引导链式决策搜索，生成voice链、tick及duration相关结构，结合规则检查。**另在§6.3/附录F试验辅助标注agent**：取问题小节图、事件候选及失败状态，提交结构化patch，评估，失败重试。该agent不是论文主识别基准里的整首推理agent。[§6.3](https://arxiv.org/html/2604.20522#S6.SS3)。
- **d 数据**：训练writer10k-combined **9,995组源谱、366,534小节样本**，来自程序渲染和识别反馈；独立LilyPond/Mutopia测试 **107谱、5,317小节、88,754 scored events**，48.6%的谱含跨谱表。标签是拓扑候选/事件ID、时序与voice结构，不是完整image→ABC基准。主结果86.83% measure-perfect是结构解码配置结果，**不是agent循环的准确率**。[§5.2–5.5](https://arxiv.org/html/2604.20522#S5)。
- **e 贡献**：复杂复调的概率引导结构搜索及与规则/线性方程基线的比较；agent是初步数据标注探索。
- **f 关系**：对A有机制先例关系，但用途和评测目标不同。我们仍可做推理时、长程、跨页、图像回比对及策略训练；不能把“结构化patch+规则验证+重试”本身称首次。D可参考复杂事件标注及源格式交叉核验。
- **g 比较**：必须讨论；不必为了整页OMR强行重训全部视觉前端。适合在共同候选输入上比较结构解码，或加“局部patch迭代”的策略基线。用同一基座自行实现时称“受Starry启发的局部修复基线”，不冒充官方agent复现。不得把其86.83%与我们的页级OMR-NED直接排榜。

### RW14. MuseAgent-1: Interactive Grounded Multimodal Understanding of Music Scores and Performance Audio

- **a 名称**：arXiv2601.11968。
- **b 资源**：[论文](https://arxiv.org/html/2601.11968)。本轮未确认独立可运行的官方代码/完整MuseBench下载入口，资源状态待补；论文内方法仍可引用。
- **c 方法**：LLM编排measure-wise OMR、音频转写/乐谱对齐、检索及音乐知识，完成多模态理解问答。不是单纯把“OMR”重新命名为agent。
- **d 数据**：M-OMR训练描述为80K以上MuseScore源谱、增强成2.3M ABC样本、再切出10M以上image–bar pairs；MuseBench收集约600谱图、513录音，28任务类型；这些单位与训练/评测用途分别记，不相加。源MusicXML转ABC/SVG，问答附音乐人标注。[附录D及§4](https://arxiv.org/html/2601.11968)。确切公开QA条数/版本未核实。
- **e 贡献**：将结构化音乐感知、对齐与工具调用接入交互理解，并提出多模态基准。
- **f 关系**：A的“音乐agent+调用OMR工具”已有先例；它的主要输出和评估是理解/问答，未在所读主流程中证明我们拟做的跨页转写修复。D关系较弱。
- **g 比较**：related work需要，不作为核心转写排行榜baseline。若扩展下游QA，再在同一转写输入下比较；不能拿它的问答准确率证明或反驳我们的转写方法。

### RW15. Improving Rhythmic Transcriptions via Probability Models Applied Post-OMR

- **a 名称**：Maura Church、Michael Scott Cuthbert，ISMIR2014。
- **b 资源**：[论文](https://archives.ismir.net/ismir2014/paper/000357.pdf)；[music21 rhythm.correctors实现/文档](https://www.music21.org/music21docs/moduleReference/moduleOmrCorrectors.html)。历史代码和现代库API仍需实际小样本验证。
- **c 方法**：发现小节时值与拍号不一致后，利用同作品跨位置/声部的节奏自相似概率，选择修正方案；属于post-OMR，而非图像识别模型。
- **d 数据**：**37首复调作品/乐章**，商业OMR输出与人工编码对照；不是大规模公开图像训练。主要处理符号节奏及小节结构。作者报告节奏错误平均减少19%，不是总OMR错误下降19%。[摘要与实验](https://archives.ismir.net/ismir2014/paper/000357.pdf)。
- **e 贡献**：利用作品内重复与概率模型做输出侧节奏修正。
- **f 关系**：A/D都不能以“时值约束发现并修复错误”为首次；它也表明可利用局部之外的音乐上下文。
- **g 比较**：若主打节奏修复，值得跑可适用的模块基线；只比违反时值的可覆盖小节，另报所有小节、漏检和改坏。对合法但音高错误不应要求其解决。无需重训商业OMR。

### RW16. Graph-Based Rhythm Interpretation

- **a 名称**：Rong Jin、Christopher Raphael，ISMIR2015；**不是Church–Cuthbert的另一篇**。
- **b 资源**：[论文](https://archives.ismir.net/ismir2015/paper/000226.pdf)。本轮未核实可直接下载的完整同版代码/数据。
- **c 方法**：以notes/rests为顶点，voice边和同时性边组成节奏解释图，以边分数优化得到结构；处理声部分裂/合并、跨谱表及缺失连音标记。
- **d 数据**：论文约 **60页**实验，图像识别得到的符号/几何信息与节奏解释；不是ABC自回归训练集。确切可发布样本及划分未知。
- **e 贡献**：将复调节奏解释转成图优化，显式建模事件关系。
- **f 关系**：A的结构化推理、D的voice/staff关系都有先例；不能把音符图或时序约束本身当新颖性。
- **g 比较**：必须引用结构先例；若无可运行代码，优先比较我们可复现的图/时值约束简化基线，明确不是原算法复现。共同候选输入、事件与voice指标才可公平比较。

### RW17. An Optical Music Recognition Tool for String Quartets

- **a 名称**：arXiv2610.24530v1。
- **b 资源**：[论文](https://arxiv.org/html/2610.24530)；[作者代码/数据入口](https://github.com/lattellie/25-omr)。它用的“ABC”是**Annotated Beethoven Corpus缩写，不是ABC notation**。
- **c 方法**：oemer SegNet分割、CNN/图像处理识符号，用动态规划满足拍号与连音约束，输出MusicXML；以多特征矩阵LCS评价。
- **d 数据**：20个单页开发图，用于调试/验证，无显式train/test；另20个未见图定性检查；主要评估贝多芬**16首弦乐四重奏**PDF。符号分类器由候选框人工标注，精确框数量未在本轮确认。[§2](https://arxiv.org/html/2610.24530#S2)。
- **e 贡献**：面向四重奏的完整工具和时序约束修正；不是大规模神经模型新架构。
- **f 关系**：A的规则/DP基线与D的非钢琴扩展先例；不能把时值约束用于OMR说成新点。其“SER不考虑顺序”的原文表述不宜照搬：编辑距离本身有序。
- **g 比较**：若做非钢琴/节奏模块可选；钢琴主线不要求全量复现。比较同源MusicXML上的节奏错误和损伤，LCS可辅报但不替代统一记谱指标。

### RW18. Introducing Feedback into an Optical Music Recognition System

- **a 名称**：John R. McPherson，ISMIR2002，work-in-progress。
- **b 资源**：[论文](https://ismir2002.ircam.fr/proceedings/03-SP01-2.pdf)。未确认可执行历史系统/冻结基准下载。
- **c 方法**：从语义分析失败反馈到符号识别/谱表处理，重新检查候选，避免仅强制修改符号使结构合法。
- **d 数据**：两页进展报告与系统案例；无可直接采用的现代训练集规模或标准test split，不填虚构数字。
- **e 贡献**：早期跨阶段反馈纠错架构。
- **f 关系**：A不能声称首次把语义检查反馈给识别。本文并不足以支持“它已完成现代渲染回比对RLVR”。
- **g 比较**：历史相关工作引用即可；不要求复活历史系统。若我们实现固定反馈重识别基线，应自行描述接口与预算。

### RW19. Assessing Optical Music Recognition Tools

- **a 名称**：P. Bellini、I. Bruno、P. Nesi；本条依据作者机构保存的16页版本，最终年份/venue须由正式书目导出。
- **b 资源**：[作者机构全文](https://www.disit.org/disitmn/articoli/assessingopticalmusicrecognitiontools-nesi.pdf)。旧商业软件和测试库的现成可下载版本本轮未确认。
- **c 方法**：讨论符号级、音乐含义级OMR质量评价、错误分类及商业工具比较。
- **d 数据**：原文§4选用DSI图库的**7张单声部图像**，包含字体/密度、连音、倚音、谱号拍号变化等；比较SharpEye2、SmartScore、O3MR。可作为现代公共基准下载的版本未确认，不把7张称大型通用测试集。
- **e 贡献**：早期OMR评测标准化和多层错误分析。
- **f 关系**：D应引用评价问题的历史；A与评测/反馈的区别需说清。**撤回旧记录“Bellini用重渲染作评测”的确定说法**：本轮没有定位到足以支持该具体方法的段落，不能作为已核实的render-and-compare先例。
- **g 比较**：概念/历史引用，不列主实验baseline。若后续找出明确重渲染算法原文，再补方法和可复现对照。

## 4. 验证奖励、音乐生成与相邻任务

### RW20. Do Language Models Need Music Supervision? Verifiable Rewards for Multi-Constraint Symbolic Music Generation / MusicRLVR

- **a 名称/版本**：arXiv2609.23665，使用本轮可见v3及其补充审计，不只读摘要。
- **b 资源**：[论文](https://arxiv.org/html/2609.23665)；原文附录B.11写**将发布**verifier、JSONL基准、数据和报告；本轮未核实已上线的官方代码/权重链接，不把承诺写成下载已可用。
- **c 方法**：文本约束→单声部ABC，八类程序验证，hard gate+分项graded credit+全满足bonus，GRPO。不是看图转写。
- **d 数据**：MusicConstraintBench **2,180条**，另400条paraphrase；训练说明有 **6,000 RL prompts**，并有IrishMAN派生 **12,890 SFT pairs**供监督/诊断配置。主张的verifier-only训练与SFT初始化诊断不能混成一个设置。任务限定单声部、无和弦/歌词/倚音、显式小节等，不能外推完整钢琴ABC。[附录B.7/B.11](https://arxiv.org/html/2609.23665)。
- **e 贡献**：多约束音乐生成的验证器奖励与组合泛化；补充材料记录strict gate审计及prompt重叠，值得一并读。
- **f 关系**：A不能称首次音乐RLVR；我们的图像忠实性比满足生成约束多一层。对同一图像，满足乐理的另一首曲子仍然是错转写；D可参考解析/约束覆盖但不能沿用其简化范围当完整标准。
- **g 比较**：方法/奖励设计参考，不用生成模型与OMR算同一准确率。若做RL，用我们同一基座消融binary、graded、visual约束、删除/移调作弊；这些是我们实现的奖励基线，不称官方MusicRLVR的OMR复现。

### RW21. Towards an AI Musician: Synthesizing Sheet Music Problems for Musical Reasoning / SSMR-Bench

- **a 名称**：arXiv2509.04059v2。
- **b 资源**：[论文](https://arxiv.org/html/2509.04059)。本轮未核实官方独立代码/训练数据发布地址；不猜仓库名。
- **c 方法**：从ABC及乐理规则程序生成问答，abcm2ps渲染成图像QA，用可验证答案做GRPO；涵盖Rhythm、Chord、Interval、Scale，9类题。
- **d 数据**：MelodyHub派生；benchmark **1,600 text+1,600 visual questions**，训练 **8,000 text+8,000 visual**；二者是模态视图，不应说成同数量独立源谱。输出答案，不是完整ABC转写。[§2.3](https://arxiv.org/html/2509.04059#S2.SS3)。
- **e 贡献**：可扩展的音乐推理题合成和验证训练，评估文本/视觉推理差异。
- **f 关系**：已有“乐谱图像相关任务+RLVR”，但任务是QA；A若强调图像→完整记谱的忠实性应作这一限定。
- **g 比较**：引用及下游理解可选，不作主OMRbaseline。可参考节奏推理题设计诊断集；若最终只做QA式奖励，必须承认尚未验证完整转写质量。

### RW22. MuScriptor: An Open Model for Multi-Instrument Music Transcription

- **a 名称/版本**：arXiv2607.08168v2。
- **b 资源**：[论文](https://arxiv.org/html/2607.08168)；[官方推理/权重入口](https://github.com/muscriptor/muscriptor)。公开模型不代表全部内部音频数据可发布。
- **c 方法**：5秒音频mel谱→MIDI式事件token；合成预训练、真实音频微调、用高质量标注做GRPO类后训练；可条件化指定乐器。
- **d 数据**：约 **1.45M MIDI**供动态音色渲染；内部 **170K录音、11K小时**带对齐注释；**300 tracks**用于RL，**372 tracks**高质量测试并从训练移除。奖励用预测与参考note/F-score对比，**需要目标注释**，不是仅凭输出乐理合法性的无参考自评。[§3.1/3.4](https://arxiv.org/html/2607.08168#S3)。
- **e 贡献**：多乐器真实域转写、合成/真实数据研究、RL后训练与乐器条件控制。
- **f 关系**：A的音乐转写RL相邻工作；输入模态、输出记谱字段、奖励信息条件都不同，不能据此称OMR的直接同任务先例。
- **g 比较**：引用与奖励训练策略参考，不跑音频模型做图像baseline。若我们用金标奖励作上界，需与无参考奖励分组并清楚声明监督信息差异。

### RW23. olmOCR 2: Unit Test Rewards for Document OCR

- **a 名称**：arXiv2510.19817。
- **b 资源**：[论文](https://arxiv.org/html/2510.19817)；[官方代码](https://github.com/allenai/olmocr)；[模型](https://huggingface.co/allenai/olmOCR-2-7B-1025)；[训练mix](https://huggingface.co/datasets/allenai/olmOCR-mix-1025)；[synthetic mix](https://huggingface.co/datasets/allenai/olmOCR-synthmix-1025)。具体数据revision/规模应读冻结数据卡；本条不把mix规模当RL子集规模。
- **c 方法**：专用7B视觉模型做文档OCR，用已知HTML源的合成文档生成单元测试并GRPO；测试包括内容、阅读顺序、表格关系及公式KaTeX渲染等价。
- **d 数据**：PDF来源文档转HTML、重渲染形成测试及图像，最终目标为文档文本/结构，不是ABC。**已知源使测试可构造**，与任意未知乐谱上仅依赖输入图像的自评信息条件不同。本文未整理出可信统一的“RL页数”；要复现实验时从官方子集配置计数。[§3与资源入口](https://arxiv.org/html/2510.19817#S3)。
- **e 贡献**：将可扩展单元测试用于视觉文档转写奖励训练，重视可等价表示而非字符串唯一性。
- **f 关系**：A最重要的跨领域训练先例之一；D的表示等价/评测也有借鉴。不能声称首次把渲染等价或RLVR用于视觉转写。
- **g 比较**：主OMR无需跑通整套文档OCR。若借鉴其奖励设计，在同OMR基座上做单元测试式奖励、图像一致性奖励及组合的消融；别把它的benchmark分数与OMR-NED直接比。

### RW24. MuPT: A Generative Symbolic Music Pretrained Transformer

- **a 名称/版本**：arXiv2404.06393v4。
- **b 资源**：[论文](https://arxiv.org/html/2404.06393)；[官方项目/各模型链接](https://map-mupt.github.io/)。完整训练语料可获取范围以实际发布为准，项目展示不等于数据下载。
- **c 方法**：Llama式ABC生成模型，提出按小节同步多轨的SMT-ABC和符号音乐scaling分析。
- **d 数据**：论文 **33.6B ABC tokens**，多风格单/多声部，模型190M到4.23B；token数不是谱数。没有图像配对OMR训练和跨页扫描测试。[实验规模](https://arxiv.org/html/2404.06393#S4)。
- **e 贡献**：多轨同步表示、生成预训练及其计算/数据规律。
- **f 关系**：D的声部按小节交错不是从零提出；A如采用此profile应归因表示来源。生成自然音乐不保证忠实抄录图像。
- **g 比较**：表示/可选语言先验相关工作，无需作为图像识别baseline。D若比较serialization，可固定音乐内容和模型，比较token成本、可解析性与训练效果。

### RW25. NotaGen: Advancing Musicality in Symbolic Music Generation with Large Language Model Training Paradigms

- **a 名称**：IJCAI2025论文。
- **b 资源**：[正式论文页](https://ijcai.org/proceedings/2025/1134)；[代码、模型与数据入口](https://github.com/ElectricAlexis/NotaGen)。转换器是修改过的版本，引用时别冒称原版Vree。
- **c 方法**：ABC音乐生成的预训练、风格条件微调及CLaMP-DPO偏好优化；DPO不等于我们拟做的图像忠实性RLVR。
- **d 数据**：摘要报告 **1.6M ABC pieces**预训练，约 **9K高质量古典作品**微调；按“period–composer–instrumentation”条件生成。数据格式ABC及对应生成资源，不是1.6M人工核验OMR页。[正式摘要](https://ijcai.org/proceedings/2025/1134)。
- **e 贡献**：LLM训练范式和无人工偏好标注的CLaMP-DPO用于古典符号生成。
- **f 关系**：D的ABC profile/转换代码来源先例，A的后训练相邻工作。使用其简化规则前应判断忠实转写会不会丢原谱信息。
- **g 比较**：无需跑生成模型竞争OMR；D可复用/对照转换器，记录fork和版本。若使用CLaMP作judge，应先验证其是否对单音错误敏感，不能用“像某风格”替代“与图一致”。

## 5. 数据集、标签管线与外部评测资源

### RW26. PDMX: A Large-Scale Public Domain MusicXML Dataset for Symbolic Music Processing

- **a 名称**：PDMX；数据论文与版本化发布。
- **b 资源**：[本项目旧记录采用的v8数据页](https://zenodo.org/records/14984509)；[作者代码](https://github.com/pnlong/PDMX)。v8页面提示有新版，正式实验必须冻结记录ID，不能所有版本混称同一下载。
- **c 工作**：从MuseScore收集符号谱及丰富元数据，支持质量筛选和符号音乐研究；不是人工核验OMR配对集。
- **d 数据**：约 **254K/超过250K源谱**；提供MXL、PDF、MIDI及MusicRender/metadata JSON（并非每项每谱都有）。v8报告31,221许可元数据冲突，建议 **no_license_conflict 222,856首**；42个损坏源仅部分格式。PDF是数字排版导出，不自动叫真实扫描。[数据卡及字段说明](https://zenodo.org/records/14984509)。
- **e 贡献**：规模、可筛选元数据、多种格式和公开资源。
- **f 关系**：D银标/审计上游，A可合成长程训练episode。我们的PDMX钢琴候选、Legato和copista训练来源存在交叠，不能当独立外部语料互相证明泛化。
- **g 比较**：比管线和标签质量，而不是把PDMX当识别模型。相同源文件对照原始转换/规范化，保留拒绝及失败样本。训练和测试按作品/内容去重，记录许可子集和版本。

### RW27. A Dataset and Benchmark for Optical Music Recognition of String Quartet Scores / OSSQ-OMR

- **a 名称**：arXiv2608.10978v1；作者总仓库列ISMIR2026。
- **b 资源**：[论文](https://arxiv.org/html/2608.10978v1)；[总入口](https://github.com/MALerLab/string-quartet-omr-benchmark)；[源谱与人工修改历史](https://github.com/MALerLab/ossq-omr)；[预处理](https://github.com/MALerLab/omr-data-preprocessor)；[LMXE](https://github.com/MALerLab/lmxe)；[实验](https://github.com/MALerLab/sqomr)。本次总README仍将Zenodo/HF bulk导出标为**not yet published**，不要编下载链接；源数据CC0、工具MIT按各仓库确认。
- **c 工作**：将OpenScore四重奏数字谱与IMSLP扫描人工对齐，三级分割，建立合成/扫描、system/staff、多编码基准。LMXE→MusicXML→converter21得到kern/ABC；往返验证并排除失败。[方法§2](https://arxiv.org/html/2608.10978v1#S2)。
- **d 数据**：**116作品、122 MuseScore文件**；扫描track覆盖93份全谱。**24,544 system图：13,240合成+11,304扫描；98,172 staff图：52,960+45,212**。标签LMXE/kern/ABC九种tokenization配置。共同过滤后system池18,525（10,016合成+8,509扫描）；四次score-level划分。作品、文件、图像和过滤后数量分别保留。[发布README统计](https://github.com/MALerLab/string-quartet-omr-benchmark#dataset-at-a-glance)。
- **e 贡献**：多part真实扫描对齐、可审计编辑史、多表示基准。ABC转换约损失21%、kern约5%，但**正式模型比较用所有编码有效样本的交集，并统一长度排除**。不能沿用旧笔记说不同编码各自在不同难度集合上比较。[§2.4、§3.3](https://arxiv.org/html/2608.10978v1#S3.SS3)。
- **f 关系**：D最直接的非钢琴外部标签/转换覆盖对照；A是多part扩展资源。已有真实扫描人工对齐，不能再笼统声称没有此类资源。LMXE的字段范围是任务定义，故意省略与意外丢失需分开；已经删掉的direction不能靠处理现成ABC恢复。
- **g 比较**：D比较同源转换成功率、字段保持、排除样本构成与恢复覆盖；训练比较既做固定共同样本，也单独做覆盖扩展。A初版不强制四重奏，不能把system/staff集直接称保留完整跨页状态的episode集。若用源全谱另建连续页，需重新核验边界。

### RW28. Practical End-to-End Optical Music Recognition for Pianoform Music / OLiMPiC–LMX–Zeus

- **a 名称**：arXiv2403.13763 / ICDAR2024；三个名称分别是论文资源中的数据、格式、模型。
- **b 资源**：[论文](https://arxiv.org/html/2403.13763)；[论文原仓库](https://github.com/ufal/olimpic-icdar24)；[数据Handle](http://hdl.handle.net/11234/1-5419)；[发布文件](https://github.com/ufal/olimpic-icdar24/releases/tag/datasets)；[现维护Zeus](https://github.com/OmniOMR/zeus)；[LMX库](https://github.com/OMR-Research/lmx)。旧仓库已提示拆库，复现论文和使用新版是两种版本选择。
- **c 工作**：定义MusicXML线性化LMX，尽量保留视觉记谱内容、减少冗余；用OpenScore Lieder钢琴伴奏建立扫描评测和合成训练，训练Zeus，使用TEDn。
- **d 数据**：合成 **1,295 scores、17,945 systems**：train15,014/dev1,438/test1,493；扫描为 **200 scores**的dev/test system，分别1,438/1,493。图像+MusicXML+LMX；GrandStaff-LMX是另一派生集。按score/set独立定义split，Lieder可能是声乐伴奏而非钢琴独奏。实现丢弃部分direction、barline、pedal等，需按版本列范围。[§2–3](https://arxiv.org/html/2403.13763)。
- **e 贡献**：与通用记谱格式紧密对应的序列编码、真实域公开基准和实用转写baseline。
- **f 关系**：D的表示与转换范围对照，A的扫描外部验证和小模型选择。LMX中“只编码状态变化”已有先例，不能笼统声称首次表示状态。
- **g 比较**：可选Zeus，优先复用数据/评测工具；若比较ABC vs LMX训练，固定样本/模型/图像及支持字段，转码损失另列。扫描集只有局部图像时，不声称完成整页/跨页基准。

### RW29. Sheet Music Benchmark: Standardized Optical Music Recognition Evaluation / SMB–OMR-NED

- **a 名称/版本**：arXiv2506.10488，本次可见v3；OMR-NED为指标，SMB为数据，不是同一个对象。
- **b 资源**：[论文](https://arxiv.org/html/2506.10488)；[SMB数据](https://huggingface.co/datasets/PRAIG/SMB)；[musicdiff](https://github.com/gregchapman-dev/musicdiff)。
- **c 工作**：多织体人工记谱基准与格式无关的细粒度记谱编辑评价；通过music21/musicdiff对象比较，适配不同模型输出。
- **d 数据**：**685页、4,039 regions**：115 monophony、469 pianoform、79 quartet、22 other；参考kern及区域信息。**469是钢琴式子集页数，不是SMB总数**；pianoform不保证钢琴独奏。数据中可用字段以标注和转换实现为准。[表1](https://arxiv.org/html/2506.10488#S2)。
- **e 贡献**：公共评测、多记谱元素错误统计，缓解字符串SER对表示选择的依赖。
- **f 关系**：A主要社区指标/外部集，D的指标敏感性对照。不能沿用“现有指标都看不到beam/slur”等笼统断言；OMR-NED可计很多记谱元素，配置、预处理与GT覆盖决定实际计分。
- **g 比较**：要用；在同一实现版本输出总分及音高/节奏/voice/staff/direction/边界分项。全体样本分数、不可解析率、成功条件分数分开，不能只筛成功输出。不能将自定义event-multiset误差叫OMR-NED。

### RW30. A Dataset for the Recognition of Historical and Handwritten Music Scores in Western Notation / MusiCorpus

- **a 名称**：arXiv2605.18436，MusiCorpus。
- **b 资源**：[论文](https://arxiv.org/html/2605.18436)；[正式数据入口](http://hdl.handle.net/20.500.12800/1-6147)。各机构部分独立许可；不能用一份总许可覆盖每张源图。
- **c 工作**：历史/手稿谱的多层标注及共同目录/元数据规范，同时支持端到端转写和符号检测/关系图。
- **d 数据**：**1,309页=Dolores1,209+OmniOMR100**；提供页、system、staff层次，MusicXML/MEI及COCO、MuNG等按子集覆盖。OmniOMR有像素符号/图，Dolores为较粗标注。全局split页数784/206/319；另有book-consistent版本，不能默认普通page split保证未见作品/手稿手。[表及数据说明](https://arxiv.org/html/2605.18436)。
- **e 贡献**：多样真实历史域、不同粒度标注和可扩展数据约定。
- **f 关系**：D的元数据/核验范围设计先例；A可选外部域与视觉定位测试。数据不是全为钢琴，也不是每页都有全部标注，更不能当连续整首episode。
- **g 比较**：首轮非必须。抽符合目标的pianoform子集时报告选择规则、支持字段和book-level去重；不为追“真实扫描”把手稿域和印刷域混成一个总分。

### RW31. Optical Music Recognition for Real-World Manuscripts with Synthetic Data

- **a 名称**：arXiv2606.09479；旧记录的“Moravian piano”应引用这一具体任务/数据，不能混为RW30全部。
- **b 资源**：[论文](https://arxiv.org/html/2606.09479)；[Smashcima合成工具](https://github.com/OMR-Research/Smashcima)；[相关MusiCorpus数据入口](http://hdl.handle.net/20.500.12800/1-6147)。Authentic精确发布版本与映射仍须核对，不能仅凭同机构当完全相同数据集。
- **c 工作**：用少量真实域符号与背景重新合成手稿风格图像，再训练/微调端到端识别器，研究资源受限的域适配。
- **d 数据**：Authentic **159 systems**；Authentic-MuNG **39,376 symbols**，其中训练部分15,011；GrandStaff53,882、OLiMPiC17,945为内容来源；合成GS约44,192、OL约16,273 systems，具体变体见表1。标签MusicXML/LMX，视觉原语MuNG；159不是159页。[表1](https://arxiv.org/html/2606.09479#S4)。
- **e 贡献**：用有限真实域标注构建视觉域合成，实证手稿域迁移。
- **f 关系**：A/D要区分标签结构收益和图像域适配收益；合成印刷页的改进不自动外推真实扫描或手稿。
- **g 比较**：只有主张手稿泛化时才升为必要对照；否则引用局限即可。可借鉴图像退化/域采样，但固定图像后比较agent，防止把合成引擎增益算成agent增益。

## 6. 评测工具、表示基础与未完整公开项目

### RW32. musicdiff / TEDn：两个有参考答案的评价工具

- **a 名称**：musicdiff记谱差异库；TEDn源自 *Further Steps towards a Standard Testbed for Optical Music Recognition*，不是self-judge。
- **b 资源**：[musicdiff代码/文档](https://github.com/gregchapman-dev/musicdiff)；[TEDn原论文作者存档](https://ufal.mff.cuni.cz/~pecina/files/ismir-2016.pdf)；[OLiMPiC TEDn实现及预处理](https://github.com/ufal/olimpic-icdar24#tedn-evaluation-metric)。原论文另列RW37，区分方法史与当前软件配置。
- **c 工作**：musicdiff将两份可解析乐谱转成记谱对象比较；TEDn在树结构中做note flattening和编辑距离。两者均比较预测和reference，不是未知页面的正确性判定器。
- **d 数据/格式**：工具本身无一个统一训练集。输入MusicXML/kern等经解析的谱；可选元素与预处理决定实际覆盖。OLiMPiC式LMX flavor会移除部分direction等；不是TEDn数学定义天然永远忽略所有字段。长谱树比较开销很高，通常system级计算。[实现说明](https://github.com/ufal/olimpic-icdar24#tedn-evaluation-metric)。
- **e 贡献**：可解释、跨序列化的结构/记谱比较；musicdiff是软件，不以我们的使用方式替作者宣称新算法。
- **f 关系**：D研究指标对具体错误的敏感性；A用它评估无参考judge与真实误差关系。**把生成渲染再检测到的符号与输入比较，不等于musicdiff本身无参考**。
- **g 比较**：必须固定版本、detail level、聚合方式、失败政策。本项目musicdiff5.2、AllObjects；可选Voicing并未自动开启，不能据此声称完整声部指标。另补独立voice/staff/边界指标。native与转换后的结果均保留；可渲染率单列。

### RW33. ABC 2.1 / xml2abc / abc2xml / converter21 / 渲染器

- **a 名称**：表示标准与工具族；不是我们新提出的ABC语法。
- **b 资源**：[ABC2.1](https://abcnotation.com/wiki/abc%3Astandard%3Av2.1/)；[Vree转换工具](https://wim.vree.org/svgParse/index.html)；[converter21](https://github.com/gregchapman-dev/converter21)；[music21](https://www.music21.org/music21docs/)；[abcm2ps](https://github.com/lewdlime/abcm2ps)；[Verovio](https://www.verovio.org/)；[MuseScore](https://github.com/musescore/MuseScore)。资产许可分别按工具版本确认。
- **c 工作**：MusicXML/ABC/kern/MEI之间转换、解析及排版；converter21扩展music21转换。不同reader可能支持不同方言/字段，渲染图相似不保证语义等价。
- **d 数据**：无统一训练语料；输入源谱、输出符号文件/图像。本项目含abc2xml238/245，xml2abc174+旧项目补丁，abcm2ps8.14.12；这不等于当前上游最新版，也不等于已完成D规范化器。
- **e 价值**：已有表示语义、转换和渲染基础。D的贡献须在任务profile、可验证处理及实证，A须在决策/验证方法，不能把封装工具当主要算法贡献。
- **f 关系**：两篇共同基础；同一转换器生成与验证可能共享缺陷，多工具一致也不是绝对正确证书。相同引擎渲染评判可能偏向排版，独立引擎是必要控制之一。
- **g 比较**：D要按固定源谱比较原版、具体fork与我们的处理，测字段保持/失败/幂等；A要测跨renderer和适配器造成的变化。MIDI不能验证beam、印刷slur、声部布局和direction全范围；不能只凭MIDI一致就声称全部记谱无损。

### RW34. hcoona/three：公开规划中的 OMR format / carry state

- **a 名称**：GitHub issue规划，**不是论文或已验证成品**。
- **b 资源**：[issue1488](https://github.com/hcoona/three/issues/1488)；[issue1498](https://github.com/hcoona/three/issues/1498)。本轮直接访问失败；以下仅是11-13项目已读记录，证据等级低于本轮核查条目，正式写论文前必须复核。
- **c 旧记录所述**：canonical as-printed format v2，system头中carry谱号/调/拍及未闭合tie/slur/hairpin/pedal/ottava，输出carry-out，转换器检查拼接。非ABC。
- **d 旧记录数据**：约23 systems/99 measures，23首转换测试；私有金标、格式推荐未测试。数量/状态本轮未重新确认，不用作正式论文结果。
- **e 潜在重叠**：显式跨边界状态、规范表示、拼接检查的公开设计先例，不能因为未发表就认定没人想过。
- **f 关系**：A/D需跟踪，不因此认定覆盖了我们完整方法，也不无视公开记录。
- **g 比较**：目前不要求跑baseline或等待对方；独立设计并验证我们的状态/算子消融。若后续正式发布再更新；写作不把这条当“全球首个/不存在”的决定性证据。

### RW35. clefscan、其他榜单提交及 Legato 1.5 变体

- **a 名称**：未充分文档化的模型/软件名，合为观察条目，不冒充若干已读论文。
- **b 资源**：[IMSLP榜单](https://huggingface.co/spaces/guangyangmusic/IMSLP-Piano-Scores-leaderboard)；[结果与提交记录](https://huggingface.co/datasets/guangyangmusic/IMSLP-Piano-Scores-leaderboard-results)；[Legato模型列表](https://huggingface.co/guangyangmusic)。
- **c 已知/未知**：clefscan缺可核实独立架构/代码；不能从维护者fork猜它基于哪个引擎。Legato-1.5/YOLO有资产名不等于已有单独方法贡献；应读具体卡片再决定。
- **d 数据**：训练源、数量、格式和排除清单未充分披露；榜单32页扫描不是这些系统的训练数据。保留未知，不凭模型名填参数或数据。
- **e 贡献状态**：榜单表现是运行结果，不足以确定技术创新。多次提交可能有调参暴露风险，**不能据此断言已经过拟合，或把分数叫其泛化上界**。
- **f 关系**：帮助判断实际系统水平，不承担A/D核心新颖性或因果论证。
- **g 比较**：仅同榜背景；等代码/权重/调用接口开放后再决定。当前不为未知架构写适配器，不抄旧榜单数字当最新SOTA。

### RW36. Sheet Music Transformer: End-To-End Optical Music Recognition Beyond Monophonic Transcription

- **a 名称/版本**：arXiv2402.07596v2，SMT原始论文；与RW03的较早GrandStaff方法、RW04的全页扩展分开。
- **b 资源**：[论文](https://arxiv.org/html/2402.07596)；[官方实现](https://github.com/antoniorv6/SMT)；[作者数据展示](https://grfia.dlsi.ua.es/sheet-music-transformer/)；[模型集合](https://huggingface.co/collections/PRAIG/sheet-music-transformer-6853c4ca1bd7980a91677dfd)。Quartets源数据与后来的OSSQ不是同一图像基准。
- **c 方法**：image-to-sequence Transformer，比较CNN、Swin、ConvNeXt视觉编码器；输出kern序列并评估可渲染性。系统/片段级复调识别，不等于全页课程训练。
- **d 数据**：GrandStaff/Camera-GrandStaff53,882样本；Quartets **38,051个短片段**，由既有kern/音频片段资源派生、Verovio渲染并退化，按源piece划分70/15/15。**不是OSSQ的24,544个合成/真实扫描system**，也不是38,051首独立作品。[§4.1](https://arxiv.org/html/2402.07596#S4.SS1)。
- **e 贡献**：面向复调的Transformer识别及视觉架构比较、合成四重奏图文数据；检查格式与可用性，而不仅字符串错误。
- **f 关系**：A可采用其小模型构造控制实验；D的表示冗余和可渲染性议题已有先例。原文展示文字标签不同但视觉音乐相同的案例，支持研究表示等价性，不能说是我们首次发现。
- **g 比较**：与SMT++共享软件生态，初版按任务选一版代表，不为凑模型数量重复跑近似checkpoint。若用Quartets测泛化，注明合成域/字段范围及与训练源的去重。

### RW37. Further Steps towards a Standard Testbed for Optical Music Recognition

- **a 名称**：Jan Hajič jr.、Jiří Novotný、Pavel Pecina、Jaroslav Pokorný，ISMIR2016；TEDn来源与“评估评价指标”工作。
- **b 资源**：[作者存档论文](https://ufal.mff.cuni.cz/~pecina/files/ismir-2016.pdf)；[原代码/补充数据入口](https://github.com/ufal/omreval)。旧仓库依赖及具体文件的现今可执行性未在本轮验证；当前TEDn实现见RW32。
- **c 方法**：对合成正确谱施加错误，向人类展示候选对，判断哪份更容易修正；以人类相对cost-to-correct判断检查自动MusicXML评价指标，同时定义多层ground truth原型。
- **d 数据**：**1,230个人类偏好判断**；早期MUSCIMA++原型含 **3,191个记谱原语标注**。不是1,230页或3,191首，也不能套用后续完整MUSCIMA++发布规模。[原文贡献与实验](https://ufal.mff.cuni.cz/~pecina/files/ismir-2016.pdf)。
- **e 贡献**：用独立人类判断校验评价指标的可用性，而不是只提出一个分数并自证。
- **f 关系**：A的self-judge相关性/候选排序与D的指标敏感性都应引用这种方法史；但我们的推理期judge信息条件与有reference的离线metric不同。
- **g 比较**：需要引用，不必复活完整旧baseline。可借鉴双人盲评候选对或实际修订工作量，检验OMR-NED/结构指标与使用价值是否一致；自动分数改善和返工减少作为不同结论报告。

## 7. 我们到底要和谁比

### 7.1 按研究问题选择，不是每篇都整套复现

| 要证明的内容 | 主对照 | 比什么 | 无需做什么 |
|---|---|---|---|
| agent给已有识别器带来增量 | copista28m/2m、homr、rokot；服务器补Legato2/Legato | 同一base vs +agent；全样本误差、失败、改坏、成本 | 不先训练一个新OMR大基座 |
| 显式跨页状态确实有用 | 无状态拼接、前文ABC上下文、显式状态、二者结合 | 边界事件、长谱长度退化、状态错误传播、错误状态鲁棒性 | 不拿一个header继承实验代表全部长程状态 |
| self-judge真的能选对 | random、生成置信度、symbolic、pixel、visual、combined、oracle | 固定候选池成对排序与最终误差；oracle仅评估；跨renderer/跨base/扫描域 | 不只用总体相关性替代候选选择收益 |
| 修复优于固定后处理 | no-op、固定规则顺序、局部patch循环、可训练策略 | 同动作和预算的修复率、损伤率、实际全谱质量 | 不把多花采样/重读计算的收益全算策略能力 |
| RL/训练有效 | base、等数据SFT/模仿、采样筛选训练、RL；奖励消融 | 独立GT质量和反馈分数是否同涨；作弊、泛化、成本 | 不只给训练reward曲线；不强制从第一天做大VLM RL |
| D规范化/结构处理有效 | 原版Vree、明确fork、Transcoda/LMX/OSSQ相应管线 | 固定源/字段/样本下保持性、覆盖、训练影响 | 不直接把不同格式原始SER横比 |

以上是可执行的比较设计，不是已经确定全部必须完成的Paper A实验承诺。首先保留课程最小闭环和最强研究问题，再决定正式实验范围。

### 7.2 数据资源如何使用

| 资源 | 适合用途 | 主要限制 |
|---|---|---|
| 本项目gold/Verovio对照 | 开发、跨排版、已知错误控制实验 | 当前独立页会删除/关闭部分跨页记号，不能直接作为完整连续episode |
| PDMX | 生成训练、管线审计 | 许可、作品重复、标签未人工全核验；多个基座已用过 |
| GrandStaff / FP-GrandStaff | 小模型训练与全页控制 | 来源和转调重叠；标签范围受限；合成不是扫描 |
| OLiMPiC | 扫描system外部验证 | 伴奏织体与字段范围；只发布crop时不支持整页结论 |
| OSSQ-OMR | D非钢琴审计，A可选多part | 完整导出发布状态、四重奏不同任务、共同筛选 |
| SMB | 公共评测与结构分项 | pianoform≠独奏，参考字段不足的不计成可评估目标 |
| Mozarteum / Polish | 真实整页测试 | 117原集与102派生集不可混；某些论文在验证中已用源编码 |
| IMSLP32页榜单 | 小规模外部补充确认 | 隐藏GT、小样本、公开输入、多次调参暴露；不作开发集 |
| MusiCorpus / Authentic | 真实历史/手稿扩展 | 与印刷域分报、按book独立、非连续全谱 |

### 7.3 公平比较最低记录

- 每模型固定代码commit、权重revision/hash、配置、输入图像hash、输出范围；代码/权重/数据许可分别记。
- 作品及近重复内容级划分；合成重排版不当独立作品。预训练污染未知就报告未知。
- 单页、system、整首分开；截断/丢system/无输出都计入，不只计算幸存样本。
- 原生输出与统一MusicXML适配后的误差分开；不把gold或源谱辅助修正塞进推理适配器。
- 纯符号约束只证明一致性；不证明音高和原图相同。无参考图像judge也要用独立GT测试其错误敏感性及反例。
- 报告误差绝对差、按作品聚类区间、分项/改坏、成本。原H1–H5数值是探索门槛，未达门槛不等于方向无贡献；小幅收益要验证稳定性和归因。
- 公开榜分、论文分与本项目运行分用不同列，不跨协议排成一张“谁最好”的表。

## 8. 可用于论文 related work 的段落草稿

以下是基于已核查材料的保守写法，论文主张确定后再压缩/英译。描述“本文提出”或“实现优于”必须由我们的实际方法与实验支持，当前不预写成功结论。

### 8.1 Paper A：长谱与上下文

端到端OMR已从单谱表发展到复调system和全页识别。GrandStaff及SMT++研究了钢琴式序列表示、全页输入与渐进训练；Legato结合大规模合成图文与预训练视觉编码器，Legato2进一步按system生成，并以前文ABC作为条件后合并为整谱。因此，多页处理与上下文条件生成已有直接先例。本文关注的研究问题是：显式跨边界音乐状态与可检查的反馈，是否能改善推理期修复、错误传播控制及计算分配。[GrandStaff](https://doi.org/10.1007/s10032-023-00432-z)、[SMT++](https://arxiv.org/abs/2405.12105)、[Legato](https://arxiv.org/abs/2506.19065)、[Legato2](https://arxiv.org/abs/2607.05769)。

### 8.2 Paper A：结构解释、纠错与 agent

音乐结构已长期用于OMR解释和纠错，包括节奏自相似的概率后处理、声部/同时性图优化以及拍号约束。copista以检测器证据和上下文模型修正符号属性；Starry通过学习引导搜索恢复复调时序，并探索用结构化修改和即时验证辅助标注。MuseAgent将OMR等工具用于多模态理解。这些工作说明结构与反馈机制已有先例，但其任务范围、推理阶段和主要评价目标不同；本文应针对所实现的整谱推理闭环，明确其与辅助标注和问答agent的区别。[Church–Cuthbert](https://archives.ismir.net/ismir2014/paper/000357.pdf)、[Jin–Raphael](https://archives.ismir.net/ismir2015/paper/000226.pdf)、[copista](https://github.com/kobimusic/copisteria)、[Starry](https://arxiv.org/abs/2604.20522)、[MuseAgent](https://arxiv.org/abs/2601.11968)。

### 8.3 Paper A：验证奖励与视觉忠实性

可验证奖励已用于音乐推理问答和多约束符号生成；MuScriptor在音频转写中利用高质量参考注释进行RL后训练，olmOCR2则从已知源文档构造单元测试训练视觉OCR。这些结果为转写的奖励设计提供先例，但生成约束满足、参考注释匹配和未知图像的无参考一致性具有不同的信息条件。OMR中的合法输出可以仍然与输入音乐不符，因此应独立验证评判信号的图像忠实性、局部错误敏感性及可被优化的漏洞。[SSMR](https://arxiv.org/abs/2509.04059)、[MusicRLVR](https://arxiv.org/abs/2609.23665)、[MuScriptor](https://arxiv.org/abs/2607.08168)、[olmOCR2](https://arxiv.org/abs/2510.19817)。

### 8.4 Paper D：表示与标签质量

OMR训练目标的选择与规范化已有明确先例：Legato采用近规范ABC，MuPT使用同步多轨ABC，OLiMPiC提出LMX，Transcoda结合kern规范化与约束解码。D需要进一步研究具体字段的信息保持、转换器兼容性、表示冗余和被排除样本的覆盖，而不能以“统一格式”本身作为充分创新。故意限定任务目标和非预期信息损失应分别统计，表示规范化、错误修复与编辑约定也应分开。[Legato](https://arxiv.org/abs/2506.19065)、[MuPT](https://arxiv.org/abs/2404.06393)、[OLiMPiC](https://arxiv.org/abs/2403.13763)、[Transcoda](https://arxiv.org/abs/2605.10835)。

### 8.5 Paper D：数据与评测

PDMX为大规模符号数据提供上游资源，GrandStaff/FP-GrandStaff支持合成钢琴式识别，OLiMPiC和OSSQ-OMR提供真实扫描与数字源的配对，MusiCorpus扩展到多样历史和手稿域。SMB及OMR-NED则强调跨表示的细粒度评价。我们的数据与工具需要在已有覆盖之上说明新增核验范围、可追溯性及实际用途，而非以模糊的“首个可信数据”定位；对现有指标应给出具体字段、预处理和错误类型的敏感性分析。[PDMX](https://zenodo.org/records/14984509)、[OSSQ-OMR](https://arxiv.org/abs/2608.10978)、[MusiCorpus](https://arxiv.org/abs/2605.18436)、[SMB](https://arxiv.org/abs/2506.10488)。

## 9. 代码准备与当前状态

### 9.1 已有与待接入

| 优先级 | 对象 | 本项目实际状态 | 下一步最小接入/核验 |
|---|---|---|---|
| P0 | copista28m/2m | 两规格独立环境、固定代码/权重、worker、各91页预测 | 冻结原生XML/检测读数；保留同图像base vs +agent；补文字输入策略 |
| P0 | homr上游 | 独立环境、固定版本、CPU worker、91页预测 | 核验字段覆盖与XML→ABC损失；不沿用未知版本旧榜单分 |
| P0 | rokot | 独立环境、固定权重、24×4候选实验 | 候选池/截断/采样参数和成本；连续状态输入另做接口验证 |
| P0 | musicdiff/基础转换 | 已有5.2及双版abc2xml封装、自定义event指标 | 明确AllObjects/Voicing范围；独立voice/staff/边界指标仍需完善 |
| P1 | Legato2 | 资料与资源已定位，未安装/跑通 | gated权限、真实类/CLI与依赖；system框、文本上下文和丢失系统日志 |
| P1 | Transcoda59M | 公开代码/权重/数据定位，未接入 | 独立环境；image→kern→XML；约束开关、失败保留与转换audit |
| P1 | Audiveris | 未接入 | 冻结release，headless超时/导出worker；不混人工交互 |
| P2 | Legato1/SMT++/Zeus | 未在本项目完成运行 | 选最能回答研究问题的一至两条，不默认全量重训 |
| P2 | Church节奏修复 | 未接入 | music21 API、小节适用范围、改动日志与无损控制 |
| P2 | MuSViT特征 | 未接入 | 明确encoder预处理和checkpoint；judge局部敏感性诊断 |
| 条件 | k111、Starry | k111权限；Starry仓库核心代码仍为待发布，demo可见 | 有可运行资产再排期；先做机制基线而非等待 |
| 仅跟踪 | NSOMR、clefscan、hcoona | 无充分可复现模型/方法条件 | 不写猜测代码；跟踪发布；引用证据等级 |

现有文件入口：[批量识别](../scripts/run_models.py)、[worker目录](../scripts/model_workers/)、[模型配置](../configs/models/)、[评测实现](../src/omr_agent/eval/metrics.py)、[最终可行性报告](C_validation_results.md)。当前`models/`主包主要为接口骨架，外部推理实际在worker，不把目录名当已实现的完整适配器。

### 9.2 统一记录接口建议

```text
recognize(image, optional_observed_context, config) -> Candidate[]
Candidate: native_output + format + conversion_output + hashes
           model/weight/code_version + decode_config + truncation/failure
           optional_detection_evidence + runtime/peak_memory
judge(image, candidate, observable_score_state) -> report + uncertainty + cost
repair(candidate, action, observable_score_state) -> new_candidate + edit_log
evaluate(prediction, gold) -> reference_metrics   # 仅离线评价可读gold
```

确定性检测系统不必为了接口强造温度采样；可用不同模型、重读区域或可声明的扰动产生候选。候选生成机制本身必须与judge增益分开。外部模型独立环境/subprocess的约定继续保留，避免依赖冲突；软件许可与数据来源保留原声明。

### 9.3 此次不宜沿用的旧结论

1. “没有人做过检查—修改—再检查”不成立；Starry辅助标注已有机制先例，2002亦有跨阶段反馈。但它们不等于本项目计划的推理时长谱agent。
2. “显式状态从未出现”过宽：Transcoda维护语法结构状态、LMX编码状态变化、Legato2传文本上下文；应具体限定我们研究的音乐状态与作用。
3. “渲染回比对在OMR绝对没人做”未证实；Bellini具体重渲染归因也未核实。可以提出自己的方法和比较，不先许诺首创。
4. “没有OMR RLVR”只能说本轮核心检索未定位到可核验的同任务完整先例，不能当全球不存在的证明；NSOMR的RL字样与相邻任务RL也必须如实讨论。
5. OSSQ各编码使用共同有效样本，旧版关于不公平样本比较的推断撤回；被共同排除样本的代表性仍可实测。
6. 多次榜单提交不证明过拟合；不得把相应分数直接称泛化上界。榜单排名/限流规则应使用前重新查官方实现。
7. Legato不是完整11B OMR模型；加载成本与名字中的视觉预训练来源分开。是否适合8GB须实测，不依据“11B”直接判死刑。
8. 我们的已有验证支持继续探索，但不是已证明全部贡献；拟定阈值与研究价值不同。D的标准化产物与A的决策/训练贡献也不重复计算。

## 10. 尚待补证，不能写成确定事实的项目

| 问题 | 当前掌握 | 对后续工作的影响 |
|---|---|---|
| PDMX-Synth论文与发布计数差异 | 238,386 vs项目旧HF计数216,147 | 下载冻结版后生成manifest计数，不猜原因 |
| Legato2 gated资产可执行完整性 | 模型卡可读、提供API/CLI，未实际跑通 | 比较前读权限内文件并记录依赖/版本 |
| Starry源码/两个结构数据集发布版 | 论文/方法可读，完整实验数据发布未确认 | 不把它列为马上可运行端到端baseline |
| MusicRLVR、SSMR、MuseAgent正式资源 | 方法与数据量可读，独立下载入口未核实 | 引用论文；实现借鉴基线时说明非官方复现 |
| Bellini具体render-and-compare方法 | 未定位可靠支持 | 不据旧记忆写方法归因 |
| hcoona规划当前内容 | 旧项目读过，本轮访问失败 | 标旧记录，不当已确认论文先例 |
| NSOMR训练规模/RL细节、clefscan架构 | 不充分公开 | 无法进行可控复现，保留未知 |
| 训练语料与我们的gold内容重叠 | 多基座使用PDMX/IMSLP，未全量审计 | 使用预训练基座的零样本结论要说明污染未知 |
| 当前自评是否足够用于训练 | 小样本选择已有正向结果，也有clef/移调漏洞 | 正向证据支持继续；先补judge可靠性再解释RL收益 |

本文件负责外部知识与比较设计。本项目已有结果的精确运行号、统计范围和局限以[可行性验证报告](C_validation_results.md)及[实验记录](experiments.md)为准；D的已讨论方案以[paper D.md](../paper%20D.md)为准。后续Paper A的贡献和人员分工另在讨论确认后形成`paper A.md`，不由本综述自动决定。
