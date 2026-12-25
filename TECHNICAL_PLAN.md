# TECHNICAL_PLAN｜AI 智能求职管理系统（V1.0 技术调研与可行性分析）

> **阶段状态**：第一阶段（只读调研，未安装依赖、未写业务代码、未读取登录凭据、未发起 BOSS 实网请求）  
> **基准文档**：[PROJECT_PROMPT.md](./PROJECT_PROMPT.md)  
> **生成时间**：2026-12-20

---

## 一、本地开发环境实测报告

| 检查项 | 实测结果 | 状态 | 备注 |
| :--- | :--- | :---: | :--- |
| 操作系统 | Windows 10 (`10.0.19045.0`) | ✅ | 目标部署平台 |
| Shell | Windows PowerShell `5.1.19041.3803` | ✅ | 脚本需兼容 PS 5.1 语法（无 `&&`/`||`） |
| Node.js | `v26.15.1`（`C:\Users\Administrator\AppData\Local\Programs\nodejs\node.exe`） | ✅ | 满足 Vite / React 开发 |
| npm | `11.21.3`（`npm.cmd` 可用） | ⚠️ | **坑 1**：直接运行 `npm`/`npx` 被执行策略阻断（见下文） |
| Python | `3.12.10`（`pip 25.0.1`，支持 `venv`） | ✅ | 满足 FastAPI / SQLAlchemy |
| 全局 Python 依赖 | `fastapi`、`uvicorn`、`sqlalchemy`、`pydantic`、`boss_agent_cli`、`playwright` 均未安装 | ℹ️ | 第二阶段使用隔离虚拟环境 `backend/.venv` |
| Git | `2.56.1.windows.2` | ✅ | 可用于版本管理 |
| Cargo / Rust | `NOT FOUND` | ℹ️ | 若选 BossKit 需额外安装 Rust 工具链 |
| Ollama | `NOT FOUND` | ℹ️ | 本机未装本地模型；系统保留其配置接口 |
| 端口 `8000` / `5173` | 均为 `FREE` | ✅ | 默认后端 / 前端端口无冲突 |
| `boss.exe` | `C:\Users\Administrator\.local\bin\boss.exe`（`boss-agent-cli v4.1.0`） | ✅ | **已安装就绪** |
| `boss-agent` MCP | `C:\Users\Administrator\.gemini\antigravity\mcp\boss-agent` | ✅ | **已接入 Antigravity**，含 88 个工具 schema（`schema_version=2.0`，39 个 CLI 命令） |
| `~/.boss-agent` 目录 | `C:\Users\Administrator\.boss-agent`（存在 `auth` 目录） | ✅ | 仅确认目录存在，未读取任何凭据内容 |
| BOSS 实网连通性 | **未验证**（按第一阶段只读边界未执行实时探测） | ⏸️ | 第三阶段经用户确认后执行 |

### 提前捕获的两个 Windows 实测坑
1. **PowerShell 执行策略阻断 `npm.ps1` / `npx.ps1`**：直接执行 `npm` 会报 `PSSecurityException`。后续所有文档、脚本与命令统一使用 **`npm.cmd` / `npx.cmd`**（无需修改系统全局执行策略）。
2. **`boss.exe` 中文编码要求**：在 Windows 中文区域环境下调用 `boss.exe` 时，必须注入环境变量 **`PYTHONUTF8=1`**，避免中文输出或 JSON 解析乱码。

### `boss --json platforms` 实测能力快照
- 默认平台：`zhipin`（BOSS 直聘），`candidate: true`，`recruiter: true`，`status: available`。
- 已注册只读能力：`search`、`detail`、`show`、`history`、`interviews`、`recommend`、`me`、`status`。
- 已注册写入能力：`greet`、`apply`（V1.0 禁止自动调用，留作 V3.0 人工确认流程）。
- 已注册本地能力：`shortlist`、`stats`、`config`、`schema`。

---

## 二、开源项目深度对比与选型结论

