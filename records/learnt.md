# What we learned (learnt)

## MuSViT (ECCV 2026, arXiv 2606.31811)
- ViT-B/16 MAE (~85M; Light ~25M), pretrained on 9.7M IMSLP pages at 1024². Licence CC BY-NC-SA.
- Full-page OMR (SMT-style 8-layer d256 decoder, bekern): Mozarteum / Polish average SER, fine-tuned 10.9 vs prior SOTA (SMT++ line) 20.0; frozen 16.4. No GrandStaff full-page number; full-page decoder weights not public.

## Legato

> 调研日期 2026-11-12/13。引用约定:
> - **[P1 v3:L]** = Legato arXiv 2506.19065 **v3**(2026-09-27)TeX 源 `arxiv.tex` 第 L 行; v1/v2 的不同处单独标出。源文件已下载到 scratchpad `legato_paper/tex/`(v1 `legato_paper/v1/main.tex`, v2 `legato_paper/v2/arxiv.tex`)。
> - **[repo file:L]** = github.com/guang-yng/legato, commit `6f4187bd`(2026-09-27, tag v1.0 指向同一 commit), clone 在 scratchpad `legato_repo/`。
> - **[HF ...]** = HuggingFace API / 页面(2026-11-12 读取)。**[P2:L]** = Legato 2 arXiv 2607.05769 TeX `arxiv.tex` 第 L 行。
> - 标 **UNVERIFIED** 的都是没找到一手出处的。scratchpad 根目录 = `C:\Users\bensv\AppData\Local\Temp\claude\f532ecc660f63257\a79d802b-09cf-4d41-a427-98f159cbc041\scratchpad`。

### 0. 基本信息
| 项 | 内容 | 出处 |
|---|---|---|
| 标题 | LEGATO: Large-scale End-to-end Generalizable Approach to Typeset OMR | [P1 v3:27] |
| 作者 | Guang Yang, Victoria Ebert, Nazif Can Tamer, Brian Siyuan Zheng, Luiza Amador Pozzobon, Noah A. Smith (UW Allen School; Smith 兼 AI2) | [P1 v3:33-37] |
| 会议 | **ICLR 2026 —— 已核实**: arXiv comments 字段 "Accepted at ICLR 2026"; README 引用为 ICLR 2026 (booktitle "The Fourteenth International Conference on Learning Representations") | arXiv abs 页; [repo README.md:8, 235-244] |
| 版本 | v1 2025-06-23(主表无 GPT-5 列; IMSLP 上 Legato TEDn 29.7 / OMR-NED 44.3, 见 v1 main.tex:547-550); v2 2025-10-01(ICLR camera-ready 对应数值); v3 2026-09-27(脚注: "uses an updated evaluation pipeline released after the ICLR camera-ready version",部分数值与会议版不同) | arXiv abs 页; [P1 v3:331 脚注] |
| 代码 | github.com/guang-yng/legato, **MIT**(TEDn_eval 部分改自 OLiMPiC, MIT) | [P1 v3:78]; [repo LICENSE.md:1-30] |

### 1. 问题设定
- 输入: 一首作品的**整张**乐谱图像(单页或多页纵向拼成一张高图); 输出: 一个 ABC 文件。"Our input score image I consists of the full score of a composition" [P1 v3:240]。
- 只做印刷体(typeset); 明确**不识别文字**(标题、歌词等用 `<|text|>` 占位) [P1 v3:113, 148-149]。
- 目标格式选 ABC 的理由: 简洁、可读、BPE 友好、Markdown 编辑器能渲染 [P1 v3:100-110]。

### 2. 数据管线(PDMX-Synth)
**重要: 仓库里没有任何数据生成代码**(没有 xml2abc 调用、没有规范化脚本、没有渲染脚本)。`git log --all --name-only` 列出的全部文件里只有 `utils/abc2xml.py`(ABC→XML, 评测用)与 `utils/convert.py`; 作者另外的公开仓库 `abcOMR`(SMT 分支)、`COMR` 也没有。以下只能来自论文与 HF 上的数据本身。

| 项 | 论文/数据怎么说 | 出处 |
|---|---|---|
| 来源 | PDMX(约 250K 份 MuseScore 论坛 public-domain MusicXML) | [P1 v3:123] |
| 不用 abcnotation.com 750K 的理由 | 多为单声部 | [P1 v3:123] |
| 过滤 | 渲染时排除宽高比 > 10 的(约 5%); 其余损失来自"filtering, conversion, and rendering loss",具体过滤条件**未公开** | [P1 v3:125, 127] |
| 规模 | 论文: **238,386** 对, PDMX 的 93.8% [P1 v3:127; v1/v2 同]。摘要/结论: "more than 214K" [P1 v3:62, 409]。HF 数据集实际 split: train **214,547** / val 800 / test 800(合计 216,147) —— 与 238,386 **对不上**, 原因未说明(UNVERIFIED) | [HF API datasets/guangyangmusic/PDMX-Synth cardData.dataset_info] |
| 乐器构成 / 钢琴比例 | 论文**没有给出**。我抽查了 HF test split 全部 800 条标签: 552/800(69%)只有 1 个 V: 声部; 含 `%%score` 花括号(大谱表/多谱表乐器)的 115/800(14.4%); 恰好是 `%%score { 1 \| 2 }` 的 28/800。说明钢琴/大谱表只占小部分。(只是 test split, train 分布 UNVERIFIED) | 本人统计, 数据经 datasets-server rows API 读取, 存于 `scratchpad\hf\pdmx_test\rows_*.json` |
| MusicXML→ABC | "We use the xml2abc script [xml2abc] to convert from MusicXML to ABC in batch mode" | [P1 v3:138] |
| 转换器版本 | 参考文献条目 `title={xml2abc 147}`, url wim.vree.org/svgParse/xml2abc.html | [P1 v3 main.bib:32-37] |
| 转换参数 | 论文**没写命令行参数**。从标签内容推断: `L:1/8` 固定(=`-d 8`)、`I:linebreak $` + `$` 保留原换行(即没用 `-x`)、每行 5 小节且行尾 `%N` 注释(≈`-b 5`)。推断, **UNVERIFIED** | [P1 v3:140-145]; 标签样本 |
| 规范化("nearly-canonicalize") | ①真实换行写 `$`; ②文本每 5 小节换一行, 保留转换器生成的 `%[小节号]` 注释; ③单位时值固定 `L:1/8`。脚注: "More could be done; e.g., voice numbering can still be swapped." | [P1 v3:138-146] |
| 文字 | 标题、乐器名、歌词、引号注释全部替换成 `<|text|>` | [P1 v3:148-149] |
| **钢琴专门处理** | 论文与代码中**都没有**(无跨谱表、隐形休止、连音显示、8va、踏板、楔形、延音线等规则)。只有上面 3 条格式化规则 | [P1 v3:138-149]; 仓库无数据代码 |
| 渲染 (i) | **MuseScore 3.6.2**, 输入 MusicXML 输出 PNG; 增强: 随机分辨率(MuseScore 的 resolution 参数)、随机裁边(均匀分布, 不裁到乐谱) | [P1 v3:162, 169] |
| 渲染 (ii) | **abcm2ps 8.14.15** 输入 ABC 输出 SVG, 再用 **CairoSVG 2.7.1** 转 PNG; 增强: 单张或多张拼接、50% 横向(landscape)、70% 加不同样式的小节号、统一设置左右边距、随机缩放 [0.9,1] | [P1 v3:163, 170-177] |
| 两路共有 | 背景灰度在 [192,255] 均匀采样 | [P1 v3:179] |
| 页面尺寸 / dpi | **论文未给**(UNVERIFIED)。datasets-server 报告的 test 图像尺寸: 宽 p10/50/90 = 428/816/1056 px, 高 335/816/2112 px, 高宽比中位 1.19, 最大 9.91, 53/800 张 > 4(可能是缩略后的尺寸, UNVERIFIED) | 本人统计 |
| 多页 | 渲染时"single image or multiple images concatenated"(只对 abcm2ps 路线写明)[P1 v3:172]; 推理时整张高图切段(见 §4.2)。**没有页数上限**, 但训练序列截断 4096 token、生成上限 2048 token, 长作品会被截断 [P1 v3:273, 334, 623] |
| 数据许可 | HF 数据集 cc-by-4.0, gated(自动同意) | [HF API cardData.license; 页面] |

