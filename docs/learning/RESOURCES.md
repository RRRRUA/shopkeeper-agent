# Shopkeeper Agent 阅读地图

## 自学入口

- [12 课离线讲义](lessons/index.html#01) 按课程阅读，源文件在 `lessons/01.md` 至 `12.md`。提问时可直接引用小节号。
- [实验指南](README.md) 说明哪些代码由项目实际执行、哪些依赖由实验替代。包含评分与维护命令。
- [第 05 课](lessons/index.html#05) 对应外部教程第七章的元数据内容。[第 07 课](lessons/index.html#07) 讲工作流编排。

## 知识来源

| 要解决的问题 | 本地入口 | 对照资料 |
|---|---|---|
| 怎样启动，哪些东西跑在容器里 | [Compose](../../docker/docker-compose.yaml) · [Python 依赖](../../pyproject.toml) · [前端命令](../../frontend/package.json) | [uv 锁定依赖](https://docs.astral.sh/uv/concepts/projects/sync/) · [Compose 启动](https://docs.docker.com/reference/cli/docker/compose/up/) · [停止](https://docs.docker.com/reference/cli/docker/compose/stop/) |
| 一次请求走过哪里 | [入口](../../main.py) → [路由](../../app/api/routers/query_router.py) → [服务](../../app/services/query_service.py) → [前端事件解析](../../frontend/src/lib/agentApi.ts) | [FastAPI 入门](https://fastapi.tiangolo.com/tutorial/first-steps/) 讲解应用对象、路由与接口文档 |
| 数据的含义从哪里来 | [数仓样例](../../docker/mysql/dw.sql) · [元数据表](../../docker/mysql/meta.sql) · [业务配置](../../conf/meta_config.yaml) | 先找华北和订单金额，再比较 GMV、AOV 的描述和依赖字段 |
| 知识库何时写入 | [构建脚本](../../app/scripts/build_meta_knowledge.py) → [构建服务](../../app/services/meta_knowledge_service.py) → [元数据仓储](../../app/repositories/mysql/meta/meta_mysql_repository.py) | 对照两处 session.begin() 与向量、全文索引写入顺序，思考中断后的恢复 |
| 如何组织 Agent | [工作流](../../app/agent/graph.py) · [状态](../../app/agent/state.py) · [运行依赖](../../app/agent/context.py) · [合并](../../app/agent/nodes/merge_retrieved_info.py) | [LangGraph 工作流与 Agent](https://docs.langchain.com/oss/python/langgraph/workflows-agents) 对照并行、路由和固定流程 |
| SQL 怎么生成、检查、执行 | [提示词](../../prompts/generate_sql.prompt) → [校验节点](../../app/agent/nodes/validate_sql.py) → [数仓仓储](../../app/repositories/mysql/dw/dw_mysql_repository.py) | [MySQL 8.0 EXPLAIN](https://dev.mysql.com/doc/refman/8.0/en/explain.html) 查执行计划及其适用范围 |

## 交流与复盘

- [LangChain 官方论坛](https://forum.langchain.com/) 可查 LangGraph 状态和流式执行案例。提问时用最小例子，去掉密钥、连接地址和真实业务数据。
- 请同学给一道没见过的问题，先各自写下预期答案再演示。分歧往往能暴露业务定义中的歧义。

## 待补证据

本机的 Docker 数据卷、索引和模型权限需在服务可用时检查。仓库里的示例问题可以练手，衡量改动效果还需要单独留出评测题。
