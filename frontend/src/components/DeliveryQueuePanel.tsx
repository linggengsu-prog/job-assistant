import { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  ExternalLink,
  FolderOpen,
  RefreshCw,
  Send,
  ShieldAlert,
  Trash2,
} from 'lucide-react'
import {
  api,
  formatTime,
  IS_STATIC_DEMO,
  type DeliveryListData,
  type DeliveryRecordItem,
  type DeliveryStatus,
} from '../api/client'

interface DeliveryQueuePanelProps {
  refreshSignal: number
  onCountsChange?: (pendingCount: number) => void
}

const DELIVERY_STATUS_LABEL: Record<DeliveryStatus, string> = {
  pending_confirm: '待确认投递',
  greeted: '已打招呼',
  chatting: '已建立沟通',
  resume_sent: '已发附件简历',
  interview: '面试中',
  offer: '已拿 Offer',
  closed: '已结束',
  failed: '发送失败',
}

const FILTER_TABS: Array<{ key: 'all' | DeliveryStatus; label: string }> = [
  { key: 'all', label: '全部' },
  { key: 'pending_confirm', label: '待确认投递' },
  { key: 'greeted', label: '已打招呼' },
  { key: 'chatting', label: '沟通中' },
  { key: 'resume_sent', label: '已发简历' },
  { key: 'interview', label: '面试中' },
  { key: 'offer', label: 'Offer' },
  { key: 'closed', label: '已结束' },
]

