# NotifyHub

A notification management backend and admin panel where one screen controls WhatsApp, Email, and browser Web Push notifications.

Instead of opening Meta Business Manager, Brevo/Postmark/Resend, and OneSignal dashboards separately, admins create templates, map variables, toggle channels on or off, sync WhatsApp approval status, and run test sends from a single Trigger x Channel matrix table.

Demo walkthrough video: [docs/walkthrough.mp4](docs/walkthrough.mp4)

## Stack

- **Backend:** Python, Django 5, Django REST Framework, SimpleJWT, WhiteNoise, Gunicorn (Render)
- **Database:** SQLite locally, PostgreSQL in production via `DATABASE_URL`
- **Frontend:** React 18, Vite 6, Tailwind CSS, OneSignal Web SDK v16 (Vercel)
- **Providers:**
  - **WhatsApp:** Meta WhatsApp Cloud API (`v22.0`, sandbox)
  - **Email:** Brevo (default), Postmark, or Resend — switched via `EMAIL_PROVIDER`
  - **Web Push:** OneSignal REST API + browser service worker (`isAnyWeb: true`, `isIos: false`, `isAndroid: false`)

## Architecture

```
                        +-----------------------------------+
                        |     React + Vite Frontend         |
                        |  Dashboard | Matrix | Logs | Auth |
                        |  OneSignalSDKWorker.js (Web Push) |
                        +-----------------+-----------------+
                                          |
                                  HTTPS / JSON (JWT)
                                          |
                        +-----------------v-----------------+
                        |       Django + DRF Backend        |
                        |                                   |
                        |  accounts/          notifications/|
                        |  - auth & JWT       - triggers    |
                        |  - password reset   - templates   |
                        |  - orders           - logs        |
                        |                     - push subs   |
                        +-----------------+-----------------+
                                          |
                               fire_trigger(key, user, ctx)
                                          |
                   +----------------------+----------------------+
                   |                      |                      |
        +----------v----------+ +---------v----------+ +---------v---------+
        |   whatsapp.py       | |     email.py       | |    webpush.py     |
        |   Meta Graph API    | | Brevo / Postmark / | |   OneSignal API   |
        | create / sync / send| | Resend adapter     | | web-only push     |
        +---------------------+ +--------------------+ +-------------------+
```

### How a trigger flows end-to-end

1. An event occurs — for example, a user logs in (`POST /api/auth/login/`), places an order (`POST /api/orders/`), requests a password reset, or stays inactive for 1 or 7 days.
2. `fire_trigger()` loads the active `Trigger` row and its `ChannelTemplate` rows for `whatsapp`, `email`, and `web_push`.
3. For each channel:
   - Missing template -> logged as `SKIPPED_NO_TEMPLATE`
   - Channel toggle off -> logged as `SKIPPED_DISABLED`
   - Missing phone / email / browser push subscription ID -> logged as `SKIPPED_MISSING_RECIPIENT`
   - WhatsApp template still `PENDING` or `REJECTED` -> logged as `SKIPPED_NOT_APPROVED`
4. Variables are substituted before dispatch:
   - Email and Web Push use named placeholders (`{{user_name}}`, `{{order_id}}`). HTML email bodies escape interpolated values to prevent HTML injection.
   - WhatsApp uses sequential positional placeholders (`{{1}}`, `{{2}}`) resolved through stored `variable_mappings` (`{"1": "user_name", "2": "login_time"}`).
5. Each provider adapter returns a structured `ProviderResult` (`SENT`, `SIMULATED` when `NOTIFICATION_DRY_RUN=true`, or `FAILED` with the provider error). Every attempt writes a `NotificationLog` row.

### Data model

| Model | App | Purpose |
| --- | --- | --- |
| `User` | `accounts` | Email login, normalized E.164 `phone`, `last_seen_at`, inactivity notification markers |
| `PasswordResetToken` | `accounts` | SHA-256 hashed single-use reset token with 30-minute expiry |
| `Order` | `accounts` | Sample purchase record (`ORD-XXXXXXXX`) that fires `order_placed` |
| `Trigger` | `notifications` | Row in the admin table (`key`, `name`, `available_variables`, `is_system`) |
| `ChannelTemplate` | `notifications` | Unique `(trigger, channel)` cell storing copy, toggle, provider IDs, `variable_mappings`, approval status, platform flags |
| `PushSubscription` | `notifications` | OneSignal browser subscription IDs mapped to a user |
| `NotificationLog` | `notifications` | Audit record for every live trigger run and manual test send |