### 3. Tokenizer
- BPE, 直接在 PDMX-Synth 训练集 ABC 上训练, **词表 4097** [P1 v3:224; v1 main.tex:242, 249 的注释写明含 `<|text|>` `<|image|>` `<|begin_of_abc|>` `<|end_of_abc|>` 等特殊 token]。
- 学到的复合 token 例: `CEG`(和弦/琶音)、`arpeggio`、` (3GAB`、` A>BA` [P1 v3:192-230]。
- **矛盾**: Legato 2 论文称其消融"maintain a vocabulary size of 2,048, identical to that of the original Legato" [P2:517] 与 Legato 1 的 4097 不一致; tokenizer.json 在 gated 模型库里(403), 无法核对 → UNVERIFIED。

### 4. 模型
#### 4.1 结构与规模
| 变体 | 视觉编码器 | 解码器 | projector | 解码器超参 | 出处 |
|---|---|---|---|---|---|
| Legato | `meta-llama/Llama-3.2-11B-Vision` 的 vision encoder, 836M, **冻结** | 101M, 从零训练 | 线性 5.9M | d_l=768, d_u=1526, L_d=18, 交叉注意力层 Γ={3,7,11,15} | [P1 v3:234, 268] |
| Legato_small | 同上 | 8.5M | 2.5M | d_l=320, d_u=448, L_d=8, Γ={3,5,7} | [P1 v3:236, 269] |
- 可训练参数: Legato 107M [P1 v3:464]。HF 页面显示 legato 0.1B、legato-small 10.9M 参数(只计保存的部分)[HF 页面]。
- 代码: `LegatoModel(MllamaForConditionalGeneration)`, 加载 vision_model 后 `requires_grad=False` [repo legato/models/modeling_legato.py:10-34, 57-70]; 保存时不存 `vision_model.*`(用时从 Meta 仓库加载, 需接受 Llama 3.2 许可)[modeling_legato.py:82-87; configuration_legato.py:13]。
#### 4.2 图像处理 / 多页
- 论文: 切成宽高比 ≤1:4 的重叠段, 每段按 Mllama 方式 resize/crop 成 4 个 448×448 tile; 编码输出 S×4×1025×(6·1280) [P1 v3:242-258]。
- 代码: 段高 = 4×宽, 步长 = 3×宽(相邻段重叠 1×宽)[repo legato/models/image_processing_legato.py:5-14]; `max_image_tiles: 4` [processing_legato.py:28-31]。多页就是纵向拼成一张高图后同样切段(HF legato-2 卡: CLI 把 PDF "rendered to one tall image")。
#### 4.3 训练
| 项 | 值 | 出处 |
|---|---|---|
| epochs / batch / lr | 10 / 32 / 3e-4 | [P1 v3:273]; [repo configs/legato.json:21-24] |
| batch 32 的构成 | per_device 2 × grad_accum 4 × 4 进程 | [configs/legato.json:23-24; configs/zero2.yaml:18] |
| 优化器 | AdamW β=(0.9,0.99), ε=1e-6, 线性调度, warmup 0.03, bf16, 序列截断 4096 | [P1 v3:273]; [configs/legato.json:20,25] |
| 并行 | DeepSpeed ZeRO-2, torch_compile | [configs/zero2.yaml:8; configs/legato.json:39]; [README.md:99] |
| 硬件 | 4 进程(4 GPU)单节点; GPU 型号与训练时长**未写**(UNVERIFIED) | [zero2.yaml:17-18]; [README.md:70] |
| 选 checkpoint | 每 5000 步在 800 条 val 子集上测, 取 ABC SER 最低: Legato 65k 步, small 60k 步(训练中评测用 beam 3)| [P1 v3:275]; [configs/legato.json:28-38] |
| 学习曲线 | 约 55k 步收敛 | [P1 v3:490] |
#### 4.4 推理
- beam 10, max length 2048, repetition penalty 1.1; PDMX-Synth 上 beam 3 [P1 v3:334]; [repo scripts/inference.py:26, 37]。fp16 可选 [README.md:62-64]。

