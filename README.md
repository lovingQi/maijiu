# 销售 AI 陪练系统（一期）

面向酒类销售培训的 AI 陪练 + 自动评分复盘 + 统一知识底座系统。一期范围、验收标准与排期见
[`docs/一期技术方案与交付范围(合同版).md`](docs/一期技术方案与交付范围(合同版).md)，完整产品全景见
[`docs/技术设计文档.md`](docs/技术设计文档.md)。

交付文档：[部署文档](docs/部署文档.md)（含容器化一键部署与云端 Nginx/HTTPS）、[操作手册](docs/操作手册.md)（运维/培训部/销售三类读者）、[接口文档](docs/接口文档.md)（REST + WebSocket 语音协议）。

## 一期核心能力

- 统一知识底座（结构化 + RAG 混合检索 + 重排）
- 销售陪练（文字 + 实时语音；人设/性格 + 隐藏状态机 + 动态策略 + 多轮）
  - 多客户标签页并行；切走/刷新自动从后端恢复进行中的对话；关闭标签≠结束（可重开）
- 自动评分与复盘战报（过程力 + 软实力，可解释、可取证）；对练记录可回放「对话过程」
- 多模型路由 + 三大守护 + 内容安全 + Token 计量
- 用户管理（仅 admin：增/改密/改角色/停用启用，含自我保护）
- 1 个用户端（小程序或 Web）+ 1 个问答应用（物料问答）

## 技术栈

- 后端/AI：Python 3.10 + FastAPI
- Agent/RAG：LangGraph + LlamaIndex
- 存储：PostgreSQL + pgvector；缓存：Redis
- 语音：云端流式 ASR/TTS + WebSocket
- 部署：单服务器 + docker-compose（不引入 K8s）

## 目录结构

```
project1/
├── docs/                  # 需求与技术方案文档
├── docker-compose.yml     # PostgreSQL+pgvector、Redis
├── .env.example           # 环境变量样例
└── backend/
    ├── requirements.txt
    ├── scripts/           # 初始化脚本（pgvector 扩展等）
    └── app/
        ├── main.py        # FastAPI 入口
        ├── core/          # 配置 / 日志
        ├── db/            # 数据库会话 / Base
        ├── cache/         # Redis 客户端
        ├── api/           # 路由聚合 + health
        ├── knowledge/     # 知识底座（结构化/CRUD/发布/导入）   [S1]
        ├── retrieval/     # 混合检索 + 重排                      [S1]
        ├── model_gateway/ # 多模型路由 + 降级                    [S2]
        ├── guardrails/    # 人设/知识/评分 三大守护              [S2]
        ├── safety/        # 内容安全双向审核 + 敏感词            [S2]
        ├── agent/         # ReAct 循环 + 工具调度                [S2]
        ├── memory/        # 上下文记忆（窗口/摘要/持久化）       [S2]
        ├── persona/       # 人设/性格 + 权重抽样                 [S2]
        ├── practice/      # 隐藏状态机 + 动态策略 + 多轮         [S2]
        ├── scoring/       # 评分 + 成交判定 + 战报               [S3]
        ├── voice/         # 实时语音（流式 ASR/TTS + WS）        [S5]
        └── metering/      # Token / 成本计量看板                 [S4]
```

> `[S1]~[S5]` 对应一期 Checklist 阶段（见合同版 §13）。S0–S5 已实现并经整改（R 阶段）对齐合同技术栈，新增 `auth/`（JWT+RBAC）与 `observability/`（Langfuse）模块。

## 整改增强（R 阶段，对齐合同技术栈）

| 项 | 内容 |
|---|---|
| D1 | RAG 主链路改用 **LlamaIndex**（QueryFusionRetriever 原生 RRF + 节点后处理重排）；问答智能体改用 **LangGraph** `create_react_agent`（真实 LLM 下自主调用工具，占位/异常降级确定性 ReAct） |
| D2 | 智能体工具补全：检索 / 记忆 / 状态三类 LangChain 工具 |
| D3 | 评分新增 **LLM 通道**，与规则分按 `SCORING_LLM_WEIGHT` 融合（`blend_score`），无 Key 回退纯规则 |
| D4 | 关键词检索改用 PostgreSQL **pg_trgm**（`word_similarity` + GIN 三元组索引），不可用降级 ILIKE |
| D5 | 接入 **Langfuse** 链路追踪（模型调用/问答/陪练/语音首音事件），无 Key 全程 no-op |
| D6 | **Redis** 落地：会话状态写穿缓存、接口限流、问答缓存（均 fail-open） |
| D7 | 语音**流式**：ASR/TTS 流式接口、WS 二进制音频分片上行、句级流式合成、首音延迟埋点 |
| D8 | 评分维度合成叠加**场景/性格有效权重** |
| D9 | **JWT + RBAC** 鉴权：admin/trainer/sales 三角色，管理类接口按角色保护，前端登录态 |