| 对比维度 | `can4hou6joeng4/boss-agent-cli` | `LIghtJUNction/BossKit` |
| :--- | :--- | :--- |
| **开源协议** | MIT | MIT |
| **社区热度与维护** | 2.4k+ stars，持续活跃更新，当前已发布 `v4.1.0` | Rust 2024 edition，源码 `0.8.1`（最新 Release tag `v0.7.0`） |
| **实现语言** | Python（`≥3.11`） | Rust |
| **本机就绪度** | **✅ 已安装 `boss.exe v4.1.0` 且已接好 88 个 MCP 工具** | ❌ 本机无 Cargo/Rust，需从零安装编译 |
| **核心能力覆盖** | 搜索、`--welfare` AND 逻辑筛选、`--active` 活跃度过滤、详情、推荐、收藏同步、短名单、简历、AI 辅助、聊天、面试、统计、可恢复采集 | 搜索、详情、本地缓存、确定性筛选、受限单次交互 |
| **输出契约** | 统一 Schema 驱动 JSON 信封 `{ok, schema_version, command, data, pagination, error, hints}` | CLI / MCP 结构化输出 |
| **登录与安全** | 本地 Fernet 加密机器绑定存储；支持 Cookie / CDP / 浏览器降级；**自带 `--delay` 频控与风控熔断停止开关** | 仅支持 Cookie 登录（无浏览器自动降级） |
| **MCP 支持** | 原生 `boss-mcp`，当前 Antigravity 已完整接入 | 支持 MCP（只读与受限单次动作） |
| **平台扩展性** | 原生多平台适配器注册表（`--platform`） | 仅专注 BOSS 直聘 |

### 选型结论（推荐）
**直接选用本机已安装的 `boss-agent-cli v4.1.0`，不安装 `BossKit` 或 Rust 工具链。**

理由：
1. 零额外系统级安装成本，协议友好（MIT），社区成熟度显著更高；
2. 内置统一 JSON 信封、`--welfare` 福利过滤、`--delay` 请求间隔和风控熔断机制，高度契合本项目安全红线；
3. 原生支持多平台适配器架构，方便未来扩展其他招聘平台。

---

## 三、核心架构与单一数据源（SSOT）设计

### 为什么不让 FastAPI 直接“共享” Antigravity 的 MCP 连接？
Antigravity 的 MCP 会话由 IDE 宿主托管，Web 后端（FastAPI）不能直接复用该内存通道。因此采用最稳健、进程隔离的桥接方案：
- **Antigravity Agent 侧**：继续直接使用已接入的 `boss-agent` MCP（88 个工具），零改造成本；
- **FastAPI 后端侧**：实现 **`BossCliAdapter`**，以异步子进程方式调用 `boss.exe --json ...`（固定注入 `PYTHONUTF8=1`、严格超时、全局串行锁和 `--delay` 随机间隔），直接解析统一 JSON 信封。

### 单一数据源（SSOT）边界
| 数据域 | 唯一权威存储位置 | 职责 |
| :--- | :--- | :--- |
| BOSS 账号登录态 / 加密会话 | `C:\Users\Administrator\.boss-agent\auth` | 由 `boss-agent-cli` 自行管理与加密；FastAPI 与前端**绝不直接读取、解密或回传 Cookie/Token** |
| 岗位、企业、分析报告与缓存、收藏/忽略/待分析、任务轨迹、求职档案、系统设置 | `data/job_assistant.db`（SQLite **WAL 模式**） | 系统业务数据的唯一权威库；支持一键备份与恢复 |

> 说明：如用户使用 Antigravity 中的 `boss-agent` MCP 抓取数据，由 Agent 通过 FastAPI 提供的 `/api/agent/ingest` 接口统一写入 `data/job_assistant.db`，杜绝双库状态撕裂。

### 总体架构图

```mermaid
flowchart LR
    User["用户"] --> Web["React + Vite Web 工作台<br/>(端口 5173)"]
    User --> Agent["Antigravity Agent<br/>(默认大脑 / 零外部 API)"]
    Agent -->|"MCP 工具调用"| BossMCP["boss-agent MCP"]
    Agent -->|"HTTP 写入/查询<br/>/api/agent/*"| API["FastAPI 后端<br/>(端口 8000)"]
    Web -->|"REST + SSE 流式进度"| API
    API -->|"异步子进程调用<br/>PYTHONUTF8=1 + --delay"| BossCLI["boss.exe v4.1.0<br/>(BossCliAdapter)"]
    BossMCP --> Auth["~/.boss-agent<br/>(加密登录态 SSOT)"]
    BossCLI --> Auth
    API --> DB[("SQLite WAL<br/>data/job_assistant.db")]
    API -.->|"可选增强<br/>(设置页开启)"| ExtAI["OpenAI 兼容 API / Ollama<br/>(含 PII 脱敏开关)"]
```

---

## 四、双引擎 AI 协同方案（无外接 API 也能完整跑通）