### 5. 评测
#### 5.1 测试集
| 名称 | 规模 | 来源/构造 | 出处 |
|---|---|---|---|
| PDMX-Synth test | 800 | 同分布 | [P1 v3:337] |
| Camera / Rendered OpenScore String Quartets | 各 252 页 | 扫描 PDF(Camera)与由 MusicXML 渲染(Rendered) | [P1 v3:380-383]; HF `guangyangmusic/OpenScore-StringQuartets`(列 image_imslp, image_mscore, musicxml, filename; 252 条) |
| Camera / Rendered OpenScore Lieder | 各 64 页 | 人声谱表用白框遮掉, 只留钢琴 | [P1 v3:388-391]; HF `OpenScore-Lieder`(64 条, v1.2 见 [README.md:187]) |
| **IMSLP Piano Scores** | **32 整页** | 作者人工标注; 与 PDMX-Synth 无重叠; 只选 MuseScore/Verovio 之前年代的扫描 | [P1 v3:396-397] |
| OpenScore SQ violin parts(Verovio 渲染) | 256 页 | 只留两把小提琴, 偏向 SMT++ 的设置 | [P1 v3:587-589, 602] |
| JAZZMUS(手写) | — | 只说泛化有限, 无数值 | [P1 v3:328] |
- IMSLP 集的 GT: 论文说"publicly available in our codebase"[P1 v3:399], **但仓库里没有**; HF `guangyangmusic/IMSLP-Piano-Scores` 只有 `image` 和 `index` 两列(无 MusicXML)[HF API cardData.dataset_info], 是**隐藏 GT 的排行榜**: Space `guangyangmusic/IMSLP-Piano-Scores-leaderboard`, 提交 MusicXML 列表, 按 OMR-NED 排名, 用 efficient-musicdiff commit 646bef9 [Space src/about.py]。
- 排行榜结果(results.csv, 2026-11-10): Legato 0.442、GPT-5 0.944、Gemini-2.5-Pro 0.940; 他人提交最好 copista-28m-1.3.4 **0.164**、NSOMR-AR8-A2-SB 0.199、copista-2m 0.220、k92-homr-ft 0.249 [HF datasets/guangyangmusic/IMSLP-Piano-Scores-leaderboard-results/results.csv]。→ IMSLP 32 页上 Legato 已不是 SOTA。
#### 5.2 指标
| 指标 | 实现 | 出处 |
|---|---|---|
| TEDn(主指标) | OLiMPiC 实现, `flavor='lmx'`: 预测与 GT **都**剪掉 `<direction>`(力度/楔形/踏板/8va/文字)、`<barline>`、`<harmony>`、`<print>` 等; MusicXML 节点数 > 6000 时**从每个 part 末尾删小节**直到 ≤6000 | [P1 v3:291-295]; [repo scripts/compute_TEDn.py:10-31]; [utils/TEDn_eval/evaluation/TEDn_xml_xml.py:93-112] |
| TEDn_convert | 只在 SMT++ 输出能转 MusicXML 的样本上平均; 掩码在 `datasets/fail_mask_*.json` | [P1 v3:342]; [README.md:169-192] |
| OMR-NED | musicdiff(作者 fork `efficient-musicdiff`)`--ml_training_evaluation`; ABC 先转 MusicXML 再抽符号 | [P1 v3:309-314]; [repo scripts/compute_OMR-NED.py:64-69]; [requirements.txt:14] |
| CER/SER/LER(ABC) | **SER 是 BPE token id 序列的编辑距离 / 参考 token 数**(不是音乐符号); CER 按字符; LER 按行 | [repo legato/metrics/error_rates.py:12-35] |
| ABC→MusicXML(评测) | `utils/convert.py`: `cleanup_abc` → `python utils/abc2xml.py -`(**abc2xml v245**, Vree 原版 + 1 处改动: 判断空小节时把可见休止也算音符, 第 626 行)→ `software/mscore in.xml -o out.xml`(MuseScore 重写, 需要 GUI/DISPLAY=:0) | [repo utils/convert.py:8-9, 132-167]; [utils/abc2xml.py:25]; 与 NotaGen 自带 abc2xml v245 逐行 diff 只差第 626-632 行 |
| `cleanup_abc` 做什么 | `<\|text\|>`→"text"; **把 V:1 改成 nm="Piano" snm="Pno."**; 补齐 `%%score` 括号; 删 `strings=` 和 `w:` 歌词; 预测在小节号注释后被截断时, 用 `x` 休止补齐/截断后面的声部、补空声部 | [repo utils/convert.py:40-130] |
- 两个指标都把文字算进去(Legato 的 `<|text|>` 对上真实文本算错)[P1 v3:285]。
#### 5.3 主结果(v3, Table 1; 越低越好)
| 数据集 | 指标 | n | GPT-5 | SMT++ | Legato | Legato_small |
|---|---|---|---|---|---|---|
| Camera SQ | TEDn / TEDn_conv(n=18) / OMR-NED | 252 | 90.2 / 89.5 / 97.3 | 98.6 / 79.9 / 94.8 | **62.2 / 59.6 / 58.3** | 84.0 / 82.7 / 93.6 |
| Rendered SQ | 同上(n=28) | 252 | 92.5 / 91.9 / 97.5 | 97.9 / 81.4 / 94.3 | **61.2 / 59.2 / 32.6** | 78.8 / 79.0 / 88.7 |
| Camera Lieder | 同上(n=4) | 64 | 88.7 / 82.9 / 95.8 | 98.7 / 79.9 / 86.7 | **42.0 / 24.0 / 49.0** | 84.2 / 40.8 / 85.8 |
| Rendered Lieder | 同上(n=4) | 64 | 88.0 / 88.3 / 96.1 | 97.4 / 58.1 / 78.0 | **26.8 / 8.7 / 34.4** | 73.6 / 52.6 / 70.8 |
| **IMSLP Piano** | 同上(n=3) | 32 | 96.7 / 90.5 / 98.7 | 97.7 / 75.2 / 91.9 | **29.5 / 3.8 / 43.8** | 75.7 / 51.1 / 86.2 |
出处 [P1 v3:347-376]。v2(ICLR 版)IMSLP: Legato TEDn 29.7 / TEDn_conv 3.8 / OMR-NED **44.3**; Legato_small 76.9/43.7/86.7 [P1 v2 arxiv.tex:366-368]。Legato 2 论文引用的 Legato 1 数也是 44.3 [P2:363]。
- PDMX-Synth test(ABC): Legato CER/SER/LER = 23.3/25.8/31.7; small 36.4/39.2/45.9 [P1 v3:338]。
- SMT++ 的 **kern→MusicXML 转换失败率 88.9%-93.8%(IMSLP 29/32)[P1 v3:500-518]; Legato 输出"always converted"[P1 v3:342]。
- SQ 小提琴声部(Verovio 渲染, 256 页): SMT++ / Legato / small: CER_kern 30.7/16.7/50.6, SER_kern 42.6/19.1/55.5, LER 75.2/29.2/73.5, TEDn 95.0/7.7/35.0, TEDn_conv 64.5/8.7/35.9, OMR-NED 71.2/15.1/46.2; Legato 10.2%、small 27.9% 输出转不成 kern [P1 v3:594-611]。
- 通用 VLM(IMSLP, TEDn / OMR-NED): GPT-5 ABC 96.7/98.7, +ICL 74.7/93.3, MusicXML 86.6/94.4; Gemini 2.5 Pro 87.8/95.4, +ICL 78.6/93.7, MusicXML 80.3/94.3 [P1 v3:564-579]。SMT++ 用 `antoniorv6/smtpp_mozarteum` checkpoint(文中一处拼作 kmozarteum)[P1 v3:430-431]。
#### 5.4 消融(IMSLP 32 页, Table 2)
| 结构 / 训练数据 / 格式 | TEDn | OMR-NED |
|---|---|---|
| SMT++ / GrandStaff† / **kern | 97.7 | 91.9 |
| SMT++ / GrandStaff† / ABC+BPE | 74.6 | 70.9 |
| SMT++_large(177M) / GrandStaff† / ABC | 73.0 | 82.9 |
| SMT++_large / PDMX-Synth / ABC | 80.5 | 96.2 |
| Legato / PDMX-Synth / ABC | **29.5** | **43.8** |
†= SMT++ 式 system 级预训练 + 课程微调。作者结论: ABC+BPE 有用; SMT++ 加大模型/数据不涨(过拟合合成伪影); 改进来自冻结预训练编码器 + 结构 + PDMX-Synth [P1 v3:457-486]。
#### 5.5 多页
- 按宽高比分箱的 PDMX-Synth test 错误率图: 多页输入更难, 也更少见; 长序列在进入解码器前被截断 [P1 v3:615-623]。没有给数值表。

