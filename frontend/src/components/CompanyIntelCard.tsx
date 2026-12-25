import { useState } from 'react'
import {
  AlertTriangle,
  Building2,
  Check,
  Copy,
  ExternalLink,
  MessageSquareText,
  Search,
  Sparkles,
} from 'lucide-react'
import { api, type CompanyIntelData } from '../api/client'

interface CompanyIntelCardProps {
  intel: CompanyIntelData
  onUpdated: (next: CompanyIntelData) => void
}

export function CompanyIntelCard({ intel, onUpdated }: CompanyIntelCardProps) {
  const [busy, setBusy] = useState(false)
  const [prompt, setPrompt] = useState<string | null>(intel.agent_prompt ?? null)
  const [copiedKey, setCopiedKey] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const handleRequest = async () => {
    setBusy(true)
    setErr(null)
    try {
      const res = await api.requestCompanyIntel(intel.company_id)
      onUpdated(res)
      setPrompt(res.agent_prompt ?? null)
    } catch (e) {
      setErr(e instanceof Error ? e.message : '申请公司背调失败')
    } finally {
      setBusy(false)
    }
  }

  const copyText = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedKey(key)
      window.setTimeout(() => setCopiedKey(null), 2000)
    } catch {
      // ignore
    }
  }

  const light = intel.verdict_light ?? 'yellow'
  const lightCfg =
    intel.status !== 'completed'
      ? {
          label: intel.status === 'pending' ? '背调排队中' : '尚未深度背调',
          color: 'var(--text-muted)',
          bg: 'transparent',
          border: 'var(--border-default)',
        }
      : light === 'green'
        ? {
            label: '绿灯 · 值得优先沟通',
            color: 'var(--accent)',
            bg: 'var(--accent-soft)',
            border: 'var(--accent-border)',
          }
        : light === 'red'
          ? {
              label: '红灯 · 谨慎/避坑预警',
              color: 'var(--danger)',
              bg: 'var(--danger-soft)',
              border: 'rgba(244,63,94,0.35)',
            }
          : {
              label: '黄灯 · 有明确亮点但须核实',
              color: 'var(--warn)',
              bg: 'var(--warn-soft)',
              border: 'rgba(245,158,11,0.35)',
            }

  return (
    <div className="panel-subtle rounded-lg p-4 space-y-3.5 text-xs">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <Building2 className="w-4 h-4" style={{ color: 'var(--info)' }} />
          <span className="text-sm font-semibold">公司背景与真实情况（{intel.company_name}）</span>
        </div>
        <span
          className="px-2.5 py-0.5 rounded border font-medium"
          style={{
            backgroundColor: lightCfg.bg,
            borderColor: lightCfg.border,
            color: lightCfg.color,
          }}
        >
          {lightCfg.label}
        </span>
      </div>

      {err && <div style={{ color: 'var(--danger)' }}>{err}</div>}

      {intel.overall_assessment && (
        <div
          className="p-3 rounded border leading-relaxed"
          style={{
            backgroundColor: lightCfg.bg,
            borderColor: lightCfg.border,
            color: 'var(--text-primary)',
          }}
        >
          <strong>综合判断：</strong>
          {intel.overall_assessment}
        </div>
      )}

      {/* 主营业务与盈利模式 + 办公环境与团队氛围 */}
      {(intel.business_model || intel.work_environment) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {intel.business_model && (
            <div
              className="p-3 rounded border space-y-1"
              style={{
                backgroundColor: 'var(--bg-canvas)',
                borderColor: 'var(--border-default)',
              }}
            >
              <div className="font-semibold flex items-center gap-1" style={{ color: 'var(--info)' }}>
                <Sparkles className="w-3.5 h-3.5" />
                <span>主营业务与盈利模式</span>
              </div>
              <p className="leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                {intel.business_model}
              </p>
            </div>
          )}
          {intel.work_environment && (
            <div
              className="p-3 rounded border space-y-1"
              style={{
                backgroundColor: 'var(--bg-canvas)',
                borderColor: 'var(--border-default)',
              }}
            >
              <div className="font-semibold flex items-center gap-1" style={{ color: 'var(--accent)' }}>
                <Building2 className="w-3.5 h-3.5" />
                <span>办公环境与团队氛围</span>
              </div>
              <p className="leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                {intel.work_environment}
              </p>
            </div>
          )}
        </div>
      )}

      {/* 层级 1：BOSS 官方公开页信息 */}
      {intel.official_facts.length > 0 && (
        <div className="space-y-1">
          <div className="font-semibold" style={{ color: 'var(--text-secondary)' }}>
            1. BOSS 官方公开信息 <span className="font-mono-num opacity-70">[official_boss]</span>
          </div>
          <ul className="list-disc list-inside space-y-0.5" style={{ color: 'var(--text-secondary)' }}>
            {intel.official_facts.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        </div>
      )}

      {/* 层级 2：带出处链接的公开检索事实 */}
      {intel.public_findings.length > 0 && (
        <div className="space-y-1">
          <div className="font-semibold" style={{ color: 'var(--info)' }}>
            2. 公开网络检索事实 <span className="font-mono-num opacity-70">[public_web]</span>
          </div>
          <ul className="space-y-1.5">
            {intel.public_findings.map((item, idx) => (
              <li key={idx} className="leading-relaxed">
                <span>{item.fact}</span>
                <span className="ml-1.5" style={{ color: 'var(--text-muted)' }}>
                  — {item.source_name}
                </span>
                {item.source_url && (
                  <a
                    href={item.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="ml-1 inline-flex items-center gap-0.5"
                    style={{ color: 'var(--info)' }}
                  >
                    <span>出处</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* 全网员工评价与口碑（标注是否证实） */}
      {intel.reputation_signals.length > 0 && (
        <div className="space-y-1.5">
          <div className="font-semibold" style={{ color: 'var(--warn)' }}>
            3. 全网员工评价 / 求职者真实吐槽（仅供参考）
          </div>
          <ul className="space-y-1.5">
            {intel.reputation_signals.map((sig, idx) => (
              <li
                key={idx}
                className="p-2.5 rounded border leading-relaxed"
                style={{
                  backgroundColor: 'var(--bg-canvas)',
                  borderColor: 'var(--border-default)',
                }}
              >
                <span>{sig.summary}</span>
                <span
                  className="ml-1.5 px-1.5 py-0.5 rounded border text-[10px]"
                  style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
                >
                  {sig.verified ? '已核实' : '未经证实'}
                </span>
                {sig.source_url && (
                  <a
                    href={sig.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="ml-1 inline-flex items-center gap-0.5"
                    style={{ color: 'var(--info)' }}
                  >
                    <span>{sig.source_name}</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* 风险提示与未查到核实项 */}
      {(intel.risk_alerts.length > 0 || intel.unknown_items.length > 0) && (
        <div
          className="p-3 rounded border space-y-1"
          style={{
            backgroundColor: 'var(--warn-soft)',
            borderColor: 'rgba(245,158,11,0.28)',
            color: 'var(--warn)',
          }}
        >
          <div className="flex items-center gap-1 font-semibold">
            <AlertTriangle className="w-3.5 h-3.5" />
            <span>风险提示 / 公开网络未查到（须面试核实）</span>
          </div>
          {intel.risk_alerts.map((r) => (
            <div key={r}>• 风险：{r}</div>
          ))}
          {intel.unknown_items.length > 0 && (
            <div>• 未查到：{intel.unknown_items.join('、')}</div>
          )}
        </div>
      )}

      {/* 聊 HR 破冰核实话术（一键复制） */}
      {(intel.icebreaker_scripts?.length ?? 0) > 0 && (
        <div className="space-y-1.5">
          <div className="font-semibold flex items-center gap-1" style={{ color: 'var(--accent)' }}>
            <MessageSquareText className="w-3.5 h-3.5" />
            <span>聊 HR 必问破冰核实话术</span>
          </div>
          <div className="space-y-1.5">
            {intel.icebreaker_scripts!.map((line, idx) => (
              <div
                key={idx}
                className="p-2.5 rounded border flex items-start justify-between gap-2"
                style={{
                  backgroundColor: 'var(--bg-canvas)',
                  borderColor: 'var(--border-default)',
                }}
              >
                <span className="leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                  {line}
                </span>
                <button
                  type="button"
                  onClick={() => void copyText(`ice-${idx}`, line)}
                  className="shrink-0 px-2 py-1 rounded border inline-flex items-center gap-1 cursor-pointer"
                  style={{ borderColor: 'var(--border-default)', color: 'var(--text-primary)' }}
                >
                  {copiedKey === `ice-${idx}` ? (
                    <Check className="w-3 h-3" />
                  ) : (
                    <Copy className="w-3 h-3" />
                  )}
                  <span>{copiedKey === `ice-${idx}` ? '已复制' : '复制'}</span>
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="flex items-center gap-2 flex-wrap pt-1">
        <button
          type="button"
          disabled={busy}
          onClick={() => void handleRequest()}
          className="px-3 py-1.5 rounded border inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
          style={{
            backgroundColor: 'var(--info-soft)',
            borderColor: 'var(--border-default)',
            color: 'var(--info)',
          }}
        >
          <Search className="w-3.5 h-3.5" />
          <span>
            {busy
              ? '提交中...'
              : intel.status === 'completed'
                ? '申请重新深度背调'
                : '加入重点公司背调队列'}
          </span>
        </button>
      </div>

      {prompt && (
        <div
          className="p-3 rounded border space-y-2"
          style={{
            backgroundColor: 'var(--bg-canvas)',
            borderColor: 'var(--border-default)',
          }}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="font-semibold" style={{ color: 'var(--accent)' }}>
              已生成 Agent 公司背调指令（发给 Antigravity 即可联网调研回写）
            </span>
            <button
              type="button"
              onClick={() => void copyText('prompt', prompt)}
              className="px-2 py-1 rounded border inline-flex items-center gap-1 cursor-pointer"
              style={{ borderColor: 'var(--border-default)', color: 'var(--text-primary)' }}
            >
              {copiedKey === 'prompt' ? <Check className="w-3 h-3" /> : <Copy className="w-3 h-3" />}
              <span>{copiedKey === 'prompt' ? '已复制' : '复制'}</span>
            </button>
          </div>
          <pre
            className="whitespace-pre-wrap break-words font-mono-num text-[11px] leading-relaxed"
            style={{ color: 'var(--text-secondary)' }}
          >
            {prompt}
          </pre>
        </div>
      )}
    </div>
  )
}