### 引擎 1（默认 · Agent 协同模式，零外部 API 费）
1. 用户在 Antigravity 对话中下达自然语言任务（例如：“帮我搜深圳 8K-12K 项目运营岗，排除纯销售，分析前 20 个并写入工作台”）。
2. Agent 调用 `boss-agent` MCP 获取真实职位列表与详情，按 [PROJECT_PROMPT.md](./PROJECT_PROMPT.md) 中的百分制规则生成严格 JSON 分析报告。
3. Agent 调用本地 `POST /api/agent/ingest`（批量写入岗位 + 分析报告 + 任务日志）。
4. 用户在 Web 工作台（`http://localhost:5173`）实时查看卡片/表格筛选结果、5 维评分图、缺失项与面试核实清单，进行收藏、忽略或勾选“加入待分析队列”。
5. 对于 Web 端新搜索入库但尚未分析的岗位，工作台提供 **“一键复制 Agent 分析指令”** 按钮，粘贴回 Antigravity 即可由 Agent 接力分析并回写。

### 引擎 2（可选 · 预留外接 API / Ollama 配置接口）
系统设置页与后端 `app_settings` 表预留以下配置项（默认关闭，不填写完全不影响 V1.0 核心使用）：
- `ai_mode`: `"agent"`（默认）| `"openai_compatible"` | `"ollama"`
- `api_base_url`: OpenAI 兼容地址（如 DeepSeek、通义、中转或 `http://localhost:11434/v1`）
- `api_key`: 仅存本地数据库或环境变量 `.env`（**接口回读永远脱敏返回 `has_api_key: true` 和掩码，绝不暴露明文**）
- `fast_model`: 轻量模型（用于意图提取、初筛、摘要）
- `strong_model`: 强推理模型（用于深度 5 维匹配与后续 V2 简历优化）
- `pii_redaction_enabled`: 默认 `true`（外发前本地占位符脱敏，回包本地回填）

---

## 五、V1.0 数据库表设计（SQLite WAL）与核心 API 契约

### SQLite 连接配置
启动时强制执行：
```sql
PRAGMA journal_mode = WAL;
PRAGMA busy_timeout = 5000;
PRAGMA foreign_keys = ON;
```

### 核心表结构（V1.0）
1. `user_profile`：个人求职档案（预置第 6 节初始数据）、`profile_version`（递增整数，改动后自动使旧分析缓存判定为可重算）。
2. `app_settings`：系统设置与可选外接 AI 配置（`ai_mode`、`api_base_url`、`api_key_encrypted_or_ref`、`fast_model`、`strong_model`、`pii_redaction_enabled`、`crawl_max_per_run` 默认 `20`、`crawl_delay_min_sec`、`crawl_delay_max_sec`）。
3. `companies`：公司基础信息（名称、规模、行业、融资阶段、来源标注 `official_boss`）。
4. `jobs`：
   - 唯一去重键：`platform` + `encrypt_job_id`（优先）或 `security_id`；
   - 核心字段：`title`、`company_id`、`city`、`district`、`salary_raw`、`salary_min`、`salary_max`、`education`、`experience`、`welfare_tags`（JSON）、`jd_text`、`hr_active_status`、`source_url`、`published_at`（允许空）、`content_hash`（SHA-256 of 标题+薪资+JD+福利）、`raw_json`、`first_seen_at`、`last_seen_at`。
5. `job_analyses`：
   - 缓存唯一键：`(job_id, content_hash, profile_version, persona_id, persona_version)`（支持多份简历画像独立评估与缓存）；
   - 5 维评分字段：`salary_score`、`growth_score`、`match_score`、`stability_score`、`wlb_score`（均允许 `NULL` 表示“未知”）；
   - 计算字段：`total_score`（仅基于已知维度折算为 100 分制）、`completeness_pct`（已知权重占比）、`recommend_level`（强烈推荐 / 建议了解 / 谨慎评估 / 暂不推荐）、`strengths_json`、`weaknesses_json`、`risks_json`、`interview_questions_json`、`unknown_fields_json`、`source_engine`（`agent` | `api` | `ollama`）、`created_at`。
6. `job_actions`：`job_id`、`status`（`none` | `favorite` | `ignored` | `pending_analysis`）、`note`、`updated_at`。
7. `search_tasks` & `task_events`：记录每次搜索/分析任务的真实状态（`pending` | `running` | `paused` | `cancelled` | `completed` | `failed`）、已处理数/总数、错误码（如 `AUTH_REQUIRED` / `RISK_CONTROL`）与 SSE 实时事件流。
8. **第四阶段新增**：`resumes`（多简历原文本地存储与哈希）、`capability_personas`（基于简历真实经历提炼的优势能力画像、可迁移岗位族、推荐搜索词与排雷红线）、`company_intels`（漏斗式分信源公司背调：`official_boss` / 带 URL 的 `public_web` / `unknown_items` / `hr_verify_questions`）。