### 6. 作者承认的局限 / 报告的失败
- 冻结编码器, 微调编码器留作未来 [P1 v3:253, 413]; 手写谱泛化有限(JAZZMUS)[P1 v3:328]。
- 不做文字识别 [P1 v3:113]; 规范化不彻底("voice numbering can still be swapped")[P1 v3:138 脚注]。
- TEDn 只能截断到 6000 节点, 漏掉部分错误 [P1 v3:294-295]; OMR-NED 对 ABC 要先转 MusicXML, 可能引入误差 [P1 v3:314]。
- 多页 / 长序列被截断 [P1 v3:623]。
- 定性失败: BWV 802 中 16/8 分休止、32/16 分休止混淆, 一处还原号认成升号 [P1 v3:627]; Chopin Op.10 No.4 第一小节 ill-formed [P1 v3:664]; **Liszt Erlkönig S.558/4: 原谱省略了三连音记号, 模型按字面读成八分音符 —— "an unusual case absent from the training data"** [P1 v3:667]。
- HF 模型卡: 主要在合成数据上训练, 手写/差扫描/特殊版式可能下降; 全精度约 20GB+ 显存 [HF guangyangmusic/legato 页面, WebFetch 摘要]。

### 7. 发布了什么
| 资产 | 链接 | 许可 / 访问 | 出处 |
|---|---|---|---|
| 代码(训练/推理/评测, **无数据生成**) | github.com/guang-yng/legato | MIT | [repo] |
| legato 权重 | huggingface.co/guangyangmusic/legato(只含解码器+projector; 编码器从 meta-llama 拉) | MIT, gated(auto) | [HF API] |
| legato-small 权重 | huggingface.co/guangyangmusic/legato-small | MIT, gated(auto) | [HF API] |
| PDMX-Synth | huggingface.co/datasets/guangyangmusic/PDMX-Synth(parquet 19.1GB; 列 filename/image/transcription; README 为空) | cc-by-4.0, gated(auto) | [HF API; 页面] |
| IMSLP-Piano-Scores | 只有图像 + index, GT 不公开(排行榜) | cc-by-4.0 | [HF API] |
| OpenScore-SQ / -Lieder 评测集 | 含 image_imslp, image_mscore, musicxml | cc-by-4.0 | [HF API] |
| Demo | Space guangyangmusic/legato-demo(abc2xml 转 XML, abcjs 6.4.0 显示) | — | [Space 文件 abc_utils.py, config.py] |
| 后续模型 | legato-1.5、legato-1.5-YOLO(2026-02, 无卡片)、legato-2(见下) | — | [HF API models?author=guangyangmusic] |

### 8. Legato **没有**做的(对我们有用的空白)
1. **没有钢琴专门的标签规范化**: 只有换行/每行 5 小节/L:1/8/文字占位 4 条 [P1 v3:138-149]; 标签就是(推断为)stock xml2abc 147 的输出。我在 HF test 800 条标签上用 abcm2ps 8.14.15(与他们渲染所用同版本)跑: 75/800(9.4%)报 error, 其中大谱表组 24/115(20.9%); Legato 自己的 abc2xml v245 跑同样 800 条: 30 条有警告、1 条失败(详见下一节)。
2. **没有校验/修复循环**: 生成即输出; 唯一的后处理是评测时的 `cleanup_abc`(补括号、补 x、截断)[repo utils/convert.py:40-130]; 没有语法 gate、没有渲染比对、没有 agent。
3. **没有页间拼接逻辑**: 多页 = 拼成一张高图一次读完, 受 2048/4096 token 截断限制 [P1 v3:273, 334, 623]。
4. 不识别文字(Legato 2 才做)、编码器冻结、只有印刷体。
5. 评测 TEDn(lmx)把 direction(力度、楔形、踏板、8va、文字)整个剪掉 —— 这些钢琴记号在主指标里不计分 [TEDn_xml_xml.py:93-112]。
6. 训练分布偏简单: 69% 单声部(test 抽样), Legato 2 也承认 PDMX-Synth "often low and sparse ... simplistic, single-voice" [P2:975]。

