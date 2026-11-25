# 单例历史预测的知识消费

本入口将已核验的历史模型预测，按具名 `development_processing` 授权交给已有 faithful processor。入口是 `examples/paper_d_candidate_consumer.py`；旧 `ResearchDataset`、`PortableDataset` 和 bundle 用途枚举保持原版。

候选准备与运行分开。准备侧从固定 SHA 的历史缓存抽出一个预测 ABC，核对已验身份索引中的摘要；运行侧只得到独立预测包和该次处理授权。包内资产为 `input`，处理合同明确其语义为 `historical_model_prediction`，没有 development_label、Gold 正文或历史评分。PortableDataset 负责原有的有界加载；加载前验证的独立处理授权负责精确候选、知识、实现、用途及预算。

固定选例从已验身份的 dev 元数据按 `(model,page)` 排序取首项。失败、拒绝和 NOOP 保留该例；不按分数或触发情况替换。

任务使用 `instrument_unconfirmed`、faithful profile、仅 `enable_spelling=True`，声明 `symbol_only`、`image=null`、`source_mode=not_used`、空参考描述列表。F01 的 C0→C1 与 S21/S22/S24 的 C1→C2 分别记录。历史 Verovio 图像的资格不转授；图像不参与本符号任务。

每次运行最多一个候选、18次 ABC→XML reader 调用、120秒。其中处理门最多12次，提交后的 C0/C1/C2 各用两版 reader 复核，最多6次。无新模型调用或 native→ABC 重转换。reader 调用前原子保存调用数、阶段及进程身份；控制器超时停止进程树，不自动重试。

输出包含完整处理结果及 proposal 历史、三阶段 ABC、各阶段 SHA、知识绑定、提交后双 reader 保持性和既有 `prepare_restore` 的回滚验证。完成执行、字段保持 PASS/FAIL/UNKNOWN、知识是否触发以及音乐正确性分轴记录。源参考正确性、整谱完整性与原图显示未由本任务评价，`E3_complete=false`；单例接入不自动增加验收分。

本轮冻结与终态位于 `data/PDMX/paper_d_stage2_candidate_consumer_20261126_v1`。初稿审核 HOLD、后继授权和全部失败终态保留。

本轮实际锁定 `copista_28m/R00039_p001`，1712字节；1/1完成，8次 reader 调用，控制器耗时2.37054秒。F01及三条基础规则均未改变输入，C0/C1/C2摘要一致；提交后两段字段保持性均PASS，回滚校验通过。它证明真实消费路径接通，不提供编辑改善的证据。历史身份索引中的 `body_exported=false` 描述旧审计；本轮已隔离、加载并本地归档该预测。