## 本地启动

> **全栈已容器化**：`cp .env.example .env` 后 `docker compose up -d --build` 一键起 **前端 + 后端 + PostgreSQL + Redis**（容器启动自动初始化库、均开机自启）。浏览器访问 **http://localhost** 即可登录（默认 `admin/admin123`；80 端口被占用时设 `WEB_PORT`）。完整部署（含云端 Nginx/HTTPS）见 [部署文档](docs/部署文档.md)。下方为「宿主机裸跑」的开发调试流程。

1. 准备环境变量：

```bash
cp .env.example .env
# 按所选大模型 / 语音厂商填写 .env 中的 API Key
```

> **大模型默认主力为 SiliconFlow `deepseek-ai/DeepSeek-V3.2`，备用 `Qwen/Qwen3.5-9B`**（见 `.env` 的 `LLM_PRIMARY_*` / `LLM_FALLBACK_*`）。销售陪练与物料问答页支持**主动选择本次模型**：菜单由 `.env` 的 `LLM_CATALOG` 配置（条目 `id|显示名|think`，默认含 DeepSeek-V3.2 / DeepSeek-V3 / Qwen3.5-27B / GLM-5.1），另含**官方 DeepSeek**（`deepseek-chat`，用独立官方 key `LLM_API_KEY/LLM_BASE_URL/LLM_CHAT_MODEL`，官方直连、低延迟可选）；未选用默认主力、所选失败自动降级到备用。两页还各有「**思考**」开关：开启后只显示支持思考的模型（条目标 `think`）、并把输出 token 上限放宽到 `LLM_THINK_MAX_TOKENS`（默认 2000），关闭则快速直答（陪练限 300）。

2. 启动依赖（PostgreSQL+pgvector、Redis）：

```bash
docker compose up -d
```

3. 安装后端依赖并启动：

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

4. 初始化数据库（建 pgvector 扩展 + 建表）：

```bash
cd backend && source .venv/bin/activate
python -m app.db.init_db
```

5. 健康检查与功能自测：

```bash
curl http://localhost:8000/api/health          # 存活
curl http://localhost:8000/api/health/ready     # 就绪（探测 DB/Redis）

# 登录获取 Token（首次初始化后默认管理员 admin / admin123，请尽快改密）
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# 创建知识条目（写操作需 admin/trainer）
curl -X POST http://localhost:8000/api/knowledge/items \
  -H 'Content-Type: application/json' -H "Authorization: Bearer $TOKEN" \
  -d '{"category":"product","title":"飞天茅台","body":"53度酱香型白酒，核心单品。"}'
# 发布生效（触发切片+Embedding）
curl -X POST http://localhost:8000/api/knowledge/items/1/publish -H "Authorization: Bearer $TOKEN"
# 混合检索（公开）
curl 'http://localhost:8000/api/retrieval/search?q=酱香型白酒&top_k=5'
```

> 默认管理员账号由 `.env` 的 `AUTH_DEFAULT_ADMIN_*` 配置，在 `python -m app.db.init_db` 时注入；生产环境务必修改 `JWT_SECRET` 与默认密码。

## 运行测试

本机存在 ROS（`/opt/ros`）注入的 `PYTHONPATH` 与 pytest 插件，运行测试需隔离：

```bash
cd backend && source .venv/bin/activate
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest
```

## Embedding / Rerank 说明

未配置 `EMBEDDING_*` Key 时，系统回退到**本地占位 Embedding**（确定性、可跑通管线，但无语义），仅供开发联调；上线前必须在 `.env` 配置真实云端 Embedding/Rerank 服务。

## 当前进度

