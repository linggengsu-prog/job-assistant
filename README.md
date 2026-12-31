# JOB ASSISTANT｜AI 智能求职管理系统（V2.3 作品集版）

> **在线交互预览（全脱敏沙盒，免部署即开）**：[https://linggengsu-prog.github.io/job-assistant/](https://linggengsu-prog.github.io/job-assistant/)  
> **打破信息差 · 零编造真实性哨兵 · Word 原件原位保真改写 · 人工确认合规闭环**

一个**本地优先（Local-First）**、同时支持**云端全栈脱敏在线 Demo** 的 AI 智能求职工作台。采用 **“Agent 协同为主 + 可选外接 OpenAI 兼容 API / 本地 Ollama”** 双引擎架构，把传统的“海投刷岗位”重构为**“先建优势画像 → 漏斗式排雷与公司背调 → 针对性改写简历并核验真实性 → 人工确认投递与进度跟踪”**的完整决策闭环。

---

## 核心设计亮点

| 维度 | 解决的真实痛点 | 工程实现 |
|---|---|---|
| **1. 打破信息差 4-Tab 情报档案** | 招聘平台只给标题与薪资区间，难以判断公司真实情况与隐形门槛 | 整合「五维匹配雷达 + 入职要求对照矩阵」「公司商业模式/办公环境/红黄绿灯背调（三层信源标注）」「完整 JD 零风控洗噪粘贴」「个人标记备注」 |
| **2. 多简历 / 多画像工作空间隔离** | 换一份简历或换一个求职方向时，历史排雷与评分全部混乱 | **客观底座共享**（`jobs`/`companies`/`company_intels`），**主观决策按 `persona_id` 完全隔离**（专属筛选参数、动态排雷、`JobPersonaState`、顶栏一键切换） |
| **3. 零编造简历定向改写 + Diff 哨兵** | 大模型改简历容易编造经历或虚构增长数字 | 左右分栏**行级 + 字符级高亮 Diff**，内置**真实性核验哨兵**自动拦截原简历中不存在的新增数字/年份；缺失能力统一归入「JD 缺口」供面试口头备战 |
| **4. Word 原件 100% 原位保真改写** | 导出纯文本重排会丢失原始简历的配色、表格、粗体层级与证件照 | 物理存档 `.docx` 原件，自动锁定姓名/照片/联系方式/公司/时间/学历槽位，仅原位替换可编辑文本（保留双段式粗体与嵌入图片）；Windows 本机优先通过 **WPS COM** 原样导出 PDF，Linux 容器平滑走 **Chromium + Noto CJK** |
| **5. 人工确认投递与抗风控体系** | 自动群发打招呼极易触发平台风控或误发不合适话术 | **3 道硬闸门**：只读环境风险锁拦截（`423`）、防重复投递幂等拦截（`409`）、15 秒发送冷却；先生成定制附件与破冰话术进「待确认队列」，人工点确认再发送 |
| **6. 本地真跑 × 云端脱敏 Demo 双模式** | 作品集展示无法携带真实隐私数据与本机 CLI 工具 | 同一套代码通过 `DEMO_MODE` 环境变量一键切换：本地连接真实数据与 BOSS；云端启动自动灌入全脱敏演示库，开放全交互体验并自动隔离危险写操作 |

---

## 系统架构

```mermaid
flowchart LR
    U["求职者 / 面试官"] --> FE["React 19 + TypeScript + Vite 6 + ECharts"]
    FE --> API["FastAPI 单体后端 (/api/*)"]
    API --> DB[("SQLite WAL\n本地 data/ 或 云端 data_demo/")]
    API --> ENGINE["双引擎 AI 层\nAgent 协同 / 可选 API / 本地规则"]
    API --> DOC["简历保真引擎\npython-docx 原位补丁 + WPS/Chromium PDF"]
    API --> DIFF["Diff 与真实性哨兵\n行级/字符级对照 + 新增数字检测"]
    API -. "仅本地 DEMO_MODE=false" .-> BOSS["boss-agent-cli\nCDP 复用 / 冷却 / 只读风险锁"]
    API -. "仅本地" .-> KB["本地知识整理插件\n能力缺口卡片自动同步"]
```

---

## 在线 Demo 模式 vs 本地完整版对照

| 能力 | 云端在线 Demo（`DEMO_MODE=true`） | 本地桌面工作台（`DEMO_MODE=false`） |
|---|---|---|
| 多画像工作空间切换（排雷数与图表实时联动） | ✅（2 套预置画像 / 12 个脱敏岗位） | ✅（无限简历与画像） |
| ECharts 漏斗 / 薪资×匹配象限 / 4-Tab 情报抽屉 | ✅ | ✅ |
| 简历定向改写、左右高亮 Diff、真实性哨兵 | ✅（本地对齐初稿 + 人工编辑重算） | ✅（Agent 精改 / 外接 API / 本地初稿） |
| Word (`.docx`) / PDF (`.pdf`) 真实文件导出与脱敏 | ✅（Chromium + 中文字体） | ✅（`.docx` 原位保真 + WPS 原样转 PDF） |
| 投递进度看板与待确认队列 | ✅（安全模拟发送，不触碰真实平台） | ✅（人工确认后调用 BOSS `greet` 发送） |
| BOSS 直聘真实抓岗 / 扫码登录 / 低频自动扩样 | 🔒 已安全拦截并提示 | ✅（受冷却与风控锁保护） |

---

## 一键部署到云端（作品集在线体验）

本项目已内置多阶段 [Dockerfile](./Dockerfile)（含 Chromium 与 Noto CJK 中文字体）和 [render.yaml](./render.yaml)：

1. 将本仓库推送到 **GitHub 公开仓库**。
2. **Render 一键部署**（推荐）：打开 [Render Dashboard](https://dashboard.render.com/) → `New` → `Blueprint` → 选择该仓库，Render 会自动读取 `render.yaml` 并以 `DEMO_MODE=true` 构建启动。
3. **Zeabur / Railway / 自建 Docker**：
   ```bash
   docker build -t job-assistant-demo .
   docker run -p 8000:8000 -e DEMO_MODE=true job-assistant-demo
   ```
   打开 `http://localhost:8000` 即可体验完整全脱敏沙盒。

> 提示：免费容器在长时间无访问后可能休眠，面试前 1–2 分钟提前访问一次链接完成预热即可秒开。

---

## 本地 Windows 桌面工作台运行与开发

### 方式一：一键桌面启动（推荐）
双击 [scripts/启动工作台.bat](./scripts/启动工作台.bat)（或桌面快捷方式），后台静默启动 `http://127.0.0.1:8000` 单进程服务并以独立应用窗口打开；停止请双击 [scripts/停止工作台.bat](./scripts/停止工作台.bat)。

### 方式二：开发者环境启动（PowerShell 5.1）
```powershell
# 1. 复制环境变量模板（默认 DEMO_MODE=false）
Copy-Item .env.example .env

# 2. 初始化后端虚拟环境并安装依赖
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# 3. 安装前端依赖并启动（Windows PowerShell 5.1 请使用 npm.cmd）
cd ..\frontend
npm.cmd install
npm.cmd run build

# 4. 启动本地工作台（或使用 scripts/start.ps1 进入 5173->8000 开发热更新模式）
cd ..
powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

---

## 两台电脑跨机同步开发 SOP

- **代码与工程演进 → Git 同步**：`.gitignore` 已严格排除 `data/`、`data_demo/`、`data/resume_files/`、`data/tailored_exports/`、`.env`、`backend/.venv/` 和 `frontend/node_modules/`。家里/公司电脑切换只需 `git pull` / `git push`。
- **个人求职数据 → 独立备份迁移**：不要把运行中的 SQLite WAL 数据库放入实时网盘同步。请使用工作台左侧「数据中心」一键备份/导出后安全迁移到另一台电脑；两台电脑各自的 BOSS 登录态请在本地单独扫码，避免异地/多 IP 共用 Cookie 触发风控。

---

## 目录结构

```text
├── backend/
│   ├── app/
│   │   ├── adapters/boss_cli.py        # 进程隔离 BOSS CLI 适配器（CDP/冷却/只读风控锁）
│   │   ├── routers/                    # health/boss/overview/jobs/resumes/resume_versions/deliveries/analyses/companies/agent/data/settings/tasks/profile/auto_collect
│   │   └── services/                   # demo_seed/docx_inplace/resume_diff/resume_exporter/job_discovery/screening/page_parser/ai_engine/pii/auto_collector/daily_recommend/kb_sync
│   ├── requirements.txt
│   └── verify_*.py                     # 后端分阶段验收脚本
├── frontend/src/
│   ├── api/client.ts                   # 统一强类型 API 客户端
│   ├── components/                     # Layout/ResumeDiffView/DeliveryQueuePanel/DecisionCharts/JobCompareModal/CompanyIntelCard/RequirementMatrixCard/ScoreRadarChart
│   └── pages/                          # Dashboard/JobSearch/ResumeCenter/AnalysisCenter/DataCenter/Settings
├── scripts/                            # launch_workbench.py / stop_workbench.py / start.ps1 / verify_v2_*.py / verify_demo_mode.py
├── Dockerfile                          # 多阶段容器构建（含 Chromium + 中文字体）
├── render.yaml                         # Render 一键 Blueprint 部署配置
└── .env.example                        # 环境变量配置模板
```

---

## 自动化验证脚本

```powershell
# V2.2 云端脱敏 Demo 模式全链路验证（独立临时目录，不影响本地真实库）
.\backend\.venv\Scripts\python.exe scripts\verify_demo_mode.py

# V2.1 Word 原件原位保真改写 + WPS PDF + 人工确认投递队列验证（Mock 发送隔离）
.\backend\.venv\Scripts\python.exe scripts\verify_v2_inplace_delivery.py

# V2.0 简历 Diff + 真实性哨兵 + A4 预览导出 + 相近岗位发现验证
.\backend\.venv\Scripts\python.exe scripts\verify_v2_resume_studio.py
```

---

## 合规与隐私声明

- 本项目**绝不**绕过任何平台验证码、风控锁或登录鉴权；遇到风险锁只读提示并交由用户人工处理。
- 本项目**绝不**在未经人工明确确认的情况下自动群发打招呼或投递简历。
- Git 公开仓库与云端 `DEMO_MODE` **不包含任何真实个人简历、手机号、邮箱、Cookie、API Key 或真实求职记录**。

## 相关文档
- [USER_GUIDE.md](./USER_GUIDE.md) — 中文实战使用手册
- [TECHNICAL_PLAN.md](./TECHNICAL_PLAN.md) — 技术调研与架构设计
- [PROJECT_PROMPT.md](./PROJECT_PROMPT.md) — 产品需求与开发总提示词
- [PROJECT_STATUS.md](./PROJECT_STATUS.md) — 迭代进度与验收记录
