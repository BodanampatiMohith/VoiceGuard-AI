import type { ReactNode } from 'react'

interface StatCardProps {
  title: string
  value: string | number
  icon: ReactNode
  iconBg?: string
  trend?: string
  trendColor?: string
}

export default function StatCard({ title, value, icon, iconBg = 'bg-blue-50', trend, trendColor = 'text-gray-500' }: StatCardProps) {
  return (
    <div className="card p-5">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm text-gray-500 font-medium">{title}</p>
          <p className="text-2xl font-bold text-gray-900 mt-1">{value}</p>
          {trend && <p className={`text-xs mt-1 ${trendColor}`}>{trend}</p>}
        </div>
        <div className={`p-2.5 rounded-lg ${iconBg}`}>{icon}</div>
      </div>
    </div>
  )
}
