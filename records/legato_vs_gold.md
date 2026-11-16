# Legato 标签 vs 我们的 gold ABC：同一乐谱的对照（2026-11-13）

> 目的：检验假设「MusicXML 转出的 ABC（Legato 的 PDMX-Synth 标签）在钢琴谱上有系统性错误——声部过多、碎片/隐形休止声部、跨谱表写坏——而我们的标准化修掉了它们」。
> 所有数字都由脚本算出；脚本与原始结果在
> `C:\Users\bensv\AppData\Local\Temp\claude\f532ecc660f63257\a79d802b-09cf-4d41-a427-98f159cbc041\scratchpad\legato_vs_gold\`
> （`scripts/run_all.sh` 按顺序列出全部命令；`results/` 为输出）。下文【未验证】表示没有做独立核实的判断。

## 0. 结论摘要

| 假设的组成部分 | 结论 | 主要依据（tier C = 30 首 / 362 段；B = 4 首 / 82 段；A = 1 首 / 4 段） |
|---|---|---|
| 声部过多 | **成立：声明的声部多；真正发声的声部只多一点** | 每段声明声部数 Legato 5.33 vs gold 2.98（B 6.43 vs 3.40；A 5.0 vs 3.5）；≥5 个声部的段 60.2% vs 1.9%（B 85.4% vs 1.2%）。但**有实音的**声部只是 3.12 vs 2.98（B 3.68 vs 3.40），发声声部比 gold 多的段只占 11.0%（B 15.9%） |
| 碎片 / 隐形休止声部 | **成立** | 87.0% 的段（B 89.0%，A 3/4）至少带一个整段只有 x/z 的声部，gold 是 0%；没有实音的「声部·小节」占比 0.525 vs 0.174（B 0.583 vs 0.226）；只有 x 的小节 25,341 vs 6,209（4.1×）；碎片声部（有音的小节 < 25%）比 gold 多的段占 10.5%（gold 比 Legato 多的只有 0.6%） |
| 跨谱表写坏 | **不成立**（只要用 Legato 自己的评测预处理） | 每个音的谱表与 gold 不一致的只有 19/143,181 个音（0.013%；B 5 个，A 0 个）；`[I:staff]` 的个数也几乎一样（1,642 vs 1,646）。不做 cleanup 的话，abc2xml 会把 1.8% 的音放到错的谱表上，但那是标签里 `nm=<\|text\|>` 不带引号造成的工具问题，不是谱面写错了（§4.3） |
| 我们的标准化修掉了这些问题 | **成立（就可测项目而言）** | gold 362 段：abcm2ps 8.14.12 报错 0 段 vs Legato 31.5%（917 条；B 29.3% / 385 条；A 3/4）；abc2xml（abctoolkit 版和 Legato v245 版）报错类消息 gold 都是 0，Legato 30 个标签中有 17 个报错（147 条）；同一小节各声部时值不一致：gold 0 小节 vs 17 小节 |

**同样重要的反面结论：**
- Legato 标签的**音符内容几乎完全正确**：音高 + 起点的平均 recall 0.992、precision 0.990（A 0.998）。这里剩下的差异，大部分来自 gold 的编辑决定，还有一部分是 **gold 自己的错**（§5）。
- 跨谱表写法（`[I:staff]`）xml2abc 本来就保留得很好。
- 结构问题会随曲长**放大**：xml2abc 的声部数是整首曲子共用的，长的变奏曲里每一段都要背着全曲最多的声部数。PDMX-Synth 偏向短曲（≤50 小节的收录 89%，>800 小节的只收 6%）。在全部 Synth 钢琴标签上（整首、不受控，§6），声部数是 3.27 vs gold 2.94，≥5 个声部的占 10.5% vs 1.4%，效应**明显比本文的分段对照小**。
- 我们发现了 gold 的两类真实缺陷：八度谱号丢失，6 段音高差 1–2 个八度；!mf!/!mp! 在多首里丢失。都需要修（§5.1）。

---

## 1. 重叠情况（Step 1–2）

**匹配方法**（`ours_feat.py`, `pdmx_candidates.py`, `synth_lookup.py`）：对 41 个 raw mxl（33 首 gold 作品，加上没有 gold 的 Gelinek、Mason Ma、Milliken、Viabelli_50、Rach op43、Piano Ninja，以及几个重复文件），候选有两个来源：(K) 标题/作曲家关键词，(N) 数值筛选（小节数是我们的 0.97–2.2 倍，每小节音数相差 ±12%；PDMX 的 bars/n_notes 是展开反复后的数）。共 12,446 个候选。每个候选的 mxl 都用同一份解析代码按内容比对：`pitch_overlap`（音高多重集的交 / 较大的一边）和 `meas_identical_frac`（整小节 (onset, midi) 完全相同的比例，用 difflib 对齐）。判定标准：identical = 0.90 / 0.95；near = 小节相同 ≥ 0.30 且 pitch ≥ 0.80（光看 pitch_overlap，无关的曲子也能到 0.80，所以必须同时看小节）。

| gold 作品 | PDMX 匹配（小节相同比例 / pitch 重叠） | 在 PDMX-Synth 里？ |
|---|---|---|
| Happy Birthday / Cyprien Katsaris | 1726246 identical（1.00/1.00） | **是，train split** |
| Alyabyev / Nightingale | 5412208 identical | 否 |
| Bach / bwv988 | 1214786、48072 都是 identical | 否 |
| Beethoven / op120 | 5101178 identical；713836 near（0.79/0.97） | 否 |
| Liszt / s141 | 5849889 near（0.87/0.99，同一份谱的另一版） | 否 |
| 其余 28 首 | 无内容匹配（只有同名的其他编配，或完全没有） | — |

- 33 首 gold 里：**5 首**在 PDMX 里有同一上传（或修订版），只有 **1 首**（4 段）出现在发布的 PDMX-Synth 里（拿到了全部 216,147 行的 filename，覆盖 train/val/test；`synth_index.py` 只读 filename 和 transcription 两列）。
- 缺席的原因（`why_absent.py`）：Synth 按长度强烈过滤。PDMX 各长度段被收进 Synth 的比例：≤50 小节 0.893、50–100 小节 0.759、100–200 小节 0.534、200–400 小节 0.308、400–800 小节 0.149、>800 小节 0.059（论文写的是「宽高比 > 10 的排除」）。上面 4 首缺席的都在 224–2,510 小节、10–58 页之间。
- 另有 3 首 raw mxl 会让 **stock xml2abc（v174）直接崩溃**：Chopin op12、Chopin op2 报 `ValueError: wrong direction type`，Schumann op13 symphonic-etudes 报 `KeyError: 5`。按 Legato 的流程，这些曲子根本进不了数据集。这本身就是转换损失，也让 tier C 少了这 3 首。
- **TAVERN**（来源是 kern）：在 PDMX 标题里按 WoO/K 号和主题名检索（`tavern_search.py`，没有按内容核对）。24 首里只有 K265（Ah vous dirai-je，10 条命中，其中 4 条在 Synth 里）有相关的上传；B063 和 B070 的命中是无关的曲子，K354 的命中是一首同名歌曲，其余都是 0。来源不同，比较会把来源差异和标签差异混在一起，所以**不纳入**本对照。

**为此设了三个层级（tier）**（`make_labels.py`）：
- **A_released**：发布的标签原文（1 首）。
- **B_repro_pdmx**：在同一个 PDMX mxl 上**复现** Legato 的标签流程（4 首）。
- **C_repro_ours**：在**我们的** raw mxl 上复现同一流程（gold 正是从这些 mxl 派生的，所以这是最受控的比较；30 首）。

**复现方法的依据与验证**（`repro.py`）：论文 §3.2 写的是 stock xml2abc batch、`L:1/8`、真实换行写 `$`、每行 5 小节加 `%N`、文本换成 `<|text|>`；没写版本和参数。我们用 W. Vree xml2abc **v174**，参数 `-d 8 -b 5`，在 61 个发布标签（Katsaris + 60 个随机 test 行，PDMX mxl 都在本地）上逐行比较「去掉文本后的规范形式」：**55/61（90.2%）完全一致**，平均行级相似度 0.984；v143 的完全一致数是 0。不一致的几处：倚音时值（`{c}` vs `{c/}`）、倚音外围的连奏线、`^^` 拼写、Z: 行；另有 2 首整体不同（PDMX mxl 的版本可能不一样）。因此 B/C 是「复现」而不是「发布」，个别倚音、连奏线细节可能和真实标签不同【未验证到逐个音】。一致性的旁证：同一首 Katsaris，A 和 C 的所有指标都一样（recall 0.998、声部 5、abcm2ps 错 5 条）；B 和 C 在 5 首共有作品上也几乎一样（表 2 最后一列）。

## 2. 对齐与指标（Step 3，`compare.py`）

- Legato 一侧：标签先经过 **Legato 自己的评测预处理**（`legato_repo/utils/convert.py` 的 `cleanup_abc` 中不截断的部分：`<|text|>`→`text`；V:1 改成 `nm="Piano" snm="Pno."`；补全 %%score 的括号；去掉 strings= 和 w:；我们读过源码后重写在 `compare_lib.legato_cleanup` 里），再用 **Legato 的 utils/abc2xml.py（v245，`python -I -X utf8`，在单独的 cwd 下运行）** 转成 MusicXML。gold 一侧用项目的 abctoolkit abc2xml（stage_check T4 用的那个）。
- 对齐：先按每小节的音高多重集做粗对齐，再在 variations.txt 给的起点和粗对齐的前 5 个候选里，按精确的 (onset, midi) 重叠选出偏移；最后在 ±12 小节的窗口里做**半全局单调 DP**（内部跳过一个小节罚 3 个音，两端免费），这样 gold 合并、拆分、删掉小节的地方也能对上。variations.txt 给了起点的 362 段里，343 段（94.8%）对齐到的起点和它完全相同；其余 19 段的 recall 都 ≥ 0.96，差异来自：bwv988 的 variations.txt 不适用（而且结尾的 Aria da capo 和主题一模一样）、B 层 op120 选中了另一份上传（713836，小节编号不同）、弱起或末尾空小节带来的 ±1。
- 音符指标：在每对对齐的小节上比 (onset 取整到 1/48 四分音符, midi) 的多重集，得到 recall / precision；对匹配上的每个音再比谱表号（staffΔ）；倚音单独统计。
- 声部指标（只看文本，`compare_lib.bar_class`）：在对齐的小节范围里，每个声部的每个小节标为 note / x / z / empty。**active** = 至少有 1 个小节有实音；**idle** = 声明了但整段没有实音；**frag** = active 但有实音的小节不到 25%；**filler** = 没有实音的「声部·小节」所占比例。Legato 的声部是整首共用的，所以每段都会看到全部声部（这正是要测的那个性质）。
- 渲染 / 转换：abcm2ps 8.14.12 对**整个标签**渲染一次，报错按「行:列」映射回 (声部, 小节)，只计入落在这一段内的报错，而且只计 `error:`（`Line underfull` 这类排版 warning 不计）；gold 渲染整个分段文件。abc2xml 的消息在标签级别统计。

## 3. 结果表

### 3.1 每首作品（`results/works_table.md`；每段的明细见 `results/sections_table.md` 和 `results/sections_all.tsv`）

列：n 段数；rec/prec 音符 recall/precision；vg/vL 每段声明的声部数（gold/Legato）；ag/aL 有实音的声部数；idle_secs 带 idle 声部的段数；fg/fL filler 比例；eg/eL abcm2ps error 条数；chars L/g 文本长度比。

| tier | work | n | rec | prec | vg | vL | ag | aL | idle_secs | fg | fL | eg | eL | chars L/g |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | Happy Birthday/Cyprien Katsaris | 4 | 1.0 | 1.0 | 3.5 | 5.0 | 3.5 | 3.75 | 3 | 0.31 | 0.55 | 0 | 5 | 1.13 |
| B | Alyabyev/Nightingale | 5 | 1.0 | 1.0 | 4.0 | 5.0 | 4.0 | 4.0 | 5 | 0.32 | 0.46 | 0 | 14 | 1.11 |
| B | Bach/bwv988 | 31 | 0.99 | 0.99 | 3.23 | 8.0 | 3.23 | 3.81 | 30 | 0.13 | 0.65 | 0 | 273 | 1.51 |
| B | Beethoven/op120 | 34 | 1.0 | 1.0 | 3.47 | 6.06 | 3.47 | 3.59 | 34 | 0.3 | 0.61 | 0 | 45 | 1.26 |
| B | Liszt/s141 | 12 | 0.98 | 0.98 | 3.42 | 4.0 | 3.42 | 3.5 | 4 | 0.24 | 0.37 | 0 | 53 | 1.07 |
| C | Alyabyev/Nightingale | 5 | 1.0 | 1.0 | 4.0 | 5.0 | 4.0 | 4.0 | 5 | 0.32 | 0.46 | 0 | 14 | 1.11 |
| C | Bach/bwv988 | 31 | 0.99 | 0.99 | 3.23 | 8.0 | 3.23 | 3.81 | 30 | 0.13 | 0.65 | 0 | 274 | 1.51 |
| C | Beethoven/WoO79 | 6 | 1.0 | 1.0 | 3.0 | 4.0 | 3.0 | 3.33 | 3 | 0.26 | 0.49 | 0 | 1 | 1.18 |
| C | Beethoven/op120 | 34 | 0.99 | 0.99 | 3.47 | 6.0 | 3.47 | 3.59 | 34 | 0.3 | 0.61 | 0 | 64 | 1.25 |
| C | Beethoven/op35 | 16 | 0.98 | 0.98 | 2.94 | 8.0 | 2.94 | 3.06 | 16 | 0.2 | 0.73 | 0 | 81 | 1.5 |
| C | Brahms/op24 | 26 | 1.0 | 0.99 | 2.96 | 7.0 | 2.96 | 3.08 | 26 | 0.14 | 0.65 | 0 | 64 | 1.29 |
| C | Brahms/op35 | 15 | 1.0 | 1.0 | 2.73 | 4.0 | 2.73 | 2.73 | 12 | 0.09 | 0.4 | 0 | 58 | 1.12 |
| C | Daniel Barner/Fallen Down | 8 | 1.0 | 1.0 | 3.0 | 5.0 | 3.0 | 3.0 | 8 | 0.17 | 0.52 | 0 | 0 | 1.28 |
| C | Dekkadeci/Turkish March | 6 | 1.0 | 1.0 | 2.0 | 2.0 | 2.0 | 2.0 | 0 | 0.0 | 0.0 | 0 | 0 | 1.0 |
| C | Hamelin/Paganini | 15 | 1.0 | 0.99 | 2.87 | 4.0 | 2.87 | 2.87 | 11 | 0.22 | 0.47 | 0 | 30 | 1.18 |
| C | Happy Birthday/Cyprien Katsaris | 4 | 1.0 | 1.0 | 3.5 | 5.0 | 3.5 | 3.75 | 3 | 0.31 | 0.55 | 0 | 5 | 1.12 |
| C | Happy Birthday/Samito Valentin | 13 | 1.0 | 1.0 | 2.15 | 4.0 | 2.15 | 2.15 | 12 | 0.07 | 0.51 | 0 | 0 | 1.23 |
| C | Happy Birthday/cozilax_g_minor | 10 | 1.0 | 0.99 | 2.5 | 4.0 | 2.5 | 2.5 | 8 | 0.07 | 0.44 | 0 | 0 | 1.17 |
| C | Jan Henryk Rachocki/c_minor | 7 | 1.0 | 1.0 | 2.43 | 3.0 | 2.43 | 2.43 | 4 | 0.13 | 0.32 | 0 | 0 | 1.19 |
| C | John Wilson/Resident Evil 2 | 13 | 1.0 | 1.0 | 2.54 | 4.0 | 2.54 | 2.54 | 11 | 0.13 | 0.48 | 0 | 15 | 1.45 |
| C | Khai Chin/The Magic Flute | 3 | 1.0 | 1.0 | 2.0 | 2.0 | 2.0 | 2.0 | 0 | 0.06 | 0.06 | 0 | 0 | 1.03 |
| C | Korobeiniki/Tetris | 8 | 1.0 | 1.0 | 2.75 | 5.0 | 2.75 | 3.12 | 8 | 0.23 | 0.58 | 0 | 19 | 1.4 |
| C | Lawrence Torres/Brahms Lullaby | 5 | 1.0 | 1.0 | 2.4 | 4.0 | 2.4 | 2.4 | 4 | 0.12 | 0.5 | 0 | 2 | 1.21 |
| C | Liszt/s141 | 12 | 1.0 | 1.0 | 3.42 | 4.0 | 3.42 | 3.42 | 5 | 0.24 | 0.38 | 0 | 55 | 1.11 |
| C | Liszt/s148 | 9 | 1.0 | 1.0 | 3.44 | 6.0 | 3.44 | 3.56 | 9 | 0.29 | 0.61 | 0 | 16 | 1.17 |
| C | Luke Mossman/C_major | 13 | 1.0 | 1.0 | 2.08 | 3.0 | 2.08 | 2.08 | 12 | 0.01 | 0.31 | 0 | 0 | 1.12 |
| C | Mendelssohn/op54 | 19 | 1.0 | 1.0 | 2.89 | 6.0 | 2.89 | 3.21 | 19 | 0.1 | 0.59 | 0 | 33 | 1.44 |
| C | Mozart/k331 | 7 | 1.0 | 1.0 | 3.71 | 5.0 | 3.71 | 4.0 | 6 | 0.34 | 0.51 | 0 | 1 | 1.05 |
| C | Mozart/k488 | 25 | 0.97 | 0.96 | 2.96 | 5.0 | 2.96 | 2.96 | 24 | 0.22 | 0.56 | 0 | 5 | 1.25 |
| C | Paul Dichtl/Mozartstil | 5 | 1.0 | 1.0 | 3.0 | 4.0 | 3.0 | 3.0 | 3 | 0.18 | 0.42 | 0 | 0 | 1.07 |
| C | Rachmaninoff/op42 | 21 | 0.98 | 0.97 | 3.86 | 7.0 | 3.86 | 4.1 | 21 | 0.25 | 0.59 | 0 | 144 | 1.44 |
| C | Samuel Kubik/dk29 | 10 | 0.95 | 0.94 | 2.7 | 4.0 | 2.7 | 2.7 | 8 | 0.12 | 0.43 | 0 | 10 | 1.21 |
| C | Schubert/d760 | 5 | 1.0 | 0.99 | 3.2 | 6.0 | 3.2 | 3.4 | 5 | 0.11 | 0.53 | 0 | 6 | 1.07 |
| C | Strakosch/Yankee Doodle | 6 | 1.0 | 1.0 | 2.67 | 4.0 | 2.67 | 3.0 | 4 | 0.13 | 0.44 | 0 | 16 | 1.07 |
| C | jonathantw/Nutcracker | 5 | 1.0 | 1.0 | 2.4 | 4.0 | 2.4 | 2.4 | 4 | 0.08 | 0.48 | 0 | 4 | 1.09 |

C 层排除了 Schumann/op13（10 段）：gold 的来源 symphonic-etudes mxl 会让 xml2abc 崩溃，能转换的只有 posthumous 那个文件，是另一首曲子（recall < 0.26），见 `aggregate.py`。Chopin op12/op2 在 C 层没有标签（同样是 xml2abc 崩溃）。

### 3.2 汇总统计（`results/tier_summary.tsv`；「C 限 AB 作品」= C 层只取 A/B 也有的 5 首）

| 指标 | A | B | C | C 限 AB 作品 |
|---|---|---|---|---|
| 作品 / 段 | 1 / 4 | 4 / 82 | 30 / 362 | 5 / 86 |
| 音符 recall / precision（每段平均） | 0.998 / 0.998 | 0.992 / 0.991 | 0.992 / 0.990 | 0.994 / 0.993 |
| recall ≥ 0.99 的段 | 100% | 91.5% | 93.1% | 94.2% |
| 谱表不一致的音（cleanup 后） | 0 | 5 | 19（0.013%） | 1 |
| 倚音 gold / Legato / 匹配 | 18/18/18 | 435/435/435 | 1160/1111/1084 | 453/453/453 |
| 每段声明声部 gold → Legato | 3.50 → 5.00 | 3.40 → 6.43 | 2.98 → 5.33 | 3.41 → 6.34 |
| 每段 active 声部 gold → Legato | 3.50 → 3.75 | 3.40 → 3.68 | 2.98 → 3.12 | 3.41 → 3.67 |
| Legato 声明声部更多的段 / 更少的段 | 100% / 0 | 91.5% / 0 | 88.4% / 0 | 91.9% / 0 |
| Legato active 声部更多的段 | 25% | 15.9% | 11.0% | 15.1% |
| 有 idle 声部的段（Legato；gold 都是 0） | 75% | 89.0% | 87.0% | 89.5% |
| Legato 碎片声部更多 / gold 更多 | 50% / 0 | 14.6% / 1.2% | 10.5% / 0.6% | 15.1% / 0 |
| ≥ 5 个声部的段 Legato / gold | 100% / 0 | 85.4% / 1.2% | 60.2% / 1.9% | 86.0% / 1.2% |
| 某谱表上 ≥ 3 个 active 声部 Legato / gold | 25% / 25% | 13.4% / 4.9% | 9.4% / 4.1% | 14.0% / 5.8% |
| filler 比例 gold → Legato | 0.31 → 0.55 | 0.23 → 0.58 | 0.17 → 0.53 | 0.23 → 0.58 |
| 只有 x 的小节 gold → Legato | 361 → 630 | 2,367 → 10,400 | 6,209 → 25,341 | 2,728 → 10,993 |
| 同一小节各声部时值不等的小节 | 0 / 0 | 0 / 2 | 0 / 17（14 段） | 0 / 2 |
| 文本长度比 L/g | 1.13 | 1.31 | 1.27 | 1.30 |
| abcm2ps 报错的段 gold / Legato | 0 / 75% | 0 / 29.3% | 0 / 31.5% | 0 / 33.7% |
| abcm2ps 报错条数 gold / Legato | 0 / 5 | 0 / 385 | 0 / 917 | 0 / 412 |
| abc2xml 报错类消息（gold：两个转换器，按段；Legato：按标签） | 0 / 1 个标签共 3 条 | 0 / 5 个标签共 60 条 | 0 / 17 个（共 30 个）标签共 147 条 | — |

abcm2ps 报错的种类（C 层，`m2ps_recount.log`）：Note too much dotted 509、Bad length divisor 206、Bad tie 56、Decoration not defined 45（报错消息里最常见的是 `!///-!`，其次是 `!courtesy!`、`!//-!` 和 `!2/1!` 这类分数形式的装饰）、Bad character 31、Bad length 31，其余每类不超过 8 条。**76.4%（B 84.7%）的报错落在 filler 小节**（只有 x/z 的小节）：`err_in_filler.py`。典型写法是 `x5/2[K:treble] x/`、`x11/2[K:bass] x/`、`x3/2!8va(! x5/2`、`x2/3 x13/3`。
abc2xml（Legato v245）对 C 层标签的报错类消息：illegal duration 102 条（8 个标签）、tie between different pitches → 改成 slur 59 条（15 个标签）、duration too small 52 条、misplaced symbol 34 条（`-` `)` `{` `}`），另外 8 处 unhandled note decorations（`msg_types.log`）。gold 用 Legato v245 转换时只有提示性消息：跳过 `I:tuplets`（R36/R64 的写法）、`duration too small: rounded to 1/64`（gold 用了 128 分音符，标准 abc2xml 不支持，这正是 R48 改工具的原因）、`!trem3!` unhandled。

