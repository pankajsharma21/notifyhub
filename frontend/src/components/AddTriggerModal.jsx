import { useState } from 'react';
import { X } from 'lucide-react';
import { apiRequest } from '../api/client.js';

export function AddTriggerModal({ onClose, onCreated }) {
  const [name, setName] = useState('');
  const [key, setKey] = useState('');
  const [keyEdited, setKeyEdited] = useState(false);
  const [description, setDescription] = useState('');
  const [variablesText, setVariablesText] = useState('user_name, user_email, app_name');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const handleNameChange = (value) => {
    setName(value);
    if (!keyEdited) {
      setKey(
        value
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, '_')
          .replace(/^_|_$/g, ''),
      );
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setSaving(true);
    try {
      const available_variables = variablesText
        .split(',')
        .map((v) => v.trim())
        .filter(Boolean);
      const created = await apiRequest('/admin/triggers/', {
        method: 'POST',
        body: { name, key, description, available_variables },
      });
      onCreated(created);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <h3 className="text-base font-semibold text-slate-900">Add new trigger</h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5 px-5 py-4">
          {error && (
            <div className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Trigger name</label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => handleNameChange(e.target.value)}
              placeholder="Subscription renewed"
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-teal-600"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Event key</label>
            <input
              type="text"
              required
              value={key}
              onChange={(e) => {
                setKeyEdited(true);
                setKey(e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, '_'));
              }}
              placeholder="subscription_renewed"
              className="w-full rounded-md border border-slate-300 px-3 py-2 font-mono text-xs outline-none focus:border-teal-600"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Description</label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="When this event fires"
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-teal-600"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              Available variables (comma separated)
            </label>
            <input
              type="text"
              value={variablesText}
              onChange={(e) => setVariablesText(e.target.value)}
              className="w-full rounded-md border border-slate-300 px-3 py-1.5 font-mono text-xs outline-none focus:border-teal-600"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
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
              {saving ? 'Adding...' : 'Add trigger'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
