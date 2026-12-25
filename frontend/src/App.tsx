import { useCallback, useEffect, useState } from 'react'
import { api, type BossStatusData, type HealthData, type PersonaItem } from './api/client'
import { Layout, type NavKey } from './components/Layout'
import { AnalysisCenter } from './pages/AnalysisCenter'
import { Dashboard } from './pages/Dashboard'
import { DataCenter } from './pages/DataCenter'
import { JobSearch } from './pages/JobSearch'
import { ResumeCenter } from './pages/ResumeCenter'
import { Settings } from './pages/Settings'

export function App() {
  const [activePage, setActivePage] = useState<NavKey>('dashboard')
  const [presetKeywords, setPresetKeywords] = useState<string[] | null>(null)
  const [pendingOpenJobId, setPendingOpenJobId] = useState<number | null>(null)
  const [pendingTailorJobId, setPendingTailorJobId] = useState<number | null>(null)
  const [health, setHealth] = useState<HealthData | null>(null)
  const [healthLoading, setHealthLoading] = useState(true)
  const [healthError, setHealthError] = useState<string | null>(null)
  const [bossStatus, setBossStatus] = useState<BossStatusData | null>(null)
  const [personas, setPersonas] = useState<PersonaItem[]>([])
  const [switchingPersona, setSwitchingPersona] = useState(false)
  const [workspaceRev, setWorkspaceRev] = useState(0)
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    const saved = window.localStorage.getItem('job_assistant_theme')
    return saved === 'light' ? 'light' : 'dark'
  })

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    window.localStorage.setItem('job_assistant_theme', theme)
  }, [theme])

  const loadPersonas = useCallback(async () => {
    try {
      const list = await api.listPersonas()
      setPersonas(list)
    } catch {
      // ignore transient error
    }
  }, [])

  const handleWorkspaceChanged = useCallback(() => {
    void loadPersonas()
    setWorkspaceRev((r) => r + 1)
  }, [loadPersonas])

  const handleSwitchPersona = useCallback(async (personaId: number) => {
    setSwitchingPersona(true)
    try {
      await api.activatePersona(personaId)
      await loadPersonas()
      setWorkspaceRev((r) => r + 1)
    } finally {
      setSwitchingPersona(false)
    }
  }, [loadPersonas])

  const checkHealth = useCallback(async () => {
    try {
      const h = await api.health()
      setHealth(h)
      setHealthError(null)
    } catch (e) {
      setHealth(null)
      setHealthError(e instanceof Error ? e.message : '后端连接失败')
    } finally {
      setHealthLoading(false)
    }
  }, [])

  const checkBossStatus = useCallback(async () => {
    try {
      const b = await api.bossStatus(false)
      setBossStatus(b)
    } catch {
      // 保留已有状态，避免瞬时抖动误报离线
    }
  }, [])

  useEffect(() => {
    void checkHealth()
    void checkBossStatus()
    void loadPersonas()
    const timer = window.setInterval(() => void checkHealth(), 30000)
    return () => window.clearInterval(timer)
  }, [checkHealth, checkBossStatus, loadPersonas])

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      health={health}
      healthLoading={healthLoading}
      healthError={healthError}
      bossStatus={bossStatus}
      personas={personas}
      switchingPersona={switchingPersona}
      onSwitchPersona={(id) => void handleSwitchPersona(id)}
      theme={theme}
      onToggleTheme={() => setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'))}
    >
      {activePage === 'dashboard' && (
        <Dashboard
          onNavigate={setActivePage}
          bossStatus={bossStatus}
          onRefreshBossStatus={() => void checkBossStatus()}
          theme={theme}
          workspaceRev={workspaceRev}
          onOpenJob={(jobId) => {
            setPendingOpenJobId(jobId)
            setActivePage('search')
          }}
        />
      )}
      {activePage === 'search' && (
        <JobSearch
          bossStatus={bossStatus}
          onBossStatusChange={setBossStatus}
          presetKeywords={presetKeywords}
          onConsumePreset={() => setPresetKeywords(null)}
          initialOpenJobId={pendingOpenJobId}
          onConsumeOpenJob={() => setPendingOpenJobId(null)}
          onTailorResume={(jobId) => {
            setPendingTailorJobId(jobId)
            setActivePage('resumes')
          }}
          workspaceRev={workspaceRev}
          theme={theme}
        />
      )}
      {activePage === 'resumes' && (
        <ResumeCenter
          initialJobId={pendingTailorJobId}
          onConsumeJobId={() => setPendingTailorJobId(null)}
          workspaceRev={workspaceRev}
        />
      )}
      {activePage === 'analysis' && (
        <AnalysisCenter
          theme={theme}
          workspaceRev={workspaceRev}
          onWorkspaceChanged={handleWorkspaceChanged}
          onLaunchSearch={(keywords) => {
            setPresetKeywords(keywords)
            setActivePage('search')
          }}
        />
      )}
      {activePage === 'data' && <DataCenter />}
      {activePage === 'settings' && <Settings onSettingsChanged={() => void checkHealth()} />}
    </Layout>
  )
}

export default App