## 4. 典型例子（PNG 和 ABC 节选都在 `results/examples/`，由 `render.py` 生成；abcm2ps 8.14.12 -g 输出 SVG，再用 cairosvg 转 PNG）

**例 1 — 整段只有 x 的声部（A，发布标签原文）**：`ex1_idle_voices_{gold,legato}.png`，Katsaris 主题 m1–9。gold 2 个声部；Legato 5 个声部，其中 V:3/V:4/V:5 每小节都是 `x2 | x6 | x6 …`（27 个只有 x 的小节）。两张图**看起来完全一样**：这些声部在图上不可见，模型只能靠「这首曲子后面会用到几个声部」去猜它们。规则：R18（先看声部数能不能减）、R23（空声部的处理）、R05。

**例 2 — 碎片声部 + 用 x 写的连音组 + 未定义的震音（C）**：`ex2_fragment_voice_*`，Tetris Var.5 m13–16（Legato m155–158）。
```
Legato V:2  … | !f!!ped! x4 !//-!A,,,,2 A,,,2 ||
Legato V:4  x8 | x8 | x6!8vb(! x2 | A,,,,4- (6:4:7x/xxxxxx/ ||     ← 1 个音的碎片声部，延音线连到 x 组成的连音组
gold   V:2  … !8vb(!E,,,2 | A,,,,4- A,,,,2 !trem2!A,,,2!8vb)! |]
```
abcm2ps 报 `Decoration !//-! not defined`，图上出现一个下面什么都没有的「6」连音号，8vb 线画在别的位置；gold 把这些并进一个声部，写成 `!trem2!`。规则：R61（并入碎片声部）、R33（延音线不能连到 x）、R29（连音组成员不能全是 x）、R16/R57（震音写法）、R35（8va 的起止）。

