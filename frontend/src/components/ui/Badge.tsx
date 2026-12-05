import type { Severity, RiskBand, CallStatus, AuditStatus, AlertStatus } from '../../types'

type BadgeVariant = Severity | RiskBand | CallStatus | AuditStatus | AlertStatus | string

const variantMap: Record<string, string> = {
  CRITICAL: 'bg-red-100 text-red-800',
  HIGH: 'bg-orange-100 text-orange-800',
  MEDIUM: 'bg-amber-100 text-amber-800',
  LOW: 'bg-blue-100 text-blue-800',
  SAFE: 'bg-green-100 text-green-800',
  COMPLETED: 'bg-green-100 text-green-800',
  OPEN: 'bg-red-100 text-red-800',
  ACKNOWLEDGED: 'bg-amber-100 text-amber-800',
  INVESTIGATING: 'bg-purple-100 text-purple-800',
  RESOLVED: 'bg-green-100 text-green-800',
  CLOSED: 'bg-gray-100 text-gray-700',
  FAILED: 'bg-red-100 text-red-800',
  PENDING: 'bg-gray-100 text-gray-700',
  RUNNING: 'bg-blue-100 text-blue-800',
  UNCERTAIN: 'bg-yellow-100 text-yellow-800',
  QUEUED: 'bg-indigo-100 text-indigo-800',
  REQUIRES_REVIEW: 'bg-orange-100 text-orange-800',
  RECEIVED: 'bg-gray-100 text-gray-700',
  PROCESSING: 'bg-blue-100 text-blue-800',
}

interface BadgeProps {
  value: BadgeVariant
  className?: string
}

export default function Badge({ value, className = '' }: BadgeProps) {
  const color = variantMap[value] ?? 'bg-gray-100 text-gray-700'
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${color} ${className}`}>
      {value.replace(/_/g, ' ')}
    </span>
  )
}
