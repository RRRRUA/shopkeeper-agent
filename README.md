# Shopkeeper Agent

面向电商数据分析的 **自然语言问数 / Text-to-SQL** 实验项目。用户通过 React 聊天界面提出问题，后端检索字段、指标和字段取值，生成 SQL，在 MySQL 中校验并执行，通过 SSE 返回流程进度和结果表格。

项目提供 FastAPI 后端、LangGraph 工作流、元数据知识库构建脚本、演示数仓 SQL 和前端。当前处于开发阶段，首次运行需要准备基础设施、模型文件与本地配置。

## 已实现能力

- 中文关键词抽取，字段、字段取值和业务指标的多路召回。
- Qdrant 字段/指标向量检索，Elasticsearch 字段取值全文检索。
- 补齐表结构、主外键、指标定义、日期和数据库方言上下文。
- LLM 生成 SQL，MySQL `EXPLAIN` 校验，失败时修正一次，再执行查询。
- FastAPI `POST /api/query` 返回节点进度、结果和错误事件。
- React 前端显示执行步骤和结果，支持示例问题、清空消息和停止请求。

前端保存当前页面的消息列表，后端每次只接收一个 `query`，没有持久化会话或多轮历史推理。结果直接来自 SQL，没有额外的 LLM 分析报告阶段。

## 工作流程

```mermaid
flowchart TD
    Q[用户问题] --> K[抽取关键词]
    K --> C[字段向量召回]
    K --> V[字段取值全文召回]
    K --> M[指标向量召回]
    C --> R[合并召回信息]
    V --> R
    M --> R
    R --> T[过滤候选表]
    R --> F[过滤指标]
    T --> X[补充结构、日期和数据库上下文]
    F --> X
    X --> G[生成 SQL]
    G --> E[EXPLAIN 校验]
    E -->|通过| S[执行 SQL]
    E -->|失败| A[修正一次]
    A --> S
    S --> O[SSE 返回结果]
```

图对应 [app/agent/graph.py](app/agent/graph.py)。修正后直接进入执行节点，没有再次校验或无限重试循环。

## 技术栈

| 层        | 组件                                                 |
| --------- | ---------------------------------------------------- |
| 后端      | Python 3.14、FastAPI、LangChain、LangGraph           |
| 数据库    | MySQL 8、SQLAlchemy、asyncmy                         |
| 检索      | Qdrant、Elasticsearch 8 + IK 中文分词                |
| Embedding | Hugging Face TEI，配置为 `BAAI/bge-large-zh-v1.5`  |
| 前端      | React 19、TypeScript、Vite 6、Tailwind CSS 3、Lucide |
| 依赖管理  | uv、pnpm，以及各自锁文件                             |
| 基础设施  | Docker Compose；Kibana 辅助查看 Elasticsearch        |

## 项目结构

```text
app/
├── agent/              图编排、状态、上下文、节点
├── api/                路由、请求结构、依赖、生命周期
├── clients/            外部服务客户端
├── conf/               YAML 加载和结构化配置
├── core/               日志与请求上下文
├── entities/           业务实体
├── models/             元数据库 ORM 模型
├── prompt/             提示词加载
├── repositories/       数据访问与检索
├── scripts/            知识库构建入口
└── services/           构建和查询服务
conf/                   app_config.yaml、meta_config.yaml
docker/                 Compose、MySQL 初始化 SQL
docs/learning/          自学讲义、启动与验收手册、离线实验脚本
frontend/               React 问数界面
prompts/                召回、过滤、生成和修正提示词
tests/                  单元测试
main.py                 FastAPI 入口 main:app
src/shopkeeper_agent/   打包入口，当前只打印问候语
AGENTS.md / PROMPT.md   学习协作规范与课程指令
```

`.env`、`logs/`、`docker/elasticsearch/`、`docker/embedding/` 被 `.gitignore` 忽略，不包含在克隆结果中，需要在新电脑上另外准备。

