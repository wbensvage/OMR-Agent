# Paper D／Paper A正式数据交接入口

更新：2026-12-01。**本目录是随Git拉取的正式交接材料入口。** `output/`只保存生成的ZIP、运行结果和历史副本，不要求接收者另向作者索取output里的说明。

## 当前版本与真实交付状态

|交付项|当前状态|正式记录|
|---|---|---|
|原v1四个开发ZIP|本机已生成并重新核验；与原包同SHA，不是新包，已有同SHA包无需重下载|[逐ZIP校验及作者机路径](DELIVERY_VERIFIED_20261201.json)、[版本包说明](HANDOFF_README_20261201.md)|
|main代码与本目录说明|pull main即可取得；ZIP本身不在Git|本README及下列使用入口|
|外部下载与收件状态|本交接记录没有已登记的可用网盘URL或收件回执；已有包的接收者可直接复用，不据此要求重复上传/下载|下载位填写在本入口后再确认新增传输|
|新的大规模raw实体增量|尚未生成可交付的raw payload ZIP；元数据CSV/JSON/README不是新载荷包|形成实际批次后在本入口登记路径、范围、字节、传输SHA与用途|

本机既有ZIP和已解压根位于 `output/team_delivery/paper_d_v1/`，用于生成和传输；它们的作者机绝对路径在校验JSON中。接收者不依赖作者D盘路径，解压到自己的数据根。四ZIP合计22,045,804字节，当前没有换版或替换旧包。

## 各接收者拿什么

|接收者|所需ZIP|依赖与范围|
|---|---|---|
|Part2|common_blobs_v1.zip、common_catalog_v1.zip、part2_development_v1.zip|16共享开发案例及12个源案例元数据；12例原源载荷未装入包|
|Paper A|common_blobs_v1.zip、common_catalog_v1.zip、papera_development_v1.zip|16共享案例引用、400段Gold候选索引；实际Gold载荷13段/44合成页及ABC|

common包共用时只保留一份。记录、资产、页与作品不混计；254077条目录不是254077份实体配对。四包仍按原inventory/development/reference-audit范围使用，不升级为正式独立保留或新qualified资源。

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
