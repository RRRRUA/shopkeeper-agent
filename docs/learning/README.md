# Shopkeeper Agent 自学与实验指南

打开 [自学讲义](lessons/index.html#01) 或 [启动和验收手册](index.html)。直接用浏览器打开本地 HTML 即可，不需要启动项目。若编辑器只显示源码，可以在 PowerShell 里运行。

```powershell
Set-Location D:\shopkeeper-agent
Invoke-Item .\docs\learning\lessons\index.html
```

建议第一次先读 01.1～01.4，跑一遍 sales，再去第 02 课写参考 SQL。要接着原教程第七章学，请直接读 [第 05 课](lessons/index.html#05)。每次先预测、再运行，最后遮住答案用自己的话复述。提问时告诉导师小节号、你的预期、实际观察和最困惑的一行，日志只贴脱敏片段。

## 跟着实际调用链选课

| 课 | Markdown 原文 | 交付给自己的练习 |
|---|---|---|
| 01 | [启动与排错](lessons/01.md) | 一张端口与进程图 |
| 02 | [先用 SQL 回答业务问题](lessons/02.md) | 一条跨表汇总 SQL 和一个重复计数反例 |
| 03 | [读懂这份 Python 代码](lessons/03.md) | 一次构建入口断点观察 |
| 04 | [跟踪一次 HTTP 请求](lessons/04.md) | 从 JSON 追到异步生成器 |
| 05 | [配置怎样变成知识库](lessons/05.md) | 一个字段在各层的对象和去向 |
| 06 | [为什么用三路检索](lessons/06.md) | 区分关键词、向量点与实体去重 |
| 07 | [工作流怎样并行和分支](lessons/07.md) | 正常与校正两条轨迹 |
| 08 | [从检索结果补出联表条件](lessons/08.md) | 手算三组候选字段 |
| 09 | [模型如何写 SQL 和修错](lessons/09.md) | 四种查询路径的判定表 |
| 10 | [网页为什么能逐步显示进度](lessons/10.md) | 不同分块下的事件还原 |
| 11 | [测试与可靠性](lessons/11.md) | 能捕获金额与数量混淆的测试 |
| 12 | [独立改造与模拟面试](lessons/12.md) | 独立改动、题集评分和失败样例 |

## 实验命令

项目根目录执行。阅读 HTML 不依赖 Python。运行脚本使用项目已有虚拟环境。若是新机器，先按手册准备依赖。首次导入 LangGraph 和分词库可能较慢。

```powershell
Set-Location D:\shopkeeper-agent
.\.venv\Scripts\python.exe docs\learning\lab.py sales
```

把末尾的 sales 换为下表中的模式。每次用独立进程执行。脚本不要求提供聊天模型密钥，不启动容器，不向本地 MySQL 或索引写数据。

| 模式 | 使用项目的真实部分 | 替代的部分 |
|---|---|---|
| sales | dw.sql 中的订单和维表样本 | SQLite 内存表，不执行原库 DDL、授权、删表 |
| meta | MetaKnowledgeService.build、OmegaConf、字段 Mapper | 内存仓储、文本回显代替向量，未测提交 |
| merge | 构建服务和 merge_retrieved_info | 固定候选，测试 AOV 与金额列的关系 |
| trace | 图、节点、提示词装配和解析、事件与状态更新 | 固定模型回答及检索命中，SQLite 代替 MySQL |
| http | 上一行加 QueryService、路由、请求校验、SSE | 独立 FastAPI TestClient，不走服务端生命周期、浏览器和网络 |
| reference | cases.csv 中 12 题的参考 SQL | 原始样例内存库，含留出题答案 |
| all | 依次运行以上实验和内置断言 | 包含 reference，做盲测前不要用 |

[lab.py](lab.py) 只为当前样例设计。SQLite 的类型、约束、日期函数、数值精度和 EXPLAIN 与 MySQL 有差异。脚本行数和结果断言与当前原始样例绑定。若仓库更换数据先核对 [dw.sql](../../docker/mysql/dw.sql)。不要替换成生产数据。

## 评分和证据

[题集](cases.csv) 与 [评分工具](score.py) 对应第 12 课。直接运行 score.py 输出空白模板，填入每轮 12 个单值结果，按课程约定保存 UTF-8 CSV，运行 `.\.venv\Scripts\python.exe docs\learning\score.py .\my-results.csv`。每一版每一轮需要独立的 version、run 组合。缺题、重复题目会被拒绝，超时和执行失败保留在分母内。

这些课程文件、固定回答和评分器属于 AI 辅助材料。它们不能证明真实模型表现或个人掌握程度。浏览器上次打开的课和验收勾选视本地存储能力保留，文字学习进度由导师在实际学习收尾时另行记录。

## 修改讲义后怎样刷新

各课正文在 `lessons/01.md` 至 `lessons/12.md`。网页用本项目锁文件中的 markdown-it-py 渲染。编辑 Markdown 后运行：

```powershell
.\.venv\Scripts\python.exe docs\learning\build_reader.py
```

它只重新生成 `lessons/index.html`，不改原手册。保留同目录的 reader.css 和 reader.js 才能完整显示交互练习。点小节标题旁的 §，可以给当前小节加书签。例如 [05.3 对象映射](lessons/index.html#05.3)。Markdown 阅读器若不支持折叠答案，改用本地 HTML。