```
shopkeeper-agent/
├── conf/                               # 项目级配置目录
│   └── meta_config.yaml                 # 配置文件，用于声明待同步的表、字段和指标
└── app/                                # 后端应用主包
    ├── conf/                           # 程序内配置结构与配置加载相关代码
    │   └── meta_config.py              # 定义 meta_config.yaml 在程序里的结构
    ├── scripts/                        # 脚本入口层，负责接收参数并启动流程
    │   └── build_meta_knowledge.py     # 同步脚本入口，负责解析参数并调度构建流程
    ├── services/                       # 业务编排层，负责组织完整构建流程
    │   └── meta_knowledge_service.py   # 元数据知识库构建的核心业务逻辑
    ├── models/                         # ORM 模型层，定义元数据库表对应的 SQLAlchemy 模型
    │   ├── base.py                     # ORM 基类
    │   ├── table_info.py               # table_info 表对应的 ORM 模型
    │   ├── column_info.py              # column_info 表对应的 ORM 模型
    │   ├── metric_info.py              # metric_info 表对应的 ORM 模型
    │   └── column_metric.py            # column_metric 表对应的 ORM 模型
    ├── entities/                       # 业务实体层，统一表示表、字段、指标和值
    │   ├── table_info.py               # 表信息业务实体
    │   ├── column_info.py              # 字段信息业务实体
    │   ├── metric_info.py              # 指标信息业务实体
    │   ├── column_metric.py            # 字段与指标关系业务实体
    │   └── value_info.py               # 字段取值业务实体
    └── repositories/                   # 存储访问层，负责和底层存储打交道
        ├── mysql/                      # MySQL 相关仓储
        │   ├── meta/                   # 元数据库读写相关仓储
        │   │   ├── meta_mysql_repository.py      # 负责实现 meta 数据库的读写
        │   │   └── mappers/            # 业务实体与 ORM 模型之间的转换层
        │   │       ├── table_info_mapper.py      # table_info ORM 与业务实体转换
        │   │       ├── column_info_mapper.py     # column_info ORM 与业务实体转换
        │   │       ├── metric_info_mapper.py     # metric_info ORM 与业务实体转换
        │   │       └── column_metric_mapper.py   # column_metric ORM 与业务实体转换
        │   └── dw/                     # 数仓查询相关仓储
        │       └── dw_mysql_repository.py        # 负责实现 dw 数据库的查询
        ├── qdrant/                     # Qdrant 向量库相关仓储
        │   ├── column_qdrant_repository.py       # 负责 column 向量集合的读写
        │   └── metric_qdrant_repository.py       # 负责 metric 向量集合的读写
        └── es/                         # Elasticsearch 全文索引相关仓储
            └── value_es_repository.py            # 负责字段取值全文索引的写入
```

## 环境要求

- Git、uv 和 Python 3.14：`.python-version` 指定 3.14，`pyproject.toml` 要求 `>=3.14`。
- Node.js 20.19+ 或 22.12+，与前端 React 插件匹配；项目声明 `pnpm@10.33.0`。
- Docker / Docker Compose，或自行提供 MySQL、Qdrant、Elasticsearch 和 Embedding 服务。
- 可用的 OpenAI 兼容聊天模型服务，模型名、API Key 和 Base URL 必须匹配。

仓库没有后端应用镜像；以下步骤是在主机运行 Python 和前端，Docker 提供基础设施。

## 本地运行

### 1. 获取代码和依赖

```bash
git clone https://github.com/RRRRUA/shopkeeper-agent.git
cd shopkeeper-agent
uv sync --locked
```

从仓库根目录执行后端命令。`uv run shopkeeper-agent` 当前仅打印问候语，不会启动 Web 服务。

### 2. 准备基础设施

先核对 [docker/docker-compose.yaml](docker/docker-compose.yaml)：