**例 3 — 跨谱表：Legato 本身没写错（C）**：`ex3_crossstaff_*`，Nutcracker Var.1 m1–2。两边都是 `x/[I:staff -1][GBd]/[I:staff +1]x/…` 这种跨谱表写法，**谱面完全一致**。受控实验（`exp_relocate.py`）：保留 `nm=text`（即发布标签里不带引号的 `nm=<|text|>`）时，abc2xml 报 24 次 `could not relocate to staff`，音的分布是谱表 1/2 = 27/37；改成 `nm="Piano"`（Legato 自己的 cleanup）或 `%%score {*`（我们的 R43）后为 0 次，分布 63/1，与 gold 相同。gold 去掉 `{*` 也会同样失败。**结论：这是转换工具的陷阱（R43 已经记录），不是标签把跨谱表写坏了**；只是任何不用 Legato cleanup 就直接转换发布标签的人都会踩到。

**例 4 — idle 声部里写不出来的时值 + 换谱号（A，发布标签原文）**：`ex4_dotted_x_clef_*`，Katsaris Var.2 gold m60–62 / Legato m107–109。
```
Legato V:5  x3 | x5/2[K:treble] x/ | x3 |      ← abcm2ps: Note too much dotted；这个声部整段没有一个音
Legato V:4  z/ (E,,/E,/) z/ z/[K:treble] (E/ | e/) x/ x2 |
gold   (没有 V:5)  V:4 … z/(E/[K:treble] | e/) x2 x/ |
```
规则：R40/R44（x 的时值必须能写成单个音符，相邻的 x 要合并）、R71/R65（只有 x 的声部不写谱号变化）。这一类正是 C 层 509 条「Note too much dotted」的主要来源。

