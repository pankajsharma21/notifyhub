import { useCallback, useEffect, useState } from 'react';
import { BellRing, Check, Copy, ShoppingBag, Smartphone } from 'lucide-react';
import { apiRequest } from '../api/client.js';
import { StatusBadge } from '../components/StatusBadge.jsx';
import { useAuth } from '../context/AuthContext.jsx';
import {
  detectBrowserName,
  getCurrentSubscriptionId,
  isOneSignalConfigured,
  subscribeBrowserPush,
  unsubscribeBrowserPush,
} from '../lib/onesignal.js';

const CHANNEL_LABEL = {
  whatsapp: 'WhatsApp',
  email: 'Email',
  web_push: 'Web Push',
};

export function DashboardPage() {
  const { user, setUser, showTriggerNotice } = useAuth();
  const [profileForm, setProfileForm] = useState({
    full_name: user?.full_name || '',
    phone: user?.phone || '',
  });
  const [profileMsg, setProfileMsg] = useState('');
  const [profileSaving, setProfileSaving] = useState(false);

  const [subscriptions, setSubscriptions] = useState([]);
  const [pushLoading, setPushLoading] = useState(false);
  const [pushError, setPushError] = useState('');
  const [manualSubId, setManualSubId] = useState('');
  const [copiedId, setCopiedId] = useState('');

  const [orders, setOrders] = useState([]);
  const [orderForm, setOrderForm] = useState({
    item_name: 'Acoustic Band Booking',
    amount: '25000',
  });
  const [orderSubmitting, setOrderSubmitting] = useState(false);
  const [orderError, setOrderError] = useState('');

  const [myLogs, setMyLogs] = useState([]);

  const loadData = useCallback(async () => {
    try {
      const [subs, ord, logs] = await Promise.all([
        apiRequest('/push-subscriptions/'),
        apiRequest('/orders/'),
        apiRequest('/my-notifications/'),
      ]);
      setSubscriptions(subs);
      setOrders(ord);
      setMyLogs(logs);
    } catch (err) {
      console.error('Failed to load dashboard data:', err);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    setProfileForm({ full_name: user?.full_name || '', phone: user?.phone || '' });
  }, [user]);

  useEffect(() => {
    if (!isOneSignalConfigured()) return;
    getCurrentSubscriptionId().then((id) => {
      if (id) {
        apiRequest('/push-subscriptions/', {
          method: 'POST',
          body: { subscription_id: id, browser: detectBrowserName() },
        })
          .then(loadData)
          .catch(() => {});
      }
    });
  }, [loadData]);

  const handleSaveProfile = async (event) => {
    event.preventDefault();
    setProfileSaving(true);
    setProfileMsg('');
    try {
      const updated = await apiRequest('/auth/me/', {
        method: 'PATCH',
        body: profileForm,
      });
      setUser(updated);
      setProfileMsg('Profile saved.');
    } catch (err) {
      setProfileMsg(err.message);
    } finally {
      setProfileSaving(false);
    }
  };

  const handleEnablePush = async () => {
    setPushError('');
    setPushLoading(true);
    try {
      const subId = await subscribeBrowserPush(user?.id);
      await apiRequest('/push-subscriptions/', {
        method: 'POST',
        body: { subscription_id: subId, browser: detectBrowserName() },
      });
      await loadData();
    } catch (err) {
      setPushError(err.message);
    } finally {
      setPushLoading(false);
    }
  };

  const handleSaveManualSub = async (event) => {
    event.preventDefault();
    if (!manualSubId.trim()) return;
    setPushError('');
    try {
      await apiRequest('/push-subscriptions/', {
        method: 'POST',
        body: { subscription_id: manualSubId.trim(), browser: 'Manual' },
      });
      setManualSubId('');
      await loadData();
    } catch (err) {
      setPushError(err.message);
    }
  };

  const handleUnsubscribe = async (subId) => {
    setPushError('');
    try {
      await unsubscribeBrowserPush();
      await apiRequest('/push-subscriptions/', {
        method: 'DELETE',
        body: { subscription_id: subId },
      });
      await loadData();
    } catch (err) {
      setPushError(err.message);
    }
  };

  const handleCopy = (value) => {
    navigator.clipboard.writeText(value);
    setCopiedId(value);
    setTimeout(() => setCopiedId(''), 1500);
  };

  const handlePlaceOrder = async (event) => {
    event.preventDefault();
    setOrderError('');
    setOrderSubmitting(true);
    try {
      const data = await apiRequest('/orders/', {
        method: 'POST',
        body: orderForm,
      });
      showTriggerNotice(`Order placed (${data.order.order_number})`, data.triggered_notifications);
      await loadData();
    } catch (err) {
      setOrderError(err.message);
    } finally {
      setOrderSubmitting(false);
    }
  };

  const oneSignalReady = isOneSignalConfigured();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-900">Dashboard</h1>
        <p className="mt-1 text-sm text-slate-500">
          Update your contact details, subscribe this browser for Web Push, and trigger sample events.
        </p>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <section className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center gap-2">
            <Smartphone className="h-4 w-4 text-teal-700" />
            <h2 className="text-sm font-semibold text-slate-900">Profile & WhatsApp number</h2>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Used when triggers send WhatsApp and Email notifications to your account.
          </p>

          <form onSubmit={handleSaveProfile} className="mt-4 space-y-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Full name</label>
              <input
                type="text"
                value={profileForm.full_name}
                onChange={(e) => setProfileForm((p) => ({ ...p, full_name: e.target.value }))}
                className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/15"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                WhatsApp number (E.164)
              </label>
              <input
                type="tel"
                value={profileForm.phone}
                onChange={(e) => setProfileForm((p) => ({ ...p, phone: e.target.value }))}
                placeholder="+919876543210"
                className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm tabular-nums outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/15"
              />
            </div>

            <div className="flex items-center justify-between pt-1">
              <span className="text-xs text-slate-500">{profileMsg}</span>
              <button
                type="submit"
                disabled={profileSaving}
                className="rounded-md bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
              >
                {profileSaving ? 'Saving...' : 'Save profile'}
              </button>
            </div>
          </form>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center gap-2">
            <BellRing className="h-4 w-4 text-teal-700" />
            <h2 className="text-sm font-semibold text-slate-900">Browser Web Push</h2>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Web Push only (desktop/mobile browsers via OneSignal). iOS & Android app push stay disabled.
          </p>

          {pushError && (
            <div className="mt-3 rounded-md border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs text-rose-700">
              {pushError}
            </div>
          )}

          <div className="mt-4">
            {oneSignalReady ? (
              <button
                type="button"
                onClick={handleEnablePush}
                disabled={pushLoading}
                className="w-full rounded-md bg-teal-700 px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-teal-800 disabled:opacity-60"
              >
                {pushLoading ? 'Requesting permission...' : 'Subscribe this browser'}
              </button>
            ) : (
              <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                Set <code className="font-mono">VITE_ONESIGNAL_APP_ID</code> to enable one-click browser subscription. You can still register a subscription ID manually below.
              </div>
            )}
          </div>

          <form onSubmit={handleSaveManualSub} className="mt-3 flex gap-2">
            <input
              type="text"
              value={manualSubId}
              onChange={(e) => setManualSubId(e.target.value)}
              placeholder="Paste OneSignal subscription ID"
              className="min-w-0 flex-1 rounded-md border border-slate-300 px-2.5 py-1.5 text-xs tabular-nums outline-none focus:border-teal-600"
            />
            <button
              type="submit"
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Add
            </button>
          </form>

          {subscriptions.length > 0 && (
            <ul className="mt-3 space-y-2 border-t border-slate-100 pt-3">
              {subscriptions.map((sub) => (
                <li
                  key={sub.id}
                  className="flex items-center justify-between gap-2 rounded-md bg-slate-50 px-2.5 py-1.5 text-xs"
                >
                  <div className="min-w-0">
                    <div className="font-medium text-slate-700">{sub.browser || 'Browser'}</div>
                    <div className="truncate font-mono text-[11px] text-slate-500">
                      {sub.subscription_id}
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    <button
                      type="button"
                      onClick={() => handleCopy(sub.subscription_id)}
                      className="rounded p-1 text-slate-500 hover:bg-slate-200"
                      title="Copy subscription ID"
                    >
                      {copiedId === sub.subscription_id ? (
                        <Check className="h-3.5 w-3.5 text-emerald-600" />
                      ) : (
                        <Copy className="h-3.5 w-3.5" />
                      )}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleUnsubscribe(sub.subscription_id)}
                      className="rounded px-1.5 py-0.5 text-[11px] text-rose-600 hover:bg-rose-50"
                    >
                      Remove
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center gap-2">
            <ShoppingBag className="h-4 w-4 text-teal-700" />
            <h2 className="text-sm font-semibold text-slate-900">Place a sample order</h2>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Creates an order record and fires the <span className="font-medium text-slate-700">Order placed</span> trigger.
          </p>

          <form onSubmit={handlePlaceOrder} className="mt-4 space-y-3">
            {orderError && (
              <div className="rounded-md border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs text-rose-700">
                {orderError}
              </div>
            )}
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Item</label>
              <input
                type="text"
                required
                value={orderForm.item_name}
                onChange={(e) => setOrderForm((p) => ({ ...p, item_name: e.target.value }))}
                className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-teal-600"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Amount (INR)</label>
              <input
                type="number"
                min="1"
                step="0.01"
                required
                value={orderForm.amount}
                onChange={(e) => setOrderForm((p) => ({ ...p, amount: e.target.value }))}
                className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm tabular-nums outline-none focus:border-teal-600"
              />
            </div>
            <button
              type="submit"
              disabled={orderSubmitting}
              className="w-full rounded-md bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
            >
              {orderSubmitting ? 'Placing order...' : 'Complete purchase'}
            </button>
          </form>

          {orders.length > 0 && (
            <div className="mt-4 border-t border-slate-100 pt-3">
              <div className="mb-2 text-[11px] font-medium uppercase tracking-wide text-slate-400">
                Recent orders
              </div>
              <ul className="space-y-1.5 text-xs">
                {orders.slice(0, 3).map((ord) => (
                  <li key={ord.id} className="flex items-center justify-between text-slate-700">
                    <span className="truncate">
                      <span className="font-mono text-[11px] text-slate-500">{ord.order_number}</span>{' '}
                      {ord.item_name}
                    </span>
                    <span className="shrink-0 font-medium tabular-nums">INR {ord.amount}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white">
        <div className="border-b border-slate-200 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-slate-900">Your recent notifications</h2>
          <p className="text-xs text-slate-500">Live record of triggers fired by your account activity.</p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-100 bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-5 py-2.5 font-medium">Trigger</th>
                <th className="px-4 py-2.5 font-medium">Channel</th>
                <th className="px-4 py-2.5 font-medium">Message</th>
                <th className="px-4 py-2.5 font-medium">Status</th>
                <th className="px-5 py-2.5 font-medium">Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {myLogs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-5 py-6 text-center text-slate-400">
                    No notifications recorded yet. Place an order or sign in again to test.
                  </td>
                </tr>
              ) : (
                myLogs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-medium text-slate-800">{log.trigger_key}</td>
                    <td className="px-4 py-3 text-slate-600">{CHANNEL_LABEL[log.channel] || log.channel}</td>
                    <td className="max-w-xs px-4 py-3">
                      <div className="truncate font-medium text-slate-800">{log.rendered_title || '—'}</div>
                      <div className="truncate text-slate-500">{log.rendered_body || log.error_message}</div>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={log.status} />
                    </td>
                    <td className="whitespace-nowrap px-5 py-3 tabular-nums text-slate-500">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
