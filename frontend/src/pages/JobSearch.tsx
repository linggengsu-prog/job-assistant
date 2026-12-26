import { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  Bookmark,
  BookOpen,
  Check,
  Clock,
  Columns2,
  Copy,
  ExternalLink,
  EyeOff,
  FileText,
  LayoutGrid,
  List,
  Pause,
  Play,
  Plus,
  RefreshCw,
  Search,
  Square,
  Terminal,
  X,
} from 'lucide-react'
import {
  actionStatusLabel,
  api,
  ApiError,
  formatTime,
  taskStatusLabel,
  type BossStatusData,
  type CompanyIntelData,
  type JobActionStatus,
  type JobDetailData,
  type JobItem,
  type ParsedBossPage,
  type TaskEventItem,
} from '../api/client'
import { CompanyIntelCard } from '../components/CompanyIntelCard'
import { JobCompareModal } from '../components/JobCompareModal'
import { RequirementMatrixCard } from '../components/RequirementMatrixCard'
import { ScoreRadarChart } from '../components/ScoreRadarChart'

interface JobSearchProps {
  bossStatus: BossStatusData | null
  onBossStatusChange: (status: BossStatusData) => void
  presetKeywords?: string[] | null
  onConsumePreset?: () => void
  initialOpenJobId?: number | null
  onConsumeOpenJob?: () => void
  onTailorResume?: (jobId: number) => void
  workspaceRev: number
  theme: 'dark' | 'light'
}

const ACTIVE_TASK_KEY = 'job_assistant_active_task_id'
const LOGIN_CMD = "$env:PYTHONUTF8='1'; boss login"

