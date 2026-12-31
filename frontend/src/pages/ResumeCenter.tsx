import { useCallback, useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  Check,
  Copy,
  Download,
  ExternalLink,
  FileDown,
  FileText,
  GitCompare,
  Lock,
  Paperclip,
  PenSquare,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
} from 'lucide-react'
import {
  api,
  formatTime,
  IS_STATIC_DEMO,
  type JobItem,
  type ResumeItem,
  type ResumeVersionDetail,
  type ResumeVersionItem,
  type ResumeVersionStatus,
} from '../api/client'
import { DeliveryQueuePanel } from '../components/DeliveryQueuePanel'
import { ResumeDiffView } from '../components/ResumeDiffView'

interface ResumeCenterProps {
  initialJobId?: number | null
  onConsumeJobId?: () => void
  workspaceRev: number
}

const STATUS_LABEL: Record<ResumeVersionStatus, string> = {
  draft: '草稿微调中',
  ready: '可投递定稿',
  archived: '已归档',
}

const ENGINE_LABEL: Record<string, string> = {
  agent: 'Agent 精改',
  openai_compatible: '外接 API',
  ollama: '本地 Ollama',
  local_rule: '本地初稿',
  manual: '人工编写',
}

export function ResumeCenter({
  initialJobId,
  onConsumeJobId,
  workspaceRev,
}: ResumeCenterProps) {
  const [centerView, setCenterView] = useState<'studio' | 'queue'>('studio')
  const [pendingDeliveryCount, setPendingDeliveryCount] = useState(0)
  const [queueRefreshSignal, setQueueRefreshSignal] = useState(0)
  const [preparingDelivery, setPreparingDelivery] = useState(false)

  // 原件上传引用
  const uploadNewRef = useRef<HTMLInputElement | null>(null)
  const attachFileRef = useRef<HTMLInputElement | null>(null)
  const [uploadingOriginal, setUploadingOriginal] = useState(false)

  const [resumes, setResumes] = useState<ResumeItem[]>([])
  const [jobs, setJobs] = useState<JobItem[]>([])
  const [versions, setVersions] = useState<ResumeVersionItem[]>([])
  const [statusFilter, setStatusFilter] = useState<'all' | ResumeVersionStatus>('all')

  const [selectedBaseResumeId, setSelectedBaseResumeId] = useState<number | ''>('')
  const [selectedJobId, setSelectedJobId] = useState<number | ''>('')

  const [activeVersionId, setActiveVersionId] = useState<number | null>(null)
  const [activeDetail, setActiveDetail] = useState<ResumeVersionDetail | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailTab, setDetailTab] = useState<'diff' | 'edit' | 'preview'>('diff')

  // 编辑器表单
  const [editName, setEditName] = useState('')
  const [editCompany, setEditCompany] = useState('')
  const [editRole, setEditRole] = useState('')
  const [editStatus, setEditStatus] = useState<ResumeVersionStatus>('draft')
  const [editNote, setEditNote] = useState('')
  const [editText, setEditText] = useState('')
  const [saving, setSaving] = useState(false)

  // 导出与脱敏
  const [maskPii, setMaskPii] = useState(false)

  // 定制生成状态
  const [loading, setLoading] = useState(true)
  const [tailoring, setTailoring] = useState(false)
  const [agentPrompt, setAgentPrompt] = useState<string | null>(null)
  const [agentPromptTitle, setAgentPromptTitle] = useState('')
  const [agentKeywords, setAgentKeywords] = useState<string[]>([])
  const [agentGaps, setAgentGaps] = useState<string[]>([])
  const [copiedPrompt, setCopiedPrompt] = useState(false)
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const selectedResumeObj =
    resumes.find((r) => r.id === Number(selectedBaseResumeId)) ?? null

  const syncEditorFromDetail = (d: ResumeVersionDetail) => {
    setEditName(d.version_name)
    setEditCompany(d.target_company)
    setEditRole(d.target_role)
    setEditStatus(d.status)
    setEditNote(d.note)
    setEditText(d.tailored_text)
  }

  const loadVersionDetail = useCallback(async (id: number) => {
    setDetailLoading(true)
    try {
      const detail = await api.getResumeVersion(id)
      setActiveDetail(detail)
      syncEditorFromDetail(detail)
    } catch (e) {
      setNotice({ type: 'err', text: e instanceof Error ? e.message : '加载定制版本详情失败' })
    } finally {
      setDetailLoading(false)
    }
  }, [])

  const loadAll = useCallback(
    async (preferVersionId?: number | null) => {
      setLoading(true)
      try {
        const [rs, jobsRes, vs, delivRes] = await Promise.all([
          api.listResumes(),
          api.listJobs({ screen_status: 'qualified', sort: 'score', page: 1, page_size: 100 }),
          api.listResumeVersions({ status: statusFilter }),
          api.listDeliveries().catch(() => null),
        ])
        setResumes(rs)
        setJobs(jobsRes.data)
        setVersions(vs)
        if (delivRes) setPendingDeliveryCount(delivRes.counts.pending_confirm)

        setSelectedBaseResumeId((prev) => {
          if (prev && rs.some((r) => r.id === prev)) return prev
          const primary = rs.find((r) => r.is_primary) ?? rs[0]
          return primary ? primary.id : ''
        })
        setSelectedJobId((prev) => {
          if (initialJobId && jobsRes.data.some((j) => j.id === initialJobId)) return initialJobId
          if (prev && jobsRes.data.some((j) => j.id === prev)) return prev
          return jobsRes.data[0]?.id ?? ''
        })

        const targetId =
          preferVersionId !== undefined
            ? preferVersionId
            : activeVersionId && vs.some((v) => v.id === activeVersionId)
              ? activeVersionId
              : vs[0]?.id ?? null
        setActiveVersionId(targetId)
        if (targetId) {
          await loadVersionDetail(targetId)
        } else {
          setActiveDetail(null)
        }
      } catch (e) {
        setNotice({ type: 'err', text: e instanceof Error ? e.message : '加载简历中心失败' })
      } finally {
        setLoading(false)
      }
    },
    [statusFilter, initialJobId, activeVersionId, loadVersionDetail]
  )

  useEffect(() => {
    void loadAll()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, workspaceRev])

  useEffect(() => {
    if (!initialJobId) return
    setCenterView('studio')
    setSelectedJobId(initialJobId)
    setNotice({
      type: 'ok',
      text: `已自动锁定目标岗位 #${initialJobId}，点击上方「AI 定向改写」或「生成本地对齐初稿」即可开始定制。`,
    })
    onConsumeJobId?.()
  }, [initialJobId, onConsumeJobId])

  const handleUploadNewOriginal = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setUploadingOriginal(true)
    setNotice(null)
    try {
      const saved = await api.uploadResume(file, '', resumes.length === 0)
      setSelectedBaseResumeId(saved.id)
      const slotHint =
        saved.original_file_ext === 'docx'
          ? `（已识别 ${saved.editable_slots_count ?? 0} 个可改写槽位，严格锁定 ${saved.locked_slots_count ?? 0} 个身份/公司/时间/学历槽位）`
          : '（已存档原件，导出时使用 A4 高保真排版）'
      setNotice({
        type: 'ok',
        text: `已存档通用简历原件「${saved.name}」${slotHint}`,
      })
      await loadAll()
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : '上传原件失败' })
    } finally {
      setUploadingOriginal(false)
    }
  }

  const handleAttachOriginalToCurrent = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file || !selectedBaseResumeId) return
    setUploadingOriginal(true)
    setNotice(null)
    try {
      const saved = await api.attachResumeFile(Number(selectedBaseResumeId), file, false)
      const slotHint =
        saved.original_file_ext === 'docx'
          ? `已提取 ${saved.editable_slots_count ?? 0} 个可改写槽位 / 锁定 ${saved.locked_slots_count ?? 0} 个核心身份槽位，后续导出将 100% 保留原 Word 排版与照片！`
          : '已存档原件文件。'
      setNotice({
        type: 'ok',
        text: `已为「${saved.name}」绑定原件「${saved.file_name}」：${slotHint}`,
      })
      await loadAll()
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : '绑定原件失败' })
    } finally {
      setUploadingOriginal(false)
    }
  }

  const handlePrepareDelivery = async () => {
    if (!activeDetail?.job_id) {
      setNotice({ type: 'err', text: '当前版本未关联目标岗位，无法加入投递队列' })
      return
    }
    setPreparingDelivery(true)
    setNotice(null)
    try {
      const res = await api.prepareDelivery({
        job_id: activeDetail.job_id,
        resume_version_id: activeDetail.id,
      })
      setQueueRefreshSignal((s) => s + 1)
      setCenterView('queue')
      const modeTip =
        res.layout_mode === 'original-docx-wps-pdf'
          ? '已通过 WPS 按原 Word 排版导出定制 PDF/DOCX 附件'
          : '已生成 A4 标准排版定制 PDF/DOCX 附件'
      const dupTip = res.already_delivered_warning
        ? '｜注意：该岗位此前已发起过沟通，请核实避免重复打招呼。'
        : ''
      setNotice({
        type: 'ok',
        text: `已加入待确认投递队列！${modeTip}并生成定制打招呼话术，请审阅后点「确认投递」。${dupTip}`,
      })
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : '生成投递包失败' })
    } finally {
      setPreparingDelivery(false)
    }
  }

  const handleTailor = async (createLocalDraft: boolean) => {
    if (!selectedJobId) {
      setNotice({ type: 'err', text: '请先选择要投递的目标岗位' })
      return
    }
    if (resumes.length === 0) {
      setNotice({ type: 'err', text: '请先上传通用简历原件' })
      return
    }
    setTailoring(true)
    setNotice(null)
    try {
      const res = await api.tailorResume({
        job_id: Number(selectedJobId),
        base_resume_id: selectedBaseResumeId ? Number(selectedBaseResumeId) : undefined,
        create_local_draft: createLocalDraft,
      })
      if (res.version) {
        setAgentPrompt(res.agent_prompt)
        setAgentPromptTitle(
          res.mode === 'local_rule'
            ? '可选：把下方指令发给 Antigravity Agent 做深度精改'
            : ''
        )
        setAgentKeywords(res.version.matched_keywords ?? [])
        setAgentGaps(res.version.unmatched_gaps ?? [])
        setDetailTab('diff')
        await loadAll(res.version.id)
        setNotice({
          type: 'ok',
          text:
            res.mode === 'local_rule'
              ? `已零编造生成本地对齐初稿「${res.version.version_name}」，可查看 Diff、微调或直接「加入待确认投递队列」！`
              : `已通过外接模型生成定制简历「${res.version.version_name}」，请核对真实性哨兵提示。`,
        })
      } else if (res.agent_prompt) {
        setAgentPrompt(res.agent_prompt)
        setAgentPromptTitle(
          `为「${res.company_name || ''} · ${res.job_title || ''}」定向改简历的 Agent 指令`
        )
        setAgentKeywords(res.suggested_matched_keywords ?? [])
        setAgentGaps(res.suggested_unmatched_gaps ?? [])
        setNotice({
          type: 'ok',
          text: '已生成带【零编造红线】的定向改写指令，复制到 Antigravity 对话即可自动写回定制版本；也可先点「生成本地对齐初稿」。',
        })
      }
    } catch (e) {
      setNotice({ type: 'err', text: e instanceof Error ? e.message : '定制简历失败' })
    } finally {
      setTailoring(false)
    }
  }

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!activeDetail) return
    if (editText.trim().length < 10) {
      setNotice({ type: 'err', text: '简历正文至少需要 10 个字' })
      return
    }
    setSaving(true)
    setNotice(null)
    try {
      const updated = await api.updateResumeVersion(activeDetail.id, {
        version_name: editName.trim() || activeDetail.version_name,
        target_company: editCompany.trim(),
        target_role: editRole.trim(),
        tailored_text: editText.trim(),
        status: editStatus,
        note: editNote.trim(),
      })
      setActiveDetail(updated)
      syncEditorFromDetail(updated)
      setVersions((prev) => prev.map((v) => (v.id === updated.id ? updated : v)))
      setNotice({
        type: 'ok',
        text: `已保存修改并重算 Diff（相似度 ${updated.diff.stats.similarity_pct.toFixed(1)}%）`,
      })
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : '保存失败' })
    } finally {
      setSaving(false)
    }
  }

  const handleDeleteVersion = async (v: ResumeVersionItem) => {
    if (!window.confirm(`确定删除定制版本「${v.version_name}」吗？（不会影响你的原始简历）`)) return
    try {
      await api.deleteResumeVersion(v.id)
      const nextList = versions.filter((item) => item.id !== v.id)
      setVersions(nextList)
      if (activeVersionId === v.id) {
        const nextId = nextList[0]?.id ?? null
        setActiveVersionId(nextId)
        if (nextId) {
          await loadVersionDetail(nextId)
        } else {
          setActiveDetail(null)
        }
      }
      setNotice({ type: 'ok', text: `已删除版本「${v.version_name}」` })
    } catch (err) {
      setNotice({ type: 'err', text: err instanceof Error ? err.message : '删除失败' })
    }
  }

  const handleCopyPrompt = async () => {
    if (!agentPrompt) return
    try {
      await navigator.clipboard.writeText(agentPrompt)
      setCopiedPrompt(true)
      window.setTimeout(() => setCopiedPrompt(false), 2000)
    } catch {
      // ignore
    }
  }

  return (
    <div className="space-y-5 animate-rise">
      {/* 隐藏文件选择器 */}
      <input
        ref={uploadNewRef}
        type="file"
        accept=".docx,.pdf,.txt,.md"
        className="hidden"
        onChange={(e) => void handleUploadNewOriginal(e)}
      />
      <input
        ref={attachFileRef}
        type="file"
        accept=".docx,.pdf,.txt,.md"
        className="hidden"
        onChange={(e) => void handleAttachOriginalToCurrent(e)}
      />

      {/* 页头 */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI 简历定制与投递中心</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            存档通用 Word / PDF 简历原件，按岗位原位保真改写，人工确认后安全发送 BOSS 打招呼并跟踪进度
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadAll()}
          disabled={loading}
          className="min-h-[38px] px-4 rounded-md border flex items-center gap-1.5 text-sm cursor-pointer self-start sm:self-auto"
          style={{
            backgroundColor: 'var(--bg-surface)',
            borderColor: 'var(--border-default)',
          }}
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          <span>刷新</span>
        </button>
      </div>

      {/* 双主视图切换 */}
      <div
        className="inline-flex rounded-md border p-1 gap-1"
        style={{
          backgroundColor: 'var(--bg-surface)',
          borderColor: 'var(--border-default)',
        }}
      >
        <button
          type="button"
          onClick={() => setCenterView('studio')}
          className="px-4 py-2 rounded text-sm font-medium inline-flex items-center gap-1.5 cursor-pointer"
          style={{
            backgroundColor: centerView === 'studio' ? 'var(--accent-soft)' : 'transparent',
            color: centerView === 'studio' ? 'var(--accent)' : 'var(--text-secondary)',
          }}
        >
          <FileText className="w-4 h-4" />
          <span>简历定向改写与版本库（{versions.length}）</span>
        </button>
        <button
          type="button"
          onClick={() => setCenterView('queue')}
          className="px-4 py-2 rounded text-sm font-medium inline-flex items-center gap-1.5 cursor-pointer"
          style={{
            backgroundColor: centerView === 'queue' ? 'var(--accent-soft)' : 'transparent',
            color: centerView === 'queue' ? 'var(--accent)' : 'var(--text-secondary)',
          }}
        >
          <Send className="w-4 h-4" />
          <span>待确认投递队列与进度</span>
          {pendingDeliveryCount > 0 && (
            <span
              className="px-1.5 py-0.5 rounded-full text-[11px] font-mono-num font-bold"
              style={{ backgroundColor: 'var(--warn)', color: '#111827' }}
            >
              {pendingDeliveryCount}
            </span>
          )}
        </button>
      </div>

      {notice && centerView === 'studio' && (
        <div
          className="p-3.5 rounded-lg border text-sm"
          style={{
            backgroundColor:
              notice.type === 'ok' ? 'var(--accent-soft)' : 'var(--danger-soft)',
            borderColor:
              notice.type === 'ok' ? 'var(--accent-border)' : 'rgba(244,63,94,0.35)',
            color: notice.type === 'ok' ? 'var(--accent)' : 'var(--danger)',
          }}
        >
          {notice.text}
        </div>
      )}

      {centerView === 'queue' ? (
        <DeliveryQueuePanel
          refreshSignal={queueRefreshSignal}
          onCountsChange={setPendingDeliveryCount}
        />
      ) : (
        <>
          {/* 顶部通用简历原件档案 + 新建定向定制卡 */}
          <section className="panel-card rounded-lg p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b" style={{ borderColor: 'var(--border-default)' }}>
              <div className="space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <Paperclip className="w-4 h-4" style={{ color: 'var(--accent)' }} />
                  <h2 className="text-base font-semibold">通用简历原件档案</h2>
                  {selectedResumeObj?.has_original_file && selectedResumeObj.original_file_ext === 'docx' ? (
                    <span
                      className="px-2 py-0.5 rounded border text-[11px] font-medium"
                      style={{
                        backgroundColor: 'var(--accent-soft)',
                        borderColor: 'var(--accent-border)',
                        color: 'var(--accent)',
                      }}
                    >
                      已存档 Word 原件 · 100% 原位保真（可改 {selectedResumeObj.editable_slots_count ?? 0} / 锁定 {selectedResumeObj.locked_slots_count ?? 0}）
                    </span>
                  ) : selectedResumeObj?.has_original_file ? (
                    <span
                      className="px-2 py-0.5 rounded border text-[11px]"
                      style={{ borderColor: 'var(--border-default)', color: 'var(--info)' }}
                    >
                      已存档 {selectedResumeObj.original_file_ext?.toUpperCase()} 原件
                    </span>
                  ) : (
                    <span
                      className="px-2 py-0.5 rounded border text-[11px]"
                      style={{
                        borderColor: 'rgba(245,158,11,0.4)',
                        backgroundColor: 'var(--warn-soft)',
                        color: 'var(--warn)',
                      }}
                    >
                      尚未绑定 .docx 原件（建议上传 Word 原件保留排版与照片）
                    </span>
                  )}
                </div>
                <p className="text-xs flex items-center gap-1.5" style={{ color: 'var(--text-muted)' }}>
                  <Lock className="w-3.5 h-3.5" />
                  <span>标准严格模式：自动锁定姓名、照片、联系方式、公司名、时间段、学历与真实数字，仅优化意向标题、核心优势与经历表达</span>
                </p>
              </div>
              <div className="flex items-center gap-2 flex-wrap shrink-0">
                <button
                  type="button"
                  disabled={uploadingOriginal}
                  onClick={() => uploadNewRef.current?.click()}
                  className="min-h-[34px] px-3 rounded-md text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
                  style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                >
                  <Upload className="w-3.5 h-3.5" />
                  <span>{uploadingOriginal ? '存档中...' : '上传通用简历原件 (.docx/.pdf)'}</span>
                </button>
                {selectedResumeObj && (
                  <button
                    type="button"
                    disabled={uploadingOriginal}
                    onClick={() => attachFileRef.current?.click()}
                    className="min-h-[34px] px-3 rounded-md border text-xs inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
                    style={{
                      borderColor: 'var(--accent-border)',
                      color: 'var(--accent)',
                    }}
                  >
                    <Paperclip className="w-3.5 h-3.5" />
                    <span>绑定/替换当前简历原件</span>
                  </button>
                )}
                {selectedResumeObj?.has_original_file && (
                  <a
                    href={api.getResumeOriginalDownloadUrl(selectedResumeObj.id)}
                    download={IS_STATIC_DEMO ? 'base_resume_demo.doc' : undefined}
                    className="min-h-[34px] px-3 rounded-md border text-xs inline-flex items-center gap-1"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>下载原件</span>
                  </a>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 items-end">
              <label className="lg:col-span-4 space-y-1 text-xs">
                <span style={{ color: 'var(--text-secondary)' }}>选择基础通用简历</span>
                <select
                  value={selectedBaseResumeId}
                  onChange={(e) => setSelectedBaseResumeId(e.target.value ? Number(e.target.value) : '')}
                  className="input-field w-full rounded-md px-3 py-2 text-sm"
                >
                  {resumes.length === 0 && <option value="">请先上传通用简历原件</option>}
                  {resumes.map((r) => (
                    <option key={r.id} value={r.id}>
                      #{r.id} {r.name}
                      {r.has_original_file && r.original_file_ext === 'docx' ? ' [Word原件]' : ''}
                      （{r.text_length} 字）
                    </option>
                  ))}
                </select>
              </label>

              <label className="lg:col-span-5 space-y-1 text-xs">
                <span style={{ color: 'var(--text-secondary)' }}>选择目标岗位（来自精选池，按匹配分排序）</span>
                <select
                  value={selectedJobId}
                  onChange={(e) => setSelectedJobId(e.target.value ? Number(e.target.value) : '')}
                  className="input-field w-full rounded-md px-3 py-2 text-sm"
                >
                  {jobs.length === 0 && <option value="">暂无精选池岗位</option>}
                  {jobs.map((j) => (
                    <option key={j.id} value={j.id}>
                      {j.latest_analysis ? `[${j.latest_analysis.total_score.toFixed(0)}分] ` : '[未评] '}
                      {j.title} @ {j.company?.name ?? '未知公司'}（{j.salary_raw || '面议'}）
                    </option>
                  ))}
                </select>
              </label>

              <div className="lg:col-span-3 flex flex-col gap-2">
                <button
                  type="button"
                  disabled={tailoring || !selectedJobId || resumes.length === 0}
                  onClick={() => void handleTailor(false)}
                  className="min-h-[38px] px-3 rounded-md text-xs font-medium inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
                  style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>{tailoring ? '生成中...' : 'AI 定向改写（协同 / API）'}</span>
                </button>
                <button
                  type="button"
                  disabled={tailoring || !selectedJobId || resumes.length === 0}
                  onClick={() => void handleTailor(true)}
                  className="min-h-[34px] px-3 rounded-md border text-xs font-medium cursor-pointer disabled:opacity-50"
                  style={{
                    borderColor: 'var(--accent-border)',
                    backgroundColor: 'var(--accent-soft)',
                    color: 'var(--accent)',
                  }}
                >
                  生成本地对齐初稿（零编造 · 立即可改）
                </button>
              </div>
            </div>
          </section>

          {/* Agent 指令展示卡 */}
          {agentPrompt && (
            <section
              className="panel-card rounded-lg p-4 space-y-3"
              style={{ borderColor: 'var(--accent-border)' }}
            >
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <span className="text-sm font-semibold" style={{ color: 'var(--accent)' }}>
                  {agentPromptTitle || '定向改简历 Agent 指令'}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void handleCopyPrompt()}
                    className="px-3 py-1 rounded border text-xs inline-flex items-center gap-1 cursor-pointer"
                    style={{ borderColor: 'var(--accent-border)', color: 'var(--accent)' }}
                  >
                    {copiedPrompt ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                    <span>{copiedPrompt ? '已复制' : '复制指令'}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => void loadAll()}
                    className="px-3 py-1 rounded border text-xs cursor-pointer"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
                  >
                    Agent 写完后点此刷新
                  </button>
                  <button
                    type="button"
                    onClick={() => setAgentPrompt(null)}
                    className="px-2.5 py-1 rounded border text-xs cursor-pointer"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
                  >
                    关闭
                  </button>
                </div>
              </div>
              <pre
                className="p-3 rounded text-xs whitespace-pre-wrap break-words font-mono-num leading-relaxed"
                style={{ backgroundColor: 'var(--bg-canvas)', color: 'var(--text-secondary)' }}
              >
                {agentPrompt}
              </pre>
              {(agentKeywords.length > 0 || agentGaps.length > 0) && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs pt-1">
                  {agentKeywords.length > 0 && (
                    <div className="space-y-1">
                      <div style={{ color: 'var(--accent)' }}>初筛已命中 JD 关键词：</div>
                      <div className="flex flex-wrap gap-1.5">
                        {agentKeywords.map((kw) => (
                          <span
                            key={kw}
                            className="px-2 py-0.5 rounded border"
                            style={{
                              backgroundColor: 'var(--accent-soft)',
                              borderColor: 'var(--accent-border)',
                              color: 'var(--accent)',
                            }}
                          >
                            {kw}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {agentGaps.length > 0 && (
                    <div className="space-y-1">
                      <div style={{ color: 'var(--warn)' }}>待核实/缺口（严禁编造写进简历）：</div>
                      <div className="space-y-0.5" style={{ color: 'var(--text-secondary)' }}>
                        {agentGaps.slice(0, 4).map((g, i) => (
                          <div key={i}>• {g}</div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </section>
          )}

          {/* 主工作区：左侧版本库 + 右侧 3-Tab 工作台 */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
            <aside className="xl:col-span-4 panel-card rounded-lg p-4 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-sm font-semibold">定制版本库（{versions.length}）</h2>
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value as 'all' | ResumeVersionStatus)}
                  className="input-field rounded px-2 py-1 text-xs"
                >
                  <option value="all">全部状态</option>
                  <option value="draft">草稿微调中</option>
                  <option value="ready">可投递定稿</option>
                  <option value="archived">已归档</option>
                </select>
              </div>

              {versions.length === 0 ? (
                <div className="panel-subtle rounded-md p-6 text-center text-xs space-y-2" style={{ color: 'var(--text-muted)' }}>
                  <FileText className="w-7 h-7 mx-auto opacity-45" />
                  <p>还没有定制版简历。</p>
                  <p>在上方选择一个目标岗位，点击「生成本地对齐初稿」或「AI 定向改写」即可创建第一份版本。</p>
                </div>
              ) : (
                <div className="space-y-2 max-h-[680px] overflow-y-auto pr-0.5">
                  {versions.map((v) => {
                    const active = v.id === activeVersionId
                    return (
                      <div
                        key={v.id}
                        onClick={() => {
                          setActiveVersionId(v.id)
                          void loadVersionDetail(v.id)
                        }}
                        className="rounded-md border p-3 cursor-pointer transition-colors space-y-1.5"
                        style={{
                          backgroundColor: active ? 'var(--accent-soft)' : 'var(--bg-surface-elevated)',
                          borderColor: active ? 'var(--accent-border)' : 'var(--border-default)',
                        }}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="font-semibold text-sm leading-snug min-w-0 break-words">
                            {v.version_name}
                          </div>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation()
                              void handleDeleteVersion(v)
                            }}
                            className="p-1 rounded cursor-pointer shrink-0"
                            style={{ color: 'var(--text-muted)' }}
                            aria-label="删除定制版本"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                        <div className="text-xs truncate" style={{ color: 'var(--text-secondary)' }}>
                          {v.target_company || '未指定公司'} · {v.target_role || '未指定岗位'}
                        </div>
                        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                          <span
                            className="px-1.5 py-0.5 rounded border"
                            style={{
                              borderColor:
                                v.status === 'ready' ? 'var(--accent-border)' : 'var(--border-default)',
                              color: v.status === 'ready' ? 'var(--accent)' : 'var(--text-secondary)',
                              backgroundColor: 'var(--bg-surface)',
                            }}
                          >
                            {STATUS_LABEL[v.status] ?? v.status}
                          </span>
                          <span
                            className="px-1.5 py-0.5 rounded border"
                            style={{ borderColor: 'var(--border-default)', color: 'var(--info)' }}
                          >
                            {ENGINE_LABEL[v.source_engine] ?? v.source_engine}
                          </span>
                          {v.preserve_original_layout && v.has_original_docx && (
                            <span
                              className="px-1.5 py-0.5 rounded border"
                              style={{ borderColor: 'var(--accent-border)', color: 'var(--accent)' }}
                            >
                              原件保真
                            </span>
                          )}
                          <span className="font-mono-num" style={{ color: 'var(--text-muted)' }}>
                            相似度 {v.diff_stats.similarity_pct.toFixed(0)}%
                          </span>
                        </div>
                        <div className="text-[11px] font-mono-num" style={{ color: 'var(--text-muted)' }}>
                          更新于 {formatTime(v.updated_at)}
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </aside>

            <section className="xl:col-span-8 panel-card rounded-lg p-5 space-y-4">
              {detailLoading ? (
                <div className="py-16 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
                  正在加载定制简历详情与 Diff...
                </div>
              ) : !activeDetail ? (
                <div className="py-16 text-center text-sm space-y-2" style={{ color: 'var(--text-muted)' }}>
                  <GitCompare className="w-8 h-8 mx-auto opacity-45" />
                  <p>请在左侧选择一份定制简历，或从上方新建版本。</p>
                </div>
              ) : (
                <>
                  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                    <div className="min-w-0 space-y-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h2 className="text-lg font-bold break-words">{activeDetail.version_name}</h2>
                        {activeDetail.preserve_original_layout && activeDetail.has_original_docx && (
                          <span
                            className="px-2 py-0.5 rounded border text-[11px] font-medium"
                            style={{
                              backgroundColor: 'var(--accent-soft)',
                              borderColor: 'var(--accent-border)',
                              color: 'var(--accent)',
                            }}
                          >
                            Word 原件 100% 原位保真
                          </span>
                        )}
                      </div>
                      <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                        基于原版「{activeDetail.base_resume_name}」定制 · 投向{' '}
                        <span className="font-medium" style={{ color: 'var(--text-primary)' }}>
                          {activeDetail.target_company || '目标公司'} · {activeDetail.target_role || '目标岗位'}
                        </span>
                      </p>
                    </div>

                    <div className="flex items-center gap-2 shrink-0 flex-wrap">
                      {activeDetail.job_id && (
                        <button
                          type="button"
                          disabled={preparingDelivery}
                          onClick={() => void handlePrepareDelivery()}
                          className="px-3 py-1.5 rounded-md text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
                          style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                        >
                          <Send className="w-3.5 h-3.5" />
                          <span>{preparingDelivery ? '打包中...' : '加入待确认投递队列'}</span>
                        </button>
                      )}
                      <a
                        href={api.getResumeVersionExportUrl(activeDetail.id, 'docx', maskPii)}
                        download={IS_STATIC_DEMO ? 'tailored_resume_demo.doc' : undefined}
                        className="px-3 py-1.5 rounded-md border text-xs font-medium inline-flex items-center gap-1.5"
                        style={{
                          borderColor: 'var(--accent-border)',
                          backgroundColor: 'var(--accent-soft)',
                          color: 'var(--accent)',
                        }}
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>Word (.docx)</span>
                      </a>
                      <a
                        href={api.getResumeVersionExportUrl(activeDetail.id, 'pdf', maskPii)}
                        target={IS_STATIC_DEMO ? '_blank' : undefined}
                        rel={IS_STATIC_DEMO ? 'noreferrer' : undefined}
                        className="px-3 py-1.5 rounded-md border text-xs font-medium inline-flex items-center gap-1.5"
                        style={{
                          borderColor: 'var(--border-default)',
                          color: 'var(--text-secondary)',
                        }}
                      >
                        <FileDown className="w-3.5 h-3.5" />
                        <span>PDF (.pdf)</span>
                      </a>
                    </div>
                  </div>

                  {/* 3-Tab 导航 */}
                  <div
                    className="flex items-center gap-1 border-b overflow-x-auto"
                    style={{ borderColor: 'var(--border-default)' }}
                  >
                    {[
                      { key: 'diff' as const, label: 'Diff 对比与改写解析', icon: GitCompare },
                      { key: 'edit' as const, label: '人工微调编辑器', icon: PenSquare },
                      { key: 'preview' as const, label: 'A4 排版预览与导出', icon: FileText },
                    ].map(({ key, label, icon: Icon }) => (
                      <button
                        key={key}
                        type="button"
                        onClick={() => setDetailTab(key)}
                        className="px-3.5 py-2.5 text-xs font-medium whitespace-nowrap border-b-2 inline-flex items-center gap-1.5 cursor-pointer"
                        style={{
                          borderColor: detailTab === key ? 'var(--accent)' : 'transparent',
                          color: detailTab === key ? 'var(--accent)' : 'var(--text-secondary)',
                        }}
                      >
                        <Icon className="w-3.5 h-3.5" />
                        <span>{label}</span>
                      </button>
                    ))}
                  </div>

                  {detailTab === 'diff' && (
                    <div className="space-y-4">
                      <ResumeDiffView
                        diff={activeDetail.diff}
                        truthfulnessAudit={activeDetail.truthfulness_audit}
                        baseName={activeDetail.base_resume_name}
                        versionName={activeDetail.version_name}
                      />

                      {activeDetail.change_highlights.length > 0 && (
                        <div className="space-y-2">
                          <h3 className="text-xs font-semibold" style={{ color: 'var(--text-secondary)' }}>
                            本次改写亮点说明
                          </h3>
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                            {activeDetail.change_highlights.map((h, i) => (
                              <div key={i} className="panel-subtle rounded-md p-3 text-xs space-y-1">
                                <div className="font-semibold" style={{ color: 'var(--accent)' }}>
                                  {h.section}
                                </div>
                                {h.before_hint && (
                                  <div className="line-through opacity-70" style={{ color: 'var(--text-muted)' }}>
                                    原：{h.before_hint}
                                  </div>
                                )}
                                {h.after_hint && (
                                  <div style={{ color: 'var(--text-primary)' }}>改：{h.after_hint}</div>
                                )}
                                <div style={{ color: 'var(--text-secondary)' }}>原因：{h.reason}</div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                        <div className="panel-subtle rounded-md p-3.5 space-y-2">
                          <div className="font-semibold flex items-center gap-1.5" style={{ color: 'var(--accent)' }}>
                            <ShieldCheck className="w-4 h-4" />
                            <span>已命中目标 JD 关键词（{activeDetail.matched_keywords.length}）</span>
                          </div>
                          {activeDetail.matched_keywords.length === 0 ? (
                            <div style={{ color: 'var(--text-muted)' }}>暂无记录</div>
                          ) : (
                            <div className="flex flex-wrap gap-1.5">
                              {activeDetail.matched_keywords.map((kw) => (
                                <span
                                  key={kw}
                                  className="px-2 py-0.5 rounded border"
                                  style={{
                                    backgroundColor: 'var(--accent-soft)',
                                    borderColor: 'var(--accent-border)',
                                    color: 'var(--accent)',
                                  }}
                                >
                                  {kw}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>

                        <div className="panel-subtle rounded-md p-3.5 space-y-2">
                          <div className="font-semibold flex items-center gap-1.5" style={{ color: 'var(--warn)' }}>
                            <AlertTriangle className="w-4 h-4" />
                            <span>严禁编造的 JD 缺口（面试口头备战）</span>
                          </div>
                          {activeDetail.unmatched_gaps.length === 0 ? (
                            <div style={{ color: 'var(--text-muted)' }}>暂无缺口记录</div>
                          ) : (
                            <div className="space-y-1" style={{ color: 'var(--text-secondary)' }}>
                              {activeDetail.unmatched_gaps.map((g, i) => (
                                <div key={i}>• {g}</div>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>

                      {activeDetail.truthfulness_checklist.length > 0 && (
                        <div className="panel-subtle rounded-md p-3.5 text-xs space-y-1.5">
                          <div className="font-semibold" style={{ color: 'var(--info)' }}>
                            真实性核验清单
                          </div>
                          {activeDetail.truthfulness_checklist.map((item, i) => (
                            <div key={i} style={{ color: 'var(--text-secondary)' }}>
                              ✓ {item}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {detailTab === 'edit' && (
                    <form onSubmit={(e) => void handleSaveEdit(e)} className="space-y-3 text-xs">
                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                        <label className="sm:col-span-2 space-y-1">
                          <span style={{ color: 'var(--text-secondary)' }}>版本名称</span>
                          <input
                            type="text"
                            value={editName}
                            onChange={(e) => setEditName(e.target.value)}
                            className="input-field w-full rounded-md px-3 py-2 text-sm"
                          />
                        </label>
                        <label className="space-y-1">
                          <span style={{ color: 'var(--text-secondary)' }}>目标公司</span>
                          <input
                            type="text"
                            value={editCompany}
                            onChange={(e) => setEditCompany(e.target.value)}
                            className="input-field w-full rounded-md px-3 py-2 text-sm"
                          />
                        </label>
                        <label className="space-y-1">
                          <span style={{ color: 'var(--text-secondary)' }}>版本状态</span>
                          <select
                            value={editStatus}
                            onChange={(e) => setEditStatus(e.target.value as ResumeVersionStatus)}
                            className="input-field w-full rounded-md px-3 py-2 text-sm"
                          >
                            <option value="draft">草稿微调中</option>
                            <option value="ready">可投递定稿</option>
                            <option value="archived">已归档</option>
                          </select>
                        </label>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <label className="space-y-1">
                          <span style={{ color: 'var(--text-secondary)' }}>目标岗位</span>
                          <input
                            type="text"
                            value={editRole}
                            onChange={(e) => setEditRole(e.target.value)}
                            className="input-field w-full rounded-md px-3 py-2 text-sm"
                          />
                        </label>
                        <label className="space-y-1">
                          <span style={{ color: 'var(--text-secondary)' }}>备注</span>
                          <input
                            type="text"
                            value={editNote}
                            onChange={(e) => setEditNote(e.target.value)}
                            placeholder="记录投递侧重点或待核对问题..."
                            className="input-field w-full rounded-md px-3 py-2 text-sm"
                          />
                        </label>
                      </div>

                      <div className="space-y-1">
                        <div className="flex items-center justify-between gap-2">
                          <span style={{ color: 'var(--text-secondary)' }}>
                            定制简历正文
                            {activeDetail.has_original_docx ? '（保存后自动同步映射回 Word 原件可编辑槽位）' : ''}
                          </span>
                          <span style={{ color: 'var(--text-muted)' }}>
                            排版语法：章节用 <code>【模块名】</code>，条目用 <code>- 前导词：内容</code>
                          </span>
                        </div>
                        <textarea
                          rows={18}
                          value={editText}
                          onChange={(e) => setEditText(e.target.value)}
                          className="input-field w-full rounded-md px-3 py-2.5 text-sm font-mono-num leading-relaxed"
                        />
                      </div>

                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => syncEditorFromDetail(activeDetail)}
                          className="px-3.5 py-2 rounded-md border text-xs cursor-pointer"
                          style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
                        >
                          重置为已保存版本
                        </button>
                        <button
                          type="submit"
                          disabled={saving}
                          className="px-4 py-2 rounded-md text-xs font-medium cursor-pointer disabled:opacity-60"
                          style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                        >
                          {saving ? '保存中...' : '保存微调并重算 Diff'}
                        </button>
                      </div>
                    </form>
                  )}

                  {detailTab === 'preview' && (
                    <div className="space-y-3">
                      <div className="panel-subtle rounded-md p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
                        <label className="inline-flex items-center gap-2 cursor-pointer select-none">
                          <input
                            type="checkbox"
                            checked={maskPii}
                            onChange={(e) => setMaskPii(e.target.checked)}
                            className="accent-emerald-500"
                          />
                          <span>
                            导出与预览时自动脱敏联系方式（隐藏手机号中间位 / 邮箱 / 微信）
                          </span>
                        </label>
                        <div className="flex items-center gap-2 flex-wrap">
                          <a
                            href={api.getResumeVersionPreviewUrl(activeDetail.id, maskPii)}
                            target="_blank"
                            rel="noreferrer"
                            className="px-3 py-1.5 rounded border inline-flex items-center gap-1"
                            style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
                          >
                            <span>新窗口打印预览</span>
                            <ExternalLink className="w-3.5 h-3.5" />
                          </a>
                          <a
                            href={api.getResumeVersionExportUrl(activeDetail.id, 'docx', maskPii)}
                            download={IS_STATIC_DEMO ? 'tailored_resume_demo.doc' : undefined}
                            className="px-3 py-1.5 rounded font-medium inline-flex items-center gap-1"
                            style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                          >
                            <Download className="w-3.5 h-3.5" />
                            <span>{activeDetail.has_original_docx ? '导出保真 Word' : '导出 Word'}</span>
                          </a>
                          <a
                            href={api.getResumeVersionExportUrl(activeDetail.id, 'pdf', maskPii)}
                            target={IS_STATIC_DEMO ? '_blank' : undefined}
                            rel={IS_STATIC_DEMO ? 'noreferrer' : undefined}
                            className="px-3 py-1.5 rounded border font-medium inline-flex items-center gap-1"
                            style={{
                              borderColor: 'var(--accent-border)',
                              backgroundColor: 'var(--accent-soft)',
                              color: 'var(--accent)',
                            }}
                          >
                            <FileDown className="w-3.5 h-3.5" />
                            <span>{activeDetail.has_original_docx ? 'WPS 保真 PDF' : '导出 PDF'}</span>
                          </a>
                        </div>
                      </div>

                      {activeDetail.has_original_docx && (
                        <div
                          className="rounded-md border px-3 py-2 text-xs"
                          style={{
                            backgroundColor: 'var(--info-soft)',
                            borderColor: 'var(--border-default)',
                            color: 'var(--text-secondary)',
                          }}
                        >
                          提示：下方预览为标准文字结构速览；点击上方「导出保真 Word」或「WPS 保真 PDF」可获得 100% 保留你原始 Word 配色、表格、字体与照片的正式投递文件。
                        </div>
                      )}

                      <div
                        className="rounded-lg border overflow-hidden"
                        style={{ borderColor: 'var(--border-default)', backgroundColor: '#eef2f6' }}
                      >
                        <iframe
                          key={`${activeDetail.id}-${maskPii}-${activeDetail.updated_at}`}
                          title="定制简历 A4 实时预览"
                          src={api.getResumeVersionPreviewUrl(activeDetail.id, maskPii)}
                          className="w-full h-[760px] border-0"
                        />
                      </div>
                    </div>
                  )}
                </>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  )
}