export function DeliveryQueuePanel({
  refreshSignal,
  onCountsChange,
}: DeliveryQueuePanelProps) {
  const [data, setData] = useState<DeliveryListData | null>(null)
  const [filter, setFilter] = useState<'all' | DeliveryStatus>('all')
  const [loading, setLoading] = useState(true)
  const [draftMsgs, setDraftMsgs] = useState<Record<number, string>>({})
  const [draftNotes, setDraftNotes] = useState<Record<number, string>>({})
  const [confirmingId, setConfirmingId] = useState<number | null>(null)
  const [busyId, setBusyId] = useState<number | null>(null)
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.listDeliveries({ status: filter })
      setData(res)
      onCountsChange?.(res.counts.pending_confirm)
      setDraftMsgs((prev) => {
        const next = { ...prev }
        res.items.forEach((item) => {
          if (next[item.id] === undefined) next[item.id] = item.greeting_message
        })
        return next
      })
      setDraftNotes((prev) => {
        const next = { ...prev }
        res.items.forEach((item) => {
          if (next[item.id] === undefined) next[item.id] = item.note
        })
        return next
      })
    } catch (e) {
      setNotice({ type: 'err', text: e instanceof Error ? e.message : '加载投递队列失败' })
    } finally {
      setLoading(false)
    }
  }, [filter, onCountsChange])

  useEffect(() => {
    void load()
  }, [load, refreshSignal])

  const handleSaveDraft = async (item: DeliveryRecordItem) => {
    setBusyId(item.id)
    setNotice(null)
    try {
      await api.updateDelivery(item.id, {
        greeting_message: draftMsgs[item.id] ?? item.greeting_message,
        note: draftNotes[item.id] ?? item.note,
      })
      setNotice({ type: 'ok', text: `已保存「${item.company_name} · ${item.job_title}」的话术与备注` })
      await load()
    } catch (e) {
      setNotice({ type: 'err', text: e instanceof Error ? e.message : '保存草稿失败' })
    } finally {
      setBusyId(null)
    }
  }

  const handleStageChange = async (item: DeliveryRecordItem, nextStatus: DeliveryStatus) => {
    setBusyId(item.id)
    setNotice(null)
    try {
      await api.updateDelivery(item.id, {
        status: nextStatus,
        note: draftNotes[item.id] ?? item.note,
      })
      setNotice({
        type: 'ok',
        text: `已将「${item.company_name} · ${item.job_title}」状态更新为「${DELIVERY_STATUS_LABEL[nextStatus]}」`,
      })
      await load()
    } catch (e) {
      setNotice({ type: 'err', text: e instanceof Error ? e.message : '更新状态失败' })
    } finally {
      setBusyId(null)
    }
  }

  const handleConfirmSend = async (item: DeliveryRecordItem) => {
    setBusyId(item.id)
    setNotice(null)
    try {
      const res = await api.confirmSendDelivery(item.id, {
        greeting_message: draftMsgs[item.id] ?? item.greeting_message,
      })
      setConfirmingId(null)
      setNotice({ type: res.sent ? 'ok' : 'err', text: res.message })
      await load()
    } catch (e) {
      setConfirmingId(null)
      setNotice({ type: 'err', text: e instanceof Error ? e.message : '发送失败' })
    } finally {
      setBusyId(null)
    }
  }

  const handleOpenFolder = async (item: DeliveryRecordItem, fileType: 'pdf' | 'docx') => {
    try {
      const res = await api.openDeliveryFolder(item.id, fileType)
      if (!res.opened && res.message) {
        setNotice({ type: 'ok', text: res.message })
      }
    } catch (e) {
      setNotice({ type: 'err', text: e instanceof Error ? e.message : '打开简历文件夹失败' })
    }
  }

  const handleOpenBossPage = async (url: string) => {
    if (!url) return
    try {
      const res = await api.openBossUrl(url)
      if (!res.opened_in_cdp) {
        window.open(url, '_blank', 'noopener,noreferrer')
      }
      setNotice({ type: 'ok', text: res.message })
    } catch {
      window.open(url, '_blank', 'noopener,noreferrer')
    }
  }

  const handleDelete = async (item: DeliveryRecordItem) => {
    if (!window.confirm(`确定移除「${item.company_name} · ${item.job_title}」的投递记录吗？`)) return
    try {
      await api.deleteDelivery(item.id)
      await load()
    } catch (e) {
      setNotice({ type: 'err', text: e instanceof Error ? e.message : '删除失败' })
    }
  }

  const riskLocked = Boolean(data?.risk_lock?.risk_locked)

  return (
    <div className="space-y-4">
      {/* 顶部风控锁只读提示 */}
      {riskLocked && (
        <div
          className="rounded-lg border p-3.5 flex items-start gap-2.5 text-xs"
          style={{
            backgroundColor: 'var(--warn-soft)',
            borderColor: 'rgba(245, 158, 11, 0.45)',
            color: 'var(--warn)',
          }}
        >
          <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <div className="font-semibold">检测到 BOSS 环境风险锁未解除（已暂停自动打招呼）</div>
            <div style={{ color: 'var(--text-primary)' }}>
              你仍可随时点击「打开定制简历文件夹」与「打开已登录 BOSS 页面」手动沟通发附件；解锁命令：
              <code className="ml-1 font-mono-num">{data?.risk_lock?.unlock_command}</code>
            </div>
          </div>
        </div>
      )}

      {/* 状态汇总与筛选条 */}
      <div className="panel-card rounded-lg p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {FILTER_TABS.map((t) => {
            const count =
              t.key === 'all' ? data?.counts.total ?? 0 : data?.counts[t.key] ?? 0
            const active = filter === t.key
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setFilter(t.key)}
                className="px-3 py-1.5 rounded-md border text-xs font-medium cursor-pointer font-mono-num"
                style={{
                  backgroundColor: active ? 'var(--accent-soft)' : 'var(--bg-surface-elevated)',
                  borderColor: active ? 'var(--accent-border)' : 'var(--border-default)',
                  color: active ? 'var(--accent)' : 'var(--text-secondary)',
                }}
              >
                {t.label} ({count})
              </button>
            )
          })}
        </div>
        <button
          type="button"
          onClick={() => void load()}
          disabled={loading}
          className="px-3 py-1.5 rounded-md border text-xs inline-flex items-center gap-1.5 cursor-pointer self-start sm:self-auto"
          style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>刷新队列</span>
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

      {/* 投递记录卡片 */}
      {!data || data.items.length === 0 ? (
        <div
          className="panel-card rounded-lg p-10 text-center text-sm space-y-2"
          style={{ color: 'var(--text-muted)' }}
        >
          <Send className="w-7 h-7 mx-auto opacity-45" />
          <p>当前筛选下暂无投递记录。</p>
          <p className="text-xs">
            在「简历定向改写与版本库」中打开任意定制简历版本，点击「加入待确认投递队列」即可生成定制附件与打招呼话术。
          </p>
        </div>
      ) : (
        <div className="space-y-3.5">
          {data.items.map((item) => {
            const msgVal = draftMsgs[item.id] ?? item.greeting_message
            const noteVal = draftNotes[item.id] ?? item.note
            const isBusy = busyId === item.id
            const canSend = item.status === 'pending_confirm' || item.status === 'failed'
            return (
              <article key={item.id} className="panel-card rounded-lg p-5 space-y-3.5 text-xs">
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2.5">
                  <div className="space-y-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="text-base font-bold">{item.job_title}</h3>
                      <span
                        className="px-2 py-0.5 rounded border text-[11px] font-medium"
                        style={{
                          backgroundColor:
                            item.status === 'pending_confirm'
                              ? 'var(--warn-soft)'
                              : item.status === 'failed'
                                ? 'var(--danger-soft)'
                                : 'var(--accent-soft)',
                          borderColor:
                            item.status === 'pending_confirm'
                              ? 'rgba(245,158,11,0.4)'
                              : item.status === 'failed'
                                ? 'rgba(244,63,94,0.4)'
                                : 'var(--accent-border)',
                          color:
                            item.status === 'pending_confirm'
                              ? 'var(--warn)'
                              : item.status === 'failed'
                                ? 'var(--danger)'
                                : 'var(--accent)',
                        }}
                      >
                        {DELIVERY_STATUS_LABEL[item.status]}
                      </span>
                      {item.preserve_original_layout && (
                        <span
                          className="px-2 py-0.5 rounded border text-[11px]"
                          style={{
                            borderColor: 'var(--accent-border)',
                            color: 'var(--accent)',
                          }}
                        >
                          Word 原件原位保真
                        </span>
                      )}
                    </div>
                    <div style={{ color: 'var(--text-secondary)' }}>
                      {item.company_name || '未知公司'}
                      {item.salary_raw ? ` · ${item.salary_raw}` : ''}
                      {item.city ? ` · ${item.city}${item.district ? `·${item.district}` : ''}` : ''}
                    </div>
                    <div className="font-mono-num" style={{ color: 'var(--text-muted)' }}>
                      绑定版本：{item.resume_version_name || '未绑定'}
                      {item.sent_at ? ` ｜ 打招呼时间：${formatTime(item.sent_at)}` : ''}
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => void handleDelete(item)}
                    className="p-1.5 rounded cursor-pointer self-start"
                    style={{ color: 'var(--text-muted)' }}
                    aria-label="删除投递记录"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>

                {/* 失败原因提醒 */}
                {item.status === 'failed' && item.boss_greet_result?.error_message && (
                  <div
                    className="rounded border p-2.5 flex items-start gap-2"
                    style={{
                      backgroundColor: 'var(--danger-soft)',
                      borderColor: 'rgba(244,63,94,0.35)',
                      color: 'var(--danger)',
                    }}
                  >
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                    <div>
                      <div>上次发送失败：{item.boss_greet_result.error_message}</div>
                      {item.boss_greet_result.recovery_action && (
                        <div className="mt-0.5 opacity-85">
                          建议：{item.boss_greet_result.recovery_action}
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {/* 定制打招呼话术审阅框 */}
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span style={{ color: 'var(--text-secondary)' }}>
                      定制打招呼话术（发送前请人工审阅确认）
                    </span>
                    <span className="font-mono-num" style={{ color: 'var(--text-muted)' }}>
                      {msgVal.length} 字
                    </span>
                  </div>
                  <textarea
                    rows={3}
                    value={msgVal}
                    onChange={(e) =>
                      setDraftMsgs((prev) => ({ ...prev, [item.id]: e.target.value }))
                    }
                    className="input-field w-full rounded-md px-3 py-2 text-sm"
                  />
                </div>

                {/* 跟进备注 */}
                <div className="flex flex-col sm:flex-row gap-2">
                  <input
                    type="text"
                    value={noteVal}
                    onChange={(e) =>
                      setDraftNotes((prev) => ({ ...prev, [item.id]: e.target.value }))
                    }
                    placeholder="跟进备注（如：HR 已要简历 / 约周三二面）..."
                    className="input-field flex-1 rounded-md px-3 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => void handleSaveDraft(item)}
                    className="px-3 py-1.5 rounded-md border cursor-pointer disabled:opacity-60"
                    style={{
                      borderColor: 'var(--border-default)',
                      color: 'var(--text-secondary)',
                    }}
                  >
                    保存话术与备注
                  </button>
                </div>

                {/* 附件与 BOSS 协同操作栏 */}
                <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t" style={{ borderColor: 'var(--border-default)' }}>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => void handleOpenFolder(item, 'pdf')}
                      className="px-3 py-1.5 rounded-md border inline-flex items-center gap-1.5 cursor-pointer"
                      style={{
                        borderColor: 'var(--accent-border)',
                        backgroundColor: 'var(--accent-soft)',
                        color: 'var(--accent)',
                      }}
                    >
                      <FolderOpen className="w-3.5 h-3.5" />
                      <span>打开定制简历文件夹（便于发附件）</span>
                    </button>
                    {item.resume_version_id && (
                      <>
                        <a
                          href={api.getResumeVersionExportUrl(item.resume_version_id, 'pdf', false)}
                          target={IS_STATIC_DEMO ? '_blank' : undefined}
                          rel={IS_STATIC_DEMO ? 'noreferrer' : undefined}
                          className="px-2.5 py-1.5 rounded-md border inline-flex items-center gap-1"
                          style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
                        >
                          <Download className="w-3.5 h-3.5" />
                          <span>PDF</span>
                        </a>
                        <a
                          href={api.getResumeVersionExportUrl(item.resume_version_id, 'docx', false)}
                          download={IS_STATIC_DEMO ? 'tailored_resume_demo.doc' : undefined}
                          className="px-2.5 py-1.5 rounded-md border inline-flex items-center gap-1"
                          style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
                        >
                          <Download className="w-3.5 h-3.5" />
                          <span>Word</span>
                        </a>
                      </>
                    )}
                    {item.source_url && (
                      <button
                        type="button"
                        onClick={() => void handleOpenBossPage(item.source_url)}
                        className="px-2.5 py-1.5 rounded-md border inline-flex items-center gap-1 cursor-pointer"
                        style={{ borderColor: 'var(--border-default)', color: 'var(--info)' }}
                      >
                        <span>打开 BOSS 职位页</span>
                        <ExternalLink className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>

                  {/* 人工确认投递或推进阶段 */}
                  <div className="flex flex-wrap items-center gap-2">
                    {canSend ? (
                      confirmingId === item.id ? (
                        <div className="flex items-center gap-2">
                          <span style={{ color: 'var(--warn)' }}>确认向该 HR 发送上述打招呼？</span>
                          <button
                            type="button"
                            disabled={isBusy || riskLocked}
                            onClick={() => void handleConfirmSend(item)}
                            className="px-3 py-1.5 rounded-md font-semibold cursor-pointer disabled:opacity-50"
                            style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                          >
                            {isBusy ? '发送中...' : '确认发送'}
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmingId(null)}
                            className="px-2.5 py-1.5 rounded-md border cursor-pointer"
                            style={{ borderColor: 'var(--border-default)' }}
                          >
                            取消
                          </button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          disabled={isBusy || riskLocked || !item.has_boss_ids}
                          title={
                            riskLocked
                              ? '环境风险锁未解除'
                              : !item.has_boss_ids
                                ? '该岗位为手工粘贴收录，缺少 BOSS ID，请点击「打开 BOSS 职位页」手动沟通'
                                : '人工审阅后点击二次确认再发送'
                          }
                          onClick={() => setConfirmingId(item.id)}
                          className="px-3.5 py-1.5 rounded-md font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                          style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
                        >
                          <Send className="w-3.5 h-3.5" />
                          <span>确认投递（发 BOSS 打招呼）</span>
                        </button>
                      )
                    ) : (
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="inline-flex items-center gap-1 mr-1" style={{ color: 'var(--accent)' }}>
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          <span>推进阶段：</span>
                        </span>
                        {(['chatting', 'resume_sent', 'interview', 'offer', 'closed'] as DeliveryStatus[]).map(
                          (st) => (
                            <button
                              key={st}
                              type="button"
                              disabled={isBusy || item.status === st}
                              onClick={() => void handleStageChange(item, st)}
                              className="px-2 py-1 rounded border text-[11px] cursor-pointer disabled:opacity-45"
                              style={{
                                borderColor:
                                  item.status === st ? 'var(--accent-border)' : 'var(--border-default)',
                                color:
                                  item.status === st ? 'var(--accent)' : 'var(--text-secondary)',
                              }}
                            >
                              {DELIVERY_STATUS_LABEL[st]}
                            </button>
                          )
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}
