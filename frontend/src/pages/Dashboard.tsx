import { useCallback, useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  Bookmark,
  BookOpen,
  Briefcase,
  Check,
  CheckCircle2,
  Columns2,
  Copy,
  Cpu,
  ExternalLink,
  Play,
  QrCode,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Timer,
  X,
} from 'lucide-react'
import {
  aiModeLabel,
  api,
  formatTime,
  taskStatusLabel,
  type AutoCollectState,
  type BossStatusData,
  type DailyRecommendState,
  type OverviewData,
  type TaskDetailData,
} from '../api/client'
import {
  DistrictDistributionChart,
  SalaryMatchQuadrantChart,
  ScreeningFunnelChart,
} from '../components/DecisionCharts'
import { JobCompareModal } from '../components/JobCompareModal'
import type { NavKey } from '../components/Layout'

const BOSS_LOGIN_URL = 'https://www.zhipin.com/web/user/'

interface DashboardProps {
  onNavigate: (page: NavKey) => void
  bossStatus: BossStatusData | null
  onRefreshBossStatus: () => void
  theme: 'dark' | 'light'
  workspaceRev: number
  onOpenJob: (jobId: number) => void
}

export function Dashboard({
  onNavigate,
  bossStatus,
  onRefreshBossStatus,
  theme,
  workspaceRev,
  onOpenJob,
}: DashboardProps) {
  const [data, setData] = useState<OverviewData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedTask, setSelectedTask] = useState<TaskDetailData | null>(null)
  const [taskLoading, setTaskLoading] = useState(false)
  const [compareTopIds, setCompareTopIds] = useState<number[] | null>(null)

  // BOSS 扫码登录直达状态
  const [launchingLogin, setLaunchingLogin] = useState(false)
  const [syncingLogin, setSyncingLogin] = useState(false)
  const [loginNotice, setLoginNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  // 安全低频自动扩样器状态
  const [autoCfg, setAutoCfg] = useState<AutoCollectState | null>(null)
  const [autoKeywordsInput, setAutoKeywordsInput] = useState('')
  const [savingAuto, setSavingAuto] = useState(false)
  const [runningAuto, setRunningAuto] = useState(false)
  const [autoNotice, setAutoNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  // 每日首次打开自动补跑 BOSS 最推荐
  const [dailyRec, setDailyRec] = useState<DailyRecommendState | null>(null)
  const [runningDaily, setRunningDaily] = useState(false)
  const [togglingDaily, setTogglingDaily] = useState(false)
  const [syncingKb, setSyncingKb] = useState(false)
  const [dailyNotice, setDailyNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)
  const [copiedDailyPrompt, setCopiedDailyPrompt] = useState(false)
  const [recalibrating, setRecalibrating] = useState(false)
  const [recalibrateNotice, setRecalibrateNotice] = useState<string | null>(null)
  const [copiedColdStart, setCopiedColdStart] = useState(false)
  const catchupAttemptedRef = useRef(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [res, ac, dr] = await Promise.all([
        api.overview(),
        api.getAutoCollect().catch(() => null),
        api.getDailyRecommend().catch(() => null),
      ])
      setData(res)
      if (ac) {
        setAutoCfg(ac)
        setAutoKeywordsInput((ac.keywords || []).join('、'))
      }
      if (dr) {
        setDailyRec(dr)
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : '加载总览数据失败')
    } finally {
      setLoading(false)
    }
  }, [])

  // 首次打开主页且当天尚未补跑时，自动静默补跑 1 次 BOSS 最推荐（严格一天最多 1 次）
  useEffect(() => {
    if (catchupAttemptedRef.current) return
    if (!dailyRec || !bossStatus?.connected) return
    if (!dailyRec.enabled || dailyRec.ran_today || dailyRec.risk_locked) return
    catchupAttemptedRef.current = true
    setRunningDaily(true)
    api
      .checkDailyRecommendCatchup()
      .then((res) => {
        setDailyRec(res.state)
        if (res.result.ran) {
          setDailyNotice({
            type: res.result.ok ? 'ok' : 'err',
            text: `开机补跑：${res.result.message}`,
          })
          if (res.result.ok) void load()
        }
      })
      .catch(() => undefined)
      .finally(() => setRunningDaily(false))
  }, [dailyRec, bossStatus?.connected, load])

  const handleApplyConservativeAuto = async () => {
    if (!autoCfg) return
    setSavingAuto(true)
    setAutoNotice(null)
    try {
      const kws = autoKeywordsInput
        .split(/[、,，\n]/)
        .map((s) => s.trim())
        .filter(Boolean)
      const updated = await api.updateAutoCollect({
        enabled: autoCfg.enabled,
        interval_min: 120,
        per_run: 15,
        daily_cap: 45,
        start_hour: 9,
        end_hour: 21,
        keywords: kws,
      })
      setAutoCfg(updated)
      setAutoNotice({
        type: 'ok',
        text: '已一键套用零浪费稳态值：每 120 分钟 / 整页 15 条 / 每日上限 45 条 / 09:00–21:00',
      })
    } catch (e) {
      setAutoNotice({
        type: 'err',
        text: e instanceof Error ? e.message : '套用保守值失败',
      })
    } finally {
      setSavingAuto(false)
    }
  }

  const handleToggleDailyRecommend = async () => {
    if (!dailyRec) return
    setTogglingDaily(true)
    try {
      const next = await api.updateDailyRecommend({
        enabled: !dailyRec.enabled,
        auto_sync_kb: dailyRec.auto_sync_kb,
      })
      setDailyRec(next)
      setDailyNotice({
        type: 'ok',
        text: next.enabled
          ? '已开启「每日首次打开自动补跑 1 次 BOSS 最推荐」'
          : '已暂停每日推荐自动补跑（仍可手动点击拉取）',
      })
    } catch (e) {
      setDailyNotice({
        type: 'err',
        text: e instanceof Error ? e.message : '切换失败',
      })
    } finally {
      setTogglingDaily(false)
    }
  }

  const handleToggleAutoSyncKb = async () => {
    if (!dailyRec) return
    setTogglingDaily(true)
    try {
      const next = await api.updateDailyRecommend({
        enabled: dailyRec.enabled,
        auto_sync_kb: !dailyRec.auto_sync_kb,
      })
      setDailyRec(next)
      setDailyNotice({
        type: 'ok',
        text: next.auto_sync_kb
          ? '已开启「推荐后自动把待补齐能力与学习方法写入知识整理插件」'
          : '已关闭自动同步知识库（仍可手动点击同步）',
      })
    } catch (e) {
      setDailyNotice({
        type: 'err',
        text: e instanceof Error ? e.message : '切换失败',
      })
    } finally {
      setTogglingDaily(false)
    }
  }

  const handleSyncBestToKb = async (jobId?: number) => {
    setSyncingKb(true)
    setDailyNotice(null)
    try {
      const res = await api.syncJobToKb(jobId)
      setDailyRec(res.state)
      setDailyNotice({
        type: res.sync_result.synced ? 'ok' : 'err',
        text: res.sync_result.synced
          ? `${res.sync_result.message}（可在「知识整理」插件右上角点「刷新」查看！）`
          : res.sync_result.message,
      })
    } catch (e) {
      setDailyNotice({
        type: 'err',
        text: e instanceof Error ? e.message : '同步到知识整理插件失败',
      })
    } finally {
      setSyncingKb(false)
    }
  }

  const handleRunDailyRecommendNow = async () => {
    setRunningDaily(true)
    setDailyNotice(null)
    try {
      const res = await api.runDailyRecommendNow()
      setDailyRec(res.state)
      setDailyNotice({
        type: res.result.ran && res.result.ok ? 'ok' : 'err',
        text: res.result.message,
      })
      if (res.result.ran && res.result.ok) {
        void load()
      }
    } catch (e) {
      setDailyNotice({
        type: 'err',
        text: e instanceof Error ? e.message : '拉取今日最推荐失败',
      })
    } finally {
      setRunningDaily(false)
    }
  }

  const handleQuickRecalibrate = async () => {
    setRecalibrating(true)
    setRecalibrateNotice(null)
    try {
      const res = await api.runRecalibrate({ sync_resume_hash: true, bump_version: true })
      setRecalibrateNotice(
        `二次校对完成（v${res.old_version} → v${res.new_version}）：新进池 +${res.diff.newly_qualified_count} / 新排除 -${res.diff.newly_filtered_count}，已同步最新简历内容哈希。`
      )
      void load()
    } catch (e) {
      setRecalibrateNotice(e instanceof Error ? e.message : '二次校对失败')
    } finally {
      setRecalibrating(false)
    }
  }

  const handleCopyColdStartPrompt = async () => {
    const prompt = data?.workspace_health?.agent_cold_start_prompt
    if (!prompt) return
    try {
      await navigator.clipboard.writeText(prompt)
      setCopiedColdStart(true)
      window.setTimeout(() => setCopiedColdStart(false), 2000)
    } catch {
      // ignore
    }
  }

  const handleCopyDailyPrompt = async () => {
    if (!dailyRec?.agent_prompt) return
    try {
      await navigator.clipboard.writeText(dailyRec.agent_prompt)
      setCopiedDailyPrompt(true)
      window.setTimeout(() => setCopiedDailyPrompt(false), 2000)
    } catch {
      // ignore clipboard restriction
    }
  }

  const handleLaunchLoginBrowser = async () => {
    setLaunchingLogin(true)
    setLoginNotice(null)
    try {
      const res = await api.launchBossLoginBrowser()
      setLoginNotice({ type: res.launched ? 'ok' : 'err', text: res.message })
      window.setTimeout(() => onRefreshBossStatus(), 1500)
    } catch (e) {
      setLoginNotice({
        type: 'err',
        text: e instanceof Error ? e.message : '启动扫码登录窗口失败',
      })
    } finally {
      setLaunchingLogin(false)
    }
  }

  const handleSyncCdpLogin = async () => {
    setSyncingLogin(true)
    setLoginNotice(null)
    try {
      const res = await api.syncBossCdpLogin()
      setLoginNotice({ type: 'ok', text: res.message })
      onRefreshBossStatus()
    } catch (e) {
      setLoginNotice({
        type: 'err',
        text: e instanceof Error ? e.message : '同步登录态失败，请确认已在弹出的窗口完成扫码',
      })
    } finally {
      setSyncingLogin(false)
    }
  }

  const handleSaveAutoCollect = async (overrideEnabled?: boolean) => {
    if (!autoCfg) return
    setSavingAuto(true)
    setAutoNotice(null)
    try {
      const kws = autoKeywordsInput
        .split(/[、,，\n]/)
        .map((s) => s.trim())
        .filter(Boolean)
      const updated = await api.updateAutoCollect({
        enabled: overrideEnabled !== undefined ? overrideEnabled : autoCfg.enabled,
        interval_min: Number(autoCfg.interval_min),
        per_run: Number(autoCfg.per_run),
        daily_cap: Number(autoCfg.daily_cap),
        start_hour: Number(autoCfg.start_hour),
        end_hour: Number(autoCfg.end_hour),
        keywords: kws,
      })
      setAutoCfg(updated)
      setAutoNotice({
        type: 'ok',
        text: updated.enabled
          ? `已开启安全低频自动扩样（每 ${updated.interval_min} 分钟随机窗口抓 ${updated.per_run} 条列表，遇风控自动停机）`
          : '已保存低频策略（当前为暂停状态）',
      })
    } catch (e) {
      setAutoNotice({
        type: 'err',
        text: e instanceof Error ? e.message : '保存低频策略失败',
      })
    } finally {
      setSavingAuto(false)
    }
  }

  const handleRunAutoNow = async () => {
    setRunningAuto(true)
    setAutoNotice(null)
    try {
      const res = await api.runAutoCollectNow()
      setAutoCfg(res.state)
      setAutoNotice({
        type: res.result.ran && res.result.ok ? 'ok' : 'err',
        text: res.result.message,
      })
      if (res.result.ran && res.result.ok) {
        void load()
      }
    } catch (e) {
      setAutoNotice({
        type: 'err',
        text: e instanceof Error ? e.message : '试跑扩样失败',
      })
    } finally {
      setRunningAuto(false)
    }
  }

  useEffect(() => {
    void load()
  }, [load, workspaceRev])

  const openTaskDetail = async (taskId: number) => {
    setTaskLoading(true)
    try {
      const detail = await api.getTaskDetail(taskId)
      setSelectedTask(detail)
    } catch (e) {
      setError(e instanceof Error ? e.message : '读取任务详情失败')
    } finally {
      setTaskLoading(false)
    }
  }

  const cards = [
    {
      label: '精选高纯度池',
      value: `${data?.qualified_jobs ?? 0} / ${data?.total_jobs ?? 0}`,
      hint: `已自动排雷 ${data?.filtered_jobs ?? 0} 个噪音岗`,
      icon: Briefcase,
      color: 'var(--info)',
      target: 'search' as NavKey,
    },
    {
      label: '绿灯安全公司',
      value: data?.qualified_green_light ?? data?.analytics?.verdict_distribution.green ?? 0,
      hint: `黄灯待核实 ${data?.analytics?.verdict_distribution.yellow ?? 0} · 红灯 ${data?.analytics?.verdict_distribution.red ?? 0}`,
      icon: ShieldCheck,
      color: 'var(--accent)',
      target: 'search' as NavKey,
    },
    {
      label: '强烈推荐岗位',
      value: data?.qualified_strong_match ?? 0,
      hint: '精选池综合分 ≥ 80',
      icon: Sparkles,
      color: 'var(--accent)',
      target: 'analysis' as NavKey,
    },
    {
      label: '已完成深度背调',
      value: data?.qualified_intel_completed ?? 0,
      hint: `含完整 JD ${data?.full_jd_jobs ?? 0} 个`,
      icon: Cpu,
      color: 'var(--warn)',
      target: 'analysis' as NavKey,
    },
    {
      label: '已收藏岗位',
      value: data?.favorite_jobs ?? 0,
      hint: '人工重点跟进',
      icon: Bookmark,
      color: 'var(--info)',
      target: 'search' as NavKey,
    },
  ]

  return (
    <div className="space-y-6 animate-rise">
      {/* 页头 */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI 协同中心</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            {data?.active_persona
              ? `当前画像：${data.active_persona.name} · 切换顶栏画像即可实时切换全部图表与排雷结果`
              : '实时本地求职数据总览 · 无外接 API 也可由 Antigravity Agent 完整驱动'}
          </p>
        </div>
        <button
          type="button"
          onClick={() => void load()}
          disabled={loading}
          className="min-h-[40px] px-4 rounded-md border flex items-center gap-2 text-sm font-medium cursor-pointer disabled:opacity-60 self-start sm:self-auto"
          style={{
            backgroundColor: 'var(--bg-surface)',
            borderColor: 'var(--border-default)',
            color: 'var(--text-primary)',
          }}
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          <span>刷新状态</span>
        </button>
      </div>

      {bossStatus && !bossStatus.connected && (
        <div
          className="p-4 rounded-lg border flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-sm"
          style={{
            backgroundColor: 'var(--warn-soft)',
            borderColor: 'rgba(245,158,11,0.35)',
            color: 'var(--warn)',
          }}
        >
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold">BOSS 直聘尚未登录</div>
              <div className="text-xs opacity-90 mt-0.5">
                {bossStatus.message || '请在本地终端执行 boss login 扫码登录后再发起真实搜岗。'}
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('search')}
            className="px-3.5 py-2 rounded-md border text-xs font-medium shrink-0 cursor-pointer self-start sm:self-auto"
            style={{
              borderColor: 'rgba(245,158,11,0.45)',
              color: 'var(--warn)',
              backgroundColor: 'transparent',
            }}
          >
            前往岗位搜索查看登录指引
          </button>
        </div>
      )}

      {error && (
        <div
          className="p-4 rounded-lg border text-sm"
          style={{
            backgroundColor: 'var(--danger-soft)',
            borderColor: 'rgba(244,63,94,0.35)',
            color: 'var(--danger)',
          }}
        >
          加载失败：{error}
        </div>
      )}

      {/* V2.3 简历变动漂移提醒横幅 */}
      {data?.workspace_health?.resume_drifted && (
        <div
          className="p-4 rounded-lg border flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-sm"
          style={{
            backgroundColor: 'var(--warn-soft)',
            borderColor: 'rgba(245,158,11,0.45)',
            color: 'var(--warn)',
          }}
        >
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold">
                检测到绑定的简历已更新（内容哈希变动 {data.workspace_health.resume_hash_indexed} → {data.workspace_health.resume_hash_current}）
              </div>
              <div className="text-xs opacity-90 mt-0.5">
                当前有 {data.workspace_health.stale_analyses_count} 条历史分析基于旧版简历生成。建议立即执行 1 秒本地二次校对，刷新全库排雷与技能覆盖度。
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              disabled={recalibrating}
              onClick={() => void handleQuickRecalibrate()}
              className="px-3.5 py-2 rounded-md text-xs font-medium cursor-pointer disabled:opacity-60"
              style={{ backgroundColor: 'var(--warn)', color: '#111827' }}
            >
              {recalibrating ? '校对中...' : '一键二次校对'}
            </button>
            <button
              type="button"
              onClick={() => onNavigate('analysis')}
              className="px-3 py-2 rounded-md border text-xs font-medium cursor-pointer"
              style={{ borderColor: 'rgba(245,158,11,0.45)', color: 'var(--warn)' }}
            >
              查看详情
            </button>
          </div>
        </div>
      )}

      {recalibrateNotice && (
        <div
          className="p-3 rounded-lg border text-xs"
          style={{
            backgroundColor: 'var(--accent-soft)',
            borderColor: 'var(--accent-border)',
            color: 'var(--accent)',
          }}
        >
          {recalibrateNotice}
        </div>
      )}

      {/* 核心遥测指标 */}
      <section className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-3.5">
        {cards.map(({ label, value, hint, icon: Icon, color, target }) => (
          <button
            key={label}
            type="button"
            onClick={() => onNavigate(target)}
            className="panel-card rounded-lg p-4 text-left transition-colors hover:border-[var(--accent-border)] cursor-pointer"
          >
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                {label}
              </span>
              <Icon className="w-4 h-4" style={{ color }} />
            </div>
            <div className="text-3xl font-bold font-mono-num tabular">{value}</div>
            <div className="text-[11px] mt-1.5" style={{ color: 'var(--text-muted)' }}>
              {hint}
            </div>
          </button>
        ))}
      </section>

      {/* V2.3 冷启动补样向导（精选池不足 15 个时弹出） */}
      {data?.workspace_health?.needs_cold_start && (
        <section
          className="panel-card rounded-lg p-5 space-y-3"
          style={{ borderColor: 'var(--accent-border)' }}
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold flex items-center gap-2">
                <Sparkles className="w-4 h-4" style={{ color: 'var(--accent)' }} />
                <span>冷启动快速补样向导</span>
                <span
                  className="px-2 py-0.5 rounded text-[11px] font-mono-num border"
                  style={{
                    backgroundColor: 'var(--warn-soft)',
                    borderColor: 'rgba(245,158,11,0.4)',
                    color: 'var(--warn)',
                  }}
                >
                  当前精选池 {data.workspace_health.qualified_count + data.workspace_health.manual_rescued_count} / 目标 {data.workspace_health.cold_start_threshold}+
                </span>
              </h2>
              <p className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>
                换简历或刚起步样本较少时，无需苦等风控低频爬虫——可通过以下 3 条零风控快车道 2 分钟扩充 20–50 个真实岗位：
              </p>
            </div>
            <div className="flex items-center gap-2 shrink-0 flex-wrap">
              <button
                type="button"
                onClick={() => onNavigate('search')}
                className="px-3.5 py-2 rounded-md text-xs font-medium cursor-pointer"
                style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
              >
                去批量粘贴 / 导入 Excel
              </button>
              <button
                type="button"
                onClick={() => void handleCopyColdStartPrompt()}
                className="px-3 py-2 rounded-md border text-xs font-medium inline-flex items-center gap-1 cursor-pointer"
                style={{
                  borderColor: 'var(--accent-border)',
                  color: 'var(--accent)',
                  backgroundColor: 'var(--accent-soft)',
                }}
              >
                {copiedColdStart ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copiedColdStart ? '已复制公网补样指令' : '复制 Agent 公网补样指令'}</span>
              </button>
            </div>
          </div>

          {data.workspace_health.boss_search_links.length > 0 && (
            <div className="flex items-center gap-2 flex-wrap text-xs pt-1">
              <span style={{ color: 'var(--text-muted)' }}>直达 BOSS 搜索页（打开后 Ctrl+A 复制整页回工作台批量拆解）：</span>
              {data.workspace_health.boss_search_links.map((lnk) => (
                <a
                  key={lnk.keyword}
                  href={lnk.url}
                  target="_blank"
                  rel="noreferrer"
                  className="px-2.5 py-1 rounded border inline-flex items-center gap-1 hover:border-[var(--accent-border)]"
                  style={{
                    backgroundColor: 'var(--bg-surface-elevated)',
                    borderColor: 'var(--border-default)',
                    color: 'var(--info)',
                  }}
                >
                  <span>{lnk.keyword} · {lnk.city}</span>
                  <ExternalLink className="w-3 h-3" />
                </a>
              ))}
            </div>
          )}
        </section>
      )}

      {/* 主页直达：BOSS 扫码登录 + 安全低频自动扩样器 */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* 左卡：BOSS 官方扫码登录直达 */}
        <div className="panel-card rounded-lg p-5 lg:col-span-5 flex flex-col justify-between gap-3.5">
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-2">
                <QrCode className="w-4 h-4" style={{ color: 'var(--accent)' }} />
                <h2 className="text-base font-semibold">BOSS 官方扫码登录入口</h2>
              </div>
              <span
                className="px-2 py-0.5 rounded text-[11px] font-medium border"
                style={{
                  backgroundColor: bossStatus?.connected
                    ? 'var(--accent-soft)'
                    : 'var(--warn-soft)',
                  borderColor: bossStatus?.connected
                    ? 'var(--accent-border)'
                    : 'rgba(245,158,11,0.35)',
                  color: bossStatus?.connected ? 'var(--accent)' : 'var(--warn)',
                }}
              >
                {bossStatus?.connected ? '登录态可用' : '待扫码登录'}
              </span>
            </div>

            <div className="text-xs space-y-1.5 leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
              <div>
                官方扫码链接：{' '}
                <a
                  href={BOSS_LOGIN_URL}
                  target="_blank"
                  rel="noreferrer"
                  className="font-mono-num inline-flex items-center gap-1 underline decoration-dotted"
                  style={{ color: 'var(--info)' }}
                >
                  <span>{BOSS_LOGIN_URL}</span>
                  <ExternalLink className="w-3 h-3" />
                </a>
              </div>
              <div className="flex flex-wrap gap-1.5 text-[11px]">
                <span className="panel-subtle px-2 py-0.5 rounded">
                  CDP 窗口：{bossStatus?.cdp_available ? '已开启' : '未开启'}
                </span>
                {bossStatus?.risk_lock?.risk_locked && (
                  <span
                    className="px-2 py-0.5 rounded border"
                    style={{
                      backgroundColor: 'var(--warn-soft)',
                      borderColor: 'rgba(245,158,11,0.4)',
                      color: 'var(--warn)',
                    }}
                  >
                    风控锁存在（code {bossStatus.risk_lock.platform_code ?? '?'}）
                  </span>
                )}
              </div>
              <p className="text-[11px]" style={{ color: 'var(--text-muted)' }}>
                建议点下方按钮弹出<strong>无代理专用 Chrome 窗口</strong>扫码（自动绕开本机代理，避免卡在“加载中”）；扫码后再点「同步登录态」安全写入本地加密会话。
              </p>
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex items-center gap-2 flex-wrap">
              <button
                type="button"
                disabled={launchingLogin}
                onClick={() => void handleLaunchLoginBrowser()}
                className="px-3.5 py-2 rounded-md text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
                style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
              >
                <QrCode className="w-3.5 h-3.5" />
                <span>{launchingLogin ? '正在启动...' : '打开无代理扫码登录窗口'}</span>
              </button>
              <button
                type="button"
                disabled={syncingLogin}
                onClick={() => void handleSyncCdpLogin()}
                className="px-3.5 py-2 rounded-md border text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
                style={{
                  borderColor: 'var(--accent-border)',
                  color: 'var(--accent)',
                  backgroundColor: 'var(--accent-soft)',
                }}
              >
                <RefreshCw className={`w-3.5 h-3.5 ${syncingLogin ? 'animate-spin' : ''}`} />
                <span>{syncingLogin ? '同步中...' : '扫码完成 · 同步登录态'}</span>
              </button>
            </div>
            {loginNotice && (
              <div
                className="p-2.5 rounded border text-xs leading-relaxed"
                style={{
                  backgroundColor:
                    loginNotice.type === 'ok' ? 'var(--accent-soft)' : 'var(--warn-soft)',
                  borderColor:
                    loginNotice.type === 'ok'
                      ? 'var(--accent-border)'
                      : 'rgba(245,158,11,0.4)',
                  color: loginNotice.type === 'ok' ? 'var(--accent)' : 'var(--warn)',
                }}
              >
                {loginNotice.text}
              </div>
            )}
          </div>
        </div>

        {/* 右卡：安全低频自动扩样器 */}
        <div className="panel-card rounded-lg p-5 lg:col-span-7 flex flex-col justify-between gap-3">
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-2">
                <Timer className="w-4 h-4" style={{ color: 'var(--info)' }} />
                <h2 className="text-base font-semibold">安全低频自动扩样器</h2>
              </div>
              {autoCfg && (
                <button
                  type="button"
                  disabled={savingAuto}
                  onClick={() => void handleSaveAutoCollect(!autoCfg.enabled)}
                  className="px-3 py-1 rounded-full text-xs font-medium border cursor-pointer disabled:opacity-60"
                  style={{
                    backgroundColor: autoCfg.enabled
                      ? 'var(--accent-soft)'
                      : 'var(--bg-surface-elevated)',
                    borderColor: autoCfg.enabled
                      ? 'var(--accent-border)'
                      : 'var(--border-default)',
                    color: autoCfg.enabled ? 'var(--accent)' : 'var(--text-secondary)',
                  }}
                >
                  {autoCfg.enabled ? '● 自动扩样已开启（点击暂停）' : '○ 已暂停（点击开启）'}
                </button>
              )}
            </div>

            <div className="flex items-center gap-2 flex-wrap text-[11px]">
              {autoCfg?.risk_assessment && (
                <span
                  className="px-2 py-0.5 rounded border font-semibold"
                  style={{
                    backgroundColor:
                      autoCfg.risk_assessment.level === 'green'
                        ? 'var(--accent-soft)'
                        : autoCfg.risk_assessment.level === 'red'
                          ? 'var(--danger-soft)'
                          : 'var(--warn-soft)',
                    borderColor:
                      autoCfg.risk_assessment.level === 'green'
                        ? 'var(--accent-border)'
                        : autoCfg.risk_assessment.level === 'red'
                          ? 'rgba(244,63,94,0.35)'
                          : 'rgba(245,158,11,0.4)',
                    color:
                      autoCfg.risk_assessment.level === 'green'
                        ? 'var(--accent)'
                        : autoCfg.risk_assessment.level === 'red'
                          ? 'var(--danger)'
                          : 'var(--warn)',
                  }}
                >
                  风险自评：{autoCfg.risk_assessment.label}
                  {autoCfg.risk_assessment.est_daily_requests > 0
                    ? `（约 ${autoCfg.risk_assessment.est_daily_requests} 次/天）`
                    : ''}
                </span>
              )}
              {autoCfg && (
                <span className="panel-subtle px-2 py-0.5 rounded font-mono-num">
                  今日已扩样 {autoCfg.today_count} / {autoCfg.daily_cap} 条
                </span>
              )}
              {autoCfg?.next_keyword && (
                <span className="panel-subtle px-2 py-0.5 rounded">
                  下一轮：{autoCfg.next_keyword}
                </span>
              )}
              {autoCfg?.next_run_at && (
                <span className="panel-subtle px-2 py-0.5 rounded font-mono-num" style={{ color: 'var(--accent)' }}>
                  预计：{autoCfg.next_run_at.slice(11, 16)}
                </span>
              )}
            </div>

            {autoCfg?.risk_assessment && (
              <div
                className="p-2 rounded border text-[11px] flex items-center justify-between gap-2 flex-wrap"
                style={{
                  backgroundColor: 'var(--bg-canvas)',
                  borderColor: 'var(--border-default)',
                  color: 'var(--text-secondary)',
                }}
              >
                <span>{autoCfg.risk_assessment.recommendation}</span>
                {autoCfg.risk_assessment.level !== 'green' && (
                  <button
                    type="button"
                    disabled={savingAuto}
                    onClick={() => void handleApplyConservativeAuto()}
                    className="px-2 py-0.5 rounded border font-medium cursor-pointer shrink-0"
                    style={{
                      borderColor: 'var(--accent-border)',
                      color: 'var(--accent)',
                      backgroundColor: 'var(--accent-soft)',
                    }}
                  >
                    一键套用零浪费稳态值
                  </button>
                )}
              </div>
            )}

            {autoCfg && (
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 text-xs">
                <label className="space-y-1">
                  <span style={{ color: 'var(--text-muted)' }}>间隔(分钟)</span>
                  <input
                    type="number"
                    min={30}
                    max={720}
                    value={autoCfg.interval_min}
                    onChange={(e) =>
                      setAutoCfg({ ...autoCfg, interval_min: Number(e.target.value) })
                    }
                    className="input-field w-full rounded px-2 py-1.5 tabular"
                  />
                </label>
                <label className="space-y-1">
                  <span style={{ color: 'var(--text-muted)' }}>单轮条数</span>
                  <input
                    type="number"
                    min={1}
                    max={30}
                    value={autoCfg.per_run}
                    onChange={(e) =>
                      setAutoCfg({ ...autoCfg, per_run: Number(e.target.value) })
                    }
                    className="input-field w-full rounded px-2 py-1.5 tabular"
                  />
                </label>
                <label className="space-y-1">
                  <span style={{ color: 'var(--text-muted)' }}>每日上限</span>
                  <input
                    type="number"
                    min={5}
                    max={120}
                    value={autoCfg.daily_cap}
                    onChange={(e) =>
                      setAutoCfg({ ...autoCfg, daily_cap: Number(e.target.value) })
                    }
                    className="input-field w-full rounded px-2 py-1.5 tabular"
                  />
                </label>
                <label className="space-y-1">
                  <span style={{ color: 'var(--text-muted)' }}>开始时</span>
                  <input
                    type="number"
                    min={0}
                    max={23}
                    value={autoCfg.start_hour}
                    onChange={(e) =>
                      setAutoCfg({ ...autoCfg, start_hour: Number(e.target.value) })
                    }
                    className="input-field w-full rounded px-2 py-1.5 tabular"
                  />
                </label>
                <label className="space-y-1">
                  <span style={{ color: 'var(--text-muted)' }}>结束时</span>
                  <input
                    type="number"
                    min={1}
                    max={24}
                    value={autoCfg.end_hour}
                    onChange={(e) =>
                      setAutoCfg({ ...autoCfg, end_hour: Number(e.target.value) })
                    }
                    className="input-field w-full rounded px-2 py-1.5 tabular"
                  />
                </label>
                <label className="space-y-1 col-span-2 sm:col-span-5">
                  <span style={{ color: 'var(--text-muted)' }}>
                    轮询关键词（顿号/逗号分隔；留空自动沿用当前画像推荐词：
                    {autoCfg.effective_keywords.slice(0, 4).join('、')}）
                  </span>
                  <input
                    type="text"
                    value={autoKeywordsInput}
                    onChange={(e) => setAutoKeywordsInput(e.target.value)}
                    placeholder="留空自动轮询当前激活画像推荐的关键词"
                    className="input-field w-full rounded px-2.5 py-1.5"
                  />
                </label>
              </div>
            )}
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={savingAuto || !autoCfg}
                  onClick={() => void handleSaveAutoCollect()}
                  className="px-3.5 py-1.5 rounded-md border text-xs font-medium cursor-pointer disabled:opacity-60"
                  style={{
                    borderColor: 'var(--border-default)',
                    color: 'var(--text-primary)',
                    backgroundColor: 'var(--bg-surface-elevated)',
                  }}
                >
                  {savingAuto ? '保存中...' : '保存低频策略'}
                </button>
                <button
                  type="button"
                  disabled={runningAuto || !autoCfg}
                  onClick={() => void handleRunAutoNow()}
                  className="px-3.5 py-1.5 rounded-md text-xs font-medium inline-flex items-center gap-1 cursor-pointer disabled:opacity-60"
                  style={{ backgroundColor: 'var(--info)', color: '#ffffff' }}
                >
                  <Play className="w-3 h-3" />
                  <span>{runningAuto ? '安全执行中...' : '安全试跑 1 轮'}</span>
                </button>
              </div>
              {autoCfg?.last_run_at && (
                <span className="text-[11px] font-mono-num" style={{ color: 'var(--text-muted)' }}>
                  上次：{autoCfg.last_run_at}
                </span>
              )}
            </div>
            {(autoNotice || autoCfg?.last_status) && (
              <div
                className="p-2 rounded border text-[11px] leading-relaxed"
                style={{
                  backgroundColor:
                    autoNotice?.type === 'err' ? 'var(--warn-soft)' : 'var(--bg-surface-elevated)',
                  borderColor:
                    autoNotice?.type === 'err'
                      ? 'rgba(245,158,11,0.4)'
                      : 'var(--border-default)',
                  color: autoNotice?.type === 'err' ? 'var(--warn)' : 'var(--text-secondary)',
                }}
              >
                {autoNotice ? autoNotice.text : autoCfg?.last_status}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* 每日一次 · 开机自动补跑 BOSS 最推荐精选与深评 */}
      <section className="panel-card rounded-lg p-5 space-y-3.5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 flex-wrap">
            <Sparkles className="w-4 h-4" style={{ color: 'var(--accent)' }} />
            <h2 className="text-base font-semibold">每日一次 · BOSS 今日最推荐精选与深评</h2>
            <span
              className="px-2 py-0.5 rounded text-[11px] font-medium border"
              style={{
                backgroundColor: dailyRec?.ran_today
                  ? 'var(--accent-soft)'
                  : 'var(--bg-surface-elevated)',
                borderColor: dailyRec?.ran_today
                  ? 'var(--accent-border)'
                  : 'var(--border-default)',
                color: dailyRec?.ran_today ? 'var(--accent)' : 'var(--text-secondary)',
              }}
            >
              {dailyRec?.ran_today ? `今日已完成（${dailyRec.last_date}）` : '今日待首次补跑'}
            </span>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {dailyRec && (
              <button
                type="button"
                disabled={togglingDaily}
                onClick={() => void handleToggleDailyRecommend()}
                className="px-3 py-1.5 rounded-full text-xs border cursor-pointer disabled:opacity-60"
                style={{
                  borderColor: dailyRec.enabled
                    ? 'var(--accent-border)'
                    : 'var(--border-default)',
                  color: dailyRec.enabled ? 'var(--accent)' : 'var(--text-secondary)',
                  backgroundColor: dailyRec.enabled
                    ? 'var(--accent-soft)'
                    : 'transparent',
                }}
              >
                {dailyRec.enabled ? '● 开机自动补跑已开' : '○ 自动补跑已关'}
              </button>
            )}
            {dailyRec && (
              <button
                type="button"
                disabled={togglingDaily}
                onClick={() => void handleToggleAutoSyncKb()}
                className="px-3 py-1.5 rounded-full text-xs border cursor-pointer disabled:opacity-60"
                style={{
                  borderColor: dailyRec.auto_sync_kb
                    ? 'var(--accent-border)'
                    : 'var(--border-default)',
                  color: dailyRec.auto_sync_kb ? 'var(--info)' : 'var(--text-secondary)',
                  backgroundColor: dailyRec.auto_sync_kb
                    ? 'var(--info-soft)'
                    : 'transparent',
                }}
              >
                {dailyRec.auto_sync_kb ? '● 自动同步知识整理' : '○ 自动同步已关'}
              </button>
            )}
            <button
              type="button"
              disabled={syncingKb || (dailyRec !== null && dailyRec.kb_available === false)}
              onClick={() => void handleSyncBestToKb(undefined)}
              className="px-3 py-1.5 rounded-md border text-xs font-medium inline-flex items-center gap-1 cursor-pointer disabled:opacity-60"
              style={{
                borderColor: 'var(--border-default)',
                color: 'var(--info)',
                backgroundColor: 'var(--info-soft)',
              }}
            >
              <BookOpen className="w-3.5 h-3.5" />
              <span>{syncingKb ? '同步中...' : '同步最佳岗位学习卡到知识库'}</span>
            </button>
            <button
              type="button"
              disabled={runningDaily}
              onClick={() => void handleRunDailyRecommendNow()}
              className="px-3.5 py-1.5 rounded-md text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
              style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
            >
              <RefreshCw className={`w-3.5 h-3.5 ${runningDaily ? 'animate-spin' : ''}`} />
              <span>{runningDaily ? '正在拉取...' : '立即拉取今日推荐'}</span>
            </button>
            {dailyRec?.agent_prompt && (
              <button
                type="button"
                onClick={() => void handleCopyDailyPrompt()}
                className="px-3 py-1.5 rounded-md border text-xs font-medium inline-flex items-center gap-1 cursor-pointer"
                style={{
                  borderColor: 'var(--accent-border)',
                  color: 'var(--accent)',
                  backgroundColor: 'var(--accent-soft)',
                }}
              >
                {copiedDailyPrompt ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                <span>
                  {copiedDailyPrompt
                    ? '已复制深评指令'
                    : `一键复制今日深评指令（${dailyRec.pending_deep_eval_count} 待评）`}
                </span>
              </button>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11px]" style={{ color: 'var(--text-muted)' }}>
          <span className="panel-subtle px-2 py-0.5 rounded">
            极低风控（每天最多 1 次列表 · 不拉详情 · 关机次日不连发补抓）
          </span>
          {dailyRec && dailyRec.total_fetched > 0 && (
            <span className="panel-subtle px-2 py-0.5 rounded font-mono-num">
              今日漏斗：拉取 {dailyRec.total_fetched} → 排雷拦掉 {dailyRec.filtered_count} → 精选 {dailyRec.qualified_count}
            </span>
          )}
          {dailyRec?.last_run_at && (
            <span className="font-mono-num">上次：{dailyRec.last_run_at}</span>
          )}
          {dailyRec?.last_kb_sync_summary && (
            <span className="panel-subtle px-2 py-0.5 rounded" style={{ color: 'var(--info)' }}>
              知识库：{dailyRec.last_kb_sync_summary}
            </span>
          )}
        </div>

        {(dailyNotice || dailyRec?.last_status) && (
          <div
            className="p-2.5 rounded border text-xs"
            style={{
              backgroundColor:
                dailyNotice?.type === 'err' ? 'var(--warn-soft)' : 'var(--bg-surface-elevated)',
              borderColor:
                dailyNotice?.type === 'err' ? 'rgba(245,158,11,0.4)' : 'var(--border-default)',
              color: dailyNotice?.type === 'err' ? 'var(--warn)' : 'var(--text-secondary)',
            }}
          >
            {dailyNotice ? dailyNotice.text : dailyRec?.last_status}
          </div>
        )}

        {dailyRec && dailyRec.today_jobs.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {dailyRec.today_jobs.slice(0, 3).map((j) => (
              <div
                key={j.job_id}
                className="panel-subtle rounded-lg p-3.5 flex flex-col justify-between gap-2.5 text-xs"
              >
                <div className="space-y-1.5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-bold text-sm truncate">{j.title}</div>
                      <div className="truncate mt-0.5" style={{ color: 'var(--text-secondary)' }}>
                        {j.company_name} · {j.city}
                        {j.district ? `·${j.district}` : ''}
                      </div>
                    </div>
                    <span className="font-mono-num font-bold shrink-0" style={{ color: 'var(--accent)' }}>
                      {j.salary_raw || '面议'}
                    </span>
                  </div>

                  <div className="flex flex-wrap gap-1 text-[10px]">
                    {j.verdict_light && (
                      <span
                        className="px-1.5 py-0.5 rounded border font-medium"
                        style={{
                          borderColor:
                            j.verdict_light === 'green'
                              ? 'var(--accent-border)'
                              : j.verdict_light === 'red'
                                ? 'rgba(244,63,94,0.35)'
                                : 'rgba(245,158,11,0.35)',
                          color:
                            j.verdict_light === 'green'
                              ? 'var(--accent)'
                              : j.verdict_light === 'red'
                                ? 'var(--danger)'
                                : 'var(--warn)',
                        }}
                      >
                        {j.verdict_light === 'green'
                          ? '绿灯背调'
                          : j.verdict_light === 'red'
                            ? '红灯预警'
                            : '黄灯待核实'}
                      </span>
                    )}
                    <span className="px-1.5 py-0.5 rounded border font-mono-num" style={{ borderColor: 'var(--border-default)' }}>
                      {j.total_score !== null ? `评分 ${j.total_score.toFixed(1)}` : '待深度评估'}
                    </span>
                    <span className="px-1.5 py-0.5 rounded border" style={{ borderColor: 'var(--border-default)' }}>
                      {j.experience || '不限'}/{j.education || '不限'}
                    </span>
                  </div>

                  {j.summary ? (
                    <p className="line-clamp-2 leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                      {j.summary}
                    </p>
                  ) : (
                    <p style={{ color: 'var(--text-muted)' }}>
                      已通过当前画像排雷漏斗，点上方「一键复制今日深评指令」发给 Agent 即可补齐公司背调与五维详评。
                    </p>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => onOpenJob(j.job_id)}
                    className="flex-1 py-1.5 rounded border font-medium inline-flex items-center justify-center gap-1 cursor-pointer"
                    style={{
                      borderColor: 'var(--accent-border)',
                      color: 'var(--accent)',
                      backgroundColor: 'var(--accent-soft)',
                    }}
                  >
                    <span>打开 4-Tab 档案详看</span>
                    <ArrowRight className="w-3 h-3" />
                  </button>
                  {j.total_score !== null && (
                    <button
                      type="button"
                      disabled={syncingKb}
                      onClick={() => void handleSyncBestToKb(j.job_id)}
                      className="px-2.5 py-1.5 rounded border font-medium inline-flex items-center gap-1 cursor-pointer disabled:opacity-60 shrink-0"
                      style={{
                        borderColor: 'var(--border-default)',
                        color: 'var(--info)',
                        backgroundColor: 'var(--info-soft)',
                      }}
                    >
                      <BookOpen className="w-3 h-3" />
                      <span>同步能力卡</span>
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="text-xs py-2" style={{ color: 'var(--text-muted)' }}>
            尚未拉取今日推荐。只要保持「开机自动补跑已开」，以后每天你**首次打开工作台**时会自动静默抓 1 次 BOSS 个性化推荐并过排雷漏斗；现在也可以点右上角「立即拉取今日推荐」体验。
          </div>
        )}
      </section>

      {/* 决策级可视化大屏（V1.5 Step 3） */}
      {data?.analytics && (
        <section className="grid grid-cols-1 xl:grid-cols-12 gap-5">
          {/* 薪资 × 匹配度黄金象限散点图 */}
          <div className="panel-card rounded-lg p-5 xl:col-span-7 flex flex-col gap-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold">薪资 × 匹配度黄金象限</h2>
                <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
                  点击任意气泡直开 4-Tab 情报档案；大气泡表示已补齐完整 JD
                </p>
              </div>
              {data.analytics.top_picks.length >= 2 && (
                <button
                  type="button"
                  onClick={() =>
                    setCompareTopIds(
                      data.analytics!.top_picks.slice(0, 3).map((p) => p.job_id)
                    )
                  }
                  className="px-3 py-1.5 rounded-md border text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer self-start sm:self-auto"
                  style={{
                    backgroundColor: 'var(--accent-soft)',
                    borderColor: 'var(--accent-border)',
                    color: 'var(--accent)',
                  }}
                >
                  <Columns2 className="w-3.5 h-3.5" />
                  <span>对比 Top 3 绿灯高分岗</span>
                </button>
              )}
            </div>

            {data.analytics.quadrant_points.length > 0 ? (
              <SalaryMatchQuadrantChart
                points={data.analytics.quadrant_points}
                salaryMin={data.profile_summary.salary_min}
                salaryMax={data.profile_summary.salary_max}
                theme={theme}
                onSelectJob={onOpenJob}
              />
            ) : (
              <div className="py-16 text-center text-xs" style={{ color: 'var(--text-muted)' }}>
                暂无已完成评分的精选岗位
              </div>
            )}

            {/* Top 5 快捷入口条 */}
            {data.analytics.top_picks.length > 0 && (
              <div
                className="pt-3 border-t flex flex-wrap gap-2 text-[11px]"
                style={{ borderColor: 'var(--border-default)' }}
              >
                <span className="self-center" style={{ color: 'var(--text-muted)' }}>
                  优先跟进：
                </span>
                {data.analytics.top_picks.map((pick) => (
                  <button
                    key={pick.job_id}
                    type="button"
                    onClick={() => onOpenJob(pick.job_id)}
                    className="px-2.5 py-1 rounded border cursor-pointer hover:border-[var(--accent-border)] inline-flex items-center gap-1.5"
                    style={{
                      backgroundColor: 'var(--bg-surface-elevated)',
                      borderColor: 'var(--border-default)',
                    }}
                  >
                    <span
                      className="w-1.5 h-1.5 rounded-full shrink-0"
                      style={{
                        backgroundColor:
                          pick.verdict_light === 'green'
                            ? 'var(--accent)'
                            : pick.verdict_light === 'red'
                              ? 'var(--danger)'
                              : 'var(--warn)',
                      }}
                    />
                    <span className="font-medium">{pick.company_name}</span>
                    <span className="font-mono-num" style={{ color: 'var(--accent)' }}>
                      {pick.total_score.toFixed(1)}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* 右侧：排雷转化漏斗 + 深圳区域与背调分布 */}
          <div className="xl:col-span-5 flex flex-col gap-5">
            <div className="panel-card rounded-lg p-5 space-y-2">
              <h2 className="text-base font-semibold">自动排雷转化漏斗</h2>
              <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
                用硬规则与全网背调把海量噪音收口到高纯度绿灯名单
              </p>
              <ScreeningFunnelChart data={data.analytics.funnel} theme={theme} />
            </div>

            <div className="panel-card rounded-lg p-5 space-y-2.5">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <h2 className="text-sm font-semibold">精选池深圳区域与红黄绿灯分布</h2>
                <div className="flex items-center gap-1.5 text-[11px] font-mono-num">
                  <span style={{ color: 'var(--accent)' }}>
                    绿 {data.analytics.verdict_distribution.green}
                  </span>
                  <span style={{ color: 'var(--warn)' }}>
                    黄 {data.analytics.verdict_distribution.yellow}
                  </span>
                  <span style={{ color: 'var(--danger)' }}>
                    红 {data.analytics.verdict_distribution.red}
                  </span>
                </div>
              </div>
              <DistrictDistributionChart
                data={data.analytics.district_distribution}
                theme={theme}
              />
            </div>
          </div>
        </section>
      )}

      {/* 双栏核心状态 */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* AI 引擎模式 */}
        <div className="panel-card rounded-lg p-5 lg:col-span-7 flex flex-col justify-between gap-4">
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4" style={{ color: 'var(--accent)' }} />
                <h2 className="text-base font-semibold">当前 AI 引擎模式</h2>
              </div>
              <span
                className="px-2.5 py-0.5 rounded text-xs font-medium border"
                style={{
                  backgroundColor: 'var(--accent-soft)',
                  borderColor: 'var(--accent-border)',
                  color: 'var(--accent)',
                }}
              >
                {aiModeLabel(data?.ai_mode)}
              </span>
            </div>

            {data?.ai_mode === 'agent' || !data ? (
              <div className="text-sm space-y-2" style={{ color: 'var(--text-secondary)' }}>
                <p>
                  当前运行在 <strong>默认 Agent 协同模式</strong>，无需填写任何付费 API Key
                  即可使用完整功能：
                </p>
                <ol className="list-decimal list-inside space-y-1 text-xs leading-relaxed">
                  <li>在岗位搜索页发起真实 BOSS 搜索，或在 Antigravity 对话中由 Agent 搜岗；</li>
                  <li>结构化分析报告写入本地 SQLite（WAL 模式）单一数据源；</li>
                  <li>在本工作台筛选、收藏、查看五维评分图与管理数据备份。</li>
                </ol>
              </div>
            ) : (
              <div className="text-sm space-y-2" style={{ color: 'var(--text-secondary)' }}>
                <p>
                  已切换至 <strong>{aiModeLabel(data.ai_mode)}</strong> 模式。
                  {data.has_api_key
                    ? '本地已保存 API Key（界面仅显示脱敏掩码）。'
                    : '尚未配置 API Key，请前往系统设置补全。'}
                </p>
              </div>
            )}
          </div>

          <div
            className="pt-3 border-t flex items-center justify-between gap-3 flex-wrap text-xs"
            style={{ borderColor: 'var(--border-default)' }}
          >
            <span style={{ color: 'var(--text-muted)' }}>
              {data?.active_persona
                ? `当前激活画像：${data.active_persona.name}（简历 ${data.resumes_count} 份）`
                : `尚未生成优势能力画像（已上传简历 ${data?.resumes_count ?? 0} 份），建议先上传简历提炼优势`}
            </span>
            <button
              type="button"
              onClick={() => onNavigate('analysis')}
              className="inline-flex items-center gap-1 font-medium cursor-pointer"
              style={{ color: 'var(--accent)' }}
            >
              <span>{data?.active_persona ? '管理画像与分析' : '去上传简历'}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* 个人求职档案快照 */}
        <div className="panel-card rounded-lg p-5 lg:col-span-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">求职档案快照</h2>
            <span
              className="text-[11px] font-mono-num px-2 py-0.5 rounded border"
              style={{
                borderColor: 'var(--border-default)',
                color: 'var(--text-muted)',
              }}
            >
              v{data?.profile_summary.profile_version ?? 1}
            </span>
          </div>

          {data && (
            <dl className="grid grid-cols-2 gap-y-2.5 gap-x-3 text-xs">
              <div>
                <dt style={{ color: 'var(--text-muted)' }}>目标城市</dt>
                <dd className="font-medium mt-0.5">{data.profile_summary.target_city}</dd>
              </div>
              <div>
                <dt style={{ color: 'var(--text-muted)' }}>期望薪资</dt>
                <dd className="font-medium font-mono-num mt-0.5">
                  {data.profile_summary.salary_min.toLocaleString()}–
                  {data.profile_summary.salary_max.toLocaleString()} 元/月
                </dd>
              </div>
              <div>
                <dt style={{ color: 'var(--text-muted)' }}>当前背景</dt>
                <dd className="font-medium mt-0.5">{data.profile_summary.current_role}</dd>
              </div>
              <div>
                <dt style={{ color: 'var(--text-muted)' }}>学历 / 专业</dt>
                <dd className="font-medium mt-0.5">{data.profile_summary.education}</dd>
              </div>
              <div className="col-span-2">
                <dt style={{ color: 'var(--text-muted)' }}>目标方向</dt>
                <dd className="flex flex-wrap gap-1.5 mt-1.5">
                  {data.profile_summary.target_directions.map((dir) => (
                    <span
                      key={dir}
                      className="px-2 py-0.5 rounded text-[11px] border"
                      style={{
                        backgroundColor: 'var(--bg-surface-elevated)',
                        borderColor: 'var(--border-default)',
                        color: 'var(--text-secondary)',
                      }}
                    >
                      {dir}
                    </span>
                  ))}
                </dd>
              </div>
            </dl>
          )}
        </div>
      </section>

      {/* 最近任务记录 */}
      <section className="panel-card rounded-lg p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold">最近任务轨迹</h2>
          <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
            点击任意记录查看完整 SSE 事件日志
          </span>
        </div>

        {data && data.recent_tasks.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr
                  className="text-xs border-b text-left"
                  style={{
                    borderColor: 'var(--border-default)',
                    color: 'var(--text-muted)',
                  }}
                >
                  <th className="py-2 pr-4 font-medium">任务 ID</th>
                  <th className="py-2 pr-4 font-medium">类型</th>
                  <th className="py-2 pr-4 font-medium">状态</th>
                  <th className="py-2 pr-4 font-medium">进度</th>
                  <th className="py-2 pr-4 font-medium">错误码</th>
                  <th className="py-2 font-medium">创建时间</th>
                </tr>
              </thead>
              <tbody>
                {data.recent_tasks.map((task) => (
                  <tr
                    key={task.id}
                    onClick={() => void openTaskDetail(task.id)}
                    className="border-b last:border-b-0 cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
                    style={{ borderColor: 'var(--border-default)' }}
                  >
                    <td className="py-2.5 pr-4 font-mono-num">#{task.id}</td>
                    <td className="py-2.5 pr-4">{task.task_type}</td>
                    <td className="py-2.5 pr-4 text-xs">{taskStatusLabel(task.status)}</td>
                    <td className="py-2.5 pr-4 font-mono-num">
                      {task.processed_count}/{task.total_count}
                    </td>
                    <td className="py-2.5 pr-4 font-mono-num text-xs" style={{ color: 'var(--danger)' }}>
                      {task.error_code ?? '—'}
                    </td>
                    <td className="py-2.5 text-xs" style={{ color: 'var(--text-muted)' }}>
                      {formatTime(task.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div
            className="rounded-md border border-dashed p-8 text-center text-sm space-y-2"
            style={{ borderColor: 'var(--border-strong)', color: 'var(--text-secondary)' }}
          >
            <CheckCircle2
              className="w-6 h-6 mx-auto opacity-60"
              style={{ color: 'var(--accent)' }}
            />
            <p className="font-medium">尚无任务记录</p>
            <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
              在“岗位搜索”页面发起真实搜索任务后，每一步真实执行记录都会在此落库可查。
            </p>
          </div>
        )}
      </section>

      {/* 任务事件弹窗 */}
      {(selectedTask || taskLoading) && (
        <div
          className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="panel-card rounded-lg max-w-2xl w-full max-h-[80vh] flex flex-col">
            <div
              className="p-4 border-b flex items-center justify-between"
              style={{ borderColor: 'var(--border-default)' }}
            >
              <div>
                <h3 className="text-base font-bold">
                  {selectedTask ? `任务 #${selectedTask.id} 执行日志` : '加载中...'}
                </h3>
                {selectedTask && (
                  <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
                    状态：{taskStatusLabel(selectedTask.status)} · 进度：
                    {selectedTask.processed_count}/{selectedTask.total_count}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => setSelectedTask(null)}
                className="p-1.5 rounded-md cursor-pointer"
                style={{ color: 'var(--text-secondary)' }}
                aria-label="关闭弹窗"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-4 overflow-y-auto space-y-2 text-xs">
              {taskLoading ? (
                <p style={{ color: 'var(--text-muted)' }}>正在读取事件日志...</p>
              ) : selectedTask && selectedTask.events.length > 0 ? (
                selectedTask.events.map((ev, idx) => (
                  <div
                    key={ev.id ?? idx}
                    className="panel-subtle rounded-md p-2.5 flex items-start justify-between gap-3"
                  >
                    <div className="space-y-0.5 min-w-0">
                      <div className="font-mono-num font-semibold" style={{
                        color:
                          ev.level === 'error'
                            ? 'var(--danger)'
                            : ev.level === 'warn'
                              ? 'var(--warn)'
                              : ev.level === 'success'
                                ? 'var(--accent)'
                                : 'var(--info)',
                      }}>
                        [{ev.step}]
                      </div>
                      <div className="break-words">{ev.message}</div>
                    </div>
                    <span className="shrink-0 font-mono-num" style={{ color: 'var(--text-muted)' }}>
                      {formatTime(ev.created_at)}
                    </span>
                  </div>
                ))
              ) : (
                <p style={{ color: 'var(--text-muted)' }}>无事件记录</p>
              )}
            </div>
          </div>
        </div>
      )}
      {compareTopIds && compareTopIds.length > 0 && (
        <JobCompareModal
          jobIds={compareTopIds}
          onClose={() => setCompareTopIds(null)}
          onOpenJob={(jobId) => {
            setCompareTopIds(null)
            onOpenJob(jobId)
          }}
        />
      )}
    </div>
  )
}
