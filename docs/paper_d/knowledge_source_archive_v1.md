# 真实源绑定诊断的历史知识关联

`pdmx_knowledge_execution.bind_archived_source_diagnostic` 关联已有5812012首源、v238/v245两条真实诊断收据。入口示例为 `examples/paper_d_source_archive_consumer.py`。用途仅 `contract_inspection`，不加载XML、ABC或MXL正文，不重新解析、转换或评价音乐。

它验证旧政策、实际converter trace、outer binding、聚合及单reader结果的JSON摘要和身份关系，保留原reader profile、cached ABC与源/候选描述。源正文摘要来自旧outer bridge已执行的绑定，本次不重新读取正文验证其现存字节。

旧实现交付四个coordinate-field-record-v1诊断字段。当前KnowledgeSpec指向另一个具名版本的semantic-state/notation-graph接口，不能把旧字段改名后当成当前调用成功。因此本关联明确输出 `current_checker_execution=UNSUPPORTED_NOT_EXECUTED`，D.STAFF01、D.RHYTHM01、D.TIES01仅有主题关联；`validated_reader_maps`仅验证现有provenance元数据结构，不等于新source-bound checker执行。

原分母744个reader视图中仅2个已授权执行，余742为NOT_AUTHORIZED_NOT_EXECUTED，不记成音乐NA或失败。原raw9状态、四字段状态/数量、隐藏休止符增量28、192条图边的历史证据与wholeHELD/usefalse保持。空fingering字段不作为指法效力证据，也不强配到当前KnowledgeSpec。

输出省略原始参考例子的音符内容；它属于历史取证关联，不是运行侧参考输入、来源PDF真值、独立音乐正确性或资源使用许可。新接口不改变原5812012、5783054 header桥的NA、388 canonical NA、12外域UNRESOLVED或有限42803域。本步不新增验收分或接收信心。

## 独立的历史 semantic 缓存接入

2026-11-26核实，另一个既有任务 `source_rebuilt372_semantic_state_20261121_01` 已真实运行 `compare_semantic_state`；5812012的v238/v245各有13字段结果，分别为9 EQUAL、4 DIFF。该缓存与上文四字段桥是不同产物。

现有消费者可附加 `--semantic-review` 和 `--expected-semantic-review-sha256`，调用 `bind_archived_semantic_diagnostic`。它复核独立B审核的代码/JSON摘要、旧冻结、caller、终态、同case和source/candidate/provenance身份链，将 D.STAFF01、D.STATE01、D.RHYTHM01、D.DIRECTIONS01 绑定到各自采用字段，另保留全部13字段的标量结果，不导出原始参考例子。

历史执行模块SHA为 `4444eb71…`，当前模块为 `8b635ffa…`。独立审核确认当前新增映射结构拒绝门，既有有效映射的正常路径相容；这属于历史执行证据继承和静态兼容，当前SHA实际调用仍为 `NOT_NEWLY_EXECUTED`。原四字段输出保持不变，新增缓存放在 `separate_semantic_cache`，证据角色是 `source_reference`，用途仅 `contract_inspection`。

分母分别保留：历史semantic批为372案例×2 reader=744个已执行视图；本次元数据接入只选择2个，余742为本次未选择。四字段桥自身的2已执行/742未授权未执行原义不变。接入不重新读取XML/ABC/MXL正文、不重跑checker、不授训练或正式评价许可，也不新增验收分。