### Key design choices

- **Single matrix screen:** One `Trigger` row x three channel columns (`whatsapp`, `email`, `web_push`). Every cell supports create, edit, on/off toggle, test send, and (for WhatsApp) status sync.
- **Pluggable email provider:** `EMAIL_PROVIDER` selects `brevo`, `postmark`, or `resend`. If left blank, the backend picks whichever provider has valid keys set.
- **Honest delivery status:** Missing API keys fail loudly with `FAILED` and a clear error when `NOTIFICATION_DRY_RUN=false`. Simulated runs are explicitly labeled `SIMULATED` instead of `SENT`.
- **Save locally before remote sync:** Editing a template always saves to the database first so work is never lost if Meta or OneSignal credentials are missing or expired.
- **WhatsApp validation:** Template names are slugified to lowercase `[a-z0-9_]` and placeholders must be sequential starting at `{{1}}` (rejects gaps like `{{1}} {{3}}`), matching Meta's Graph API rules.
- **Web Push only:** OneSignal template payloads always send `isAnyWeb: true`, `isIos: false`, `isAndroid: false` by default.
- **Security basics:** Admin endpoints enforce `IsAdminUser` (`403` for normal users). Logout blacklists the JWT refresh token. Password reset hashes tokens in DB and returns a generic response for unknown emails. Non-admin `/api/my-notifications/` omits raw `provider_response` JSON.

## Project Structure

```
.
├── backend/
│   ├── config/                # settings, root urls, wsgi
│   ├── accounts/              # User, Order, PasswordResetToken, auth APIs, tests.py
│   ├── notifications/
│   │   ├── providers/         # whatsapp.py, email.py, webpush.py, base.py
│   │   ├── management/
│   │   │   └── commands/      # seed_defaults.py, run_inactivity_triggers.py
│   │   ├── models.py
│   │   ├── rendering.py       # template substitution and HTML escaping
│   │   ├── services.py        # fire_trigger, test send, sync, inactivity check
│   │   ├── serializers.py
│   │   ├── views.py
│   │   └── tests.py
│   ├── build.sh               # Render build script
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── public/
│   │   └── OneSignalSDKWorker.js
│   ├── src/
│   │   ├── api/client.js      # fetch wrapper with JWT refresh retry
│   │   ├── context/AuthContext.jsx
│   │   ├── lib/onesignal.js   # OneSignal Web SDK v16 helpers
│   │   ├── components/        # Layout, TemplateModal, TestSendModal, AddTriggerModal, StatusBadge
│   │   ├── pages/             # Login, Register, Forgot/Reset Password, Dashboard, AdminMatrix, DeliveryLogs
│   │   └── __tests__/         # Vitest + React Testing Library specs
│   ├── vercel.json            # SPA rewrites + Service-Worker-Allowed header
│   └── .env.example
└── render.yaml                # Render web service + Postgres blueprint
```

## Admin Login & Seeded Triggers

`python manage.py seed_defaults` runs idempotently and creates two accounts (override admin values with `ADMIN_EMAIL` and `ADMIN_PASSWORD` in production):

- **Admin:** `admin@example.com` / `ChangeMe@123`
- **Demo user:** `user@example.com` / `DemoUser@123`

Frontend routes:
- `/` — User dashboard (WhatsApp phone, OneSignal browser push subscribe, sample order, personal notification log)
- `/admin/notifications` — Admin Trigger x Channel matrix table
- `/admin/logs` — Filterable delivery log (channel, status, live vs test)

Seeded triggers (6 triggers x 3 channels = 18 templates):

| Key | Trigger | Fired by |
| --- | --- | --- |
| `login` | Login | `POST /api/auth/login/` |
| `logout` | Logout | `POST /api/auth/logout/` |
| `inactive_1d` | Not logged in for 1 day | `run_inactivity_triggers` or admin button |
| `inactive_7d` | Not logged in for 1 week | `run_inactivity_triggers` or admin button |
| `password_reset` | Password reset | `POST /api/auth/password-reset/` |
| `order_placed` | Order placed | `POST /api/orders/` |

Custom triggers can also be added from the admin screen (`+ Add trigger`).

## API Endpoints