**例 5 — gold 自己的错：八度谱号丢失（C）**：`ex5_gold_octave_clef_*`，Mozart/k488 Var.15 m1–3。Legato `… z[K:treble+8] F | F>GF FBd …`；gold 写成普通 treble 下的 `F | F>GF FBd`，结果 gold 的音高**低了一个八度**（这一段有 184 个差异音都是 ±12）。用 MuseScore 导出的 .mid 核对过：raw mxl 的音高就是实际发声的音高（≥87 的音：MIDI 140 个、XML 142 个），所以错的是 gold。同样的问题出现在 k488/08、/16、/20 和 dk29/02、/04（`treble+15`，差 24）。

**例 6 — `<sf/>` 被 xml2abc 丢掉（B）**：`ex6_sf_dropped_*`，Diabelli 主题 m9–12。源文件 m9 有 `<dynamics><sf/>`；Legato 是 `(!>![C-E]2`（只剩重音），gold 是 `!sfz!([C-E]2`。原因是 xml2abc v174 的 `dynamics_map` 里只有 p/pp/ppp/pppp/f/ff/fff/ffff/mp/mf/sfz，**没有 sf/fp/sfp/fz/rfz**（已读源码确认）。op120 源文件有 186 个 `<sf/>`，Legato 标签里是 0 个，gold 有 187 个 `!sfz!`（R59）。【gold 这一小节有没有漏掉重音，未核实】