按合同版 §13 Checklist 推进：
- ✅ S0 #5 仓库/环境/骨架工程
- ✅ S1 知识底座：#6 结构化 Schema、#7 CRUD+发布生效+日志、#8 切片+Embedding 管线、#9 混合检索+RRF+重排
- ✅ S2 陪练内核：#10 多模型路由网关+降级、#11 内容安全+三大守护、#12 ReAct 问答（物料问答应用）、#13 记忆、#14 人设/性格（2 场景×3 性格）、#15 隐藏状态机、#16 动态策略+多轮+收尾（文字对练打通）
  - 已验证：编译、应用导入（19 路由）、单测 **32 项**通过、陪练多轮编排逻辑级冒烟通过
  - 占位模式（无 LLM Key）可跑通全链路；接入真实大模型后即为自然对话
  - 待具备 PostgreSQL 环境（`docker compose up`）后执行 DB 端到端联调；检索 Top-5 命中调优需甲方 50 条测试集
- ✅ S3 评分与战报：#18 过程力+软实力评分（规则+取证+可解释）、#19 成交判定+场景/性格加权（后台可配）、#20 战报生成（归因/曲线/总结）
  - 已验证：编译、应用导入（26 路由）、单测 **40 项**通过
- ✅ S4 应用与前端：#21 React+AntD 用户端（陪练含"按住说话"、教学模式、战报）、#22 物料问答应用、#23 Token/成本计量看板（网关埋点+看板）
  - 已验证：后端导入（27 路由）、单测 40 项通过；前端 `npm run build` 成功
- ✅ S5 实时语音：#24 流式 ASR 适配器、#25 流式 TTS 适配器（多音色+西语）、#26 WebSocket 语音对练链路（前端按住说话录音→WS→ASR→对练→TTS）、#27 弱网/异常自动降级文字
  - 占位模式（无语音 Key）按住说话自动降级为文字提示；配置 ASR/TTS Key 后即为实时语音
- ✅ R 阶段整改（D1–D9）：LangGraph+LlamaIndex、pg_trgm 全文检索、LLM 评分通道、Langfuse、Redis 缓存/限流、流式语音、场景/性格权重、JWT+RBAC
  - 已验证：编译、应用导入（**32 路由**含 WS）、单测 **74 项**通过；前端 `npm run build` 成功
  - 占位模式可跑通全链路；接入真实大模型/语音/Langfuse Key 后启用云端能力
- ⏭️ 后续：S6 联调交付（需 Postgres + 各服务 Key 的真实环境）；语音首音≤3s 实测需甲方语音 Key

### 前端启动

容器化部署后前端已在 **http://localhost**（无需手动起）。仅在需要**改前端代码热更新**时另起 Vite 开发服务器：

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173 （已配置 /api 代理到 8000）
```

> 页面：登录后进入 销售陪练 / 物料问答 / 我的对练记录（全角色）；管理后台子菜单 知识管理 / 评分配置 / 操作日志 / 敏感词 / 计量看板（仅 admin/trainer）。需后端 + PostgreSQL 运行后数据才完整。
>
> 陪练支持 **10 个场景 × 11 种隐藏性格**（随机分配）、可选音色、随时「结束本局」生成战报、历史回看。

### 新增主要 API

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/login` | 登录获取 JWT（默认 admin/admin123） |
| GET | `/api/auth/me` | 当前登录用户信息 |
| POST | `/api/knowledge/items` | 创建知识条目（草稿，需 admin/trainer） |
| POST | `/api/knowledge/items/{id}/publish` | 发布生效（触发切片+Embedding） |
| GET | `/api/retrieval/search?q=` | 混合检索 Top-5 |
| POST | `/api/practice/sessions` | 开启一局陪练（随机人设） |
| POST | `/api/practice/sessions/{id}/messages` | 进行一轮对练（`?reveal=true` 教学模式看隐藏状态） |
| POST | `/api/qa/ask` | 物料问答（基于知识底座） |
| POST | `/api/scoring/sessions/{id}/evaluate` | 评估一局并生成战报 |
| GET | `/api/scoring/sessions/{id}/report` | 查看战报（评分/归因/曲线） |
| GET/PATCH | `/api/scoring/dimensions` `/api/scoring/deal-config` | 培训部调评分维度/权重 |
