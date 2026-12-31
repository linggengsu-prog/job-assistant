import {
  ApiError,
  type AnalysisRecord,
  type AutoCollectRiskAssessment,
  type AutoCollectState,
  type AutoCollectUpdatePayload,
  type BackupFile,
  type BatchIngestResult,
  type BossListParsedItem,
  type BossRiskLockState,
  type BossSearchPayload,
  type BossStatusData,
  type CompanyIntelData,
  type DailyRecommendJob,
  type DailyRecommendState,
  type DeliveryListData,
  type DeliveryRecordItem,
  type DeliveryStatus,
  type HealthData,
  type JobActionStatus,
  type JobDetailData,
  type JobItem,
  type KbSyncResult,
  type OverviewData,
  type ParsedBossPage,
  type PersonaItem,
  type PersonaSettingsPayload,
  type ProfileData,
  type QuadrantPoint,
  type RecalibrateRunResult,
  type RequirementMatchItem,
  type ResumeDiffData,
  type ResumeDiffRow,
  type ResumeDiffSegment,
  type ResumeItem,
  type ResumeVersionDetail,
  type ResumeVersionItem,
  type ResumeVersionStatus,
  type SettingsData,
  type SettingsUpdatePayload,
  type SimilarJobsDiscoveryData,
  type TailorResumeResult,
  type TaskDetailData,
  type TaskItem,
  type TriggerAnalysisResult,
  type TruthfulnessAudit,
  type WorkspaceHealth,
} from './client'

const DEMO_RESUME_TEXT = `林明远
方案策划工程师（智能硬件）｜产品资料体系 · 推广数据复盘 · AI 工作流落地
138-0000-2026 | lin.demo@example.com | 现居深圳 · 可接受短期出差

【核心优势】
- 从 0 到 1 搭建资料体系：5 个月主笔公司级销售推广手册，覆盖 5 类产品线，统一销售端讲解口径。
- 技术与业务之间的转译层：掌握主力产品操作、维保要点与常见故障判定，可独立完成客户演示与排障答疑。
- 数据闭环与 AI 应用落地：将推广计划回收率由 10% 提升至 95%；自主搭建内部知识库与话术工作台并投用。

【工作经历】
深圳明辰智能设备有限公司 ｜方案策划工程师（方案推广部 · 全职） 2025.06 – 至今
- 销售推广手册（0→1）：按「参数—场景—卖点」结构重构产品介绍逻辑，主笔 5 类产品参数解读与竞品对比。
- 推广数据复盘闭环：建立月度推广计划上报模板，统一字段与节点，回收率由 10% 提升至 95%，输出月度报告 6 份。
- 设备台账管理：负责 30 台（套）演示样机出入库登记与台账核对，做到账实一致、全流程可追溯。
- 客户方案与现场支撑：输出产品配置与宣讲方案，赴客户现场演示并参与行业展会 4 场。

【AI 应用实践】
内部产品知识库与标准话术工作台 ｜主责 · 自主发起 · 已内部投用
- 业务痛点：产品资料分散在多份文档中，新人上手依赖口头传授，客户答疑响应慢、口径易偏差。
- 落地方案：利用 AI Agent 工作流将全系规格参数、应用场景与维保要点结构化归档，固化标准话术并支持按场景检索。
- 落地成果：部门内部正式投用，销售讲解口径实现统一，新人可自主查阅，手册与客户方案共用单一信源。

【技能与工具】
- 产品与市场：推广手册编写、技术参数转译、卖点提炼、竞品对比、方案宣讲、展会执行
- 数据与工具：推广数据复盘、模板设计、Excel、PPT、Word、AI Agent 辅助工作流

【教育背景】
华南示范学院 ｜网络与新媒体（本科） 2021.09 – 2025.06
荣誉：创新创业大赛省级二等奖 ｜ 全国大学生广告艺术大赛入围奖 · 证书：CET-4`

const DEMO_TAILORED_TEXT = `林明远
意向岗位：AI 大模型解决方案售前工程师 ｜ AI Agent 知识库落地 · B 端方案转译 · 数据闭环
138-0000-2026 | lin.demo@example.com | 现居深圳 · 可接受短期出差

【核心优势】
- AI Agent 知识库实战：自主搭建内部产品知识库与标准话术工作台并投用，统一销售端讲解口径并支撑自助检索。
- 技术与客户之间的转译层：5 个月从 0 到 1 主笔公司级销售推广手册，覆盖 5 类产品线，可独立完成客户演示与排障答疑。
- 数据闭环与推进能力：将推广计划回收率由 10% 提升至 95%，输出月度分析报告 6 份支撑业务决策。

【AI 应用实践】
内部产品知识库与标准话术工作台 ｜主责 · 自主发起 · 已内部投用
- 业务痛点：产品资料分散在多份文档中，新人上手依赖口头传授，客户答疑响应慢、口径易偏差。
- 落地方案：利用 AI Agent 工作流将全系规格参数、应用场景与维保要点结构化归档，固化标准话术并支持按场景检索。
- 落地成果：部门内部正式投用，销售讲解口径实现统一，新人可自主查阅，手册与客户方案共用单一信源。

【工作经历】
深圳明辰智能设备有限公司 ｜方案策划工程师（方案推广部 · 全职） 2025.06 – 至今
- 客户方案与现场宣讲：输出产品配置与宣讲方案，赴客户现场演示并参与行业展会 4 场。
- 销售推广手册（0→1）：按「参数—场景—卖点」结构重构产品介绍逻辑，主笔 5 类产品参数解读与竞品对比。
- 推广数据复盘闭环：建立月度推广计划上报模板，统一字段与节点，回收率由 10% 提升至 95%，输出月度报告 6 份。
- 设备台账管理：负责 30 台（套）演示样机出入库登记与台账核对，做到账实一致、全流程可追溯。

【技能与工具】
- 产品与市场：推广手册编写、技术参数转译、卖点提炼、竞品对比、方案宣讲、展会执行
- 数据与工具：推广数据复盘、模板设计、Excel、PPT、Word、AI Agent 辅助工作流

【教育背景】
华南示范学院 ｜网络与新媒体（本科） 2021.09 – 2025.06
荣誉：创新创业大赛省级二等奖 ｜ 全国大学生广告艺术大赛入围奖 · 证书：CET-4`

const EMPTY_RISK_LOCK: BossRiskLockState = {
  risk_locked: false,
  locked_at: null,
  reason: null,
  platform_code: null,
  unlock_command: 'boss clean --risk-lock',
}

interface DemoJobSpec {
  id: number
  title: string
  company: string
  industry: string
  scale: string
  stage: string
  district: string
  salary_raw: string
  smin: number
  smax: number
  edu: string
  exp: string
  welfare: string[]
  hr_active: string
  verdict: 'green' | 'yellow' | 'red'
  scores: [number, number, number, number, number] | null
  total: number
  level: string
  screen_p1: 'qualified' | 'filtered'
  screen_p2: 'qualified' | 'filtered'
  reasons_p1: string[]
  reasons_p2: string[]
  fav_p1: boolean
  jd: string
  business_model: string
  work_env: string
  icebreaker: string
  matrix: RequirementMatchItem[]
}

interface StoredPersonaState {
  screen_status: 'qualified' | 'filtered' | 'manual_rescued'
  filter_reasons: string[]
  action_status: JobActionStatus
  action_note: string
}

interface StoredJob {
  id: number
  platform: string
  encrypt_job_id: string
  security_id: string
  title: string
  company_id: number
  city: string
  district: string
  salary_raw: string
  salary_min: number | null
  salary_max: number | null
  education: string
  experience: string
  welfare_tags: string[]
  jd_text: string
  hr_name: string
  hr_title: string
  hr_active_status: string
  source_url: string
  published_at: string | null
  last_seen_at: string
  content_hash: string
  states: Record<number, StoredPersonaState>
  analyses: Record<number, AnalysisRecord>
}

interface StoredResumeVersion {
  id: number
  base_resume_id: number
  persona_id: number | null
  job_id: number | null
  version_name: string
  target_role: string
  target_company: string
  tailored_text: string
  change_highlights: Array<{
    section: string
    before_hint: string
    after_hint: string
    reason: string
  }>
  matched_keywords: string[]
  unmatched_gaps: string[]
  truthfulness_checklist: string[]
  preserve_original_layout: boolean
  status: ResumeVersionStatus
  source_engine: 'agent' | 'openai_compatible' | 'ollama' | 'local_rule' | 'manual'
  note: string
  created_at: string
  updated_at: string
}

interface StoredDelivery {
  id: number
  job_id: number
  persona_id: number | null
  resume_version_id: number | null
  status: DeliveryStatus
  greeting_message: string
  sent_at: string | null
  note: string
  created_at: string
  updated_at: string
}