**例 7 — 编辑性差异，不算错（B）**：`ex7_editorial_meter_*`，Goldberg Var.26 m1–2。gold 写成复合拍号：V:1 `M:18/16`，V:2/3 `[M:3/4]` 加 `(2:3:4` 二连音；Legato（照 MuseScore 的原样）全部是 18/16，左手前面垫 `x3`。这一段有 460 个差异音只是起点不同（onset_shift）。按 R06，这是用户核对过正式乐谱后定下的写法。

另外几处可以直接引用的文本证据（全部可以用 `showbars.py`/`notediff.py` 复现）：发布标签 Katsaris V:1 m120 有 `!courtesy!`（abcm2ps 报 Decoration not defined，对应 R21）；同一标签中 abc2xml 报 3 次 `tie between different pitches`（对应 R33/R56）。

## 5. Legato 没错的地方，以及 gold 不同的原因

### 5.1 gold 自己的缺陷（需要修，已确认或高度可疑）
1. **八度谱号丢失**（已确认，见例 5）：6 段（k488/08、15、16、20；dk29/02、04），712 个差异音（两边合计）是 ±12/±24 的偏移。违反 R11（实际谱号不同时要在正文里写内联 `[K:]`）。
2. **!mf!/!mp! 丢失**（源文件里有，gold 里没有；`dyn_source_check.py`，比较的是 raw mxl 全曲和 gold 全部分段）：op120 15 个 mf 和 32 个 mp → 0/0；Katsaris 6/1 → 0/0；Tetris 7/11 → 0/0；Rachocki 0/6 → 0/0；dk29 3/2 → 0/0；WoO79 7/7 → 1/0；Mendelssohn 11/14 → 4/0。在这些作品里，Legato 标签的 mf/mp 和源文件一致。根因没有查（可能在 processed 切片或 mscz_marks 这一步）【未验证】。注意 raw 全曲可能包含 gold 没有切进去的引子或过渡段（如 Chopin、Schumann），所以只有 gold 覆盖全曲的作品才能直接比较。
3. 【未验证】Tetris Var.5 中 gold 的 `!wedge!`（staccatissimo）、`!f!`、速度变化都比 Legato 少（例 2 的 PNG）。C 层合计 !wedge! 是 gold 189 vs Legato 463。是有意删的还是丢了，没有核实。

