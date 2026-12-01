# 立即可交付的团队开发数据

2026-12-01已重新核对4个ZIP传输SHA及包内manifest，全部匹配原已批准交付。 这仍是原v1四包，不是新包，不替换旧包；已有同SHA包无需重新下载。4包合计22,045,804字节（约21.03 MiB）。

- Part2：common_blobs_v1.zip、common_catalog_v1.zip、part2_development_v1.zip。
- Paper A：common_blobs_v1.zip、common_catalog_v1.zip、papera_development_v1.zip。
- 两人若共用同一数据根，common包只需一份。解压后同级保留各package_id目录。
- 代码从已更新main拉取；命令与用途见Git的docs/paper_d/PACKAGE_INDEX.md及paper D data guide.md。
- 当前唯一交接动作：把本目录这4个既有ZIP上传到约定的私有团队下载位置，并把链接给两位接收者。真实数据不进Git。
- 这是开发/目录交接，不是大规模raw实体交付、独立保留集或新增qualified资源；大规模raw后续另列批次。

最小开工：

    python -S scripts/paper_d_team.py list /path/to/paper_d_data/part2_development_v1

已有已验收smoke/音乐结果不重跑；新接收者首次环境加载按原开工说明。详情与逐ZIP SHA见DELIVERY_VERIFIED_20261201.json和SHA256SUMS.txt。
