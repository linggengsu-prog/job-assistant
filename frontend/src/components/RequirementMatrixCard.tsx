import { AlertCircle, CheckCircle2, ClipboardList, XCircle } from 'lucide-react'
import type { RequirementMatchItem, WorkContentBreakdown } from '../api/client'

interface RequirementMatrixCardProps {
  workContent?: WorkContentBreakdown
  matrix?: RequirementMatchItem[]
}

export function RequirementMatrixCard({
  workContent,
  matrix = [],
}: RequirementMatrixCardProps) {
  const hasWork =
    workContent &&
    ((workContent.daily_tasks?.length ?? 0) > 0 ||
      (workContent.core_deliverables?.length ?? 0) > 0 ||
      Boolean(workContent.hidden_reality))
  const hasMatrix = matrix.length > 0

  if (!hasWork && !hasMatrix) {
    return null
  }

  return (
    <div className="space-y-4 text-xs">
      {/* 岗位真实日常工作拆解 */}
      {hasWork && (
        <div className="panel-subtle rounded-lg p-4 space-y-3">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <div className="flex items-center gap-1.5 text-sm font-semibold">
              <ClipboardList className="w-4 h-4" style={{ color: 'var(--info)' }} />
              <span>岗位真实工作内容拆解</span>
            </div>
            <span
              className="px-2 py-0.5 rounded border text-[10px]"
              style={{
                backgroundColor:
                  workContent?.jd_source === 'full_jd'
                    ? 'var(--accent-soft)'
                    : 'var(--warn-soft)',
                borderColor:
                  workContent?.jd_source === 'full_jd'
                    ? 'var(--accent-border)'
                    : 'rgba(245,158,11,0.35)',
                color:
                  workContent?.jd_source === 'full_jd' ? 'var(--accent)' : 'var(--warn)',
              }}
            >
              {workContent?.jd_source === 'full_jd'
                ? '基于完整 JD 原文'
                : '仅基于列表摘要（待粘贴完整 JD）'}
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {(workContent?.daily_tasks?.length ?? 0) > 0 && (
              <div className="space-y-1">
                <div className="font-semibold" style={{ color: 'var(--text-secondary)' }}>
                  日常核心事务
                </div>
                <ul className="list-disc list-inside space-y-1" style={{ color: 'var(--text-secondary)' }}>
                  {workContent!.daily_tasks!.map((t, i) => (
                    <li key={i}>{t}</li>
                  ))}
                </ul>
              </div>
            )}
            {(workContent?.core_deliverables?.length ?? 0) > 0 && (
              <div className="space-y-1">
                <div className="font-semibold" style={{ color: 'var(--accent)' }}>
                  关键考核产出
                </div>
                <ul className="list-disc list-inside space-y-1" style={{ color: 'var(--text-secondary)' }}>
                  {workContent!.core_deliverables!.map((d, i) => (
                    <li key={i}>{d}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {workContent?.hidden_reality && (
            <div
              className="p-2.5 rounded border leading-relaxed"
              style={{
                backgroundColor: 'var(--bg-canvas)',
                borderColor: 'var(--border-default)',
                color: 'var(--text-secondary)',
              }}
            >
              <strong style={{ color: 'var(--text-primary)' }}>真实性/潜台词提示：</strong>
              {workContent.hidden_reality}
            </div>
          )}
        </div>
      )}

      {/* 入职条件 × 我的简历 逐条对照矩阵 */}
      {hasMatrix && (
        <div className="panel-subtle rounded-lg p-4 space-y-2.5">
          <div className="text-sm font-semibold">入职条件 × 我的简历 逐条对照矩阵</div>
          <div className="space-y-2">
            {matrix.map((item, idx) => {
              const cfg =
                item.status === 'met'
                  ? {
                      label: '已满足',
                      color: 'var(--accent)',
                      bg: 'var(--accent-soft)',
                      border: 'var(--accent-border)',
                      Icon: CheckCircle2,
                    }
                  : item.status === 'partial'
                    ? {
                        label: '需包装/补齐',
                        color: 'var(--warn)',
                        bg: 'var(--warn-soft)',
                        border: 'rgba(245,158,11,0.35)',
                        Icon: AlertCircle,
                      }
                    : {
                        label: '硬缺口',
                        color: 'var(--danger)',
                        bg: 'var(--danger-soft)',
                        border: 'rgba(244,63,94,0.35)',
                        Icon: XCircle,
                      }
              const Icon = cfg.Icon
              return (
                <div
                  key={idx}
                  className="rounded-md border p-3 space-y-1.5"
                  style={{
                    backgroundColor: 'var(--bg-canvas)',
                    borderColor: 'var(--border-default)',
                  }}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="font-medium text-xs leading-snug">{item.requirement}</div>
                    <span
                      className="shrink-0 px-2 py-0.5 rounded border inline-flex items-center gap-1 text-[10px] font-medium"
                      style={{
                        backgroundColor: cfg.bg,
                        borderColor: cfg.border,
                        color: cfg.color,
                      }}
                    >
                      <Icon className="w-3 h-3" />
                      <span>{cfg.label}</span>
                    </span>
                  </div>
                  {item.my_evidence && (
                    <div style={{ color: 'var(--text-secondary)' }}>
                      <strong style={{ color: 'var(--text-muted)' }}>我的依据：</strong>
                      {item.my_evidence}
                    </div>
                  )}
                  {item.advice && (
                    <div style={{ color: 'var(--info)' }}>
                      <strong>应对建议：</strong>
                      {item.advice}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