### 核心 API 契约（REST + SSE）
| 方法 | 路径 | 用途 |
| :--- | :--- | :--- |
| `GET` | `/api/health` | 健康检查（含 DB WAL 状态与版本） |
| `GET` | `/api/boss/status` | 检查 `boss.exe` 可用性与登录状态（不暴露凭据） |
| `POST` | `/api/jobs/search` | 创建真实 BOSS 搜索任务（异步执行 + 限流），返回 `task_id` |
| `GET` | `/api/jobs` | 多条件筛选、排序、分页查询岗位列表（含最新评分与状态） |
| `GET` | `/api/jobs/{job_id}` | 岗位完整详情 + 企业信息 + 历史分析 |
| `POST` | `/api/jobs/{job_id}/action` | 更新收藏 / 忽略 / 加入待分析队列 / 备注 |
| `POST` | `/api/jobs/{job_id}/detail` | 按需触发单条 `boss detail` 拉取并刷新 `content_hash` |
| `POST` | `/api/analyses/trigger` | 发起分析任务（Agent 模式下生成待办与指令；API 模式下直接执行） |
| `POST` | `/api/agent/ingest` | 供 Antigravity Agent 批量写入真实岗位、企业与严格校验的 JSON 分析报告 |
| `GET` | `/api/agent/pending` | 供 Agent 拉取用户标记为“待分析”的岗位队列 |
| `GET` | `/api/tasks` & `/api/tasks/{id}/stream` | 任务列表 & SSE 实时步骤流 |
| `POST` | `/api/tasks/{id}/control` | 真实暂停 / 取消长任务（终止后续调用，保留已落库数据） |
| `GET` / `PUT` | `/api/profile` | 读写个人求职档案 |
| `GET` / `PUT` | `/api/settings` | 读写系统设置与可选外接 AI 配置（API Key 仅写不回显明文） |
| `GET` | `/api/export?format=json\|csv` | 导出求职数据 |
| `POST` | `/api/backup` / `POST /api/backup/restore` | SQLite 在线备份与恢复（使用 `sqlite3` backup API） |

---

## 六、项目目录结构规划

```text
c:\ai智能求职系统\
├── PROJECT_PROMPT.md          # 开发总提示词（唯一基准）
├── TECHNICAL_PLAN.md          # 本文档（技术方案）
├── PROJECT_STATUS.md          # 阶段进度与实测记录
├── README.md                  # 后续阶段补充：项目说明与快速开始
├── USER_GUIDE.md              # 第五阶段交付：使用与排障手册
├── .env.example               # 环境变量模板（无真实密钥）
├── .gitignore                 # 忽略 .env、data/*.db*、.venv、node_modules
├── data/                      # 运行期本地数据（不入 Git）
│   ├── job_assistant.db       # SQLite WAL 主库
│   └── backups/               # 在线备份目录
├── scripts/
│   ├── start.ps1              # Windows 一键启动脚本（兼容 PS 5.1，使用 npm.cmd）
│   └── backup.ps1             # 手动备份脚本
├── backend/
│   ├── .venv/                 # Python 3.12 独立虚拟环境
│   ├── requirements.txt
│   └── app/
│       ├── main.py            # FastAPI 入口与路由装配
│       ├── config.py          # 路径与环境变量配置
│       ├── db.py              # SQLite WAL 引擎与会话管理
│       ├── models.py          # SQLAlchemy ORM 模型
│       ├── schemas.py         # Pydantic 请求/响应/分析 JSON Schema
│       ├── adapters/
│       │   └── boss_cli.py    # BossCliAdapter（子进程调用 + 串行锁 + 频控）
│       ├── services/
│       │   ├── scoring.py     # 5 维评分折算、未知项处理与完整度计算
│       │   ├── ai_engine.py   # 双引擎抽象（Agent 协同 / OpenAI 兼容 / Ollama + PII 脱敏）
│       │   ├── tasks.py       # 任务队列、取消/暂停控制、SSE 事件广播
│       │   └── backup.py      # SQLite 在线备份/恢复/导出
│       └── routers/           # health / boss / jobs / analyses / agent / tasks / settings / data
└── frontend/
    ├── package.json
    ├── vite.config.ts         # 代理 /api → http://127.0.0.1:8000
    └── src/
        ├── App.tsx            # V1.0 真实导航（无空菜单/占位页）
        ├── api/               # 类型化 API 与 SSE 客户端
        ├── components/        # 岗位卡片/表格、评分图（ECharts）、详情抽屉、任务轨迹
        └── pages/
            ├── Dashboard.tsx      # 首页：任务与协同中心
            ├── JobSearch.tsx      # 智能岗位搜索与筛选
            ├── AnalysisCenter.tsx # AI 岗位分析中心
            ├── DataCenter.tsx     # 本地数据导出与备份恢复
            └── Settings.tsx       # 求职档案、频控与可选外接 AI 配置
```

