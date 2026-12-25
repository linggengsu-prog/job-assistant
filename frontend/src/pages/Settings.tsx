import { useCallback, useEffect, useState } from 'react'
import { Check, KeyRound, Shield, Sliders, Trash2, User } from 'lucide-react'
import { api, type ProfileData, type SettingsData } from '../api/client'

interface SettingsProps {
  onSettingsChanged: () => void
}

export function Settings({ onSettingsChanged }: SettingsProps) {
  const [profile, setProfile] = useState<ProfileData | null>(null)
  const [directionsInput, setDirectionsInput] = useState('')
  const [strengthsInput, setStrengthsInput] = useState('')

  const [settings, setSettings] = useState<SettingsData | null>(null)
  const [apiKeyInput, setApiKeyInput] = useState('')
  const [clearApiKey, setClearApiKey] = useState(false)

  const [loading, setLoading] = useState(true)
  const [savingProfile, setSavingProfile] = useState(false)
  const [savingSettings, setSavingSettings] = useState(false)
  const [toast, setToast] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const showToast = (type: 'ok' | 'err', text: string) => {
    setToast({ type, text })
    window.setTimeout(() => setToast(null), 4000)
  }

  const loadAll = useCallback(async () => {
    setLoading(true)
    try {
      const [p, s] = await Promise.all([api.getProfile(), api.getSettings()])
      setProfile(p)
      setDirectionsInput(p.target_directions.join('、'))
      setStrengthsInput(p.strengths.join('、'))
      setSettings(s)
    } catch (e) {
      showToast('err', e instanceof Error ? e.message : '加载配置失败')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadAll()
  }, [loadAll])

  const splitTags = (raw: string) =>
    raw
      .split(/[、,，\n]/)
      .map((s) => s.trim())
      .filter(Boolean)

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!profile) return
    setSavingProfile(true)
    try {
      const updated = await api.updateProfile({
        education: profile.education,
        target_city: profile.target_city,
        current_role: profile.current_role,
        current_industry: profile.current_industry,
        salary_min: Number(profile.salary_min),
        salary_max: Number(profile.salary_max),
        target_directions: splitTags(directionsInput),
        strengths: splitTags(strengthsInput),
        preferences: profile.preferences,
      })
      setProfile(updated)
      showToast('ok', `求职档案已保存（版本更新至 v${updated.profile_version}）`)
    } catch (err) {
      showToast('err', err instanceof Error ? err.message : '保存档案失败')
    } finally {
      setSavingProfile(false)
    }
  }

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!settings) return
    setSavingSettings(true)
    try {
      const updated = await api.updateSettings({
        ai_mode: settings.ai_mode,
        api_base_url: settings.api_base_url,
        api_key: apiKeyInput.trim() || undefined,
        clear_api_key: clearApiKey,
        fast_model: settings.fast_model,
        strong_model: settings.strong_model,
        pii_redaction_enabled: settings.pii_redaction_enabled,
        crawl_max_per_run: Number(settings.crawl_max_per_run),
        crawl_delay_min_sec: Number(settings.crawl_delay_min_sec),
        crawl_delay_max_sec: Number(settings.crawl_delay_max_sec),
        prefer_cdp_browser: Boolean(settings.prefer_cdp_browser),
        cdp_url: settings.cdp_url.trim() || 'http://127.0.0.1:9222',
      })
      setSettings(updated)
      setApiKeyInput('')
      setClearApiKey(false)
      onSettingsChanged()
      showToast('ok', '系统设置与引擎配置已保存')
    } catch (err) {
      showToast('err', err instanceof Error ? err.message : '保存设置失败')
    } finally {
      setSavingSettings(false)
    }
  }

  if (loading || !profile || !settings) {
    return (
      <div className="panel-card rounded-lg p-10 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
        正在读取本地配置...
      </div>
    )
  }

  return (
    <div className="space-y-6 animate-rise">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">系统设置</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          管理个人求职档案、双引擎 AI 配置接口（预留可选外接 API）及 BOSS 防风控参数
        </p>
      </div>

      {toast && (
        <div
          className="p-3.5 rounded-lg border text-sm flex items-center gap-2"
          style={{
            backgroundColor:
              toast.type === 'ok' ? 'var(--accent-soft)' : 'var(--danger-soft)',
            borderColor:
              toast.type === 'ok' ? 'var(--accent-border)' : 'rgba(244,63,94,0.35)',
            color: toast.type === 'ok' ? 'var(--accent)' : 'var(--danger)',
          }}
        >
          <Check className="w-4 h-4 shrink-0" />
          <span>{toast.text}</span>
        </div>
      )}

      {/* 1. 个人求职档案 */}
      <form onSubmit={handleSaveProfile} className="panel-card rounded-lg p-5 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <User className="w-4 h-4" style={{ color: 'var(--accent)' }} />
            <h2 className="text-base font-semibold">个人求职档案</h2>
          </div>
          <span
            className="text-xs font-mono-num px-2 py-0.5 rounded border"
            style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
          >
            profile_version: v{profile.profile_version}
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
          <label className="space-y-1.5">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              学历 / 专业
            </span>
            <input
              type="text"
              value={profile.education}
              onChange={(e) => setProfile({ ...profile, education: e.target.value })}
              className="input-field w-full rounded-md px-3 py-2"
            />
          </label>
          <label className="space-y-1.5">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              目标工作城市
            </span>
            <input
              type="text"
              value={profile.target_city}
              onChange={(e) => setProfile({ ...profile, target_city: e.target.value })}
              className="input-field w-full rounded-md px-3 py-2"
            />
          </label>
          <label className="space-y-1.5">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              当前职业背景
            </span>
            <input
              type="text"
              value={profile.current_role}
              onChange={(e) => setProfile({ ...profile, current_role: e.target.value })}
              className="input-field w-full rounded-md px-3 py-2"
            />
          </label>
          <label className="space-y-1.5">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              当前行业
            </span>
            <input
              type="text"
              value={profile.current_industry}
              onChange={(e) =>
                setProfile({ ...profile, current_industry: e.target.value })
              }
              className="input-field w-full rounded-md px-3 py-2"
            />
          </label>
          <label className="space-y-1.5">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              期望最低月薪（元）
            </span>
            <input
              type="number"
              min={0}
              value={profile.salary_min}
              onChange={(e) =>
                setProfile({ ...profile, salary_min: Number(e.target.value) })
              }
              className="input-field w-full rounded-md px-3 py-2 tabular"
            />
          </label>
          <label className="space-y-1.5">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              期望最高月薪（元）
            </span>
            <input
              type="number"
              min={0}
              value={profile.salary_max}
              onChange={(e) =>
                setProfile({ ...profile, salary_max: Number(e.target.value) })
              }
              className="input-field w-full rounded-md px-3 py-2 tabular"
            />
          </label>
          <label className="space-y-1.5 md:col-span-2">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              目标方向（用顿号或逗号分隔）
            </span>
            <input
              type="text"
              value={directionsInput}
              onChange={(e) => setDirectionsInput(e.target.value)}
              className="input-field w-full rounded-md px-3 py-2"
            />
          </label>
          <label className="space-y-1.5 md:col-span-2">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              个人优势方向（用顿号或逗号分隔）
            </span>
            <input
              type="text"
              value={strengthsInput}
              onChange={(e) => setStrengthsInput(e.target.value)}
              className="input-field w-full rounded-md px-3 py-2"
            />
          </label>
          <label className="space-y-1.5 md:col-span-2">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              求职偏好与硬性约束
            </span>
            <textarea
              rows={3}
              value={profile.preferences}
              onChange={(e) => setProfile({ ...profile, preferences: e.target.value })}
              className="input-field w-full rounded-md px-3 py-2"
            />
          </label>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={savingProfile}
            className="min-h-[40px] px-5 rounded-md text-sm font-medium cursor-pointer disabled:opacity-60"
            style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
          >
            {savingProfile ? '保存中...' : '保存求职档案'}
          </button>
        </div>
      </form>

      {/* 2. 双引擎 AI 与风控参数 */}
      <form onSubmit={handleSaveSettings} className="panel-card rounded-lg p-5 space-y-5">
        <div className="flex items-center gap-2">
          <KeyRound className="w-4 h-4" style={{ color: 'var(--accent)' }} />
          <h2 className="text-base font-semibold">双引擎 AI 配置接口（可选外接）</h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {[
            {
              value: 'agent' as const,
              title: 'Agent 协同模式（默认）',
              desc: '零外部 API 费用，由 Antigravity Agent 驱动搜索、分析与写入。',
            },
            {
              value: 'openai_compatible' as const,
              title: 'OpenAI 兼容 API（可选）',
              desc: '支持 DeepSeek / 通义 / 中转接口，预留网页内独立调用。',
            },
            {
              value: 'ollama' as const,
              title: '本地 Ollama（可选）',
              desc: '完全离线推理，填本机 http://localhost:11434/v1。',
            },
          ].map((opt) => {
            const active = settings.ai_mode === opt.value
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => setSettings({ ...settings, ai_mode: opt.value })}
                className="p-3.5 rounded-lg border text-left cursor-pointer transition-colors"
                style={{
                  backgroundColor: active
                    ? 'var(--accent-soft)'
                    : 'var(--bg-surface-elevated)',
                  borderColor: active ? 'var(--accent-border)' : 'var(--border-default)',
                }}
              >
                <div className="text-sm font-semibold">{opt.title}</div>
                <p className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
                  {opt.desc}
                </p>
              </button>
            )
          })}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
          <label className="space-y-1.5 md:col-span-2">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              API Base URL（Agent 模式下可留空）
            </span>
            <input
              type="text"
              value={settings.api_base_url}
              onChange={(e) => setSettings({ ...settings, api_base_url: e.target.value })}
              placeholder="例如 https://api.deepseek.com/v1 或 http://localhost:11434/v1"
              className="input-field w-full rounded-md px-3 py-2 font-mono-num"
            />
          </label>

          <div className="space-y-1.5 md:col-span-2">
            <div className="flex items-center justify-between text-xs">
              <span style={{ color: 'var(--text-secondary)' }}>
                API Key（仅存本地数据库，接口回读绝不返回明文）
              </span>
              {settings.has_api_key && !clearApiKey && (
                <button
                  type="button"
                  onClick={() => setClearApiKey(true)}
                  className="inline-flex items-center gap-1 cursor-pointer"
                  style={{ color: 'var(--danger)' }}
                >
                  <Trash2 className="w-3 h-3" />
                  <span>清除已存密钥（{settings.api_key_masked}）</span>
                </button>
              )}
              {clearApiKey && (
                <span style={{ color: 'var(--warn)' }}>保存后将清除已存密钥</span>
              )}
            </div>
            <input
              type="password"
              value={apiKeyInput}
              onChange={(e) => {
                setApiKeyInput(e.target.value)
                setClearApiKey(false)
              }}
              placeholder={
                settings.has_api_key
                  ? `已安全保存（${settings.api_key_masked}），留空保持不变`
                  : '选填：粘贴你的 API Key'
              }
              className="input-field w-full rounded-md px-3 py-2 font-mono-num"
              autoComplete="off"
            />
          </div>

          <label className="space-y-1.5">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              轻量模型（初筛 / 摘要）
            </span>
            <input
              type="text"
              value={settings.fast_model}
              onChange={(e) => setSettings({ ...settings, fast_model: e.target.value })}
              placeholder="例如 deepseek-chat / qwen2.5:7b"
              className="input-field w-full rounded-md px-3 py-2 font-mono-num"
            />
          </label>

          <label className="space-y-1.5">
            <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              强推理模型（深度匹配 / V2 改简历）
            </span>
            <input
              type="text"
              value={settings.strong_model}
              onChange={(e) => setSettings({ ...settings, strong_model: e.target.value })}
              placeholder="例如 deepseek-reasoner / gpt-4.1"
              className="input-field w-full rounded-md px-3 py-2 font-mono-num"
            />
          </label>
        </div>

        <label
          className="flex items-center gap-2.5 text-sm p-3 rounded-md border cursor-pointer"
          style={{
            backgroundColor: 'var(--bg-surface-elevated)',
            borderColor: 'var(--border-default)',
          }}
        >
          <input
            type="checkbox"
            checked={settings.pii_redaction_enabled}
            onChange={(e) =>
              setSettings({ ...settings, pii_redaction_enabled: e.target.checked })
            }
            className="accent-emerald-500"
          />
          <Shield className="w-4 h-4 shrink-0" style={{ color: 'var(--accent)' }} />
          <span>开启 PII 敏感信息脱敏（外发云端模型前自动隐藏姓名、手机号与微信号）</span>
        </label>

        {/* 风控参数 */}
        <div className="pt-4 border-t space-y-3" style={{ borderColor: 'var(--border-default)' }}>
          <div className="flex items-center gap-2">
            <Sliders className="w-4 h-4" style={{ color: 'var(--warn)' }} />
            <h3 className="text-sm font-semibold">BOSS 抓取频控与防风控保护</h3>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
            <label className="space-y-1.5">
              <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                单次最大抓取条数（1–100）
              </span>
              <input
                type="number"
                min={1}
                max={100}
                value={settings.crawl_max_per_run}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    crawl_max_per_run: Number(e.target.value),
                  })
                }
                className="input-field w-full rounded-md px-3 py-2 tabular"
              />
            </label>
            <label className="space-y-1.5">
              <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                最小请求间隔（秒）
              </span>
              <input
                type="number"
                min={1}
                max={120}
                value={settings.crawl_delay_min_sec}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    crawl_delay_min_sec: Number(e.target.value),
                  })
                }
                className="input-field w-full rounded-md px-3 py-2 tabular"
              />
            </label>
            <label className="space-y-1.5">
              <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                最大请求间隔（秒）
              </span>
              <input
                type="number"
                min={1}
                max={120}
                value={settings.crawl_delay_max_sec}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    crawl_delay_max_sec: Number(e.target.value),
                  })
                }
                className="input-field w-full rounded-md px-3 py-2 tabular"
              />
            </label>
          </div>

          <div className="pt-2 space-y-3">
            <label
              className="flex items-center gap-2.5 text-sm p-3 rounded-md border cursor-pointer"
              style={{
                backgroundColor: 'var(--bg-surface-elevated)',
                borderColor: 'var(--border-default)',
              }}
            >
              <input
                type="checkbox"
                checked={Boolean(settings.prefer_cdp_browser)}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    prefer_cdp_browser: e.target.checked,
                  })
                }
                className="accent-emerald-500"
              />
              <span>
                优先复用本机已登录 Chrome 浏览器（CDP 通道，大幅降低 code 37 风控）
              </span>
            </label>

            <label className="space-y-1.5 block max-w-md text-sm">
              <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                CDP 地址（默认 http://127.0.0.1:9222）
              </span>
              <input
                type="text"
                value={settings.cdp_url || 'http://127.0.0.1:9222'}
                onChange={(e) =>
                  setSettings({ ...settings, cdp_url: e.target.value })
                }
                placeholder="http://127.0.0.1:9222"
                className="input-field w-full rounded-md px-3 py-2 font-mono-num"
              />
            </label>
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={savingSettings}
            className="min-h-[40px] px-5 rounded-md text-sm font-medium cursor-pointer disabled:opacity-60"
            style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
          >
            {savingSettings ? '保存中...' : '保存引擎与风控设置'}
          </button>
        </div>
      </form>
    </div>
  )
}