const DEMO_JOBS_SPEC: DemoJobSpec[] = [
  {
    id: 1,
    title: 'AI 大模型解决方案售前工程师',
    company: '星云智能科技',
    industry: '人工智能',
    scale: '100-499人',
    stage: 'B轮',
    district: '南山区',
    salary_raw: '15-24K',
    smin: 15000,
    smax: 24000,
    edu: '本科',
    exp: '1年以内',
    welfare: ['双休', '五险一金', '补充医疗', '定期体检'],
    hr_active: '刚刚活跃',
    verdict: 'green',
    scores: [22.0, 23.0, 18.0, 13.0, 13.0],
    total: 89.0,
    level: '强烈推荐',
    screen_p1: 'qualified',
    screen_p2: 'qualified',
    reasons_p1: [],
    reasons_p2: [],
    fav_p1: true,
    jd: '岗位职责：\n1. 面向 B 端行业客户梳理 AI 大模型及知识库场景需求，输出解决方案 PPT 与演示 Demo；\n2. 配合销售团队完成客户交流、价值讲解、POC 方案协调及标书资料沉淀；\n3. 将一线技术能力转译为业务语言，建立标准化行业话术与案例库。\n任职要求：\n1. 本科及以上学历，对大模型 / Agent / 企业知识库有真实搭建或使用经验；\n2. 具备良好的方案写作、结构化表达与跨部门推进能力；\n3. 有智能硬件、SaaS 或 B 端项目方案策划经验者优先。',
    business_model: '企业级大模型知识库与智能客服 SaaS 订阅 + 私有化交付，主要服务制造、政务与连锁零售客户。',
    work_env: '南山科技园甲级写字楼，早 9:30 晚 6:30 双休（季度版本发布前偶有加班）。',
    icebreaker: '您好！看到星云智能在招 AI 大模型解决方案售前，我曾从 0 到 1 搭建过内部 AI Agent 知识库与话术工作台，也主笔过 5 类产品的客户方案手册，方便发您一份针对性简历深入沟通吗？',
    matrix: [
      { requirement: 'AI 大模型 / Agent / 知识库实践', status: 'met', my_evidence: '自主发起并投用内部 AI Agent 知识库与话术工作台', advice: '重点展示文档清洗结构化与检索效果' },
      { requirement: 'B 端方案编写与表达转译', status: 'met', my_evidence: '5 个月主笔 5 类产品推广手册与 4 场展会宣讲', advice: '突出从参数到场景卖点的转译逻辑' },
      { requirement: '大模型底层微调或 GPU 部署', status: 'gap', my_evidence: '偏应用落地与业务侧，无底层模型研发经历', advice: '切勿写入简历，面试强调业务型售前价值' },
    ],
  },
  {
    id: 2,
    title: 'AI 产品运营（智能体方向）',
    company: '深澜数智',
    industry: '企业服务',
    scale: '100-499人',
    stage: 'A轮',
    district: '南山区',
    salary_raw: '14-20K',
    smin: 14000,
    smax: 20000,
    edu: '本科',
    exp: '经验不限',
    welfare: ['双休', '五险一金', '下午茶', '年终奖'],
    hr_active: '今日活跃',
    verdict: 'green',
    scores: [20.0, 22.0, 18.0, 12.0, 13.0],
    total: 85.0,
    level: '强烈推荐',
    screen_p1: 'qualified',
    screen_p2: 'qualified',
    reasons_p1: [],
    reasons_p2: [],
    fav_p1: true,
    jd: '岗位职责：\n1. 负责企业智能体平台的行业模板库建设、提示词优化与客户上手指南编写；\n2. 建立使用数据周报与月报复盘机制，推动客户留存与活跃度提升；\n3. 收集客户反馈，协同产品与研发迭代功能。\n任职要求：\n1. 本科及以上学历，熟悉 AI Agent 工作流，有知识库搭建经验优先；\n2. 数据敏感度高，具备文档沉淀与跨团队推动闭环能力。',
    business_model: '低代码 AI 工作流平台按席位订阅，核心客群为跨境电商与中大型运营团队。',
    work_env: '扁平化产研团队，双休不打卡，鼓励使用 AI 工具提效。',
    icebreaker: '您好！我刚看到深澜数智的智能体产品运营岗，我既有内部知识库工作台搭建经验，也有把推广上报回收率从 10% 拉到 95% 的数据闭环案例，期待沟通。',
    matrix: [
      { requirement: 'AI 智能体模板与文档沉淀', status: 'met', my_evidence: '独立搭建知识库与标准话术体系', advice: '可附一页流程架构图' },
      { requirement: '运营数据周月报复盘', status: 'met', my_evidence: '输出月度分析报告 6 份，回收率 10%→95%', advice: '用 STAR 结构讲述指标提升路径' },
    ],
  },
  {
    id: 3,
    title: 'B 端销售赋能与产品市场专员（PMM）',
    company: '启航云软件',
    industry: '计算机软件',
    scale: '500-999人',
    stage: 'C轮',
    district: '福田区',
    salary_raw: '13-18K·14薪',
    smin: 13000,
    smax: 18000,
    edu: '本科',
    exp: '1-3年',
    welfare: ['双休', '五险一金', '带薪年假', '交通补助'],
    hr_active: '3日内活跃',
    verdict: 'green',
    scores: [20.0, 20.0, 17.0, 14.0, 12.0],
    total: 83.0,
    level: '强烈推荐',
    screen_p1: 'qualified',
    screen_p2: 'qualified',
    reasons_p1: [],
    reasons_p2: [],
    fav_p1: false,
    jd: '负责 B 端 SaaS 产品销售手册、竞品对比卡片、宣讲 PPT 与客户案例沉淀；配合区域销售做产品培训与展会物料统筹。',
    business_model: '跨境 ERP 与财税 SaaS，现金流稳健，续费率较高。',
    work_env: '福田核心商圈，规范管理，五险一金全额缴纳，双休。',
    icebreaker: '您好！我做过 5 类产品线从 0 到 1 的销售推广手册和竞品对比，统一过团队讲解口径，与贵司销售赋能/PMM 方向非常贴合。',
    matrix: [
      { requirement: '销售手册与竞品对比编写', status: 'met', my_evidence: '主笔公司级销售手册，覆盖 5 类产品', advice: '准备好脱敏样例目录' },
      { requirement: 'SaaS 行业经验', status: 'partial', my_evidence: '目前在智能硬件领域，但方法论高度通用', advice: '强调已自学并能快速上手 B 端软件' },
    ],
  },
  {
    id: 4,
    title: '项目运营专员（政企数字化）',
    company: '蓝图智慧互联',
    industry: '物联网',
    scale: '100-499人',
    stage: 'B轮',
    district: '宝安区',
    salary_raw: '12-16K',
    smin: 12000,
    smax: 16000,
    edu: '本科',
    exp: '1年以内',
    welfare: ['五险一金', '双休', '餐补'],
    hr_active: '本周活跃',
    verdict: 'yellow',
    scores: [17.0, 18.0, 17.0, 11.0, 12.0],
    total: 75.0,
    level: '重点了解',
    screen_p1: 'qualified',
    screen_p2: 'qualified',
    reasons_p1: [],
    reasons_p2: [],
    fav_p1: false,
    jd: '跟踪政企数字化交付项目节点与台账，协调现场演示、客户验收和月度复盘报告。',
    business_model: '智慧园区与应急指挥物联网集成，按项目里程碑回款。',
    work_env: '待面试核实项目高峰期出差频率与加班补贴。',
    icebreaker: '您好，我有 30 套设备全流程台账管理及 4 场展会现场支撑经验，想了解该岗位目前的交付项目类型。',
    matrix: [
      { requirement: '台账管理与节点跟踪', status: 'met', my_evidence: '管理 30 台（套）样机全流程可追溯台账', advice: '突出跨部门跟进闭环能力' },
    ],
  },
  {
    id: 5,
    title: '解决方案策划专员',
    company: '极光智造装备',
    industry: '智能制造',
    scale: '500-999人',
    stage: '已上市',
    district: '龙华区',
    salary_raw: '12-17K',
    smin: 12000,
    smax: 17000,
    edu: '本科',
    exp: '经验不限',
    welfare: ['五险一金', '双休', '年终奖', '定期体检'],
    hr_active: '刚刚活跃',
    verdict: 'yellow',
    scores: [18.0, 17.0, 17.0, 13.0, 11.0],
    total: 76.0,
    level: '重点了解',
    screen_p1: 'qualified',
    screen_p2: 'filtered',
    reasons_p1: [],
    reasons_p2: ['偏硬件装备方案，与 B 端 SaaS 画像方向差异较大'],
    fav_p1: false,
    jd: '负责行业解决方案书、产品参数白皮书编写及重点客户交流演示。',
    business_model: '工业自动化设备研发制造，B2B 直销 + 渠道。',
    work_env: '龙华产业园，规范双休，需确认是否包含厂区值班。',
    icebreaker: '您好！我当前正好负责智能硬件方案策划与推广手册体系，想进一步沟通贵司方案团队分工。',
    matrix: [],
  },
  {
    id: 6,
    title: 'B 端内容与增长运营',
    company: '麦穗协同科技',
    industry: '互联网',
    scale: '20-99人',
    stage: '天使轮',
    district: '南山区',
    salary_raw: '11-15K',
    smin: 11000,
    smax: 15000,
    edu: '本科',
    exp: '1年以内',
    welfare: ['双休', '五险一金'],
    hr_active: '今日活跃',
    verdict: 'yellow',
    scores: [16.0, 18.0, 15.0, 9.0, 12.0],
    total: 70.0,
    level: '建议了解',
    screen_p1: 'qualified',
    screen_p2: 'qualified',
    reasons_p1: [],
    reasons_p2: [],
    fav_p1: false,
    jd: '负责公众号/短视频产品案例策划、获客落地页文案与转化数据复盘。',
    business_model: '早期 AI 协作工具，处于快速试错增长期。',
    work_env: '小团队节奏较快，需重点核实业务现金流与社保基数。',
    icebreaker: '您好，我本科网络与新媒体，有产品手册编写和 AI 工具落地经历，期待交流内容增长方向。',
    matrix: [],
  },
  {
    id: 7,
    title: '客户成功经理（助理/初级）',
    company: '锐析数据',
    industry: '大数据',
    scale: '100-499人',
    stage: 'B轮',
    district: '福田区',
    salary_raw: '12-16K',
    smin: 12000,
    smax: 16000,
    edu: '本科',
    exp: '1-3年',
    welfare: ['双休', '五险一金', '定期体检'],
    hr_active: '本周活跃',
    verdict: 'yellow',
    scores: [17.0, 17.0, 15.0, 12.0, 11.0],
    total: 72.0,
    level: '建议了解',
    screen_p1: 'qualified',
    screen_p2: 'qualified',
    reasons_p1: [],
    reasons_p2: [],
    fav_p1: false,
    jd: '负责企业客户培训答疑、新版本功能宣讲及续费健康度跟进。',
    business_model: 'BI 数据分析平台年度订阅。',
    work_env: '福田办公区，需核实是否背负续费销售指标。',
    icebreaker: '您好！我具备现场客户答疑、产品培训手册编写和数据分析基础，想了解贵司 CSM 团队职责边界。',
    matrix: [],
  },
  {
    id: 8,
    title: '企业知识库实施顾问',
    company: '云帆企服',
    industry: '企业服务',
    scale: '100-499人',
    stage: 'A轮',
    district: '南山区',
    salary_raw: '13-18K',
    smin: 13000,
    smax: 18000,
    edu: '本科',
    exp: '经验不限',
    welfare: ['双休', '五险一金', '加班补助'],
    hr_active: '刚刚活跃',
    verdict: 'yellow',
    scores: [19.0, 19.0, 17.0, 11.0, 11.0],
    total: 77.0,
    level: '重点了解',
    screen_p1: 'qualified',
    screen_p2: 'filtered',
    reasons_p1: [],
    reasons_p2: ['偏实施交付型岗位，与当前纯运营画像有偏移'],
    fav_p1: false,
    jd: '帮助客户梳理内部文档体系、搭建 RAG 企业知识库、编写操作规范并组织上线培训。',
    business_model: '企业知识管理软件 + 定制化上线辅导。',
    work_env: '需确认客户现场驻点占比与差旅标准。',
    icebreaker: '您好！我亲手从 0 到 1 搭建过公司内部产品知识库并投入日常使用，非常契合贵司实施顾问方向。',
    matrix: [],
  },
  {
    id: 9,
    title: '高薪商务拓展（纯电销）',
    company: '快赢营销（示例噪音）',
    industry: '广告营销',
    scale: '20-99人',
    stage: '未融资',
    district: '龙岗区',
    salary_raw: '6-10K',
    smin: 6000,
    smax: 10000,
    edu: '大专',
    exp: '经验不限',
    welfare: ['底薪+高提成'],
    hr_active: '刚刚活跃',
    verdict: 'yellow',
    scores: null,
    total: 0,
    level: '',
    screen_p1: 'filtered',
    screen_p2: 'filtered',
    reasons_p1: ['命中红线关键词：电销', '薪资上限低于期望区间（12K）'],
    reasons_p2: ['命中红线关键词：纯销售', '薪资低于期望'],
    fav_p1: false,
    jd: '每日电话拓客 150 通，完成季度签单任务。',
    business_model: '电话推销获客代理。',
    work_env: '单休、高业绩压力（已被排雷引擎自动拦截）。',
    icebreaker: '',
    matrix: [],
  },
  {
    id: 10,
    title: '资深 AI 解决方案架构师（8年+）',
    company: '宏图计算（示例噪音）',
    industry: '云计算',
    scale: '1000-9999人',
    stage: '已上市',
    district: '南山区',
    salary_raw: '35-55K',
    smin: 35000,
    smax: 55000,
    edu: '硕士',
    exp: '5-10年',
    welfare: ['双休', '五险一金'],
    hr_active: '本周活跃',
    verdict: 'yellow',
    scores: null,
    total: 0,
    level: '',
    screen_p1: 'filtered',
    screen_p2: 'filtered',
    reasons_p1: ['经验年限超出当前画像段位（5-10年）'],
    reasons_p2: ['经验年限超出当前画像段位（5-10年）'],
    fav_p1: false,
    jd: '要求 8 年以上大规模分布式算力集群架构经验。',
    business_model: '公有云与算力服务。',
    work_env: '规范大厂。',
    icebreaker: '',
    matrix: [],
  },
  {
    id: 11,
    title: '驻场项目助理（长期外派）',
    company: '恒信人力外包（示例噪音）',
    industry: '人力资源',
    scale: '100-499人',
    stage: '不需要融资',
    district: '罗湖区',
    salary_raw: '7-9K',
    smin: 7000,
    smax: 9000,
    edu: '本科',
    exp: '1年以内',
    welfare: ['五险一金'],
    hr_active: '离线',
    verdict: 'yellow',
    scores: null,
    total: 0,
    level: '',
    screen_p1: 'filtered',
    screen_p2: 'filtered',
    reasons_p1: ['命中红线关键词：外派/驻场', '薪资低于期望'],
    reasons_p2: ['命中红线关键词：驻场', '薪资低于期望'],
    fav_p1: false,
    jd: '长期派驻甲方现场做行政台账整理。',
    business_model: '人力派遣外包。',
    work_env: '外包编制（已被自动排雷过滤）。',
    icebreaker: '',
    matrix: [],
  },
  {
    id: 12,
    title: '运营专员（单休电商）',
    company: '优选贸易（示例噪音）',
    industry: '电子商务',
    scale: '20-99人',
    stage: '未融资',
    district: '龙岗区',
    salary_raw: '6-8K',
    smin: 6000,
    smax: 8000,
    edu: '大专',
    exp: '经验不限',
    welfare: ['单休', '全勤奖'],
    hr_active: '今日活跃',
    verdict: 'yellow',
    scores: null,
    total: 0,
    level: '',
    screen_p1: 'filtered',
    screen_p2: 'filtered',
    reasons_p1: ['命中红线：单休', '薪资低于期望'],
    reasons_p2: ['命中红线：单休', '薪资低于期望'],
    fav_p1: false,
    jd: '电商客服及日常店铺上下架维护。',
    business_model: '传统电商零售。',
    work_env: '单休轮班（已被自动排雷过滤）。',
    icebreaker: '',
    matrix: [],
  },
]

function nowIso(): string {
  return new Date().toISOString()
}

function simpleHash(input: string): string {
  let h = 2166136261
  for (let i = 0; i < input.length; i += 1) {
    h ^= input.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return (h >>> 0).toString(16).padStart(8, '0')
}

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function maskContacts(text: string): string {
  return text
    .replace(/(1[3-9]\d)-(\d{4})-(\d{4})/g, '$1-****-$3')
    .replace(/(1[3-9]\d)\d{4}(\d{4})/g, '$1****$2')
    .replace(/([a-zA-Z0-9._%+-]{2})[a-zA-Z0-9._%+-]*@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})/g, '$1***@$2')
}

function extractNumbers(text: string): string[] {
  const matches = text.match(/\d+(?:\.\d+)?%?/g) ?? []
  return matches.filter((m) => m.length > 0)
}

function computeTruthfulnessAudit(baseText: string, tailoredText: string): TruthfulnessAudit {
  const baseSet = new Set(extractNumbers(baseText))
  const seenNew = new Set<string>()
  const newNumbers: string[] = []
  for (const tok of extractNumbers(tailoredText)) {
    if (!baseSet.has(tok) && !seenNew.has(tok)) {
      seenNew.add(tok)
      newNumbers.push(tok)
    }
  }
  if (newNumbers.length === 0) {
    return {
      passed_basic_check: true,
      new_numbers_to_verify: [],
      message: '真实性哨兵核验通过：未检测到原简历之外的新增数字或百分比指标。',
    }
  }
  return {
    passed_basic_check: false,
    new_numbers_to_verify: newNumbers,
    message: `哨兵拦截提醒：发现 ${newNumbers.length} 个原简历未出现的数字指标（${newNumbers.join('、')}），请核实是否属实。`,
  }
}

function computeCharSegments(left: string, right: string): {
  leftSegments: ResumeDiffSegment[]
  rightSegments: ResumeDiffSegment[]
} {
  let prefix = 0
  const maxPrefix = Math.min(left.length, right.length)
  while (prefix < maxPrefix && left[prefix] === right[prefix]) {
    prefix += 1
  }
  let suffix = 0
  const maxSuffix = Math.min(left.length - prefix, right.length - prefix)
  while (
    suffix < maxSuffix &&
    left[left.length - 1 - suffix] === right[right.length - 1 - suffix]
  ) {
    suffix += 1
  }

  const lMid = left.slice(prefix, left.length - suffix)
  const rMid = right.slice(prefix, right.length - suffix)
  const head = left.slice(0, prefix)
  const tail = left.slice(left.length - suffix)

  const leftSegments: ResumeDiffSegment[] = []
  const rightSegments: ResumeDiffSegment[] = []
  if (head) {
    leftSegments.push({ op: 'equal', text: head })
    rightSegments.push({ op: 'equal', text: head })
  }
  if (lMid) leftSegments.push({ op: 'delete', text: lMid })
  if (rMid) rightSegments.push({ op: 'insert', text: rMid })
  if (tail) {
    leftSegments.push({ op: 'equal', text: tail })
    rightSegments.push({ op: 'equal', text: tail })
  }
  return { leftSegments, rightSegments }
}

function computeDiff(baseText: string, tailoredText: string): ResumeDiffData {
  const a = baseText.replace(/\r\n/g, '\n').split('\n')
  const b = tailoredText.replace(/\r\n/g, '\n').split('\n')
  const m = a.length
  const n = b.length
  const dp: number[][] = Array.from({ length: m + 1 }, () => new Array<number>(n + 1).fill(0))
  for (let i = m - 1; i >= 0; i -= 1) {
    for (let j = n - 1; j >= 0; j -= 1) {
      dp[i][j] = a[i] === b[j] ? 1 + dp[i + 1][j + 1] : Math.max(dp[i + 1][j], dp[i][j + 1])
    }
  }

  const rawOps: Array<{ op: 'equal' | 'delete' | 'insert'; ai: number; bj: number }> = []
  let i = 0
  let j = 0
  while (i < m && j < n) {
    if (a[i] === b[j]) {
      rawOps.push({ op: 'equal', ai: i, bj: j })
      i += 1
      j += 1
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      rawOps.push({ op: 'delete', ai: i, bj: j })
      i += 1
    } else {
      rawOps.push({ op: 'insert', ai: i, bj: j })
      j += 1
    }
  }
  while (i < m) {
    rawOps.push({ op: 'delete', ai: i, bj: j })
    i += 1
  }
  while (j < n) {
    rawOps.push({ op: 'insert', ai: i, bj: j })
    j += 1
  }

  const rows: ResumeDiffRow[] = []
  let added = 0
  let removed = 0
  let changed = 0
  let unchanged = 0

  let k = 0
  while (k < rawOps.length) {
    const cur = rawOps[k]
    if (cur.op === 'equal') {
      const txt = a[cur.ai]
      rows.push({
        type: 'equal',
        left_line_no: cur.ai + 1,
        left_text: txt,
        right_line_no: cur.bj + 1,
        right_text: txt,
        left_segments: [{ op: 'equal', text: txt }],
        right_segments: [{ op: 'equal', text: txt }],
      })
      unchanged += 1
      k += 1
      continue
    }

    const delBatch: number[] = []
    const insBatch: number[] = []
    while (k < rawOps.length && rawOps[k].op !== 'equal') {
      if (rawOps[k].op === 'delete') delBatch.push(rawOps[k].ai)
      else insBatch.push(rawOps[k].bj)
      k += 1
    }

    const pairCount = Math.min(delBatch.length, insBatch.length)
    for (let p = 0; p < pairCount; p += 1) {
      const lt = a[delBatch[p]]
      const rt = b[insBatch[p]]
      const { leftSegments, rightSegments } = computeCharSegments(lt, rt)
      rows.push({
        type: 'replace',
        left_line_no: delBatch[p] + 1,
        left_text: lt,
        right_line_no: insBatch[p] + 1,
        right_text: rt,
        left_segments: leftSegments,
        right_segments: rightSegments,
      })
      changed += 1
    }
    for (let p = pairCount; p < delBatch.length; p += 1) {
      const lt = a[delBatch[p]]
      rows.push({
        type: 'delete',
        left_line_no: delBatch[p] + 1,
        left_text: lt,
        right_line_no: null,
        right_text: '',
        left_segments: [{ op: 'delete', text: lt }],
        right_segments: [],
      })
      removed += 1
    }
    for (let p = pairCount; p < insBatch.length; p += 1) {
      const rt = b[insBatch[p]]
      rows.push({
        type: 'insert',
        left_line_no: null,
        left_text: '',
        right_line_no: insBatch[p] + 1,
        right_text: rt,
        left_segments: [],
        right_segments: [{ op: 'insert', text: rt }],
      })
      added += 1
    }
  }

  const denom = Math.max(1, unchanged + changed + added + removed)
  const similarityPct = Math.round(((unchanged + changed * 0.5) / denom) * 1000) / 10
  return {
    stats: {
      added_lines: added,
      removed_lines: removed,
      changed_lines: changed,
      unchanged_lines: unchanged,
      similarity_pct: similarityPct,
    },
    rows,
  }
}

