import { useMemo, useState } from 'react';
import { X } from 'lucide-react';
import { apiRequest } from '../api/client.js';

const CHANNEL_TITLES = {
  whatsapp: 'WhatsApp Template',
  email: 'Email Template',
  web_push: 'Web Push Template',
};

const SAMPLE_PREVIEW = {
  user_name: 'Pankaj',
  user_email: 'pankaj@example.com',
  phone: '+919876543210',
  app_name: 'NotifyHub',
  login_time: '20 Dec 2026, 08:30 PM',
  logout_time: '20 Dec 2026, 09:00 PM',
  days_inactive: '7',
  order_id: 'ORD-A1B2C3D4',
  item_name: 'Acoustic Band Booking',
  amount: 'INR 25000.00',
  reset_url: 'https://example.com/reset-password?token=demo',
  expiry_minutes: '30',
};

function findPositionalTokens(text) {
  const regex = /\{\{\s*(\d+)\s*\}\}/g;
  const set = new Set();
  let match = regex.exec(text || '');
  while (match) {
    set.add(match[1]);
    match = regex.exec(text || '');
  }
  return Array.from(set).sort((a, b) => Number(a) - Number(b));
}

function previewText(text, variableMappings) {
  if (!text) return '';
  return text.replace(/\{\{\s*([a-zA-Z0-9_]+)\s*\}\}/g, (_whole, token) => {
    const key = /^\d+$/.test(token) ? variableMappings[token] || token : token;
    return SAMPLE_PREVIEW[key] || `[${key}]`;
  });
}

