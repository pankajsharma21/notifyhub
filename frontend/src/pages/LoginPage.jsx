import { useState } from 'react';
import { Bell } from 'lucide-react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import { StatusBadge } from '../components/StatusBadge.jsx';

export function LoginPage() {
  const { user, loading, login, lastTriggerNotice, clearTriggerNotice } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (!loading && user) {
    return <Navigate to={user.is_staff ? '/admin/notifications' : '/'} replace />;
  }

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const data = await login(email, password);
      if (data.user?.is_staff) {
        navigate('/admin/notifications');
      } else {
        navigate('/');
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-700 text-white">
            <Bell className="h-4.5 w-4.5" />
          </span>
          <div>
            <h1 className="text-base font-semibold tracking-tight text-slate-900">NotifyHub</h1>
            <p className="text-xs text-slate-500">Multi-channel notification console</p>
          </div>
        </div>

        {lastTriggerNotice && (
          <div className="mb-4 rounded-lg border border-slate-200 bg-white p-3 text-xs shadow-xs">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="font-medium text-slate-800">{lastTriggerNotice.label}</span>
              <button
                type="button"
                onClick={clearTriggerNotice}
                className="text-slate-400 hover:text-slate-600"
              >
                Dismiss
              </button>
            </div>
            <div className="flex flex-wrap gap-2">
              {lastTriggerNotice.logs.map((log) => (
                <span key={`${log.channel}-${log.id}`} className="inline-flex items-center gap-1 text-slate-600">
                  <span className="capitalize">{log.channel.replace('_', ' ')}</span>
                  <StatusBadge status={log.status} />
                </span>
              ))}
            </div>
          </div>
        )}

        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-lg font-semibold text-slate-900">Sign in</h2>
          <p className="mt-1 text-xs text-slate-500">
            Signing in fires the configured Login trigger across active channels.
          </p>

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            {error && (
              <div className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                {error}
              </div>
            )}

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@example.com"
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/15"
              />
            </div>

            <div>
              <div className="mb-1 flex items-center justify-between">
                <label className="text-xs font-medium text-slate-700">Password</label>
                <Link to="/forgot-password" className="text-xs font-medium text-teal-700 hover:underline">
                  Forgot password?
                </Link>
              </div>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/15"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-slate-800 disabled:opacity-60"
            >
              {submitting ? 'Signing in...' : 'Sign in'}
            </button>
          </form>

          <p className="mt-4 text-center text-xs text-slate-500">
            New here?{' '}
            <Link to="/register" className="font-medium text-teal-700 hover:underline">
              Create an account
            </Link>
          </p>
        </div>

        <div className="mt-4 rounded-lg border border-slate-200 bg-slate-100/70 px-3.5 py-2.5 text-[11px] text-slate-600">
          <div className="font-medium text-slate-700">Demo accounts (from seed_defaults)</div>
          <div className="mt-1 space-y-0.5 tabular-nums">
            <div>Admin: admin@example.com / ChangeMe@123</div>
            <div>User: user@example.com / DemoUser@123</div>
          </div>
        </div>
      </div>
    </div>
  );
}
