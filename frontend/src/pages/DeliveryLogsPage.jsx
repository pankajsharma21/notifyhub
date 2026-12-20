import { useCallback, useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { apiRequest } from '../api/client.js';
import { StatusBadge } from '../components/StatusBadge.jsx';

export function DeliveryLogsPage() {
  const [logs, setLogs] = useState([]);
  const [channel, setChannel] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [loading, setLoading] = useState(true);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (channel) params.set('channel', channel);
      if (statusFilter) params.set('status', statusFilter);
      if (typeFilter) params.set('is_test', typeFilter);
      const query = params.toString();
      const data = await apiRequest(`/admin/logs/${query ? `?${query}` : ''}`);
      setLogs(data);
    } catch (err) {
      console.error('Failed to load logs:', err);
    } finally {
      setLoading(false);
    }
  }, [channel, statusFilter, typeFilter]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">Delivery Logs</h1>
          <p className="mt-1 text-sm text-slate-500">
            Recent trigger executions and manual test sends across all three channels.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={channel}
            onChange={(e) => setChannel(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-teal-600"
          >
            <option value="">All channels</option>
            <option value="whatsapp">WhatsApp</option>
            <option value="email">Email</option>
            <option value="web_push">Web Push</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-teal-600"
          >
            <option value="">All statuses</option>
            <option value="SENT">Sent</option>
            <option value="SIMULATED">Simulated</option>
            <option value="FAILED">Failed</option>
            <option value="SKIPPED_DISABLED">Skipped (Off)</option>
            <option value="SKIPPED_MISSING_RECIPIENT">No recipient</option>
            <option value="SKIPPED_NOT_APPROVED">Not approved</option>
          </select>

          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-teal-600"
          >
            <option value="">All types</option>
            <option value="false">Live triggers</option>
            <option value="true">Test sends</option>
          </select>

          <button
            type="button"
            onClick={loadLogs}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3 font-medium">Trigger</th>
                <th className="px-4 py-3 font-medium">Channel</th>
                <th className="px-4 py-3 font-medium">Recipient</th>
                <th className="px-4 py-3 font-medium">Content / Error</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-400">
                    Loading logs...
                  </td>
                </tr>
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-400">
                    No matching logs yet.
                  </td>
                </tr>
              ) : (
                logs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{log.trigger_key}</div>
                      {log.is_test && (
                        <span className="text-[10px] font-medium uppercase text-slate-400">
                          Test send
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 capitalize text-slate-600">
                      {log.channel.replace('_', ' ')}
                    </td>
                    <td className="max-w-[180px] truncate px-4 py-3 font-mono text-[11px] text-slate-600">
                      {log.recipient || '—'}
                    </td>
                    <td className="max-w-sm px-4 py-3">
                      {log.rendered_title && (
                        <div className="truncate font-medium text-slate-800">{log.rendered_title}</div>
                      )}
                      {log.rendered_body && (
                        <div className="truncate text-slate-600">{log.rendered_body}</div>
                      )}
                      {log.provider_message_id && (
                        <div className="mt-0.5 truncate font-mono text-[10px] text-slate-400">
                          Ref: {log.provider_message_id}
                        </div>
                      )}
                      {log.error_message && (
                        <div className="mt-0.5 text-[11px] text-rose-600">{log.error_message}</div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={log.status} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 tabular-nums text-slate-500">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
