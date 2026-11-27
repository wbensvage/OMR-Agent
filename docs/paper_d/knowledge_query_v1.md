# Paper D 知识查询接口 v1

版本：`paper-d-adopted-knowledge-v1`。需求继承 [知识合同](knowledge_contract.md)，本页说明实际新增接口，不改写旧冻结合同与结果。

## 查询和消费者

在源码仓库根目录，使用 Python 3.11 或以上：

```powershell
$env:PYTHONPATH = "src"
python -m omr_agent.data.pdmx_knowledge --family spelling
python examples/paper_d_knowledge_consumer.py
```

第一条查询采用子集元数据；第二条核对具名源码版本，生成 F01 的 faithful 开发请求模板。两者均不执行读谱、改谱、读取音乐参考或授予训练/正式评价资格。

库入口为 `omr_agent.data.pdmx_knowledge`：

- `query(knowledge_id=..., family=..., mechanism=..., role=...)`：组合过滤；无匹配返回空 tuple。
- `get(knowledge_id)`：取得具名不可变 KnowledgeSpec；未知 ID 报错。
- `assess_context(spec, purpose=..., evidence_roles=...)`：只检查用途和证据角色的声明是否齐备。返回 `ready_for_caller_validation`，证据有效性仍未验证。
- `validate_implementation(spec, root)`：核对具名源码的 UTF-8/LF SHA；缺文件或版本不符拒绝。不动态加载或执行该函数，依赖闭包由实际调用者继续验证。

源码、示例和合同测试分别为 `src/omr_agent/data/pdmx_knowledge.py`、`examples/paper_d_knowledge_consumer.py`、`tests/test_pdmx_knowledge.py`。

## 采用范围与证据角色

11个具名条目覆盖原八族；185项历史清单仍是逐条修订登记，不等于185项可执行操作。

|条目|角色与当前状态|
|---|---|
|D.STAFF01、D.STATE01、D.RHYTHM01、D.DIRECTIONS01|有源语义检查；要求 source_reference、candidate 和实际 converter_trace|
|D.TIES01|源/候选端点图比较；开放或孤立端点保留不完整状态|
|D.F01|显式选择 faithful profile 的有限时值写法编辑；仍需实际processor gate|
|D.S21、D.S22、D.S24|已有proposal实现，固定挑战中被gate拒绝；不作为已证实成功editor选择|
|D.LAYOUT01|旧排版编辑停用；不提供自动布局编辑函数|
|D.ROLLBACK01|只恢复C0或C1；C0/C1/C2均为必须校验的归档依赖|

每条记录提供版本、决定注册表与D4证据收据、实际模块/函数及源码SHA、输入输出约定、采用字段、机制索引、案例与不足。源码版本核对不替代工具、输入、用途、权限、曝光、参考权威和实际结果验证。

源参考检查与运行时图像诊断分开。消费者不得把 source_reference 或旧人工答案夹入运行时观察。最小F01消费者列出完整管线：F01位于C0→C1，S21/S22/S24分别位于C1→C2并各自接受gate；结果不能只归因于F01。消费者仅生成参数模板；实际调用前仍须绑定候选、source_group、task、工具依赖与预算，调用后核处理器的真实修改/保护/拒绝及终态。

## 继续保留的边界

- F01不覆盖首个tuplet token，倚音按已测边界保护，不宣称任意ABC规范化。
- 方向事件相等不认证跨段spanner端点；该项仍可为NA。
- layout editor停用，源码文本保护不认证原PDF显示忠实性。
- 历史Graph负控继承caller与聚合日志，保留事后SHA而非当时逐例签名的事实。
- D4的有限复杂结构验收不替代自然比例、独立保留验证、生产质量或E3实际数据消费验收。