### Legato 2
| 项 | 内容 | 出处 |
|---|---|---|
| 论文 | "LEGATO 2: Toward Multimodal Sheet Music Recognition and Understanding", arXiv 2607.05769, 2026-07-07(v1), 23 页; 作者 Guang Yang*, Brian Siyuan Zheng*(equal), Victoria Ebert, Noah A. Smith; NeurIPS 2026 模板(`neurips_2026.sty`), 录用情况 UNVERIFIED | arXiv API; TeX 源 |
| 流程 | ① YOLOv8-m(~26M)切 system(从 U-MusT(Jung et al., IEEE TASLP 2025)发布的只训练过钢琴谱的 checkpoint 出发, 用 1,024 张人工标注页微调: 512 来自 PDMX-Synth train, 512 来自 IMSLP); 框左右拉满页宽, 第一个框顶对齐页顶、最后一个框底对齐页底 ② VLM 逐 system 自回归识别 P(a_i \| a_<i, u_i) ③ 规则转换器把 system-level ABC 合并成标准 ABC | [P2:189, 208-225] |
| **任意长输入** | 按 system 顺序处理, 跨页连续; "enabling better scaling to arbitrarily long inputs" —— **核实** | [P2:128, 372] |
| **1,024 token 上下文** | a_<i 左截断到 1,024 token, 最大上下文 2,048, 另 1,024 给当前 system a_i; 训练时同样左截断 —— **核实** | [P2:228; 附录 A.1 P2:661-667] |
| **规则合并, 失败就丢尾部** | "this merging process occasionally fails due to ill-formed syntax generated by the VLM. In such cases, we iteratively discard the terminal system-level ABC outputs until the merge succeeds." —— **核实** | [P2:690-694] |
| **无校验器** | 论文没有任何语法校验、渲染比对或修复/重识别循环(只有上面的"丢尾部直到能合并")。属于"论文未提", 不是作者声明 | 通读 [P2] |
| VLM | 与 Legato 1 同结构(Llama-3.2-11B-Vision 编码器冻结 + 小解码器从零训), 可训练 113.7M; lr 3e-4, batch 32, **5 epochs**, cosine, warmup 0.03, AdamW(0.9,0.99,1e-6); 180 L40 GPU 小时; YOLO 1×A100 6 小时 | [P2:232, 673-677] |
| Tokenizer | BPE + byte fallback(243 个 UTF-8 字节起步), 在**保留文字**的 PDMX-Synth 语料上训练(歌词仍排除), 词表 4096(在 2048/4096/8192 中按验证集选) | [P2:261-264, 545] |
| 选模型 | 新建 130 页验证集(OpenScore SQ + Lieder, 与测试集不重叠), 网格搜 repetition penalty {1.0,1.1,1.2} × beam {1,2,5,10}; Legato 2 最佳 = beam 1, rp 1.1(验证 OMR-NED 46.8); Legato 1 最佳 = beam 10, rp 1.1(70.2) | [P2:337, 1020-1060] |
| 主结果 OMR-NED(页级) | PDMX-Synth test(**411 页**): Audiveris 56.3 / Gemini 3.1 Pro 90.3 / Legato 1 28.6 / **Legato 2 23.5**; Rendered SQ 64.6/93.5/32.9/**17.1**; Camera SQ 75.4/94.1/58.2/**31.6**; Rendered Lieder 76.9/90.9/39.5/**27.6**; Camera Lieder 85.8/91.7/44.9/**43.6**; **IMSLP Piano 71.5/89.1/44.3/34.2** —— 协调者给的 34.2 vs 44.3、23.5 **均核实** | [P2:353-365] |
| 消融 | Legato1 → +SS(system 分割)→ +BF(byte fallback)→ +V4096† → +V8192; IMSLP: 44.3 → 34.3 → 35.1 → **34.2** → 37.8; 验证集 70.2 → 48.5 → 48.5 → 46.8 → 52.8 | [P2:578-596] |
| 其他消融 | 深解码器 D-Dec IMSLP 33.1、宽解码器 41.2、Qwen3-VL-2B 骨干 38.4; naive BPE(含文字)IMSLP 77.2 | [P2:950-969, 1002-1017] |
| 多页 | 完整 OpenScore Lieder(1-37 页), 按累计宽高比 5 箱 × 100 = 500 份(渲染图像); Legato 2 各箱都优于 Legato 1 且退化更慢(只有图, 无数值表) | [P2:376-389] |
| YOLO | 204 张测试 mAP50:95 0.804, mAP50 0.990, P 0.990, R 0.994; 人为合并/删框后 Rendered SQ OMR-NED 47.4 | [P2:707-722] |
| 文字 | Camera SQ 上 CER: Legato 2 总 24.8(Audiveris 73.8, Gemini 58.1); Unordered-CER 25.1 vs PaddleOCR 85.5 | [P2:400-433] |
| 乐谱理解 | Legato 2 转写作上下文: MusiXQA G-Acc Gemini 3 Flash 8.4→20.1(L1)→25.3(L2); SSMR-Bench Gemini 3.1 Pro 71.4→84.8→92.7 | [P2:443-474] |
| 局限 | 没做充分的分模块消融; YOLO 误差传播未量化; 合成→真实分布差 | [P2:1417] |
| **标签管线是否变化(与 claim a 有关)** | **没有换转换器**: 仍用 PDMX-Synth 的标准 ABC a*(按声部排列), 只是用规则转换器按 `$` 把每个声部切成 system 再按 system 合并、附上 `%%score` [P2:247-250, 684-688]; 文字不再替换为 `<|text|>` [P2:263]。论文**没有**提到 xml2abc 版本变化、钢琴规范化或任何新的清洗规则 | [P2] |
| 发布 | 论文: "will release data and code upon publication" [P2:166]; HF `guangyangmusic/legato-2`(2026-10-05 建, 11-03 更新)已有权重 `model.safetensors`(~0.9B, BF16, Llama 3.2 社区许可)+ `segmenter.pt`(YOLO, AGPL-3.0), gated(manual)。GitHub guang-yng 账号下**未见** Legato 2 代码仓库(2026-11-13 查 API) | [HF API]; GitHub API |
| HF 卡上的数 | WebFetch 摘要读出的卡片表: IMSLP 36.6、PDMX-Synth test 21.7、Camera Lieder 38.3 等, 与论文表不同; 卡片称评分走 abc2xml + MuseScore 3.6.2 重写, 默认贪心(beam 1)、rp 1.1、max 2048、YOLO conf 0.7 / imgsz 640。卡片原文需登录, 未逐字核对 → **UNVERIFIED** | [HF guangyangmusic/legato-2 页面, WebFetch] |

### Transcoda(相关先行工作: 规范形 + 语法约束解码)
- arXiv 2605.10835(2026-05-11), Daniel Dratschuk, Paul Swoboda; 代码 github.com/btrkeks/transcoda [Transcoda main.tex:113]。
- 目标 **kern; 数据: 用打补丁的 `musicxml2hum` 从 PDMX 等转换(原版对 >10% PDMX 段错误, 补丁后 <0.07%), 过滤坏文件, 然后 **21 步 kern 规范化**(去非记谱 spine、去不可见元素如回放用倚音休止、token 内字符排序和和弦音升序、修冲突临时记号等), "ensures a near-deterministic mapping between visual input and textual encoding" [main.tex:229-279]。
- 可选的 **GBNF 语法约束解码**(xgrammar)+ Python 侧维持 spine 数/行宽的 logits processor, 保证格式合法, 对编辑距离影响很小 [main.tex:302-311, 409]。
- 59M 模型, 单 GPU 6 小时; 自建 Verovio 合成基准 OMR-NED 18.46%(Legato 43.91%), Polish 扫描 63.97%(SMT++ 80.16%, Legato 86.73%); **去掉规范化 OMR-NED 18.71% → 82.51%** [main.tex:53-55, 385-400]。
- 与我们的关系: 它证明了"目标规范化"对 OMR 训练至关重要, 是我们 ABC 标准化(std_one)的直接先例(kern 侧); 我们的不同点要落在: ABC 侧、钢琴记谱的显示约定(连音号显示、8va、踏板、跨谱表、楔形)、用 abcm2ps/abc2xml/abctoolkit 多工具一致性作为验收、以及 agent 的校验循环。

## Verifying contribution a: Legato / stock xml2abc vs our standardisation

> 待验证的说法(a): "Real piano scores have common problems that stock xml2abc cannot handle; we built code/rules that fix them automatically."
> 实验脚本与全部输出都在 scratchpad `claimA\`(`scripts\run_exp.py`, `scripts\pdmx_m2ps.py`, `scripts\pdmx_a2x.py`, `out\results.json`, `out\abc\*.abc`, `pdmx_m2ps\summary.json`, `pdmx_m2ps\a2x_summary.json`)。

### A. Legato 到底用的哪个转换器 / 做了什么处理
| 环节 | Legato 用的 | 出处 |
|---|---|---|
| MusicXML→ABC(造标签) | xml2abc, 参考文献写 **"xml2abc 147"**, batch mode; 参数未公开(推断 `-d 8 -b 5`, UNVERIFIED) | [P1 v3:138]; [P1 main.bib:32-37] |
| 标签后处理 | 只有: `$` 换行、每行 5 小节 + `%N`、`L:1/8`、文字→`<|text|>` | [P1 v3:138-149] |
| 标签生成代码 | **未发布**(仓库全部历史无此代码) | [repo git log --all] |
| ABC→MusicXML(评测) | abc2xml **v245** + MuseScore 3.6.2 重写; 前置 `cleanup_abc`(V:1 改 nm="Piano"、补括号、删歌词、x 补齐被截断的声部) | [repo utils/convert.py:8-9, 40-167]; [utils/abc2xml.py:25] |
| 渲染 | abcm2ps 8.14.15(ABC 路线)/ MuseScore 3.6.2(MusicXML 路线) | [P1 v3:162-163] |
- xml2abc 147 本身拿不到: wim.vree.org 只提供最新版(177), `xml2abc.py-147.zip` 返回 404, Wayback 只存了 143 与 145。实验用 **stock 145**(2023-03-29, 可得的最接近 147 的版本)作 147 的替身, 并用 **stock 177**(2026-06-15 最新)作上界。两者都是 Vree 原版(`scratchpad\x2a147dl\v145\`, `v177\`)。
- 注意: pdf2abc 里叫 "v143" 的引擎是 **NotaGen 改过的 143**(`third_party/NotaGen/data/xml2abc.py:16` "Small revisions made for NotaGen to improve the succuess rate of conversion"), 与 Vree 原版 143 有多处差异(本人 diff: 编码、`continue/resume` 方向容错、per-minute 空值、`!stemless!` 等), 也不是 Legato 用的 147。
- stock xml2abc 在 147 之后修过与钢琴直接相关的问题(据 v177 自带 changelog): v169 空谱表、**v170 跨谱表(staff change)改在 sortMeasure 里判定**、v171 倚音时值、**v172 倚音里开始/结束的连奏线**、v175 空小节 [scratchpad `x2a147dl\v177\xml2abc_177\xml2abc_changelog.html`]。即 Legato 所用 147 不含这些修复。

### B. 我们的规则覆盖的钢琴问题(分类)与 Legato / stock 的情况
规则出处: `fapvar/docs/edit_rules.jsonl`(括号内为文件行号, R01-R78)、`fapvar/scripts/abcstd/std_one.py:2-43`(S0-S39 docstring)、`stage_check.py:2-12`(T1-T8)、`omr_rules.jsonl`(O01-O61, 10 类)、pdf2abc `tools/xml2abc_updated/prepass.py:33-88`(XML 预处理开关)与 `postfix.py:39-67`(ABC 后修开关)。"Legato 处理?" 一列只依据已公开的论文与代码。

| # | 类别 | 我们的规则 / 代码 | stock xml2abc(145/177)实测 | Legato 处理? |
|---|---|---|---|---|
| 1 | 跨谱表音符 `[I:staff±n]` | R22(22) R23(23) R43(40) R49(46) R58(55) R73(78) R77(70); prepass `rehome_cross_staff_notes`; S15/S34/S38 | 本身写得出 `[I:staff]`; 10 首往返后谱表 F1 = 1.0(v145 在 Schumann op13/01 有约 2 个音落错谱表: F1 0.9957, 不计谱表 1.0; v177 修好)。**真正的问题在下游**: abc2xml 只在花括号里恰好一个声部带 nm= 或写 `{*` 时才合成一个两谱表 part(R43)。PDMX-Synth test 800 条中 9 条 abc2xml 报 "could not relocate to staff"(全是大谱表组); 套上 Legato 的 cleanup_abc 后, 钢琴不是第 1 声部的(如 `%%score 1 { ( 2 6 ) \| ( 3 4 5 ) }`)仍分别有 204/6/4 条警告(样本 187/205/441), 跨谱表音落错 part | 无; cleanup_abc 只改 V:1 [convert.py:43-48] |
| 2 | 一个谱表多声部 / 声部布局 | R05 R18 R37 R61(58) R72(77) R75(68); prepass `order_staff_voices_*`, `absorb_*`, `fold_voice_into_chords` | 按 MusicXML voice 原样输出, 音不丢(F1 1.0); 布局与人工金标不同的变奏 177/443(NotaGen-143)[pdf2abc converter-diff-v1/summary.md:17] —— 属"约定不一致", 不是"不能处理" | 无(论文脚注承认声部编号可互换 [P1 v3:138]) |
| 3 | 隐形休止 x 的时值 | R09 R25 R29 R40(37) R44(41) R51(48) R57(54) R71(76); S7/S9/S17/S28 | **真问题**: 写出 `x/6`(Chopin op2/03: abcm2ps "Bad length divisor"×3, abc2xml "illegal duration 1/6"×3)、`x19`/`x5` 之类(Beethoven op35/02、Schumann op13/01: "Note too much dotted" ×1/×3)。PDMX-Synth test: "Note too much dotted" 35 条、"Bad length divisor" 5 条 | 无 |
| 4 | 隐藏/回放内容(隐藏力度、不可见音、cue) | 技能文档"隐藏回放力度"; prepass `drop_invisible_dynamics`, `neutralize_playback_voices`, `strip_invisible_note_artifacts` 等 | 本实验未单独测(UNVERIFIED) | 无 |
| 5 | 倚音 | R27(27) R46(43) R49 R54(51) R73 R77; S11/S12/S15/S20/S27/S34/S38 | 倚音本身往返正确(F1_grace 1.0); **v145 丢倚音相关连奏线**: Mozart k331/02 往返 slur 46→28, v177 恢复到 46(对应 changelog v172) | 无; 所用 147 < 172(推断会受影响, UNVERIFIED) |
| 6 | 8va | R32(31) R35(34) S2; postfix `repair/drop_silent/align_octave_brackets` | octave-shift 往返数量对(2→2), 但 stock 在只有 x 的声部也写 `x2!8va(! x!8va)!`(Chopin op2/03 共 6 个 8va 标记, 金标 2 个) | 无 |
| 7 | 连音号显示 | R29 R36(35) R64(61); S3; `[I:tuplets]` | stock 每组都画数字(不写 `[I:tuplets]`); 语义无损, 但与真实印刷"只标前几组"的惯例不符。**Legato 论文自己报告的失败案例**: Liszt S.558/4 原谱省略三连音记号, 模型读成八分音符, "an unusual case absent from the training data" [P1 v3:667] | 无 |
| 8 | 踏板 | R78(71) S39; prepass `strip_dense_pedals`, `relocate_pedals_to_bottom` | 原样写 `!ped!`/`!ped-up!`(Beethoven op35/02 3 对), 往返保留 | 无(定性例称能预测踏板位置 [P1 v3:667]) |
| 9 | 楔形 | R31(30) R62(59); postfix `repair_hairpins`, `untangle_crossed_hairpins` | 10 首中往返数量一致, 未观察到重叠楔形 | 无 |
| 10 | 延音线/连奏线(跨声部、连到不同音) | R08 R26 R33(32) R34(33) R55(52) R56(53) R67(72); prepass `reunite_cross_voice_ties`, `remove_dangling/duplicate_slurs` | **真问题**: Brahms op24/05、Rachmaninoff op42/02 出现 "tie between different pitches"(abc2xml 改成 slur)。PDMX-Synth test: abcm2ps "Bad tie" 12 条, abc2xml "tie between different pitches" 14 条 | 无 |
| 11 | 谱号变化 | R11 R12 R39(36) R65(65) S1; postfix `collapse_redundant_clefs`; prepass `sync_clefs_across_voices` | 语义对; 多写重复谱号(内联谱号数 stock/金标: Schumann 20/17, Liszt 12/10, Mozart 4/2) | 无 |
| 12 | 力度写法 | R59(56) S30; prepass `normalize_dynamics` | stock 把 sf 写成文字 `"^sf"`(Beethoven op35/02 ×3)。Legato 规范化把所有引号文字变 `<|text|>`, 这些力度就不再是音乐符号 | 无(文字全部占位) |
| 13 | `!courtesy!` 等未定义装饰 | R21(21) R70(75) | PDMX-Synth test: abcm2ps "Decoration !courtesy! not defined" 8 条, "!6!" 1 条 | 无 |
| 14 | 两音震音 | R16(16) R57 | PDMX-Synth test: "Decoration !///-! not defined" 1 条 | 无 |
| 15 | 换行/排版 | R66(66) R74(67) S35/S36 | 用 Legato 式每行 5 小节(`-b 5`)时, 10 首中 5 首 abcm2ps 报 "Line too much shrunk"(画出的行被挤压); PDMX-Synth test 21 条 | 无(强制每行 5 小节) |
| 16 | 和弦 > 8 音 | R63(60) | 未观察到 | 无 |
| 17 | 跨声部临时记号 | R45(42) S10; prepass `normalize_unison_accidentals` | 未单独测(UNVERIFIED) | 无 |
| 18 | 转换器崩溃 | pdf2abc xml2abc_updated README: 方向类型 continue/resume、绑定到不存在声部的方向会让上游中止 | 10 个切片上 stock 145/177 都没崩(需 `-X utf8`, 否则 Windows 控制台编码报错——环境问题)。整曲上 NotaGen-143 缺 23/466 个变奏 [summary.md:10] | 未知 |

### C. 实验 1: 10 个 RomanticGold 切片, stock xml2abc vs 我们的金标
设置: 源 = `fapvar/data/RomanticGold/processed/<作品>/NN-full.musicxml`(均为单 part 两谱表)。stock = `python -I -X utf8 xml2abc.py -d 8 -b 5 src`。每个 ABC 都 ①用 abcm2ps 8.14.15(pdf2abc `third_party/abcm2ps-src-v8.14.15/abcm2ps.exe`)渲染, 收集 error/warning; ②用 **Legato 仓库的 abc2xml v245** 转 MusicXML(不跑 MuseScore 那一步); ③与源逐音比较: 键 = (小节序号, 起点, 谱表, MIDI 音高), 报 F1(倚音单独比)。金标 = 同目录 `NN-full.abc`(只读, 未改动)。

| 样本 | stock v145 | stock v177 | 金标 NN-full.abc |
|---|---|---|---|
| Chopin/op2/03 | F1 0.980; abcm2ps: Bad length divisor×3, Line too much shrunk×2; abc2xml: illegal duration 1/6×3 | 同左(shrunk×1) | F1 0.981; 只有 1 个 Line overfull 提示; slur 76(源 82) |
| Chopin/op12/02 | F1 1.0; Line too much shrunk×4 | 同左 | F1 0.984; slur 84(源 87); pedal 2→0 |
| Brahms/op24/05 | F1 1.0; shrunk×2; abc2xml tie between different pitches×1 | 同左 | F1 0.998; overfull×1 |
| Beethoven/op35/02 | F1 1.0; Note too much dotted×1, shrunk×1 | 同左 | F1 **0.633**(华彩两小节在金标中重排, 逐小节对齐错位; 音符总数 324=324); pedal 3→0 |
| Liszt/s141/02 | F1 1.0; 无报错 | 同左 | F1 1.0; overfull×1 |
| Schubert/d760/02 | F1 1.0; 无报错 | 同左 | F1 1.0; overfull×2 |
| Rachmaninoff/op42/02 | F1 1.0; abc2xml tie between different pitches×1 | 同左 | F1 1.0 |
| Schumann/op13/01 | F1 0.996(不计谱表 1.0); Note too much dotted×3 | F1 1.0; dotted×3 | F1 1.0 |
| Hamelin/Paganini/02 | F1 1.0; 无报错 | 同左 | F1 1.0 |
| Mozart/k331/02 | F1 1.0; shrunk×1; **slur 往返 28(源 46)** | F1 1.0; slur 46 | F1 1.0; slur 46 |

结论: ① stock(v145)在 10 首中 **6 首**产生 abcm2ps error(不计 Line overfull/underfull 这类提示), 3 首有 abc2xml 警告; 金标 0 个 error(只有 Line overfull 提示)。② **音级语义(音高/起点/谱表/倚音)stock 几乎都保住了**(F1 ≥ 0.979; 9/10 不计谱表为 1.0); 金标在这一指标上并不更好, 且因我们的规范化(踏板删减 R78、华彩小节重排、删悬空连奏线)比源少了一些记号。

### D. 实验 2: Legato 已发布标签本身(PDMX-Synth test, 800 条)
`<|text|>` 按 Legato 自己的 cleanup 换成 "text"(convert.py:41)后:
- abcm2ps 8.14.15(Legato 渲染用的同版本): **75/800(9.4%)报 error**; 大谱表组(`%%score` 含花括号)**24/115(20.9%)**, 其他 51/685(7.4%)。按文件计: Note too much dotted 35, Line too much shrunk 21, Bad tie 12, `!courtesy!` not defined 8, Bad length divisor 5, `!///-!` 1, Too many voices per staff 1, 其他 5 [scratchpad `claimA\pdmx_m2ps\summary.json`]。
- Legato 的 abc2xml v245: 1 条直接失败(无 XML, 大谱表组); 30 条有警告(大谱表组 20): tie between different pitches 14, could not relocate to staff 9(全为大谱表组), duration too small 4, illegal duration 3, misplaced symbol 3 [`claimA\pdmx_m2ps\a2x_summary.json`]。
- 这些 error 类别与我们的规则一一对应(R40/S9、R66、R33/R56、R21、R10/R40、R16/R57、R43)。注意: abcm2ps 的 error 多数不致命(仍出图), 但会少画/画错; 且不知道 PDMX-Synth 的图是用规范化前还是后的 ABC 渲染(UNVERIFIED)。

### E. (Removed: metrics from the predecessor projects are obsolete; per the user, 2026-11-13, they are not cited)

### F. 结论: claim (a) = **PARTLY(部分成立)**
- **成立的部分**: stock xml2abc(含 Legato 所引 147 一代)对真实钢琴谱会输出下游工具读不了或读错的 ABC —— 不可表示的 x 时值、连到不同音高的延音线、未定义装饰(`!courtesy!`、旧震音写法)、x 上的 8va、文字力度、强制换行导致的挤压, 以及(147 一代)倚音连奏线丢失、个别跨谱表音落错谱表; abc2xml 一侧, 钢琴不是首个 part 时跨谱表音无法归位。这些在 Legato 已发布的 PDMX-Synth 标签里直接测得到(9.4% 的标签 abcm2ps 报 error, 大谱表组 20.9%), 而 Legato 的论文/代码没有任何针对性处理; 我们的 R/S 规则逐类覆盖, 并以 abctoolkit + abcm2ps + 两版 abc2xml + music21 往返(T1-T8)验收。
- **不成立/言过其实的部分**: ① "cannot handle" 太强 —— 10 个切片上 stock 的**音级语义几乎无损**(F1 ≥ 0.979), 跨谱表、多声部、倚音、连音本身都能转; ② 我们的一部分规则是**约定/显示风格选择**(连音号只标前几组、踏板只标开头、谱号去重、声部布局、`{*`), 不是修 bug, 有的还删掉了源里的记号(踏板、悬空连奏线); ③ "automatically" 只对 std_one 的 S0-S39 成立, 技能文档里仍有需要对照 PDF 人工判断的步骤(隐藏力度、楔形起止、R61 并声部要看图)。
- **建议写法**(可辩护):
  > "Off-the-shelf MusicXML→ABC conversion (xml2abc, the converter used to build PDMX-Synth) preserves most pitches and onsets, but on real piano scores it routinely emits ABC that downstream renderers and parsers reject or misread — unrepresentable spacer-rest durations, ties between different pitches, undefined decorations, octave brackets on invisible rests, text-encoded dynamics, and cross-staff notes that abc2xml cannot relocate. In the released PDMX-Synth test labels, 9.4% (20.9% of grand-staff scores) trigger abcm2ps errors. We define a piano-specific ABC standard (N rules) and an automatic normaliser (S0–S39) whose output passes abctoolkit, abcm2ps and two abc2xml versions with note-identical round trips; it also enforces engraving conventions (tuplet-number visibility, pedal/8va placement) that the stock converter leaves to chance."
  
  正文里应把"修错误"与"统一约定"分开报告, 并给出 stock vs ours 的工具链错误率。
