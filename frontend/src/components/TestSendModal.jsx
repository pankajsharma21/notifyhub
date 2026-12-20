import { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { apiRequest } from '../api/client.js';
import { StatusBadge } from './StatusBadge.jsx';

const RECIPIENT_LABEL = {
  whatsapp: 'Test WhatsApp number (E.164)',
  email: 'Test email address',
  web_push: 'OneSignal browser subscription ID',
};

const SAMPLE_DEFAULTS = {
  user_name: 'Pankaj',
  user_email: 'pankaj@example.com',
  login_time: '20 Dec 2026, 08:30 PM',
  logout_time: '20 Dec 2026, 09:00 PM',
  days_inactive: '7',
  order_id: 'ORD-TEST1234',
  item_name: 'Live Band Booking',
  amount: 'INR 25000.00',
  reset_url: 'https://example.com/reset-password?token=demo',
  expiry_minutes: '30',
};

export function TestSendModal({ trigger, template, user, onClose }) {
  const [recipient, setRecipient] = useState(
    template.channel === 'email'
      ? user?.email || ''
      : template.channel === 'whatsapp'
        ? user?.phone || ''
        : '',
  );
  const [useHelloWorld, setUseHelloWorld] = useState(false);
  const [samples, setSamples] = useState(() => {
    const initial = {};
    (trigger.available_variables || []).forEach((v) => {
      if (v !== 'app_name') {
        initial[v] = v === 'user_name' ? user?.full_name || 'Pankaj' : SAMPLE_DEFAULTS[v] || 'Sample';
      }
    });
    return initial;
  });
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (template.channel !== 'web_push') return;
    apiRequest('/push-subscriptions/')
      .then((subs) => {
        if (subs?.length && !recipient) {
          setRecipient(subs[0].subscription_id);
        }
      })
      .catch(() => {});
  }, [template.channel]);

  const handleSend = async (event) => {
    event.preventDefault();
    setError('');
    setResult(null);
    setSending(true);
    try {
      const log = await apiRequest(`/admin/templates/${template.id}/test/`, {
        method: 'POST',
        body: {
          recipient,
          sample_variables: samples,
          use_hello_world: template.channel === 'whatsapp' ? useHelloWorld : false,
        },
      });
      setResult(log);
    } catch (err) {
      setError(err.message);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Test send ({template.channel.replace('_', ' ')})
            </h3>
            <p className="text-xs text-slate-500">Trigger: {trigger.name}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSend} className="space-y-4 px-5 py-4">
          {error && (
            <div className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {RECIPIENT_LABEL[template.channel]}
            </label>
            <input
              type="text"
              required
              value={recipient}
              onChange={(e) => setRecipient(e.target.value)}
              placeholder={
                template.channel === 'whatsapp'
                  ? '+919876543210'
                  : template.channel === 'email'
                    ? 'you@example.com'
                    : 'Paste subscription ID from Dashboard'
              }
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm tabular-nums outline-none focus:border-teal-600"
            />
          </div>

          {template.channel === 'whatsapp' && (
            <label className="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={useHelloWorld}
                onChange={(e) => setUseHelloWorld(e.target.checked)}
                className="mt-0.5 rounded border-slate-300 text-teal-700"
              />
              <span>
                Send Meta&apos;s pre-approved <code className="font-mono">hello_world</code> template (useful to verify your sandbox token before custom template approval).
              </span>
            </label>
          )}

          {!useHelloWorld && Object.keys(samples).length > 0 && (
            <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="text-xs font-medium text-slate-700">Sample variables</div>
              <div className="grid gap-2 sm:grid-cols-2">
                {Object.entries(samples).map(([key, value]) => (
                  <div key={key}>
                    <label className="mb-0.5 block font-mono text-[10px] text-slate-500">{key}</label>
                    <input
                      type="text"
                      value={value}
                      onChange={(e) => setSamples((prev) => ({ ...prev, [key]: e.target.value }))}
                      className="w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs outline-none focus:border-teal-600"
                    />
                  </div>
                ))}
              </div>
            </div>
          )}

          {result && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-medium text-slate-800">Delivery result</span>
                <StatusBadge status={result.status} />
              </div>
              {result.provider_message_id && (
                <div className="mt-1 font-mono text-[11px] text-slate-500">
                  ID: {result.provider_message_id}
                </div>
              )}
              {result.error_message && (
                <div className="mt-1.5 text-rose-700">{result.error_message}</div>
              )}
            </div>
          )}

          <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3">
            <button
              type="button"
              onClick={onClose}
              className="rounded-md border border-slate-300 px-3.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={sending}
              className="rounded-md bg-teal-700 px-4 py-1.5 text-xs font-medium text-white hover:bg-teal-800 disabled:opacity-60"
            >
              {sending ? 'Sending...' : 'Send test'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