| Method | Endpoint | Auth | Notes |
| --- | --- | --- | --- |
| `GET` | `/api/health/` | Public | Liveness check (`{"status": "ok"}`) |
| `POST` | `/api/auth/register/` | Public | Creates account, normalizes email/phone |
| `POST` | `/api/auth/login/` | Public | Issues JWT tokens, fires `login` trigger |
| `POST` | `/api/auth/logout/` | User | Fires `logout` trigger, blacklists refresh token |
| `POST` | `/api/auth/refresh/` | Public | Issues new access token |
| `GET`, `PATCH` | `/api/auth/me/` | User | Read/update profile & WhatsApp number |
| `POST` | `/api/auth/password-reset/` | Public | Creates hashed reset token, fires `password_reset` |
| `POST` | `/api/auth/password-reset/confirm/` | Public | Resets password if token is valid and unused |
| `GET`, `POST` | `/api/orders/` | User | User's orders; `POST` fires `order_placed` |
| `GET`, `POST`, `DELETE` | `/api/push-subscriptions/` | User | Register, list, or deactivate OneSignal IDs |
| `GET` | `/api/my-notifications/` | User | Current user's non-test logs (no raw provider JSON) |
| `GET`, `POST` | `/api/admin/triggers/` | Admin | Matrix rows + provider config status; create custom trigger |
| `PATCH`, `DELETE` | `/api/admin/triggers/<id>/` | Admin | Update trigger; delete custom triggers only |
| `POST` | `/api/admin/triggers/run-inactivity/` | Admin | Evaluate 1-day and 7-day inactive users |
| `POST` | `/api/admin/templates/` | Admin | Create/update template and optionally sync to provider |
| `PATCH` | `/api/admin/templates/<id>/toggle/` | Admin | Turn a channel cell on or off |
| `POST` | `/api/admin/templates/<id>/sync/` | Admin | Sync WhatsApp approval status from Meta |
| `POST` | `/api/admin/templates/<id>/test/` | Admin | Send test notification (`use_hello_world` supported for WA) |
| `GET` | `/api/admin/logs/` | Admin | Filter by `trigger`, `channel`, `status`, `is_test` |

## Example Payloads

### Login fires all three channels

`POST /api/auth/login/`

```json
{
  "email": "alice@example.com",
  "password": "Password@123"
}
```

Response (with `NOTIFICATION_DRY_RUN=true`):

```json
{
  "tokens": { "access": "<jwt>", "refresh": "<jwt>" },
  "user": { "id": 2, "email": "alice@example.com", "full_name": "Alice", "is_staff": false },
  "triggered_notifications": [
    { "id": 12, "trigger_key": "login", "channel": "whatsapp", "status": "SIMULATED", "recipient": "+919876543210", "is_test": false },
    { "id": 13, "trigger_key": "login", "channel": "email", "status": "SIMULATED", "recipient": "alice@example.com", "is_test": false },
    { "id": 14, "trigger_key": "login", "channel": "web_push", "status": "SIMULATED", "recipient": "11111111-2222-3333-4444-555555555555", "is_test": false }
  ]
}
```

### Create WhatsApp template with variable mappings

`POST /api/admin/templates/`

```json
{
  "trigger": 1,
  "channel": "whatsapp",
  "provider_template_name": "user_login_alert",
  "category": "UTILITY",
  "language": "en_US",
  "body": "Welcome back, {{1}}! You signed in at {{2}}.",
  "variable_mappings": { "1": "user_name", "2": "login_time" },
  "is_enabled": true,
  "sync_to_provider": true
}
```

If placeholders skip a number (for example `"Hi {{1}}, skipped {{3}}"`), the API returns `400 Bad Request`:

```json
{
  "body": ["WhatsApp placeholders must be sequential starting from {{1}} (e.g. {{1}}, {{2}})."]
}
```

### WhatsApp sandbox smoke test (`hello_world`)

`POST /api/admin/templates/1/test/`

```json
{
  "recipient": "+919876543210",
  "use_hello_world": true
}
```

This sends Meta's pre-approved `hello_world` template so you can verify your sandbox token before custom templates are approved.

## Test Cases

There are **39 automated tests** (29 backend, 10 frontend).

Run them:

```bash
# Backend (29 tests)
cd backend
python manage.py test accounts notifications

# Frontend (10 tests)
cd frontend
npm test
```

### Backend — `accounts/tests.py` (9 tests)

