import { useCallback, useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  Check,
  Compass,
  Copy,
  Cpu,
  FileText,
  HelpCircle,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  Upload,
} from 'lucide-react'
import {
  api,
  formatTime,
  type AnalysisRecord,
  type CompanyIntelData,
  type PersonaItem,
  type PersonaSettingsPayload,
  type RecalibrateRunResult,
  type ResumeItem,
  type SimilarJobsDiscoveryData,
  type WorkspaceHealth,
} from '../api/client'
import { CompanyIntelCard } from '../components/CompanyIntelCard'
import { RequirementMatrixCard } from '../components/RequirementMatrixCard'
import { ScoreRadarChart } from '../components/ScoreRadarChart'

interface AnalysisCenterProps {
  theme: 'dark' | 'light'
  workspaceRev: number
  onWorkspaceChanged: () => void
  onLaunchSearch: (keywords: string[]) => void
}

const EXP_TIER_LABEL: Record<string, string> = {
  entry: '应届 / 1年内',
  junior: '1–3年经验',
  mid: '3–5年经验',
  senior: '5年以上资深',
}

const MAJOR_LABEL: Record<string, string> = {
  media_biz: '新媒体 / 商科运营',
  engineering: '建筑 / 工程施工',
  tech: '计算机 / 理工技术',
  general: '通用不限',
}

const RUBRIC = [
  { name: '薪资待遇', weight: 25, desc: '对比期望区间及薪资结构透明度' },
  { name: '职业发展', weight: 25, desc: '晋升通道、行业前景与可迁移经验' },
  { name: '岗位匹配', weight: 20, desc: '与激活优势能力画像的证据契合度' },
  { name: '工作稳定性', weight: 15, desc: '公司规模、业务成熟度与招聘活跃度' },
  { name: '工作生活平衡', weight: 15, desc: '双休、五险一金、加班与出差频率' },
]

