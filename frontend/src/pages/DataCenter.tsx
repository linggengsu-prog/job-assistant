import { useCallback, useEffect, useState } from 'react'
import { Database, Download, RotateCcw, Save } from 'lucide-react'
import { api, formatBytes, formatTime, type BackupFile } from '../api/client'

export function DataCenter() {
  const [backups, setBackups] = useState<BackupFile[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)
  const [pendingRestore, setPendingRestore] = useState<string | null>(null)

  const loadBackups = useCallback(async () => {
    setLoading(true)
    try {
      const list = await api.listBackups()
      setBackups(list)
    } catch (e) {
      setMessage({
        type: 'err',
        text: e instanceof Error ? e.message : '加载备份列表失败',
      })
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadBackups()
  }, [loadBackups])

  const handleBackup = async () => {
    setBusy(true)
    setMessage(null)
    try {
      const created = await api.createBackup()
      setMessage({
        type: 'ok',
        text: `备份成功：${created.filename}（${formatBytes(created.size_bytes)}）`,
      })
      await loadBackups()
    } catch (e) {
      setMessage({
        type: 'err',
        text: e instanceof Error ? e.message : '创建备份失败',
      })
    } finally {
      setBusy(false)
    }
  }

  const handleConfirmRestore = async () => {
    if (!pendingRestore) return
    const target = pendingRestore
    setPendingRestore(null)
    setBusy(true)
    setMessage(null)
    try {
      const res = await api.restoreBackup(target)
      setMessage({
        type: 'ok',
        text: `已从 ${res.restored_from} 恢复（自动保留恢复前快照：${res.safety_backup}）`,
      })
      await loadBackups()
    } catch (e) {
      setMessage({
        type: 'err',
        text: e instanceof Error ? e.message : '恢复备份失败',
      })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-5 animate-rise">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">本地数据中心</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          管理 SQLite（WAL 模式）单一数据源的导出、在线备份与安全恢复
        </p>
      </div>

      {message && (
        <div
          className="p-3.5 rounded-lg border text-sm"
          style={{
            backgroundColor:
              message.type === 'ok' ? 'var(--accent-soft)' : 'var(--danger-soft)',
            borderColor:
              message.type === 'ok' ? 'var(--accent-border)' : 'rgba(244,63,94,0.35)',
            color: message.type === 'ok' ? 'var(--accent)' : 'var(--danger)',
          }}
        >
          {message.text}
        </div>
      )}

      {/* 快捷操作 */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="panel-card rounded-lg p-5 flex flex-col justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 font-semibold text-sm">
              <Save className="w-4 h-4" style={{ color: 'var(--accent)' }} />
              <span>SQLite 在线备份</span>
            </div>
            <p className="text-xs mt-1.5" style={{ color: 'var(--text-muted)' }}>
              使用 SQLite 原生 backup API，无需停服即可生成完整一致快照。
            </p>
          </div>
          <button
            type="button"
            onClick={() => void handleBackup()}
            disabled={busy}
            className="min-h-[40px] px-4 rounded-md text-sm font-medium cursor-pointer disabled:opacity-60"
            style={{ backgroundColor: 'var(--accent)', color: '#04120c' }}
          >
            立即创建本地备份
          </button>
        </div>

        <div className="panel-card rounded-lg p-5 flex flex-col justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 font-semibold text-sm">
              <Download className="w-4 h-4" style={{ color: 'var(--info)' }} />
              <span>导出 JSON</span>
            </div>
            <p className="text-xs mt-1.5" style={{ color: 'var(--text-muted)' }}>
              导出本地岗位、企业、分析评分与收藏状态，方便二次处理或归档。
            </p>
          </div>
          <a
            href={api.getExportUrl('json')}
            download="job_assistant_demo_export.json"
            className="min-h-[40px] px-4 rounded-md border text-sm font-medium flex items-center justify-center gap-1.5"
            style={{
              backgroundColor: 'var(--bg-surface-elevated)',
              borderColor: 'var(--border-default)',
              color: 'var(--text-primary)',
            }}
          >
            <Download className="w-4 h-4" />
            <span>下载 JSON</span>
          </a>
        </div>

        <div className="panel-card rounded-lg p-5 flex flex-col justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 font-semibold text-sm">
              <Database className="w-4 h-4" style={{ color: 'var(--info)' }} />
              <span>导出 CSV（Excel 兼容）</span>
            </div>
            <p className="text-xs mt-1.5" style={{ color: 'var(--text-muted)' }}>
              UTF-8 BOM 编码，Windows Excel 双击打开不乱码。
            </p>
          </div>
          <a
            href={api.getExportUrl('csv')}
            download="job_assistant_demo_export.csv"
            className="min-h-[40px] px-4 rounded-md border text-sm font-medium flex items-center justify-center gap-1.5"
            style={{
              backgroundColor: 'var(--bg-surface-elevated)',
              borderColor: 'var(--border-default)',
              color: 'var(--text-primary)',
            }}
          >
            <Download className="w-4 h-4" />
            <span>下载 CSV</span>
          </a>
        </div>
      </section>

      {/* 备份列表 */}
      <section className="panel-card rounded-lg p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold">备份历史</h2>
          <span className="text-xs font-mono-num" style={{ color: 'var(--text-muted)' }}>
            data/backups/（共 {backups.length} 份）
          </span>
        </div>

        {loading ? (
          <p className="text-sm py-6 text-center" style={{ color: 'var(--text-muted)' }}>
            加载备份列表中...
          </p>
        ) : backups.length === 0 ? (
          <div
            className="rounded-md border border-dashed p-8 text-center text-sm"
            style={{ borderColor: 'var(--border-strong)', color: 'var(--text-muted)' }}
          >
            尚未创建任何备份，点击上方“立即创建本地备份”即可实测生成第一份快照。
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr
                  className="text-xs border-b text-left"
                  style={{
                    borderColor: 'var(--border-default)',
                    color: 'var(--text-muted)',
                  }}
                >
                  <th className="py-2.5 pr-4 font-medium">文件名</th>
                  <th className="py-2.5 pr-4 font-medium">大小</th>
                  <th className="py-2.5 pr-4 font-medium">创建时间</th>
                  <th className="py-2.5 font-medium text-right">操作</th>
                </tr>
              </thead>
              <tbody>
                {backups.map((b) => (
                  <tr
                    key={b.filename}
                    className="border-b last:border-b-0"
                    style={{ borderColor: 'var(--border-default)' }}
                  >
                    <td className="py-3 pr-4 font-mono-num text-xs">{b.filename}</td>
                    <td className="py-3 pr-4 font-mono-num text-xs">
                      {formatBytes(b.size_bytes)}
                    </td>
                    <td className="py-3 pr-4 text-xs" style={{ color: 'var(--text-muted)' }}>
                      {formatTime(b.created_at)}
                    </td>
                    <td className="py-3 text-right">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => setPendingRestore(b.filename)}
                        className="px-3 py-1.5 rounded border text-xs inline-flex items-center gap-1 cursor-pointer disabled:opacity-60"
                        style={{
                          borderColor: 'var(--border-default)',
                          color: 'var(--text-primary)',
                        }}
                      >
                        <RotateCcw className="w-3.5 h-3.5" />
                        <span>恢复此备份</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* 恢复确认弹窗 */}
      {pendingRestore && (
        <div
          className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="panel-card rounded-lg max-w-md w-full p-5 space-y-4">
            <h3 className="text-base font-bold">确认恢复数据库备份？</h3>
            <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
              即将从 <code className="font-mono-num">{pendingRestore}</code> 恢复当前本地库。
              系统会先自动创建一份恢复前安全快照，确保不会误丢数据。
            </p>
            <div className="flex items-center justify-end gap-2.5">
              <button
                type="button"
                onClick={() => setPendingRestore(null)}
                className="px-4 py-2 rounded-md border text-sm cursor-pointer"
                style={{
                  borderColor: 'var(--border-default)',
                  color: 'var(--text-secondary)',
                }}
              >
                取消
              </button>
              <button
                type="button"
                onClick={() => void handleConfirmRestore()}
                className="px-4 py-2 rounded-md text-sm font-medium cursor-pointer"
                style={{ backgroundColor: 'var(--warn)', color: '#111827' }}
              >
                确认恢复
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
