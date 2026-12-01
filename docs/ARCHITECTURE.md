# Architecture

How the full Sherzod English system is put together. Only the pieces under `backend/` of
this repository are included as code; the rest is described here.

## Overview

```
Browser / Telegram Mini App
        |  HTTPS
        v
   Caddy (one domain)
     |-- /          -> React SPA (static files)
     `-- /api/*     -> api (FastAPI)
                         |-- REST endpoints
                         `-- /api/telegram/webhook -> aiogram Dispatcher (prod)
Telegram servers --webhook--> /api/telegram/webhook

api --------.
worker -----+--> PostgreSQL
scheduler --'    Redis (rate limits, codes, bot FSM, task queue)
bot-polling: dev only (replaces the webhook locally)
```

One backend, two clients: the SPA (browser and Telegram Mini App) and the Telegram bot.
Same origin in production (Caddy), so there is no CORS and the refresh cookie is
first-party.

## Layers

```
app/modules/<x>/router.py        HTTP: parse, call service, map result
app/telegram/handlers/*.py       Bot: parse update, call service, reply
        |
        v
app/modules/<x>/service.py       Use cases. Own the transaction (UnitOfWork).
        |                        Raise typed DomainError subclasses.
        v
app/modules/<x>/repository.py    SQLAlchemy queries only.
        |
        v
app/models/*.py                  SQLAlchemy 2.0 typed models.
```

Rules:

- Routers and handlers never query the DB and contain no business rules.
- Services never call Telegram directly. They register post-commit actions with
  `uow.notify(...)`; after a successful commit those actions are enqueued as Taskiq tasks.
  If the transaction rolls back, nothing is sent. (`app/core/outbox.py` in this repo
  defines those actions.)
- Workers call a `TelegramGateway` (real: aiogram `Bot`; tests: a fake gateway).
- Domain errors carry a stable `code` (UPPER_SNAKE), a user-facing message and an HTTP
  status. FastAPI maps them to `{"detail": {"code", "message"}}`; bot handlers map them to a
  reply or an alert.

## Modules

| Module | Responsibility |
|---|---|
| `core` | settings, DB engine and unit of work, Redis, JWT/hashing, errors, logging, rate limits |
| `common` | phone normalisation and masking, Tashkent time, tokens |
| `auth` | initData verification, login codes, teacher password, sessions, JWT |
| `applications` | public and bot applications, state machine, teacher decisions |
| `groups` | group CRUD, free seats, recommendations |
| `enrollment` | `enroll_student()`, the only path that creates a student |
| `join` | group QR join links and join requests |
| `access` | manual add, deactivate/reactivate, Telegram link conflicts |
| `finance` | monthly charges, partial receipts, adjustments, payment claims |
| `lessons` | today's lessons and attendance (one mark per student per lesson day) |
| `communications` | announcements, private messages, delivery history |
| `reports` | Excel exports |
| `audit` | append-only audit log |
| `telegram` | bot and dispatcher, handlers, keyboards, gateway, webhook |
| `worker` | Taskiq broker, tasks, schedules |

## Authentication model

- **Access token:** JWT (HS256), 15 minutes, claims `sub, role, ver, sid?, iat, exp, iss,
  aud, typ`. Every authenticated request loads the user and requires
  `is_active and ver == token_version`, so deactivating a user takes effect immediately
  (see `app/core/security.py`).
- **Mini App:** `POST /api/auth/telegram` with Telegram's `initData` returns an access token
  only (no refresh token, no session row). On expiry the client posts the same `initData`
  again (see `app/modules/auth/initdata.py`).
- **Browser:** a one-time 6-digit code is sent to the linked Telegram chat; the response
  carries an access token and a rotating refresh token in an httpOnly, `SameSite=Lax`
  cookie (`Secure` in production). Reusing a refresh token revokes the whole token family.
  Code storage and attempt limiting: `app/modules/auth/codes.py`.
- **Teacher backup password:** Argon2id; same tokens as the browser flow.
- **Rate limits:** fixed windows in Redis; identities (IP, phone, Telegram id) are hashed
  before they become part of a key, so Redis never stores raw phone numbers
  (`app/core/rate_limit.py`).
- **Startup safety:** in production the app refuses to start with a weak or missing JWT
  secret or webhook secret (`app/core/config.py`).

## Data model: constraints that matter

- `applications`: partial unique index on `phone` for statuses `new`, `contacted`, `waitlist`.
- `enrollments`: partial unique index on `(student_id, group_id)` where `status = 'active'`.
- `groups`: partial unique index on `lower(name)` for non-archived groups.
- Capacity is enforced by locking the group row (`SELECT ... FOR UPDATE`) inside
  `enroll_student()`, so parallel approvals can never overfill a group.

## Application state machine

```
draft      --(confirmed in Telegram)--> new
new        --> contacted | waitlist | accepted | rejected
contacted  --> waitlist | accepted | rejected
waitlist   --> accepted | rejected
accepted, rejected: final
```

## Background jobs

- Tasks: send / edit a Telegram message, set the chat menu button. Retried with backoff
  (max 5), honouring Telegram's `RetryAfter`, with a global throttle below Telegram's limit.
- Hourly: delete expired drafts, close expired join links, purge old sessions.
- Daily: a reminder to the teacher if `new` applications are older than 24 hours.
- Delivery is at least once. The Bot API has no transactional acknowledgement with
  PostgreSQL, so the design retries and de-duplicates instead of pretending otherwise.
