import { useEffect, useState } from 'react'
import { ExternalLink, X } from 'lucide-react'
import { api, type CompanyIntelData, type JobDetailData } from '../api/client'

interface JobCompareModalProps {
  jobIds: number[]
  onClose: () => void
  onOpenJob: (jobId: number) => void
  onRemoveJob?: (jobId: number) => void
}

interface CompareEntry {
  job: JobDetailData
  intel: CompanyIntelData | null
}

const LIGHT_META: Record<string, { label: string; color: string; bg: string; border: string }> = {
  green: {
    label: '绿灯安全',
    color: 'var(--accent)',
    bg: 'var(--accent-soft)',
    border: 'var(--accent-border)',
  },
  yellow: {
    label: '黄灯待核实',
    color: 'var(--warn)',
    bg: 'var(--warn-soft)',
    border: 'rgba(245,158,11,0.35)',
  },
  red: {
    label: '红灯预警',
    color: 'var(--danger)',
    bg: 'var(--danger-soft)',
    border: 'rgba(244,63,94,0.35)',
  },
}

export function JobCompareModal({
  jobIds,
  onClose,
  onOpenJob,
  onRemoveJob,
}: JobCompareModalProps) {
  const [entries, setEntries] = useState<CompareEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (jobIds.length === 0) {
      setEntries([])
      setLoading(false)
      return
    }
    let cancelled = false
    setLoading(true)
    setError(null)
    Promise.all(
      jobIds.map(async (id) => {
        const job = await api.getJobDetail(id)
        const intel = job.company?.id
          ? await api.getCompanyIntel(job.company.id).catch(() => null)
          : null
        return { job, intel }
      })
    )
      .then((res) => {
        if (!cancelled) setEntries(res)
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof Error ? e.message : '加载对比数据失败')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [jobIds])

  const bestTotal = Math.max(
    ...entries.map((e) => e.job.latest_analysis?.total_score ?? -1),
    0
  )

  const dimRows: Array<{
    key: 'salary_score' | 'growth_score' | 'match_score' | 'stability_score' | 'wlb_score'
    label: string
    max: number
  }> = [
    { key: 'salary_score', label: '薪资待遇', max: 25 },
    { key: 'growth_score', label: '职业发展', max: 25 },
    { key: 'match_score', label: '岗位匹配', max: 20 },
    { key: 'stability_score', label: '工作稳定性', max: 15 },
    { key: 'wlb_score', label: '生活平衡', max: 15 },
  ]

  return (
    <div
      className="fixed inset-0 z-50 bg-black/65 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
    >
      <div
        className="w-full max-w-6xl max-h-[88vh] rounded-lg border flex flex-col overflow-hidden"
        style={{
          backgroundColor: 'var(--bg-surface)',
          borderColor: 'var(--border-default)',
        }}
      >
        {/* 页头 */}
        <div
          className="px-5 py-4 border-b flex items-center justify-between gap-3"
          style={{ borderColor: 'var(--border-default)' }}
        >
          <div>
            <h2 className="text-lg font-bold">精选岗位横向对比（{entries.length}）</h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-secondary)' }}>
              同维度最高分已自动高亮，未披露项如实显示「未披露」，辅助一键决定先投哪家
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-md cursor-pointer"
            style={{ color: 'var(--text-secondary)' }}
            aria-label="关闭对比弹窗"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* 主体对比表 */}
        <div className="p-5 overflow-auto flex-1">
          {loading ? (
            <div className="py-16 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
              正在并行加载岗位情报与公司背调...
            </div>
          ) : error ? (
            <div
              className="p-4 rounded-md border text-sm"
              style={{
                backgroundColor: 'var(--danger-soft)',
                borderColor: 'rgba(244,63,94,0.35)',
                color: 'var(--danger)',
              }}
            >
              {error}
            </div>
          ) : entries.length === 0 ? (
            <div className="py-16 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
              暂无待对比岗位
            </div>
          ) : (
            <table className="w-full text-xs border-collapse table-fixed min-w-[700px]">
              <thead>
                <tr>
                  <th
                    className="w-28 p-2.5 text-left font-medium border-b"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
                  >
                    对比维度
                  </th>
                  {entries.map(({ job, intel }) => {
                    const light = intel?.verdict_light ? LIGHT_META[intel.verdict_light] : null
                    return (
                      <th
                        key={job.id}
                        className="p-3 text-left align-top border-b border-l"
                        style={{ borderColor: 'var(--border-default)' }}
                      >
                        <div className="space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-sm font-bold truncate">
                              {job.company?.name ?? '未知公司'}
                            </span>
                            {light && (
                              <span
                                className="px-2 py-0.5 rounded border text-[10px] font-medium shrink-0"
                                style={{
                                  backgroundColor: light.bg,
                                  borderColor: light.border,
                                  color: light.color,
                                }}
                              >
                                {light.label}
                              </span>
                            )}
                          </div>
                          <div className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                            {job.title}
                          </div>
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-mono-num font-bold" style={{ color: 'var(--accent)' }}>
                              {job.salary_raw || '面议'}
                            </span>
                            <span style={{ color: 'var(--text-muted)' }}>
                              {job.city}
                              {job.district ? `·${job.district}` : ''}
                            </span>
                            <span
                              className="px-1.5 py-0.5 rounded border text-[10px]"
                              style={{
                                borderColor: job.has_full_jd
                                  ? 'var(--accent-border)'
                                  : 'rgba(245,158,11,0.35)',
                                color: job.has_full_jd ? 'var(--accent)' : 'var(--warn)',
                              }}
                            >
                              {job.has_full_jd ? '完整 JD' : '仅摘要'}
                            </span>
                          </div>
                        </div>
                      </th>
                    )
                  })}
                </tr>
              </thead>

              <tbody>
                {/* 公司背景 */}
                <tr>
                  <td
                    className="p-2.5 font-medium border-b align-top"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
                  >
                    规模 / 阶段
                  </td>
                  {entries.map(({ job }) => (
                    <td
                      key={job.id}
                      className="p-2.5 border-b border-l align-top"
                      style={{ borderColor: 'var(--border-default)' }}
                    >
                      {job.company?.scale || '—'} · {job.company?.stage || '—'} ·{' '}
                      {job.company?.industry || '—'}
                      <div className="mt-1" style={{ color: 'var(--info)' }}>
                        HR：{job.hr_active_status || '未知'}
                      </div>
                    </td>
                  ))}
                </tr>

                {/* 综合评分 */}
                <tr>
                  <td
                    className="p-2.5 font-medium border-b align-top"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
                  >
                    综合评分
                  </td>
                  {entries.map(({ job }) => {
                    const a = job.latest_analysis
                    const isBest = a && a.total_score === bestTotal && bestTotal > 0
                    return (
                      <td
                        key={job.id}
                        className="p-2.5 border-b border-l align-top"
                        style={{
                          borderColor: 'var(--border-default)',
                          backgroundColor: isBest ? 'var(--accent-soft)' : 'transparent',
                        }}
                      >
                        {a ? (
                          <div className="flex items-baseline gap-2">
                            <span
                              className="text-xl font-bold font-mono-num"
                              style={{ color: isBest ? 'var(--accent)' : 'var(--text-primary)' }}
                            >
                              {a.total_score.toFixed(1)}
                            </span>
                            <span style={{ color: 'var(--text-secondary)' }}>
                              {a.recommend_level}（完整度 {Math.round(a.completeness_pct)}%）
                            </span>
                          </div>
                        ) : (
                          <span style={{ color: 'var(--text-muted)' }}>未评估</span>
                        )}
                      </td>
                    )
                  })}
                </tr>

                {/* 五维分项 */}
                {dimRows.map(({ key, label, max }) => {
                  const vals = entries.map((e) => e.job.latest_analysis?.[key] ?? null)
                  const validNums = vals.filter((v): v is number => v !== null)
                  const bestDim = validNums.length > 0 ? Math.max(...validNums) : null
                  return (
                    <tr key={key}>
                      <td
                        className="p-2.5 border-b"
                        style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
                      >
                        {label} (/{max})
                      </td>
                      {entries.map(({ job }, idx) => {
                        const val = vals[idx]
                        const isLead = val !== null && bestDim !== null && val === bestDim && validNums.length > 1
                        return (
                          <td
                            key={job.id}
                            className="p-2.5 border-b border-l font-mono-num"
                            style={{
                              borderColor: 'var(--border-default)',
                              color:
                                val === null
                                  ? 'var(--text-muted)'
                                  : isLead
                                    ? 'var(--accent)'
                                    : 'var(--text-primary)',
                              fontWeight: isLead ? 700 : 400,
                            }}
                          >
                            {val === null ? '未披露' : `${val} / ${max}${isLead ? ' ★' : ''}`}
                          </td>
                        )
                      })}
                    </tr>
                  )
                })}

                {/* 入职条件矩阵统计 */}
                <tr>
                  <td
                    className="p-2.5 font-medium border-b align-top"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
                  >
                    入职对照统计
                  </td>
                  {entries.map(({ job }) => {
                    const matrix = job.latest_analysis?.requirements_matrix ?? []
                    const met = matrix.filter((m) => m.status === 'met').length
                    const partial = matrix.filter((m) => m.status === 'partial').length
                    const gap = matrix.filter((m) => m.status === 'gap').length
                    return (
                      <td
                        key={job.id}
                        className="p-2.5 border-b border-l align-top"
                        style={{ borderColor: 'var(--border-default)' }}
                      >
                        {matrix.length === 0 ? (
                          <span style={{ color: 'var(--text-muted)' }}>待补对照</span>
                        ) : (
                          <div className="flex flex-wrap gap-1.5 font-mono-num">
                            <span style={{ color: 'var(--accent)' }}>满足 {met}</span>
                            <span style={{ color: 'var(--warn)' }}>部分 {partial}</span>
                            <span style={{ color: 'var(--danger)' }}>缺口 {gap}</span>
                          </div>
                        )}
                      </td>
                    )
                  })}
                </tr>

                {/* 商业模式与办公环境 */}
                <tr>
                  <td
                    className="p-2.5 font-medium border-b align-top"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
                  >
                    业务与办公环境
                  </td>
                  {entries.map(({ job, intel }) => (
                    <td
                      key={job.id}
                      className="p-2.5 border-b border-l align-top leading-relaxed space-y-1.5"
                      style={{
                        borderColor: 'var(--border-default)',
                        color: 'var(--text-secondary)',
                      }}
                    >
                      {intel?.business_model && <div>{intel.business_model}</div>}
                      {intel?.work_environment && (
                        <div style={{ color: 'var(--text-muted)' }}>
                          环境：{intel.work_environment}
                        </div>
                      )}
                      {!intel?.business_model && !intel?.work_environment && '—'}
                    </td>
                  ))}
                </tr>

                {/* 亮点 vs 风险 */}
                <tr>
                  <td
                    className="p-2.5 font-medium border-b align-top"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
                  >
                    核心亮点
                  </td>
                  {entries.map(({ job }) => {
                    const list = job.latest_analysis?.strengths?.slice(0, 3) ?? []
                    return (
                      <td
                        key={job.id}
                        className="p-2.5 border-b border-l align-top space-y-1 leading-relaxed"
                        style={{ borderColor: 'var(--border-default)', color: 'var(--accent)' }}
                      >
                        {list.length > 0
                          ? list.map((s) => <div key={s}>• {s}</div>)
                          : '—'}
                      </td>
                    )
                  })}
                </tr>
                <tr>
                  <td
                    className="p-2.5 font-medium border-b align-top"
                    style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
                  >
                    避坑提醒
                  </td>
                  {entries.map(({ job, intel }) => {
                    const alerts = [
                      ...(intel?.risk_alerts ?? []),
                      ...(job.latest_analysis?.risks ?? []),
                    ].slice(0, 3)
                    return (
                      <td
                        key={job.id}
                        className="p-2.5 border-b border-l align-top space-y-1 leading-relaxed"
                        style={{ borderColor: 'var(--border-default)', color: 'var(--warn)' }}
                      >
                        {alerts.length > 0
                          ? alerts.map((r) => <div key={r}>⚠ {r}</div>)
                          : '暂无明显红线'}
                      </td>
                    )
                  })}
                </tr>

                {/* 操作按钮 */}
                <tr>
                  <td className="p-2.5" />
                  {entries.map(({ job }) => (
                    <td
                      key={job.id}
                      className="p-3 border-l align-middle"
                      style={{ borderColor: 'var(--border-default)' }}
                    >
                      <div className="flex items-center gap-2 flex-wrap">
                        <button
                          type="button"
                          onClick={() => onOpenJob(job.id)}
                          className="px-3 py-1.5 rounded text-xs font-medium inline-flex items-center gap-1 cursor-pointer"
                          style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                        >
                          <span>打开 4-Tab 档案</span>
                          <ExternalLink className="w-3 h-3" />
                        </button>
                        {onRemoveJob && (
                          <button
                            type="button"
                            onClick={() => onRemoveJob(job.id)}
                            className="px-2.5 py-1.5 rounded border text-xs cursor-pointer"
                            style={{
                              borderColor: 'var(--border-default)',
                              color: 'var(--text-muted)',
                            }}
                          >
                            移出
                          </button>
                        )}
                      </div>
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  )
}