export function JobSearch({
  bossStatus,
  onBossStatusChange,
  presetKeywords,
  onConsumePreset,
  initialOpenJobId,
  onConsumeOpenJob,
  onTailorResume,
  workspaceRev,
  theme,
}: JobSearchProps) {
  // 本地筛选状态
  const [jobs, setJobs] = useState<JobItem[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [viewMode, setViewMode] = useState<'card' | 'table'>('card')
  const [screenTab, setScreenTab] = useState<'qualified' | 'filtered'>('qualified')
  const [qualifiedCount, setQualifiedCount] = useState(0)
  const [filteredCount, setFilteredCount] = useState(0)
  const [rescreening, setRescreening] = useState(false)

  const [q, setQ] = useState('')
  const [city, setCity] = useState('深圳')
  const [salaryMin, setSalaryMin] = useState('')
  const [salaryMax, setSalaryMax] = useState('')
  const [actionStatus, setActionStatus] = useState('all')
  const [analyzedOnly, setAnalyzedOnly] = useState(false)
  const [sort, setSort] = useState<'latest' | 'score' | 'salary'>('latest')

  // BOSS 真实搜索表单状态
  const [keywordsInput, setKeywordsInput] = useState('售前方案, 产品运营, 销售运营')
  const [bossCity, setBossCity] = useState('深圳')
  const [bossSalary, setBossSalary] = useState('')
  const [bossEducation, setBossEducation] = useState('本科')
  const [bossExperience, setBossExperience] = useState('')
  const [bossWelfare, setBossWelfare] = useState('')
  const [bossActive, setBossActive] = useState('')
  const [maxPages, setMaxPages] = useState(1)
  const [maxResults, setMaxResults] = useState('')
  const [fetchDetails, setFetchDetails] = useState(false)
  const [checkingBoss, setCheckingBoss] = useState(false)
  const [startingSearch, setStartingSearch] = useState(false)
  const [copiedCmd, setCopiedCmd] = useState(false)

  // SSE 实时任务状态
  const [activeTaskId, setActiveTaskId] = useState<number | null>(() => {
    const saved = window.sessionStorage.getItem(ACTIVE_TASK_KEY)
    const n = saved ? Number(saved) : NaN
    return Number.isFinite(n) && n > 0 ? n : null
  })
  const [taskStatus, setTaskStatus] = useState<string>('')
  const [taskEvents, setTaskEvents] = useState<TaskEventItem[]>([])
  const [taskProcessed, setTaskProcessed] = useState(0)
  const [taskTotal, setTaskTotal] = useState(0)
  const [taskErrorCode, setTaskErrorCode] = useState<string | null>(null)

  // 详情抽屉状态
  const [drawerJob, setDrawerJob] = useState<JobDetailData | null>(null)
  const [drawerLoading, setDrawerLoading] = useState(false)
  const [drawerNote, setDrawerNote] = useState('')
  const [refreshingDetail, setRefreshingDetail] = useState(false)
  const [drawerMessage, setDrawerMessage] = useState<string | null>(null)
  const [drawerIntel, setDrawerIntel] = useState<CompanyIntelData | null>(null)
  const [triggeringAnalysis, setTriggeringAnalysis] = useState(false)
  const [syncingKb, setSyncingKb] = useState(false)
  const [drawerPrompt, setDrawerPrompt] = useState<string | null>(null)
  const [drawerTab, setDrawerTab] = useState<'match' | 'company' | 'jd' | 'notes'>('match')
  const [pasteJdText, setPasteJdText] = useState('')
  const [pasteSourceUrl, setPasteSourceUrl] = useState('')
  const [pastePreview, setPastePreview] = useState<ParsedBossPage | null>(null)
  const [savingJd, setSavingJd] = useState(false)
  const [openingBossUrl, setOpeningBossUrl] = useState(false)
  const [copiedUnlock, setCopiedUnlock] = useState(false)
  const [detailCooldown, setDetailCooldown] = useState(0)

  // 零风控批量收录 / 表格导入弹窗状态（3 Tab）
  const [importModalOpen, setImportModalOpen] = useState(false)
  const [importTab, setImportTab] = useState<'list' | 'table' | 'single'>('list')
  const [importRawText, setImportRawText] = useState('')
  const [importSourceUrl, setImportSourceUrl] = useState('')
  const [importPreview, setImportPreview] = useState<ParsedBossPage | null>(null)
  const [importListText, setImportListText] = useState('')
  const [importListCity, setImportListCity] = useState('深圳')
  const [importListPreview, setImportListPreview] = useState<{
    items: Array<{
      title: string
      company_name: string
      salary_raw: string
      city: string
      experience: string
      education: string
    }>
    parsed_count: number
    skipped_blocks: number
  } | null>(null)
  const [importTableFile, setImportTableFile] = useState<File | null>(null)
  const [importTableCity, setImportTableCity] = useState('深圳')
  const [importTablePlatform, setImportTablePlatform] = useState('manual_table')
  const [importBatchSuccess, setImportBatchSuccess] = useState<string | null>(null)
  const [importingJob, setImportingJob] = useState(false)
  const [importError, setImportError] = useState<string | null>(null)

  // 横向对比选择状态（最多 3 个岗位）
  const [compareIds, setCompareIds] = useState<number[]>([])
  const [compareModalOpen, setCompareModalOpen] = useState(false)

  const toggleCompare = (jobId: number) => {
    setCompareIds((prev) => {
      if (prev.includes(jobId)) {
        return prev.filter((id) => id !== jobId)
      }
      if (prev.length >= 3) {
        setError('最多同时对比 3 个岗位，请先取消一个已选岗位')
        return prev
      }
      setError(null)
      return [...prev, jobId]
    })
  }

  // 抽屉 Tab 3 实时洗噪预览（防抖 250ms）
  useEffect(() => {
    const text = pasteJdText.trim()
    if (text.length < 15) {
      setPastePreview(null)
      return
    }
    let cancelled = false
    const timer = window.setTimeout(() => {
      api
        .parsePastePreview(text, pasteSourceUrl.trim())
        .then((res) => {
          if (!cancelled) setPastePreview(res.parsed)
        })
        .catch(() => {
          if (!cancelled) setPastePreview(null)
        })
    }, 250)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [pasteJdText, pasteSourceUrl])

  // 收录弹窗实时洗噪预览（单条详情模式，防抖 250ms）
  useEffect(() => {
    if (!importModalOpen || importTab !== 'single') return
    const text = importRawText.trim()
    if (text.length < 15) {
      setImportPreview(null)
      return
    }
    let cancelled = false
    const timer = window.setTimeout(() => {
      api
        .parsePastePreview(text, importSourceUrl.trim())
        .then((res) => {
          if (!cancelled) setImportPreview(res.parsed)
        })
        .catch(() => {
          if (!cancelled) setImportPreview(null)
        })
    }, 250)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [importModalOpen, importTab, importRawText, importSourceUrl])

  // 收录弹窗实时预览（BOSS 列表页整页批量粘贴，防抖 300ms）
  useEffect(() => {
    if (!importModalOpen || importTab !== 'list') return
    const text = importListText.trim()
    if (text.length < 12) {
      setImportListPreview(null)
      return
    }
    let cancelled = false
    const timer = window.setTimeout(() => {
      api
        .previewBossListPaste(text, importListCity.trim())
        .then((res) => {
          if (!cancelled) setImportListPreview(res)
        })
        .catch(() => {
          if (!cancelled) setImportListPreview(null)
        })
    }, 300)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [importModalOpen, importTab, importListText, importListCity])

  useEffect(() => {
    if (
      typeof bossStatus?.detail_cooldown_remaining === 'number' &&
      bossStatus.detail_cooldown_remaining > 0
    ) {
      setDetailCooldown((prev) =>
        Math.max(prev, bossStatus.detail_cooldown_remaining ?? 0)
      )
    }
  }, [bossStatus?.detail_cooldown_remaining])

  useEffect(() => {
    if (detailCooldown <= 0) return
    const timer = window.setInterval(() => {
      setDetailCooldown((prev) => (prev <= 1 ? 0 : prev - 1))
    }, 1000)
    return () => window.clearInterval(timer)
  }, [detailCooldown])

  useEffect(() => {
    if (presetKeywords && presetKeywords.length > 0) {
      setKeywordsInput(presetKeywords.join(', '))
      onConsumePreset?.()
    }
  }, [presetKeywords, onConsumePreset])

  const fetchJobs = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.listJobs({
        q: q.trim() || undefined,
        city: city.trim() || undefined,
        salary_min: salaryMin ? Number(salaryMin) : undefined,
        salary_max: salaryMax ? Number(salaryMax) : undefined,
        action_status: actionStatus,
        screen_status: screenTab,
        analyzed_only: analyzedOnly || undefined,
        sort,
        page: 1,
        page_size: 40,
      })
      setJobs(res.data)
      setTotal(res.meta?.total ?? res.data.length)
      if (typeof res.meta?.qualified_count === 'number') {
        setQualifiedCount(res.meta.qualified_count)
      }
      if (typeof res.meta?.filtered_count === 'number') {
        setFilteredCount(res.meta.filtered_count)
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : '查询岗位列表失败')
    } finally {
      setLoading(false)
    }
  }, [q, city, salaryMin, salaryMax, actionStatus, screenTab, analyzedOnly, sort])

  useEffect(() => {
    void fetchJobs()
  }, [fetchJobs, workspaceRev])

  // 切换顶栏画像时清理抽屉与对比池，避免跨画像串显示
  useEffect(() => {
    setDrawerJob(null)
    setCompareIds([])
    setCompareModalOpen(false)
  }, [workspaceRev])

  // SSE 订阅实时任务流（刷新页面后也能回放完整历史事件）
  useEffect(() => {
    if (!activeTaskId) return
    window.sessionStorage.setItem(ACTIVE_TASK_KEY, String(activeTaskId))
    setTaskEvents([])
    setTaskErrorCode(null)

    const es = new EventSource(`/api/tasks/${activeTaskId}/stream`)

    es.addEventListener('task_event', (evt) => {
      try {
        const data = JSON.parse((evt as MessageEvent).data) as TaskEventItem
        setTaskEvents((prev) => {
          if (data.id && prev.some((x) => x.id === data.id)) return prev
          return [...prev, data]
        })
        if (data.task_status) setTaskStatus(data.task_status)
        if (typeof data.processed_count === 'number') setTaskProcessed(data.processed_count)
        if (typeof data.total_count === 'number') setTaskTotal(data.total_count)
        if (data.error_code) setTaskErrorCode(data.error_code)
        if (data.step === 'search_page' || data.step === 'completed' || data.step === 'cancelled') {
          void fetchJobs()
        }
      } catch {
        // 忽略单条解析异常
      }
    })

    es.addEventListener('task_done', (evt) => {
      try {
        const summary = JSON.parse((evt as MessageEvent).data) as {
          status?: string
          processed_count?: number
          total_count?: number
          error_code?: string | null
        }
        if (summary.status) setTaskStatus(summary.status)
        if (typeof summary.processed_count === 'number') {
          setTaskProcessed(summary.processed_count)
        }
        if (typeof summary.total_count === 'number') setTaskTotal(summary.total_count)
        if (summary.error_code) setTaskErrorCode(summary.error_code)
      } catch {
        // ignore
      }
      es.close()
      void fetchJobs()
    })

    es.onerror = () => {
      es.close()
    }

    return () => {
      es.close()
    }
  }, [activeTaskId, fetchJobs])

  const checkBoss = async (live: boolean) => {
    setCheckingBoss(true)
    setError(null)
    try {
      const s = await api.bossStatus(live)
      onBossStatusChange(s)
    } catch (e) {
      setError(e instanceof Error ? e.message : '检测 BOSS 状态失败')
    } finally {
      setCheckingBoss(false)
    }
  }

  const handleCopyLogin = async () => {
    try {
      await navigator.clipboard.writeText(LOGIN_CMD)
      setCopiedCmd(true)
      window.setTimeout(() => setCopiedCmd(false), 2000)
    } catch {
      // 忽略剪贴板权限受限
    }
  }

  const handleCopyUnlock = async () => {
    const cmd = bossStatus?.risk_lock?.unlock_command
    if (!cmd) return
    try {
      await navigator.clipboard.writeText(cmd)
      setCopiedUnlock(true)
      window.setTimeout(() => setCopiedUnlock(false), 2000)
    } catch {
      // 忽略剪贴板权限受限
    }
  }

  const handleImportPastedJob = async (e: React.FormEvent) => {
    e.preventDefault()
    if (importRawText.trim().length < 15) {
      setImportError('请至少粘贴 15 个字以上的 BOSS 详情页内容（推荐 Ctrl+A → Ctrl+C 整页复制）')
      return
    }
    setImportingJob(true)
    setImportError(null)
    try {
      const res = await api.importPastedJob(importRawText.trim(), importSourceUrl.trim())
      setImportModalOpen(false)
      setImportRawText('')
      setImportSourceUrl('')
      setImportPreview(null)
      await fetchJobs()
      setDrawerJob(res.job)
      setDrawerNote(res.job.action_note ?? '')
      setPasteJdText('')
      setPastePreview(null)
      setPasteSourceUrl(res.job.source_url ?? '')
      setDrawerTab('jd')
      const warnSuffix =
        res.warnings && res.warnings.length > 0 ? `（提醒：${res.warnings[0]}）` : ''
      setDrawerMessage(
        (res.created
          ? `已零风控收录新岗位「${res.job.title}」并自动执行硬排雷规则！`
          : `已合并更新现有岗位「${res.job.title}」的缺失字段。`) + warnSuffix
      )
      if (res.job.company?.id) {
        api
          .getCompanyIntel(res.job.company.id)
          .then(setDrawerIntel)
          .catch(() => setDrawerIntel(null))
      }
    } catch (err) {
      setImportError(err instanceof Error ? err.message : '解析收录失败')
    } finally {
      setImportingJob(false)
    }
  }

  const handleImportBossList = async (e: React.FormEvent) => {
    e.preventDefault()
    if (importListText.trim().length < 12) {
      setImportError('请先粘贴 BOSS 搜索结果列表页的整页文本（Ctrl+A → Ctrl+C）')
      return
    }
    setImportingJob(true)
    setImportError(null)
    setImportBatchSuccess(null)
    try {
      const res = await api.importBossListPaste(
        importListText.trim(),
        importListCity.trim(),
        'zhipin'
      )
      setImportBatchSuccess(
        `批量导入完成：共解析 ${res.parsed_count ?? res.total} 条（新增 ${res.new_count} 条，更新 ${res.updated_count} 条，跳过 ${res.skipped_count} 条），已自动按当前画像完成硬排雷！`
      )
      setImportListText('')
      setImportListPreview(null)
      await fetchJobs()
    } catch (err) {
      setImportError(err instanceof Error ? err.message : '批量解析入库失败')
    } finally {
      setImportingJob(false)
    }
  }

  const handleImportTableFile = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!importTableFile) {
      setImportError('请先选择 .xlsx / .csv / .tsv 格式的岗位表格文件')
      return
    }
    setImportingJob(true)
    setImportError(null)
    setImportBatchSuccess(null)
    try {
      const res = await api.importJobsTable(
        importTableFile,
        importTableCity.trim(),
        importTablePlatform
      )
      const mappedCount = Object.keys(res.mapped_fields ?? {}).length
      setImportBatchSuccess(
        `表格导入完成（自动识别 ${mappedCount} 列）：共 ${res.total} 行（新增 ${res.new_count} 条，更新 ${res.updated_count} 条，跳过 ${res.skipped_count} 条），已自动按当前画像硬排雷！`
      )
      setImportTableFile(null)
      await fetchJobs()
    } catch (err) {
      setImportError(err instanceof Error ? err.message : '表格导入失败')
    } finally {
      setImportingJob(false)
    }
  }

  const handleStartSearch = async (e: React.FormEvent) => {
    e.preventDefault()
    const keywords = keywordsInput
      .split(/[,，、\n]/)
      .map((s) => s.trim())
      .filter(Boolean)
    if (keywords.length === 0) {
      setError('请至少输入一个搜索关键词')
      return
    }
    setStartingSearch(true)
    setError(null)
    try {
      const task = await api.startBossSearch({
        keywords,
        city: bossCity.trim() || '深圳',
        salary: bossSalary.trim(),
        education: bossEducation.trim(),
        experience: bossExperience.trim(),
        welfare: bossWelfare.trim(),
        active: bossActive.trim(),
        max_pages: maxPages,
        max_results: maxResults ? Number(maxResults) : undefined,
        fetch_details: fetchDetails,
        no_cache: false,
      })
      setTaskStatus(task.status)
      setTaskProcessed(0)
      setTaskTotal(task.total_count)
      setActiveTaskId(task.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : '发起搜索任务失败')
    } finally {
      setStartingSearch(false)
    }
  }

  const handleTaskControl = async (action: 'pause' | 'resume' | 'cancel') => {
    if (!activeTaskId) return
    try {
      await api.controlTask(activeTaskId, action)
    } catch (err) {
      setError(err instanceof Error ? err.message : '控制任务失败')
    }
  }

  const clearTaskPanel = () => {
    setActiveTaskId(null)
    setTaskEvents([])
    setTaskStatus('')
    setTaskErrorCode(null)
    window.sessionStorage.removeItem(ACTIVE_TASK_KEY)
  }

  const handleAction = async (jobId: number, status: JobActionStatus, note?: string) => {
    try {
      const updated = await api.updateJobAction(jobId, status, note ?? '')
      setJobs((prev) =>
        prev.map((j) =>
          j.id === jobId ? { ...j, action_status: updated.status, action_note: updated.note } : j
        )
      )
      setDrawerJob((prev) =>
        prev && prev.id === jobId
          ? { ...prev, action_status: updated.status, action_note: updated.note }
          : prev
      )
    } catch (e) {
      setError(e instanceof Error ? e.message : '更新状态失败')
    }
  }

  const handleRescreen = async () => {
    setRescreening(true)
    setError(null)
    try {
      await api.rescreenJobs()
      await fetchJobs()
    } catch (e) {
      setError(e instanceof Error ? e.message : '重跑排雷失败')
    } finally {
      setRescreening(false)
    }
  }

  const handleScreenMove = async (jobId: number, target: 'manual_rescued' | 'filtered') => {
    try {
      await api.updateJobScreen(jobId, target)
      await fetchJobs()
      if (drawerJob && drawerJob.id === jobId) {
        setDrawerJob(null)
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : '移动岗位池失败')
    }
  }

  const openJobDrawer = async (jobId: number) => {
    setDrawerLoading(true)
    setDrawerMessage(null)
    setDrawerPrompt(null)
    setDrawerIntel(null)
    setDrawerTab('match')
    try {
      const detail = await api.getJobDetail(jobId)
      setDrawerJob(detail)
      setDrawerNote(detail.action_note ?? '')
      setPasteJdText('')
      setPastePreview(null)
      setPasteSourceUrl(detail.source_url ?? '')
      if (detail.company?.id) {
        api
          .getCompanyIntel(detail.company.id)
          .then(setDrawerIntel)
          .catch(() => setDrawerIntel(null))
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : '加载岗位详情失败')
    } finally {
      setDrawerLoading(false)
    }
  }

  useEffect(() => {
    if (initialOpenJobId) {
      void openJobDrawer(initialOpenJobId)
      onConsumeOpenJob?.()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialOpenJobId])

  const handleOpenOfficialUrl = async (url: string) => {
    setOpeningBossUrl(true)
    setDrawerMessage(null)
    try {
      const res = await api.openBossUrl(url)
      if (res.opened_in_cdp) {
        setDrawerMessage(res.message)
      } else {
        window.open(url, '_blank', 'noopener,noreferrer')
        setDrawerMessage(res.message)
      }
    } catch {
      window.open(url, '_blank', 'noopener,noreferrer')
    } finally {
      setOpeningBossUrl(false)
    }
  }

  const handleSaveManualJd = async () => {
    if (!drawerJob) return
    if (pasteJdText.trim().length < 15) {
      setDrawerMessage('请至少粘贴 15 个字以上的页面内容（推荐只框选「职位描述」段落，或整页 Ctrl+A→Ctrl+C）')
      return
    }
    setSavingJd(true)
    setDrawerMessage(null)
    try {
      const res = await api.pasteJobPage(
        drawerJob.id,
        pasteJdText.trim(),
        pasteSourceUrl.trim()
      )
      setDrawerJob(res.job)
      setPasteSourceUrl(res.job.source_url ?? '')
      setPasteJdText('')
      setPastePreview(null)
      const fieldsText =
        res.extracted_fields.length > 0
          ? `本次自动识别并补齐：${res.extracted_fields.join('、')}`
          : '未新增字段（已过滤页面噪音）'
      const warnSuffix =
        res.warnings && res.warnings.length > 0 ? `｜注意：${res.warnings[0]}` : ''
      setDrawerMessage(`零风控洗噪保存完成！${fieldsText}${warnSuffix}`)
      if (res.job.company?.id) {
        api
          .getCompanyIntel(res.job.company.id)
          .then(setDrawerIntel)
          .catch(() => undefined)
      }
      void fetchJobs()
    } catch (e) {
      setDrawerMessage(e instanceof Error ? e.message : '智能解析保存失败')
    } finally {
      setSavingJd(false)
    }
  }

  const handleSyncDrawerJobToKb = async () => {
    if (!drawerJob) return
    setSyncingKb(true)
    setDrawerMessage(null)
    try {
      const res = await api.syncJobToKb(drawerJob.id)
      setDrawerMessage(
        res.sync_result.synced
          ? `${res.sync_result.message}（可在「知识整理」插件点右上角「刷新」查看！）`
          : res.sync_result.message
      )
    } catch (e) {
      setDrawerMessage(e instanceof Error ? e.message : '同步到知识整理插件失败')
    } finally {
      setSyncingKb(false)
    }
  }

  const handleTriggerSingleAnalysis = async () => {
    if (!drawerJob) return
    setTriggeringAnalysis(true)
    setDrawerMessage(null)
    try {
      const res = await api.triggerAnalyses([drawerJob.id])
      if (res.mode === 'agent' && res.agent_prompt) {
        setDrawerPrompt(res.agent_prompt)
        setDrawerMessage(
          res.skipped_cached_ids.length > 0
            ? '当前画像下已存在缓存评分，无需重复分析'
            : '已加入待分析队列，复制下方指令到 Antigravity 即可评估写入'
        )
      } else {
        setDrawerMessage(`已完成分析（新增 ${res.created_count} 条，缓存跳过 ${res.skipped_cached_ids.length} 条）`)
      }
      void fetchJobs()
    } catch (e) {
      setDrawerMessage(e instanceof Error ? e.message : '触发分析失败')
    } finally {
      setTriggeringAnalysis(false)
    }
  }

  const handleRefreshDetail = async () => {
    if (!drawerJob || detailCooldown > 0) return
    setRefreshingDetail(true)
    setDrawerMessage(null)
    try {
      const detail = await api.refreshJobDetail(drawerJob.id)
      setDrawerJob(detail)
      setPasteJdText(detail.jd_text ?? '')
      setDetailCooldown(30)
      setDrawerMessage('已通过受保护通道刷新最新 JD 详情并更新内容哈希（冷却 30 秒）')
      void fetchJobs()
    } catch (e) {
      if (e instanceof ApiError && e.status === 429) {
        setDetailCooldown(30)
      } else if (e instanceof ApiError && e.code !== 'CDP_CHROME_NOT_OPEN') {
        setDetailCooldown(30)
      }
      setDrawerMessage(e instanceof Error ? e.message : '刷新详情失败')
    } finally {
      setRefreshingDetail(false)
    }
  }

  const isTaskActive = taskStatus === 'running' || taskStatus === 'paused'

  return (
    <div className="space-y-5 animate-rise">
      {/* 页头 */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">岗位搜索与筛选</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            通过本地 BOSS CLI 安全抓取真实招聘数据，并支持多条件检索与人工队列管理
          </p>
        </div>
        <div className="flex items-center gap-2 self-start sm:self-auto flex-wrap">
          <button
            type="button"
            onClick={() => {
              setImportError(null)
              setImportBatchSuccess(null)
              setImportModalOpen(true)
            }}
            className="min-h-[36px] px-3.5 rounded-md text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer"
            style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
          >
            <Plus className="w-3.5 h-3.5" />
            <span>批量导入 / 零风控收录</span>
          </button>
          <div
            className="inline-flex rounded-md border p-0.5"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-default)',
            }}
          >
            <button
              type="button"
              onClick={() => setViewMode('card')}
              className="min-h-[34px] px-3 rounded text-xs font-medium flex items-center gap-1.5 cursor-pointer"
              style={{
                backgroundColor: viewMode === 'card' ? 'var(--accent-soft)' : 'transparent',
                color: viewMode === 'card' ? 'var(--accent)' : 'var(--text-secondary)',
              }}
            >
              <LayoutGrid className="w-3.5 h-3.5" />
              <span>卡片</span>
            </button>
            <button
              type="button"
              onClick={() => setViewMode('table')}
              className="min-h-[34px] px-3 rounded text-xs font-medium flex items-center gap-1.5 cursor-pointer"
              style={{
                backgroundColor: viewMode === 'table' ? 'var(--accent-soft)' : 'transparent',
                color: viewMode === 'table' ? 'var(--accent)' : 'var(--text-secondary)',
              }}
            >
              <List className="w-3.5 h-3.5" />
              <span>表格</span>
            </button>
          </div>
        </div>
      </div>

      {/* BOSS 真实搜索启动面板 */}
      <section className="panel-card rounded-lg p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 flex-wrap">
            <h2 className="text-base font-semibold">BOSS 直聘真实抓取</h2>
            <span
              className="px-2 py-0.5 rounded text-xs font-medium border"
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
              {bossStatus?.connected ? '登录态可用' : '未登录 / 待扫码'}
            </span>
            {bossStatus && (
              <span
                className="px-2 py-0.5 rounded text-xs font-medium border"
                style={{
                  backgroundColor: bossStatus.cdp_available
                    ? 'var(--info-soft)'
                    : 'var(--bg-surface-elevated)',
                  borderColor: 'var(--border-default)',
                  color: bossStatus.cdp_available
                    ? 'var(--info)'
                    : 'var(--text-muted)',
                }}
              >
                {bossStatus.cdp_available ? 'CDP Chrome 已就绪' : 'CDP 浏览器未开启'}
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={checkingBoss}
              onClick={() => void checkBoss(false)}
              className="px-3 py-1.5 rounded-md border text-xs flex items-center gap-1 cursor-pointer disabled:opacity-60"
              style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
            >
              <RefreshCw className={`w-3.5 h-3.5 ${checkingBoss ? 'animate-spin' : ''}`} />
              <span>检查本地态</span>
            </button>
            <button
              type="button"
              disabled={checkingBoss}
              onClick={() => void checkBoss(true)}
              className="px-3 py-1.5 rounded-md border text-xs cursor-pointer disabled:opacity-60"
              style={{ borderColor: 'var(--accent-border)', color: 'var(--accent)' }}
            >
              在线验证连接
            </button>
          </div>
        </div>

        {/* 环境风险锁只读提示横幅（绝不自动解锁） */}
        {bossStatus?.risk_lock?.risk_locked && (
          <div
            className="rounded-md border p-3.5 space-y-2 text-xs"
            style={{
              backgroundColor: 'var(--warn-soft)',
              borderColor: 'rgba(245,158,11,0.4)',
              color: 'var(--warn)',
            }}
          >
            <div className="flex items-center gap-2 font-semibold flex-wrap">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>
                检测到 BOSS 环境风险锁（{bossStatus.risk_lock.reason || 'ENVIRONMENT_RISK'}
                {bossStatus.risk_lock.platform_code
                  ? ` · code ${bossStatus.risk_lock.platform_code}`
                  : ''}
                {bossStatus.risk_lock.locked_at
                  ? ` · ${bossStatus.risk_lock.locked_at}`
                  : ''}
                ）
              </span>
            </div>
            <p className="opacity-90 leading-relaxed">
              工作台严格遵守只读安全原则，不会自动删除或绕过风控锁。日常看详情建议直接使用右上角
              <strong>“零风控粘贴收录新岗位”</strong>或在抽屉「完整 JD」中整页粘贴；若需恢复自动拉取，请先在官方网页确认可正常浏览职位，再手动运行下方命令：
            </p>
            <div className="flex items-center gap-2 flex-wrap">
              <code
                className="px-2.5 py-1.5 rounded border font-mono-num flex items-center gap-1.5 break-all"
                style={{
                  backgroundColor: 'var(--bg-canvas)',
                  borderColor: 'var(--border-default)',
                  color: 'var(--text-primary)',
                }}
              >
                <Terminal className="w-3.5 h-3.5 shrink-0" />
                <span>{bossStatus.risk_lock.unlock_command}</span>
              </code>
              <button
                type="button"
                onClick={() => void handleCopyUnlock()}
                className="px-2.5 py-1.5 rounded border inline-flex items-center gap-1 cursor-pointer shrink-0"
                style={{
                  borderColor: 'rgba(245,158,11,0.45)',
                  color: 'var(--warn)',
                }}
              >
                {copiedUnlock ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copiedUnlock ? '已复制' : '一键复制解锁命令'}</span>
              </button>
            </div>
          </div>
        )}

        {/* 未登录引导横幅 */}
        {!bossStatus?.connected && (
          <div
            className="rounded-md border p-3.5 space-y-2 text-xs"
            style={{
              backgroundColor: 'var(--warn-soft)',
              borderColor: 'rgba(245,158,11,0.35)',
              color: 'var(--warn)',
            }}
          >
            <div className="flex items-center gap-2 font-semibold">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>请先在本地终端扫码登录 BOSS 直聘（系统绝不绕过验证码或读取你的明文 Cookie）</span>
            </div>
            <div className="flex items-center gap-2 flex-wrap">
              <code
                className="px-2.5 py-1.5 rounded border font-mono-num flex items-center gap-1.5"
                style={{
                  backgroundColor: 'var(--bg-canvas)',
                  borderColor: 'var(--border-default)',
                  color: 'var(--text-primary)',
                }}
              >
                <Terminal className="w-3.5 h-3.5" />
                <span>{LOGIN_CMD}</span>
              </code>
              <button
                type="button"
                onClick={() => void handleCopyLogin()}
                className="px-2.5 py-1.5 rounded border inline-flex items-center gap-1 cursor-pointer"
                style={{
                  borderColor: 'rgba(245,158,11,0.45)',
                  color: 'var(--warn)',
                }}
              >
                {copiedCmd ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copiedCmd ? '已复制' : '复制命令'}</span>
              </button>
              <span className="opacity-85">扫码完成后点击右上角“检查本地态”。</span>
            </div>
          </div>
        )}

        <form
          onSubmit={handleStartSearch}
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 text-sm"
        >
          <input
            type="text"
            value={keywordsInput}
            onChange={(e) => setKeywordsInput(e.target.value)}
            placeholder="关键词（逗号分隔，最多5个）"
            className="input-field rounded-md px-3 py-2 lg:col-span-2"
          />
          <input
            type="text"
            value={bossCity}
            onChange={(e) => setBossCity(e.target.value)}
            placeholder="城市（如 深圳）"
            className="input-field rounded-md px-3 py-2"
          />
          <select
            value={bossSalary}
            onChange={(e) => setBossSalary(e.target.value)}
            title="BOSS 官方薪资档位（不支持自定义区间如 8-12K）"
            className="input-field rounded-md px-3 py-2"
          >
            <option value="">薪资档位不限（推荐，再本地筛选）</option>
            <option value="3-5K">3-5K</option>
            <option value="5-10K">5-10K</option>
            <option value="10-15K">10-15K</option>
            <option value="10-20K">10-20K</option>
            <option value="15-20K">15-20K</option>
            <option value="20-30K">20-30K</option>
            <option value="20-50K">20-50K</option>
          </select>
          <input
            type="text"
            value={bossEducation}
            onChange={(e) => setBossEducation(e.target.value)}
            placeholder="学历（如 本科）"
            className="input-field rounded-md px-3 py-2"
          />
          <input
            type="text"
            value={bossExperience}
            onChange={(e) => setBossExperience(e.target.value)}
            placeholder="经验（如 3-5年）"
            className="input-field rounded-md px-3 py-2"
          />

          <input
            type="text"
            value={bossWelfare}
            onChange={(e) => setBossWelfare(e.target.value)}
            placeholder="福利筛选（如 双休,五险一金）"
            className="input-field rounded-md px-3 py-2 lg:col-span-2"
          />
          <select
            value={bossActive}
            onChange={(e) => setBossActive(e.target.value)}
            className="input-field rounded-md px-3 py-2"
          >
            <option value="">HR 活跃度不限</option>
            <option value="online">当前在线（低风控）</option>
            <option value="today">今日活跃</option>
            <option value="3d">3日内活跃</option>
            <option value="week">本周活跃</option>
          </select>
          <input
            type="number"
            min={1}
            max={5}
            value={maxPages}
            onChange={(e) => setMaxPages(Number(e.target.value))}
            placeholder="页数"
            title="每个关键词最多抓取页数（1-5）"
            className="input-field rounded-md px-3 py-2 tabular"
          />
          <input
            type="number"
            min={1}
            max={100}
            value={maxResults}
            onChange={(e) => setMaxResults(e.target.value)}
            placeholder="条数上限（默认20）"
            className="input-field rounded-md px-3 py-2 tabular"
          />
          <button
            type="submit"
            disabled={startingSearch || isTaskActive}
            className="min-h-[38px] rounded-md px-4 font-medium cursor-pointer disabled:opacity-60"
            style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
          >
            {startingSearch ? '启动中...' : '发起真实搜索'}
          </button>

          <label
            className="sm:col-span-2 lg:col-span-6 inline-flex items-center gap-2 text-xs cursor-pointer pt-1"
            style={{ color: 'var(--text-secondary)' }}
          >
            <input
              type="checkbox"
              checked={fetchDetails}
              onChange={(e) => setFetchDetails(e.target.checked)}
              className="accent-emerald-500"
            />
            <span>同步逐条拉取完整 JD 详情（会增加请求次数与耗时，建议先只抓列表再按需查看详情）</span>
          </label>
        </form>

        {/* SSE 实时任务进度与控制 */}
        {activeTaskId && (
          <div
            className="rounded-md border p-4 space-y-3"
            style={{
              backgroundColor: 'var(--bg-surface-elevated)',
              borderColor: 'var(--border-strong)',
            }}
          >
            <div className="flex items-center justify-between gap-3 flex-wrap">
              <div className="flex items-center gap-2.5 text-sm">
                <span className="font-mono-num font-semibold">任务 #{activeTaskId}</span>
                <span
                  className="px-2 py-0.5 rounded text-xs border"
                  style={{
                    borderColor: 'var(--border-default)',
                    color:
                      taskStatus === 'completed'
                        ? 'var(--accent)'
                        : taskStatus === 'failed'
                          ? 'var(--danger)'
                          : 'var(--info)',
                  }}
                >
                  {taskStatusLabel(taskStatus)}
                </span>
                <span className="text-xs font-mono-num" style={{ color: 'var(--text-muted)' }}>
                  进度 {taskProcessed}/{taskTotal}
                </span>
                {taskErrorCode && (
                  <span className="text-xs font-mono-num" style={{ color: 'var(--danger)' }}>
                    [{taskErrorCode}]
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2">
                {taskStatus === 'running' && (
                  <button
                    type="button"
                    onClick={() => void handleTaskControl('pause')}
                    className="px-2.5 py-1 rounded border text-xs inline-flex items-center gap-1 cursor-pointer"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--warn)' }}
                  >
                    <Pause className="w-3 h-3" />
                    <span>暂停</span>
                  </button>
                )}
                {taskStatus === 'paused' && (
                  <button
                    type="button"
                    onClick={() => void handleTaskControl('resume')}
                    className="px-2.5 py-1 rounded border text-xs inline-flex items-center gap-1 cursor-pointer"
                    style={{ borderColor: 'var(--accent-border)', color: 'var(--accent)' }}
                  >
                    <Play className="w-3 h-3" />
                    <span>继续</span>
                  </button>
                )}
                {isTaskActive && (
                  <button
                    type="button"
                    onClick={() => void handleTaskControl('cancel')}
                    className="px-2.5 py-1 rounded border text-xs inline-flex items-center gap-1 cursor-pointer"
                    style={{ borderColor: 'rgba(244,63,94,0.35)', color: 'var(--danger)' }}
                  >
                    <Square className="w-3 h-3" />
                    <span>取消</span>
                  </button>
                )}
                {!isTaskActive && (
                  <button
                    type="button"
                    onClick={clearTaskPanel}
                    className="px-2.5 py-1 rounded border text-xs cursor-pointer"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
                  >
                    收起
                  </button>
                )}
              </div>
            </div>

            <div className="max-h-44 overflow-y-auto space-y-1.5 text-xs font-mono-num">
              {taskEvents.map((ev, idx) => (
                <div key={ev.id ?? idx} className="flex items-start gap-2">
                  <span
                    className="shrink-0"
                    style={{
                      color:
                        ev.level === 'error'
                          ? 'var(--danger)'
                          : ev.level === 'warn'
                            ? 'var(--warn)'
                            : ev.level === 'success'
                              ? 'var(--accent)'
                              : 'var(--info)',
                    }}
                  >
                    [{ev.step}]
                  </span>
                  <span className="break-words" style={{ color: 'var(--text-secondary)' }}>
                    {ev.message}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* 精选高纯度池 vs 已自动排雷池 切换 */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div
          className="inline-flex rounded-md border p-1 gap-1 self-start"
          style={{
            backgroundColor: 'var(--bg-surface)',
            borderColor: 'var(--border-default)',
          }}
        >
          <button
            type="button"
            onClick={() => setScreenTab('qualified')}
            className="px-4 py-2 rounded text-sm font-medium cursor-pointer"
            style={{
              backgroundColor:
                screenTab === 'qualified' ? 'var(--accent-soft)' : 'transparent',
              color:
                screenTab === 'qualified' ? 'var(--accent)' : 'var(--text-secondary)',
            }}
          >
            精选高纯度池（{qualifiedCount}）
          </button>
          <button
            type="button"
            onClick={() => setScreenTab('filtered')}
            className="px-4 py-2 rounded text-sm font-medium cursor-pointer"
            style={{
              backgroundColor:
                screenTab === 'filtered' ? 'var(--danger-soft)' : 'transparent',
              color:
                screenTab === 'filtered' ? 'var(--danger)' : 'var(--text-secondary)',
            }}
          >
            已自动排雷（{filteredCount}）
          </button>
        </div>

        <button
          type="button"
          disabled={rescreening}
          onClick={() => void handleRescreen()}
          className="px-3.5 py-2 rounded-md border text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer self-start sm:self-auto disabled:opacity-60"
          style={{
            backgroundColor: 'var(--bg-surface)',
            borderColor: 'var(--border-default)',
            color: 'var(--text-secondary)',
          }}
        >
          <RefreshCw className={`w-3.5 h-3.5 ${rescreening ? 'animate-spin' : ''}`} />
          <span>重跑自动排雷</span>
        </button>
      </div>

      {/* 本地筛选栏 */}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          void fetchJobs()
        }}
        className="panel-card rounded-lg p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3"
      >
        <input
          type="text"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="本地筛选（岗位 / 公司 / JD）"
          className="input-field rounded-md px-3 py-2 text-sm lg:col-span-2"
        />
        <input
          type="text"
          value={city}
          onChange={(e) => setCity(e.target.value)}
          placeholder="城市"
          className="input-field rounded-md px-3 py-2 text-sm"
        />
        <div className="flex items-center gap-2">
          <input
            type="number"
            value={salaryMin}
            onChange={(e) => setSalaryMin(e.target.value)}
            placeholder="最低薪资"
            min={0}
            className="input-field rounded-md px-2.5 py-2 text-sm w-full tabular"
          />
          <input
            type="number"
            value={salaryMax}
            onChange={(e) => setSalaryMax(e.target.value)}
            placeholder="最高"
            min={0}
            className="input-field rounded-md px-2.5 py-2 text-sm w-full tabular"
          />
        </div>
        <select
          value={actionStatus}
          onChange={(e) => setActionStatus(e.target.value)}
          className="input-field rounded-md px-3 py-2 text-sm"
        >
          <option value="all">全部状态</option>
          <option value="favorite">已收藏</option>
          <option value="pending_analysis">待分析队列</option>
          <option value="ignored">已忽略</option>
        </select>
        <button
          type="submit"
          className="min-h-[38px] rounded-md px-4 text-sm font-medium border flex items-center justify-center gap-1.5 cursor-pointer"
          style={{
            backgroundColor: 'var(--bg-surface-elevated)',
            borderColor: 'var(--border-default)',
            color: 'var(--text-primary)',
          }}
        >
          <Search className="w-4 h-4" />
          <span>筛选（{total}）</span>
        </button>

        <div
          className="sm:col-span-2 lg:col-span-6 flex items-center justify-between gap-3 pt-2 border-t text-xs flex-wrap"
          style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
        >
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={analyzedOnly}
              onChange={(e) => setAnalyzedOnly(e.target.checked)}
              className="accent-emerald-500"
            />
            <span>仅显示已完成 AI 分析的岗位</span>
          </label>
          <div className="flex items-center gap-2">
            <span>排序：</span>
            <select
              value={sort}
              onChange={(e) => setSort(e.target.value as 'latest' | 'score' | 'salary')}
              className="input-field rounded px-2 py-1 text-xs"
            >
              <option value="latest">最新入库</option>
              <option value="score">综合评分</option>
              <option value="salary">薪资上限</option>
            </select>
          </div>
        </div>
      </form>

      {error && (
        <div
          className="p-4 rounded-lg border text-sm"
          style={{
            backgroundColor: 'var(--danger-soft)',
            borderColor: 'rgba(244,63,94,0.35)',
            color: 'var(--danger)',
          }}
        >
          {error}
        </div>
      )}

      {/* 内容区 */}
      {loading ? (
        <div className="panel-card rounded-lg p-10 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
          正在读取本地数据库...
        </div>
      ) : jobs.length === 0 ? (
        <div
          className="panel-card rounded-lg border-dashed p-12 text-center space-y-2.5"
          style={{ borderColor: 'var(--border-strong)' }}
        >
          <Search className="w-7 h-7 mx-auto opacity-50" style={{ color: 'var(--accent)' }} />
          <p className="text-base font-medium">当前本地库尚无匹配岗位数据</p>
          <p className="text-xs max-w-md mx-auto" style={{ color: 'var(--text-muted)' }}>
            完成 BOSS 扫码登录后，点击上方“发起真实搜索”即可将真实深圳岗位去重写入本地 SQLite 数据库。
          </p>
        </div>
      ) : viewMode === 'card' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {jobs.map((job) => (
            <article key={job.id} className="panel-card rounded-lg p-4 flex flex-col gap-3">
              <button
                type="button"
                onClick={() => void openJobDrawer(job.id)}
                className="text-left cursor-pointer space-y-2"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h3 className="text-base font-semibold truncate">{job.title}</h3>
                    <p className="text-xs mt-0.5 truncate" style={{ color: 'var(--text-secondary)' }}>
                      {job.company?.name ?? '未知公司'}
                      {job.company?.scale ? ` · ${job.company.scale}` : ''}
                      {job.city ? ` · ${job.city}` : ''}
                      {job.district ? `·${job.district}` : ''}
                    </p>
                  </div>
                  <span
                    className="text-sm font-bold font-mono-num shrink-0"
                    style={{ color: 'var(--accent)' }}
                  >
                    {job.salary_raw || '面议'}
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5 text-[11px]">
                  <span
                    className="px-2 py-0.5 rounded border font-mono-num"
                    style={{
                      backgroundColor: job.has_full_jd
                        ? 'var(--accent-soft)'
                        : 'var(--warn-soft)',
                      borderColor: job.has_full_jd
                        ? 'var(--accent-border)'
                        : 'rgba(245,158,11,0.35)',
                      color: job.has_full_jd ? 'var(--accent)' : 'var(--warn)',
                    }}
                  >
                    {job.has_full_jd ? '完整 JD' : '仅摘要'}
                  </span>
                  {job.company?.intel_status === 'completed' && job.company?.intel_verdict_light && (
                    <span
                      className="px-2 py-0.5 rounded border text-[10px] font-medium"
                      style={{
                        backgroundColor:
                          job.company.intel_verdict_light === 'green'
                            ? 'var(--accent-soft)'
                            : job.company.intel_verdict_light === 'red'
                              ? 'var(--danger-soft)'
                              : 'var(--warn-soft)',
                        borderColor:
                          job.company.intel_verdict_light === 'green'
                            ? 'var(--accent-border)'
                            : job.company.intel_verdict_light === 'red'
                              ? 'rgba(244,63,94,0.35)'
                              : 'rgba(245,158,11,0.35)',
                        color:
                          job.company.intel_verdict_light === 'green'
                            ? 'var(--accent)'
                            : job.company.intel_verdict_light === 'red'
                              ? 'var(--danger)'
                              : 'var(--warn)',
                      }}
                    >
                      {job.company.intel_verdict_light === 'green'
                        ? '绿灯背调'
                        : job.company.intel_verdict_light === 'red'
                          ? '红灯预警'
                          : '黄灯待核实'}
                    </span>
                  )}
                  {job.latest_analysis && (
                    <span
                      className="px-2 py-0.5 rounded border font-mono-num"
                      style={{
                        backgroundColor: 'var(--info-soft)',
                        borderColor: 'var(--border-default)',
                        color: 'var(--info)',
                      }}
                    >
                      评分 {job.latest_analysis.total_score.toFixed(1)}
                    </span>
                  )}
                  {job.experience && (
                    <span className="panel-subtle px-2 py-0.5 rounded">{job.experience}</span>
                  )}
                  {job.education && (
                    <span className="panel-subtle px-2 py-0.5 rounded">{job.education}</span>
                  )}
                  {job.hr_active_status && (
                    <span className="panel-subtle px-2 py-0.5 rounded" style={{ color: 'var(--info)' }}>
                      {job.hr_active_status}
                    </span>
                  )}
                  {job.welfare_tags.slice(0, 3).map((tag) => (
                    <span
                      key={tag}
                      className="px-2 py-0.5 rounded border"
                      style={{
                        backgroundColor: 'var(--accent-soft)',
                        borderColor: 'var(--accent-border)',
                        color: 'var(--accent)',
                      }}
                    >
                      {tag}
                    </span>
                  ))}
                </div>
                {screenTab === 'filtered' && job.filter_reasons.length > 0 && (
                  <div
                    className="p-2.5 rounded border text-[11px] space-y-0.5"
                    style={{
                      backgroundColor: 'var(--danger-soft)',
                      borderColor: 'rgba(244,63,94,0.35)',
                      color: 'var(--danger)',
                    }}
                  >
                    <div className="font-semibold">自动排雷原因：</div>
                    {job.filter_reasons.map((reason) => (
                      <div key={reason}>• {reason}</div>
                    ))}
                  </div>
                )}
              </button>

              <div
                className="pt-3 border-t flex items-center justify-between gap-2 flex-wrap"
                style={{ borderColor: 'var(--border-default)' }}
              >
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() =>
                      void handleAction(
                        job.id,
                        job.action_status === 'favorite' ? 'none' : 'favorite',
                        job.action_note
                      )
                    }
                    className="px-2.5 py-1.5 rounded text-xs border flex items-center gap-1 cursor-pointer"
                    style={{
                      borderColor:
                        job.action_status === 'favorite'
                          ? 'var(--accent-border)'
                          : 'var(--border-default)',
                      backgroundColor:
                        job.action_status === 'favorite'
                          ? 'var(--accent-soft)'
                          : 'transparent',
                      color:
                        job.action_status === 'favorite'
                          ? 'var(--accent)'
                          : 'var(--text-secondary)',
                    }}
                  >
                    <Bookmark className="w-3.5 h-3.5" />
                    <span>{job.action_status === 'favorite' ? '已收藏' : '收藏'}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      void handleAction(
                        job.id,
                        job.action_status === 'pending_analysis'
                          ? 'none'
                          : 'pending_analysis',
                        job.action_note
                      )
                    }
                    className="px-2.5 py-1.5 rounded text-xs border flex items-center gap-1 cursor-pointer"
                    style={{
                      borderColor: 'var(--border-default)',
                      color:
                        job.action_status === 'pending_analysis'
                          ? 'var(--warn)'
                          : 'var(--text-secondary)',
                    }}
                  >
                    <Clock className="w-3.5 h-3.5" />
                    <span>
                      {job.action_status === 'pending_analysis' ? '已在队列' : '待分析'}
                    </span>
                  </button>
                  {screenTab === 'filtered' ? (
                    <button
                      type="button"
                      onClick={() => void handleScreenMove(job.id, 'manual_rescued')}
                      className="px-2.5 py-1.5 rounded text-xs border cursor-pointer"
                      style={{
                        borderColor: 'var(--accent-border)',
                        color: 'var(--accent)',
                        backgroundColor: 'var(--accent-soft)',
                      }}
                    >
                      移回精选池
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => void handleScreenMove(job.id, 'filtered')}
                      className="px-2.5 py-1.5 rounded text-xs border flex items-center gap-1 cursor-pointer"
                      style={{
                        borderColor: 'var(--border-default)',
                        color: 'var(--text-muted)',
                      }}
                    >
                      <EyeOff className="w-3.5 h-3.5" />
                      <span>排雷移除</span>
                    </button>
                  )}
                  {screenTab === 'qualified' && (
                    <button
                      type="button"
                      onClick={() => toggleCompare(job.id)}
                      className="px-2.5 py-1.5 rounded text-xs border flex items-center gap-1 cursor-pointer"
                      style={{
                        borderColor: compareIds.includes(job.id)
                          ? 'var(--accent-border)'
                          : 'var(--border-default)',
                        backgroundColor: compareIds.includes(job.id)
                          ? 'var(--accent-soft)'
                          : 'transparent',
                        color: compareIds.includes(job.id)
                          ? 'var(--accent)'
                          : 'var(--text-secondary)',
                      }}
                    >
                      <Columns2 className="w-3.5 h-3.5" />
                      <span>{compareIds.includes(job.id) ? '已选对比 ✓' : '+ 对比'}</span>
                    </button>
                  )}
                </div>

                {job.source_url && (
                  <a
                    href={job.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-xs inline-flex items-center gap-1"
                    style={{ color: 'var(--info)' }}
                  >
                    <span>原始链接</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="panel-card rounded-lg overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr
                className="text-xs border-b text-left"
                style={{
                  borderColor: 'var(--border-default)',
                  color: 'var(--text-muted)',
                }}
              >
                <th className="p-3 font-medium">岗位</th>
                <th className="p-3 font-medium">公司</th>
                <th className="p-3 font-medium">薪资</th>
                <th className="p-3 font-medium">城市</th>
                <th className="p-3 font-medium">评分</th>
                <th className="p-3 font-medium">状态</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr
                  key={job.id}
                  onClick={() => void openJobDrawer(job.id)}
                  className="border-b last:border-b-0 cursor-pointer hover:bg-[var(--bg-subtle)]"
                  style={{ borderColor: 'var(--border-default)' }}
                >
                  <td className="p-3 font-medium">{job.title}</td>
                  <td className="p-3" style={{ color: 'var(--text-secondary)' }}>
                    {job.company?.name ?? '—'}
                  </td>
                  <td className="p-3 font-mono-num" style={{ color: 'var(--accent)' }}>
                    {job.salary_raw || '面议'}
                  </td>
                  <td className="p-3">{job.city || '—'}</td>
                  <td className="p-3 font-mono-num">
                    {job.latest_analysis ? `${job.latest_analysis.total_score.toFixed(1)}` : '未分析'}
                  </td>
                  <td className="p-3 text-xs">{actionStatusLabel(job.action_status)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* 岗位详情侧边抽屉（V1.5 破信息差 4-Tab 一站式情报档案） */}
      {(drawerJob || drawerLoading) && (
        <div
          className="fixed inset-0 z-50 bg-black/55 flex justify-end"
          role="dialog"
          aria-modal="true"
        >
          <div
            className="w-full max-w-3xl h-full overflow-y-auto border-l p-5 space-y-5"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-default)',
            }}
          >
            {drawerLoading || !drawerJob ? (
              <div className="py-12 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
                加载岗位情报档案中...
              </div>
            ) : (
              <>
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h2 className="text-xl font-bold flex items-center gap-2 flex-wrap">
                      <span>{drawerJob.title}</span>
                      {drawerJob.latest_delivery && (
                        <span
                          className="px-2 py-0.5 rounded border text-xs font-medium"
                          style={{
                            backgroundColor:
                              drawerJob.latest_delivery.status === 'pending_confirm'
                                ? 'var(--warn-soft)'
                                : 'var(--accent-soft)',
                            borderColor:
                              drawerJob.latest_delivery.status === 'pending_confirm'
                                ? 'rgba(245,158,11,0.4)'
                                : 'var(--accent-border)',
                            color:
                              drawerJob.latest_delivery.status === 'pending_confirm'
                                ? 'var(--warn)'
                                : 'var(--accent)',
                          }}
                        >
                          {drawerJob.latest_delivery.status === 'pending_confirm'
                            ? '已在待确认投递队列'
                            : drawerJob.latest_delivery.status === 'greeted'
                              ? '已打招呼'
                              : drawerJob.latest_delivery.status === 'chatting'
                                ? '沟通中'
                                : drawerJob.latest_delivery.status === 'resume_sent'
                                  ? '已发定制简历'
                                  : drawerJob.latest_delivery.status === 'interview'
                                    ? '面试中'
                                    : drawerJob.latest_delivery.status === 'offer'
                                      ? '已拿 Offer'
                                      : drawerJob.latest_delivery.status === 'failed'
                                        ? '发送失败'
                                        : '已结束'}
                        </span>
                      )}
                    </h2>
                    <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
                      {drawerJob.company?.name ?? '未知公司'}
                      {drawerJob.company?.scale ? ` · ${drawerJob.company.scale}` : ''}
                      {drawerJob.company?.industry ? ` · ${drawerJob.company.industry}` : ''}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setDrawerJob(null)}
                    className="p-1.5 rounded-md cursor-pointer"
                    style={{ color: 'var(--text-secondary)' }}
                    aria-label="关闭详情抽屉"
                  >
                    <X className="w-5 h-5" />
                  </button>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
                  <div className="panel-subtle rounded-md p-2.5">
                    <div style={{ color: 'var(--text-muted)' }}>薪资</div>
                    <div className="font-bold font-mono-num mt-0.5" style={{ color: 'var(--accent)' }}>
                      {drawerJob.salary_raw || '面议'}
                    </div>
                  </div>
                  <div className="panel-subtle rounded-md p-2.5">
                    <div style={{ color: 'var(--text-muted)' }}>地点</div>
                    <div className="font-medium mt-0.5">
                      {drawerJob.city}
                      {drawerJob.district ? `·${drawerJob.district}` : ''}
                    </div>
                  </div>
                  <div className="panel-subtle rounded-md p-2.5">
                    <div style={{ color: 'var(--text-muted)' }}>经验 / 学历</div>
                    <div className="font-medium mt-0.5">
                      {drawerJob.experience || '未知'} / {drawerJob.education || '未知'}
                    </div>
                  </div>
                  <div className="panel-subtle rounded-md p-2.5">
                    <div style={{ color: 'var(--text-muted)' }}>综合匹配分</div>
                    <div className="font-bold font-mono-num mt-0.5" style={{ color: 'var(--info)' }}>
                      {drawerJob.latest_analysis
                        ? `${drawerJob.latest_analysis.total_score.toFixed(1)}（完整度${Math.round(drawerJob.latest_analysis.completeness_pct)}%）`
                        : '未评估'}
                    </div>
                  </div>
                </div>

                {/* 快捷操作栏 */}
                <div className="flex items-center gap-2 flex-wrap">
                  {drawerJob.source_url && (
                    <button
                      type="button"
                      disabled={openingBossUrl}
                      onClick={() => void handleOpenOfficialUrl(drawerJob.source_url)}
                      className="px-3.5 py-2 rounded-md text-xs font-medium border inline-flex items-center gap-1 cursor-pointer disabled:opacity-60"
                      style={{
                        backgroundColor: 'var(--accent-soft)',
                        borderColor: 'var(--accent-border)',
                        color: 'var(--accent)',
                      }}
                    >
                      <span>
                        {openingBossUrl
                          ? '正在打开...'
                          : bossStatus?.cdp_available
                            ? '在已登录 Chrome 打开（看完整 JD）'
                            : '打开官方页面（零风控浏览）'}
                      </span>
                      <ExternalLink className="w-3.5 h-3.5" />
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => onTailorResume?.(drawerJob.id)}
                    className="px-3.5 py-2 rounded-md text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer"
                    style={{
                      backgroundColor: 'var(--accent)',
                      color: '#04120c',
                    }}
                  >
                    <FileText className="w-3.5 h-3.5" />
                    <span>为该岗位定制简历</span>
                  </button>
                  <button
                    type="button"
                    disabled={triggeringAnalysis}
                    onClick={() => void handleTriggerSingleAnalysis()}
                    className="px-3.5 py-2 rounded-md text-xs font-medium border cursor-pointer disabled:opacity-60"
                    style={{
                      backgroundColor: 'var(--info-soft)',
                      borderColor: 'var(--border-default)',
                      color: 'var(--info)',
                    }}
                  >
                    {triggeringAnalysis ? '处理中...' : '按当前画像分析该岗'}
                  </button>
                  <button
                    type="button"
                    disabled={syncingKb || !drawerJob.latest_analysis}
                    onClick={() => void handleSyncDrawerJobToKb()}
                    title="将该岗位的待补齐能力与学习方法按分类写入「知识整理」插件知识库"
                    className="px-3 py-2 rounded-md text-xs font-medium border flex items-center gap-1 cursor-pointer disabled:opacity-50"
                    style={{
                      backgroundColor: 'var(--info-soft)',
                      borderColor: 'var(--border-default)',
                      color: 'var(--info)',
                    }}
                  >
                    <BookOpen className="w-3.5 h-3.5" />
                    <span>{syncingKb ? '同步中...' : '同步能力缺口到知识整理'}</span>
                  </button>
                  <button
                    type="button"
                    disabled={refreshingDetail || !drawerJob.security_id || detailCooldown > 0}
                    onClick={() => void handleRefreshDetail()}
                    title="注意：BOSS 详情接口风控较严，已启用 30 秒冷却与 CDP 浏览器保护；更推荐使用「完整 JD」标签零风控粘贴"
                    className="px-3 py-2 rounded-md text-xs border flex items-center gap-1 cursor-pointer disabled:opacity-60"
                    style={{
                      borderColor: 'var(--border-default)',
                      color: 'var(--text-muted)',
                    }}
                  >
                    <RefreshCw className={`w-3 h-3 ${refreshingDetail ? 'animate-spin' : ''}`} />
                    <span>
                      {detailCooldown > 0
                        ? `尝试自动拉取 JD (${detailCooldown}s)`
                        : '尝试自动拉取 JD'}
                    </span>
                  </button>
                </div>

                {drawerMessage && (
                  <div
                    className="p-3 rounded-md border text-xs"
                    style={{
                      backgroundColor: 'var(--info-soft)',
                      borderColor: 'var(--border-default)',
                      color: 'var(--text-primary)',
                    }}
                  >
                    {drawerMessage}
                  </div>
                )}

                {drawerPrompt && (
                  <pre
                    className="p-3 rounded-md border text-[11px] whitespace-pre-wrap break-words font-mono-num"
                    style={{
                      backgroundColor: 'var(--bg-canvas)',
                      borderColor: 'var(--accent-border)',
                      color: 'var(--text-secondary)',
                    }}
                  >
                    {drawerPrompt}
                  </pre>
                )}

                {/* 4-Tab 导航 */}
                <div
                  className="flex items-center gap-1 border-b overflow-x-auto"
                  style={{ borderColor: 'var(--border-default)' }}
                >
                  {[
                    { key: 'match' as const, label: '匹配与入职对照' },
                    { key: 'company' as const, label: '公司环境与全网评价' },
                    { key: 'jd' as const, label: `完整 JD${drawerJob.has_full_jd ? ' ✓' : ' (待补)'}` },
                    { key: 'notes' as const, label: '标记与备注' },
                  ].map((t) => (
                    <button
                      key={t.key}
                      type="button"
                      onClick={() => setDrawerTab(t.key)}
                      className="px-3.5 py-2.5 text-xs font-medium whitespace-nowrap border-b-2 cursor-pointer"
                      style={{
                        borderColor:
                          drawerTab === t.key ? 'var(--accent)' : 'transparent',
                        color:
                          drawerTab === t.key
                            ? 'var(--accent)'
                            : 'var(--text-secondary)',
                      }}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>

                {/* Tab 1: 匹配与入职对照 */}
                {drawerTab === 'match' && (
                  <div className="space-y-4">
                    {drawerJob.latest_analysis ? (
                      <>
                        <ScoreRadarChart
                          salary={drawerJob.latest_analysis.salary_score}
                          growth={drawerJob.latest_analysis.growth_score}
                          match={drawerJob.latest_analysis.match_score}
                          stability={drawerJob.latest_analysis.stability_score}
                          wlb={drawerJob.latest_analysis.wlb_score}
                          theme={theme}
                        />
                        <p className="text-sm leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                          {drawerJob.latest_analysis.summary}
                        </p>
                        <RequirementMatrixCard
                          workContent={drawerJob.latest_analysis.work_content}
                          matrix={drawerJob.latest_analysis.requirements_matrix}
                        />
                        {(drawerJob.latest_analysis.risks?.length ?? 0) > 0 && (
                          <div
                            className="p-3 rounded-md border text-xs space-y-1"
                            style={{
                              backgroundColor: 'var(--warn-soft)',
                              borderColor: 'rgba(245,158,11,0.35)',
                              color: 'var(--warn)',
                            }}
                          >
                            <div className="font-semibold">风险提醒</div>
                            {drawerJob.latest_analysis.risks!.map((r) => (
                              <div key={r}>• {r}</div>
                            ))}
                          </div>
                        )}
                      </>
                    ) : (
                      <div
                        className="panel-subtle rounded-lg p-8 text-center text-xs space-y-2"
                        style={{ color: 'var(--text-muted)' }}
                      >
                        <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                          尚未生成该岗位的五维对照档案
                        </p>
                        <p>点击上方“按当前画像分析该岗”，或先把完整 JD 粘贴到第三个标签页再分析。</p>
                      </div>
                    )}
                  </div>
                )}

                {/* Tab 2: 公司环境与全网评价 */}
                {drawerTab === 'company' && (
                  <div>
                    {drawerIntel ? (
                      <CompanyIntelCard intel={drawerIntel} onUpdated={setDrawerIntel} />
                    ) : (
                      <div className="text-xs py-6 text-center" style={{ color: 'var(--text-muted)' }}>
                        暂无公司背景信息
                      </div>
                    )}
                  </div>
                )}

                {/* Tab 3: 完整 JD（零风控智能洗噪粘贴） */}
                {drawerTab === 'jd' && (
                  <div className="space-y-4 text-xs">
                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <div className="text-sm font-semibold">当前已保存的完整 JD 原文</div>
                        {drawerJob.jd_text && (
                          <button
                            type="button"
                            onClick={() => setPasteJdText(drawerJob.jd_text)}
                            className="px-2.5 py-1 rounded border text-[11px] cursor-pointer"
                            style={{
                              borderColor: 'var(--border-default)',
                              color: 'var(--text-secondary)',
                            }}
                          >
                            修改已有 JD
                          </button>
                        )}
                      </div>
                      <div
                        className="panel-subtle rounded-md p-3.5 text-sm whitespace-pre-wrap leading-relaxed"
                        style={{ color: 'var(--text-secondary)' }}
                      >
                        {drawerJob.jd_text || '暂无完整 JD。点击上方按钮在已登录 Chrome 打开页面，复制后粘贴到下方即可自动洗噪保存（100% 零风控！）。'}
                      </div>
                    </div>

                    <div className="space-y-2.5 pt-3 border-t" style={{ borderColor: 'var(--border-default)' }}>
                      <div className="text-sm font-semibold">智能洗噪粘贴 / 补齐（零风控）</div>
                      <div
                        className="rounded-md border p-2.5 space-y-1 leading-relaxed"
                        style={{
                          backgroundColor: 'var(--bg-surface-elevated)',
                          borderColor: 'var(--border-default)',
                          color: 'var(--text-secondary)',
                        }}
                      >
                        <div>
                          • <strong style={{ color: 'var(--accent)' }}>方式 A（最干净，推荐）</strong>：在已登录页面中，只拖选「职位描述 / 岗位职责 + 任职要求」几行复制粘贴。
                        </div>
                        <div>
                          • <strong>方式 B（省心整页）</strong>：直接 <code className="px-1 py-0.5 rounded border font-mono-num" style={{ borderColor: 'var(--border-default)' }}>Ctrl+A</code> → <code className="px-1 py-0.5 rounded border font-mono-num" style={{ borderColor: 'var(--border-default)' }}>Ctrl+C</code> 整页粘贴，系统会自动剥离导航、登录框、推荐职位与页脚，并单独归档工商信息和办公地址。
                        </div>
                      </div>
                      <input
                        type="text"
                        value={pasteSourceUrl}
                        onChange={(e) => setPasteSourceUrl(e.target.value)}
                        placeholder="选填：BOSS 职位详情页 URL（留空保留原链接）"
                        className="input-field w-full rounded-md px-3 py-2 text-xs font-mono-num"
                      />
                      <textarea
                        rows={7}
                        value={pasteJdText}
                        onChange={(e) => setPasteJdText(e.target.value)}
                        placeholder="粘贴职位描述段落，或整页 Ctrl+A→Ctrl+C 复制的内容（粘贴后下方会实时预览洗噪结果）..."
                        className="input-field w-full rounded-md px-3 py-2 text-sm"
                      />

                      {/* 实时洗噪预览卡 */}
                      {pastePreview && (
                        <div
                          className="rounded-md border p-3 space-y-2"
                          style={{
                            backgroundColor: 'var(--bg-canvas)',
                            borderColor:
                              pastePreview.warnings.length > 0
                                ? 'rgba(245,158,11,0.45)'
                                : 'var(--accent-border)',
                          }}
                        >
                          <div className="flex items-center justify-between gap-2 flex-wrap">
                            <span className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                              实时洗噪提取预览
                            </span>
                            <div className="flex items-center gap-1.5">
                              {pastePreview.jd_text && pastePreview.jd_text !== pasteJdText.trim() && (
                                <button
                                  type="button"
                                  onClick={() => setPasteJdText(pastePreview.jd_text)}
                                  className="px-2 py-0.5 rounded border text-[11px] cursor-pointer"
                                  style={{
                                    borderColor: 'var(--accent-border)',
                                    color: 'var(--accent)',
                                  }}
                                >
                                  仅保留洗净后 JD
                                </button>
                              )}
                              <button
                                type="button"
                                onClick={() => {
                                  setPasteJdText('')
                                  setPastePreview(null)
                                }}
                                className="px-2 py-0.5 rounded border text-[11px] cursor-pointer"
                                style={{
                                  borderColor: 'var(--border-default)',
                                  color: 'var(--text-muted)',
                                }}
                              >
                                清空输入框
                              </button>
                            </div>
                          </div>

                          <div className="flex flex-wrap gap-1.5 text-[11px]">
                            <span
                              className="px-2 py-0.5 rounded border font-mono-num"
                              style={{
                                backgroundColor: 'var(--accent-soft)',
                                borderColor: 'var(--accent-border)',
                                color: 'var(--accent)',
                              }}
                            >
                              已过滤 {pastePreview.noise_lines_removed} 行页面噪音
                            </span>
                            <span
                              className="px-2 py-0.5 rounded border font-mono-num"
                              style={{
                                backgroundColor: pastePreview.jd_text
                                  ? 'var(--accent-soft)'
                                  : 'var(--warn-soft)',
                                borderColor: pastePreview.jd_text
                                  ? 'var(--accent-border)'
                                  : 'rgba(245,158,11,0.35)',
                                color: pastePreview.jd_text ? 'var(--accent)' : 'var(--warn)',
                              }}
                            >
                              {pastePreview.jd_text
                                ? `已提取纯 JD（${pastePreview.jd_text.length} 字）`
                                : '未提取到 JD 正文'}
                            </span>
                            {pastePreview.salary_raw && (
                              <span className="panel-subtle px-2 py-0.5 rounded font-mono-num">
                                薪资 {pastePreview.salary_raw}
                              </span>
                            )}
                            {pastePreview.company_full_name && (
                              <span className="panel-subtle px-2 py-0.5 rounded">
                                工商：{pastePreview.company_full_name}
                              </span>
                            )}
                            {pastePreview.work_address && (
                              <span className="panel-subtle px-2 py-0.5 rounded">
                                地址：{pastePreview.work_address}
                              </span>
                            )}
                          </div>

                          {pastePreview.warnings.length > 0 && (
                            <div
                              className="p-2 rounded border space-y-1 leading-relaxed"
                              style={{
                                backgroundColor: 'var(--warn-soft)',
                                borderColor: 'rgba(245,158,11,0.4)',
                                color: 'var(--warn)',
                              }}
                            >
                              {pastePreview.warnings.map((w) => (
                                <div key={w}>⚠ {w}</div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}

                      <div className="flex justify-end">
                        <button
                          type="button"
                          disabled={savingJd}
                          onClick={() => void handleSaveManualJd()}
                          className="px-4 py-2 rounded-md text-xs font-medium cursor-pointer disabled:opacity-60"
                          style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                        >
                          {savingJd ? '智能洗噪入库中...' : '洗噪保存并补齐当前岗位'}
                        </button>
                      </div>
                    </div>
                  </div>
                )}

                {/* Tab 4: 标记与备注 */}
                {drawerTab === 'notes' && (
                  <div className="space-y-3">
                    <h3 className="text-sm font-semibold">人工标记与备注</h3>
                    <textarea
                      rows={5}
                      value={drawerNote}
                      onChange={(e) => setDrawerNote(e.target.value)}
                      placeholder="记录个人看法、HR 回复、待核实问题（如是否双休、出差频率）..."
                      className="input-field w-full rounded-md px-3 py-2 text-sm"
                    />
                    <div className="flex items-center justify-between gap-2 flex-wrap">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        {(['favorite', 'pending_analysis', 'ignored', 'none'] as JobActionStatus[]).map(
                          (st) => (
                            <button
                              key={st}
                              type="button"
                              onClick={() => void handleAction(drawerJob.id, st, drawerNote)}
                              className="px-3 py-1.5 rounded border text-xs cursor-pointer"
                              style={{
                                borderColor:
                                  drawerJob.action_status === st
                                    ? 'var(--accent-border)'
                                    : 'var(--border-default)',
                                backgroundColor:
                                  drawerJob.action_status === st
                                    ? 'var(--accent-soft)'
                                    : 'transparent',
                                color:
                                  drawerJob.action_status === st
                                    ? 'var(--accent)'
                                    : 'var(--text-secondary)',
                              }}
                            >
                              {actionStatusLabel(st)}
                            </button>
                          )
                        )}
                      </div>
                      <span className="text-[11px] font-mono-num" style={{ color: 'var(--text-muted)' }}>
                        更新于 {formatTime(drawerJob.last_seen_at)}
                      </span>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}

      {/* V2.3 零风控批量收录 / 跨平台表格导入弹窗（3 Tab） */}
      {importModalOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
        >
          <div
            className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-lg border p-5 space-y-4"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-default)',
            }}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-bold">批量导入 / 零风控收录新岗位</h2>
                <p className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>
                  全程 100% 零风控、自动去重入库并按当前激活画像执行硬排雷，轻松 1 次扩充 15–50 个真实岗位。
                </p>
              </div>
              <button
                type="button"
                onClick={() => setImportModalOpen(false)}
                className="p-1.5 rounded-md cursor-pointer"
                style={{ color: 'var(--text-secondary)' }}
                aria-label="关闭弹窗"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* 3 Tab 切换 */}
            <div
              className="grid grid-cols-3 rounded-md border p-1 gap-1 text-xs"
              style={{
                backgroundColor: 'var(--bg-canvas)',
                borderColor: 'var(--border-default)',
              }}
            >
              {[
                { key: 'list' as const, label: 'BOSS 列表整页批量粘贴' },
                { key: 'table' as const, label: 'Excel / CSV 岗位表' },
                { key: 'single' as const, label: '单条详情页完整 JD' },
              ].map((t) => (
                <button
                  key={t.key}
                  type="button"
                  onClick={() => {
                    setImportTab(t.key)
                    setImportError(null)
                    setImportBatchSuccess(null)
                  }}
                  className="py-2 px-2 rounded font-medium cursor-pointer truncate"
                  style={{
                    backgroundColor: importTab === t.key ? 'var(--accent-soft)' : 'transparent',
                    color: importTab === t.key ? 'var(--accent)' : 'var(--text-secondary)',
                  }}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {importError && (
              <div
                className="p-3 rounded-md border text-xs"
                style={{
                  backgroundColor: 'var(--danger-soft)',
                  borderColor: 'rgba(244,63,94,0.35)',
                  color: 'var(--danger)',
                }}
              >
                {importError}
              </div>
            )}

            {importBatchSuccess && (
              <div
                className="p-3 rounded-md border text-xs"
                style={{
                  backgroundColor: 'var(--accent-soft)',
                  borderColor: 'var(--accent-border)',
                  color: 'var(--accent)',
                }}
              >
                ✓ {importBatchSuccess}
              </div>
            )}

            {/* Tab 1: BOSS 搜索列表页整页批量粘贴 */}
            {importTab === 'list' && (
              <form onSubmit={(e) => void handleImportBossList(e)} className="space-y-3">
                <p className="text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                  在浏览器打开任意 BOSS 搜索结果列表页（含 15–30 个岗位卡片）→ 按 <strong>Ctrl+A → Ctrl+C</strong> 整页复制 → 粘贴到下方即可按「薪资锚点」自动批量拆解。
                </p>
                <label className="space-y-1 block text-xs">
                  <span style={{ color: 'var(--text-secondary)' }}>默认城市（卡片中未标出时兜底）</span>
                  <input
                    type="text"
                    value={importListCity}
                    onChange={(e) => setImportListCity(e.target.value)}
                    placeholder="深圳"
                    className="input-field w-40 rounded-md px-3 py-1.5"
                  />
                </label>
                <textarea
                  rows={8}
                  value={importListText}
                  onChange={(e) => setImportListText(e.target.value)}
                  placeholder="在这里整页粘贴 BOSS 搜索列表页文本，下方会自动实时预览拆解出的岗位清单..."
                  className="input-field w-full rounded-md px-3 py-2 text-xs"
                />
                {importListPreview && (
                  <div
                    className="rounded-md border p-3 space-y-2 text-xs"
                    style={{
                      backgroundColor: 'var(--bg-canvas)',
                      borderColor:
                        importListPreview.parsed_count > 0
                          ? 'var(--accent-border)'
                          : 'rgba(245,158,11,0.45)',
                    }}
                  >
                    <div className="flex items-center justify-between flex-wrap gap-2">
                      <span className="font-semibold" style={{ color: 'var(--accent)' }}>
                        已实时拆解 {importListPreview.parsed_count} 个岗位卡片
                      </span>
                      {importListPreview.skipped_blocks > 0 && (
                        <span style={{ color: 'var(--text-muted)' }}>
                          过滤重复/噪音 {importListPreview.skipped_blocks} 块
                        </span>
                      )}
                    </div>
                    {importListPreview.items.length > 0 && (
                      <div className="max-h-36 overflow-y-auto space-y-1 text-[11px]">
                        {importListPreview.items.slice(0, 12).map((it, idx) => (
                          <div
                            key={`${it.title}-${it.company_name}-${idx}`}
                            className="flex items-center justify-between gap-2 py-1 border-b"
                            style={{ borderColor: 'var(--border-default)' }}
                          >
                            <span className="truncate font-medium">
                              {idx + 1}. {it.title} · <span style={{ color: 'var(--text-secondary)' }}>{it.company_name}</span>
                            </span>
                            <span className="font-mono-num shrink-0" style={{ color: 'var(--accent)' }}>
                              {it.salary_raw || '面议'}
                            </span>
                          </div>
                        ))}
                        {importListPreview.items.length > 12 && (
                          <div className="text-center pt-1" style={{ color: 'var(--text-muted)' }}>
                            ……其余 {importListPreview.items.length - 12} 条将在确认后一并入库
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
                <div className="flex items-center justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setImportModalOpen(false)}
                    className="px-4 py-2 rounded-md border text-xs cursor-pointer"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
                  >
                    关闭
                  </button>
                  <button
                    type="submit"
                    disabled={importingJob}
                    className="px-5 py-2 rounded-md text-xs font-medium cursor-pointer disabled:opacity-60"
                    style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                  >
                    {importingJob
                      ? '批量入库中...'
                      : `确认批量入库${importListPreview?.parsed_count ? `（${importListPreview.parsed_count} 条）` : ''}`}
                  </button>
                </div>
              </form>
            )}

            {/* Tab 2: Excel / CSV 跨平台表格导入 */}
            {importTab === 'table' && (
              <form onSubmit={(e) => void handleImportTableFile(e)} className="space-y-3">
                <div className="flex items-start justify-between gap-2 flex-wrap">
                  <p className="text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                    支持从猎聘、智联、前程无忧、拉勾、实习僧或自己整理的 Excel（<code>.xlsx</code>）/ <code>.csv</code> / <code>.tsv</code> 表格一键批量导入，自动识别中英文表头。
                  </p>
                  <a
                    href={api.getJobsImportTemplateUrl()}
                    download="job_import_template.csv"
                    className="px-3 py-1.5 rounded border text-xs font-medium shrink-0"
                    style={{
                      borderColor: 'var(--accent-border)',
                      color: 'var(--accent)',
                      backgroundColor: 'var(--accent-soft)',
                    }}
                  >
                    下载标准 CSV 模板
                  </a>
                </div>
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <label className="space-y-1">
                    <span style={{ color: 'var(--text-secondary)' }}>默认城市</span>
                    <input
                      type="text"
                      value={importTableCity}
                      onChange={(e) => setImportTableCity(e.target.value)}
                      placeholder="深圳"
                      className="input-field w-full rounded-md px-3 py-1.5"
                    />
                  </label>
                  <label className="space-y-1">
                    <span style={{ color: 'var(--text-secondary)' }}>默认渠道标记</span>
                    <select
                      value={importTablePlatform}
                      onChange={(e) => setImportTablePlatform(e.target.value)}
                      className="input-field w-full rounded-md px-3 py-1.5"
                    >
                      <option value="manual_table">多渠道表格（自动按平台列识别）</option>
                      <option value="zhipin">BOSS 直聘</option>
                      <option value="liepin">猎聘</option>
                      <option value="zhaopin">智联招聘</option>
                      <option value="51job">前程无忧</option>
                      <option value="lagou">拉勾</option>
                    </select>
                  </label>
                </div>
                <label
                  className="block rounded-md border border-dashed p-6 text-center cursor-pointer text-xs space-y-1"
                  style={{ borderColor: 'var(--border-strong)', backgroundColor: 'var(--bg-canvas)' }}
                >
                  <input
                    type="file"
                    accept=".xlsx,.csv,.tsv"
                    className="hidden"
                    onChange={(e) => setImportTableFile(e.target.files?.[0] ?? null)}
                  />
                  <div className="font-medium" style={{ color: 'var(--accent)' }}>
                    {importTableFile
                      ? `已选择：${importTableFile.name}（${(importTableFile.size / 1024).toFixed(1)} KB）`
                      : '点击选择 .xlsx / .csv / .tsv 文件'}
                  </div>
                  <div style={{ color: 'var(--text-muted)' }}>
                    自动映射：岗位名称、公司名称、薪资、城市、经验、学历、福利、岗位职责、链接、平台
                  </div>
                </label>
                <div className="flex items-center justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setImportModalOpen(false)}
                    className="px-4 py-2 rounded-md border text-xs cursor-pointer"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
                  >
                    关闭
                  </button>
                  <button
                    type="submit"
                    disabled={importingJob || !importTableFile}
                    className="px-5 py-2 rounded-md text-xs font-medium cursor-pointer disabled:opacity-60"
                    style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                  >
                    {importingJob ? '解析导入中...' : '上传并批量导入'}
                  </button>
                </div>
              </form>
            )}

            {/* Tab 3: 单条详情页完整 JD 粘贴（原有能力） */}
            {importTab === 'single' && (
              <form onSubmit={handleImportPastedJob} className="space-y-3">
                <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                  在浏览器打开任意 BOSS 职位详情页 → 按 <strong>Ctrl+A → Ctrl+C</strong> 整页复制 → 粘贴到下方，自动洗噪提取纯 JD 与工商信息。
                </p>

                <label className="space-y-1.5 block text-xs">
                  <span style={{ color: 'var(--text-secondary)' }}>
                    选填：BOSS 详情页链接（有助于后续去重与直接跳转）
                  </span>
                  <input
                    type="text"
                    value={importSourceUrl}
                    onChange={(e) => setImportSourceUrl(e.target.value)}
                    placeholder="https://www.zhipin.com/job_detail/xxxx.html"
                    className="input-field w-full rounded-md px-3 py-2 font-mono-num"
                  />
                </label>

                <label className="space-y-1.5 block text-xs">
                  <span style={{ color: 'var(--text-secondary)' }}>
                    必填：整页粘贴文本（自动清洗导航与版权噪音，缺失字段留空绝不编造）
                  </span>
                  <textarea
                    rows={7}
                    value={importRawText}
                    onChange={(e) => setImportRawText(e.target.value)}
                    placeholder="在这里粘贴 BOSS 职位详情页文本（粘贴后下方会实时预览清洗出的标题、薪资、工商信息与纯 JD）..."
                    className="input-field w-full rounded-md px-3 py-2 text-sm"
                  />
                </label>

                {importPreview && (
                  <div
                    className="rounded-md border p-3 space-y-2 text-xs"
                    style={{
                      backgroundColor: 'var(--bg-canvas)',
                      borderColor:
                        importPreview.warnings.length > 0
                          ? 'rgba(245,158,11,0.45)'
                          : 'var(--accent-border)',
                    }}
                  >
                    <div className="flex flex-wrap gap-1.5 text-[11px]">
                      <span
                        className="px-2 py-0.5 rounded border font-mono-num"
                        style={{
                          backgroundColor: 'var(--accent-soft)',
                          borderColor: 'var(--accent-border)',
                          color: 'var(--accent)',
                        }}
                      >
                        已过滤 {importPreview.noise_lines_removed} 行噪音
                      </span>
                      {importPreview.title && (
                        <span className="panel-subtle px-2 py-0.5 rounded font-medium">
                          标题：{importPreview.title}
                        </span>
                      )}
                      {importPreview.salary_raw && (
                        <span className="panel-subtle px-2 py-0.5 rounded font-mono-num">
                          薪资：{importPreview.salary_raw}
                        </span>
                      )}
                      {importPreview.company_name && (
                        <span className="panel-subtle px-2 py-0.5 rounded">
                          公司：{importPreview.company_name}
                        </span>
                      )}
                      <span
                        className="px-2 py-0.5 rounded border font-mono-num"
                        style={{
                          backgroundColor: importPreview.jd_text
                            ? 'var(--accent-soft)'
                            : 'var(--warn-soft)',
                          borderColor: importPreview.jd_text
                            ? 'var(--accent-border)'
                            : 'rgba(245,158,11,0.35)',
                          color: importPreview.jd_text ? 'var(--accent)' : 'var(--warn)',
                        }}
                      >
                        {importPreview.jd_text
                          ? `已提取纯 JD（${importPreview.jd_text.length} 字）`
                          : '未提取到 JD 正文'}
                      </span>
                    </div>
                    {importPreview.warnings.length > 0 && (
                      <div
                        className="p-2 rounded border space-y-1 leading-relaxed"
                        style={{
                          backgroundColor: 'var(--warn-soft)',
                          borderColor: 'rgba(245,158,11,0.4)',
                          color: 'var(--warn)',
                        }}
                      >
                        {importPreview.warnings.map((w) => (
                          <div key={w}>⚠ {w}</div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                <div className="flex items-center justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setImportModalOpen(false)}
                    className="px-4 py-2 rounded-md border text-xs cursor-pointer"
                    style={{
                      borderColor: 'var(--border-default)',
                      color: 'var(--text-secondary)',
                    }}
                  >
                    取消
                  </button>
                  <button
                    type="submit"
                    disabled={importingJob}
                    className="px-5 py-2 rounded-md text-xs font-medium cursor-pointer disabled:opacity-60"
                    style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                  >
                    {importingJob ? '解析入库中...' : '智能解析并入库'}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {/* 底部悬浮横向对比工具条 */}
      {compareIds.length > 0 && (
        <div
          className="fixed bottom-4 left-1/2 -translate-x-1/2 z-40 rounded-lg border px-4 py-2.5 shadow-xl flex items-center gap-3 flex-wrap max-w-[92vw]"
          style={{
            backgroundColor: 'var(--bg-surface)',
            borderColor: 'var(--accent-border)',
          }}
        >
          <span className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
            已选对比（{compareIds.length}/3）：
          </span>
          <div className="flex items-center gap-1.5 flex-wrap">
            {compareIds.map((cid) => {
              const found = jobs.find((j) => j.id === cid)
              return (
                <button
                  key={cid}
                  type="button"
                  onClick={() => toggleCompare(cid)}
                  className="px-2 py-0.5 rounded border text-[11px] inline-flex items-center gap-1 cursor-pointer"
                  style={{
                    backgroundColor: 'var(--bg-surface-elevated)',
                    borderColor: 'var(--border-default)',
                  }}
                >
                  <span>{found?.company?.name ?? `#${cid}`}</span>
                  <X className="w-3 h-3 opacity-60" />
                </button>
              )
            })}
          </div>
          <button
            type="button"
            disabled={compareIds.length < 2}
            onClick={() => setCompareModalOpen(true)}
            className="px-3.5 py-1.5 rounded text-xs font-medium cursor-pointer disabled:opacity-50"
            style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
          >
            开始横向对比{compareIds.length < 2 ? '（至少 2 个）' : ''}
          </button>
          <button
            type="button"
            onClick={() => setCompareIds([])}
            className="px-2.5 py-1.5 rounded border text-xs cursor-pointer"
            style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
          >
            清空
          </button>
        </div>
      )}

      {/* 横向对比弹窗 */}
      {compareModalOpen && (
        <JobCompareModal
          jobIds={compareIds}
          onClose={() => setCompareModalOpen(false)}
          onRemoveJob={(id) =>
            setCompareIds((prev) => {
              const next = prev.filter((x) => x !== id)
              if (next.length === 0) setCompareModalOpen(false)
              return next
            })
          }
          onOpenJob={(id) => {
            setCompareModalOpen(false)
            void openJobDrawer(id)
          }}
        />
      )}
    </div>
  )
}
