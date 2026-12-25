import { useMemo, useState } from 'react'
import { AlertTriangle, CheckCircle2, Eye, Filter } from 'lucide-react'
import type { ResumeDiffData, ResumeDiffSegment, TruthfulnessAudit } from '../api/client'

interface ResumeDiffViewProps {
  diff: ResumeDiffData
  truthfulnessAudit: TruthfulnessAudit
  baseName?: string
  versionName?: string
}

function renderSegments(segments: ResumeDiffSegment[], side: 'left' | 'right') {
  if (!segments || segments.length === 0) {
    return <span className="opacity-30">&nbsp;</span>
  }
  return segments.map((seg, idx) => {
    if (seg.op === 'equal') {
      return <span key={idx}>{seg.text}</span>
    }
    if (side === 'left' && seg.op === 'delete') {
      return (
        <mark
          key={idx}
          className="rounded px-0.5 line-through decoration-rose-400/70"
          style={{
            backgroundColor: 'rgba(244, 63, 94, 0.22)',
            color: 'var(--text-primary)',
          }}
        >
          {seg.text}
        </mark>
      )
    }
    if (side === 'right' && seg.op === 'insert') {
      return (
        <mark
          key={idx}
          className="rounded px-0.5 font-medium"
          style={{
            backgroundColor: 'rgba(16, 185, 129, 0.24)',
            color: 'var(--text-primary)',
          }}
        >
          {seg.text}
        </mark>
      )
    }
    return <span key={idx}>{seg.text}</span>
  })
}

