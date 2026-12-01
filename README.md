# Sherzod English: backend showcase

Selected, self-contained parts of the backend of **Sherzod English**, a platform I built
for an English teacher: online applications, enrollment, groups, attendance, monthly
payments, results and announcements, as a website, a Telegram Mini App and a Telegram bot.
It runs in production at <https://sherzod-english.uz>.

> **Scope.** The production repository is private. This one holds the parts that can stand
> on their own, with tests that run, plus a written description of the architecture.
> It is **not** the whole application and it will not start a server. Commit history starts
> here.

## Stack (full system)

Python 3.13, FastAPI, SQLAlchemy 2 (async) and Alembic on PostgreSQL, Redis, aiogram 3 for
the bot, Taskiq for background jobs, React 19 + Vite + TypeScript for the web app and
Telegram Mini App, Docker Compose with Caddy for deployment. Roughly 22k lines of Python
(application) with 12k lines of tests, plus 27k lines of TypeScript on the frontend.

## What is in this repository

| File | What it shows |
|---|---|
| `backend/app/modules/auth/initdata.py` | Verifying Telegram Mini App `initData` (HMAC, constant-time compare, clock skew, expiry, duplicate-key and size checks) |
| `backend/app/core/security.py` | JWT access tokens with strict decoding (required claims, issuer/audience, token type); Argon2id passwords with timing-equalised verification for unknown users |
| `backend/app/modules/auth/codes.py` | One-time login codes in Redis: hashed storage, attempt counting and lockout, using `WATCH`/`MULTI` so concurrent requests cannot reuse a code or skip an attempt |
| `backend/app/core/rate_limit.py` | Redis fixed-window rate limiter; identities are hashed so raw phone numbers never reach Redis |
| `backend/app/core/config.py` | Typed settings that refuse to start in production with weak or missing secrets |
| `backend/app/core/outbox.py` | Post-commit action types: services never talk to Telegram inside a DB transaction |
| `backend/app/common/phone.py` | E.164 normalisation for Uzbek numbers (including Telegram's no-plus format) and masking |
| `docs/ARCHITECTURE.md` | Layers, modules, auth model, key DB constraints, state machine, background jobs |

The tests are the interesting part for the auth code. `test_login_code_concurrency.py`
runs many verifications in parallel against a Redis stand-in that yields between commands,
and asserts that a correct code is consumed **exactly once** and that wrong attempts are
all counted.

## Run the tests

Requires Python 3.13+ and [uv](https://docs.astral.sh/uv/).

```bash
cd backend
uv sync
uv run pytest      # 45 tests
uv run ruff check .
```

## License

MIT, see [LICENSE](LICENSE).