| Test | What it verifies |
| --- | --- |
| `test_register_normalizes_email_and_phone` | Lowercases email, converts `"+91 (987) 654-3211"` to `"+919876543211"`, returns JWT tokens |
| `test_register_rejects_duplicate_email` | Case-insensitive duplicate email returns `400` |
| `test_login_invalid_credentials_rejected` | Wrong password returns `400` |
| `test_login_resets_inactivity_markers` | Updates `last_login` and clears `last_inactive_1d_notified_at` / `7d` |
| `test_me_get_and_patch_profile` | Reads profile and normalizes updated phone number |
| `test_refresh_and_logout_blacklists_refresh_token` | Token refresh works before logout; logout fires trigger and blocks token reuse (`401`) |
| `test_password_reset_unknown_email_does_not_leak` | Unknown email still returns `200` with no token or log created |
| `test_password_reset_confirm_and_single_use_and_expiry` | Stores SHA-256 hash only; allows one-time reset; rejects reused and expired tokens; new password works |
| `test_order_validation_isolation_and_trigger` | Rejects amount `<= 0` (`400`), creates `ORD-*` order, fires `order_placed`, hides other users' orders |

### Backend — `notifications/tests.py` (20 tests)

| Group | Test | What it verifies |
| --- | --- | --- |
| Rendering | `test_extract_positional_indices_sorted_and_unique` | Extracts `["1", "2"]` sorted and deduplicated |
| Rendering | `test_resolve_positional_values_uses_mappings_and_fallback` | Maps `{{1}}`, `{{2}}`, falls back to sample value when missing |
| Rendering | `test_render_text_and_html_escape` | Replaces named vars and escapes `<script>` tags in email HTML |
| Auth / RBAC | `test_health_endpoint` | `/api/health/` returns `200 {"status": "ok"}` |
| Auth / RBAC | `test_admin_endpoints_enforce_rbac` | Unauthenticated -> `401`, regular user -> `403`, staff -> `200` |
| Triggers | `test_trigger_crud_and_system_protection` | Auto-slugifies key, deduplicates vars, rejects duplicates, blocks deleting built-in triggers (`400`), deletes custom (`204`) |
| Validation | `test_template_validation_rules` | Requires Email subject and Web Push title, rejects non-sequential WA placeholders and `javascript:` URLs |
| Dispatch | `test_login_fires_all_three_channels` | Verifies exact outgoing HTTP payloads for Meta WhatsApp, Brevo, and OneSignal; all 3 log `SENT` |
| WhatsApp | `test_whatsapp_template_create_sync_and_rejected_reason` | Sends `example.body_text`, skips `PENDING` custom template, allows `hello_world`, records Meta `rejected_reason` |
| WhatsApp | `test_whatsapp_upsert_falls_back_to_sync_when_template_exists` | Recovers cleanly from Meta error `2388024` ("already exists") by syncing the existing template |
| Email | `test_postmark_email_adapter` | Verifies `X-Postmark-Server-Token` header and `MessageStream: outbound` |
| Email | `test_resend_email_adapter_and_network_error` | Verifies Bearer token header and graceful `FAILED` result on `ConnectionError` |
| Errors | `test_missing_provider_keys_log_failed_honestly` | Without keys and with dry-run off, logs `FAILED` naming the missing env vars |
| Toggles | `test_disabled_channel_skipped_but_test_send_still_works` | Turning a channel off produces `SKIPPED_DISABLED` on live events while Test Send still works |
| Edge cases | `test_missing_recipient_and_no_template_statuses` | Missing phone/push sub logs `SKIPPED_MISSING_RECIPIENT`; missing template logs `SKIPPED_NO_TEMPLATE` |
| Logs | `test_logs_filters_and_user_log_privacy` | `?channel=email&is_test=true` filters accurately; `/api/my-notifications/` hides tests and `provider_response` |
| Inactivity | `test_inactivity_triggers_fire_once_per_cycle_and_via_api` | Fires `inactive_1d` and `inactive_7d` once per user cycle; repeat run sends `0` duplicates |
| Web Push | `test_push_subscription_lifecycle` | Create, list, and deactivate OneSignal subscription IDs |
| Web Push | `test_onesignal_template_enforces_web_only_flags` | Asserts `isAnyWeb: true`, `isIos: false`, `isAndroid: false` on template sync |
| Seeding | `test_seed_defaults_command_is_idempotent` | First run creates 6 triggers & 18 templates; second run creates 0 duplicates |

### Frontend — Vitest + React Testing Library (10 tests)