### 5.2 编辑性 / 约定性差异（不是 Legato 的错，报告时要分开写）
- 拍号写法、复合拍号（例 7，R06）；cadenza 里过长的小节被拆分或合并、重新安排时值（op120/31、op35/02、op35/15、s141/11；R41/R72）：C 层的差异音（两边合计）里，1,088 个只是起点不同，136 个落在没配对上的小节里，绝大部分集中在这几段和 bwv988/26（`residual.log`）。另外还有 220 个音差一两个半音（最多的几段是 Rach op42/04、bwv988/26、RE2/12、Brahms op35/14；是临时记号的读法还是 gold 的修订，没有逐个核实【未验证】），570 个归不了类（最多的是 op120/31、op35/02、op42/04）。
- 调号的大小调：gold 写 `K:Bmin`/`K:Amin`，Legato 写 `K:D`/`K:C`（xml2abc 拿不到 `<mode>`，prepare_*.py 会补上）。音高不受影响，属于 gold 修正了调名。
- 踏板：Legato 有 1,385 个 `!ped!`，gold 只有 77 个（R78：每小节都有的踏板只标开头）。这是我们的约定；图上的每个踏板记号确实都在。
- 指法：Legato 有 905 个 `!1!–!5!`，gold 是 0（gold 删掉了指法；**对 OMR 来说这些是图上看得见的符号，删掉是 gold 的信息损失**，不能算 Legato 的错）。
- 装饰记号的命名：Legato 写 `!^!`、字母 `M`/`P`（173 个），gold 写 `!marcato!`、`!uppermordent!/!lowermordent!`（R70）；`[I:tuplets …]` 398 个是 gold 独有的（R36/R64）。（本节的计数都来自 `deco_table.tsv` 的 C 层）
- `$` 换行：gold 正在由另一个 agent 插入 `$`，所以 linebreak 的计数**不作比较**。
- 文本：Legato 把所有文本都 mask 成 `<|text|>`，gold 保留原文并加了位置前缀，两边的文本数没有可比性。

