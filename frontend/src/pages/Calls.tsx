import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Phone, ChevronLeft, ChevronRight, ExternalLink } from 'lucide-react'
import api from '../services/api'
import Badge from '../components/ui/Badge'
import type { Call, PaginatedResponse, CallStatus } from '../types'

const STATUS_OPTIONS: CallStatus[] = ['RECEIVED', 'QUEUED', 'PROCESSING', 'COMPLETED', 'FAILED', 'REQUIRES_REVIEW']

export default function Calls() {
  const [page, setPage] = useState(1)
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [agentFilter, setAgentFilter] = useState('')

  const { data, isLoading } = useQuery<PaginatedResponse<Call>>({
    queryKey: ['calls', page, statusFilter, agentFilter],
    queryFn: () => {
      const params = new URLSearchParams({ page: String(page), page_size: '20' })
      if (statusFilter) params.set('status', statusFilter)
      if (agentFilter) params.set('agent_id', agentFilter)
      return api.get(`/calls?${params}`).then((r) => r.data)
    },
  })

  const totalPages = data ? Math.ceil(data.total / 20) : 0

  return (
    <div className="p-6 max-w-7xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Calls</h1>
          <p className="text-gray-500 text-sm mt-1">
            {data ? `${data.total.toLocaleString()} total calls` : 'Loading...'}
          </p>
        </div>
      </div>

      {/* Filters */}
      <div className="card p-4 mb-4 flex flex-wrap gap-3">
        <select
          value={statusFilter}
          onChange={(e) => { setStatusFilter(e.target.value); setPage(1) }}
          className="text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All Statuses</option>
          {STATUS_OPTIONS.map((s) => (
            <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>
          ))}
        </select>
        <input
          type="text"
          placeholder="Filter by Agent ID"
          value={agentFilter}
          onChange={(e) => { setAgentFilter(e.target.value); setPage(1) }}
          className="text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
        {(statusFilter || agentFilter) && (
          <button
            onClick={() => { setStatusFilter(''); setAgentFilter(''); setPage(1) }}
            className="text-sm text-blue-600 hover:text-blue-700 px-2"
          >
            Clear filters
          </button>
        )}
      </div>

      {/* Table */}
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-gray-50 border-b border-gray-200">
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Call ID</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Agent</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Timestamp</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Status</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Duration</th>
                <th className="text-left px-4 py-3 font-semibold text-gray-600">Language</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody>
              {isLoading ? (
                [...Array(10)].map((_, i) => (
                  <tr key={i} className="border-b border-gray-100">
                    {[...Array(7)].map((_, j) => (
                      <td key={j} className="px-4 py-3">
                        <div className="h-4 bg-gray-200 rounded animate-pulse w-24" />
                      </td>
                    ))}
                  </tr>
                ))
              ) : data?.items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-12 text-center text-gray-400">
                    <Phone className="w-8 h-8 mx-auto mb-2 opacity-30" />
                    <p>No calls found</p>
                  </td>
                </tr>
              ) : (
                data?.items.map((call) => (
                  <tr key={call.id} className="border-b border-gray-100 hover:bg-gray-50 transition-colors">
                    <td className="px-4 py-3 font-mono text-xs text-blue-600">{call.call_id}</td>
                    <td className="px-4 py-3 text-gray-700">{call.agent_id}</td>
                    <td className="px-4 py-3 text-gray-500 text-xs">
                      {new Date(call.call_timestamp).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      <Badge value={call.status} />
                    </td>
                    <td className="px-4 py-3 text-gray-500">
                      {call.duration_seconds != null ? `${call.duration_seconds}s` : '—'}
                    </td>
                    <td className="px-4 py-3 text-gray-500 uppercase text-xs">{call.language}</td>
                    <td className="px-4 py-3">
                      <Link
                        to={`/calls/${call.call_id}`}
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

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="px-4 py-3 border-t border-gray-200 flex items-center justify-between">
            <span className="text-sm text-gray-500">
              Page {page} of {totalPages}
            </span>
            <div className="flex gap-2">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
                className="btn-secondary p-1.5 disabled:opacity-40"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="btn-secondary p-1.5 disabled:opacity-40"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
