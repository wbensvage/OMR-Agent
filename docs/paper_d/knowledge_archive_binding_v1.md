# 既有F01归档的知识绑定 v1

接口：`omr_agent.data.pdmx_knowledge_execution.bind_archived_f01`。这是 [知识查询v1](knowledge_query_v1.md) 的后继消费者，用于给已经完成的固定F01合成挑战结果绑定知识ID、版本、任务、profile、操作阶段及资产身份。

它不重新执行processor、reader、renderer或模型，也不把旧执行改称“由知识引导的新执行”。

## 核验链

调用方提供冻结收据与完整终态账本各自的预先固定SHA，以及唯一case_id和归档目录。程序复用现有接口，检查：

1. `pinned_json`：freeze、完整batch ledger及对应case result的哈希和重复键。
2. 具名KnowledgeSpec与当前源码版本；冻结时processor源码与当前版本一致。
3. `build_scope/validate_executed_operations`：真实task/profile/flags、完整九字段和C1→C2声明。
4. F01的C0→C1结果，与S21/S22/S24各自C1→C2记录分开；修改标记必须与冻结预期和归档字节一致。
5. `prepare_restore`：核验C0/C1/C2全部归档，不创建恢复文件。输出只保留哈希、记录结果和身份，不含ABC正文或参考答案。

仅接受已知的 `B4-F01-new-optin-numeric-identity-v1` 冻结格式，且用途为 `contract_inspection`。不支持的profile、额外操作、缺日志、失败/未开始case、F01拒绝、错误版本或阶段不一致均拒绝，不替换样本。

## 命令入口

源码仓库根目录，Python 3.11或以上：

```powershell
$env:PYTHONPATH = "src"
python -m omr_agent.data.pdmx_knowledge_execution <归档目录> --freeze <freeze.json> --expected-freeze-sha256 <固定SHA> --ledger <batch_RESULT.json> --expected-ledger-sha256 <固定SHA> --case-id <唯一ID> --root .
```

输出 `binding_kind=retrospective_existing_execution_not_knowledge_guided`，同时保留 `training_eligible=false`、`evaluation_eligible=false`、`E3_complete=false`。

## 当前结果的含义

这条消费者证明“一个知识条目能够按版本指向真实历史执行及其修改、保护和归档证据”。它不证明新策略已使用知识，也不增加独立作品、自然比例、合格数据生产或实际任务收益。

当前归档C0是固定ABC合成fixture；它不是模型原生输出证据。因此原生模型输出及native→ABC转换为NOT_PROVIDED，独立音乐内容和整谱完整性为UNKNOWN，原PDF显示为NA。

现有 `ResearchDataset/PortableDataset` 的development_smoke入口保持原用途；加载许可不自动成为音乐处理、训练或正式评价许可，development_label也不能自动冒充运行时预测。本模块不复制或扩大该数据加载器。
