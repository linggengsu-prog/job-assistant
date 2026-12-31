import { useState, type ReactNode } from 'react'
import {
  Activity,
  Briefcase,
  Cpu,
  Database,
  FileText,
  Menu,
  Moon,
  Search,
  Settings,
  Sun,
  X,
} from 'lucide-react'
import { aiModeLabel, type BossStatusData, type HealthData, type PersonaItem } from '../api/client'

export type NavKey = 'dashboard' | 'search' | 'resumes' | 'analysis' | 'data' | 'settings'

interface LayoutProps {
  activePage: NavKey
  onNavigate: (page: NavKey) => void
  health: HealthData | null
  healthLoading: boolean
  healthError: string | null
  bossStatus: BossStatusData | null
  personas: PersonaItem[]
  switchingPersona: boolean
  onSwitchPersona: (personaId: number) => void
  theme: 'dark' | 'light'
  onToggleTheme: () => void
  children: ReactNode
}

const NAV_ITEMS: Array<{ key: NavKey; label: string; hint: string; icon: typeof Activity }> = [
  { key: 'dashboard', label: '协同中心', hint: '总览与任务', icon: Activity },
  { key: 'search', label: '岗位搜索', hint: '筛选与队列', icon: Search },
  { key: 'resumes', label: '简历中心', hint: '定向改写与导出', icon: FileText },
  { key: 'analysis', label: '画像与分析', hint: '优势画像 / 背调', icon: Cpu },
  { key: 'data', label: '数据中心', hint: '导出与备份', icon: Database },
  { key: 'settings', label: '系统设置', hint: '档案与引擎', icon: Settings },
]

