import { useCallback, useEffect, useState } from 'react';
import { Clock, Plus, RefreshCw, Send, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client.js';
import { AddTriggerModal } from '../components/AddTriggerModal.jsx';
import { StatusBadge } from '../components/StatusBadge.jsx';
import { TemplateModal } from '../components/TemplateModal.jsx';
import { TestSendModal } from '../components/TestSendModal.jsx';
import { useAuth } from '../context/AuthContext.jsx';

const CHANNELS = [
  { key: 'whatsapp', label: 'WhatsApp' },
  { key: 'email', label: 'Email' },
  { key: 'web_push', label: 'Web Push' },
];

export function AdminMatrixPage() {
  const { user } = useAuth();
  const [triggers, setTriggers] = useState([]);
  const [providers, setProviders] = useState(null);
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState(null);
  const [syncingId, setSyncingId] = useState(null);
  const [checkingInactive, setCheckingInactive] = useState(false);

  const [editorState, setEditorState] = useState(null);
  const [testState, setTestState] = useState(null);
  const [showAddTrigger, setShowAddTrigger] = useState(false);

  const loadMatrix = useCallback(async () => {
    try {
      const data = await apiRequest('/admin/triggers/');
      setTriggers(data.triggers || []);
      setProviders(data.providers || null);
    } catch (err) {
      setBanner({ type: 'error', text: err.message });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMatrix();
  }, [loadMatrix]);

  const handleToggle = async (template) => {
    try {
      const updated = await apiRequest(`/admin/templates/${template.id}/toggle/`, {
        method: 'PATCH',
        body: { is_enabled: !template.is_enabled },
      });
      setTriggers((prev) =>
        prev.map((row) =>
          row.id === template.trigger
            ? { ...row, channels: { ...row.channels, [template.channel]: updated } }
            : row,
        ),
      );
    } catch (err) {
      setBanner({ type: 'error', text: err.message });
    }
  };

  const handleSync = async (template) => {
    setSyncingId(template.id);
    setBanner(null);
    try {
      const res = await apiRequest(`/admin/templates/${template.id}/sync/`, {
        method: 'POST',
        body: { push: !template.provider_template_id },
      });
      setBanner({
        type: res.sync_ok ? 'success' : 'warning',
        text: res.sync_ok
          ? `Synced ${template.provider_template_name}: ${res.template.approval_status}`
          : res.sync_error || 'Sync failed.',
      });
      await loadMatrix();
    } catch (err) {
      setBanner({ type: 'error', text: err.message });
    } finally {
      setSyncingId(null);
    }
  };

  const handleDeleteTrigger = async (trigger) => {
    try {
      await apiRequest(`/admin/triggers/${trigger.id}/`, { method: 'DELETE' });
      setTriggers((prev) => prev.filter((t) => t.id !== trigger.id));
    } catch (err) {
      setBanner({ type: 'error', text: err.message });
    }
  };

  const handleRunInactivity = async () => {
    setCheckingInactive(true);
    setBanner(null);
    try {
      const res = await apiRequest('/admin/triggers/run-inactivity/', { method: 'POST' });
      setBanner({
        type: 'success',
        text: `Inactivity check ran: ${res.inactive_1d} user(s) for 1 day, ${res.inactive_7d} user(s) for 1 week.`,
      });
    } catch (err) {
      setBanner({ type: 'error', text: err.message });
    } finally {
      setCheckingInactive(false);
    }
  };

  const providerPill = (label, ok) => (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
        ok
          ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
          : 'border-slate-200 bg-white text-slate-500'
      }`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${ok ? 'bg-emerald-500' : 'bg-slate-300'}`} />
      {label}
    </span>
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            Notification Settings
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage templates, toggles, syncing, and test sends for all channels from one table.
          </p>
          {providers && (
            <div className="mt-2.5 flex flex-wrap items-center gap-2">
              {providerPill('WhatsApp API', providers.whatsapp?.configured)}
              {providerPill(
                `Email (${providers.email?.provider || 'brevo'})`,
                providers.email?.configured,
              )}
              {providerPill('OneSignal Web Push', providers.web_push?.configured)}
              {providers.dry_run && (
                <span className="rounded-full border border-sky-200 bg-sky-50 px-2.5 py-0.5 text-[11px] font-medium text-sky-700">
                  Dry run active
                </span>
              )}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleRunInactivity}
            disabled={checkingInactive}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <Clock className="h-3.5 w-3.5" />
            {checkingInactive ? 'Checking...' : 'Run inactivity check'}
          </button>
          <button
            type="button"
            onClick={() => setShowAddTrigger(true)}
            className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            <Plus className="h-3.5 w-3.5" />
            Add trigger
          </button>
        </div>
      </div>

      {banner && (
        <div
          className={`flex items-center justify-between rounded-lg border px-4 py-2.5 text-xs ${
            banner.type === 'success'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : banner.type === 'warning'
                ? 'border-amber-200 bg-amber-50 text-amber-800'
                : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          <span>{banner.text}</span>
          <button type="button" onClick={() => setBanner(null)} className="ml-4 font-medium underline">
            Dismiss
          </button>
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] border-collapse text-left">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                <th className="w-60 px-4 py-3">Trigger</th>
                {CHANNELS.map((ch) => (
                  <th key={ch.key} className="border-l border-slate-200 px-4 py-3">
                    {ch.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {loading ? (
                <tr>
                  <td colSpan={4} className="px-4 py-10 text-center text-sm text-slate-400">
                    Loading notification matrix...
                  </td>
                </tr>
              ) : (
                triggers.map((trigger) => (
                  <tr key={trigger.id} className="align-top">
                    <td className="px-4 py-4">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="text-sm font-semibold text-slate-900">{trigger.name}</div>
                          <div className="mt-0.5 font-mono text-[11px] text-slate-400">
                            {trigger.key}
                          </div>
                        </div>
                        {!trigger.is_system && (
                          <button
                            type="button"
                            onClick={() => handleDeleteTrigger(trigger)}
                            className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                            title="Delete custom trigger"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                      {trigger.description && (
                        <p className="mt-1.5 text-xs leading-relaxed text-slate-500">
                          {trigger.description}
                        </p>
                      )}
                    </td>

                    {CHANNELS.map((ch) => {
                      const tpl = trigger.channels?.[ch.key];
                      return (
                        <td
                          key={ch.key}
                          className="border-l border-slate-200 px-4 py-4 align-top"
                        >
                          {!tpl ? (
                            <div className="flex h-full min-h-[88px] flex-col items-start justify-center rounded-lg border border-dashed border-slate-200 bg-slate-50/70 p-3">
                              <span className="text-xs text-slate-400">No template yet</span>
                              <button
                                type="button"
                                onClick={() =>
                                  setEditorState({ trigger, channel: ch.key, existing: null })
                                }
                                className="mt-2 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                              >
                                Create template
                              </button>
                            </div>
                          ) : (
                            <div
                              className={`flex min-h-[88px] flex-col justify-between rounded-lg border p-3 transition-colors ${
                                tpl.is_enabled
                                  ? 'border-slate-200 bg-white'
                                  : 'border-slate-200 bg-slate-50 opacity-75'
                              }`}
                            >
                              <div>
                                <div className="flex items-center justify-between gap-2">
                                  <StatusBadge status={tpl.approval_status} />

                                  <button
                                    type="button"
                                    role="switch"
                                    aria-checked={tpl.is_enabled}
                                    onClick={() => handleToggle(tpl)}
                                    className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full transition-colors ${
                                      tpl.is_enabled ? 'bg-teal-700' : 'bg-slate-300'
                                    }`}
                                    title={tpl.is_enabled ? 'Turn off' : 'Turn on'}
                                  >
                                    <span
                                      className={`inline-block h-3.5 w-3.5 rounded-full bg-white shadow transition-transform ${
                                        tpl.is_enabled ? 'translate-x-4.5' : 'translate-x-1'
                                      }`}
                                    />
                                  </button>
                                </div>

                                {tpl.title && (
                                  <div className="mt-2 truncate text-xs font-semibold text-slate-800">
                                    {tpl.title}
                                  </div>
                                )}
                                <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-600">
                                  {tpl.body}
                                </p>
                                {tpl.provider_error && (
                                  <p
                                    className="mt-1.5 line-clamp-1 text-[11px] text-amber-700"
                                    title={tpl.provider_error}
                                  >
                                    {tpl.provider_error}
                                  </p>
                                )}
                              </div>

                              <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2.5">
                                <button
                                  type="button"
                                  onClick={() =>
                                    setEditorState({ trigger, channel: ch.key, existing: tpl })
                                  }
                                  className="rounded border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                                >
                                  Edit
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setTestState({ trigger, template: tpl })}
                                  className="inline-flex items-center gap-1 rounded border border-teal-200 bg-teal-50 px-2 py-1 text-[11px] font-medium text-teal-800 hover:bg-teal-100"
                                >
                                  <Send className="h-3 w-3" />
                                  Test
                                </button>
                                {ch.key === 'whatsapp' && (
                                  <button
                                    type="button"
                                    onClick={() => handleSync(tpl)}
                                    disabled={syncingId === tpl.id}
                                    className="inline-flex items-center gap-1 rounded border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-60"
                                  >
                                    <RefreshCw
                                      className={`h-3 w-3 ${syncingId === tpl.id ? 'animate-spin' : ''}`}
                                    />
                                    Sync
                                  </button>
                                )}
                              </div>
                            </div>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {editorState && (
        <TemplateModal
          trigger={editorState.trigger}
          channel={editorState.channel}
          existing={editorState.existing}
          onClose={() => setEditorState(null)}
          onSaved={async (res) => {
            setEditorState(null);
            setBanner({
              type: res.sync_ok ? 'success' : 'warning',
              text: res.sync_ok
                ? `Saved ${res.template.channel.replace('_', ' ')} template for ${res.template.trigger_name}.`
                : `Template saved locally. Provider note: ${res.sync_error}`,
            });
            await loadMatrix();
          }}
        />
      )}

      {testState && (
        <TestSendModal
          trigger={testState.trigger}
          template={testState.template}
          user={user}
          onClose={() => setTestState(null)}
        />
      )}

      {showAddTrigger && (
        <AddTriggerModal
          onClose={() => setShowAddTrigger(false)}
          onCreated={async (created) => {
            setShowAddTrigger(false);
            setBanner({ type: 'success', text: `Added trigger "${created.name}".` });
            await loadMatrix();
          }}
        />
      )}
    </div>
  );
}
