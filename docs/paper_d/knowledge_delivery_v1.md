# 有限 A-facing 知识交付与接收

`pdmx_knowledge_delivery` 和 `examples/paper_d_a_receiver.py` 提供一个 symbol-only 接收实例。它对应 D 的交付验收，不替代 A 的策略、状态、诊断或其完整 `papera.v1` 对象实现。

本版仅接收已经完成的 `copista_28m/R00039_p001` faithful 开发调用。沿用原生 MusicXML 与 cached ABC 的已验身份，以及 F01 和 S21/S22/S24 全部 unchanged 的原终态。没有新增音乐处理、模型推理或 native→ABC 转换；不换样本寻找触发。

运行包只有预测 ABC 和固定 SHA 的 `handoff.json`。Candidate 保留原生/派生身份及转换无损性 UNKNOWN；KnowledgeBinding 固定知识、决定和代码版本；ToolResult 提供实际工具版本、动作终态、费用及未评价范围。接收者在打开候选前验证闭合字段白名单、版本和用途。顶层、嵌套结构及标量身份中的 reference/score 夹带均拒绝。

接收者实际加载预测，保存 runtime 投影、提交 ABC 和 submission SHA。运行进程不打开发送侧处理结果、历史评分或参考正文；这是进程与显式合同的隔离，不声明文件系统安全沙箱。

独立评价进程在接收提交后核验真实提交字节、runtime 摘要、COMPLETE 终态及固定 handoff，然后关联原处理结果、原授权及已执行的三阶段双 reader 检查。复用要求候选、task、代码、工具和各阶段身份一致，漂移即拒绝。评价明确标为 `previously_executed_same_input_code_tools_task_raw9_self_preservation`，`Gold=null`，独立音乐质量及整谱完整性 UNKNOWN；不重复 reader。

合同测试包括参考/评分哨兵、嵌套身份夹带、用途/角色/版本拒绝、实际接收，以及真实提交、runtime 和终态漂移。测试使用具名工程 fixture；真实接收复用原已审开发预测。全部任务、子 PID/创建时间、失败或未开始状态和日志摘要由冻结控制器保存，超时不自动重试。

本轮产物入口：`data/PDMX/paper_d_stage2_a_delivery_20261126_v1`。原冻结与前审 HOLD 保留，执行按具名后继冻结。只有独立研究和代码验收后的实际证据进入原 E3 的2分单元；本接口不增加数据质量、模型收益或保留测试主张。
