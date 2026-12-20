import OneSignal from 'react-onesignal';

const ONESIGNAL_APP_ID = (import.meta.env.VITE_ONESIGNAL_APP_ID || '').trim();

let initPromise = null;

export function isOneSignalConfigured() {
  return Boolean(ONESIGNAL_APP_ID);
}

export function initOneSignal() {
  if (!ONESIGNAL_APP_ID || typeof window === 'undefined') {
    return Promise.resolve(false);
  }
  if (!initPromise) {
    initPromise = OneSignal.init({
      appId: ONESIGNAL_APP_ID,
      allowLocalhostAsSecureOrigin: ['localhost', '127.0.0.1'].includes(window.location.hostname),
      serviceWorkerParam: { scope: '/' },
      serviceWorkerPath: 'OneSignalSDKWorker.js',
    })
      .then(() => true)
      .catch((err) => {
        console.error('OneSignal init error:', err);
        initPromise = null;
        return false;
      });
  }
  return initPromise;
}

export async function subscribeBrowserPush(externalUserId) {
  const ready = await initOneSignal();
  if (!ready) {
    throw new Error('VITE_ONESIGNAL_APP_ID is not configured on the frontend.');
  }

  if (externalUserId) {
    try {
      await OneSignal.login(String(externalUserId));
    } catch {
      // Non-fatal if alias login fails in sandbox browser modes.
    }
  }

  await OneSignal.Notifications.requestPermission();
  if (OneSignal.User?.PushSubscription?.optIn) {
    await OneSignal.User.PushSubscription.optIn();
  }

  // Wait briefly for the push subscription ID to populate after permission grant.
  let subId = OneSignal.User?.PushSubscription?.id || '';
  for (let i = 0; i < 8 && !subId; i += 1) {
    await new Promise((resolve) => setTimeout(resolve, 400));
    subId = OneSignal.User?.PushSubscription?.id || '';
  }

  if (!subId) {
    throw new Error(
      'Browser did not return a OneSignal subscription ID. Check that notifications are allowed in site settings.',
    );
  }
  return subId;
}

export async function getCurrentSubscriptionId() {
  if (!ONESIGNAL_APP_ID) return '';
  const ready = await initOneSignal();
  if (!ready) return '';
  return OneSignal.User?.PushSubscription?.id || '';
}

export async function unsubscribeBrowserPush() {
  if (!ONESIGNAL_APP_ID) return;
  const ready = await initOneSignal();
  if (!ready) return;
  if (OneSignal.User?.PushSubscription?.optOut) {
    await OneSignal.User.PushSubscription.optOut();
  }
}

export function detectBrowserName() {
  const ua = navigator.userAgent || '';
  if (ua.includes('Edg/')) return 'Edge';
  if (ua.includes('Chrome/')) return 'Chrome';
  if (ua.includes('Firefox/')) return 'Firefox';
  if (ua.includes('Safari/') && !ua.includes('Chrome/')) return 'Safari';
  return 'Browser';
}
