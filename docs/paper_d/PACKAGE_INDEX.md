# 首批团队数据包索引

本页由实际ZIP和manifest生成。数据ZIP不进Git，由协调者上传到网盘后填写链接。
首次用途为内部团队开发；不把首批包当作新纠正资源或正式保留测试集。

2026-12-01重新核验后仍是原v1四个ZIP，SHA/manifest未换版；已有同SHA包无需重下载。更新的是main代码、README和[实际交付状态](DATA_DELIVERY_STATUS.md)。新的大规模raw实体包尚未生成，本地说明/校验JSON不算新载荷包。

[交接README](team_delivery/HANDOFF_README_20261201.md)和[逐包校验清单](team_delivery/DELIVERY_VERIFIED_20261201.json)现有Git内同字节副本，pull main即可取得；这不表示ZIP本身已上传或会随Git下载。

|包ID / ZIP|压缩大小|清单记录（含未携带）|资产条目|可加载demo|依赖包|
|---|---:|---:|---:|---:|---|
|common_blobs_v1.zip|2,111,402 bytes (2.01 MiB)|16|35|16|无|
|common_catalog_v1.zip|16,544,442 bytes (15.78 MiB)|1|9|0|无|
|papera_development_v1.zip|3,360,103 bytes (3.20 MiB)|416|152|29|common_blobs_v1|
|part2_development_v1.zip|29,857 bytes (0.03 MiB)|28|45|16|common_blobs_v1|

实际图文素材合计60对：共享的16个官方开发案例，加Gold13个完整连续段的44页自产合成PDF/标签。不是各包合计数。
Gold开发目录共400段/733页只是候选索引，其中本次实际携带13段/44页；P1源12例只带清单，未带原源载荷。
记录/资产/demo是不同单位。消费包可能引用同一共同素材，不能把各包数字相加当独立样本。

## 每包怎样使用

### common_blobs_v1

16个已曝光官方开发案例的真实PNG和原C0 ABC；两个开发包共享这份素材。

- 来源：PDMX-Synth。
- 用途：inventory, development_smoke, reference_audit。
- 未随包提供的external项目数：0；具体见manifest。
- ZIP SHA256：`a23ee4f412df5351a70163e8f16c215ac6e359963e8c641039dd8203db2682c5`。
- manifest SHA256：`4f753006293e32fc4278b6989ec65291f46a1682da8a8d3b6c4d77cd7d944709`。
- 网盘链接：待协调者上传后填写。

```powershell
python -S scripts/paper_d_team.py verify "D:/research_data/paper_d_data/common_blobs_v1"
python -S scripts/paper_d_team.py list "D:/research_data/paper_d_data/common_blobs_v1"
python -S scripts/paper_d_team.py smoke "D:/research_data/paper_d_data/common_blobs_v1" --output "D:/paper_d_runs/common_blobs_v1_first"
```

### common_catalog_v1

25.4万记录资产账本与Gold400段/733页候选索引；不是25万份原谱文件。

- 来源：PDMX。
- 用途：inventory, development_smoke, reference_audit。
- 未随包提供的external项目数：0；具体见manifest。
- ZIP SHA256：`5505315f1bba0912cb61dcfcf00f829ca668a5846d4a02e38b5055286835cf27`。
- manifest SHA256：`ef25e39291d8e0b64591278a0da8ce0cf9f0425bba6389487ba55e4d51341c84`。
- 网盘链接：待协调者上传后填写。

```powershell
python -S scripts/paper_d_team.py verify "D:/research_data/paper_d_data/common_catalog_v1"
python -S scripts/paper_d_team.py list "D:/research_data/paper_d_data/common_catalog_v1"
```

### papera_development_v1

共享官方16案例，加Gold同一作品的13个完整连续段、44页自产合成PDF和ABC；其余387段仅索引。

- 来源：Gold-specified-ABC, PDMX-Synth。
- 用途：inventory, development_smoke, reference_audit。
- 未随包提供的external项目数：387；具体见manifest。
- ZIP SHA256：`681648dc6ad8f24891d98fcc2f81966ae99f5dea9b5d4fde0d5f4a68ef15f3d3`。
- manifest SHA256：`1301680d2dc7619d640468661f45875fbe38026f1ad08c633955e98917b55e04`。
- 网盘链接：待协调者上传后填写。

```powershell
python -S scripts/paper_d_team.py verify "D:/research_data/paper_d_data/papera_development_v1"
python -S scripts/paper_d_team.py list "D:/research_data/paper_d_data/papera_development_v1"
python -S scripts/paper_d_team.py smoke "D:/research_data/paper_d_data/papera_development_v1" --output "D:/paper_d_runs/papera_development_v1_first"
```

### part2_development_v1

16个实际图文开发案例、12个P1源案例索引和当前用户参考；12例原源文件尚未随包。

- 来源：PDMX-Synth, PDMX-source-P1。
- 用途：inventory, development_smoke, reference_audit。
- 未随包提供的external项目数：12；具体见manifest。
- ZIP SHA256：`e2abe67c797f04ea50106c45dacf58f93b6a02c05171c68c9f0f9a83a5507d99`。
- manifest SHA256：`d16b87a2afc9fdae56d078a5bcc798e052524a3fed442aacec7055bafe801336`。
- 网盘链接：待协调者上传后填写。

```powershell
python -S scripts/paper_d_team.py verify "D:/research_data/paper_d_data/part2_development_v1"
python -S scripts/paper_d_team.py list "D:/research_data/paper_d_data/part2_development_v1"
python -S scripts/paper_d_team.py smoke "D:/research_data/paper_d_data/part2_development_v1" --output "D:/paper_d_runs/part2_development_v1_first"
```

## 更新约定

解压所有依赖包到同一个paper_d_data父目录。原件不覆盖，新版本另目录。
Gold为用户整理ABC及自产合成页面的内部开发转交；原出版PDF和不明第三方源不随此授权打包，上游权利状态逐项保留。
原PDF、合成页面和符号数据按manifest分层；参考范围和known issues以各记录为准。
代码与轻量工具的命令和输出解释见[数据使用说明](<paper D data guide.md>)。
