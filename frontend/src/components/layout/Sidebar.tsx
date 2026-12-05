import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard, Phone, ClipboardList, AlertTriangle,
  Shield, BarChart3, Users, Settings, LogOut, ShieldCheck, Activity,
} from 'lucide-react'
import type { User } from '../../types'

interface SidebarProps {
  user: User | null
  onLogout: () => void
}

const navItems = [
  { to: '/', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/calls', icon: Phone, label: 'Calls' },
  { to: '/audits', icon: ClipboardList, label: 'Audits' },
  { to: '/alerts', icon: AlertTriangle, label: 'Alerts' },
  { to: '/policies', icon: Shield, label: 'Policies' },
  { to: '/agents', icon: Activity, label: 'Agent Scorecards' },
]

const adminItems = [
  { to: '/users', icon: Users, label: 'Users' },
]

export default function Sidebar({ user, onLogout }: SidebarProps) {
  return (
    <aside className="flex flex-col w-64 bg-navy-900 text-white min-h-screen flex-shrink-0">
      {/* Logo */}
      <div className="flex items-center gap-3 px-6 py-5 border-b border-navy-700">
        <ShieldCheck className="w-8 h-8 text-blue-400 flex-shrink-0" />
        <div>
          <div className="font-bold text-white text-lg leading-tight">VoiceGuard</div>
          <div className="text-xs text-gray-400">Safety Platform</div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        <div className="text-xs font-semibold text-gray-500 uppercase tracking-wider px-3 mb-2">
          Main
        </div>
        {navItems.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-blue-600 text-white'
                  : 'text-gray-300 hover:bg-navy-700 hover:text-white'
              }`
            }
          >
            <Icon className="w-4 h-4 flex-shrink-0" />
            {label}
          </NavLink>
        ))}

        {user?.role === 'ADMIN' && (
          <>
            <div className="text-xs font-semibold text-gray-500 uppercase tracking-wider px-3 mt-4 mb-2">
              Admin
            </div>
            {adminItems.map(({ to, icon: Icon, label }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-blue-600 text-white'
                      : 'text-gray-300 hover:bg-navy-700 hover:text-white'
                  }`
                }
              >
                <Icon className="w-4 h-4 flex-shrink-0" />
                {label}
              </NavLink>
            ))}
          </>
        )}
      </nav>

      {/* User info + logout */}
      <div className="px-4 py-4 border-t border-navy-700">
        <div className="flex items-center gap-3 mb-3">
          <div className="w-8 h-8 rounded-full bg-blue-600 flex items-center justify-center text-sm font-bold flex-shrink-0">
            {user?.username?.charAt(0)?.toUpperCase() ?? '?'}
          </div>
          <div className="min-w-0">
            <div className="text-sm font-medium text-white truncate">{user?.username}</div>
            <div className="text-xs text-gray-400 truncate">{user?.role?.replace('_', ' ')}</div>
          </div>
        </div>
        <button
          onClick={onLogout}
          className="flex items-center gap-2 w-full text-sm text-gray-400 hover:text-white px-2 py-1.5 rounded hover:bg-navy-700 transition-colors"
        >
          <LogOut className="w-4 h-4" />
          Sign out
        </button>
      </div>
    </aside>
  )
}
