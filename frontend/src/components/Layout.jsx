import { Bell, LogOut, X } from 'lucide-react';
import { NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import { StatusBadge } from './StatusBadge.jsx';

const CHANNEL_LABEL = {
  whatsapp: 'WhatsApp',
  email: 'Email',
  web_push: 'Web Push',
};

export function Layout({ children }) {
  const { user, logout, lastTriggerNotice, clearTriggerNotice } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const navClass = ({ isActive }) =>
    `rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
      isActive
        ? 'bg-slate-900 text-white'
        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
    }`;

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-15 max-w-7xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-6">
            <NavLink to="/" className="flex items-center gap-2 text-slate-900">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-700 text-white">
                <Bell className="h-4 w-4" />
              </span>
              <span className="text-sm font-semibold tracking-tight">NotifyHub</span>
            </NavLink>

            <nav className="hidden items-center gap-1 sm:flex">
              <NavLink to="/" end className={navClass}>
                Dashboard
              </NavLink>
              {user?.is_staff && (
                <>
                  <NavLink to="/admin/notifications" className={navClass}>
                    Notification Settings
                  </NavLink>
                  <NavLink to="/admin/logs" className={navClass}>
                    Delivery Logs
                  </NavLink>
                </>
              )}
            </nav>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <div className="text-xs font-medium text-slate-900">{user?.full_name}</div>
              <div className="text-[11px] text-slate-500">
                {user?.is_staff ? 'Admin' : 'Member'} · {user?.email}
              </div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" />
              Log out
            </button>
          </div>
        </div>

        {user?.is_staff && (
          <nav className="flex items-center gap-1 overflow-x-auto border-t border-slate-100 px-4 py-2 sm:hidden">
            <NavLink to="/" end className={navClass}>
              Dashboard
            </NavLink>
            <NavLink to="/admin/notifications" className={navClass}>
              Notification Settings
            </NavLink>
            <NavLink to="/admin/logs" className={navClass}>
              Logs
            </NavLink>
          </nav>
        )}
      </header>

      {lastTriggerNotice && (
        <div className="mx-auto mt-4 max-w-7xl px-4 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-teal-200 bg-teal-50/70 px-4 py-2.5 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-teal-900">{lastTriggerNotice.label}:</span>
              {lastTriggerNotice.logs.map((item) => (
                <span key={`${item.channel}-${item.id}`} className="inline-flex items-center gap-1.5 text-slate-700">
                  <span>{CHANNEL_LABEL[item.channel] || item.channel}</span>
                  <StatusBadge status={item.status} />
                </span>
              ))}
            </div>
            <button
              type="button"
              onClick={clearTriggerNotice}
              className="rounded p-1 text-teal-700 hover:bg-teal-100"
              aria-label="Dismiss notification summary"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">{children}</main>
    </div>
  );
}