| File | Tests | What it covers |
| --- | --- | --- |
| `StatusBadge.test.jsx` | 2 | Label mapping for known statuses and fallback for unknown values |
| `AddTriggerModal.test.jsx` | 2 | Auto-slugifying key until manually edited; surfacing backend duplicate error |
| `TemplateModal.test.jsx` | 2 | Pruning unused WhatsApp variable mappings with live preview; defaulting Web Push to web-only flags |
| `AdminMatrixPage.test.jsx` | 2 | Rendering matrix cells, inline toggle (`PATCH`), WhatsApp sync (`POST`), inactivity check button |
| `LoginPage.test.jsx` | 1 | Displaying post-logout trigger banner and handling invalid login errors |
| `DeliveryLogsPage.test.jsx` | 1 | Loading logs, showing `Ref:` provider ID, applying channel/status/type query params |

### Manual verification flow

1. Run backend with `NOTIFICATION_DRY_RUN=true` (before adding sandbox keys) and open `http://localhost:5173`.
2. Sign in as `admin@example.com` / `ChangeMe@123` -> confirm **Login trigger fired** banner shows all 3 channels.
3. Open **Notification Settings** -> edit one template, toggle one channel off, click **Test**, and click **Add trigger**.
4. Open **Delivery Logs** -> filter by channel, status, and live vs test sends.
5. Sign out -> confirm **Logout trigger fired** banner appears on `/login`.
6. Once Meta, Brevo/Postmark/Resend, and OneSignal sandbox keys are added, set `NOTIFICATION_DRY_RUN=false`, restart the backend, subscribe in the browser on `/`, and repeat Test Send to verify real delivery on phone, inbox, and browser.

## Environment Variables

### Backend (`backend/.env.example`)

- Core: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `FRONTEND_URL`, `DATABASE_URL`
- Mode: `NOTIFICATION_DRY_RUN` (`false` in production; `true` for local simulated runs)
- Seed admin: `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`
- WhatsApp (Meta sandbox): `WHATSAPP_API_VERSION`, `WHATSAPP_ACCESS_TOKEN`, `PHONE_NUMBER_ID`, `WHATSAPP_BUSINESS_ACCOUNT_ID`
- Email: `EMAIL_PROVIDER` (`brevo` | `postmark` | `resend`), `EMAIL_FROM_NAME`, plus:
  - Brevo: `BREVO_API_KEY`, `BREVO_FROM_EMAIL`
  - Postmark: `POSTMARKAPP_TOKEN`, `POSTMARK_FROM_EMAIL`
  - Resend: `RESEND_API_KEY`, `RESEND_FROM_EMAIL`
- Web Push (OneSignal): `ONESIGNAL_APP_ID`, `ONESIGNAL_REST_API_KEY`

### Frontend (`frontend/.env.example`)

- `VITE_API_BASE_URL` — Deployed Render backend URL (no trailing slash; leave blank locally so Vite proxies `/api`)
- `VITE_ONESIGNAL_APP_ID` — OneSignal Web Push App ID

## Local Setup

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env      # macOS/Linux: cp .env.example .env
python manage.py migrate
python manage.py seed_defaults
python manage.py runserver
```

Run inactivity evaluation manually (or hook into a daily cron job):

```bash
python manage.py run_inactivity_triggers
```

### Frontend

```bash
cd frontend
npm install
copy .env.example .env      # macOS/Linux: cp .env.example .env
npm run dev
```

Open `http://localhost:5173`.

## Deployment

### Backend on Render

1. Push the repository to GitHub.
2. Create a Blueprint from `render.yaml` (or a Python Web Service with root directory `backend`, build `bash build.sh`, start `gunicorn config.wsgi:application`).
3. Attach a PostgreSQL database and set `ADMIN_PASSWORD`, `CORS_ALLOWED_ORIGINS`, `FRONTEND_URL`, and your sandbox provider keys.

### Frontend on Vercel

1. Import the same GitHub repository and set **Root Directory** to `frontend`.
2. Select framework preset `Vite`.
3. Add `VITE_API_BASE_URL` (Render backend URL) and `VITE_ONESIGNAL_APP_ID`.
4. Deploy. `frontend/vercel.json` handles SPA rewrites and the `Service-Worker-Allowed: /` header for `OneSignalSDKWorker.js`.

## WhatsApp Sandbox Notes

- Meta temporary access tokens expire frequently; regenerate from Meta API Setup if sends return an auth error.
- Recipient numbers must be added to your Meta test recipient list before sending.
- Custom templates created via API start as `PENDING`. Click **Sync** in the matrix cell to check approval status, or use the `hello_world` checkbox in the **Test** modal to test your token right away.