### 5.3 Legato 标签做得好的地方
- 音高、起点、倚音几乎完全保留（倚音 1,084/1,111 匹配；A/B 是 100%）。
- 跨谱表 `[I:staff]` 保留了下来（例 3）。
- 只有 2 个声部、结构简单的作品（Dekkadeci、Khai Chin），Legato 的声部数和 gold 一样，filler 也接近 0。
- 重音、延长记号、琶音、tenuto 的个数和 gold 相当（Legato vs gold：!>! 1,736 vs 1,551；!tenuto! 596 vs 595；!arpeggio! 347 vs 358）。

## 6. 背景数据（不受控）：全部 Synth 钢琴标签 vs 全部 gold（`corpus_stats.py`）
「钢琴类」= %%score 里只有一个花括号组、恰好两个谱表、组外没有别的谱表，共 19,808 个标签（整首，中位数 21 小节）；gold 是 640 个分段（中位数 20 小节）。

| | Synth 钢琴类 | gold（全部） | gold RomanticGold | gold TAVERN |
|---|---|---|---|---|
| 平均声部数 | 3.27 | 2.94 | 3.01 | 2.84 |
| ≥ 5 个声部 | 10.5% | 1.4% | 2.3% | 0% |
| 有碎片声部的曲子 | 50.4% | 34.2% | 34.4% | 34.0% |
| filler 比例 | 0.247 | 0.177 | 0.176 | 0.178 |
| 某谱表上 ≥ 3 个声部 | 11.6% | 3.3% | 4.9% | 0.8% |
| 用到 [I:staff] 的曲子 | 4.4% | 22.7% | 31.5% | 9.4% |

