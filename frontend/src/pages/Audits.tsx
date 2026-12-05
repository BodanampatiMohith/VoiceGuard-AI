import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { ClipboardList, ChevronLeft, ChevronRight, ExternalLink } from 'lucide-react'
import api from '../services/api'
import Badge from '../components/ui/Badge'
import type { AuditResult, PaginatedResponse, RiskBand, AuditStatus } from '../types'

export default function Audits() {
  const [page, setPage] = useState(1)
  const [riskBandFilter, setRiskBandFilter] = useState<string>('')
  const [criticalFilter, setCriticalFilter] = useState<string>('')

  const { data, isLoading } = useQuery<PaginatedResponse<AuditResult>>({
    queryKey: ['audits', page, riskBandFilter, criticalFilter],
    queryFn: () => {
      const params = new URLSearchParams({ page: String(page), page_size: '20' })
      if (riskBandFilter) params.set('risk_band', riskBandFilter)
      if (criticalFilter) params.set('has_critical', criticalFilter)
      return api.get(`/audits?${params}`).then((r) => r.data)
    },
  })

  const totalPages = data ? Math.ceil(data.total / 20) : 0

  return (
    <div className="p-6 max-w-7xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Audits</h1>
          <p className="text-gray-500 text-sm mt-1">
            {data ? `${data.total.toLocaleString()} total audits` : 'Loading...'}
          </p>
        </div>
      </div>

      {/* Filters */}
      <div className="card p-4 mb-4 flex flex-wrap gap-3">
        <select
          value={riskBandFilter}
          onChange={(e) => { setRiskBandFilter(e.target.value); setPage(1) }}
          className="text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All Risk Bands</option>
          {(['SAFE', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'] as RiskBand[]).map((b) => (
            <option key={b} value={b}>{b}</option>
          ))}
        </select>
        <select
          value={criticalFilter}
          onChange={(e) => { setCriticalFilter(e.target.value); setPage(1) }}
          className="text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All Audits</option>
          <option value="true">Critical Only</option>
          <option value="false">Non-Critical</option>
        </select>
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-gray-50 border-b border-gray-200">
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Audit ID</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Risk Score</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Risk Band</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Status</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Violations</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Critical</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Date</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody>
              {isLoading ? (
                [...Array(10)].map((_, i) => (
                  <tr key={i} className="border-b border-gray-100">
                    {[...Array(8)].map((_, j) => (
                      <td key={j} className="px-4 py-3">
                        <div className="h-4 bg-gray-200 rounded animate-pulse w-20" />
                      </td>
                    ))}
                  </tr>
                ))
              ) : data?.items.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-12 text-center text-gray-400">
                    <ClipboardList className="w-8 h-8 mx-auto mb-2 opacity-30" />
                    <p>No audits found</p>
                  </td>
                </tr>
              ) : (
                data?.items.map((audit) => (
                  <tr key={audit.id} className="border-b border-gray-100 hover:bg-gray-50 transition-colors">
                    <td className="px-4 py-3 font-mono text-xs text-gray-600">{audit.id.slice(0, 8)}…</td>
                    <td className="px-4 py-3">
                      <span className={`font-bold ${
                        audit.risk_score >= 70 ? 'text-red-600' :
                        audit.risk_score >= 40 ? 'text-amber-600' :
                        audit.risk_score >= 20 ? 'text-blue-600' : 'text-green-600'
                      }`}>
                        {audit.risk_score.toFixed(1)}
                      </span>
                    </td>
                    <td className="px-4 py-3"><Badge value={audit.risk_band} /></td>
                    <td className="px-4 py-3"><Badge value={audit.status} /></td>
                    <td className="px-4 py-3 text-gray-700">{audit.violation_count}</td>
                    <td className="px-4 py-3">
                      {audit.has_critical_violation
                        ? <span className="text-red-600 font-semibold text-xs">YES</span>
                        : <span className="text-gray-400 text-xs">—</span>}
                    </td>
                    <td className="px-4 py-3 text-gray-500 text-xs">
                      {new Date(audit.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3">
                      <Link
                        to={`/audits/${audit.id}`}
                        className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-700 text-xs font-medium"
                      >
                        View <ExternalLink className="w-3 h-3" />
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {totalPages > 1 && (
          <div className="px-4 py-3 border-t border-gray-200 flex items-center justify-between">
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
    </div>
  )
}
