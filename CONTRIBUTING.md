# 团队同步与开发

Paper D新成员先读 [任务总入口](<docs/paper_d/paper D tasks.md>) 和 [数据使用说明](<docs/paper_d/paper D data guide.md>)。首个轻量数据任务无需模型环境。下文是完整研究库的工程协作约定。

## 先读方案

[Paper A](<paper A.md>)、[Paper D](<paper D.md>)保留原研究设计，团队当前执行以任务总入口及Stage 2已冻结版本为准。`records/`保留历史记录；
旧结论和旧流程保持原来的版本及适用范围。
历史E1～E5与正式A-E*/D-E*不是同一套编号。

## Git同步范围

| 内容 | 处理 |
|---|---|
| `src/`、`scripts/`、`tests/`、`pyproject.toml` | 提交源码、数据加载代码、生成/审计脚本和测试 |
| `configs/` | 提交共享配置、路径覆盖示例和各环境依赖版本 |
| `paper A.md`、`paper D.md`、`records/` | 提交方案、历史结果和来源记录 |
| `splits/romantic.json` | 提交冻结作品划分，不因换机器重新划分 |
| `third_party/abc2xml/`、`third_party/xml2abc/`、`third_party/VERSIONS.md` | 提交实际使用的少量转换器源码，保留版权和许可证声明 |
| `records/assets/` | 提交历史模型版本及SHA256记录，不包含权重 |
| `/data/`、`/weights/`、`/runs/`、`/third_party/ext/` | 本地保留，通过独立资产渠道共享，不进入Git |
| `.envs/`、虚拟环境、缓存、个人路径和凭据 | 忽略；可再生成缓存可以删除 |

`runs/`含本项目首次提交前的源码快照、原始预测、指标及失败记录，必须另行备份，
不能作为普通临时文件删除。论文中的本地数据/运行链接需要获取资产后才可访问。
仓库不替第三方代码、数据或模型重新授予许可证；不要擅自添加整个项目的开源许可。

## 最小环境

Python >=3.11；原始主环境与模型环境版本见`configs/requirements-*-lock.txt`。
以下在仓库根目录执行（PowerShell）：

```powershell
conda create -n omr_agent python=3.12
conda activate omr_agent
python -m pip install -e ".[dev]"
Copy-Item configs/paths.local.example.yaml configs/paths.local.yaml
```

如果本地覆盖文件已存在，直接编辑它，不要覆盖。配置`abcm2ps`的可执行文件路径；
共享默认值通过PATH查找。可在本地覆盖文件内指定共享磁盘上的数据或模型环境路径。
嵌套配置按键合并，因此只需写出不同的字段。

需要贴近历史环境时，可在同一Python小版本/平台的新环境安装主锁文件，再安装项目：

```powershell
python -m pip install -r configs/requirements-omr_agent-lock.txt
python -m pip install -e ".[dev]"
```

锁文件是历史已安装版本快照，不保证跨平台完整求解。整理时将本机`file://`依赖替换为
相同的包版本；pip版本取自实际环境。原wheel哈希仍保留在历史run快照中。
copista/rokot的CUDA torch包需要对应的PyTorch包索引；不要把三个模型的依赖全部装进
主环境。模型源码固定提交和许可见`third_party/VERSIONS.md`；worker由独立Python进程调用。

## 资产交接

团队需通过独立渠道提供下列资产，放回同名路径，或在`paths.local.yaml`覆盖位置：

- `data/Romantic/full_abc/`、`data/Romantic/processed_pairs/`，包含manifest、QA与失败记录。
- `data/C_validation/`中的开发图、manifest、预测和system候选相关材料，用于复核历史实验。
- 按需要提供`weights/{copista,homr,rokot}/`及固定版本的`third_party/ext/`。
- `runs/`的历史原始结果与快照；备份时保留完整目录结构。

本轮文件盘点为722段ABC，配对717成功/5失败；冻结划分36 dev/12 val/13 test作品。
`data/PDMX/`和`data/private/`属于本地独立资产，不随 Git 分发；克隆仓库不会取得已有研究材料。
文件级成功率不能代替字段正确性；已知gold缺陷见方案和`records/data_memory.md`。
推理不读取参考或生成undo；已观察dev/val与最终test的用途遵循两篇方案。

## 验证与协作

获取数据并配置abcm2ps后运行：

```powershell
python -m pytest -q --disable-warnings -p no:cacheprovider
```

已有测试包含工具链和数据集成检查，缺资产时不能承诺全套通过。只做配置修改可先运行
`python -m pytest tests/test_config.py -q -p no:cacheprovider`，无需数据或外部识别器。
实验入口和历史命令见README；不要在未核对配置和测试权限时直接重跑全部实验。

团队交付已纳入 `main`。每次从最新 `main` 创建各自工作分支：Part 1用 `codex/paper-d-stage2-part1-<topic>`，Part 2用 `codex/paper-d-stage2-part2-<topic>`。提交前检查`git diff --cached --stat`及实际文件列表，
确认没有数据、权重、凭据或个人配置。代码提交PR，由用户负责merge；成员和执行agent不自行推送main。实验结果说明数据/规则/模型版本及失败政策。
更新冻结划分或正式实验协议要形成新版本，不能静默覆盖。
