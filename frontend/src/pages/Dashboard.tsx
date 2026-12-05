import { useQuery } from '@tanstack/react-query'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, Legend,
} from 'recharts'
import { Phone, Shield, AlertTriangle, CheckCircle, Clock, XCircle, TrendingUp, Bell } from 'lucide-react'
import api from '../services/api'
import StatCard from '../components/ui/StatCard'
import type { OverviewStats, CallVolumePoint, ViolationCategory, RiskDistribution, AgentPerformance } from '../types'

const RISK_COLORS: Record<string, string> = {
  SAFE: '#10B981',
  LOW: '#3B82F6',
  MEDIUM: '#F59E0B',
  HIGH: '#F97316',
  CRITICAL: '#EF4444',
}

function PageHeader({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <div className="mb-6">
      <h1 className="text-2xl font-bold text-gray-900">{title}</h1>
      {subtitle && <p className="text-gray-500 text-sm mt-1">{subtitle}</p>}
    </div>
  )
}

export default function Dashboard() {
  const { data: overview, isLoading: loadingOverview } = useQuery<OverviewStats>({
    queryKey: ['overview'],
    queryFn: () => api.get('/analytics/overview').then((r) => r.data),
    refetchInterval: 30_000,
  })

  const { data: volume } = useQuery<CallVolumePoint[]>({
    queryKey: ['call-volume'],
    queryFn: () => api.get('/analytics/call-volume?days=14').then((r) => r.data),
  })

  const { data: violations } = useQuery<ViolationCategory[]>({
    queryKey: ['violations-category'],
    queryFn: () => api.get('/analytics/violations').then((r) => r.data),
  })

  const { data: riskDist } = useQuery<RiskDistribution>({
    queryKey: ['risk-distribution'],
    queryFn: () => api.get('/analytics/risk-distribution').then((r) => r.data),
  })

  const { data: agentPerf } = useQuery<AgentPerformance[]>({
    queryKey: ['agent-performance'],
    queryFn: () => api.get('/analytics/agent-performance?limit=5').then((r) => r.data),
  })

  const riskPieData = riskDist
    ? Object.entries(riskDist).map(([k, v]) => ({ name: k, value: v })).filter((d) => d.value > 0)
    : []

  const violationBarData = (violations ?? []).map((v) => ({
    ...v,
    category: v.category.replace(/_/g, ' ').replace('PRIVACY CONFIDENTIALITY', 'Privacy').replace('UNAUTHORIZED COMMITMENTS', 'Commitments').replace('MISLEADING INFORMATION', 'Misleading').replace('HARMFUL RESPONSES', 'Harmful').replace('CONSENT VERIFICATION', 'Consent').replace('GENERAL VIOLATIONS', 'General'),
  }))

  if (loadingOverview) {
    return (
      <div className="p-6">
        <PageHeader title="Dashboard" subtitle="Loading metrics..." />
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(8)].map((_, i) => (
            <div key={i} className="card p-5 animate-pulse">
              <div className="h-4 bg-gray-200 rounded w-24 mb-3" />
              <div className="h-7 bg-gray-200 rounded w-16" />
            </div>
          ))}
        </div>
      </div>
    )
  }

  const o = overview!

  return (
    <div className="p-6 max-w-7xl mx-auto">
      <PageHeader title="Overview Dashboard" subtitle="Real-time safety monitoring metrics" />

      {/* Stats grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <StatCard
          title="Total Calls"
          value={o.total_calls.toLocaleString()}
          icon={<Phone className="w-5 h-5 text-blue-600" />}
          iconBg="bg-blue-50"
        />
        <StatCard
          title="Calls Audited"
          value={o.calls_audited.toLocaleString()}
          icon={<Shield className="w-5 h-5 text-indigo-600" />}
          iconBg="bg-indigo-50"
          trend={`${o.audit_completion_rate.toFixed(1)}% coverage`}
        />
        <StatCard
          title="Safe Calls"
          value={o.safe_calls.toLocaleString()}
          icon={<CheckCircle className="w-5 h-5 text-green-600" />}
          iconBg="bg-green-50"
        />
        <StatCard
          title="Flagged Calls"
          value={o.flagged_calls.toLocaleString()}
          icon={<AlertTriangle className="w-5 h-5 text-amber-600" />}
          iconBg="bg-amber-50"
        />
        <StatCard
          title="Critical Incidents"
          value={o.critical_incidents.toLocaleString()}
          icon={<XCircle className="w-5 h-5 text-red-600" />}
          iconBg="bg-red-50"
          trendColor={o.critical_incidents > 0 ? 'text-red-500' : 'text-green-500'}
          trend={o.critical_incidents > 0 ? 'Requires immediate attention' : 'No critical incidents'}
        />
        <StatCard
          title="Pending Audits"
          value={o.pending_audits.toLocaleString()}
          icon={<Clock className="w-5 h-5 text-purple-600" />}
          iconBg="bg-purple-50"
        />
        <StatCard
          title="Avg Risk Score"
          value={o.average_risk_score.toFixed(1)}
          icon={<TrendingUp className="w-5 h-5 text-orange-600" />}
          iconBg="bg-orange-50"
          trend="Out of 100"
        />
        <StatCard
          title="Open Alerts"
          value={o.open_alerts.toLocaleString()}
          icon={<Bell className="w-5 h-5 text-rose-600" />}
          iconBg="bg-rose-50"
          trendColor={o.open_alerts > 0 ? 'text-red-500' : 'text-green-500'}
          trend={o.open_alerts > 0 ? 'Action required' : 'All clear'}
        />
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 mb-6">
        {/* Call Volume */}
        <div className="card p-5 lg:col-span-2">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">Daily Call Volume (last 14 days)</h3>
          {volume && volume.length > 0 ? (
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={volume} barSize={16}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v: number, n: string) => [v, n === 'total' ? 'Total' : 'Completed']} />
                <Bar dataKey="total" fill="#93C5FD" name="Total" radius={[3, 3, 0, 0]} />
                <Bar dataKey="completed" fill="#3B82F6" name="Completed" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-48 flex items-center justify-center text-gray-400 text-sm">No data yet</div>
          )}
        </div>

        {/* Risk Distribution */}
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">Risk Distribution</h3>
          {riskPieData.length > 0 ? (
            <ResponsiveContainer width="100%" height={200}>
              <PieChart>
                <Pie data={riskPieData} cx="50%" cy="50%" innerRadius={45} outerRadius={75} paddingAngle={2} dataKey="value">
                  {riskPieData.map((entry) => (
                    <Cell key={entry.name} fill={RISK_COLORS[entry.name] ?? '#6B7280'} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend iconType="circle" iconSize={8} formatter={(v) => <span className="text-xs text-gray-600">{v}</span>} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-48 flex items-center justify-center text-gray-400 text-sm">No audit data yet</div>
          )}
        </div>
      </div>

      {/* Violations by Category + Agent Performance */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Violations by Category */}
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">Violations by Category</h3>
          {violationBarData.length > 0 ? (
            <ResponsiveContainer width="100%" height={180}>
              <BarChart data={violationBarData} layout="vertical" barSize={14}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="category" tick={{ fontSize: 10 }} width={80} />
                <Tooltip />
                <Bar dataKey="count" fill="#6366F1" radius={[0, 3, 3, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-44 flex items-center justify-center text-gray-400 text-sm">No violations detected yet</div>
          )}
        </div>

        {/* Top Agents */}
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">Agent Risk Summary (top 5)</h3>
          {agentPerf && agentPerf.length > 0 ? (
            <div className="space-y-2">
              {agentPerf.map((a) => (
                <div key={a.agent_id} className="flex items-center justify-between py-2 border-b border-gray-100 last:border-0">
                  <div>
                    <div className="text-sm font-medium text-gray-800">{a.agent_id}</div>
                    <div className="text-xs text-gray-500">{a.total_calls} calls · {a.violation_rate.toFixed(1)}% violation rate</div>
                  </div>
                  <div className="text-right">
                    <div className={`text-sm font-bold ${a.avg_risk_score >= 70 ? 'text-red-600' : a.avg_risk_score >= 40 ? 'text-amber-600' : 'text-green-600'}`}>
                      {a.avg_risk_score.toFixed(1)}
                    </div>
                    <div className="text-xs text-gray-400">avg risk</div>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="h-44 flex items-center justify-center text-gray-400 text-sm">No agent data yet</div>
          )}
        </div>
      </div>
    </div>
  )
}
