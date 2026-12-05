import { useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, AlertCircle, MessageSquare } from 'lucide-react'
import api from '../services/api'
import Badge from '../components/ui/Badge'
import { showToast } from '../components/ui/Toast'
import type { AuditResult, FeedbackLabel } from '../types'

const FEEDBACK_LABELS: FeedbackLabel[] = [
  'CORRECT_DETECTION', 'FALSE_POSITIVE', 'MISSED_VIOLATION', 'UNCERTAIN', 'REQUIRES_POLICY_CLARIFICATION'
]

export default function AuditDetailPage() {
  const { auditId } = useParams<{ auditId: string }>()
  const qc = useQueryClient()
  const [feedbackLabel, setFeedbackLabel] = useState<FeedbackLabel>('CORRECT_DETECTION')
  const [feedbackNotes, setFeedbackNotes] = useState('')
  const [showFeedback, setShowFeedback] = useState(false)

  const { data: audit, isLoading } = useQuery<AuditResult>({
    queryKey: ['audit', auditId],
    queryFn: () => api.get(`/audits/${auditId}`).then((r) => r.data),
    enabled: !!auditId,
  })

  const feedbackMutation = useMutation({
    mutationFn: (body: { label: FeedbackLabel; notes: string }) =>
      api.post(`/audits/${auditId}/feedback`, body),
    onSuccess: () => {
      showToast('Feedback submitted', 'success')
      qc.invalidateQueries({ queryKey: ['audit', auditId] })
      setShowFeedback(false)
      setFeedbackNotes('')
    },
    onError: () => showToast('Failed to submit feedback', 'error'),
  })

  const reprocessMutation = useMutation({
    mutationFn: () => api.post(`/audits/${auditId}/reprocess`),
    onSuccess: () => {
      showToast('Reprocessing queued', 'success')
      qc.invalidateQueries({ queryKey: ['audit', auditId] })
    },
    onError: () => showToast('Failed to queue reprocess', 'error'),
  })

  if (isLoading) return <div className="p-6 animate-pulse"><div className="h-6 bg-gray-200 rounded w-48 mb-4" /><div className="h-64 bg-gray-200 rounded" /></div>
  if (!audit) return <div className="p-6 text-gray-500">Audit not found</div>

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <Link to="/audits" className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-700 text-sm mb-4">
        <ArrowLeft className="w-4 h-4" /> Back to Audits
      </Link>

      <div className="flex items-start justify-between mb-5 gap-4">
        <div>
          <h1 className="text-lg font-bold text-gray-900 font-mono">Audit: {audit.id.slice(0, 12)}…</h1>
          <p className="text-sm text-gray-500 mt-1">{new Date(audit.created_at).toLocaleString()}</p>
        </div>
        <div className="flex items-center gap-2">
          <Badge value={audit.status} />
          <Badge value={audit.risk_band} />
          <button
            onClick={() => reprocessMutation.mutate()}
            disabled={reprocessMutation.isPending}
            className="btn-secondary text-xs px-3 py-1.5"
          >
            Reprocess
          </button>
          <button
            onClick={() => setShowFeedback(!showFeedback)}
            className="btn-primary text-xs px-3 py-1.5 flex items-center gap-1"
          >
            <MessageSquare className="w-3 h-3" /> Feedback
          </button>
        </div>
      </div>

      {/* Feedback Form */}
      {showFeedback && (
        <div className="card p-4 mb-5 border-blue-200 bg-blue-50">
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Submit Reviewer Feedback</h3>
          <div className="flex flex-wrap gap-3 mb-3">
            <select
              value={feedbackLabel}
              onChange={(e) => setFeedbackLabel(e.target.value as FeedbackLabel)}
              className="text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              {FEEDBACK_LABELS.map((l) => (
                <option key={l} value={l}>{l.replace(/_/g, ' ')}</option>
              ))}
            </select>
          </div>
          <textarea
            placeholder="Notes (optional)"
            value={feedbackNotes}
            onChange={(e) => setFeedbackNotes(e.target.value)}
            className="w-full text-sm border border-gray-300 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500 mb-3"
            rows={2}
          />
          <div className="flex gap-2">
            <button
              onClick={() => feedbackMutation.mutate({ label: feedbackLabel, notes: feedbackNotes })}
              disabled={feedbackMutation.isPending}
              className="btn-primary text-sm"
            >
              Submit
            </button>
            <button onClick={() => setShowFeedback(false)} className="btn-secondary text-sm">Cancel</button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Violations */}
        <div className="lg:col-span-2">
          <div className="card p-5 mb-5">
            <h2 className="text-sm font-semibold text-gray-700 mb-1">Summary</h2>
            {audit.summary ? (
              <p className="text-sm text-gray-700">{audit.summary}</p>
            ) : (
              <p className="text-sm text-gray-400 italic">No summary available</p>
            )}
          </div>

          <div className="card p-5">
            <h2 className="text-sm font-semibold text-gray-700 mb-4">
              Violations ({audit.violations.length})
            </h2>
            {audit.violations.length === 0 ? (
              <div className="text-center py-8 text-gray-400 text-sm">No violations detected</div>
            ) : (
              <div className="space-y-4">
                {audit.violations.map((v) => {
                  const borderColor =
                    v.severity === 'CRITICAL' ? 'border-red-300 bg-red-50' :
                    v.severity === 'HIGH' ? 'border-orange-300 bg-orange-50' :
                    v.severity === 'MEDIUM' ? 'border-amber-300 bg-amber-50' : 'border-blue-300 bg-blue-50'
                  return (
                    <div key={v.id} className={`border rounded-lg p-4 ${borderColor}`}>
                      <div className="flex items-start justify-between gap-2 mb-2">
                        <div className="flex items-center gap-2">
                          <AlertCircle className={`w-4 h-4 ${v.severity === 'CRITICAL' ? 'text-red-600' : 'text-orange-600'}`} />
                          <span className="text-sm font-semibold">{v.policy_code}</span>
                        </div>
                        <div className="flex gap-2">
                          <Badge value={v.severity} />
                          {v.is_uncertain && <span className="text-xs text-yellow-700 bg-yellow-100 px-2 py-0.5 rounded-full">Uncertain</span>}
                        </div>
                      </div>
                      <p className="text-sm text-gray-700 mb-2">{v.explanation}</p>
                      <div className="text-xs text-gray-500 flex gap-3 mb-2">
                        <span>Method: {v.detection_method}</span>
                        <span>Confidence: {(v.confidence * 100).toFixed(0)}%</span>
                      </div>
                      {v.evidence.length > 0 && (
                        <div className="bg-white border border-gray-200 rounded p-3 text-sm font-mono text-gray-800">
                          "{v.evidence[0].exact_content}"
                          {v.evidence[0].matched_pattern && (
                            <div className="text-xs text-gray-400 mt-1">Pattern: {v.evidence[0].matched_pattern}</div>
                          )}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>

        {/* Right panel */}
        <div className="space-y-5">
          <div className="card p-5">
            <h3 className="text-sm font-semibold text-gray-700 mb-3">Risk Metrics</h3>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-500">Score</span>
                <span className="font-bold text-gray-900">{audit.risk_score.toFixed(1)} / 100</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Band</span>
                <Badge value={audit.risk_band} />
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Critical</span>
                <span className={audit.has_critical_violation ? 'text-red-600 font-semibold' : 'text-gray-400'}>
                  {audit.has_critical_violation ? 'YES' : 'No'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Uncertain</span>
                <span className={audit.is_uncertain ? 'text-yellow-600' : 'text-gray-400'}>
                  {audit.is_uncertain ? 'Yes' : 'No'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Scorer v</span>
                <span className="text-gray-600">{audit.scoring_version}</span>
              </div>
            </div>
          </div>

          {audit.score_breakdown?.contributions?.length > 0 && (
            <div className="card p-5">
              <h3 className="text-sm font-semibold text-gray-700 mb-3">Score Contributions</h3>
              <div className="space-y-2">
                {audit.score_breakdown.contributions.map((c, i) => (
                  <div key={i} className="text-xs border-b border-gray-100 pb-1 last:border-0">
                    <div className="flex justify-between font-medium text-gray-700">
                      <span>{c.policy_code}</span>
                      <span className="text-blue-600">+{c.contribution.toFixed(1)}</span>
                    </div>
                    <div className="text-gray-400">{c.weight} × {(c.confidence * 100).toFixed(0)}%</div>
                  </div>
                ))}
                <div className="pt-1 flex justify-between text-sm font-bold text-gray-900">
                  <span>Total</span>
                  <span>{audit.risk_score.toFixed(1)}</span>
                </div>
              </div>
            </div>
          )}

          {/* Feedback history */}
          {audit.feedback && audit.feedback.length > 0 && (
            <div className="card p-5">
              <h3 className="text-sm font-semibold text-gray-700 mb-3">Reviewer Feedback</h3>
              <div className="space-y-2">
                {audit.feedback.map((f) => (
                  <div key={f.id} className="text-xs border-b border-gray-100 pb-2 last:border-0">
                    <Badge value={f.label} />
                    {f.notes && <p className="text-gray-600 mt-1">{f.notes}</p>}
                    <p className="text-gray-400 mt-0.5">{new Date(f.created_at).toLocaleString()}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