export function ResumeDiffView({
  diff,
  truthfulnessAudit,
  baseName = '原始简历',
  versionName = '定制版简历',
}: ResumeDiffViewProps) {
  const [onlyChanges, setOnlyChanges] = useState(false)

  const visibleRows = useMemo(() => {
    if (!onlyChanges) return diff.rows
    return diff.rows.filter((r) => r.type !== 'equal')
  }, [diff.rows, onlyChanges])

  return (
    <div className="space-y-3">
      {/* 真实性核验哨兵横幅 */}
      <div
        className="rounded-md border px-3.5 py-2.5 flex items-start gap-2.5 text-xs"
        style={{
          backgroundColor: truthfulnessAudit.passed_basic_check
            ? 'var(--accent-soft)'
            : 'var(--warn-soft)',
          borderColor: truthfulnessAudit.passed_basic_check
            ? 'var(--accent-border)'
            : 'rgba(245, 158, 11, 0.45)',
          color: truthfulnessAudit.passed_basic_check ? 'var(--accent)' : 'var(--warn)',
        }}
      >
        {truthfulnessAudit.passed_basic_check ? (
          <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
        ) : (
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
        )}
        <div className="space-y-1 min-w-0">
          <div className="font-semibold">
            {truthfulnessAudit.passed_basic_check
              ? '真实性哨兵通过'
              : '真实性哨兵提醒：发现新增数字/指标'}
          </div>
          <div style={{ color: 'var(--text-primary)' }}>{truthfulnessAudit.message}</div>
          {truthfulnessAudit.new_numbers_to_verify.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-0.5">
              {truthfulnessAudit.new_numbers_to_verify.map((num) => (
                <span
                  key={num}
                  className="px-1.5 py-0.5 rounded border font-mono-num text-[11px]"
                  style={{
                    borderColor: 'rgba(245, 158, 11, 0.5)',
                    backgroundColor: 'var(--bg-surface)',
                    color: 'var(--warn)',
                  }}
                >
                  {num}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Diff 汇总与筛选条 */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-2 font-mono-num">
          <span
            className="px-2 py-0.5 rounded border"
            style={{
              backgroundColor: 'var(--info-soft)',
              borderColor: 'var(--border-default)',
              color: 'var(--info)',
            }}
          >
            保留相似度 {diff.stats.similarity_pct.toFixed(1)}%
          </span>
          <span
            className="px-2 py-0.5 rounded border"
            style={{
              backgroundColor: 'var(--accent-soft)',
              borderColor: 'var(--accent-border)',
              color: 'var(--accent)',
            }}
          >
            + 新增 {diff.stats.added_lines} 行
          </span>
          <span
            className="px-2 py-0.5 rounded border"
            style={{
              backgroundColor: 'var(--danger-soft)',
              borderColor: 'rgba(244, 63, 94, 0.35)',
              color: 'var(--danger)',
            }}
          >
            - 删除 {diff.stats.removed_lines} 行
          </span>
          <span
            className="px-2 py-0.5 rounded border"
            style={{
              backgroundColor: 'var(--warn-soft)',
              borderColor: 'rgba(245, 158, 11, 0.35)',
              color: 'var(--warn)',
            }}
          >
            ~ 修改 {diff.stats.changed_lines} 行
          </span>
        </div>

        <button
          type="button"
          onClick={() => setOnlyChanges((v) => !v)}
          className="px-2.5 py-1 rounded border inline-flex items-center gap-1.5 cursor-pointer"
          style={{
            borderColor: onlyChanges ? 'var(--accent-border)' : 'var(--border-default)',
            backgroundColor: onlyChanges ? 'var(--accent-soft)' : 'var(--bg-surface)',
            color: onlyChanges ? 'var(--accent)' : 'var(--text-secondary)',
          }}
        >
          {onlyChanges ? <Eye className="w-3.5 h-3.5" /> : <Filter className="w-3.5 h-3.5" />}
          <span>{onlyChanges ? '展开全部行' : '仅看变动行'}</span>
        </button>
      </div>

      {/* 左右分栏 Diff 视图 */}
      <div
        className="rounded-lg border overflow-hidden"
        style={{
          borderColor: 'var(--border-default)',
          backgroundColor: 'var(--bg-canvas)',
        }}
      >
        <div
          className="grid grid-cols-1 lg:grid-cols-2 border-b text-xs font-semibold"
          style={{
            borderColor: 'var(--border-default)',
            backgroundColor: 'var(--bg-surface-elevated)',
          }}
        >
          <div className="px-3 py-2 border-b lg:border-b-0 lg:border-r truncate" style={{ borderColor: 'var(--border-default)' }}>
            原版：{baseName}
          </div>
          <div className="px-3 py-2 truncate" style={{ color: 'var(--accent)' }}>
            定制版：{versionName}
          </div>
        </div>

        {visibleRows.length === 0 ? (
          <div className="p-6 text-center text-xs" style={{ color: 'var(--text-muted)' }}>
            当前两个版本文本完全一致，没有差异行。
          </div>
        ) : (
          <div className="max-h-[480px] overflow-auto divide-y text-xs leading-relaxed" style={{ borderColor: 'var(--border-default)' }}>
            {visibleRows.map((row, idx) => {
              const leftBg =
                row.type === 'delete'
                  ? 'rgba(244, 63, 94, 0.12)'
                  : row.type === 'replace'
                    ? 'rgba(244, 63, 94, 0.06)'
                    : 'transparent'
              const rightBg =
                row.type === 'insert'
                  ? 'rgba(16, 185, 129, 0.12)'
                  : row.type === 'replace'
                    ? 'rgba(16, 185, 129, 0.07)'
                    : 'transparent'
              return (
                <div
                  key={idx}
                  className="grid grid-cols-1 lg:grid-cols-2"
                  style={{ borderColor: 'var(--border-default)' }}
                >
                  <div
                    className="flex gap-2 px-2.5 py-1 border-b lg:border-b-0 lg:border-r min-w-0"
                    style={{
                      backgroundColor: leftBg,
                      borderColor: 'var(--border-default)',
                    }}
                  >
                    <span
                      className="w-7 shrink-0 text-right select-none font-mono-num text-[11px]"
                      style={{ color: 'var(--text-muted)' }}
                    >
                      {row.left_line_no ?? ''}
                    </span>
                    <div className="whitespace-pre-wrap break-words min-w-0 flex-1">
                      {row.type === 'replace'
                        ? renderSegments(row.left_segments, 'left')
                        : row.left_text || (
                            <span className="opacity-30">&nbsp;</span>
                          )}
                    </div>
                  </div>

                  <div
                    className="flex gap-2 px-2.5 py-1 min-w-0"
                    style={{ backgroundColor: rightBg }}
                  >
                    <span
                      className="w-7 shrink-0 text-right select-none font-mono-num text-[11px]"
                      style={{ color: 'var(--text-muted)' }}
                    >
                      {row.right_line_no ?? ''}
                    </span>
                    <div className="whitespace-pre-wrap break-words min-w-0 flex-1">
                      {row.type === 'replace'
                        ? renderSegments(row.right_segments, 'right')
                        : row.right_text || (
                            <span className="opacity-30">&nbsp;</span>
                          )}
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