> **V1.0 收口承诺**：左侧导航仅展示上述 5 个真实可用页面（`协同中心` / `岗位搜索` / `AI 分析` / `数据中心` / `系统设置`），**不提前放置** V2.0 的“我的简历”或 V3.0 的“投递管理”空菜单。

---

## 七、风险评估、防风控策略与降级方案

| 风险项 | 触发场景 | 防护 / 降级方案 |
| :--- | :--- | :--- |
| 登录态过期或未登录 | `boss.exe` 返回 `AUTH_REQUIRED` | 立即终止任务，前端显著提示用户在本地终端运行 `boss login`（或扫码登录），**不尝试绕过** |
| 滑块 / 验证码 / 平台风控 | `boss.exe` 返回风控或限流错误 | 立即触发熔断停止后续请求，保留已落库数据，记录错误原因并提示等待冷却 |
| 批量抓取频率过高 | 搜索后连续拉取大量详情 | 默认单次上限 **20 条** + `--delay` 随机间隔 + 全局串行锁 + 本地快照缓存；支持用户暂停/取消 |
| JD 信息缺失 | 未写明双休、出差频率、晋升路径 | 对应维度标为“未知”，**不强扣 0 分**；按已知权重折算总分，额外展示 `信息完整度（%）` 与 `面试重点核实清单` |
| 企业工商/口碑背调无免费合规 API | 用户想看诉讼风险、注册资本、脉脉评价 | V1.0 仅展示 BOSS 公开页企业信息并标注来源 `official_boss`，**严禁模型凭记忆编造** |
| Windows `npm` / 编码报错 | 直接调用 `npm` 或 `boss.exe` | 统一使用 `npm.cmd` / `npx.cmd`，调用 `boss.exe` 强制注入 `PYTHONUTF8=1` |
| SQLite 异步并发写锁 | 任务写入与前端筛选并发 | 开启 WAL 模式 + `busy_timeout=5000` + 单写事务短连接 |

---

## 八、V1.0 分阶段实施与验证计划

| 阶段 | 核心交付 | 可复现验证证据 |
| :--- | :--- | :--- |
| **第二阶段**：基础框架与数据层 | `backend/.venv` + FastAPI + SQLite WAL + React/Vite 骨架 + 5 个真实导航框架 + `/api/health` | `GET /api/health` 返回 `wal` 模式；`npm.cmd run build` 通过；浏览器访问 `http://localhost:5173` 无控制台报错 |
| **第三阶段**：BOSS 连接与岗位搜索 | `BossCliAdapter` + 搜索/详情/收藏/忽略/待分析队列 + 频控与暂停/取消 + SSE 任务轨迹 | 经用户确认登录态后，实测抓取真实深圳岗位入库、去重验证、暂停/取消实测截图或日志 |
| **第四阶段**：AI 分析与双引擎闭环 | 5 维评分引擎 + `agent/ingest` 接口 + 一键复制 Agent 指令 + 可选外接 API/Ollama 设置页（含 PII 脱敏） | 实测用当前 Agent 对真实入库岗位完成 5 维打分写入并在前端 ECharts 正常渲染，缓存命中测试通过 |
| **第五阶段**：全面实测与交付手册 | 全链路回归、JSON/CSV 导出、SQLite 在线备份与恢复实测、`USER_GUIDE.md` | 备份 → 删除测试记录 → 恢复后记录一致；全部 API 与 UI 关键流程实测通过 |

---

## 九、需要你确认的第一阶段决策清单

进入第二阶段编码前，请你确认以下 3 项：

1. **核心技术栈与 BOSS 选型**：是否批准采用 **`boss-agent-cli v4.1.0` + `BossCliAdapter` + SQLite WAL + 双引擎 AI 架构（不安装 BossKit / Rust）**？（推荐：是）
2. **V1.0 范围与目录结构**：是否批准按本文档的 **5 个 V1.0 真实页面（无空菜单）** 及目录结构进入第二阶段（基础框架搭建）？（推荐：是）
3. **第三阶段实网联调配合**：第二阶段纯本地搭建不碰你的 BOSS 账号；到第三阶段联调真实岗位数据时，你是否方便在需要时配合确认一下当前 `boss` 登录态（必要时手动执行 `boss login` 或扫码）？