| 服务          | 主机端口    | 容器端口    | 说明                     |
| ------------- | ----------- | ----------- | ------------------------ |
| MySQL         | 3307        | 3306        | 初始化 `meta`、`dw`  |
| Elasticsearch | 9200        | 9200        | 需要自定义镜像和 IK 插件 |
| Kibana        | 5601        | 5601        | 按需运行                 |
| Qdrant        | 6333 / 6334 | 6333 / 6334 | HTTP / gRPC              |
| Embedding     | 8081        | 80          | CPU TEI，挂载本地模型    |

启动前补齐两项被 Git 忽略的资源：

1. **构建 `docker-elasticsearch:latest` 镜像（含 IK 分词插件 `8.19.10`）**：
   - 将与 ES 版本对齐的 `elasticsearch-analysis-ik-8.19.10.zip`（可从 `infinilabs/analysis-ik` Releases `v8.19.10` 下载）放到 `docker/elasticsearch/plugins/elasticsearch-analysis-ik-8.19.10.zip`，或直接从原电脑拷贝整个 `docker/elasticsearch/` 目录。
   - 在 `docker/elasticsearch/Dockerfile` 中写入（已有则复用）：

     ```dockerfile
     FROM elasticsearch:8.19.10

     USER root

     COPY plugins/elasticsearch-analysis-ik-8.19.10.zip /tmp/

     RUN /usr/share/elasticsearch/bin/elasticsearch-plugin install --batch \
         file:///tmp/elasticsearch-analysis-ik-8.19.10.zip

     RUN chown -R elasticsearch:elasticsearch /usr/share/elasticsearch/plugins

     USER elasticsearch
     ```

   - 在仓库根目录执行构建：

     ```powershell
     docker build -t docker-elasticsearch:latest docker/elasticsearch
     ```

   - 索引使用 `ik_max_word`；Kibana 配置为 `8.19.10`，ES 版本需保持对齐。

2. **下载本地 Embedding 模型 `BAAI/bge-large-zh-v1.5`**：
   - 直接从原电脑拷贝 `docker/embedding/bge-large-zh-v1.5/`，或在仓库根目录使用项目锁定的 `huggingface-hub` CLI 下载：

     ```powershell
     # 如需国内镜像加速，可先设置：
     # $env:HF_ENDPOINT = "https://hf-mirror.com"
     uv run --locked hf download BAAI/bge-large-zh-v1.5 --local-dir docker/embedding/bge-large-zh-v1.5
     ```

   - 向量维度配置为 `1024`，必须与实际模型一致，目录路径需与 Compose 挂载路径对应。

准备好后执行：

```bash
docker compose -f docker/docker-compose.yaml up -d
docker compose -f docker/docker-compose.yaml ps
```

MySQL 初始化 SQL 只在新数据卷首次初始化时执行，现有卷不会自动重新导入。`docker/mysql/*.sql` 含建库和删表语句，重新执行前确认数据用途。

**端口说明：**[conf/app_config.yaml](conf/app_config.yaml) 当前已将 `db_meta.port`、`db_dw.port` 设为 **3307**，与 Compose 主机端口映射一致；仅在连接其他 MySQL 实例或修改端口映射时需要同步调整。

### 3. 配置模型与服务

编辑 [conf/app_config.yaml](conf/app_config.yaml)：

- `db_meta` / `db_dw`：元数据库和数仓的连接。
- `qdrant`：地址、端口、向量维度。
- `embedding`：TEI 地址和端口；实际模型由服务端加载。
- `es`：服务地址；取值仓储使用固定索引 `value_index`，不采用配置中的 `es.index_name`。
- `llm`：包含 `model_provider`、`model_name`、`api_key`、`base_url` 四个字段（定义见 [app/conf/app_config.py](app/conf/app_config.py)）。当前 `conf/app_config.yaml` 默认为 `model_provider: deepseek`、`model_name: deepseek-flash`、`api_key: ""`、`base_url: https://api.deepseek.com/`。调用真实 API 前，请核对 `llm.model_name` 是否为服务商当前可用模型名（如 `deepseek-chat`）。

