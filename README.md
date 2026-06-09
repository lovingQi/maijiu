# 销售 AI 陪练系统（一期）

面向酒类销售培训的 AI 陪练 + 自动评分复盘 + 统一知识底座系统。一期范围、验收标准与排期见
[`docs/一期技术方案与交付范围(合同版).md`](docs/一期技术方案与交付范围(合同版).md)，完整产品全景见
[`docs/技术设计文档.md`](docs/技术设计文档.md)。

## 一期核心能力

- 统一知识底座（结构化 + RAG 混合检索 + 重排）
- 销售陪练（文字 + 实时语音；人设/性格 + 隐藏状态机 + 动态策略 + 多轮）
- 自动评分与复盘战报（过程力 + 软实力，可解释、可取证）
- 多模型路由 + 三大守护 + 内容安全 + Token 计量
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

> `[S1]~[S5]` 对应一期 Checklist 阶段（见合同版 §13）。当前处于 **S0 #5 骨架搭建**，各业务模块为待实现的包结构。

## 本地启动

1. 准备环境变量：

```bash
cp .env.example .env
# 按所选大模型 / 语音厂商填写 .env 中的 API Key
```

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
# 创建知识条目
curl -X POST http://localhost:8000/api/knowledge/items -H 'Content-Type: application/json' \
  -d '{"category":"product","title":"飞天茅台","body":"53度酱香型白酒，核心单品。"}'
# 发布生效（触发切片+Embedding）
curl -X POST http://localhost:8000/api/knowledge/items/1/publish
# 混合检索
curl 'http://localhost:8000/api/retrieval/search?q=酱香型白酒&top_k=5'
```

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
  - 已验证：后端导入（30 路由含 WS）、单测 **47 项**通过；前端构建成功
  - 占位模式（无语音 Key）按住说话自动降级为文字提示；配置 ASR/TTS Key 后即为实时语音
- ⏭️ 后续：S6 联调交付（需 Postgres + 各服务 Key 的真实环境）

### 前端启动

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173 （已配置 /api 代理到 8000）
```

> 页面：销售陪练 / 物料问答 / 知识管理 / 计量看板。需后端 + PostgreSQL 运行后数据才完整。

### 新增主要 API

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/knowledge/items` | 创建知识条目（草稿） |
| POST | `/api/knowledge/items/{id}/publish` | 发布生效（触发切片+Embedding） |
| GET | `/api/retrieval/search?q=` | 混合检索 Top-5 |
| POST | `/api/practice/sessions` | 开启一局陪练（随机人设） |
| POST | `/api/practice/sessions/{id}/messages` | 进行一轮对练（`?reveal=true` 教学模式看隐藏状态） |
| POST | `/api/qa/ask` | 物料问答（基于知识底座） |
| POST | `/api/scoring/sessions/{id}/evaluate` | 评估一局并生成战报 |
| GET | `/api/scoring/sessions/{id}/report` | 查看战报（评分/归因/曲线） |
| GET/PATCH | `/api/scoring/dimensions` `/api/scoring/deal-config` | 培训部调评分维度/权重 |
