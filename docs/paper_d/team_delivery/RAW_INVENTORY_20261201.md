# PDMX现存raw指针盘点与规模执行接续

2026-12-01：本次只读取既有元数据、目录和文件属性，没有打开音乐或独立参考正文，没有转换、渲染、推理或训练。

## 本机实际可达的范围

既有254,077行ledger的实际消费SHA与冻结的 `3c051e2451c43b35c24360865c96c2b88460232ad3ff7be3d13d5d32cecbf6b0` 一致。全帧完成，未开始行数0，用时50.219秒。

|类型|唯一现存相对路径数|实际stat字节|
|---|---:|---:|
|MXL|254,035|1,982,103,220|
|PDF|254,035|11,123,131,191|
|MIDI|254,035|1,362,629,957|
|合计|762,105条类型化路径|14,467,864,368|

另有42行原本没有这三类路径，逐项保留，不记成新转换失败。目录行、相对路径、作品与配对是不同单位；未认证独立作品数或合格配对。这里的体积只覆盖这三类指针，不是raw源目录所有文件的总大小。

stat在原始根只读假设下按目录观察，不是整个文件系统同一时刻的原子快照；未读取音乐正文计算内容SHA，也不据存在性判断可读内容、谱面对应或版权。完整标量记录见[盘点摘要](RAW_INVENTORY_SUMMARY_20261201.json)。

## 和实际数据下载的关系

本机源根是 `D:/my_doc/miscellaneous/Music/workspace/Audio2PianoScore/fapvar/data/PDMX/raw/`。伙伴无需依赖这个作者机位置：已核同CSV版本的现成官方MXL/PDF原始归档入口、发布大小和MD5在[正式交接README](README.md)及[原始发布清单](PDMX_RAW_SOURCE_15571083.json)。这是可取的原始实体来源；本次stat表是metadata，不是新raw payload ZIP，也不替换原四开发包。

## 分工与下一动作

1. 已有相同版本源根时直接复用；没有时按正式入口取所需上游原始包，核发布传输摘要，保留上游目录及来源/许可声明。
2. Part2登记自己的raw_root并完成普通raw的inventory/接收记录，复用团队已认可的producer、版本和身份桥；不要把源MXL当预测或独立Gold。
3. 方法主责提供适用profile、源→ABC→reader调用、抽样/字段/判据与验证合同，并组织质量核验和独立验收；Part2按冻结方法扩量、恢复、统计全分母/成本并返回指定抽检材料与错误。
4. 原许可冲突、用途未知、既有hold、12外域UNRESOLVED、有限42803曝光关联域及封存参考边界保留。普通raw可接入准备工作，不要求先给全新完整Gold；正式内容任务仍须原研究关口的具名冻结。

早版路径检查开销过高，在148,000行/529.969秒处受控停止，原CSV、checkpoint、PID创建身份和字节精确代码快照完整保留。后继只优化目录元数据缓存，以同一全帧完成；不把早版停止改成成功，也没有为寻求音乐正结果换样本。

## 可复用实现

新metadata入口在现有 `scripts/paper_d_team.py` 的 `raw-inventory` 子命令，逻辑位于 `src/omr_agent/delivery/raw_inventory.py` 的 `RawAssetInventory` 类；没有新增一次性生产脚本。输入必须有ledger SHA、raw_root、完整行数和预算，输出包含逐指针CSV、冻结、周期checkpoint和权威result.json。成功结果不重复跑，读取最终result而非最后一个周期checkpoint判断终态。

既有common_catalog_v1包中的 `catalog/3c051e2451c43b35c24360865c96c2b88460232ad3ff7be3d13d5d32cecbf6b0.jsonl` 就是同一份已批准ledger，接收者无需另取作者data目录。

```bash
python -S scripts/paper_d_team.py raw-inventory /path/to/paper_d_data/common_catalog_v1/catalog/3c051e2451c43b35c24360865c96c2b88460232ad3ff7be3d13d5d32cecbf6b0.jsonl \
  --ledger-sha256 3c051e2451c43b35c24360865c96c2b88460232ad3ff7be3d13d5d32cecbf6b0 \
  --raw-root /path/to/PDMX/raw --expected-rows 254077 \
  --budget-seconds 900 --output /path/to/new/inventory_result
```

这条命令只在伙伴首次接收验证或新的具名后继需要时运行；无需为已有同输入同代码的成功结果重复盘点。本次不新增科学验收分，D仍为43/100、12/22。
