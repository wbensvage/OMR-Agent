# 真实源绑定诊断的历史知识关联

`pdmx_knowledge_execution.bind_archived_source_diagnostic` 关联已有5812012首源、v238/v245两条真实诊断收据。入口示例为 `examples/paper_d_source_archive_consumer.py`。用途仅 `contract_inspection`，不加载XML、ABC或MXL正文，不重新解析、转换或评价音乐。

它验证旧政策、实际converter trace、outer binding、聚合及单reader结果的JSON摘要和身份关系，保留原reader profile、cached ABC与源/候选描述。源正文摘要来自旧outer bridge已执行的绑定，本次不重新读取正文验证其现存字节。

旧实现交付四个coordinate-field-record-v1诊断字段。当前KnowledgeSpec指向另一个具名版本的semantic-state/notation-graph接口，不能把旧字段改名后当成当前调用成功。因此本关联明确输出 `current_checker_execution=UNSUPPORTED_NOT_EXECUTED`，D.STAFF01、D.RHYTHM01、D.TIES01仅有主题关联；`validated_reader_maps`仅验证现有provenance元数据结构，不等于新source-bound checker执行。

原分母744个reader视图中仅2个已授权执行，余742为NOT_AUTHORIZED_NOT_EXECUTED，不记成音乐NA或失败。原raw9状态、四字段状态/数量、隐藏休止符增量28、192条图边的历史证据与wholeHELD/usefalse保持。空fingering字段不作为指法效力证据，也不强配到当前KnowledgeSpec。

输出省略原始参考例子的音符内容；它属于历史取证关联，不是运行侧参考输入、来源PDF真值、独立音乐正确性或资源使用许可。新接口不改变原5812012、5783054 header桥的NA、388 canonical NA、12外域UNRESOLVED或有限42803域。本步不新增验收分或接收信心。
