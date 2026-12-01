# 数据资料库位置说明

当前正式交接材料的唯一入口是 [team_delivery/README.md](team_delivery/README.md)：当前版本、依赖、逐ZIP校验、使用命令、下载/收件状态及Part2/Paper A接入都在那里维护，伙伴pull main即可取得。output只保存生成的ZIP、运行结果及历史副本；真实payload仍需单独取得，不随Git下载。

## 用户看到的data五个目录

|目录|当前可核实的用途和边界|
|---|---|
|data/C_validation|模型smoke、预测和渲染工作产物，例如copista_smoke/status.jsonl；目录名称不证明独立保留资格|
|data/external|外部数据登记和目标目录；paper_d_external_registry_20261119.json记录来源、原始位置及尚未解决的版本/许可/正式用途状态，不等于这里已复制全库|
|data/PDMX|审计、冻结、实验、接管状态与结果工作树，不是对外交付ZIP目录|
|data/private|本次查看时为空，不据名称推断权利或可交付数据|
|data/Romantic|Gold/配对处理中间目录，full_abc/layout_manifest.jsonl和processed_pairs的manifest/QA在此；不应整目录默认当独立Gold或授予新用途|

## 原始实体和生成产物的位置

已生成的v1开发ZIP及解压根保存在：

`D:/my_doc/miscellaneous/Music/workspace/omr_agent/output/team_delivery/paper_d_v1/`

原始PDMX实体源根实际位于相邻项目：

`D:/my_doc/miscellaneous/Music/workspace/Audio2PianoScore/fapvar/data/PDMX/raw/`

其中有mxl、pdf、mid、metadata和225,399,738字节PDMX.csv。历史census声明254077条目录行和各254035条mxl/pdf/mid路径；当前指针stat另行具名记录，不把历史数量或目录位置当配对、权利或质量认证。接收者使用自己的数据根，不依赖作者D盘。

四个开发包专门生成在output/team_delivery，所以不在上述五个data子目录中。新的大规模raw payload是否已形成、每批真正能拿到什么，以[正式交接入口](team_delivery/README.md)为准；不把新的JSON/CSV/README当成新载荷包。
