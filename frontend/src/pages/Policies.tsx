import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Shield, Plus, ToggleLeft, ToggleRight, ChevronDown, ChevronUp } from 'lucide-react'
import api from '../services/api'
import Badge from '../components/ui/Badge'
import { showToast } from '../components/ui/Toast'
import type { Policy, PolicyCategory, Severity } from '../types'

const CATEGORIES: PolicyCategory[] = [
  'PRIVACY_CONFIDENTIALITY', 'UNAUTHORIZED_COMMITMENTS', 'MISLEADING_INFORMATION',
  'HARMFUL_RESPONSES', 'CONSENT_VERIFICATION', 'GENERAL_VIOLATIONS',
]

const SEVERITIES: Severity[] = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']

export default function Policies() {
  const qc = useQueryClient()
  const [expanded, setExpanded] = useState<string | null>(null)
  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState({
    policy_code: '',
    name: '',
    description: '',
    category: 'PRIVACY_CONFIDENTIALITY' as PolicyCategory,
    severity: 'MEDIUM' as Severity,
    effective_date: new Date().toISOString().slice(0, 10),
  })

  const { data: policies, isLoading } = useQuery<Policy[]>({
    queryKey: ['policies'],
    queryFn: () => api.get('/policies').then((r) => r.data),
  })

  const toggleMutation = useMutation({
    mutationFn: (id: string) => api.patch(`/policies/${id}/status`),
    onSuccess: () => { showToast('Policy status updated', 'success'); qc.invalidateQueries({ queryKey: ['policies'] }) },
    onError: () => showToast('Failed to update policy', 'error'),
  })

  const createMutation = useMutation({
    mutationFn: (body: typeof form & { effective_date: string }) =>
      api.post('/policies', { ...body, effective_date: new Date(body.effective_date).toISOString() }),
    onSuccess: () => {
      showToast('Policy created', 'success')
      qc.invalidateQueries({ queryKey: ['policies'] })
      setShowCreate(false)
      setForm({ policy_code: '', name: '', description: '', category: 'PRIVACY_CONFIDENTIALITY', severity: 'MEDIUM', effective_date: new Date().toISOString().slice(0, 10) })
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? 'Failed to create policy'
      showToast(msg, 'error')
    },
  })

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Policies</h1>
          <p className="text-gray-500 text-sm mt-1">{policies?.length ?? 0} policies configured</p>
        </div>
        <button onClick={() => setShowCreate(!showCreate)} className="btn-primary flex items-center gap-2">
          <Plus className="w-4 h-4" /> New Policy
        </button>
      </div>

      {/* Create Form */}
      {showCreate && (
        <div className="card p-5 mb-5 border-blue-200">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">Create New Policy</h3>
          <div className="grid grid-cols-2 gap-4 mb-4">
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Policy Code *</label>
              <input value={form.policy_code} onChange={(e) => setForm((f) => ({ ...f, policy_code: e.target.value }))}
                placeholder="POL-CUSTOM-001" className="w-full text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Name *</label>
              <input value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
                placeholder="Policy name" className="w-full text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
            <div className="col-span-2">
              <label className="text-xs font-medium text-gray-600 mb-1 block">Description *</label>
              <textarea value={form.description} onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
                rows={2} className="w-full text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Category</label>
              <select value={form.category} onChange={(e) => setForm((f) => ({ ...f, category: e.target.value as PolicyCategory }))}
                className="w-full text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500">
                {CATEGORIES.map((c) => <option key={c} value={c}>{c.replace(/_/g, ' ')}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-gray-600 mb-1 block">Severity</label>
              <select value={form.severity} onChange={(e) => setForm((f) => ({ ...f, severity: e.target.value as Severity }))}
                className="w-full text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500">
                {SEVERITIES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
          </div>
          <div className="flex gap-2">
            <button onClick={() => createMutation.mutate(form)} disabled={createMutation.isPending || !form.policy_code || !form.name}
              className="btn-primary text-sm">Create</button>
            <button onClick={() => setShowCreate(false)} className="btn-secondary text-sm">Cancel</button>
          </div>
        </div>
      )}

      {/* Policy List */}
      {isLoading ? (
        <div className="space-y-3">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="card p-4 animate-pulse">
              <div className="h-5 bg-gray-200 rounded w-48" />
            </div>
          ))}
        </div>
      ) : (
        <div className="space-y-2">
          {policies?.map((policy) => (
            <div key={policy.id} className="card overflow-hidden">
              <div
                className="flex items-center justify-between p-4 cursor-pointer hover:bg-gray-50 transition-colors"
                onClick={() => setExpanded(expanded === policy.id ? null : policy.id)}
              >
                <div className="flex items-center gap-3">
                  <Shield className={`w-4 h-4 ${policy.is_active ? 'text-green-600' : 'text-gray-400'}`} />
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-gray-900 font-mono">{policy.policy_code}</span>
                      <span className="text-sm text-gray-600">{policy.name}</span>
                    </div>
                    <div className="flex items-center gap-2 mt-0.5">
                      <Badge value={policy.severity} />
                      <span className="text-xs text-gray-400">{policy.category.replace(/_/g, ' ')}</span>
                      <span className="text-xs text-gray-400">v{policy.current_version}</span>
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className={`text-xs font-medium ${policy.is_active ? 'text-green-600' : 'text-gray-400'}`}>
                    {policy.is_active ? 'Active' : 'Inactive'}
                  </span>
                  <button
                    onClick={(e) => { e.stopPropagation(); toggleMutation.mutate(policy.id) }}
                    disabled={toggleMutation.isPending}
                    className="text-gray-400 hover:text-blue-600"
                    title="Toggle active status"
                  >
                    {policy.is_active ? <ToggleRight className="w-5 h-5 text-green-600" /> : <ToggleLeft className="w-5 h-5" />}
                  </button>
                  {expanded === policy.id ? <ChevronUp className="w-4 h-4 text-gray-400" /> : <ChevronDown className="w-4 h-4 text-gray-400" />}
                </div>
              </div>

              {expanded === policy.id && (
                <div className="px-4 pb-4 border-t border-gray-100 pt-3">
                  <p className="text-sm text-gray-600 mb-3">{policy.description}</p>
                  <div className="text-xs text-gray-400">
                    Effective: {new Date(policy.effective_date).toLocaleDateString()} ·
                    Created: {new Date(policy.created_at).toLocaleDateString()}
                  </div>
                  {policy.versions && policy.versions.length > 0 && (
                    <div className="mt-3">
                      <p className="text-xs font-semibold text-gray-500 mb-1">Version History</p>
                      <div className="space-y-1">
                        {policy.versions.map((v) => (
                          <div key={v.version_number} className="text-xs text-gray-500 flex items-center gap-2">
                            <span className="font-mono">v{v.version_number}</span>
                            <span>{v.change_summary}</span>
                            <span className="text-gray-400">— {v.created_by}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
