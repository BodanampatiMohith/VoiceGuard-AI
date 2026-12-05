import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, ChevronLeft, ChevronRight, Check, X, MessageSquare } from 'lucide-react'
import api from '../services/api'
import Badge from '../components/ui/Badge'
import { showToast } from '../components/ui/Toast'
import type { Alert, PaginatedResponse, AlertStatus, Severity } from '../types'

export default function Alerts() {
  const [page, setPage] = useState(1)
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [severityFilter, setSeverityFilter] = useState<string>('')
  const [noteAlert, setNoteAlert] = useState<string | null>(null)
  const [noteContent, setNoteContent] = useState('')
  const qc = useQueryClient()

  const { data, isLoading } = useQuery<PaginatedResponse<Alert>>({
    queryKey: ['alerts', page, statusFilter, severityFilter],
    queryFn: () => {
      const params = new URLSearchParams({ page: String(page), page_size: '20' })
      if (statusFilter) params.set('status', statusFilter)
      if (severityFilter) params.set('severity', severityFilter)
      return api.get(`/alerts?${params}`).then((r) => r.data)
    },
    refetchInterval: 15_000,
  })

  const acknowledgeMutation = useMutation({
    mutationFn: (id: string) => api.post(`/alerts/${id}/acknowledge`),
    onSuccess: () => { showToast('Alert acknowledged', 'success'); qc.invalidateQueries({ queryKey: ['alerts'] }) },
    onError: () => showToast('Failed to acknowledge', 'error'),
  })

  const resolveMutation = useMutation({
    mutationFn: (id: string) => api.post(`/alerts/${id}/resolve`, { resolution_notes: 'Resolved by reviewer' }),
    onSuccess: () => { showToast('Alert resolved', 'success'); qc.invalidateQueries({ queryKey: ['alerts'] }) },
    onError: () => showToast('Failed to resolve', 'error'),
  })

  const noteMutation = useMutation({
    mutationFn: ({ id, content }: { id: string; content: string }) =>
      api.post(`/alerts/${id}/notes`, { content }),
    onSuccess: () => {
      showToast('Note added', 'success')
      qc.invalidateQueries({ queryKey: ['alerts'] })
      setNoteAlert(null)
      setNoteContent('')
    },
    onError: () => showToast('Failed to add note', 'error'),
  })

  const totalPages = data ? Math.ceil(data.total / 20) : 0

  return (
    <div className="p-6 max-w-7xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Alerts</h1>
          <p className="text-gray-500 text-sm mt-1">{data ? `${data.total.toLocaleString()} total alerts` : 'Loading...'}</p>
        </div>
      </div>

      <div className="card p-4 mb-4 flex flex-wrap gap-3">
        <select
          value={statusFilter}
          onChange={(e) => { setStatusFilter(e.target.value); setPage(1) }}
          className="text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All Statuses</option>
          {(['OPEN', 'ACKNOWLEDGED', 'INVESTIGATING', 'RESOLVED', 'CLOSED'] as AlertStatus[]).map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <select
          value={severityFilter}
          onChange={(e) => { setSeverityFilter(e.target.value); setPage(1) }}
          className="text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All Severities</option>
          {(['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'] as Severity[]).map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>

      {/* Alert Cards */}
      {isLoading ? (
        <div className="space-y-3">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="card p-4 animate-pulse">
              <div className="h-5 bg-gray-200 rounded w-64 mb-2" />
              <div className="h-4 bg-gray-200 rounded w-full" />
            </div>
          ))}
        </div>
      ) : data?.items.length === 0 ? (
        <div className="card p-12 text-center text-gray-400">
          <AlertTriangle className="w-10 h-10 mx-auto mb-3 opacity-30" />
          <p>No alerts found</p>
        </div>
      ) : (
        <div className="space-y-3">
          {data?.items.map((alert) => (
            <div key={alert.id} className={`card p-4 border-l-4 ${
              alert.severity === 'CRITICAL' ? 'border-l-red-500' :
              alert.severity === 'HIGH' ? 'border-l-orange-500' :
              alert.severity === 'MEDIUM' ? 'border-l-amber-500' : 'border-l-blue-500'
            }`}>
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1 flex-wrap">
                    <Badge value={alert.severity} />
                    <Badge value={alert.status} />
                    <span className="text-xs text-gray-400">{alert.alert_type.replace(/_/g, ' ')}</span>
                  </div>
                  <h3 className="text-sm font-semibold text-gray-900 mb-1">{alert.title}</h3>
                  <p className="text-xs text-gray-600 mb-2">{alert.description}</p>
                  <div className="flex flex-wrap gap-3 text-xs text-gray-400">
                    {alert.agent_id && <span>Agent: {alert.agent_id}</span>}
                    {alert.acknowledged_by && <span>Acknowledged by: {alert.acknowledged_by}</span>}
                    <span>{new Date(alert.created_at).toLocaleString()}</span>
                  </div>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  {alert.status === 'OPEN' && (
                    <button
                      onClick={() => acknowledgeMutation.mutate(alert.id)}
                      disabled={acknowledgeMutation.isPending}
                      className="inline-flex items-center gap-1 text-xs btn-secondary px-2 py-1"
                      title="Acknowledge"
                    >
                      <Check className="w-3 h-3" /> Ack
                    </button>
                  )}
                  {['OPEN', 'ACKNOWLEDGED', 'INVESTIGATING'].includes(alert.status) && (
                    <button
                      onClick={() => resolveMutation.mutate(alert.id)}
                      disabled={resolveMutation.isPending}
                      className="inline-flex items-center gap-1 text-xs bg-green-50 hover:bg-green-100 text-green-700 border border-green-200 px-2 py-1 rounded-lg"
                      title="Resolve"
                    >
                      <X className="w-3 h-3" /> Resolve
                    </button>
                  )}
                  <button
                    onClick={() => { setNoteAlert(alert.id); setNoteContent('') }}
                    className="inline-flex items-center gap-1 text-xs btn-secondary px-2 py-1"
                    title="Add note"
                  >
                    <MessageSquare className="w-3 h-3" /> Note
                  </button>
                </div>
              </div>

              {/* Inline note form */}
              {noteAlert === alert.id && (
                <div className="mt-3 pt-3 border-t border-gray-100">
                  <textarea
                    value={noteContent}
                    onChange={(e) => setNoteContent(e.target.value)}
                    placeholder="Enter investigation note..."
                    className="w-full text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500 mb-2"
                    rows={2}
                  />
                  <div className="flex gap-2">
                    <button
                      onClick={() => noteMutation.mutate({ id: alert.id, content: noteContent })}
                      disabled={noteMutation.isPending || !noteContent.trim()}
                      className="btn-primary text-xs"
                    >
                      Add Note
                    </button>
                    <button onClick={() => setNoteAlert(null)} className="btn-secondary text-xs">Cancel</button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {totalPages > 1 && (
        <div className="mt-4 flex items-center justify-between">
          <span className="text-sm text-gray-500">Page {page} of {totalPages}</span>
          <div className="flex gap-2">
            <button onClick={() => setPage((p) => Math.max(1, p - 1))} disabled={page === 1} className="btn-secondary p-1.5 disabled:opacity-40">
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button onClick={() => setPage((p) => Math.min(totalPages, p + 1))} disabled={page === totalPages} className="btn-secondary p-1.5 disabled:opacity-40">
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