export function TemplateModal({ trigger, channel, existing, onClose, onSaved }) {
  const [providerTemplateName, setProviderTemplateName] = useState(
    existing?.provider_template_name || `${trigger.key}_whatsapp`,
  );
  const [category, setCategory] = useState(existing?.category || 'UTILITY');
  const [language, setLanguage] = useState(existing?.language || 'en_US');
  const [title, setTitle] = useState(existing?.title || '');
  const [body, setBody] = useState(existing?.body || '');
  const [footer, setFooter] = useState(existing?.footer || '');
  const [actionUrl, setActionUrl] = useState(existing?.action_url || '');
  const [isEnabled, setIsEnabled] = useState(existing ? existing.is_enabled : true);
  const [webEnabled, setWebEnabled] = useState(existing ? existing.web_enabled : true);
  const [iosEnabled, setIosEnabled] = useState(existing ? existing.ios_enabled : false);
  const [androidEnabled, setAndroidEnabled] = useState(existing ? existing.android_enabled : false);
  const [variableMappings, setVariableMappings] = useState(existing?.variable_mappings || {});
  const [syncToProvider, setSyncToProvider] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const availableVars = trigger.available_variables?.length
    ? trigger.available_variables
    : ['user_name', 'user_email', 'app_name'];

  const positionalIndices = useMemo(() => {
    if (channel !== 'whatsapp') return [];
    return findPositionalTokens(`${title} ${body}`);
  }, [channel, title, body]);

  const handleInsertVar = (varName) => {
    if (channel === 'whatsapp') {
      const nextIndex = positionalIndices.length
        ? Math.max(...positionalIndices.map(Number)) + 1
        : 1;
      setBody((prev) => `${prev}${prev && !prev.endsWith(' ') ? ' ' : ''}{{${nextIndex}}}`);
      setVariableMappings((prev) => ({ ...prev, [String(nextIndex)]: varName }));
    } else {
      setBody((prev) => `${prev}{{${varName}}}`);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setSaving(true);
    try {
      const cleanedMappings =
        channel === 'whatsapp'
          ? Object.fromEntries(
              positionalIndices
                .filter((idx) => variableMappings[idx])
                .map((idx) => [idx, variableMappings[idx]]),
            )
          : variableMappings;
      const res = await apiRequest('/admin/templates/', {
        method: 'POST',
        body: {
          trigger: trigger.id,
          channel,
          is_enabled: isEnabled,
          provider_template_name: channel === 'whatsapp' ? providerTemplateName : '',
          category,
          language,
          title,
          body,
          footer,
          action_url: channel === 'web_push' ? actionUrl : '',
          web_enabled: channel === 'web_push' ? webEnabled : true,
          ios_enabled: channel === 'web_push' ? iosEnabled : false,
          android_enabled: channel === 'web_push' ? androidEnabled : false,
          variable_mappings: cleanedMappings,
          sync_to_provider: syncToProvider,
        },
      });
      onSaved(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              {existing ? 'Edit' : 'Create'} {CHANNEL_TITLES[channel]}
            </h3>
            <p className="text-xs text-slate-500">
              Trigger: <span className="font-medium text-slate-700">{trigger.name}</span> ({trigger.key})
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 px-5 py-4">
          {error && (
            <div className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          {channel === 'whatsapp' && (
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="sm:col-span-1">
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Meta template name
                </label>
                <input
                  type="text"
                  required
                  value={providerTemplateName}
                  onChange={(e) => setProviderTemplateName(e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, '_'))}
                  className="w-full rounded-md border border-slate-300 px-2.5 py-1.5 font-mono text-xs outline-none focus:border-teal-600"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Category</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs outline-none focus:border-teal-600"
                >
                  <option value="UTILITY">Utility</option>
                  <option value="MARKETING">Marketing</option>
                  <option value="AUTHENTICATION">Authentication</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Language</label>
                <input
                  type="text"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                  className="w-full rounded-md border border-slate-300 px-2.5 py-1.5 font-mono text-xs outline-none focus:border-teal-600"
                />
              </div>
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {channel === 'email'
                ? 'Subject'
                : channel === 'web_push'
                  ? 'Notification title'
                  : 'Optional text header'}
            </label>
            <input
              type="text"
              required={channel !== 'whatsapp'}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={
                channel === 'email'
                  ? 'You logged in successfully'
                  : channel === 'web_push'
                    ? 'Welcome back!'
                    : 'Leave blank if no header'
              }
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/15"
            />
          </div>

          <div>
            <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
              <label className="text-xs font-medium text-slate-700">Message body</label>
              <div className="flex flex-wrap gap-1">
                {availableVars.map((v) => (
                  <button
                    key={v}
                    type="button"
                    onClick={() => handleInsertVar(v)}
                    className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[10px] text-slate-600 hover:border-teal-400 hover:bg-teal-50 hover:text-teal-800"
                  >
                    + {v}
                  </button>
                ))}
              </div>
            </div>
            <textarea
              required
              rows={4}
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder={
                channel === 'whatsapp'
                  ? 'Welcome back, {{1}}! You signed in at {{2}}.'
                  : 'Hi {{user_name}}, ...'
              }
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/15"
            />
          </div>

          {channel === 'whatsapp' && (
            <>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Optional footer
                </label>
                <input
                  type="text"
                  value={footer}
                  onChange={(e) => setFooter(e.target.value)}
                  className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-teal-600"
                />
              </div>

              {positionalIndices.length > 0 && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="mb-2 text-xs font-medium text-slate-700">
                    WhatsApp variable mappings
                  </div>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {positionalIndices.map((idx) => (
                      <div key={idx} className="flex items-center gap-2">
                        <span className="w-12 rounded bg-white px-2 py-1 text-center font-mono text-xs text-slate-700 ring-1 ring-slate-200">
                          {`{{${idx}}}`}
                        </span>
                        <select
                          value={variableMappings[idx] || ''}
                          onChange={(e) =>
                            setVariableMappings((prev) => ({ ...prev, [idx]: e.target.value }))
                          }
                          className="flex-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-xs outline-none focus:border-teal-600"
                        >
                          <option value="">Select variable</option>
                          {availableVars.map((v) => (
                            <option key={v} value={v}>
                              {v}
                            </option>
                          ))}
                        </select>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}

          {channel === 'web_push' && (
            <div className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Click URL <span className="font-normal text-slate-400">(optional)</span>
                </label>
                <input
                  type="url"
                  value={actionUrl}
                  onChange={(e) => setActionUrl(e.target.value)}
                  placeholder="https://your-app.vercel.app"
                  className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-teal-600"
                />
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="mb-2 text-xs font-medium text-slate-700">Target platforms</div>
                <div className="flex flex-wrap gap-4 text-xs">
                  <label className="flex items-center gap-1.5 font-medium text-slate-800">
                    <input
                      type="checkbox"
                      checked={webEnabled}
                      onChange={(e) => setWebEnabled(e.target.checked)}
                      className="rounded border-slate-300 text-teal-700"
                    />
                    Web Push (browser)
                  </label>
                  <label className="flex items-center gap-1.5 text-slate-500">
                    <input
                      type="checkbox"
                      checked={iosEnabled}
                      onChange={(e) => setIosEnabled(e.target.checked)}
                      className="rounded border-slate-300"
                    />
                    iOS (keep off)
                  </label>
                  <label className="flex items-center gap-1.5 text-slate-500">
                    <input
                      type="checkbox"
                      checked={androidEnabled}
                      onChange={(e) => setAndroidEnabled(e.target.checked)}
                      className="rounded border-slate-300"
                    />
                    Android (keep off)
                  </label>
                </div>
              </div>
            </div>
          )}

          <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
            <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Preview (sample data)
            </div>
            {title && (
              <div className="text-xs font-semibold text-slate-900">
                {previewText(title, variableMappings)}
              </div>
            )}
            <div className="mt-0.5 whitespace-pre-wrap text-xs text-slate-700">
              {previewText(body, variableMappings) || 'Type your message body to preview it here.'}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
            <div className="flex flex-wrap items-center gap-4 text-xs">
              <label className="flex items-center gap-1.5 font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={isEnabled}
                  onChange={(e) => setIsEnabled(e.target.checked)}
                  className="rounded border-slate-300 text-teal-700"
                />
                Channel enabled
              </label>
              {channel !== 'email' && (
                <label className="flex items-center gap-1.5 text-slate-600">
                  <input
                    type="checkbox"
                    checked={syncToProvider}
                    onChange={(e) => setSyncToProvider(e.target.checked)}
                    className="rounded border-slate-300 text-teal-700"
                  />
                  Push to {channel === 'whatsapp' ? 'Meta' : 'OneSignal'} on save
                </label>
              )}
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-md border border-slate-300 px-3.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="rounded-md bg-slate-900 px-4 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
              >
                {saving ? 'Saving...' : 'Save template'}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
