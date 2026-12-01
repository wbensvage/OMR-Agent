# Paper D／Paper A正式数据交接入口

更新：2026-12-01。**本目录是随Git拉取的正式交接材料入口。** `output/`只保存生成的ZIP、运行结果和历史副本，不要求接收者另向作者索取output里的说明。

## 当前版本与真实交付状态

|交付项|当前状态|正式记录|
|---|---|---|
|原v1四个开发ZIP|本机已生成并重新核验；与原包同SHA，不是新包，已有同SHA包无需重下载|[逐ZIP校验及作者机路径](DELIVERY_VERIFIED_20261201.json)、[版本包说明](HANDOFF_README_20261201.md)|
|main代码与本目录说明|pull main即可取得；ZIP本身不在Git|本README及下列使用入口|
|外部下载与收件状态|本交接记录没有已登记的可用网盘URL或收件回执；已有包的接收者可直接复用，不据此要求重复上传/下载|下载位填写在本入口后再确认新增传输|
|新的大规模raw实体增量|尚未生成可交付的raw payload ZIP；元数据CSV/JSON/README不是新载荷包|形成实际批次后在本入口登记路径、范围、字节、传输SHA与用途|
|现成官方PDMX原始归档|同本机CSV版本的官方原始发布已核，MXL/PDF下载URL的HEAD为200，可从发布者取得，不必等本机重新压整库|[原始发布与逐文件校验](PDMX_RAW_SOURCE_15571083.json)|
|本机原始指针stat|同一254077行全帧已完成；三格式各254035条唯一现存路径，共14,467,864,368字节，未读取音乐正文；不是新ZIP或质量认证|[实际盘点及后续执行](RAW_INVENTORY_20261201.md)、[标量摘要](RAW_INVENTORY_SUMMARY_20261201.json)|

本机既有ZIP和已解压根位于 `output/team_delivery/paper_d_v1/`，用于生成和传输；它们的作者机绝对路径在校验JSON中。接收者不依赖作者D盘路径，解压到自己的数据根。四ZIP合计22,045,804字节，当前没有换版或替换旧包。

## 各接收者拿什么

|接收者|所需ZIP|依赖与范围|
|---|---|---|
|Part2|common_blobs_v1.zip、common_catalog_v1.zip、part2_development_v1.zip|16共享开发案例及12个源案例元数据；12例原源载荷未装入包|
|Paper A|common_blobs_v1.zip、common_catalog_v1.zip、papera_development_v1.zip|16共享案例引用、400段Gold候选索引；实际Gold载荷13段/44合成页及ABC|

common包共用时只保留一份。记录、资产、页与作品不混计；254077条目录不是254077份实体配对。四包仍按原inventory/development/reference-audit范围使用，不升级为正式独立保留或新qualified资源。

## 大规模原始数据：可直接使用已核官方同版归档

这不是本项目新制作的ZIP，也不是新Gold。官方[PDMX仓库](https://github.com/pnlong/PDMX)指向[Zenodo发布15571083](https://zenodo.org/records/15571083)。已取回发布元数据，并核本机225,399,738字节PDMX.csv的MD5与发布值完全相等；这个版本绑定覆盖CSV，不声称已重新hash全部原始音乐文件。

|文件|发布字节数|发布MD5|
|---|---:|---|
|[mxl.tar.gz](https://zenodo.org/api/records/15571083/files/mxl.tar.gz/content)|1,894,335,797|49ffd75ecf5489c0be6d41182eb11ff7|
|[pdf.tar.gz](https://zenodo.org/api/records/15571083/files/pdf.tar.gz/content)|9,621,915,440|2e03ccd072755332bd63a75c57c89b3f|
|[PDMX.csv](https://zenodo.org/api/records/15571083/files/PDMX.csv/content)|225,399,738|30392ccf38bb63ce70e7afae70f9c88c|

前两项合计11,516,251,237字节。仅核其HTTP HEAD状态及长度，没有在本次任务中下载音乐正文。元数据、subset_paths、MIDI和MusicRender归档的链接/大小/发布MD5也保存在[原始发布清单](PDMX_RAW_SOURCE_15571083.json)，按冻结用途取需要的类型，不要求全部重下载。

已有相同版本源根时直接复用；否则在自己的原始数据目录下载所需归档、按发布MD5做传输核对、保留上游相对目录及许可证/出处。解压顶层以归档实际内容为准，登记接收者自己的raw_root。这些上游归档不是团队manifest-v1开发包，不能直接当作PortableDataset包目录；D方法主责负责源→ABC→reader接口和适用范围冻结，Part2按该合同扩规模，不另写音乐parser。

发布元数据声明数据集CC-BY-4.0；代码仓库MIT不替代数据用途说明。发布者同时提示license_conflict差异并推荐no_license_conflict子集；逐资产冲突/未知用途和既有hold继续保留，封存独立参考不混入普通raw输入。下载或目录匹配不授新训练、正式M3、独立保留或整谱真值资格。

## 拉取、解压与校验

保存自己的修改后拉取main：

```bash
git switch main
git pull --ff-only origin main
```

首次收到ZIP时，用[校验JSON](DELIVERY_VERIFIED_20261201.json)中的`sha256`核对压缩文件，再解压到同一父目录，保留各`package_id/manifest.json`层级。已有同SHA包直接复用。以下路径替换为自己机器上的实际根：

```bash
python -S scripts/paper_d_team.py list /path/to/paper_d_data/part2_development_v1
python -S scripts/paper_d_team.py list /path/to/paper_d_data/papera_development_v1
```

新环境首个开发加载按[使用说明](<../paper D data guide.md>)的verify/list/smoke步骤；已验收的真实音乐批不重复跑。未来含封存独立参考的包在揭示前使用M3封存预检，不用普通verify打开参考载荷。

## 工作分工与继续阅读

- **Part1主责**：方法、共享音乐语义、正确性判据、验证设计与独立验收；处理规模运行反馈的质量和方法问题。
- **Part2主责**：按已冻结方法扩规模、跑批、恢复、记录全分母/成本并交付；指定抽检材料和错误回主责，不要求执行者重新设计方法或独自证明全库资格。
- **Paper A**：按自身原分工接数据和D共享接口，独立实现图像诊断、状态/策略与训练；D不代做A方法。

Part2从[M3具体准备事项](../paper_d_stage2_part2_user_actions.md)及[数据使用说明](<../paper D data guide.md>)继续inventory/登记；Paper A从[当前数据和共享接口接入](../../paper_a/data_access_current.md)继续原v2职责。两边都可先使用既有开发材料/合成fixture接合同，不等待全新完整独立数据才能做任何工作。

[资料库位置说明](../DATA_DELIVERY_STATUS.md)解释data五目录和原始实体源根；[首批v1索引](../PACKAGE_INDEX.md)保留原版本证据。新版本在本目录增加具名清单并更新本入口，不覆盖旧清单，也不在output维护另一套正式状态。

正式M3、独立保留资格、来源许可和参考真值不会由本次pull或元数据清单自动产生；所有科学验收仍按原合同，当前D为43/100、12/22项，本次工程交接不加分。