[app/conf/app_config.py](app/conf/app_config.py) 会自动加载根目录 `.env`，且 [app/agent/llm.py](app/agent/llm.py) 在 `llm.api_key` 为空时会回退读取环境变量 `DEEPSEEK_API_KEY`。因此沿用默认 DeepSeek 配置时，**只需在项目根目录新建 `.env`**：

```dotenv
DEEPSEEK_API_KEY=<你的密钥>
```

如需通过 `.env` 切换其他模型服务商，也可在 `conf/app_config.yaml` 中使用 `${oc.env:变量名}` 引用自定义环境变量，例如：

```yaml
llm:
  model_provider: ${oc.env:LLM_PROVIDER}
  model_name: ${oc.env:LLM_MODEL}
  api_key: ${oc.env:LLM_API_KEY}
  base_url: ${oc.env:LLM_BASE_URL}
```

`.gitignore` 已忽略 `.env` 和 `logs/`，请勿把真实 API Key 硬编码写入 `conf/app_config.yaml`。现有 MySQL 凭据是开发示例，连接真实数据需单独配置。

### 4. 构建元数据知识库

初始化后的 `meta` 主要提供空表结构，需要继续构建知识库：

```bash
uv run --locked python -m app.scripts.build_meta_knowledge --conf conf/meta_config.yaml
```

脚本读取表字段与指标配置，从 `dw` 补齐字段类型和示例值，写入 `meta`；随后构建 Qdrant 的 `column_info_collection`、`metric_info_collection`，并将 `sync: true` 字段的取值写入 ES `value_index`。

构建不是全流程幂等操作：MySQL 使用新增写入，Qdrant 使用随机 UUID，重复运行可能出现主键冲突或重复向量。已有数据时先制定迁移方案。

### 5. 启动后端

```bash
uv run --locked python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

OpenAPI 文档：`http://127.0.0.1:8000/docs`。客户端初始化或文档能打开，不代表各外部服务和实际查询已验证。

### 6. 启动前端

在另一终端进入 `frontend/`：

```bash
pnpm install --frozen-lockfile
pnpm dev
```

默认访问 `http://localhost:5173`，以终端输出为准。Vite 代理将 `/api` 转发到 `http://127.0.0.1:8000`。可复制 `frontend/.env.example` 为 `frontend/.env`：

```dotenv
VITE_API_BASE_URL=
VITE_DEV_PROXY_TARGET=http://127.0.0.1:8000
```

若 pnpm 提示 `esbuild` 构建脚本未获准，运行 `pnpm approve-builds`，选择 `esbuild` 后重新安装或构建。前端说明见 [frontend/README.md](frontend/README.md)。

示例问题：统计华北地区销售总额；按会员等级统计 2025 年第一季度订单数和销售额；查询华东地区销售额最高的前 5 个商品。请让时间范围与演示数据对应，相对日期使用后端系统日期。

## API 与 SSE

请求：`POST /api/query`，JSON 请求体：

```json
{"query": "统计华北地区的销售总额"}
```

Windows PowerShell 可使用 `curl.exe` 消费流：

```powershell
curl.exe -N -X POST http://127.0.0.1:8000/api/query -H "Content-Type: application/json" --data-raw '{"query":"统计华北地区的销售总额"}'
```

响应为 `text/event-stream`，每条消息以 `data:` 开头，以空行分隔：

```text
data: {"type":"progress","step":"抽取关键词","status":"running"}

data: {"type":"progress","step":"抽取关键词","status":"success"}

data: {"type":"result","data":[{"销售总额":12345}]}

data: {"type":"error","message":"错误原因"}
```

数值仅为结构示例。进度状态有 `running`、`success`、`error`。流开始后的异常通过 `error` 事件返回，不一定是非 200 HTTP 状态；接口使用 POST，前端通过 `fetch` 消费，原生 `EventSource` 不能直接替代。

当前 SSE 不返回生成的 SQL 文本，SQL 和结果记录在后端日志中。

