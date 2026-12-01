# 数据实际在哪里、交到了哪一步

更新时间：2026-12-01。本页区分已生成交付包、源数据目录和仍未生成的大规模raw包。

## 已生成、现在可以交给伙伴的四个开发ZIP

本机目录：`D:/my_doc/miscellaneous/Music/workspace/omr_agent/output/team_delivery/paper_d_v1/`。

|文件|实际字节数|谁需要|
|---|---:|---|
|common_blobs_v1.zip|2,111,402|Part2与Paper A共享依赖|
|common_catalog_v1.zip|16,544,442|Part2与Paper A的目录/来源线索|
|part2_development_v1.zip|29,857|Part2，依赖common_blobs_v1|
|papera_development_v1.zip|3,360,103|Paper A，依赖common_blobs_v1|

四包合计22,045,804字节。2026-12-01重新核对ZIP SHA与包内manifest，均匹配[原批准包索引](PACKAGE_INDEX.md)。完整逐包摘要在交付目录 `DELIVERY_VERIFIED_20261201.json`；同目录 `HANDOFF_README_20261201.md` 是收件说明。这两个新文件是说明/校验记录，不是新数据载荷包。

这两份说明的同字节副本已纳入Git：[交接README](team_delivery/HANDOFF_README_20261201.md)、[逐包校验JSON](team_delivery/DELIVERY_VERIFIED_20261201.json)。伙伴pull main就会得到，无需单独发送这两份文档；真实ZIP仍通过团队下载位置交接，不随Git拉取。JSON中的绝对路径是作者机器上的现存位置，接收者使用自己的解压数据根。

实际已解压根也存在：上述目录下 `paper_d_data/{common_blobs_v1,common_catalog_v1,part2_development_v1,papera_development_v1}/manifest.json`。可复制整个paper_d_data父目录，或把四ZIP发给伙伴解压到同级目录。

现有PACKAGE_INDEX的四个网盘URL仍全部未填写，没有已记录的外部送达回执。**本地包已就绪，不等于伙伴已下载到。现在明确待完成的是把现有四ZIP放到约定私有共享位置并提供下载链接。** 真实载荷不在Git中；拉取main只得到代码、合同和说明。

## 用户看到的data五个目录

|目录|当前可核实的用途和边界|
|---|---|
|data/C_validation|模型smoke、预测和渲染工作产物，例如copista_smoke/status.jsonl；目录名称不证明独立保留资格|
|data/external|外部数据登记和目标目录；paper_d_external_registry_20261119.json记录来源、原始位置及尚未解决的版本/许可/正式用途状态，不等于这里已复制全库|
|data/PDMX|审计、冻结、实验、接管状态与结果工作树；不是对外交付的四个ZIP|
|data/private|本次查看时为空目录，不据名称推断权利或可交付数据|
|data/Romantic|Gold/配对处理中间目录，full_abc/layout_manifest.jsonl和processed_pairs的manifest/QA在此；不应整目录默认当独立Gold或授予新用途|

四个可移植开发包专门生成在output/team_delivery，因而不在这五个data子目录中。

## 大规模原始实体与“新包”的实际状态

原始PDMX实体源根实际存在于：

`D:/my_doc/miscellaneous/Music/workspace/Audio2PianoScore/fapvar/data/PDMX/raw/`

其中有mxl、pdf、mid、metadata及225,399,738字节的PDMX.csv。原census记录254,077条目录行与各254,035条mxl/pdf/mid路径；这是历史声明，当前可达文件数和体积通过具名stat清单另行记录。源根位置不是运行时强制依赖，交接后接收者使用自己的数据根。

**当前尚未生成新的大规模raw payload ZIP。** 元数据盘点JSON、CSV、README不能冒充raw实体已交付。接下来按已有许可、用途、hold和参考角色分批准备实际传输；不等独立质量全部验收才交普通raw候选，也不把raw候选升级成qualified、Gold或独立保留集。权利冲突/用途未知、封存独立参考及私有参考载荷保持隔离。

## 同伴拉取main后立即做什么

Part1主责方法、语义、判据、验证与独立验收；Part2主要按冻结方法做规模执行、恢复、全分母、成本与产物交付。她不需要重新设计方法、重做全部身份登记或独自证明全库资格。

保存自己的修改后拉取main；拿到对应ZIP和common依赖并解压，按[数据使用说明](<paper D data guide.md>)先list现有包，复用已有登记/结果，再对已交付源根或候选目录进行inventory和规模任务准备。抽检材料、错误与质量疑问按冻结合同回传方法主责。尚无新正式M3授权，不重跑旧音乐批。