export function Layout({
  activePage,
  onNavigate,
  health,
  healthLoading,
  healthError,
  bossStatus,
  personas,
  switchingPersona,
  onSwitchPersona,
  theme,
  onToggleTheme,
  children,
}: LayoutProps) {
  const activePersona = personas.find((p) => p.is_active) ?? personas[0] ?? null
  const [mobileOpen, setMobileOpen] = useState(false)
  const [demoBannerClosed, setDemoBannerClosed] = useState(false)
  const isDemoMode = Boolean(health?.demo_mode)

  const handleNav = (key: NavKey) => {
    onNavigate(key)
    setMobileOpen(false)
  }

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      {/* 移动端遮罩 */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/50 lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* 左侧导航（V1.0 严格收口：仅 5 个真实可用模块） */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 shrink-0 border-r flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
        style={{
          backgroundColor: 'var(--bg-surface)',
          borderColor: 'var(--border-default)',
        }}
      >
        <div
          className="h-16 px-5 flex items-center justify-between border-b"
          style={{ borderColor: 'var(--border-default)' }}
        >
          <div className="flex items-center gap-2.5">
            <div
              className="w-8 h-8 rounded-md flex items-center justify-center border"
              style={{
                backgroundColor: 'var(--accent-soft)',
                borderColor: 'var(--accent-border)',
                color: 'var(--accent)',
              }}
            >
              <Briefcase className="w-4 h-4" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-wider">JOB ASSISTANT</div>
              <div
                className="text-[11px] font-mono-num"
                style={{ color: 'var(--text-muted)' }}
              >
                {isDemoMode ? 'V2.3 ONLINE DEMO' : 'V2.0 LOCAL WORKBENCH'}
              </div>
            </div>
          </div>
          <button
            type="button"
            className="lg:hidden p-1.5 rounded-md cursor-pointer"
            style={{ color: 'var(--text-secondary)' }}
            onClick={() => setMobileOpen(false)}
            aria-label="关闭导航"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1" aria-label="主导航">
          {NAV_ITEMS.map(({ key, label, hint, icon: Icon }) => {
            const active = activePage === key
            return (
              <button
                key={key}
                type="button"
                onClick={() => handleNav(key)}
                aria-current={active ? 'page' : undefined}
                className="w-full min-h-[44px] px-3.5 py-2.5 rounded-md flex items-center gap-3 text-left transition-colors cursor-pointer"
                style={{
                  backgroundColor: active ? 'var(--accent-soft)' : 'transparent',
                  borderLeft: active
                    ? '3px solid var(--accent)'
                    : '3px solid transparent',
                  color: active ? 'var(--text-primary)' : 'var(--text-secondary)',
                }}
              >
                <Icon
                  className="w-4 h-4 shrink-0"
                  style={{ color: active ? 'var(--accent)' : 'var(--text-muted)' }}
                />
                <div className="min-w-0">
                  <div className="text-sm font-medium leading-tight">{label}</div>
                  <div
                    className="text-[11px] leading-tight mt-0.5"
                    style={{ color: 'var(--text-muted)' }}
                  >
                    {hint}
                  </div>
                </div>
              </button>
            )
          })}
        </nav>

        <div
          className="p-4 border-t text-xs space-y-1.5"
          style={{
            borderColor: 'var(--border-default)',
            color: 'var(--text-muted)',
          }}
        >
          <div className="flex items-center justify-between">
            <span>{isDemoMode ? '运行模式' : '数据存储'}</span>
            <span className="font-mono-num uppercase">
              {isDemoMode
                ? '脱敏在线沙盒'
                : health
                  ? `SQLite ${health.sqlite_journal_mode}`
                  : '未连接'}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span>{isDemoMode ? '数据隔离' : '本地端口'}</span>
            <span className="font-mono-num">
              {isDemoMode ? '100% 虚构样本' : '5173 → 8000'}
            </span>
          </div>
        </div>
      </aside>

      {/* 右侧主体 */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* 顶部遥测状态栏 */}
        <header
          className="h-16 px-4 lg:px-6 border-b flex items-center justify-between gap-3 sticky top-0 z-20 backdrop-blur"
          style={{
            backgroundColor:
              theme === 'dark' ? 'rgba(11, 15, 20, 0.88)' : 'rgba(243, 246, 249, 0.88)',
            borderColor: 'var(--border-default)',
          }}
        >
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              className="lg:hidden min-h-[40px] min-w-[40px] flex items-center justify-center rounded-md border cursor-pointer"
              style={{
                borderColor: 'var(--border-default)',
                color: 'var(--text-primary)',
              }}
              onClick={() => setMobileOpen(true)}
              aria-label="打开导航"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-2 flex-wrap">
              {/* 后端健康状态（不与慢速 bossStatus 耦合，避免误闪离线） */}
              <span
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-xs border font-mono-num"
                style={{
                  backgroundColor: healthLoading
                    ? 'var(--bg-surface)'
                    : health
                      ? 'var(--accent-soft)'
                      : 'var(--danger-soft)',
                  borderColor: healthLoading
                    ? 'var(--border-default)'
                    : health
                      ? 'var(--accent-border)'
                      : 'rgba(244,63,94,0.35)',
                  color: healthLoading
                    ? 'var(--text-muted)'
                    : health
                      ? 'var(--accent)'
                      : 'var(--danger)',
                }}
                title={healthError ?? `版本 ${health?.version ?? ''}`}
              >
                <span
                  className="w-1.5 h-1.5 rounded-full"
                  style={{
                    backgroundColor: healthLoading
                      ? 'var(--text-muted)'
                      : health
                        ? 'var(--accent)'
                        : 'var(--danger)',
                  }}
                />
                {healthLoading ? '连接中...' : health ? 'API 在线' : 'API 离线'}
              </span>

              {/* BOSS 登录态 / 云端演示沙盒徽章 */}
              <span
                className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-xs border"
                style={{
                  backgroundColor: isDemoMode
                    ? 'var(--info-soft)'
                    : healthLoading || (health?.boss_cli_found && bossStatus === null)
                      ? 'var(--bg-surface)'
                      : health && !health.boss_cli_found
                        ? 'var(--danger-soft)'
                        : bossStatus?.connected
                          ? 'var(--accent-soft)'
                          : 'var(--warn-soft)',
                  borderColor: isDemoMode
                    ? 'var(--border-default)'
                    : healthLoading || (health?.boss_cli_found && bossStatus === null)
                      ? 'var(--border-default)'
                      : health && !health.boss_cli_found
                        ? 'rgba(244,63,94,0.35)'
                        : bossStatus?.connected
                          ? 'var(--accent-border)'
                          : 'rgba(245,158,11,0.35)',
                  color: isDemoMode
                    ? 'var(--info)'
                    : healthLoading || (health?.boss_cli_found && bossStatus === null)
                      ? 'var(--text-muted)'
                      : health && !health.boss_cli_found
                        ? 'var(--danger)'
                        : bossStatus?.connected
                          ? 'var(--accent)'
                          : 'var(--warn)',
                }}
                title={
                  isDemoMode
                    ? '在线脱敏演示沙盒（真实 BOSS 抓岗仅限本地桌面版）'
                    : bossStatus?.recovery_action ??
                      bossStatus?.message ??
                      (health?.boss_cli_found ? '正在检测 BOSS 登录态' : '未检测到 boss.exe')
                }
              >
                {isDemoMode
                  ? '在线 Demo 沙盒'
                  : `BOSS: ${
                      healthLoading || (health?.boss_cli_found && bossStatus === null)
                        ? '检测中'
                        : health && !health.boss_cli_found
                          ? 'CLI 未就绪'
                          : bossStatus?.connected
                            ? '已登录'
                            : '未登录'
                    }`}
              </span>

              {/* AI 引擎模式 */}
              <span
                className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-xs border"
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  borderColor: 'var(--border-default)',
                  color: 'var(--text-secondary)',
                }}
              >
                引擎：{aiModeLabel(health?.ai_mode)}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {personas.length > 0 && activePersona && (
              <div className="hidden lg:flex items-center gap-1.5 text-xs">
                <span style={{ color: 'var(--text-muted)' }}>当前画像：</span>
                <select
                  aria-label="切换当前工作空间画像"
                  disabled={switchingPersona}
                  value={activePersona.id}
                  onChange={(e) => onSwitchPersona(Number(e.target.value))}
                  className="input-field rounded-md px-2.5 py-1.5 text-xs font-medium max-w-[240px] cursor-pointer disabled:opacity-60"
                  style={{
                    borderColor: 'var(--accent-border)',
                    backgroundColor: 'var(--accent-soft)',
                    color: 'var(--text-primary)',
                  }}
                >
                  {personas.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}（{Math.round(p.salary_min / 1000)}–{Math.round(p.salary_max / 1000)}K）
                    </option>
                  ))}
                </select>
              </div>
            )}

            <button
              type="button"
              onClick={onToggleTheme}
              className="min-h-[38px] px-3 rounded-md border flex items-center gap-1.5 text-xs font-medium cursor-pointer transition-colors"
              style={{
                backgroundColor: 'var(--bg-surface)',
                borderColor: 'var(--border-default)',
                color: 'var(--text-secondary)',
              }}
              aria-label={theme === 'dark' ? '切换到浅色主题' : '切换到深色主题'}
            >
              {theme === 'dark' ? (
                <>
                  <Sun className="w-3.5 h-3.5" />
                  <span>浅色</span>
                </>
              ) : (
                <>
                  <Moon className="w-3.5 h-3.5" />
                  <span>深色</span>
                </>
              )}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">
          {isDemoMode && !demoBannerClosed && (
            <div
              className="mb-4 px-4 py-2.5 rounded-lg border flex items-start sm:items-center justify-between gap-3 text-xs"
              style={{
                backgroundColor: 'var(--info-soft)',
                borderColor: 'var(--border-default)',
                color: 'var(--text-primary)',
              }}
            >
              <div>
                <strong style={{ color: 'var(--info)' }}>作品集在线交互 Demo（全脱敏沙盒）</strong>
                <span className="ml-1.5" style={{ color: 'var(--text-secondary)' }}>
                  可自由切换顶栏画像、点击四象限气泡查看 4-Tab 情报档案、在线改简历重算 Diff、下载真实 Word/PDF 及体验模拟投递队列。真实 BOSS 抓岗与 WPS 原位导出演示需在本地桌面版运行。
                </span>
              </div>
              <button
                type="button"
                onClick={() => setDemoBannerClosed(true)}
                className="shrink-0 p-1 rounded cursor-pointer"
                style={{ color: 'var(--text-muted)' }}
                aria-label="关闭演示提示"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}
          {children}
        </main>
      </div>
    </div>
  )
}