注意：这里比较的是不同的曲目、不同的长度，只能看方向；但方向和受控对照一致（filler 多、碎片声部多、五个以上声部多）。在短曲为主的 Synth 里，idle 声部只出现在 0.2% 的整首曲子里，因为整首曲子不会出现「整段都不用的声部」。我们在分段对照里看到的 87% 的 idle 率，来自长曲被切成分段之后的情形。

## 7. 规则映射（差异类别 → 我们的规则）
| 差异类别 | 在 Legato 标签里的证据 | 规则 |
|---|---|---|
| 声部过多 / idle 声部 / 碎片声部 | 声明 5.33 vs 2.98；idle 87%；碎片更多 10.5% | R18、R23、R05、R61、R75 |
| x 时值写不出来、x 没合并 | Note too much dotted 509；Bad length divisor 206（x2/3、x13/3） | R40、R44、R10、R29、R57 |
| 只有 x 的声部里写谱号 / 冗余谱号 | 谱号变化 4,635 vs 1,487；其中 2,944 个落在没有实音的小节；854 个与当前谱号相同【简单计数，没考虑跨谱表的上下文】 | R65、R71、R12、R39 |
| 延音线连到不同音高或 x | tie→slur 59 条（15 个标签）；Bad tie 56 条 | R33、R56、R08 |
| 小节内各声部时值不等 | 17 个小节（14 段） | R51、R72 |
| 未定义的装饰 | `!courtesy!`、`!//-!`、`!///-!` | R21、R16、R57 |
| 力度丢失 | `<sf/>` 全部丢失（op120 186→0） | R59 |
| 字母装饰、命名 | `M`/`P` 173 个；`!^!` | R70 |
| 跨谱表 | 谱面写法正确；只在不做 cleanup（nm 不带引号）时被转换器丢掉 | R43（R22 没有触发） |
| 文本 mask、指法、踏板 | 约定不同，不算错 | （R78 是约定） |

## 8. 注意事项与局限
- **发布标签的重叠只有 1 首、4 段**。其余结论依赖「复现」标签：在 61 个发布标签上 90.2% 逐字一致，不一致的集中在倚音、连奏线细节。所以 B/C 的倚音、连奏线统计只是近似值。
- 分段对照放大了「全曲共用声部」的效应（idle 声部、filler 比例）。Legato v1 训练用的是整首曲子，PDMX-Synth 又偏向短曲，所以对 Legato **训练数据整体**的影响应该按 §6 的数量级来看。不过，对长的、多段的钢琴作品（正好是我们的目标场景），本文的数字是适用的。
- bar_class 是文本启发式：倚音组不算实音，和弦里的 x 等边缘写法可能会分错类。碎片声部的阈值（25%）是人为设定的。
- 冗余谱号的计数没有考虑跨谱表时目标谱表的谱号（gold 的 7 个「冗余」在 bwv988/21、s141/04、s141/05；s141/04 已核实属于这种情况，其余没有逐个看），只作为数量级参考。
- abc2xml 的「报错类」消息由一个正则判定（`compare_lib.is_error_msg`），`illegal duration` / `duration too small` 没有算进去，所以 17/30 是保守数字。
- 早期中间结果 `sections_all_v1.tsv`（对齐没有加间隔罚分）和 `sections_all_v2_nocleanup.tsv`（没做 Legato cleanup，谱表不一致率 1.85%）**已被取代**，只用来说明 §4 例 3 的那个陷阱；报告里的数字全部来自 `sections_all.tsv`。
- gold 文件可能正在被另一个 agent 改（插入 `$`），本次读取的是 2026-11-13 当时的版本；`$` 不参与任何结论。
- 没有用 abctoolkit 的 gate 或 NotaGen 的 gate 检查 Legato 标签（只用了 abcm2ps 和 abc2xml）。【未做】

## 9. 复现
`scripts/run_all.sh`：ours_feat → pdmx_candidates → synth_index（需要 HF token；只读 filename、transcription 两列，用并行 Range 请求）→ synth_lookup → why_absent → repro（验证）→ make_labels → compare → aggregate / make_tables → m2ps_recount / err_in_filler / msg_types / deco_table / clef_check / residual / dyn_source_check / corpus_stats → render（7 个例子）→ exp_relocate。检查工具：`notediff.py <tier> <work> <NN>`（逐小节列出差异音）、`showbars.py <abc> <a> <b>`。
