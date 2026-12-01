# Paper A当前数据与D共享接口接入

更新：2026-12-01。本文只同步D数据交接和现有共享接口；不修改Paper A方法、25项验收、训练计划或进度。

## 先更新代码和说明，原四开发ZIP不换版

保存本地修改后拉取main。现有四个v1 ZIP在2026-12-01只是重新核验，字节数、压缩SHA和包内manifest仍与原批准版相同；不是新包，也不替换旧包。已有相同SHA的本地包无需重下或重跑旧音乐批。

Paper A需要 common_blobs_v1.zip、common_catalog_v1.zip、papera_development_v1.zip。依赖共同解压到同一个paper_d_data父目录；共享common包不重复存多份。真实位置、每包大小、下载链接尚未登记的状态及解压根见[D数据实际交付状态](../paper_d/DATA_DELIVERY_STATUS.md)、[包索引](../paper_d/PACKAGE_INDEX.md)和[使用说明](<../paper_d/paper D data guide.md>)。

papera_development_v1含16个共享开发片段引用、400个Gold段候选索引；实际Gold载荷为13个连续段/44合成页及ABC。它们不是400段全载荷、未见保留集或新增独立Gold。common_catalog_v1中的254077是目录行，不是已交付254077份实体配对。

新的大规模raw实体包尚未交付。本次新增README/校验JSON/metadata清单不能当作新payload。后续普通raw增量按原用途和版本接入；封存参考、权利冲突和未知用途保留原状态，不等质量全验才交普通raw候选，也不把候选当qualified。

## 现有材料到手后现在能做什么

```bash
git switch main
git pull --ff-only origin main
python -S scripts/paper_d_team.py list /path/to/paper_d_data/papera_development_v1
```

P1可继续现有包的目录/开发I/O、任务/版本/角色绑定与消费者合同；P2/P3可依原v2分工使用明确开发材料或自己的合成fixture接诊断、状态/行动合同，不等待D全部editor或新独立保留数据。新的OMR内容批、训练和正式评价仍按A原任务冻结用途、输入和预算，本次代码pull不自动启动它们。

## D当前实际接口，不把规划当能力

源码根设置PYTHONPATH=src后，可只查询元数据：

```bash
python -m omr_agent.data.pdmx_knowledge
python -m omr_agent.data.pdmx_knowledge --knowledge-id D.F01
```

查询不会读取音乐参考、执行处理器或授予新用途。Python库提供query、get、assess_context、validate_implementation；最后两者分别检查声明上下文和源码版本，实际证据、依赖和资格仍由调用者验证。11项采用范围见[D知识查询说明](../paper_d/knowledge_query_v1.md)。

- D.STAFF01/STATE01/RHYTHM01/DIRECTIONS01需要source_reference、candidate及实际converter_trace；D.TIES01也是源/候选图比较，开放端点保NA。不能把源参考状态送给A无参考运行时。
- D.F01是显式faithful有限编辑，仍受真实processor门约束；S21/S22/S24固定challenge被gate拒绝，不作为已证成功editor；D.LAYOUT01停用；D.ROLLBACK01恢复具名SHA归档阶段。
- 最小请求/真实候选消费及A-facing接收者只证明其具名范围的实际调用和交付；不证明完整A策略、独立Gold质量或音乐改善。
- 历史5812012的四字段桥与13字段semantic缓存是不同具名产物；旧执行SHA和当前静态兼容分开，不能冒称当前checker在该case重新执行。

## 三类角色保持分离

|对象|可见范围|
|---|---|
|运行时candidate/图像/实际转换trace|按具体A任务授权输入；不夹带Gold、源参考或评分|
|development_label|开发/具名监督角色，不自动当模型运行时预测|
|source_reference/独立参考/旧人工事实|按相应用途留在参考、监督或提交后评价侧；不通过query或KnowledgeBinding混进运行时|

A按原合同实现source-free图像诊断、知识适用判定、音乐状态、动作选择、SFT/RL和其独立机制实验；D维护共享语义、确定性工具与已验证支持域。共享缺陷给知识ID/版本、最小复现、预期/实际和证据，由D语义主责修一次，不另写近似parser。

新版本先核profile、工具、实现SHA、数据/用途/曝光和依赖；同SHA同范围证据继承，发现新域或字段缺口时具名登记。本文不把任何D工程验收分转成A的科研完成度。