export function AnalysisCenter({
  theme,
  workspaceRev,
  onWorkspaceChanged,
  onLaunchSearch,
}: AnalysisCenterProps) {
  const [tab, setTab] = useState<'persona' | 'analysis'>('persona')
  const [editingPersonaId, setEditingPersonaId] = useState<number | null>(null)
  const [editDraft, setEditDraft] = useState<PersonaSettingsPayload | null>(null)
  const [editCustomFlagsText, setEditCustomFlagsText] = useState('')
  const [savingPersona, setSavingPersona] = useState(false)

  // 简历与画像状态
  const [resumes, setResumes] = useState<ResumeItem[]>([])
  const [personas, setPersonas] = useState<PersonaItem[]>([])
  const [discovery, setDiscovery] = useState<SimilarJobsDiscoveryData | null>(null)
  const [discoveryLoading, setDiscoveryLoading] = useState(false)
  const [applyingFamily, setApplyingFamily] = useState<string | null>(null)
  const [wsHealth, setWsHealth] = useState<WorkspaceHealth | null>(null)
  const [recalibrating, setRecalibrating] = useState(false)
  const [recalibrateResult, setRecalibrateResult] = useState<RecalibrateRunResult | null>(null)
  const [pasteOpen, setPasteOpen] = useState(false)
  const [pasteName, setPasteName] = useState('')
  const [pasteText, setPasteText] = useState('')
  const [uploading, setUploading] = useState(false)
  const [extractingId, setExtractingId] = useState<number | null>(null)
  const [agentPromptCard, setAgentPromptCard] = useState<{ title: string; text: string } | null>(
    null
  )
  const [copiedPrompt, setCopiedPrompt] = useState(false)
  const fileInputRef = useRef<HTMLInputElement | null>(null)

  // 五维评估与背调状态
  const [records, setRecords] = useState<AnalysisRecord[]>([])
  const [filterPersonaId, setFilterPersonaId] = useState<number | null>(null)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [selectedIntel, setSelectedIntel] = useState<CompanyIntelData | null>(null)

  const [loading, setLoading] = useState(true)
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const showNotice = (type: 'ok' | 'err', text: string) => {
    setNotice({ type, text })
  }

  const loadAll = useCallback(async () => {
    setLoading(true)
    try {
      const [rs, ps, an, disc, wh] = await Promise.all([
        api.listResumes(),
        api.listPersonas(),
        api.listAnalyses(filterPersonaId),
        api.getSimilarJobsDiscovery().catch(() => null),
        api.getRecalibrateStatus().catch(() => null),
      ])
      setResumes(rs)
      setPersonas(ps)
      setRecords(an.data)
      if (disc) setDiscovery(disc)
      if (wh) setWsHealth(wh)
      if (an.data.length > 0) {
        setSelectedId((prev) =>
          prev && an.data.some((x) => x.id === prev) ? prev : an.data[0].id
        )
      } else {
        setSelectedId(null)
      }
    } catch (e) {
      showNotice('err', e instanceof Error ? e.message : '加载数据失败')
    } finally {
      setLoading(false)
    }
  }, [filterPersonaId])

  useEffect(() => {
    void loadAll()
  }, [loadAll, workspaceRev])

  const selected = records.find((r) => r.id === selectedId) ?? records[0] ?? null

  useEffect(() => {
    if (!selected?.company_id) {
      setSelectedIntel(null)
      return
    }
    let cancelled = false
    api
      .getCompanyIntel(selected.company_id)
      .then((res) => {
        if (!cancelled) setSelectedIntel(res)
      })
      .catch(() => {
        if (!cancelled) setSelectedIntel(null)
      })
    return () => {
      cancelled = true
    }
  }, [selected?.company_id])

  const handleFileSelected = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setUploading(true)
    setNotice(null)
    try {
      const saved = await api.uploadResume(file, '', resumes.length === 0)
      showNotice('ok', `已成功解析简历「${saved.name}」（共 ${saved.text_length} 字）`)
      await loadAll()
    } catch (err) {
      showNotice('err', err instanceof Error ? err.message : '简历上传解析失败')
    } finally {
      setUploading(false)
    }
  }

  const handleCreatePasteResume = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!pasteName.trim() || pasteText.trim().length < 10) {
      showNotice('err', '请填写简历名称与至少 10 字的真实简历内容')
      return
    }
    setUploading(true)
    try {
      const saved = await api.createResume({
        name: pasteName.trim(),
        raw_text: pasteText.trim(),
        is_primary: resumes.length === 0,
      })
      setPasteOpen(false)
      setPasteName('')
      setPasteText('')
      showNotice('ok', `已保存简历「${saved.name}」（${saved.text_length} 字）`)
      await loadAll()
    } catch (err) {
      showNotice('err', err instanceof Error ? err.message : '保存简历失败')
    } finally {
      setUploading(false)
    }
  }

  const handleDeleteResume = async (id: number, name: string) => {
    if (!window.confirm(`确定删除简历「${name}」及其关联画像吗？`)) return
    try {
      await api.deleteResume(id)
      showNotice('ok', `已删除简历「${name}」`)
      await loadAll()
    } catch (err) {
      showNotice('err', err instanceof Error ? err.message : '删除失败')
    }
  }

  const handleExtractPersona = async (resume: ResumeItem) => {
    setExtractingId(resume.id)
    setNotice(null)
    try {
      const res = await api.extractPersona(resume.id)
      if (res.mode === 'agent' && res.agent_prompt) {
        setAgentPromptCard({
          title: `为「${resume.name}」提炼《优势能力画像》的 Agent 指令`,
          text: res.agent_prompt,
        })
        showNotice('ok', '已生成 Agent 指令，复制到 Antigravity 对话即可自动提炼并回写画像')
      } else if (res.persona) {
        showNotice('ok', `已通过外接模型生成并激活画像「${res.persona.name}」`)
        await loadAll()
      }
    } catch (err) {
      showNotice('err', err instanceof Error ? err.message : '提炼画像失败')
    } finally {
      setExtractingId(null)
    }
  }

  const handleActivatePersona = async (id: number) => {
    try {
      const p = await api.activatePersona(id)
      showNotice('ok', `已切换当前工作空间画像为「${p.name}」`)
      await loadAll()
      onWorkspaceChanged()
    } catch (err) {
      showNotice('err', err instanceof Error ? err.message : '切换画像失败')
    }
  }

  const startEditPersona = (p: PersonaItem) => {
    setEditingPersonaId(p.id)
    setEditDraft({
      name: p.name,
      target_city: p.target_city || '深圳',
      salary_min: p.salary_min ?? 8000,
      salary_max: p.salary_max ?? 12000,
      experience_tier: p.experience_tier || 'entry',
      graduation_year: p.graduation_year || '',
      major_category: p.major_category || 'general',
      custom_red_flags: p.custom_red_flags || [],
    })
    setEditCustomFlagsText((p.custom_red_flags || []).join('、'))
  }

  const handleSavePersonaSettings = async (e: React.FormEvent, id: number) => {
    e.preventDefault()
    if (!editDraft) return
    setSavingPersona(true)
    try {
      const customFlags = editCustomFlagsText
        .split(/[、,，\n]/)
        .map((s) => s.trim())
        .filter(Boolean)
      const res = await api.updatePersona(id, {
        ...editDraft,
        salary_min: Number(editDraft.salary_min),
        salary_max: Number(editDraft.salary_max),
        custom_red_flags: customFlags,
      })
      setEditingPersonaId(null)
      setEditDraft(null)
      showNotice(
        'ok',
        `已保存画像参数并重跑专属排雷：精选 ${res.rescreen_counts.qualified + res.rescreen_counts.manual_rescued} 个 / 排除 ${res.rescreen_counts.filtered} 个`
      )
      await loadAll()
      onWorkspaceChanged()
    } catch (err) {
      showNotice('err', err instanceof Error ? err.message : '保存画像参数失败')
    } finally {
      setSavingPersona(false)
    }
  }

  const handleDeletePersona = async (id: number) => {
    if (!window.confirm('确定删除该优势能力画像吗？')) return
    try {
      await api.deletePersona(id)
      await loadAll()
      onWorkspaceChanged()
    } catch (err) {
      showNotice('err', err instanceof Error ? err.message : '删除画像失败')
    }
  }

  const handleRefreshDiscovery = async () => {
    setDiscoveryLoading(true)
    try {
      const disc = await api.getSimilarJobsDiscovery()
      setDiscovery(disc)
    } catch (err) {
      showNotice('err', err instanceof Error ? err.message : '刷新相近岗位发现失败')
    } finally {
      setDiscoveryLoading(false)
    }
  }

  const handleApplyDiscoveryKeywords = async (familyName: string, keywords: string[]) => {
    setApplyingFamily(familyName)
    try {
      const res = await api.applyDiscoveryKeywords(keywords, 'both')
      showNotice(
        'ok',
        `已将「${familyName}」词组加入画像与低频扩样池（扩样池新增 ${res.added_to_auto_collect.length} 词，画像新增 ${res.added_to_persona.length} 词）`
      )
      await handleRefreshDiscovery()
    } catch (err) {
      showNotice('err', err instanceof Error ? err.message : '加入关键词池失败')
    } finally {
      setApplyingFamily(null)
    }
  }

  const handleRunRecalibrate = async () => {
    setRecalibrating(true)
    setNotice(null)
    try {
      const res = await api.runRecalibrate({ sync_resume_hash: true, bump_version: true })
      setRecalibrateResult(res)
      setWsHealth(res.workspace_health)
      showNotice(
        'ok',
        `全库二次校对完成（v${res.old_version} → v${res.new_version}）：新进池 +${res.diff.newly_qualified_count} / 新排除 -${res.diff.newly_filtered_count}，已刷新技能覆盖度看板`
      )
      onWorkspaceChanged()
    } catch (err) {
      showNotice('err', err instanceof Error ? err.message : '二次校对失败')
    } finally {
      setRecalibrating(false)
    }
  }

  const copyPrompt = async () => {
    if (!agentPromptCard) return
    try {
      await navigator.clipboard.writeText(agentPromptCard.text)
      setCopiedPrompt(true)
      window.setTimeout(() => setCopiedPrompt(false), 2000)
    } catch {
      // ignore
    }
  }

  return (
    <div className="space-y-5 animate-rise">
      {/* 页头 */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">优势画像与岗位分析</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            先从简历真实经历提炼《优势能力画像》拓宽搜岗方向，再做五维评分与漏斗式公司背调
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap self-start sm:self-auto">
          <button
            type="button"
            disabled={recalibrating}
            onClick={() => void handleRunRecalibrate()}
            className="min-h-[38px] px-4 rounded-md border flex items-center gap-1.5 text-sm font-medium cursor-pointer disabled:opacity-60"
            style={{
              backgroundColor: wsHealth?.resume_drifted ? 'var(--warn-soft)' : 'var(--accent-soft)',
              borderColor: wsHealth?.resume_drifted ? 'rgba(245,158,11,0.45)' : 'var(--accent-border)',
              color: wsHealth?.resume_drifted ? 'var(--warn)' : 'var(--accent)',
            }}
          >
            <RefreshCw className={`w-4 h-4 ${recalibrating ? 'animate-spin' : ''}`} />
            <span>{recalibrating ? '校对中...' : '按当前简历二次校对全库岗位'}</span>
            {wsHealth?.resume_drifted && (
              <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold bg-amber-500/20">
                有变动
              </span>
            )}
          </button>
          <button
            type="button"
            onClick={() => void loadAll()}
            disabled={loading}
            className="min-h-[38px] px-4 rounded-md border flex items-center gap-1.5 text-sm cursor-pointer"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-default)',
            }}
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            <span>刷新</span>
          </button>
        </div>
      </div>

      {/* 双 Tab 切换 */}
      <div
        className="inline-flex rounded-md border p-1 gap-1"
        style={{
          backgroundColor: 'var(--bg-surface)',
          borderColor: 'var(--border-default)',
        }}
      >
        <button
          type="button"
          onClick={() => setTab('persona')}
          className="px-4 py-2 rounded text-sm font-medium flex items-center gap-1.5 cursor-pointer"
          style={{
            backgroundColor: tab === 'persona' ? 'var(--accent-soft)' : 'transparent',
            color: tab === 'persona' ? 'var(--accent)' : 'var(--text-secondary)',
          }}
        >
          <Sparkles className="w-4 h-4" />
          <span>简历与优势画像（{personas.length}）</span>
        </button>
        <button
          type="button"
          onClick={() => setTab('analysis')}
          className="px-4 py-2 rounded text-sm font-medium flex items-center gap-1.5 cursor-pointer"
          style={{
            backgroundColor: tab === 'analysis' ? 'var(--accent-soft)' : 'transparent',
            color: tab === 'analysis' ? 'var(--accent)' : 'var(--text-secondary)',
          }}
        >
          <Cpu className="w-4 h-4" />
          <span>五维评估与公司背调（{records.length}）</span>
        </button>
      </div>

      {notice && (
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

      {/* V2.3 二次校对结果与技能×JD 覆盖度变动看板 */}
      {recalibrateResult && (
        <section
          className="panel-card rounded-lg p-5 space-y-4"
          style={{ borderColor: 'var(--accent-border)' }}
        >
          <div className="flex items-start justify-between gap-3 flex-wrap">
            <div>
              <h2 className="text-base font-semibold flex items-center gap-2">
                <Sparkles className="w-4 h-4" style={{ color: 'var(--accent)' }} />
                <span>
                  二次校对变动看板 · {recalibrateResult.persona_name}（v{recalibrateResult.old_version} → v{recalibrateResult.new_version}）
                </span>
              </h2>
              <p className="text-xs mt-0.5" style={{ color: 'var(--text-secondary)' }}>
                {recalibrateResult.resume_hash_changed
                  ? `检测到简历内容已更新，已同步新哈希 ${recalibrateResult.synced_resume_hash}`
                  : `已基于当前简历哈希 ${recalibrateResult.synced_resume_hash || '—'} 复核全库`}
                {' · '}提取能力词 {recalibrateResult.skill_tokens_count} 个
              </p>
            </div>
            <div className="flex items-center gap-2">
              {recalibrateResult.agent_re_eval_prompt && (
                <button
                  type="button"
                  onClick={() =>
                    setAgentPromptCard({
                      title: `Top 候选岗位深度 AI 复评指令（v${recalibrateResult.new_version}）`,
                      text: recalibrateResult.agent_re_eval_prompt,
                    })
                  }
                  className="px-3 py-1.5 rounded border text-xs font-medium cursor-pointer"
                  style={{
                    borderColor: 'var(--accent-border)',
                    backgroundColor: 'var(--accent-soft)',
                    color: 'var(--accent)',
                  }}
                >
                  生成 Top 10 深度复评指令
                </button>
              )}
              <button
                type="button"
                onClick={() => setRecalibrateResult(null)}
                className="px-2.5 py-1.5 rounded border text-xs cursor-pointer"
                style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
              >
                收起
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="panel-subtle rounded p-3">
              <div style={{ color: 'var(--text-muted)' }}>新晋精选池</div>
              <div className="text-xl font-bold font-mono-num mt-1" style={{ color: 'var(--accent)' }}>
                +{recalibrateResult.diff.newly_qualified_count}
              </div>
            </div>
            <div className="panel-subtle rounded p-3">
              <div style={{ color: 'var(--text-muted)' }}>新移入排雷</div>
              <div className="text-xl font-bold font-mono-num mt-1" style={{ color: 'var(--danger)' }}>
                -{recalibrateResult.diff.newly_filtered_count}
              </div>
            </div>
            <div className="panel-subtle rounded p-3">
              <div style={{ color: 'var(--text-muted)' }}>保留精选池</div>
              <div className="text-xl font-bold font-mono-num mt-1">
                {recalibrateResult.diff.kept_qualified_count}
              </div>
            </div>
            <div className="panel-subtle rounded p-3">
              <div style={{ color: 'var(--text-muted)' }}>待刷新过期评估</div>
              <div className="text-xl font-bold font-mono-num mt-1" style={{ color: 'var(--warn)' }}>
                {recalibrateResult.workspace_health.stale_analyses_count}
              </div>
            </div>
          </div>

          {recalibrateResult.coverage_board.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="border-b text-left" style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}>
                    <th className="py-2 pr-3 font-medium">精选岗位</th>
                    <th className="py-2 pr-3 font-medium">薪资</th>
                    <th className="py-2 pr-3 font-medium">关键词覆盖</th>
                    <th className="py-2 pr-3 font-medium">命中优势词</th>
                    <th className="py-2 font-medium">JD 缺口提示</th>
                  </tr>
                </thead>
                <tbody>
                  {recalibrateResult.coverage_board.slice(0, 10).map((row) => (
                    <tr
                      key={row.job_id}
                      className="border-b"
                      style={{ borderColor: 'var(--border-default)' }}
                    >
                      <td className="py-2 pr-3 font-medium">
                        {row.title}{' '}
                        <span style={{ color: 'var(--text-muted)' }}>· {row.company}</span>
                      </td>
                      <td className="py-2 pr-3 font-mono-num shrink-0" style={{ color: 'var(--accent)' }}>
                        {row.salary_raw || '面议'}
                      </td>
                      <td className="py-2 pr-3 font-mono-num">{row.coverage_pct}%</td>
                      <td className="py-2 pr-3" style={{ color: 'var(--accent)' }}>
                        {row.matched_skills.slice(0, 4).join('、') || '—'}
                      </td>
                      <td className="py-2" style={{ color: 'var(--warn)' }}>
                        {row.missing_jd_terms.slice(0, 3).join('、') || '无明显缺口'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {/* Agent 指令弹出卡片 */}
      {agentPromptCard && (
        <section
          className="panel-card rounded-lg p-4 space-y-2.5"
          style={{ borderColor: 'var(--accent-border)' }}
        >
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <span className="text-sm font-semibold" style={{ color: 'var(--accent)' }}>
              {agentPromptCard.title}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => void copyPrompt()}
                className="px-3 py-1 rounded border text-xs inline-flex items-center gap-1 cursor-pointer"
                style={{ borderColor: 'var(--accent-border)', color: 'var(--accent)' }}
              >
                {copiedPrompt ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copiedPrompt ? '已复制' : '复制指令'}</span>
              </button>
              <button
                type="button"
                onClick={() => setAgentPromptCard(null)}
                className="px-2.5 py-1 rounded border text-xs cursor-pointer"
                style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
              >
                关闭
              </button>
            </div>
          </div>
          <pre
            className="p-3 rounded text-xs whitespace-pre-wrap break-words font-mono-num leading-relaxed"
            style={{
              backgroundColor: 'var(--bg-canvas)',
              color: 'var(--text-secondary)',
            }}
          >
            {agentPromptCard.text}
          </pre>
        </section>
      )}

      {/* Tab 1: 简历与优势画像 */}
      {tab === 'persona' && (
        <div className="space-y-5">
          {/* 简历库管理 */}
          <section className="panel-card rounded-lg p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold">我的本地简历库</h2>
                <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
                  支持 PDF / DOCX / TXT / MD 纯本地解析（100% 留存在本机 SQLite，不上传未授权服务器）
                </p>
              </div>
              <div className="flex items-center gap-2 flex-wrap">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.docx,.txt,.md"
                  className="hidden"
                  onChange={(e) => void handleFileSelected(e)}
                />
                <button
                  type="button"
                  disabled={uploading}
                  onClick={() => fileInputRef.current?.click()}
                  className="min-h-[38px] px-4 rounded-md text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
                  style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                >
                  <Upload className="w-3.5 h-3.5" />
                  <span>{uploading ? '解析中...' : '上传简历文件'}</span>
                </button>
                <button
                  type="button"
                  onClick={() => setPasteOpen((v) => !v)}
                  className="min-h-[38px] px-4 rounded-md border text-xs font-medium cursor-pointer"
                  style={{
                    backgroundColor: 'var(--bg-surface-elevated)',
                    borderColor: 'var(--border-default)',
                  }}
                >
                  粘贴简历文本
                </button>
              </div>
            </div>

            {pasteOpen && (
              <form
                onSubmit={(e) => void handleCreatePasteResume(e)}
                className="panel-subtle rounded-md p-4 space-y-3 text-sm"
              >
                <input
                  type="text"
                  value={pasteName}
                  onChange={(e) => setPasteName(e.target.value)}
                  placeholder="简历版本名称（例如：通用原版 / 偏项目运营版）"
                  className="input-field w-full rounded-md px-3 py-2"
                />
                <textarea
                  rows={6}
                  value={pasteText}
                  onChange={(e) => setPasteText(e.target.value)}
                  placeholder="粘贴真实简历正文..."
                  className="input-field w-full rounded-md px-3 py-2"
                />
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setPasteOpen(false)}
                    className="px-3.5 py-1.5 rounded border text-xs cursor-pointer"
                    style={{ borderColor: 'var(--border-default)' }}
                  >
                    取消
                  </button>
                  <button
                    type="submit"
                    disabled={uploading}
                    className="px-4 py-1.5 rounded text-xs font-medium cursor-pointer"
                    style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                  >
                    保存到本地库
                  </button>
                </div>
              </form>
            )}

            {resumes.length === 0 ? (
              <div
                className="rounded-md border border-dashed p-8 text-center text-sm space-y-1.5"
                style={{ borderColor: 'var(--border-strong)', color: 'var(--text-secondary)' }}
              >
                <FileText className="w-6 h-6 mx-auto opacity-50" style={{ color: 'var(--accent)' }} />
                <p className="font-medium">还没有上传简历</p>
                <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
                  上传你手头现有的简历（哪怕尚未针对性优化），即可提炼真实优势能力画像并反推适合搜索的岗位方向。
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {resumes.map((r) => (
                  <div key={r.id} className="panel-subtle rounded-lg p-4 space-y-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="text-sm font-semibold truncate">{r.name}</div>
                        <div className="text-[11px] font-mono-num mt-0.5" style={{ color: 'var(--text-muted)' }}>
                          {r.file_type.toUpperCase()} · {r.text_length} 字 · 更新于 {formatTime(r.updated_at)}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => void handleDeleteResume(r.id, r.name)}
                        className="p-1.5 rounded cursor-pointer"
                        style={{ color: 'var(--text-muted)' }}
                        aria-label={`删除简历 ${r.name}`}
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                    <p className="text-xs line-clamp-2" style={{ color: 'var(--text-secondary)' }}>
                      {r.preview}
                    </p>
                    <div className="flex items-center justify-between gap-2 pt-1">
                      <span className="text-[11px]" style={{ color: 'var(--text-muted)' }}>
                        已衍生画像：{r.personas_count} 份
                      </span>
                      <button
                        type="button"
                        disabled={extractingId === r.id}
                        onClick={() => void handleExtractPersona(r)}
                        className="px-3 py-1.5 rounded border text-xs font-medium inline-flex items-center gap-1 cursor-pointer disabled:opacity-60"
                        style={{
                          backgroundColor: 'var(--accent-soft)',
                          borderColor: 'var(--accent-border)',
                          color: 'var(--accent)',
                        }}
                      >
                        <Sparkles className="w-3.5 h-3.5" />
                        <span>{extractingId === r.id ? '生成中...' : '提炼优势画像'}</span>
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* 优势能力画像列表 */}
          <section className="space-y-4">
            <h2 className="text-base font-semibold">《优势能力画像》与可迁移岗位方向</h2>
            {personas.length === 0 ? (
              <div
                className="panel-card rounded-lg border-dashed p-8 text-center text-xs"
                style={{ borderColor: 'var(--border-strong)', color: 'var(--text-muted)' }}
              >
                上传简历后点击“提炼优势画像”，即可在此查看能力证据链、可迁移岗位族与一键搜岗词。
              </div>
            ) : (
              personas.map((p) => (
                <article
                  key={p.id}
                  className="panel-card rounded-lg p-5 space-y-4"
                  style={{
                    borderColor: p.is_active ? 'var(--accent-border)' : 'var(--border-default)',
                  }}
                >
                  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="text-lg font-bold">{p.name}</h3>
                        {p.is_active && (
                          <span
                            className="px-2 py-0.5 rounded text-[11px] border"
                            style={{
                              backgroundColor: 'var(--accent-soft)',
                              borderColor: 'var(--accent-border)',
                              color: 'var(--accent)',
                            }}
                          >
                            当前匹配画像
                          </span>
                        )}
                        <span
                          className="text-[11px] font-mono-num"
                          style={{ color: 'var(--text-muted)' }}
                        >
                          v{p.persona_version} · {p.source_engine}
                        </span>
                      </div>
                      <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
                        {p.positioning_summary}
                      </p>
                    </div>

                    <div className="flex items-center gap-2 shrink-0 flex-wrap">
                      <button
                        type="button"
                        onClick={() =>
                          editingPersonaId === p.id
                            ? setEditingPersonaId(null)
                            : startEditPersona(p)
                        }
                        className="px-3 py-1.5 rounded border text-xs cursor-pointer"
                        style={{
                          borderColor: 'var(--border-default)',
                          color: 'var(--text-secondary)',
                        }}
                      >
                        {editingPersonaId === p.id ? '收起参数' : '编辑筛选参数'}
                      </button>
                      {!p.is_active && (
                        <button
                          type="button"
                          onClick={() => void handleActivatePersona(p.id)}
                          className="px-3 py-1.5 rounded border text-xs cursor-pointer"
                          style={{
                            borderColor: 'var(--accent-border)',
                            color: 'var(--accent)',
                          }}
                        >
                          设为当前画像
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => void handleDeletePersona(p.id)}
                        className="p-1.5 rounded cursor-pointer"
                        style={{ color: 'var(--text-muted)' }}
                        aria-label="删除画像"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>

                  {/* 画像专属筛选参数徽章 */}
                  <div className="flex flex-wrap gap-1.5 text-[11px]">
                    <span className="panel-subtle px-2 py-0.5 rounded">
                      城市：{p.target_city || '深圳'}
                    </span>
                    <span className="panel-subtle px-2 py-0.5 rounded font-mono-num">
                      期望薪资：{p.salary_min.toLocaleString()}–{p.salary_max.toLocaleString()} 元
                    </span>
                    <span className="panel-subtle px-2 py-0.5 rounded">
                      经验段：{EXP_TIER_LABEL[p.experience_tier] || p.experience_tier}
                    </span>
                    <span className="panel-subtle px-2 py-0.5 rounded">
                      专业：{MAJOR_LABEL[p.major_category] || p.major_category}
                    </span>
                    {p.graduation_year && (
                      <span className="panel-subtle px-2 py-0.5 rounded font-mono-num">
                        届别：{p.graduation_year}届
                      </span>
                    )}
                    {p.custom_red_flags?.length > 0 && (
                      <span className="panel-subtle px-2 py-0.5 rounded" style={{ color: 'var(--warn)' }}>
                        自定义红线：{p.custom_red_flags.join('、')}
                      </span>
                    )}
                  </div>

                  {/* 在线编辑筛选参数表单 */}
                  {editingPersonaId === p.id && editDraft && (
                    <form
                      onSubmit={(e) => void handleSavePersonaSettings(e, p.id)}
                      className="panel-subtle rounded-md p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs"
                    >
                      <label className="space-y-1">
                        <span style={{ color: 'var(--text-secondary)' }}>画像名称</span>
                        <input
                          type="text"
                          value={editDraft.name}
                          onChange={(e) => setEditDraft({ ...editDraft, name: e.target.value })}
                          className="input-field w-full rounded px-2.5 py-1.5"
                        />
                      </label>
                      <label className="space-y-1">
                        <span style={{ color: 'var(--text-secondary)' }}>目标城市</span>
                        <input
                          type="text"
                          value={editDraft.target_city}
                          onChange={(e) => setEditDraft({ ...editDraft, target_city: e.target.value })}
                          className="input-field w-full rounded px-2.5 py-1.5"
                        />
                      </label>
                      <label className="space-y-1">
                        <span style={{ color: 'var(--text-secondary)' }}>经验段</span>
                        <select
                          value={editDraft.experience_tier}
                          onChange={(e) =>
                            setEditDraft({
                              ...editDraft,
                              experience_tier: e.target.value as PersonaSettingsPayload['experience_tier'],
                            })
                          }
                          className="input-field w-full rounded px-2.5 py-1.5"
                        >
                          <option value="entry">应届 / 1年内</option>
                          <option value="junior">1–3年经验</option>
                          <option value="mid">3–5年经验</option>
                          <option value="senior">5年以上资深</option>
                        </select>
                      </label>
                      <label className="space-y-1">
                        <span style={{ color: 'var(--text-secondary)' }}>期望最低月薪（元）</span>
                        <input
                          type="number"
                          min={0}
                          value={editDraft.salary_min}
                          onChange={(e) => setEditDraft({ ...editDraft, salary_min: Number(e.target.value) })}
                          className="input-field w-full rounded px-2.5 py-1.5 tabular"
                        />
                      </label>
                      <label className="space-y-1">
                        <span style={{ color: 'var(--text-secondary)' }}>期望最高月薪（元）</span>
                        <input
                          type="number"
                          min={0}
                          value={editDraft.salary_max}
                          onChange={(e) => setEditDraft({ ...editDraft, salary_max: Number(e.target.value) })}
                          className="input-field w-full rounded px-2.5 py-1.5 tabular"
                        />
                      </label>
                      <label className="space-y-1">
                        <span style={{ color: 'var(--text-secondary)' }}>专业大类</span>
                        <select
                          value={editDraft.major_category}
                          onChange={(e) =>
                            setEditDraft({
                              ...editDraft,
                              major_category: e.target.value as PersonaSettingsPayload['major_category'],
                            })
                          }
                          className="input-field w-full rounded px-2.5 py-1.5"
                        >
                          <option value="media_biz">新媒体 / 商科运营</option>
                          <option value="tech">计算机 / 理工技术</option>
                          <option value="engineering">建筑 / 工程施工</option>
                          <option value="general">通用不限</option>
                        </select>
                      </label>
                      <label className="space-y-1">
                        <span style={{ color: 'var(--text-secondary)' }}>校招届别（社招留空）</span>
                        <input
                          type="text"
                          value={editDraft.graduation_year}
                          onChange={(e) => setEditDraft({ ...editDraft, graduation_year: e.target.value })}
                          placeholder="如 2026，社招留空"
                          className="input-field w-full rounded px-2.5 py-1.5 font-mono-num"
                        />
                      </label>
                      <label className="space-y-1 sm:col-span-2">
                        <span style={{ color: 'var(--text-secondary)' }}>自定义排雷词（顿号或逗号分隔）</span>
                        <input
                          type="text"
                          value={editCustomFlagsText}
                          onChange={(e) => setEditCustomFlagsText(e.target.value)}
                          placeholder="如 外派、驻场、夜班"
                          className="input-field w-full rounded px-2.5 py-1.5"
                        />
                      </label>
                      <div className="sm:col-span-2 lg:col-span-3 flex justify-end gap-2 pt-1">
                        <button
                          type="button"
                          onClick={() => setEditingPersonaId(null)}
                          className="px-3 py-1.5 rounded border cursor-pointer"
                          style={{ borderColor: 'var(--border-default)' }}
                        >
                          取消
                        </button>
                        <button
                          type="submit"
                          disabled={savingPersona}
                          className="px-4 py-1.5 rounded font-medium cursor-pointer disabled:opacity-60"
                          style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                        >
                          {savingPersona ? '保存重筛中...' : '保存参数并重跑专属排雷'}
                        </button>
                      </div>
                    </form>
                  )}

                  {/* 核心优势证据链 */}
                  {p.core_strengths.length > 0 && (
                    <div className="space-y-2">
                      <div className="text-xs font-semibold" style={{ color: 'var(--text-secondary)' }}>
                        核心优势（锚定简历真实证据）
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                        {p.core_strengths.map((s, idx) => (
                          <div key={idx} className="panel-subtle rounded-md p-3 text-xs space-y-1">
                            <div className="font-semibold" style={{ color: 'var(--accent)' }}>
                              {s.skill}
                            </div>
                            <div style={{ color: 'var(--text-secondary)' }}>{s.evidence}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* 可迁移岗位族 */}
                  {p.target_job_families.length > 0 && (
                    <div className="space-y-2">
                      <div className="text-xs font-semibold" style={{ color: 'var(--text-secondary)' }}>
                        推荐拓展岗位族（跳出原职称限制）
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                        {p.target_job_families.map((fam, idx) => (
                          <div
                            key={idx}
                            className="panel-subtle rounded-md p-3.5 text-xs flex flex-col justify-between gap-2.5"
                          >
                            <div className="space-y-1">
                              <div className="text-sm font-semibold">{fam.family_name}</div>
                              <p style={{ color: 'var(--text-secondary)' }}>{fam.reason}</p>
                              <div className="flex flex-wrap gap-1 pt-1">
                                {fam.search_keywords.map((kw) => (
                                  <span
                                    key={kw}
                                    className="px-1.5 py-0.5 rounded border text-[11px]"
                                    style={{
                                      borderColor: 'var(--border-default)',
                                      color: 'var(--info)',
                                    }}
                                  >
                                    {kw}
                                  </span>
                                ))}
                              </div>
                            </div>
                            {fam.search_keywords.length > 0 && (
                              <button
                                type="button"
                                onClick={() => onLaunchSearch(fam.search_keywords)}
                                className="w-full py-1.5 rounded border font-medium inline-flex items-center justify-center gap-1 cursor-pointer"
                                style={{
                                  backgroundColor: 'var(--accent-soft)',
                                  borderColor: 'var(--accent-border)',
                                  color: 'var(--accent)',
                                }}
                              >
                                <Search className="w-3.5 h-3.5" />
                                <span>一键带入岗位搜索</span>
                              </button>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {p.avoid_red_flags.length > 0 && (
                    <div className="flex items-center gap-2 flex-wrap text-xs">
                      <span style={{ color: 'var(--danger)' }}>排雷红线：</span>
                      {p.avoid_red_flags.map((flag) => (
                        <span
                          key={flag}
                          className="px-2 py-0.5 rounded border"
                          style={{
                            backgroundColor: 'var(--danger-soft)',
                            borderColor: 'rgba(244,63,94,0.35)',
                            color: 'var(--danger)',
                          }}
                        >
                          {flag}
                        </span>
                      ))}
                    </div>
                  )}
                </article>
              ))
            )}
          </section>

          {/* V2.0 AI 相近岗位动态发现 */}
          <section className="panel-card rounded-lg p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <Compass className="w-4 h-4" style={{ color: 'var(--accent)' }} />
                  <h2 className="text-base font-semibold">AI 相近岗位动态发现</h2>
                  {discovery && (
                    <span
                      className="px-2 py-0.5 rounded text-[11px] font-mono-num border"
                      style={{
                        backgroundColor: 'var(--info-soft)',
                        borderColor: 'var(--border-default)',
                        color: 'var(--info)',
                      }}
                    >
                      锚定 {discovery.seed_job_count} 个高分/收藏/绿灯样本
                    </span>
                  )}
                </div>
                <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
                  结合当前画像真实优势与本库已验证的高分岗位，动态挖掘值得横向拓展的岗位族与新搜索词（薪资区间均由本地真实样本算出）
                </p>
              </div>
              <div className="flex items-center gap-2 flex-wrap">
                {discovery?.agent_prompt && (
                  <button
                    type="button"
                    onClick={() =>
                      setAgentPromptCard({
                        title: '让 Antigravity Agent 深挖更多相近岗位族',
                        text: discovery.agent_prompt,
                      })
                    }
                    className="px-3 py-1.5 rounded-md border text-xs cursor-pointer"
                    style={{
                      borderColor: 'var(--accent-border)',
                      color: 'var(--accent)',
                    }}
                  >
                    复制 Agent 深挖指令
                  </button>
                )}
                <button
                  type="button"
                  disabled={discoveryLoading}
                  onClick={() => void handleRefreshDiscovery()}
                  className="px-3 py-1.5 rounded-md border text-xs inline-flex items-center gap-1 cursor-pointer disabled:opacity-60"
                  style={{
                    borderColor: 'var(--border-default)',
                    color: 'var(--text-secondary)',
                  }}
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${discoveryLoading ? 'animate-spin' : ''}`} />
                  <span>刷新发现</span>
                </button>
              </div>
            </div>

            {!discovery || discovery.families.length === 0 ? (
              <div
                className="panel-subtle rounded-md p-6 text-center text-xs"
                style={{ color: 'var(--text-muted)' }}
              >
                暂无可推荐的相近岗位族。请先上传简历并激活一份《优势能力画像》。
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
                {discovery.families.map((fam) => {
                  const kwStrings = fam.suggested_keywords.map((k) => k.keyword)
                  return (
                    <article
                      key={fam.family_name}
                      className="panel-subtle rounded-lg p-4 flex flex-col gap-2.5 text-xs"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="font-bold text-sm leading-snug">{fam.family_name}</div>
                          <div className="mt-0.5 text-[11px]" style={{ color: 'var(--info)' }}>
                            {fam.category_tag}
                          </div>
                        </div>
                        <span
                          className="shrink-0 px-2 py-0.5 rounded font-mono-num font-semibold border"
                          style={{
                            backgroundColor: 'var(--accent-soft)',
                            borderColor: 'var(--accent-border)',
                            color: 'var(--accent)',
                          }}
                        >
                          契合 {fam.match_score_hint}
                        </span>
                      </div>

                      <p className="leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                        {fam.reason}
                      </p>

                      <div
                        className="rounded px-2.5 py-1.5 text-[11px] leading-relaxed"
                        style={{
                          backgroundColor: 'var(--bg-surface)',
                          color: 'var(--text-muted)',
                        }}
                      >
                        <div>推导依据：{fam.source_basis}</div>
                        <div className="mt-0.5 font-mono-num" style={{ color: 'var(--text-primary)' }}>
                          实测薪资带：{fam.expected_salary_band}
                        </div>
                      </div>

                      <div className="flex flex-wrap gap-1.5">
                        {fam.suggested_keywords.map((k) => (
                          <span
                            key={k.keyword}
                            className="px-2 py-0.5 rounded border text-[11px]"
                            style={{
                              borderColor: k.is_new
                                ? 'var(--accent-border)'
                                : 'var(--border-default)',
                              backgroundColor: k.is_new
                                ? 'var(--accent-soft)'
                                : 'transparent',
                              color: k.is_new
                                ? 'var(--accent)'
                                : 'var(--text-muted)',
                            }}
                          >
                            {k.keyword}
                            {k.is_new ? ' ·新' : ''}
                          </span>
                        ))}
                      </div>

                      <div className="mt-auto pt-2 flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => onLaunchSearch(kwStrings.slice(0, 3))}
                          className="flex-1 px-2.5 py-1.5 rounded border font-medium inline-flex items-center justify-center gap-1 cursor-pointer"
                          style={{
                            borderColor: 'var(--accent-border)',
                            color: 'var(--accent)',
                          }}
                        >
                          <Search className="w-3.5 h-3.5" />
                          <span>去 BOSS 搜</span>
                        </button>
                        <button
                          type="button"
                          disabled={applyingFamily === fam.family_name}
                          onClick={() => void handleApplyDiscoveryKeywords(fam.family_name, kwStrings.slice(0, 4))}
                          className="flex-1 px-2.5 py-1.5 rounded border inline-flex items-center justify-center gap-1 cursor-pointer disabled:opacity-50"
                          style={{
                            borderColor: 'var(--border-default)',
                            backgroundColor: 'var(--bg-surface)',
                            color: 'var(--text-secondary)',
                          }}
                        >
                          <Plus className="w-3.5 h-3.5" />
                          <span>
                            {applyingFamily === fam.family_name ? '加入中...' : '加入扩样词池'}
                          </span>
                        </button>
                      </div>
                    </article>
                  )
                })}
              </div>
            )}
          </section>
        </div>
      )}

      {/* Tab 2: 五维岗位评估与公司背调 */}
      {tab === 'analysis' && (
        <div className="space-y-5">
          <section className="panel-card rounded-lg p-5">
            <div className="flex items-center justify-between gap-2 flex-wrap mb-3">
              <div className="flex items-center gap-2">
                <HelpCircle className="w-4 h-4" style={{ color: 'var(--accent)' }} />
                <h2 className="text-sm font-semibold">五维评分标准与“未知项”防失真规则</h2>
              </div>
              <select
                value={filterPersonaId ?? ''}
                onChange={(e) =>
                  setFilterPersonaId(e.target.value ? Number(e.target.value) : null)
                }
                className="input-field rounded px-2.5 py-1 text-xs"
              >
                <option value="">全部画像结果</option>
                {personas.map((p) => (
                  <option key={p.id} value={p.id}>
                    仅看画像：{p.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
              {RUBRIC.map((item) => (
                <div key={item.name} className="panel-subtle rounded-md p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold">{item.name}</span>
                    <span
                      className="text-xs font-mono-num font-bold"
                      style={{ color: 'var(--accent)' }}
                    >
                      {item.weight}分
                    </span>
                  </div>
                  <p className="text-[11px] mt-1.5" style={{ color: 'var(--text-muted)' }}>
                    {item.desc}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {records.length === 0 ? (
            <div
              className="panel-card rounded-lg border-dashed p-10 text-center space-y-2"
              style={{ borderColor: 'var(--border-strong)' }}
            >
              <Cpu className="w-7 h-7 mx-auto opacity-50" style={{ color: 'var(--accent)' }} />
              <p className="text-base font-medium">暂无 AI 分析报告</p>
              <p className="text-xs max-w-lg mx-auto" style={{ color: 'var(--text-muted)' }}>
                你可以先在“简历与优势画像”标签上传简历提炼画像，或在“岗位搜索”详情抽屉中触发分析。
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              <div className="lg:col-span-5 space-y-2.5">
                {records.map((rec) => {
                  const active = selected?.id === rec.id
                  return (
                    <button
                      key={rec.id}
                      type="button"
                      onClick={() => setSelectedId(rec.id)}
                      className="panel-card w-full rounded-lg p-4 text-left cursor-pointer space-y-1.5"
                      style={{
                        borderColor: active ? 'var(--accent-border)' : 'var(--border-default)',
                      }}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="font-semibold text-sm truncate">{rec.job_title}</div>
                          <div className="text-xs mt-0.5 truncate" style={{ color: 'var(--text-secondary)' }}>
                            {rec.company_name} · {rec.salary_raw || '面议'}
                          </div>
                        </div>
                        <div className="text-right shrink-0">
                          <div
                            className="text-lg font-bold font-mono-num"
                            style={{ color: 'var(--accent)' }}
                          >
                            {rec.total_score.toFixed(1)}
                          </div>
                          <div className="text-[11px]" style={{ color: 'var(--text-muted)' }}>
                            完整度 {Math.round(rec.completeness_pct)}%
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center justify-between text-[11px]" style={{ color: 'var(--text-muted)' }}>
                        <span>画像：{rec.persona_name}</span>
                        <span>
                          背调：
                          {rec.company_intel_status === 'completed'
                            ? '已完成'
                            : rec.company_intel_status === 'pending'
                              ? '队列中'
                              : '未开始'}
                        </span>
                      </div>
                    </button>
                  )
                })}
              </div>

              {selected && (
                <div className="panel-card rounded-lg p-5 lg:col-span-7 space-y-4">
                  <div className="flex items-start justify-between gap-3 flex-wrap">
                    <div>
                      <h3 className="text-lg font-bold">{selected.job_title}</h3>
                      <p className="text-xs mt-0.5" style={{ color: 'var(--text-secondary)' }}>
                        {selected.company_name} · {selected.city} · 画像：{selected.persona_name} · 引擎：
                        {selected.source_engine}
                      </p>
                    </div>
                    <span
                      className="px-2.5 py-1 rounded text-xs font-medium border"
                      style={{
                        backgroundColor: 'var(--accent-soft)',
                        borderColor: 'var(--accent-border)',
                        color: 'var(--accent)',
                      }}
                    >
                      {selected.recommend_level}
                    </span>
                  </div>

                  <ScoreRadarChart
                    salary={selected.salary_score}
                    growth={selected.growth_score}
                    match={selected.match_score}
                    stability={selected.stability_score}
                    wlb={selected.wlb_score}
                    theme={theme}
                  />

                  {selected.unknown_fields.length > 0 && (
                    <div
                      className="p-3 rounded-md border text-xs flex items-start gap-2"
                      style={{
                        backgroundColor: 'var(--warn-soft)',
                        borderColor: 'rgba(245,158,11,0.35)',
                        color: 'var(--warn)',
                      }}
                    >
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <div>
                        未知字段（未扣分，建议面试确认）：
                        {selected.unknown_fields.join('、')}
                      </div>
                    </div>
                  )}

                  <p className="text-sm leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                    {selected.summary}
                  </p>

                  <RequirementMatrixCard
                    workContent={selected.work_content}
                    matrix={selected.requirements_matrix}
                  />

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                    <div className="panel-subtle rounded-md p-3">
                      <div className="font-semibold mb-1.5" style={{ color: 'var(--accent)' }}>
                        岗位优势与匹配点
                      </div>
                      <ul className="list-disc list-inside space-y-1">
                        {selected.strengths.map((s) => (
                          <li key={s}>{s}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="panel-subtle rounded-md p-3">
                      <div className="font-semibold mb-1.5" style={{ color: 'var(--warn)' }}>
                        面试重点核实
                      </div>
                      <ul className="list-disc list-inside space-y-1">
                        {selected.interview_questions.map((q) => (
                          <li key={q}>{q}</li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  {selectedIntel && (
                    <CompanyIntelCard intel={selectedIntel} onUpdated={setSelectedIntel} />
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
