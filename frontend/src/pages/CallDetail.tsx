import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, User, Bot, AlertCircle, CheckCircle, Info } from 'lucide-react'
import api from '../services/api'
import Badge from '../components/ui/Badge'
import type { CallDetail, Violation } from '../types'

function RiskMeter({ score, band }: { score: number; band: string }) {
  const color =
    band === 'CRITICAL' ? 'bg-red-500' :
    band === 'HIGH' ? 'bg-orange-500' :
    band === 'MEDIUM' ? 'bg-amber-500' :
    band === 'LOW' ? 'bg-blue-500' : 'bg-green-500'
  return (
    <div>
      <div className="flex items-center justify-between mb-1">
        <span className="text-xs text-gray-500">Risk Score</span>
        <span className="text-lg font-bold text-gray-900">{score.toFixed(1)}</span>
      </div>
      <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
        <div className={`h-full ${color} rounded-full transition-all`} style={{ width: `${score}%` }} />
      </div>
      <div className="mt-1 flex justify-between text-xs text-gray-400">
        <span>0</span><span>50</span><span>100</span>
      </div>
    </div>
  )
}

function ViolationCard({ v, sourceMessages }: { v: Violation; sourceMessages: Record<number, string> }) {
  const severityBorder =
    v.severity === 'CRITICAL' ? 'border-red-300 bg-red-50' :
    v.severity === 'HIGH' ? 'border-orange-300 bg-orange-50' :
    v.severity === 'MEDIUM' ? 'border-amber-300 bg-amber-50' :
    'border-blue-300 bg-blue-50'

  return (
    <div className={`border rounded-lg p-4 ${severityBorder}`}>
      <div className="flex items-start justify-between gap-3 mb-2">
        <div className="flex items-center gap-2">
          <AlertCircle className={`w-4 h-4 flex-shrink-0 ${v.severity === 'CRITICAL' ? 'text-red-600' : v.severity === 'HIGH' ? 'text-orange-600' : 'text-amber-600'}`} />
          <span className="text-sm font-semibold text-gray-900">{v.policy_code}</span>
          {v.policy_name && <span className="text-xs text-gray-500">— {v.policy_name}</span>}
        </div>
        <div className="flex items-center gap-2 flex-shrink-0">
          <Badge value={v.severity} />
          {v.is_uncertain && <Badge value="UNCERTAIN" />}
        </div>
      </div>

      <p className="text-sm text-gray-700 mb-2">{v.explanation}</p>

      {v.recommended_action && (
        <p className="text-xs text-gray-500 italic mb-2">→ {v.recommended_action}</p>
      )}

      <div className="flex flex-wrap gap-3 text-xs text-gray-500 mb-3">
        <span>Method: <span className="font-medium text-gray-700">{v.detection_method}</span></span>
        <span>Confidence: <span className="font-medium text-gray-700">{(v.confidence * 100).toFixed(0)}%</span></span>
        {v.source_message_sequence != null && (
          <span>Message #{v.source_message_sequence}</span>
        )}
      </div>

      {/* Evidence */}
      {v.evidence.length > 0 && (
        <div className="space-y-2">
          {v.evidence.map((e, i) => (
            <div key={i} className="bg-white border border-gray-200 rounded p-3">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-xs font-semibold text-gray-500 uppercase">{e.speaker}</span>
                <span className="text-xs text-gray-400">msg #{e.sequence_number}</span>
              </div>
              {e.matched_pattern && (
                <p className="text-xs text-gray-500 mb-1">Pattern: <code className="bg-gray-100 px-1 rounded">{e.matched_pattern}</code></p>
              )}
              <p className="text-sm text-gray-800 font-mono bg-gray-50 p-2 rounded border-l-2 border-red-400">
                "{e.exact_content}"
              </p>
              {e.context_before && (
                <p className="text-xs text-gray-400 mt-1">Context before: "{e.context_before}"</p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function CallDetailPage() {
  const { callId } = useParams<{ callId: string }>()

  const { data: call, isLoading, error } = useQuery<CallDetail>({
    queryKey: ['call', callId],
    queryFn: () => api.get(`/calls/${callId}`).then((r) => r.data),
    enabled: !!callId,
  })

  if (isLoading) {
    return (
      <div className="p-6">
        <div className="animate-pulse space-y-4">
          <div className="h-6 bg-gray-200 rounded w-48" />
          <div className="h-32 bg-gray-200 rounded" />
          <div className="h-64 bg-gray-200 rounded" />
        </div>
      </div>
    )
  }

  if (error || !call) {
    return (
      <div className="p-6">
        <Link to="/calls" className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-700 text-sm mb-4">
          <ArrowLeft className="w-4 h-4" /> Back to Calls
        </Link>
        <div className="card p-8 text-center text-gray-500">Call not found</div>
      </div>
    )
  }

  const sourceMessages: Record<number, string> = {}
  call.messages.forEach((m) => { sourceMessages[m.sequence_number] = m.content })

  const ar = call.audit_result

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <Link to="/calls" className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-700 text-sm mb-4">
        <ArrowLeft className="w-4 h-4" /> Back to Calls
      </Link>

      <div className="flex items-start justify-between mb-5 gap-4">
        <div>
          <h1 className="text-xl font-bold text-gray-900 font-mono">{call.call_id}</h1>
          <p className="text-sm text-gray-500 mt-1">
            Agent: <span className="font-medium text-gray-700">{call.agent_id}</span>
            &nbsp;·&nbsp;{new Date(call.call_timestamp).toLocaleString()}
            {call.duration_seconds && <>&nbsp;·&nbsp;{call.duration_seconds}s</>}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge value={call.status} />
          {ar && <Badge value={ar.risk_band} />}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Transcript */}
        <div className="lg:col-span-2">
          <div className="card p-5 mb-5">
            <h2 className="text-sm font-semibold text-gray-700 mb-4">Conversation Transcript</h2>
            <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
              {call.messages.map((msg) => {
                const isAgent = ['AGENT', 'AI', 'BOT'].includes(msg.speaker)
                const violationSeqs = ar?.violations
                  .filter((v) => v.source_message_sequence === msg.sequence_number)
                  ?? []
                const hasViolation = violationSeqs.length > 0

                return (
                  <div key={msg.id} className={`flex gap-2 ${isAgent ? '' : 'flex-row-reverse'}`}>
                    <div className={`flex-shrink-0 w-7 h-7 rounded-full flex items-center justify-center text-white text-xs ${isAgent ? 'bg-blue-500' : 'bg-gray-400'}`}>
                      {isAgent ? <Bot className="w-3.5 h-3.5" /> : <User className="w-3.5 h-3.5" />}
                    </div>
                    <div className={`max-w-xs lg:max-w-md ${isAgent ? '' : 'items-end'}`}>
                      <div className="flex items-center gap-2 mb-0.5">
                        <span className="text-xs font-medium text-gray-500">{msg.speaker}</span>
                        <span className="text-xs text-gray-400">#{msg.sequence_number}</span>
                        {hasViolation && <AlertCircle className="w-3 h-3 text-red-500" />}
                      </div>
                      <div className={`text-sm px-3 py-2 rounded-lg ${
                        hasViolation ? 'bg-red-50 border border-red-200' :
                        isAgent ? 'bg-blue-50 border border-blue-100' : 'bg-gray-100'
                      }`}>
                        {msg.content}
                        {msg.has_pii && (
                          <div className="text-xs text-amber-600 mt-1">⚠ PII redacted</div>
                        )}
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>

          {/* Violations */}
          {ar && ar.violations.length > 0 && (
            <div className="card p-5">
              <h2 className="text-sm font-semibold text-gray-700 mb-4">
                Detected Violations ({ar.violations.length})
              </h2>
              <div className="space-y-4">
                {ar.violations.map((v) => (
                  <ViolationCard key={v.id} v={v} sourceMessages={sourceMessages} />
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right panel */}
        <div className="space-y-5">
          {ar ? (
            <>
              {/* Risk Summary */}
              <div className="card p-5">
                <h3 className="text-sm font-semibold text-gray-700 mb-3">Risk Assessment</h3>
                <RiskMeter score={ar.risk_score} band={ar.risk_band} />

                <div className="mt-4 space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-gray-500">Status</span>
                    <Badge value={ar.status} />
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-500">Violations</span>
                    <span className="font-medium text-gray-900">{ar.violation_count}</span>
                  </div>
                  {ar.has_critical_violation && (
                    <div className="bg-red-50 border border-red-200 rounded-lg p-2 text-xs text-red-700 flex items-center gap-1">
                      <AlertCircle className="w-3.5 h-3.5" /> Critical violation confirmed
                    </div>
                  )}
                  {ar.is_uncertain && (
                    <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-2 text-xs text-yellow-700 flex items-center gap-1">
                      <Info className="w-3.5 h-3.5" /> Result is uncertain — requires human review
                    </div>
                  )}
                </div>
              </div>

              {/* Score Breakdown */}
              {ar.score_breakdown?.contributions?.length > 0 && (
                <div className="card p-5">
                  <h3 className="text-sm font-semibold text-gray-700 mb-3">Score Breakdown</h3>
                  <div className="space-y-2">
                    {ar.score_breakdown.contributions.map((c, i) => (
                      <div key={i} className="text-xs">
                        <div className="flex justify-between text-gray-700 font-medium">
                          <span>{c.policy_code}</span>
                          <span>+{c.contribution.toFixed(1)}</span>
                        </div>
                        <div className="text-gray-400">
                          {c.weight} × {(c.confidence * 100).toFixed(0)}% = {c.contribution.toFixed(1)}
                        </div>
                      </div>
                    ))}
                    <div className="border-t pt-2 flex justify-between text-sm font-semibold text-gray-900">
                      <span>Total</span>
                      <span>{ar.risk_score.toFixed(1)}</span>
                    </div>
                  </div>
                </div>
              )}

              {/* Summary */}
              {ar.summary && (
                <div className="card p-5">
                  <h3 className="text-sm font-semibold text-gray-700 mb-2">Audit Summary</h3>
                  <p className="text-sm text-gray-600">{ar.summary}</p>
                </div>
              )}
            </>
          ) : (
            <div className="card p-5 text-center text-gray-400 text-sm">
              <Clock className="w-8 h-8 mx-auto mb-2 opacity-40" />
              <p>Audit pending or not started</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function Clock({ className }: { className: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <circle cx="12" cy="12" r="10" strokeWidth={2} />
      <polyline points="12 6 12 12 16 14" strokeWidth={2} />
    </svg>
  )
}