## 自学材料、离线实验与测试

仓库内置了配套的 12 课自学资料与离线实验脚本，适合在另一台电脑上边搭环境边跟学：

- [docs/learning/MISSION.md](docs/learning/MISSION.md)：学习目标与达成标准。
- [docs/learning/lessons/index.html](docs/learning/lessons/index.html)：12 课自学讲义，用本地浏览器直接打开即可，不依赖后端和 Docker。
- [docs/learning/index.html](docs/learning/index.html)：启动与验收手册（页面勾选状态保存在浏览器 `localStorage` 中，跨机不随 Git 同步）。
- [docs/learning/README.md](docs/learning/README.md)：离线实验与评分脚本说明，无需 Docker 和 LLM 密钥即可运行，例如：

```powershell
uv run --locked python docs/learning/lab.py sales
```

运行项目单元测试（当前包含 [tests/test_embedding_client_manager.py](tests/test_embedding_client_manager.py)，使用本地模拟 HTTP 服务，不依赖外部容器）：

```powershell
uv run --locked python -m unittest discover -s tests -v
```

## 构建与部署

```bash
cd frontend
pnpm build
pnpm preview
```

`build` 先检查 TypeScript，再输出 `frontend/dist/`；`pnpm lint` 目前也是 TypeScript 检查，不是独立 ESLint 流程。

生产环境需分别部署 Python 应用和前端静态文件。Vite 开发代理不包含在 `dist/` 中；同域部署时配置 `/api` 反向代理，并让 SSE 及时传输。跨域可在构建前设置 `VITE_API_BASE_URL`，但后端当前没有 CORS 配置，还需允许对应来源。

## 当前限制

- `EXPLAIN` 只检查 SQL 可解析性，提示词中的“仅查询”不是权限隔离。执行模型 SQL 的数仓连接应使用只读账号；演示初始化 SQL 当前授予较宽权限。
- 接口没有认证、租户隔离、统一查询超时或结果行数限制，适合先在本地演示数据使用。
- 修正 SQL 后直接执行，未再次校验；业务口径仍需与预期结果核对。
- `conf/meta_config.yaml` 的 AOV 描述指向平均订单金额，但相关字段只列 `order_quantity`，需要先核对定义。
- 字段示例值进入模型上下文，日志保存 SQL 与结果，接入真实数据时需确认访问范围。
- 前端停止请求中断浏览器接收，当前没有独立的数据库取消查询机制。

## 验证记录

本次文档更新（2026-12-31）：

- `uv run --locked python -m unittest discover -s tests -v` 通过（1 个用例：[tests/test_embedding_client_manager.py](tests/test_embedding_client_manager.py)）。
- `uv run --locked hf download --help` 已确认可用（基于锁定的 `huggingface-hub 1.33.0`）。
- 本次文档更新未重跑 Docker Compose 服务启动、知识库构建或真实收费 LLM 端到端问数；在新电脑补齐 Docker 资源与 `.env` 后需自行完成端到端验收。

历史记录（2026-10-13）：

- 当时 66 个 Python 源码文件通过语法检查，Compose 配置解析出 5 个服务，Node.js 24.12.0 / pnpm 11.25.0 下批准 `esbuild` 后前端 TypeScript 检查与生产构建通过（声明的 pnpm 10.33.0 未单独验证）。
- 当时记录的 `uv sync --locked` 超时及未忽略 `.env` / `logs/` 问题已随后续环境同步与 `.gitignore` 更新变化。

## 参与开发

通过功能分支提交。修改节点时保持 state、runtime context 和 SSE 事件结构一致；修改数仓或指标时同步更新 SQL、元数据和预期结果。提交前检查 `git diff`，运行对应验证，避免提交密钥、模型缓存、日志和数据库数据。

## 许可证

仓库当前未提供根目录许可证文件。复用或分发前与维护者确认授权，第三方依赖和模型遵循各自许可证。