function buildResumeHtmlDocument(
  title: string,
  text: string,
  maskPii: boolean,
  forPrintPdf: boolean
): string {
  const safeText = maskPii ? maskContacts(text) : text
  const lines = safeText.replace(/\r\n/g, '\n').split('\n')
  const rendered = lines
    .map((raw, idx) => {
      const line = raw.trim()
      if (!line) return '<div style="height:8px"></div>'
      if (idx === 0) return `<h1>${escapeHtml(line)}</h1>`
      if (idx === 1) return `<p class="subtitle">${escapeHtml(line)}</p>`
      if (idx === 2) return `<p class="contact">${escapeHtml(line)}</p>`
      if (/^【.+】$/.test(line)) return `<h2>${escapeHtml(line)}</h2>`
      if (line.startsWith('- ')) {
        const body = line.slice(2)
        const colonIdx = body.indexOf('：')
        if (colonIdx > 0 && colonIdx <= 18) {
          return `<li><strong>${escapeHtml(body.slice(0, colonIdx + 1))}</strong>${escapeHtml(body.slice(colonIdx + 1))}</li>`
        }
        return `<li>${escapeHtml(body)}</li>`
      }
      return `<p class="body">${escapeHtml(line)}</p>`
    })
    .join('\n')

  const printToolbar = forPrintPdf
    ? `<div class="no-print" style="max-width:794px;margin:0 auto 12px;display:flex;justify-content:space-between;align-items:center;padding:10px 14px;background:#0f172a;color:#f8fafc;border-radius:8px;font-size:13px;">
         <span>A4 在线预览（脱敏演示版 · 点击右侧按钮打印或另存为 PDF）</span>
         <button onclick="window.print()" style="background:#10b981;color:#04120c;border:none;border-radius:6px;padding:6px 14px;font-weight:600;cursor:pointer;">打印 / 另存为 PDF</button>
       </div>`
    : ''

  return `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>${escapeHtml(title)}</title>
<style>
  body { margin: 0; padding: 20px; background: #eef2f6; font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", system-ui, sans-serif; color: #0f172a; }
  .sheet { max-width: 794px; margin: 0 auto; background: #ffffff; padding: 38px 46px; box-shadow: 0 8px 30px rgba(15,23,42,0.08); border-radius: 4px; line-height: 1.55; }
  h1 { margin: 0 0 6px; font-size: 24px; letter-spacing: 0.04em; color: #0f172a; }
  .subtitle { margin: 0 0 4px; font-size: 13px; color: #0f766e; font-weight: 600; }
  .contact { margin: 0 0 14px; font-size: 12px; color: #475569; padding-bottom: 10px; border-bottom: 2px solid #0f766e; }
  h2 { margin: 14px 0 6px; font-size: 13.5px; color: #0f766e; letter-spacing: 0.03em; border-left: 3px solid #0f766e; padding-left: 8px; }
  .body { margin: 4px 0; font-size: 12.5px; color: #1e293b; }
  li { margin: 3px 0 3px 18px; font-size: 12.2px; color: #1e293b; }
  @media print {
    body { background: #ffffff; padding: 0; }
    .sheet { box-shadow: none; padding: 14mm 16mm; max-width: none; }
    .no-print { display: none !important; }
  }
</style>
</head>
<body>
  ${printToolbar}
  <div class="sheet">
    ${rendered}
    <div style="margin-top:20px;padding-top:8px;border-top:1px dashed #cbd5e1;font-size:11px;color:#64748b;">
      在线作品集全脱敏演示版 · 本机完整版支持 WPS COM 原位保真导出 .docx / .pdf
    </div>
  </div>
</body>
</html>`
}

function parseSalaryRange(raw: string): { min: number | null; max: number | null } {
  const m = raw.match(/(\d+(?:\.\d+)?)\s*[-~至]\s*(\d+(?:\.\d+)?)\s*[Kk千]?/)
  if (!m) return { min: null, max: null }
  const lo = Number(m[1])
  const hi = Number(m[2])
  const isK = /[Kk]/.test(raw) || (lo < 100 && hi < 200)
  return {
    min: isK ? Math.round(lo * 1000) : Math.round(lo),
    max: isK ? Math.round(hi * 1000) : Math.round(hi),
  }
}

function blockedError(message?: string, status = 400): ApiError {
  return new ApiError(
    'DEMO_MODE_BLOCKED',
    message ??
      '在线脱敏演示模式已屏蔽真实平台抓取操作；可体验多画像切换、粘贴导入、简历 Diff 与模拟投递。',
    status
  )
}

function assessRisk(cfg: { interval_min: number; per_run: number; daily_cap: number }): AutoCollectRiskAssessment {
  const estDaily = Math.min(cfg.daily_cap, Math.round((480 / Math.max(15, cfg.interval_min)) * cfg.per_run))
  if (cfg.interval_min < 30 || cfg.daily_cap > 40) {
    return {
      level: 'red',
      label: '高风险（不建议）',
      score: 82,
      est_daily_requests: estDaily,
      reasons: ['请求间隔偏短或单日上限偏高，容易触发风控锁'],
      recommendation: '建议间隔 ≥ 60 分钟、单次 ≤ 5 条、日上限 ≤ 20 条',
    }
  }
  if (cfg.interval_min < 60 || cfg.daily_cap > 25) {
    return {
      level: 'yellow',
      label: '中风险（谨慎）',
      score: 48,
      est_daily_requests: estDaily,
      reasons: ['频率高于保守建议值，建议仅在活跃工作日开启'],
      recommendation: '可点击一键套用保守值以进一步降低风险',
    }
  }
  return {
    level: 'green',
    label: '低风险（保守）',
    score: 18,
    est_daily_requests: estDaily,
    reasons: ['符合低频仅列表、日上限 ≤ 20 条的保守策略'],
    recommendation: '当前参数处于安全区间（在线演示模式不会真实发起请求）',
  }
}

function parseBossPasteSimple(rawText: string, sourceUrl = ''): ParsedBossPage {
  const lines = rawText
    .replace(/\r\n/g, '\n')
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l.length > 0)
  const isLoginWall = /登录后查看|扫码登录|立即登录/.test(rawText)
  const noiseRegex = /^(首页|职位|公司|校园|海归|APP|登录|注册|下载App|隐私政策|京ICP备|关于我们)$/
  const cleanedLines = lines.filter((l) => !noiseRegex.test(l))
  const noiseRemoved = lines.length - cleanedLines.length

  const title = cleanedLines[0]?.slice(0, 60) || ''
  const salaryMatch = rawText.match(/(\d+(?:\.\d+)?\s*[-~]\s*\d+(?:\.\d+)?\s*[Kk])/)
  const locMatch = rawText.match(/(北京|上海|广州|深圳|杭州|成都|武汉|南京|苏州)(?:·|\s|-)?([^\s\d]{2,6}区)?/)
  const expMatch = rawText.match(/(经验不限|应届生|在校\/应届|1年以内|1-3年|3-5年|5-10年|10年以上)/)
  const eduMatch = rawText.match(/(本科|硕士|博士|大专|学历不限)/)
  const companyMatch = rawText.match(/([\u4e00-\u9fa5A-Za-z0-9（）()]{2,20}(?:科技|智能|软件|数据|互联|信息|装备|企服|有限))/)

  return {
    title,
    salary_raw: salaryMatch ? salaryMatch[1].replace(/\s+/g, '').toUpperCase() : '',
    city: locMatch ? locMatch[1] : '深圳',
    district: locMatch?.[2] ?? '',
    experience: expMatch ? expMatch[1] : '',
    education: eduMatch ? eduMatch[1] : '',
    welfare_tags: ['双休', '五险一金'].filter((tag) => rawText.includes(tag)),
    hr_name: '',
    hr_title: '',
    hr_active_status: rawText.includes('刚刚活跃') ? '刚刚活跃' : '',
    work_address: '',
    jd_text: isLoginWall ? '' : cleanedLines.join('\n').slice(0, 4000),
    company_name: companyMatch ? companyMatch[1] : '',
    company_scale: (rawText.match(/(\d+-\d+人|\d+人以上)/) ?? [])[1] ?? '',
    company_stage: (rawText.match(/(天使轮|A轮|B轮|C轮|D轮及以上|已上市|不需要融资|未融资)/) ?? [])[1] ?? '',
    company_industry: '',
    company_full_name: '',
    legal_representative: '',
    established_date: '',
    company_type: '',
    operating_status: '',
    registered_capital: '',
    page_updated_at: '',
    source_url: sourceUrl,
    encrypt_job_id: '',
    is_full_page: lines.length > 15,
    is_login_wall: isLoginWall,
    noise_lines_removed: noiseRemoved,
    warnings: isLoginWall ? ['检测到登录墙文案，已拦截噪音避免污染 JD 正文。'] : [],
  }
}

