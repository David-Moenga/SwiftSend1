# React + Vite

This template provides a minimal setup to get React working in Vite with HMR and some ESLint rules.

## Authentication integration

The app protects `/send`, `/wallet`, `/history`, `/track`, `/profile`, and `/withdraw` in the browser. Visitors who are not signed in are redirected to `/login` and returned to the page they originally requested after successful authentication.

The sign-in and registration forms call `POST /api/auth/login/` and `POST /api/auth/register/`. A successful sign-in response should include a bearer token (`accessToken`, `access_token`, `access`, or `token`), a refresh token (`refresh`), and a `user` object. Protected requests send the bearer token when one is returned and always include cookies. Logout calls `POST /api/auth/logout/` and blacklists the refresh token.

Route guards only protect the client experience; the API must independently validate the session/token and authorize every operation and resource ownership. In particular, `/api/withdrawals/` must reject unauthenticated or unauthorized requests on the server.

## Django API

The Django API lives in [`backend/`](backend/). It exposes JWT-authenticated auth and withdrawal endpoints, including user-scoped withdrawal reads. Run it locally with a separate virtual environment:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
```

Run those commands from `backend/`, then start the Vite app normally. Vite proxies `/api` to `http://127.0.0.1:8000` in development. For a separately deployed API, set `VITE_API_BASE_URL` to its origin and set Django's `CORS_ALLOWED_ORIGINS`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_ENV=production`, and `DJANGO_SECRET_KEY` to production values. A production server refuses to start without `DJANGO_SECRET_KEY`; see [`backend/.env.example`](backend/.env.example).

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react/README.md) uses [Babel](https://babeljs.io/) for Fast Refresh
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react-swc) uses [SWC](https://swc.rs/) for Fast Refresh


## Waitlist register

SwiftSend ships a waitlist so you can capture individuals who show interest in the product and reach out to them.

**Public signup (no auth):** `POST /api/waitlist/` with `{ "name", "email", "phone?", "message?", "source?" }`. Only `email` is required; signing up twice with the same email returns `200 already_registered` instead of creating a duplicate. A hidden `website` honeypot field silently drops bot submissions. Frontend page: `/waitlist` (linked from the navbar/footer).

**Admin (staff/superuser JWT):**
- `GET /api/admin/waitlist/` — the register, with `?status=pending|notified|converted|unsubscribed` and `?search=` filters. Frontend page: `/admin/waitlist`.
- `GET /api/admin/waitlist/<id>/`, `PATCH /api/admin/waitlist/<id>/` (e.g. `{"status": "converted"}`).
- `GET /api/admin/waitlist/export/` — CSV download (`?status=` optional) so you can send updates in your own tooling.
- `POST /api/admin/waitlist/notify/` — `{ "subject", "message", "ids?", "only_pending?", "dry_run?" }`. Sends an **individual** email to each interested person (nothing is shared between recipients; `unsubscribed` entries are skipped; nothing is ever sent automatically). Successful sends stamp `notified_at` and move `pending` → `notified`. `dry_run: true` returns the recipient list without sending. Failures are counted and reported per recipient.

**Email delivery** uses `django.core.mail`. Configure SMTP via `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `DEFAULT_FROM_EMAIL`, `EMAIL_BACKEND`, `EMAIL_TIMEOUT` (see [`backend/.env.example`](backend/.env.example)). Without SMTP configured the register still works; use CSV export, or sends report honest `failed` counts.

The same `WaitlistEntry` model is registered in Django admin at `/admin/waitlist/waitlistentry/`. Run `.venv/bin/python manage.py migrate` to create the table.
