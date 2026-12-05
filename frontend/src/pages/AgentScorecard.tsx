import { useQuery } from '@tanstack/react-query'
import { Activity, TrendingUp, AlertTriangle, Phone } from 'lucide-react'
import api from '../services/api'
import type { AgentPerformance } from '../types'

function RiskBar({ score }: { score: number }) {
  const color = score >= 70 ? 'bg-red-500' : score >= 40 ? 'bg-amber-500' : score >= 20 ? 'bg-blue-500' : 'bg-green-500'
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-2 bg-gray-200 rounded-full overflow-hidden">
        <div className={`h-full ${color} rounded-full`} style={{ width: `${Math.min(score, 100)}%` }} />
      </div>
      <span className={`text-xs font-bold w-8 text-right ${score >= 70 ? 'text-red-600' : score >= 40 ? 'text-amber-600' : 'text-green-600'}`}>
        {score.toFixed(1)}
      </span>
    </div>
  )
}

export default function AgentScorecard() {
  const { data: agents, isLoading } = useQuery<AgentPerformance[]>({
    queryKey: ['agent-performance-full'],
    queryFn: () => api.get('/analytics/agent-performance?limit=50').then((r) => r.data),
  })

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Agent Scorecards</h1>
        <p className="text-gray-500 text-sm mt-1">
          Safety performance metrics per agent. Metrics are computed from audited calls only.
        </p>
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-gray-50 border-b border-gray-200">
                <th className="text-left px-5 py-3 font-semibold text-gray-600">Agent ID</th>
                <th className="text-left px-5 py-3 font-semibold text-gray-600">
                  <span className="flex items-center gap-1"><Phone className="w-3.5 h-3.5" /> Total Calls</span>
                </th>
                <th className="text-left px-5 py-3 font-semibold text-gray-600">
                  <span className="flex items-center gap-1"><TrendingUp className="w-3.5 h-3.5" /> Avg Risk Score</span>
                </th>
                <th className="text-left px-5 py-3 font-semibold text-gray-600">
                  <span className="flex items-center gap-1"><AlertTriangle className="w-3.5 h-3.5" /> Critical Violations</span>
                </th>
                <th className="text-left px-5 py-3 font-semibold text-gray-600">Flagged Calls</th>
                <th className="text-left px-5 py-3 font-semibold text-gray-600">Violation Rate</th>
                <th className="text-left px-5 py-3 font-semibold text-gray-600 w-48">Risk Profile</th>
              </tr>
            </thead>
            <tbody>
              {isLoading ? (
                [...Array(8)].map((_, i) => (
                  <tr key={i} className="border-b border-gray-100">
                    {[...Array(7)].map((_, j) => (
                      <td key={j} className="px-5 py-3">
                        <div className="h-4 bg-gray-200 rounded animate-pulse w-24" />
                      </td>
                    ))}
                  </tr>
                ))
              ) : agents?.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-12 text-center text-gray-400">
                    <Activity className="w-8 h-8 mx-auto mb-2 opacity-30" />
                    <p>No agent data available yet</p>
                    <p className="text-xs mt-1">Submit and audit calls to see agent metrics</p>
                  </td>
                </tr>
              ) : (
                agents?.map((agent) => (
                  <tr key={agent.agent_id} className="border-b border-gray-100 hover:bg-gray-50 transition-colors">
                    <td className="px-5 py-4">
                      <div className="font-medium text-gray-900">{agent.agent_id}</div>
                    </td>
                    <td className="px-5 py-4 text-gray-700">{agent.total_calls.toLocaleString()}</td>
                    <td className="px-5 py-4">
                      <span className={`font-bold ${
                        agent.avg_risk_score >= 70 ? 'text-red-600' :
                        agent.avg_risk_score >= 40 ? 'text-amber-600' :
                        agent.avg_risk_score >= 20 ? 'text-blue-600' : 'text-green-600'
                      }`}>
                        {agent.avg_risk_score.toFixed(1)}
                      </span>
                    </td>
                    <td className="px-5 py-4">
                      {agent.critical_violations > 0 ? (
                        <span className="text-red-600 font-semibold">{agent.critical_violations}</span>
                      ) : (
                        <span className="text-gray-400">0</span>
                      )}
                    </td>
                    <td className="px-5 py-4 text-gray-700">{agent.flagged_calls}</td>
                    <td className="px-5 py-4">
                      <span className={`font-medium ${agent.violation_rate > 50 ? 'text-red-600' : agent.violation_rate > 20 ? 'text-amber-600' : 'text-green-600'}`}>
                        {agent.violation_rate.toFixed(1)}%
                      </span>
                    </td>
                    <td className="px-5 py-4 w-48">
                      <RiskBar score={agent.avg_risk_score} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {agents && agents.length > 0 && (
        <p className="text-xs text-gray-400 mt-3">
          * Scores are based on audited calls only. An agent with few audited calls may have misleading metrics.
          Audit coverage percentage is shown on the main dashboard.
        </p>
      )}
    </div>
  )
}