export function createStaticDemoApi() {
  const initNow = Date.now()
  const ts = (offsetDays = 0) => new Date(initNow - offsetDays * 86400000).toISOString()

  const blobUrlCache = new Map<string, string>()
  function getOrCreateBlobUrl(key: string, content: string, mime: string): string {
    const prev = blobUrlCache.get(key)
    if (prev) URL.revokeObjectURL(prev)
    const url = URL.createObjectURL(new Blob([content], { type: mime }))
    blobUrlCache.set(key, url)
    return url
  }

  let profile: ProfileData = {
    education: '本科 / 网络与新媒体',
    target_city: '深圳',
    current_role: '方案策划工程师',
    current_industry: '智能硬件与 AI 应用',
    salary_min: 12000,
    salary_max: 20000,
    target_directions: ['AI解决方案', 'AI产品运营', '售前方案', '项目运营'],
    strengths: ['AI Agent 知识库落地', '技术与业务转译', '数据闭环与推进', '销售赋能手册'],
    preferences: '优先双休和五险一金；重视 AI 应用落地与职业成长；拒绝纯电销与高频外派',
    profile_version: 1,
    updated_at: ts(0),
  }

  let appSettings: SettingsData = {
    ai_mode: 'agent',
    api_base_url: '',
    has_api_key: false,
    api_key_masked: '',
    fast_model: '',
    strong_model: '',
    pii_redaction_enabled: true,
    crawl_max_per_run: 10,
    crawl_delay_min_sec: 15,
    crawl_delay_max_sec: 25,
    prefer_cdp_browser: true,
    cdp_url: 'http://127.0.0.1:9222',
    updated_at: ts(0),
  }

  const resumes: ResumeItem[] = [
    {
      id: 1,
      name: '林明远 · 方案策划与 AI 应用（演示原件）',
      file_name: '林明远_通用简历_演示原件.docx',
      file_type: 'docx',
      text_length: DEMO_RESUME_TEXT.length,
      preview: DEMO_RESUME_TEXT.slice(0, 140),
      content_hash: simpleHash(DEMO_RESUME_TEXT),
      is_primary: true,
      has_original_file: true,
      original_file_ext: 'docx',
      editable_slots_count: 14,
      locked_slots_count: 6,
      personas_count: 2,
      raw_text: DEMO_RESUME_TEXT,
      created_at: ts(3),
      updated_at: ts(0),
    },
  ]

  const personas: PersonaItem[] = [
    {
      id: 1,
      resume_id: 1,
      name: 'AI 方案转译 × 流程闭环 × Agent 落地',
      positioning_summary:
        '不局限于原行业职称，发挥「技术参数转译 + 客户方案演示 + 数据复盘闭环 + AI 知识库搭建」复合优势，主打 AI 解决方案售前、AI 产品运营与 B 端方案策划。',
      core_strengths: [
        { skill: 'AI Agent 知识库落地', evidence: '自主搭建内部产品知识库与标准话术工作台并投用' },
        { skill: '技术与业务转译', evidence: '5 个月 0→1 主笔 5 类产品推广手册与客户方案' },
        { skill: '数据闭环与推进', evidence: '推广计划回收率由 10% 提升至 95%，输出月度报告 6 份' },
      ],
      target_job_families: [
        {
          family_name: 'AI 解决方案 / 售前顾问',
          reason: '方案转译 + AI 知识库案例高度契合',
          search_keywords: ['AI解决方案', '大模型售前', '售前工程师'],
        },
        {
          family_name: 'AI 产品运营 / 智能体运营',
          reason: '内部工作台投用经验直接可迁移',
          search_keywords: ['AI产品运营', '智能体运营', 'B端产品运营'],
        },
      ],
      avoid_red_flags: ['纯电销', '单休', '驻场外派', '培训贷'],
      recommended_keywords: ['AI解决方案', '售前方案', 'AI产品运营', '项目运营', 'B端产品运营'],
      target_city: '深圳',
      salary_min: 12000,
      salary_max: 20000,
      experience_tier: 'entry',
      graduation_year: '2025',
      major_category: 'media_biz',
      custom_red_flags: ['电销', '外派'],
      persona_version: 1,
      source_resume_hash: simpleHash(DEMO_RESUME_TEXT),
      source_engine: 'agent',
      is_active: true,
      created_at: ts(3),
      updated_at: ts(0),
    },
    {
      id: 2,
      resume_id: 1,
      name: 'B 端 SaaS 产品运营 × 增长复盘',
      positioning_summary:
        '偏向内容沉淀、推广数据复盘与销售赋能运营，重点筛选双休且团队成熟的深圳 SaaS / 科技公司产品运营岗位。',
      core_strengths: [
        { skill: '销售赋能与手册体系', evidence: '统一销售端讲解口径，降低新人上手成本' },
        { skill: '流程模板与数据驱动', evidence: '建立标准化上报机制，回收率 10% → 95%' },
      ],
      target_job_families: [
        {
          family_name: 'B端产品运营 / PMM',
          reason: '参数转译与竞品对比基本功扎实',
          search_keywords: ['产品运营', '销售运营', 'PMM'],
        },
      ],
      avoid_red_flags: ['纯销售', '驻场', '单休'],
      recommended_keywords: ['产品运营', '销售运营', '内容运营', '用户运营'],
      target_city: '深圳',
      salary_min: 10000,
      salary_max: 16000,
      experience_tier: 'junior',
      graduation_year: '',
      major_category: 'media_biz',
      custom_red_flags: ['地推'],
      persona_version: 1,
      source_resume_hash: simpleHash(DEMO_RESUME_TEXT),
      source_engine: 'agent',
      is_active: false,
      created_at: ts(2),
      updated_at: ts(0),
    },
  ]

  const companies = new Map<number, CompanyIntelData>()
  const jobs: StoredJob[] = []
  let nextJobId = 1
  let nextCompanyId = 1
  let nextAnalysisId = 1
  let nextResumeId = 2
  let nextPersonaId = 3
  let nextVersionId = 2
  let nextDeliveryId = 3

  for (const spec of DEMO_JOBS_SPEC) {
    const cid = nextCompanyId++
    const jid = nextJobId++
    companies.set(cid, {
      company_id: cid,
      company_name: spec.company,
      scale: spec.scale,
      industry: spec.industry,
      stage: spec.stage,
      city: '深圳',
      info_source: 'demo_sandbox',
      status: 'completed',
      official_facts: [
        `企业规模：${spec.scale}`,
        `所属行业：${spec.industry}`,
        `融资阶段：${spec.stage}`,
      ],
      public_findings: [
        {
          fact: `脱敏演示说明：${spec.business_model}`,
          source_name: '作品集脱敏演示数据（虚构示例）',
          source_url: '',
        },
      ],
      reputation_signals: [
        {
          summary: spec.work_env,
          source_name: '模拟环境评估',
          source_url: '',
          verified: false,
        },
      ],
      risk_alerts: spec.reasons_p1,
      unknown_items: ['试用期薪资比例与年终奖考核口径建议面试核实'],
      hr_verify_questions: [
        '请问该岗位日常是偏方案交付还是客户开拓？',
        '请问团队作息、双休及季度加班情况如何？',
      ],
      business_model: spec.business_model,
      work_environment: spec.work_env,
      verdict_light: spec.verdict,
      icebreaker_scripts: spec.icebreaker ? [spec.icebreaker] : [],
      overall_assessment: `【演示样本】${spec.company} 属于「${spec.verdict.toUpperCase()}」评价等级，供在线体验红黄绿灯背调卡片。`,
      source_engine: 'agent',
      updated_at: ts(1),
    })

    const analysesMap: Record<number, AnalysisRecord> = {}
    if (spec.scores !== null) {
      const [s1, s2, s3, s4, s5] = spec.scores
      analysesMap[1] = {
        id: nextAnalysisId++,
        job_id: jid,
        job_title: spec.title,
        company_id: cid,
        company_name: spec.company,
        company_intel_status: 'completed',
        company_verdict_light: spec.verdict,
        salary_raw: spec.salary_raw,
        city: '深圳',
        profile_version: 1,
        persona_id: 1,
        persona_name: personas[0].name,
        salary_score: s1,
        growth_score: s2,
        match_score: s3,
        stability_score: s4,
        wlb_score: s5,
        total_score: spec.total,
        completeness_pct: 100,
        recommend_level: spec.level,
        summary: `（脱敏演示分析）该岗位综合匹配 ${spec.total.toFixed(1)} 分，与画像「AI 方案转译 × Agent 落地」核心经历高度契合。`,
        strengths: ['与 AI Agent 知识库搭建经历高度共鸣', '双休与薪资区间满足期望'],
        weaknesses: ['跨行业术语需在面试前快速补齐'],
        risks: ['请向 HR 核实具体工作边界与绩效考核方式'],
        interview_questions: ['团队当前最重要的业务指标是什么？'],
        unknown_fields: [],
        work_content: {
          daily_tasks: ['梳理 B 端客户业务需求并输出方案', '维护标准化行业案例与话术库', '定期复盘项目推进数据'],
          core_deliverables: ['解决方案 PPT / Demo', '月度业务复盘报告'],
          hidden_reality: '需兼顾技术理解与客户沟通，纯写代码占比低。',
          jd_source: 'full_jd',
        },
        requirements_matrix: spec.matrix,
        source_engine: 'agent',
        created_at: ts(1),
      }
      if (spec.screen_p2 === 'qualified') {
        const adjTotal = Math.max(60, Math.round((spec.total - 3.5) * 10) / 10)
        analysesMap[2] = {
          ...analysesMap[1],
          id: nextAnalysisId++,
          persona_id: 2,
          persona_name: personas[1].name,
          total_score: adjTotal,
          recommend_level: adjTotal >= 80 ? '强烈推荐' : '重点了解',
          summary: `（B 端 SaaS 画像评估）该岗位综合匹配 ${adjTotal.toFixed(1)} 分，侧重手册赋能与增长数据闭环能力。`,
        }
      }
    }

    jobs.push({
      id: jid,
      platform: 'demo',
      encrypt_job_id: `demo_job_${String(jid).padStart(3, '0')}`,
      security_id: `demo_sec_${String(jid).padStart(3, '0')}`,
      title: spec.title,
      company_id: cid,
      city: '深圳',
      district: spec.district,
      salary_raw: spec.salary_raw,
      salary_min: spec.smin,
      salary_max: spec.smax,
      education: spec.edu,
      experience: spec.exp,
      welfare_tags: spec.welfare,
      jd_text: spec.jd,
      hr_name: jid <= 3 ? `张经理${jid}` : 'HR 招聘专员',
      hr_title: '招聘负责人',
      hr_active_status: spec.hr_active,
      source_url: '',
      published_at: ts(1),
      last_seen_at: ts(0),
      content_hash: simpleHash(spec.jd + spec.title),
      states: {
        1: {
          screen_status: spec.screen_p1,
          filter_reasons: [...spec.reasons_p1],
          action_status: spec.fav_p1 ? 'favorite' : 'none',
          action_note: spec.fav_p1 ? '高匹配演示收藏样本' : '',
        },
        2: {
          screen_status: spec.screen_p2,
          filter_reasons: [...spec.reasons_p2],
          action_status: 'none',
          action_note: '',
        },
      },
      analyses: analysesMap,
    })
  }

  const resumeVersions: StoredResumeVersion[] = [
    {
      id: 1,
      base_resume_id: 1,
      persona_id: 1,
      job_id: 1,
      version_name: '星云智能科技 · AI 大模型解决方案售前工程师（演示精改版）',
      target_role: 'AI 大模型解决方案售前工程师',
      target_company: '星云智能科技',
      tailored_text: DEMO_TAILORED_TEXT,
      change_highlights: [
        {
          section: '头部定位',
          before_hint: '方案策划工程师（智能硬件）｜产品资料体系 · 推广数据复盘 · AI 工作流落地',
          after_hint: '意向岗位：AI 大模型解决方案售前工程师 ｜ AI Agent 知识库落地 · B 端方案转译 · 数据闭环',
          reason: '直击大模型售前关注点，首屏凸显 Agent 知识库与 B 端转译能力。',
        },
        {
          section: '模块顺序',
          before_hint: '工作经历在前，AI 应用实践在后',
          after_hint: '将「AI 应用实践」前置到「工作经历」之前',
          reason: '让 HR 6 秒内先看到已内部投用的 AI 知识库案例，提升约面率。',
        },
      ],
      matched_keywords: ['AI', 'Agent', '知识库', '方案', '演示', '数据', '闭环', '话术'],
      unmatched_gaps: ['[硬性缺口] 大模型底层微调或 GPU 部署（严禁编造，面试强调业务型售前价值）'],
      truthfulness_checklist: [
        '全部公司、时间、学历与数字（5 个月 / 5 类 / 10%→95% / 6 份 / 30 台 / 4 场）均源自原版简历。',
        '真实性哨兵已核验无新增数字指标。',
      ],
      preserve_original_layout: true,
      status: 'ready',
      source_engine: 'agent',
      note: '在线演示样本：支持查看左右 Diff、人工微调触发哨兵、下载脱敏 Word 与 A4 打印 PDF。',
      created_at: ts(1),
      updated_at: ts(0),
    },
  ]

  const deliveries: StoredDelivery[] = [
    {
      id: 1,
      job_id: 1,
      persona_id: 1,
      resume_version_id: 1,
      status: 'pending_confirm',
      greeting_message: DEMO_JOBS_SPEC[0].icebreaker,
      sent_at: null,
      note: '可点击下方「确认投递」体验模拟发送闭环（演示模式不触碰真实招聘平台）',
      created_at: ts(0),
      updated_at: ts(0),
    },
    {
      id: 2,
      job_id: 2,
      persona_id: 1,
      resume_version_id: 1,
      status: 'interview',
      greeting_message: DEMO_JOBS_SPEC[1].icebreaker,
      sent_at: ts(2),
      note: '演示记录：已约下周二 14:30 一面（业务负责人面）',
      created_at: ts(2),
      updated_at: ts(1),
    },
  ]

  const tasks: TaskItem[] = [
    {
      id: 1,
      task_type: 'demo_seed',
      status: 'completed',
      total_count: DEMO_JOBS_SPEC.length,
      processed_count: DEMO_JOBS_SPEC.length,
      error_code: null,
      error_message: null,
      created_at: ts(1),
      updated_at: ts(1),
    },
  ]

  const backups: BackupFile[] = [
    {
      filename: 'job_assistant_demo_snapshot.db',
      size_bytes: 245760,
      created_at: ts(1),
    },
  ]

  let autoCollectState: AutoCollectState = {
    enabled: false,
    interval_min: 60,
    per_run: 5,
    daily_cap: 20,
    start_hour: 9,
    end_hour: 21,
    keywords: ['AI解决方案', 'AI产品运营'],
    effective_keywords: ['AI解决方案', 'AI产品运营'],
    keywords_source: 'custom',
    next_keyword: 'AI解决方案',
    today_count: 0,
    today_date: nowIso().slice(0, 10),
    last_run_at: '',
    last_status: '在线演示沙盒：低频自动扩样已安全停用',
    next_run_at: null,
    risk_locked: false,
    running: false,
    risk_assessment: assessRisk({ interval_min: 60, per_run: 5, daily_cap: 20 }),
  }

  let dailyRecEnabled = true
  let dailyRecAutoKb = false
  let lastKbSyncAt = ''
  let lastKbSyncSummary = ''

  function activePersona(): PersonaItem {
    return personas.find((p) => p.is_active) ?? personas[0]
  }

  function ensureJobState(job: StoredJob, personaId: number): StoredPersonaState {
    if (!job.states[personaId]) {
      const p = personas.find((x) => x.id === personaId)
      const reasons: string[] = []
      const text = `${job.title} ${job.jd_text}`.toLowerCase()
      if (p) {
        for (const flag of p.custom_red_flags) {
          if (flag && text.includes(flag.toLowerCase())) {
            reasons.push(`命中红线关键词：${flag}`)
          }
        }
        if (job.salary_max !== null && job.salary_max < p.salary_min) {
          reasons.push(`薪资上限低于期望区间（${Math.round(p.salary_min / 1000)}K）`)
        }
      }
      job.states[personaId] = {
        screen_status: reasons.length > 0 ? 'filtered' : 'qualified',
        filter_reasons: reasons,
        action_status: 'none',
        action_note: '',
      }
    }
    return job.states[personaId]
  }

  function toJobItem(job: StoredJob, personaId: number): JobItem {
    const st = ensureJobState(job, personaId)
    const comp = companies.get(job.company_id) ?? null
    const a = job.analyses[personaId] ?? null
    return {
      id: job.id,
      platform: job.platform,
      encrypt_job_id: job.encrypt_job_id,
      security_id: job.security_id,
      title: job.title,
      company: comp
        ? {
            id: comp.company_id,
            name: comp.company_name,
            scale: comp.scale,
            industry: comp.industry,
            stage: comp.stage,
            info_source: comp.info_source,
            intel_status: comp.status,
            intel_verdict_light: comp.verdict_light ?? null,
          }
        : null,
      city: job.city,
      district: job.district,
      salary_raw: job.salary_raw,
      salary_min: job.salary_min,
      salary_max: job.salary_max,
      education: job.education,
      experience: job.experience,
      welfare_tags: job.welfare_tags,
      hr_active_status: job.hr_active_status,
      source_url: job.source_url,
      published_at: job.published_at,
      action_status: st.action_status,
      action_note: st.action_note,
      screen_status: st.screen_status,
      filter_reasons: st.filter_reasons,
      has_full_jd: job.jd_text.trim().length >= 30,
      latest_analysis: a
        ? {
            id: a.id,
            total_score: a.total_score,
            completeness_pct: a.completeness_pct,
            recommend_level: a.recommend_level,
            persona_id: a.persona_id,
            persona_name: a.persona_name,
            salary_score: a.salary_score,
            growth_score: a.growth_score,
            match_score: a.match_score,
            stability_score: a.stability_score,
            wlb_score: a.wlb_score,
            summary: a.summary,
            strengths: a.strengths,
            weaknesses: a.weaknesses,
            risks: a.risks,
            interview_questions: a.interview_questions,
            unknown_fields: a.unknown_fields,
            work_content: a.work_content,
            requirements_matrix: a.requirements_matrix,
            source_engine: a.source_engine,
            created_at: a.created_at,
          }
        : null,
      last_seen_at: job.last_seen_at,
    }
  }

  function toJobDetail(job: StoredJob, personaId: number): JobDetailData {
    const base = toJobItem(job, personaId)
    const a = job.analyses[personaId]
    const rel = deliveries
      .filter((d) => d.job_id === job.id)
      .sort((x, y) => y.id - x.id)[0]
    return {
      ...base,
      jd_text: job.jd_text,
      hr_name: job.hr_name,
      hr_title: job.hr_title,
      content_hash: job.content_hash,
      latest_delivery: rel
        ? {
            id: rel.id,
            status: rel.status,
            sent_at: rel.sent_at,
            resume_version_id: rel.resume_version_id,
          }
        : null,
      analyses: a
        ? [
            {
              ...base.latest_analysis!,
              strengths: a.strengths,
              weaknesses: a.weaknesses,
              risks: a.risks,
              interview_questions: a.interview_questions,
            },
          ]
        : [],
    }
  }

  function buildWorkspaceHealth(persona: PersonaItem): WorkspaceHealth {
    const res = resumes.find((r) => r.id === persona.resume_id) ?? resumes[0] ?? null
    const qualified = jobs.filter((j) => ensureJobState(j, persona.id).screen_status !== 'filtered')
    const filtered = jobs.filter((j) => ensureJobState(j, persona.id).screen_status === 'filtered')
    const rescued = jobs.filter((j) => ensureJobState(j, persona.id).screen_status === 'manual_rescued')
    const analyzed = qualified.filter((j) => Boolean(j.analyses[persona.id]))
    const currentHash = res ? res.content_hash : ''
    const indexedHash = persona.source_resume_hash ?? currentHash
    return {
      persona_id: persona.id,
      persona_name: persona.name,
      persona_version: persona.persona_version,
      resume_id: res ? res.id : null,
      resume_name: res ? res.name : '',
      resume_drifted: Boolean(currentHash && indexedHash && currentHash !== indexedHash),
      resume_hash_current: currentHash,
      resume_hash_indexed: indexedHash,
      total_jobs: jobs.length,
      qualified_count: qualified.length,
      filtered_count: filtered.length,
      manual_rescued_count: rescued.length,
      analyzed_count: analyzed.length,
      stale_analyses_count: 0,
      needs_cold_start: qualified.length < 3,
      cold_start_threshold: 3,
      boss_search_links: persona.recommended_keywords.slice(0, 4).map((kw) => ({
        keyword: kw,
        city: persona.target_city || '深圳',
        url: `https://www.zhipin.com/web/geek/job?query=${encodeURIComponent(kw)}&city=101280600`,
      })),
      agent_cold_start_prompt: `请在在线演示中体验已有脱敏岗位；本地桌面版可搜 ${persona.target_city}「${persona.recommended_keywords.slice(0, 2).join(' / ')}」扩样。`,
    }
  }

  function toResumeVersionDetail(rv: StoredResumeVersion): ResumeVersionDetail {
    const base = resumes.find((r) => r.id === rv.base_resume_id) ?? resumes[0]
    const baseText = base?.raw_text ?? ''
    const diff = computeDiff(baseText, rv.tailored_text)
    const job = rv.job_id ? jobs.find((j) => j.id === rv.job_id) ?? null : null
    return {
      id: rv.id,
      base_resume_id: rv.base_resume_id,
      base_resume_name: base?.name ?? '演示通用简历',
      persona_id: rv.persona_id,
      job_id: rv.job_id,
      job_title: job?.title ?? rv.target_role,
      version_name: rv.version_name,
      target_role: rv.target_role,
      target_company: rv.target_company,
      tailored_text: rv.tailored_text,
      change_highlights: rv.change_highlights,
      matched_keywords: rv.matched_keywords,
      unmatched_gaps: rv.unmatched_gaps,
      truthfulness_checklist: rv.truthfulness_checklist,
      preserve_original_layout: rv.preserve_original_layout,
      has_original_docx: Boolean(base?.has_original_file),
      exported_docx_path: '',
      exported_pdf_path: '',
      status: rv.status,
      source_engine: rv.source_engine,
      note: rv.note,
      diff_stats: diff.stats,
      truthfulness_audit: computeTruthfulnessAudit(baseText, rv.tailored_text),
      created_at: rv.created_at,
      updated_at: rv.updated_at,
      base_text: baseText,
      diff,
    }
  }

  function toDeliveryItem(d: StoredDelivery): DeliveryRecordItem {
    const job = jobs.find((j) => j.id === d.job_id)
    const comp = job ? companies.get(job.company_id) : undefined
    const rv = d.resume_version_id ? resumeVersions.find((v) => v.id === d.resume_version_id) : undefined
    return {
      id: d.id,
      job_id: d.job_id,
      job_title: job?.title ?? '示例岗位',
      company_name: comp?.company_name ?? '示例公司',
      salary_raw: job?.salary_raw ?? '',
      city: job?.city ?? '深圳',
      district: job?.district ?? '',
      source_url: job?.source_url ?? '',
      has_boss_ids: Boolean(job?.encrypt_job_id && job?.security_id),
      persona_id: d.persona_id,
      resume_version_id: d.resume_version_id,
      resume_version_name: rv?.version_name ?? '',
      preserve_original_layout: Boolean(rv?.preserve_original_layout),
      status: d.status,
      greeting_message: d.greeting_message,
      attachment_docx_path: '',
      attachment_pdf_path: '',
      has_docx_file: Boolean(rv),
      has_pdf_file: Boolean(rv),
      boss_greet_result: {},
      sent_at: d.sent_at,
      note: d.note,
      created_at: d.created_at,
      updated_at: d.updated_at,
    }
  }

  function buildDeliveryList(statusFilter?: string, jobId?: number): DeliveryListData {
    const counts = {
      total: deliveries.length,
      pending_confirm: 0,
      greeted: 0,
      chatting: 0,
      resume_sent: 0,
      interview: 0,
      offer: 0,
      closed: 0,
      failed: 0,
    }
    for (const d of deliveries) {
      counts[d.status] += 1
    }
    const filtered = deliveries.filter((d) => {
      if (statusFilter && statusFilter !== 'all' && d.status !== statusFilter) return false
      if (jobId && d.job_id !== jobId) return false
      return true
    })
    return {
      items: filtered.sort((a, b) => b.id - a.id).map(toDeliveryItem),
      counts,
      risk_lock: EMPTY_RISK_LOCK,
      greet_cooldown_remaining: 0,
    }
  }

  function buildDailyRecommendState(): DailyRecommendState {
    const p = activePersona()
    const qualified = jobs
      .filter((j) => ensureJobState(j, p.id).screen_status !== 'filtered')
      .map((j) => toJobItem(j, p.id))
      .sort((a, b) => (b.latest_analysis?.total_score ?? 0) - (a.latest_analysis?.total_score ?? 0))
    const todayJobs: DailyRecommendJob[] = qualified.slice(0, 3).map((j) => ({
      job_id: j.id,
      title: j.title,
      company_name: j.company?.name ?? '',
      company_scale: j.company?.scale ?? '',
      salary_raw: j.salary_raw,
      city: j.city,
      district: j.district,
      experience: j.experience,
      education: j.education,
      hr_active_status: j.hr_active_status,
      has_full_jd: j.has_full_jd,
      intel_status: j.company?.intel_status ?? 'none',
      verdict_light: j.company?.intel_verdict_light ?? null,
      total_score: j.latest_analysis?.total_score ?? null,
      recommend_level: j.latest_analysis?.recommend_level ?? null,
      summary: j.latest_analysis?.summary ?? '',
      highlights: j.latest_analysis?.strengths ?? [],
      risks: j.latest_analysis?.risks ?? [],
    }))
    return {
      enabled: dailyRecEnabled,
      last_date: nowIso().slice(0, 10),
      ran_today: true,
      last_run_at: nowIso(),
      last_status: '在线演示沙盒：展示精选脱敏岗位与每日评估闭环',
      risk_locked: false,
      running: false,
      total_fetched: jobs.length,
      qualified_count: qualified.length,
      filtered_count: jobs.length - qualified.length,
      today_jobs: todayJobs,
      pending_deep_eval_count: 0,
      agent_prompt: '当前为在线脱敏演示模式，可直接点击下方岗位打开 4-Tab 情报抽屉或进入简历中心体验改写与 Diff。',
      auto_sync_kb: dailyRecAutoKb,
      kb_available: false,
      last_kb_sync_at: lastKbSyncAt,
      last_kb_sync_summary: lastKbSyncSummary,
    }
  }

  function rescreenPersona(persona: PersonaItem) {
    let qualified = 0
    let filtered = 0
    let manualRescued = 0
    for (const j of jobs) {
      const prev = ensureJobState(j, persona.id)
      if (prev.screen_status === 'manual_rescued') {
        manualRescued += 1
        qualified += 1
        continue
      }
      const reasons: string[] = []
      const hay = `${j.title} ${j.jd_text} ${j.welfare_tags.join(' ')}`.toLowerCase()
      for (const flag of persona.custom_red_flags) {
        const kw = flag.trim()
        if (kw && hay.includes(kw.toLowerCase())) {
          reasons.push(`命中红线关键词：${kw}`)
        }
      }
      if (j.salary_max !== null && j.salary_max < persona.salary_min) {
        reasons.push(`薪资上限低于期望区间（${Math.round(persona.salary_min / 1000)}K）`)
      }
      if (persona.target_city && j.city && !j.city.includes(persona.target_city)) {
        reasons.push(`工作城市不在目标范围（${persona.target_city}）`)
      }
      if (reasons.length > 0) {
        prev.screen_status = 'filtered'
        prev.filter_reasons = reasons
        filtered += 1
      } else {
        prev.screen_status = 'qualified'
        prev.filter_reasons = []
        qualified += 1
      }
    }
    return { total: jobs.length, qualified, filtered, manual_rescued: manualRescued }
  }

  function insertJobsFromParsed(items: BossListParsedItem[], sourcePlatform: string): BatchIngestResult {
    const p = activePersona()
    const ids: number[] = []
    let newCount = 0
    let skipped = 0
    for (const item of items) {
      const title = item.title.trim()
      if (!title) {
        skipped += 1
        continue
      }
      const cid = nextCompanyId++
      const jid = nextJobId++
      const compName = item.company_name.trim() || '示例导入企业'
      companies.set(cid, {
        company_id: cid,
        company_name: compName,
        scale: item.company_scale || '未知规模',
        industry: item.company_industry || '科技/互联网',
        stage: item.company_stage || '未知阶段',
        city: item.city || p.target_city || '深圳',
        info_source: 'demo_import',
        status: 'none',
        official_facts: [],
        public_findings: [],
        reputation_signals: [],
        risk_alerts: [],
        unknown_items: ['导入样本暂未执行背调（可点击「生成背调指令」查看模拟效果）'],
        hr_verify_questions: ['请问该岗位核心考核指标与作息安排如何？'],
        verdict_light: 'yellow',
        overall_assessment: '',
        source_engine: 'local_rule',
        updated_at: nowIso(),
      })
      const sal = parseSalaryRange(item.salary_raw)
      const jd = item.jd_text || ''
      const stored: StoredJob = {
        id: jid,
        platform: sourcePlatform,
        encrypt_job_id: `demo_imp_${jid}`,
        security_id: `demo_imp_sec_${jid}`,
        title,
        company_id: cid,
        city: item.city || '深圳',
        district: item.district || '',
        salary_raw: item.salary_raw || '面议',
        salary_min: sal.min,
        salary_max: sal.max,
        education: item.education || '本科',
        experience: item.experience || '经验不限',
        welfare_tags: item.welfare_tags ?? [],
        jd_text: jd,
        hr_name: item.hr_name || '',
        hr_title: item.hr_title || '',
        hr_active_status: item.hr_active_status || '',
        source_url: '',
        published_at: nowIso(),
        last_seen_at: nowIso(),
        content_hash: simpleHash(title + jd),
        states: {},
        analyses: {},
      }
      ensureJobState(stored, p.id)
      jobs.unshift(stored)
      ids.push(jid)
      newCount += 1
    }
    return {
      total: items.length,
      new_count: newCount,
      updated_count: 0,
      skipped_count: skipped,
      job_ids: ids,
      errors: [],
      parsed_count: items.length,
    }
  }

  return {
    health: async (): Promise<HealthData> => ({
      app_name: 'JOB ASSISTANT',
      version: '2.3.0-online-demo',
      status: 'ok',
      sqlite_journal_mode: 'demo-mem',
      boss_cli_found: false,
      boss_cli_path: '',
      ai_mode: appSettings.ai_mode,
      demo_mode: true,
      counts: {
        jobs: jobs.length,
        companies: companies.size,
        analyses: jobs.reduce((acc, j) => acc + Object.keys(j.analyses).length, 0),
        tasks: tasks.length,
      },
    }),

    bossStatus: async (_live = false): Promise<BossStatusData> => ({
      connected: false,
      auth_state: 'demo_sandbox',
      summary: '在线脱敏演示沙盒（真实 BOSS 抓岗仅限本地桌面版）',
      error_code: null,
      message: '当前为 GitHub Pages 纯前端交互演示，所有数据均为 100% 虚构脱敏样本。',
      recovery_action: '如需连接真实账号，请下载仓库并在本机以 DEMO_MODE=false 启动桌面工作台。',
      checks: [
        { name: '运行模式', status: 'ok', detail: '纯前端在线脱敏演示沙盒' },
        { name: '真实平台连接', status: 'skipped', detail: '已安全隔离，绝不触碰外部招聘账号' },
      ],
      live_checked: false,
      risk_lock: EMPTY_RISK_LOCK,
      cdp_available: false,
      cdp_url: '',
      detail_cooldown_remaining: 0,
    }),

    launchBossLoginBrowser: async (): Promise<{
      launched: boolean
      mode: string
      login_url: string
      message: string
    }> => {
      throw blockedError('在线演示模式已屏蔽扫码登录浏览器启动，请使用本地桌面版连接 BOSS。')
    },

    syncBossCdpLogin: async (): Promise<{
      synced: boolean
      login_url: string
      message: string
    }> => {
      throw blockedError('在线演示模式已屏蔽 CDP 会话同步，请使用本地桌面版。')
    },

    getAutoCollect: async (): Promise<AutoCollectState> => ({ ...autoCollectState }),

    updateAutoCollect: async (payload: AutoCollectUpdatePayload): Promise<AutoCollectState> => {
      autoCollectState = {
        ...autoCollectState,
        enabled: false,
        interval_min: payload.interval_min,
        per_run: payload.per_run,
        daily_cap: payload.daily_cap,
        start_hour: payload.start_hour,
        end_hour: payload.end_hour,
        keywords: payload.keywords,
        effective_keywords:
          payload.keywords.length > 0 ? payload.keywords : activePersona().recommended_keywords,
        next_keyword:
          payload.keywords[0] ?? activePersona().recommended_keywords[0] ?? 'AI解决方案',
        last_status: payload.enabled
          ? '已保存频率策略（在线演示模式不实际开启自动抓取）'
          : '已更新安全频控参数（保持关闭）',
        risk_assessment: assessRisk(payload),
      }
      return { ...autoCollectState }
    },

    runAutoCollectNow: async (): Promise<{
      result: { ran: boolean; ok?: boolean; message: string; reason?: string }
      state: AutoCollectState
    }> => {
      throw blockedError('在线演示模式已屏蔽真实抓岗请求，可在「岗位搜索」体验批量粘贴导入。')
    },

    getDailyRecommend: async (): Promise<DailyRecommendState> => buildDailyRecommendState(),

    updateDailyRecommend: async (payload: {
      enabled: boolean
      auto_sync_kb?: boolean
    }): Promise<DailyRecommendState> => {
      dailyRecEnabled = payload.enabled
      if (payload.auto_sync_kb !== undefined) dailyRecAutoKb = payload.auto_sync_kb
      return buildDailyRecommendState()
    },

    syncJobToKb: async (
      jobId?: number
    ): Promise<{ sync_result: KbSyncResult; state: DailyRecommendState }> => {
      const target = (jobId ? jobs.find((j) => j.id === jobId) : jobs[0]) ?? jobs[0]
      const comp = companies.get(target.company_id)
      lastKbSyncAt = nowIso()
      lastKbSyncSummary = `演示模拟：已为「${target.title}」生成能力缺口学习卡预览`
      const syncResult: KbSyncResult = {
        synced: true,
        reason: 'demo_simulated',
        message: '在线演示模式模拟生成知识卡（不会写入任何本地目录）。',
        job_id: target.id,
        job_title: target.title,
        company_name: comp?.company_name ?? '',
        total_score: target.analyses[activePersona().id]?.total_score ?? 0,
        cards_written: [
          {
            category: '01-AI与Agent开发',
            title: '大模型解决方案业务侧知识框架（演示卡）',
            filename: 'demo-ai-solution-card.md',
            path: '(demo-sandbox)/01-AI与Agent开发/demo-ai-solution-card.md',
          },
        ],
      }
      return { sync_result: syncResult, state: buildDailyRecommendState() }
    },

    checkDailyRecommendCatchup: async (): Promise<{
      result: { ran: boolean; ok?: boolean; message: string; reason?: string }
      state: DailyRecommendState
    }> => ({
      result: {
        ran: false,
        ok: true,
        reason: 'already_ran_today',
        message: '在线演示模式已加载今日脱敏精选样本。',
      },
      state: buildDailyRecommendState(),
    }),

    runDailyRecommendNow: async (): Promise<{
      result: { ran: boolean; ok?: boolean; message: string; reason?: string }
      state: DailyRecommendState
    }> => {
      throw blockedError('在线演示模式已屏蔽真实推荐拉取，请直接浏览下方预置精选岗位。')
    },

    overview: async (): Promise<OverviewData> => {
      const p = activePersona()
      const items = jobs.map((j) => toJobItem(j, p.id))
      const qualified = items.filter((j) => j.screen_status !== 'filtered')
      const filtered = items.filter((j) => j.screen_status === 'filtered')
      const analyzed = qualified.filter((j) => j.latest_analysis !== null)
      const fullJd = items.filter((j) => j.has_full_jd)
      const favs = items.filter((j) => j.action_status === 'favorite')
      const pending = items.filter((j) => j.action_status === 'pending_analysis')
      const intelDone = qualified.filter((j) => j.company?.intel_status === 'completed')
      const strongMatch = analyzed.filter((j) => (j.latest_analysis?.total_score ?? 0) >= 80)
      const greenLight = qualified.filter((j) => j.company?.intel_verdict_light === 'green')

      const districtMap = new Map<string, number>()
      const verdict = { green: 0, yellow: 0, red: 0, none: 0 }
      const quadrantPoints: QuadrantPoint[] = []

      for (const j of qualified) {
        const d = j.district || '未标注'
        districtMap.set(d, (districtMap.get(d) ?? 0) + 1)
        const vl = j.company?.intel_verdict_light ?? 'none'
        if (vl === 'green' || vl === 'yellow' || vl === 'red') verdict[vl] += 1
        else verdict.none += 1

        if (j.latest_analysis) {
          const midK =
            j.salary_min !== null && j.salary_max !== null
              ? Math.round(((j.salary_min + j.salary_max) / 2000) * 10) / 10
              : null
          quadrantPoints.push({
            job_id: j.id,
            title: j.title,
            company_name: j.company?.name ?? '',
            district: j.district,
            salary_raw: j.salary_raw,
            salary_min: j.salary_min,
            salary_max: j.salary_max,
            salary_mid_k: midK,
            total_score: j.latest_analysis.total_score,
            completeness_pct: j.latest_analysis.completeness_pct,
            recommend_level: j.latest_analysis.recommend_level,
            verdict_light: vl === 'green' || vl === 'yellow' || vl === 'red' ? vl : 'none',
            has_full_jd: j.has_full_jd,
            hr_active_status: j.hr_active_status,
          })
        }
      }

      const topPicks = [...analyzed]
        .sort((a, b) => (b.latest_analysis?.total_score ?? 0) - (a.latest_analysis?.total_score ?? 0))
        .slice(0, 5)
        .map((j) => ({
          job_id: j.id,
          title: j.title,
          company_name: j.company?.name ?? '',
          salary_raw: j.salary_raw,
          total_score: j.latest_analysis?.total_score ?? 0,
          verdict_light:
            j.company?.intel_verdict_light === 'green' ||
            j.company?.intel_verdict_light === 'yellow' ||
            j.company?.intel_verdict_light === 'red'
              ? j.company.intel_verdict_light
              : ('none' as const),
          has_full_jd: j.has_full_jd,
        }))

      return {
        total_jobs: items.length,
        qualified_jobs: qualified.length,
        filtered_jobs: filtered.length,
        full_jd_jobs: fullJd.length,
        analyzed_jobs: analyzed.length,
        high_match_jobs: strongMatch.length,
        favorite_jobs: favs.length,
        pending_analysis_jobs: pending.length,
        qualified_intel_completed: intelDone.length,
        qualified_strong_match: strongMatch.length,
        qualified_green_light: greenLight.length,
        resumes_count: resumes.length,
        personas_count: personas.length,
        pending_company_intels: 0,
        analytics: {
          funnel: [
            { stage: '样本总量', count: items.length },
            { stage: '画像精选', count: qualified.length },
            { stage: '完整 JD', count: qualified.filter((j) => j.has_full_jd).length },
            { stage: '背调完成', count: intelDone.length },
            { stage: '绿灯高匹', count: greenLight.length },
          ],
          quadrant_points: quadrantPoints,
          district_distribution: Array.from(districtMap.entries())
            .map(([name, count]) => ({ name, count }))
            .sort((a, b) => b.count - a.count),
          verdict_distribution: verdict,
          top_picks: topPicks,
        },
        active_persona: {
          id: p.id,
          name: p.name,
          positioning_summary: p.positioning_summary,
          recommended_keywords: p.recommended_keywords,
        },
        ai_mode: appSettings.ai_mode,
        has_api_key: false,
        profile_summary: {
          education: profile.education,
          target_city: profile.target_city,
          current_role: profile.current_role,
          current_industry: profile.current_industry,
          salary_min: profile.salary_min,
          salary_max: profile.salary_max,
          target_directions: profile.target_directions,
          profile_version: profile.profile_version,
        },
        recent_tasks: tasks.slice(0, 5),
        workspace_health: buildWorkspaceHealth(p),
      }
    },

    getProfile: async (): Promise<ProfileData> => ({ ...profile }),

    updateProfile: async (
      payload: Omit<ProfileData, 'profile_version' | 'updated_at'>
    ): Promise<ProfileData> => {
      profile = {
        ...payload,
        profile_version: profile.profile_version + 1,
        updated_at: nowIso(),
      }
      return { ...profile }
    },

    getSettings: async (): Promise<SettingsData> => ({ ...appSettings }),

    updateSettings: async (payload: SettingsUpdatePayload): Promise<SettingsData> => {
      appSettings = {
        ...appSettings,
        ai_mode: payload.ai_mode,
        api_base_url: payload.api_base_url,
        has_api_key: payload.clear_api_key ? false : Boolean(payload.api_key || appSettings.has_api_key),
        api_key_masked: payload.clear_api_key
          ? ''
          : payload.api_key
            ? 'demo-****-masked'
            : appSettings.api_key_masked,
        fast_model: payload.fast_model,
        strong_model: payload.strong_model,
        pii_redaction_enabled: payload.pii_redaction_enabled,
        crawl_max_per_run: payload.crawl_max_per_run,
        crawl_delay_min_sec: payload.crawl_delay_min_sec,
        crawl_delay_max_sec: payload.crawl_delay_max_sec,
        prefer_cdp_browser: payload.prefer_cdp_browser,
        cdp_url: payload.cdp_url,
        updated_at: nowIso(),
      }
      return { ...appSettings }
    },

    listJobs: async (params: Record<string, string | number | boolean | undefined>) => {
      const p = activePersona()
      const all = jobs.map((j) => toJobItem(j, p.id))
      const qualifiedCount = all.filter((j) => j.screen_status !== 'filtered').length
      const filteredCount = all.filter((j) => j.screen_status === 'filtered').length

      const q = String(params.q ?? params.keyword ?? '').trim().toLowerCase()
      const screen = String(params.screen_status ?? 'all')
      const action = String(params.action_status ?? 'all')
      const city = String(params.city ?? '').trim()
      const district = String(params.district ?? '').trim()
      const verdictLight = String(params.verdict_light ?? '').trim()
      const minSalary = params.salary_min ? Number(params.salary_min) : 0
      const page = Math.max(1, Number(params.page ?? 1))
      const pageSize = Math.max(1, Number(params.page_size ?? 20))
      const sort = String(params.sort ?? 'score')

      const list = all.filter((j) => {
        if (screen === 'qualified' && j.screen_status === 'filtered') return false
        if (screen === 'filtered' && j.screen_status !== 'filtered') return false
        if (action && action !== 'all' && j.action_status !== action) return false
        if (city && !j.city.includes(city)) return false
        if (district && district !== 'all' && j.district !== district) return false
        if (verdictLight && verdictLight !== 'all' && j.company?.intel_verdict_light !== verdictLight) {
          return false
        }
        if (minSalary > 0 && j.salary_max !== null && j.salary_max < minSalary) return false
        if (q) {
          const hay = `${j.title} ${j.company?.name ?? ''} ${j.district} ${j.welfare_tags.join(' ')}`.toLowerCase()
          if (!hay.includes(q)) return false
        }
        return true
      })

      if (sort === 'salary') {
        list.sort((a, b) => (b.salary_max ?? 0) - (a.salary_max ?? 0))
      } else if (sort === 'recent') {
        list.sort((a, b) => b.id - a.id)
      } else {
        list.sort(
          (a, b) =>
            (b.latest_analysis?.total_score ?? -1) - (a.latest_analysis?.total_score ?? -1) ||
            (b.salary_max ?? 0) - (a.salary_max ?? 0)
        )
      }

      const start = (page - 1) * pageSize
      return {
        data: list.slice(start, start + pageSize),
        meta: {
          total: list.length,
          page,
          page_size: pageSize,
          qualified_count: qualifiedCount,
          filtered_count: filteredCount,
        },
      }
    },

    getJobDetail: async (jobId: number): Promise<JobDetailData> => {
      const job = jobs.find((j) => j.id === jobId)
      if (!job) throw new ApiError('NOT_FOUND', `未找到岗位 #${jobId}`, 404)
      return toJobDetail(job, activePersona().id)
    },

    refreshJobDetail: async (_jobId: number): Promise<JobDetailData> => {
      throw blockedError('在线演示模式已屏蔽远程抓取详情，请使用下方「零风控粘贴完整 JD」。')
    },

    saveManualJd: async (
      jobId: number,
      jd_text: string,
      hr_active_status?: string
    ): Promise<JobDetailData> => {
      const job = jobs.find((j) => j.id === jobId)
      if (!job) throw new ApiError('NOT_FOUND', `未找到岗位 #${jobId}`, 404)
      job.jd_text = jd_text
      if (hr_active_status !== undefined) job.hr_active_status = hr_active_status
      job.content_hash = simpleHash(job.title + jd_text)
      return toJobDetail(job, activePersona().id)
    },

    pasteJobPage: async (
      jobId: number,
      raw_text: string,
      source_url = ''
    ): Promise<{
      job: JobDetailData
      parsed: ParsedBossPage
      extracted_fields: string[]
      warnings?: string[]
    }> => {
      const job = jobs.find((j) => j.id === jobId)
      if (!job) throw new ApiError('NOT_FOUND', `未找到岗位 #${jobId}`, 404)
      const parsed = parseBossPasteSimple(raw_text, source_url)
      const extracted: string[] = []
      if (parsed.jd_text) {
        job.jd_text = parsed.jd_text
        extracted.push('jd_text')
      }
      if (parsed.salary_raw) {
        job.salary_raw = parsed.salary_raw
        const sal = parseSalaryRange(parsed.salary_raw)
        job.salary_min = sal.min
        job.salary_max = sal.max
        extracted.push('salary_raw')
      }
      if (parsed.hr_active_status) {
        job.hr_active_status = parsed.hr_active_status
        extracted.push('hr_active_status')
      }
      return {
        job: toJobDetail(job, activePersona().id),
        parsed,
        extracted_fields: extracted,
        warnings: parsed.warnings,
      }
    },

    parsePastePreview: async (
      raw_text: string,
      source_url = ''
    ): Promise<{ parsed: ParsedBossPage }> => ({
      parsed: parseBossPasteSimple(raw_text, source_url),
    }),

    openBossUrl: async (
      url: string
    ): Promise<{ opened_in_cdp: boolean; url: string; message: string }> => {
      if (url && /^https?:\/\//i.test(url)) {
        window.open(url, '_blank', 'noopener,noreferrer')
      }
      return {
        opened_in_cdp: false,
        url,
        message: '在线演示模式已在新标签页打开链接（本机桌面版可复用已登录 Chrome CDP）。',
      }
    },

    importPastedJob: async (
      raw_text: string,
      source_url = ''
    ): Promise<{
      job: JobDetailData
      created: boolean
      parsed: ParsedBossPage
      warnings?: string[]
    }> => {
      const parsed = parseBossPasteSimple(raw_text, source_url)
      const res = insertJobsFromParsed(
        [
          {
            title: parsed.title || '粘贴导入示例岗位',
            company_name: parsed.company_name || '粘贴导入示例企业',
            salary_raw: parsed.salary_raw || '面议',
            city: parsed.city || '深圳',
            district: parsed.district || '',
            experience: parsed.experience || '经验不限',
            education: parsed.education || '本科',
            company_scale: parsed.company_scale || '',
            company_industry: parsed.company_industry || '',
            company_stage: parsed.company_stage || '',
            welfare_tags: parsed.welfare_tags,
            hr_name: parsed.hr_name,
            hr_title: parsed.hr_title,
            hr_active_status: parsed.hr_active_status,
            jd_text: parsed.jd_text,
          },
        ],
        'manual_paste'
      )
      const createdJob = jobs.find((j) => j.id === res.job_ids[0]) ?? jobs[0]
      return {
        job: toJobDetail(createdJob, activePersona().id),
        created: true,
        parsed,
        warnings: parsed.warnings,
      }
    },

    previewBossListPaste: async (
      raw_text: string,
      default_city = ''
    ): Promise<{
      items: BossListParsedItem[]
      parsed_count: number
      skipped_blocks: number
    }> => {
      const blocks = raw_text
        .replace(/\r\n/g, '\n')
        .split(/\n{2,}/)
        .map((b) => b.trim())
        .filter((b) => b.length >= 6)
      const items: BossListParsedItem[] = blocks.map((block) => {
        const parsed = parseBossPasteSimple(block)
        return {
          title: parsed.title,
          company_name: parsed.company_name || '待识别企业',
          salary_raw: parsed.salary_raw || '面议',
          city: parsed.city || default_city || '深圳',
          district: parsed.district,
          experience: parsed.experience || '经验不限',
          education: parsed.education || '本科',
          company_scale: parsed.company_scale,
          company_industry: parsed.company_industry,
          company_stage: parsed.company_stage,
          welfare_tags: parsed.welfare_tags,
          hr_name: parsed.hr_name,
          hr_title: parsed.hr_title,
          hr_active_status: parsed.hr_active_status,
          jd_text: parsed.jd_text,
        }
      })
      return { items, parsed_count: items.length, skipped_blocks: 0 }
    },

    importBossListPaste: async (
      raw_text: string,
      default_city = '',
      source_platform = 'zhipin'
    ): Promise<BatchIngestResult> => {
      const blocks = raw_text
        .replace(/\r\n/g, '\n')
        .split(/\n{2,}/)
        .map((b) => b.trim())
        .filter((b) => b.length >= 6)
      const items: BossListParsedItem[] = blocks.map((block) => {
        const parsed = parseBossPasteSimple(block)
        return {
          title: parsed.title,
          company_name: parsed.company_name || '粘贴导入企业',
          salary_raw: parsed.salary_raw || '面议',
          city: parsed.city || default_city || '深圳',
          district: parsed.district,
          experience: parsed.experience || '经验不限',
          education: parsed.education || '本科',
          company_scale: parsed.company_scale,
          company_industry: parsed.company_industry,
          company_stage: parsed.company_stage,
          welfare_tags: parsed.welfare_tags,
          hr_name: parsed.hr_name,
          hr_title: parsed.hr_title,
          hr_active_status: parsed.hr_active_status,
          jd_text: parsed.jd_text,
        }
      })
      return insertJobsFromParsed(items, source_platform)
    },

    importJobsTable: async (
      file: File,
      defaultCity = '',
      defaultPlatform = 'manual_table'
    ): Promise<BatchIngestResult> => {
      const lower = file.name.toLowerCase()
      if (!lower.endsWith('.csv') && !lower.endsWith('.tsv')) {
        throw new ApiError(
          'DEMO_CSV_ONLY',
          '在线演示模式支持直接解析 .csv / .tsv 表格（本机完整版同时支持 .xlsx）。',
          400
        )
      }
      const sep = lower.endsWith('.tsv') ? '\t' : ','
      const text = await file.text()
      const lines = text.replace(/^\uFEFF/, '').replace(/\r\n/g, '\n').split('\n').filter((l) => l.trim())
      if (lines.length < 2) {
        return { total: 0, new_count: 0, updated_count: 0, skipped_count: 0, job_ids: [], errors: ['表格内容为空'] }
      }
      const rows = lines.slice(1).map((line) => {
        const cols = line.split(sep).map((c) => c.trim().replace(/^"|"$/g, ''))
        return {
          title: cols[0] ?? '',
          company_name: cols[1] ?? '表格导入企业',
          salary_raw: cols[2] ?? '面议',
          city: cols[3] || defaultCity || '深圳',
          district: cols[4] ?? '',
          experience: cols[5] ?? '经验不限',
          education: cols[6] ?? '本科',
          company_scale: '',
          company_industry: '',
          company_stage: '',
          welfare_tags: [],
          hr_name: '',
          hr_title: '',
          hr_active_status: '',
          jd_text: cols[7] ?? '',
        }
      })
      const res = insertJobsFromParsed(rows, defaultPlatform)
      return { ...res, filename: file.name }
    },

    getJobsImportTemplateUrl: (): string =>
      getOrCreateBlobUrl(
        'import-template-csv',
        '\uFEFF岗位名称,公司名称,薪资,城市,区域,经验,学历,JD正文\nAI产品运营专员,示例科技公司,14-20K,深圳,南山区,1年以内,本科,"负责智能体模板建设与运营数据复盘"\n',
        'text/csv;charset=utf-8'
      ),

    getExportUrl: (format: 'json' | 'csv'): string => {
      const p = activePersona()
      const items = jobs.map((j) => toJobItem(j, p.id))
      if (format === 'json') {
        return getOrCreateBlobUrl(
          'export-json',
          JSON.stringify({ demo_mode: true, persona: p.name, exported_at: nowIso(), jobs: items }, null, 2),
          'application/json;charset=utf-8'
        )
      }
      const header = 'ID,岗位名称,公司名称,城市,区域,薪资,筛选状态,匹配分,背调灯色,收藏状态\n'
      const body = items
        .map((j) =>
          [
            j.id,
            `"${j.title.replace(/"/g, '""')}"`,
            `"${(j.company?.name ?? '').replace(/"/g, '""')}"`,
            j.city,
            j.district,
            j.salary_raw,
            j.screen_status,
            j.latest_analysis?.total_score ?? '',
            j.company?.intel_verdict_light ?? '',
            j.action_status,
          ].join(',')
        )
        .join('\n')
      return getOrCreateBlobUrl('export-csv', `\uFEFF${header}${body}`, 'text/csv;charset=utf-8')
    },

    getRecalibrateStatus: async (personaId?: number | null): Promise<WorkspaceHealth> => {
      const p = (personaId ? personas.find((x) => x.id === personaId) : null) ?? activePersona()
      return buildWorkspaceHealth(p)
    },

    runRecalibrate: async (payload?: {
      persona_id?: number | null
      sync_resume_hash?: boolean
      bump_version?: boolean
    }): Promise<RecalibrateRunResult> => {
      const p =
        (payload?.persona_id ? personas.find((x) => x.id === payload.persona_id) : null) ??
        activePersona()
      const oldVersion = p.persona_version
      const res = resumes.find((r) => r.id === p.resume_id) ?? resumes[0]
      const hashChanged = Boolean(res && p.source_resume_hash !== res.content_hash)
      if (payload?.sync_resume_hash !== false && res) {
        p.source_resume_hash = res.content_hash
      }
      if (payload?.bump_version !== false) {
        p.persona_version += 1
      }
      const counts = rescreenPersona(p)
      const tokens = ['AI', 'Agent', '知识库', '方案', '手册', '复盘', '数据', '闭环', '演示']
      const coverage = jobs
        .filter((j) => ensureJobState(j, p.id).screen_status !== 'filtered')
        .slice(0, 6)
        .map((j) => {
          const hay = `${j.title} ${j.jd_text}`
          const matched = tokens.filter((t) => hay.includes(t))
          const missing = tokens.filter((t) => !hay.includes(t)).slice(0, 3)
          return {
            job_id: j.id,
            title: j.title,
            company: companies.get(j.company_id)?.company_name ?? '',
            salary_raw: j.salary_raw,
            has_full_jd: j.jd_text.length >= 30,
            coverage_pct: Math.round((matched.length / Math.max(1, matched.length + 2)) * 100),
            matched_skills: matched,
            missing_jd_terms: missing,
          }
        })
      return {
        persona_id: p.id,
        persona_name: p.name,
        old_version: oldVersion,
        new_version: p.persona_version,
        resume_hash_changed: hashChanged,
        synced_resume_hash: p.source_resume_hash ?? '',
        rescreen_counts: { ...counts, persona_id: p.id },
        diff: {
          newly_qualified_count: 0,
          newly_filtered_count: 0,
          kept_qualified_count: counts.qualified,
          kept_filtered_count: counts.filtered,
          newly_qualified: [],
          newly_filtered: [],
        },
        skill_tokens_count: tokens.length,
        skill_tokens_sample: tokens,
        coverage_board: coverage,
        agent_re_eval_prompt: '（在线演示）已完成当前画像动态重筛与技能词覆盖率测算。',
        workspace_health: buildWorkspaceHealth(p),
      }
    },

    startBossSearch: async (_payload: BossSearchPayload): Promise<TaskItem> => {
      throw blockedError('在线脱敏演示模式已屏蔽真实 BOSS 抓岗，请直接体验已有脱敏岗位或粘贴导入。')
    },

    updateJobAction: async (
      jobId: number,
      status: JobActionStatus,
      note = ''
    ): Promise<{ job_id: number; status: JobActionStatus; note: string }> => {
      const job = jobs.find((j) => j.id === jobId)
      if (!job) throw new ApiError('NOT_FOUND', `未找到岗位 #${jobId}`, 404)
      const st = ensureJobState(job, activePersona().id)
      st.action_status = status
      st.action_note = note
      return { job_id: jobId, status, note }
    },

    rescreenJobs: async () => rescreenPersona(activePersona()),

    updateJobScreen: async (
      jobId: number,
      screen_status: 'manual_rescued' | 'filtered'
    ): Promise<{ job_id: number; screen_status: string; filter_reasons: string[] }> => {
      const job = jobs.find((j) => j.id === jobId)
      if (!job) throw new ApiError('NOT_FOUND', `未找到岗位 #${jobId}`, 404)
      const st = ensureJobState(job, activePersona().id)
      st.screen_status = screen_status
      if (screen_status === 'manual_rescued') {
        st.filter_reasons = ['人工捞回（演示操作）']
      }
      return {
        job_id: jobId,
        screen_status: st.screen_status,
        filter_reasons: st.filter_reasons,
      }
    },

    listAnalyses: async (personaId?: number | null) => {
      const pid = personaId ?? activePersona().id
      const list = jobs
        .map((j) => j.analyses[pid])
        .filter((a): a is AnalysisRecord => Boolean(a))
        .sort((a, b) => b.total_score - a.total_score)
      return { data: list, meta: { total: list.length } }
    },

    triggerAnalyses: async (
      jobIds: number[],
      personaId?: number | null,
      _force = false
    ): Promise<TriggerAnalysisResult> => {
      const p = (personaId ? personas.find((x) => x.id === personaId) : null) ?? activePersona()
      return {
        mode: 'agent',
        persona_id: p.id,
        persona_name: p.name,
        queued_job_ids: jobIds,
        skipped_cached_ids: [],
        agent_prompt: `（在线演示模式）请评估岗位 ${jobIds.map((id) => `#${id}`).join('、')} 与画像「${p.name}」的五维匹配度。`,
        created_count: 0,
      }
    },

    listResumes: async (): Promise<ResumeItem[]> => resumes.map((r) => ({ ...r })),

    getResume: async (id: number): Promise<ResumeItem> => {
      const r = resumes.find((x) => x.id === id)
      if (!r) throw new ApiError('NOT_FOUND', `未找到简历 #${id}`, 404)
      return { ...r }
    },

    createResume: async (payload: {
      name: string
      raw_text: string
      is_primary?: boolean
    }): Promise<ResumeItem> => {
      const item: ResumeItem = {
        id: nextResumeId++,
        name: payload.name,
        file_name: `${payload.name}.txt`,
        file_type: 'txt',
        text_length: payload.raw_text.length,
        preview: payload.raw_text.slice(0, 140),
        content_hash: simpleHash(payload.raw_text),
        is_primary: Boolean(payload.is_primary),
        has_original_file: false,
        original_file_ext: '',
        editable_slots_count: 0,
        locked_slots_count: 0,
        personas_count: 0,
        raw_text: payload.raw_text,
        created_at: nowIso(),
        updated_at: nowIso(),
      }
      if (item.is_primary) resumes.forEach((r) => (r.is_primary = false))
      resumes.unshift(item)
      return { ...item }
    },

    uploadResume: async (file: File, name = '', isPrimary = false): Promise<ResumeItem> => {
      const text = file.name.toLowerCase().endsWith('.txt') || file.name.toLowerCase().endsWith('.md')
        ? await file.text()
        : `${DEMO_RESUME_TEXT}\n（演示说明：已在浏览器记录上传文件名 ${file.name}）`
      const item: ResumeItem = {
        id: nextResumeId++,
        name: name || file.name,
        file_name: file.name,
        file_type: file.name.split('.').pop()?.toLowerCase() || 'txt',
        text_length: text.length,
        preview: text.slice(0, 140),
        content_hash: simpleHash(text),
        is_primary: isPrimary,
        has_original_file: false,
        original_file_ext: '',
        editable_slots_count: 0,
        locked_slots_count: 0,
        personas_count: 0,
        raw_text: text,
        created_at: nowIso(),
        updated_at: nowIso(),
      }
      if (isPrimary) resumes.forEach((r) => (r.is_primary = false))
      resumes.unshift(item)
      return { ...item }
    },

    deleteResume: async (id: number): Promise<{ deleted_id: number }> => {
      const idx = resumes.findIndex((r) => r.id === id)
      if (idx >= 0) resumes.splice(idx, 1)
      return { deleted_id: id }
    },

    extractPersona: async (resumeId: number) => {
      const r = resumes.find((x) => x.id === resumeId)
      if (!r) throw new ApiError('NOT_FOUND', `未找到简历 #${resumeId}`, 404)
      const np: PersonaItem = {
        id: nextPersonaId++,
        resume_id: r.id,
        name: `${r.name.slice(0, 14)} · 派生画像`,
        positioning_summary: '（在线演示模拟生成）基于当前简历提取的可迁移优势画像。',
        core_strengths: [{ skill: '方案策划与推进', evidence: '来自上传简历的核心经历' }],
        target_job_families: [
          { family_name: '项目运营 / 产品运营', reason: '方法论高度迁移', search_keywords: ['项目运营', '产品运营'] },
        ],
        avoid_red_flags: ['单休', '纯电销'],
        recommended_keywords: ['项目运营', '产品运营', '方案策划'],
        target_city: '深圳',
        salary_min: 10000,
        salary_max: 16000,
        experience_tier: 'entry',
        graduation_year: '',
        major_category: 'general',
        custom_red_flags: ['电销'],
        persona_version: 1,
        source_resume_hash: r.content_hash,
        source_engine: 'local_rule',
        is_active: false,
        created_at: nowIso(),
        updated_at: nowIso(),
      }
      personas.push(np)
      r.personas_count += 1
      return {
        mode: 'local_rule',
        resume_id: resumeId,
        agent_prompt: '（在线演示模式）已模拟生成一条新画像并加入工作空间切换列表。',
        persona: np,
      }
    },

    listPersonas: async (): Promise<PersonaItem[]> => personas.map((p) => ({ ...p })),

    activatePersona: async (id: number): Promise<PersonaItem> => {
      const target = personas.find((p) => p.id === id)
      if (!target) throw new ApiError('NOT_FOUND', `未找到画像 #${id}`, 404)
      personas.forEach((p) => {
        p.is_active = p.id === id
      })
      return { ...target }
    },

    updatePersona: async (id: number, payload: PersonaSettingsPayload) => {
      const target = personas.find((p) => p.id === id)
      if (!target) throw new ApiError('NOT_FOUND', `未找到画像 #${id}`, 404)
      target.name = payload.name
      target.target_city = payload.target_city
      target.salary_min = payload.salary_min
      target.salary_max = payload.salary_max
      target.experience_tier = payload.experience_tier
      target.graduation_year = payload.graduation_year
      target.major_category = payload.major_category
      target.custom_red_flags = [...payload.custom_red_flags]
      target.persona_version += 1
      target.updated_at = nowIso()
      const counts = rescreenPersona(target)
      return { persona: { ...target }, rescreen_counts: counts }
    },

    deletePersona: async (id: number): Promise<{ deleted_id: number }> => {
      if (personas.length <= 1) {
        throw new ApiError('CANNOT_DELETE', '至少需保留 1 个画像工作空间。', 400)
      }
      const idx = personas.findIndex((p) => p.id === id)
      if (idx >= 0) {
        const wasActive = personas[idx].is_active
        personas.splice(idx, 1)
        if (wasActive && personas[0]) personas[0].is_active = true
      }
      return { deleted_id: id }
    },

    getCompanyIntel: async (companyId: number): Promise<CompanyIntelData> => {
      const c = companies.get(companyId)
      if (!c) throw new ApiError('NOT_FOUND', `未找到企业 #${companyId}`, 404)
      return { ...c }
    },

    requestCompanyIntel: async (companyId: number): Promise<CompanyIntelData> => {
      const c = companies.get(companyId)
      if (!c) throw new ApiError('NOT_FOUND', `未找到企业 #${companyId}`, 404)
      return {
        ...c,
        agent_prompt: `（在线演示模式）请对「${c.company_name}」进行三层信源公开背调并回写红黄绿灯评级。`,
      }
    },

    listTasks: async () => ({ data: [...tasks], meta: { total: tasks.length } }),

    getTaskDetail: async (taskId: number): Promise<TaskDetailData> => {
      const t = tasks.find((x) => x.id === taskId) ?? tasks[0]
      return {
        ...t,
        params: { keywords: ['AI解决方案', 'AI产品运营'], city: '深圳', demo: true },
        events: [
          {
            id: 1,
            task_id: t.id,
            step: 'seed_demo',
            level: 'info',
            message: '已初始化 12 个全脱敏演示岗位、2 套可切换画像与 1 份精改简历样本',
            created_at: t.created_at,
          },
        ],
      }
    },

    controlTask: async (taskId: number, action: 'pause' | 'resume' | 'cancel') => ({
      task_id: taskId,
      action,
      status: action === 'cancel' ? 'cancelled' : action === 'pause' ? 'paused' : 'completed',
    }),

    listBackups: async (): Promise<BackupFile[]> => [...backups],

    createBackup: async (): Promise<BackupFile> => {
      const stamp = nowIso().replace(/[-:T]/g, '').slice(0, 14)
      const bf: BackupFile = {
        filename: `job_assistant_demo_${stamp}.db`,
        size_bytes: 245760 + jobs.length * 1024,
        created_at: nowIso(),
      }
      backups.unshift(bf)
      return bf
    },

    restoreBackup: async (_filename: string) => {
      throw blockedError('在线演示模式不支持覆盖恢复数据库，可点击「立即创建本地备份」体验快照记录。', 403)
    },

    listResumeVersions: async (params?: {
      base_resume_id?: number
      job_id?: number
      status?: string
    }): Promise<ResumeVersionItem[]> =>
      resumeVersions
        .filter((v) => {
          if (params?.base_resume_id && v.base_resume_id !== params.base_resume_id) return false
          if (params?.job_id && v.job_id !== params.job_id) return false
          if (params?.status && params.status !== 'all' && v.status !== params.status) return false
          return true
        })
        .sort((a, b) => b.id - a.id)
        .map((v) => {
          const { base_text: _bt, diff: _d, ...item } = toResumeVersionDetail(v)
          return item
        }),

    getResumeVersion: async (id: number): Promise<ResumeVersionDetail> => {
      const rv = resumeVersions.find((v) => v.id === id)
      if (!rv) throw new ApiError('NOT_FOUND', `未找到简历版本 #${id}`, 404)
      return toResumeVersionDetail(rv)
    },

    tailorResume: async (payload: {
      job_id: number
      base_resume_id?: number
      persona_id?: number
      create_local_draft?: boolean
    }): Promise<TailorResumeResult> => {
      const job = jobs.find((j) => j.id === payload.job_id) ?? jobs[0]
      const comp = companies.get(job.company_id)
      const base = resumes.find((r) => r.id === payload.base_resume_id) ?? resumes[0]
      const baseText = base?.raw_text ?? DEMO_RESUME_TEXT
      const keywords = ['AI', 'Agent', '知识库', '方案', '数据', '复盘', '闭环', '手册', '宣讲'].filter((k) =>
        `${job.title} ${job.jd_text}`.includes(k)
      )
      const tailored = baseText.replace(
        '方案策划工程师（智能硬件）｜产品资料体系 · 推广数据复盘 · AI 工作流落地',
        `意向岗位：${job.title} ｜ ${keywords.slice(0, 3).join(' · ') || '方案转译 · 数据闭环'}`
      )
      const diff = computeDiff(baseText, tailored)
      const audit = computeTruthfulnessAudit(baseText, tailored)
      if (payload.create_local_draft === false) {
        return {
          mode: 'agent',
          base_resume_id: base.id,
          base_resume_name: base.name,
          job_id: job.id,
          job_title: job.title,
          company_name: comp?.company_name ?? '',
          suggested_matched_keywords: keywords,
          suggested_unmatched_gaps: ['[提示] 若 JD 涉及未做过的底层技术，请严守零编造红线勿写入简历'],
          agent_prompt: `【零编造红线】请基于原版简历针对「${comp?.company_name ?? ''} · ${job.title}」生成定制版，严禁新增原简历不存在的数字或经历。`,
          version: null,
          diff,
          truthfulness_audit: audit,
        }
      }
      const created: StoredResumeVersion = {
        id: nextVersionId++,
        base_resume_id: base.id,
        persona_id: payload.persona_id ?? activePersona().id,
        job_id: job.id,
        version_name: `${comp?.company_name ?? '示例公司'} · ${job.title}（演示初稿）`,
        target_role: job.title,
        target_company: comp?.company_name ?? '示例公司',
        tailored_text: tailored,
        change_highlights: [
          {
            section: '头部定位',
            before_hint: '方案策划工程师（智能硬件）',
            after_hint: `意向岗位：${job.title}`,
            reason: '对齐目标岗位标题与核心匹配关键词（未编造任何新增数字）。',
          },
        ],
        matched_keywords: keywords,
        unmatched_gaps: ['可打开岗位抽屉查看「入职要求对照矩阵」补齐口头面试应答'],
        truthfulness_checklist: ['全部事实与数字均源自基础简历', '已通过真实性哨兵基础核验'],
        preserve_original_layout: true,
        status: 'draft',
        source_engine: 'local_rule',
        note: '由在线演示模式本地规则生成，可切换「人工微调编辑器」尝试添加新数字触发哨兵。',
        created_at: nowIso(),
        updated_at: nowIso(),
      }
      resumeVersions.unshift(created)
      const detail = toResumeVersionDetail(created)
      return {
        mode: 'local_rule',
        base_resume_id: base.id,
        base_resume_name: base.name,
        job_id: job.id,
        job_title: job.title,
        company_name: comp?.company_name ?? '',
        suggested_matched_keywords: keywords,
        suggested_unmatched_gaps: created.unmatched_gaps,
        agent_prompt: null,
        version: detail,
        diff: detail.diff,
        truthfulness_audit: detail.truthfulness_audit,
      }
    },

    createResumeVersion: async (payload: {
      base_resume_id: number
      job_id?: number | null
      persona_id?: number | null
      version_name: string
      target_role?: string
      target_company?: string
      tailored_text: string
      status?: ResumeVersionStatus
      source_engine?: 'agent' | 'openai_compatible' | 'ollama' | 'local_rule' | 'manual'
      note?: string
    }): Promise<ResumeVersionDetail> => {
      const created: StoredResumeVersion = {
        id: nextVersionId++,
        base_resume_id: payload.base_resume_id,
        persona_id: payload.persona_id ?? activePersona().id,
        job_id: payload.job_id ?? null,
        version_name: payload.version_name,
        target_role: payload.target_role ?? '',
        target_company: payload.target_company ?? '',
        tailored_text: payload.tailored_text,
        change_highlights: [],
        matched_keywords: [],
        unmatched_gaps: [],
        truthfulness_checklist: ['已由用户手动创建并实时运行真实性哨兵核验'],
        preserve_original_layout: true,
        status: payload.status ?? 'draft',
        source_engine: payload.source_engine ?? 'manual',
        note: payload.note ?? '',
        created_at: nowIso(),
        updated_at: nowIso(),
      }
      resumeVersions.unshift(created)
      return toResumeVersionDetail(created)
    },

    updateResumeVersion: async (
      id: number,
      payload: {
        version_name: string
        target_role?: string
        target_company?: string
        tailored_text: string
        status: ResumeVersionStatus
        note?: string
      }
    ): Promise<ResumeVersionDetail> => {
      const rv = resumeVersions.find((v) => v.id === id)
      if (!rv) throw new ApiError('NOT_FOUND', `未找到简历版本 #${id}`, 404)
      rv.version_name = payload.version_name
      if (payload.target_role !== undefined) rv.target_role = payload.target_role
      if (payload.target_company !== undefined) rv.target_company = payload.target_company
      rv.tailored_text = payload.tailored_text
      rv.status = payload.status
      if (payload.note !== undefined) rv.note = payload.note
      rv.updated_at = nowIso()
      return toResumeVersionDetail(rv)
    },

    deleteResumeVersion: async (id: number): Promise<{ deleted_id: number }> => {
      const idx = resumeVersions.findIndex((v) => v.id === id)
      if (idx >= 0) resumeVersions.splice(idx, 1)
      return { deleted_id: id }
    },

    getResumeVersionPreviewUrl: (id: number, maskPii = false): string => {
      const rv = resumeVersions.find((v) => v.id === id) ?? resumeVersions[0]
      const html = buildResumeHtmlDocument(
        rv?.version_name ?? '定制简历预览',
        rv?.tailored_text ?? DEMO_TAILORED_TEXT,
        maskPii,
        false
      )
      return getOrCreateBlobUrl(`preview-${id}-${maskPii}`, html, 'text/html;charset=utf-8')
    },

    getResumeVersionExportUrl: (id: number, format: 'docx' | 'pdf', maskPii = false): string => {
      const rv = resumeVersions.find((v) => v.id === id) ?? resumeVersions[0]
      const html = buildResumeHtmlDocument(
        rv?.version_name ?? '定制简历导出',
        rv?.tailored_text ?? DEMO_TAILORED_TEXT,
        maskPii,
        format === 'pdf'
      )
      return getOrCreateBlobUrl(
        `export-${id}-${format}-${maskPii}`,
        html,
        format === 'docx' ? 'application/msword;charset=utf-8' : 'text/html;charset=utf-8'
      )
    },

    getSimilarJobsDiscovery: async (personaId?: number | null): Promise<SimilarJobsDiscoveryData> => {
      const p = (personaId ? personas.find((x) => x.id === personaId) : null) ?? activePersona()
      return {
        persona_id: p.id,
        persona_name: p.name,
        seed_job_count: jobs.filter((j) => ensureJobState(j, p.id).screen_status !== 'filtered').length,
        seed_job_highlights: ['AI 大模型解决方案售前', 'AI 产品运营（智能体）', 'B 端销售赋能（PMM）'],
        existing_keywords_count: p.recommended_keywords.length,
        families: [
          {
            family_name: '售前方案 / 技术顾问',
            category_tag: '高迁移匹配',
            match_score_hint: 88,
            source_basis: '基于「技术参数转译 + 客户演示 + AI 知识库」组合优势',
            reason: '无需底层算法研发经验，强调把技术能力翻译成客户听得懂的业务价值。',
            expected_salary_band: '13-22K',
            existing_sample_count: 2,
            new_keywords_count: 2,
            suggested_keywords: [
              { keyword: '售前解决方案', is_new: false },
              { keyword: '行业解决方案顾问', is_new: true },
              { keyword: 'AI售前支持', is_new: true },
            ],
          },
          {
            family_name: 'PMM / 销售赋能运营',
            category_tag: '稳健拓展',
            match_score_hint: 82,
            source_basis: '基于「0→1 销售推广手册 + 竞品对比」经验',
            reason: 'B 端 SaaS 和智能硬件公司普遍需要熟悉产品逻辑且擅长口径沉淀的 PMM 角色。',
            expected_salary_band: '12-18K',
            existing_sample_count: 1,
            new_keywords_count: 2,
            suggested_keywords: [
              { keyword: '产品市场经理', is_new: true },
              { keyword: '销售赋能', is_new: true },
              { keyword: 'PMM', is_new: false },
            ],
          },
        ],
        agent_prompt: '（在线演示模式）点击任意关键词即可一键写入当前画像的推荐搜索词。',
      }
    },

    applyDiscoveryKeywords: async (
      keywords: string[],
      target: 'persona' | 'auto_collect' | 'both' = 'auto_collect'
    ) => {
      const p = activePersona()
      const addedPersona: string[] = []
      const addedAuto: string[] = []
      for (const kw of keywords) {
        if ((target === 'persona' || target === 'both') && !p.recommended_keywords.includes(kw)) {
          p.recommended_keywords.push(kw)
          addedPersona.push(kw)
        }
        if ((target === 'auto_collect' || target === 'both') && !autoCollectState.keywords.includes(kw)) {
          autoCollectState.keywords.push(kw)
          autoCollectState.effective_keywords = [...autoCollectState.keywords]
          addedAuto.push(kw)
        }
      }
      return {
        added_to_persona: addedPersona,
        added_to_auto_collect: addedAuto,
        requested_keywords: keywords,
      }
    },

    attachResumeFile: async (resumeId: number, file: File, _syncText = false): Promise<ResumeItem> => {
      const r = resumes.find((x) => x.id === resumeId)
      if (!r) throw new ApiError('NOT_FOUND', `未找到简历 #${resumeId}`, 404)
      r.has_original_file = true
      r.original_file_ext = file.name.split('.').pop()?.toLowerCase() || 'docx'
      r.file_name = file.name
      r.updated_at = nowIso()
      return { ...r }
    },

    getResumeOriginalDownloadUrl: (resumeId: number): string => {
      const r = resumes.find((x) => x.id === resumeId) ?? resumes[0]
      const html = buildResumeHtmlDocument(
        r?.name ?? '基础简历原件',
        r?.raw_text ?? DEMO_RESUME_TEXT,
        false,
        false
      )
      return getOrCreateBlobUrl(`orig-resume-${resumeId}`, html, 'application/msword;charset=utf-8')
    },

    listDeliveries: async (params?: { status?: string; job_id?: number }): Promise<DeliveryListData> =>
      buildDeliveryList(params?.status, params?.job_id),

    prepareDelivery: async (payload: {
      job_id: number
      resume_version_id?: number
      greeting_message?: string
    }) => {
      const job = jobs.find((j) => j.id === payload.job_id) ?? jobs[0]
      const comp = companies.get(job.company_id)
      const exists = deliveries.some((d) => d.job_id === job.id)
      const created: StoredDelivery = {
        id: nextDeliveryId++,
        job_id: job.id,
        persona_id: activePersona().id,
        resume_version_id: payload.resume_version_id ?? resumeVersions[0]?.id ?? null,
        status: 'pending_confirm',
        greeting_message:
          payload.greeting_message ??
          comp?.icebreaker_scripts?.[0] ??
          `您好，我对「${job.title}」很感兴趣，方便进一步沟通吗？`,
        sent_at: null,
        note: '已加入待确认投递队列（在线演示模式）',
        created_at: nowIso(),
        updated_at: nowIso(),
      }
      deliveries.unshift(created)
      return {
        delivery: toDeliveryItem(created),
        layout_mode: 'demo_html_preview',
        already_delivered_warning: exists,
      }
    },

    updateDelivery: async (
      deliveryId: number,
      payload: {
        greeting_message?: string
        resume_version_id?: number
        status?: DeliveryStatus
        note?: string
      }
    ): Promise<DeliveryRecordItem> => {
      const d = deliveries.find((x) => x.id === deliveryId)
      if (!d) throw new ApiError('NOT_FOUND', `未找到投递记录 #${deliveryId}`, 404)
      if (payload.greeting_message !== undefined) d.greeting_message = payload.greeting_message
      if (payload.resume_version_id !== undefined) d.resume_version_id = payload.resume_version_id
      if (payload.status !== undefined) d.status = payload.status
      if (payload.note !== undefined) d.note = payload.note
      d.updated_at = nowIso()
      return toDeliveryItem(d)
    },

    confirmSendDelivery: async (
      deliveryId: number,
      payload: { greeting_message?: string; force_resend?: boolean }
    ) => {
      const d = deliveries.find((x) => x.id === deliveryId)
      if (!d) throw new ApiError('NOT_FOUND', `未找到投递记录 #${deliveryId}`, 404)
      if (payload.greeting_message) d.greeting_message = payload.greeting_message
      d.status = 'greeted'
      d.sent_at = nowIso()
      d.updated_at = nowIso()
      return {
        sent: true,
        message: '在线演示模式模拟发送成功（不会触碰任何真实招聘平台）。',
        error_code: null,
        recovery_action: null,
        delivery: toDeliveryItem(d),
      }
    },

    openDeliveryFolder: async (_deliveryId: number, _fileType: 'pdf' | 'docx' = 'pdf') => ({
      opened: false,
      demo_mode: true,
      message: '在线演示模式无法打开本地文件夹，请直接点击右侧 Word / PDF 预览或下载。',
    }),

    deleteDelivery: async (deliveryId: number): Promise<{ deleted_id: number }> => {
      const idx = deliveries.findIndex((d) => d.id === deliveryId)
      if (idx >= 0) deliveries.splice(idx, 1)
      return { deleted_id: deliveryId }
    },
  }
}
