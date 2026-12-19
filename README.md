# Longevity Health - Fitness Assessment & Session Management Backend

REST backend for **Longevity Health Pvt. Ltd.**: client & trainer management, conflict-free session booking,
fitness assessments with automatic BMI, asynchronous PDF reports with an AI-generated summary, and device telemetry ingestion.

**Stack:** Python 3.12 · Django 5.2 · Django REST Framework · PostgreSQL 16 · Celery + Redis · ReportLab ·
drf-spectacular (Swagger/OpenAPI) · Docker Compose · Pytest · GitHub Actions

---

## 1. Verification status (read this first)

This project was written in a sandbox **without network access, PostgreSQL, Redis, Docker or Django installed**, so
the following was verified there and the rest is verified by *your first CI run*:

| Verified in the sandbox (executed) | Not executable there - run it first |
|---|---|
| All Python files compile; static scan found no undefined names / unresolved project imports | `python manage.py migrate` (migrations are hand-written) |
| BMI maths and WHO categories (incl. rounding) | `pytest` (the Django/DRF/Postgres suite) |
| Mock AI service output and rule branches | `docker compose up --build` |
| **Real PDF generation with ReportLab** (rendered and visually inspected, special characters escaped) | `spectacular --validate` |
| `docker-compose.yml` and CI workflow parse as valid YAML; `entrypoint.sh` passes `bash -n` | |

Run this once after cloning - it is exactly what CI does:

```bash
python manage.py makemigrations --check --dry-run   # fails if the hand-written migrations drift from the models
python manage.py migrate
pytest
```

If `makemigrations --check` reports drift, run `python manage.py makemigrations`, commit the result and re-run.
If anything else fails, that is a genuine bug I could not observe - please report the traceback.

---

## 2. Quick start

### Docker (recommended)

```bash
cp .env.example .env            # then set DJANGO_SECRET_KEY, POSTGRES_PASSWORD, DEVICE_API_KEYS
docker compose up --build       # db, redis, web (migrates + gunicorn), worker (celery)
docker compose exec web python manage.py createsuperuser
```

* API: http://localhost:8000/api/v1/ · Swagger UI: http://localhost:8000/api/docs/ · ReDoc: `/api/redoc/` · OpenAPI JSON: `/api/schema/`
* Health: http://localhost:8000/health/ · Admin: `/admin/`

> The container health-check calls `http://localhost:8000/health/`, so keep `localhost` in `DJANGO_ALLOWED_HOSTS`
> and do not enable `SECURE_SSL_REDIRECT` on the container itself (terminate TLS at your proxy).

### Local (without Docker)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # POSTGRES_HOST=localhost, REDIS_URL=redis://localhost:6379/0 ; settings auto-load .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
celery -A config worker -l info # in a second terminal
```

### Authentication

```bash
curl -X POST localhost:8000/api/v1/auth/token/ -d username=admin -d password=...    # -> {"token": "..."}
curl -H "Authorization: Token <token>" localhost:8000/api/v1/clients/
```
Devices authenticate with `X-Device-Key: <one of DEVICE_API_KEYS>` and can only **POST** readings.

---

## 3. Configuration (environment variables)

No credentials live in code. `DJANGO_SECRET_KEY`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` are **required** (startup fails clearly without them).

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | - (required) | Django secret |
| `DJANGO_DEBUG` / `DJANGO_ALLOWED_HOSTS` | `false` / `localhost,127.0.0.1` | |
| `TIME_ZONE` | `Asia/Kolkata` | Timezone in which trainer working hours are interpreted |
| `POSTGRES_DB/USER/PASSWORD/HOST/PORT` | host `localhost`, port `5432` | Database |
| `REDIS_URL` | `redis://localhost:6379/0` | Celery broker + result backend |
| `DEVICE_API_KEYS` | empty (no device can authenticate) | Comma-separated device keys |
| `AI_SUMMARY_GENERATOR` | `apps.ai.mock.MockSummaryGenerator` | Dotted path of the AI provider |
| `BOOKING_MIN/MAX_DURATION_MINUTES` | `15` / `240` | Session length limits |
| `REPORT_STALE_AFTER_SECONDS` | `600` | When a stuck `processing` report may be re-claimed |
| `MEDIA_ROOT` | `./media` | Where PDFs are stored |

---

## 4. Architecture

```
                    +------------------------- Django / DRF (gunicorn) --------------------------+
 Client/Staff ----> |  clients   trainers   scheduling   assessments   devices                    |
 (Token auth)       |   CRUD     CRUD +     services.py    serializers    X-Device-Key auth       |
                    |            availability  (locks,      + services                           |
 Device ----------> |                          constraints)    |                                  |
 (X-Device-Key)     +--------------|----------------|----------|----------------------------------+
                                   v                v          | transaction.on_commit -> .delay()
                             PostgreSQL <-----------+          v
                     (FKs, CHECK, EXCLUDE/GiST)           Redis (broker)
                                   ^                           |
                                   |                           v
                                   +----------------- Celery worker: generate_assessment_report
                                                        1. claim report (row lock)   PENDING -> PROCESSING
                                                        2. snapshot -> AI service    (apps/ai, pluggable)
                                                        3. snapshot + summary -> PDF (ReportLab)
                                                        4. store file                -> COMPLETED | FAILED
```

```
apps/
  core/         TimeStampedModel, 409 ConflictError, PROTECT->409 delete mixin, /health/
  clients/      Client CRUD
  trainers/     Trainer CRUD + weekly TrainerAvailability windows
  scheduling/   Session model, DB exclusion constraints, services.py (booking rules), exceptions
  assessments/  Assessment + AssessmentReport, calculations.py (BMI), pdf.py, tasks.py, services.py
  ai/           Provider-agnostic summary service (base / schemas / mock / factory) - no Django models
  devices/      DeviceReading, API-key authentication
config/         settings, settings_test, celery, urls
tests/          pytest suite
```

### Key design decisions

1. **Double-booking is prevented at three layers.** (a) Application checks inside `transaction.atomic()` produce friendly
   errors; (b) the trainer and client rows are locked with `SELECT ... FOR UPDATE` (always trainer first, then client, so
   there is a single global lock order and no deadlocks) which serialises competing bookings; (c) **PostgreSQL `EXCLUDE USING gist`
   constraints** (`TSTZRANGE(start,end) WITH &&` AND `trainer WITH =`, and the same for `client`) make an overlapping row
   impossible to commit even if code paths are bypassed (admin, scripts, future services). Ranges are half-open `[start, end)`,
   so back-to-back sessions are legal. Cancelled sessions are excluded from the constraint via a partial `condition`, so a cancelled slot is
   immediately re-bookable. A raced request that slips past (a)/(b) hits (c); the SQLSTATE `23P01` is translated to HTTP 409.
   This needs the `btree_gist` extension - created by the first scheduling migration.
2. **Trainer availability** is modelled as recurring weekly windows in `settings.TIME_ZONE`. A session must be fully covered
   by the trainer's windows (adjacent windows such as 09-12 + 12-17 are merged) and must not cross midnight.
3. **Business rules live in `services.py`**, not in views/serializers. Serializers validate *shape*; services own
   *state transitions and concurrency*. Domain errors map to semantic HTTP codes: 400 invalid data, 409 conflict / invalid state, 422 trainer unavailable.
4. **BMI is derived, never trusted.** It is computed in `Assessment.save()` from `Decimal` weight/height (half-up, 1 dp) and is read-only
   in the API. Ranges are enforced twice - serializer messages for users, `CHECK` constraints for integrity - from one shared `limits.py`.
5. **Reports are asynchronous and idempotent.** `POST .../report/` returns `202` immediately. The Celery job is enqueued with
   `transaction.on_commit` (the worker can never race ahead of the row). The task *claims* the report atomically
   (`PENDING -> PROCESSING` under a row lock) so redelivered messages (`acks_late`) are no-ops, and a `PROCESSING` report older than
   `REPORT_STALE_AFTER_SECONDS` (crashed worker) is re-claimable. Failures are caught, stored in `error_message`, and the status becomes `FAILED`;
   re-POSTing a failed report re-queues it. `?regenerate=true` rebuilds a completed one.
6. **The AI layer is a seam, not a feature flag.** `apps/ai` has no Django-model dependency: it receives an immutable
   `AssessmentSnapshot` and returns text. `AI_SUMMARY_GENERATOR` is a dotted path resolved by `get_summary_generator()`, which verifies it subclasses
   `SummaryGenerator`. The PDF builder is equally decoupled (snapshot in, bytes out).
7. **Health data is not publicly served.** PDFs live in `MEDIA_ROOT` but there is deliberately no `MEDIA_URL` route; they are only reachable via
   the authenticated download endpoint. For multi-node production, point `STORAGES["default"]` at S3-compatible storage (the web and worker containers
   here share a Docker volume).
8. **Devices use a separate credential.** A shared `X-Device-Key` (constant-time compared) lets hardware push telemetry without a user account,
   but a device principal cannot list or read any data (`403`). Staff tokens may also post.
9. **Deletion policy.** Relations from sessions/assessments/readings use `PROTECT`; deleting a client or trainer with history returns `409` ("deactivate instead").
   Sessions are never hard-deleted - they are cancelled, preserving the audit trail.

### Swapping in a real AI provider

```python
# apps/ai/anthropic_provider.py  (example - not shipped, needs its own dependency & key)
from apps.ai.base import AIServiceError, SummaryGenerator

class AnthropicSummaryGenerator(SummaryGenerator):
    def generate_summary(self, snapshot):
        try:
            ...  # call the provider using snapshot fields, return plain text
        except Exception as exc:
            raise AIServiceError(str(exc)) from exc   # -> report FAILED with this message
```
Then set `AI_SUMMARY_GENERATOR=apps.ai.anthropic_provider.AnthropicSummaryGenerator` and the provider's API key in the environment. No other code changes.

---

## 5. API reference (`/api/v1`)

All endpoints require `Authorization: Token <token>` unless noted. Lists are paginated (`?page=`, 20/page) and support `?search=` and `?ordering=`.
Full, interactive documentation: **`/api/docs/`**.

| Method & path | Description |
|---|---|
| `POST /auth/token/` | Obtain a token (no auth) |
| `GET/POST /clients/` · `GET/PUT/PATCH/DELETE /clients/{id}/` | Client CRUD. Filters: `is_active`, `gender`. Delete -> 409 if history exists |
| `GET/POST /trainers/` · `GET/PUT/PATCH/DELETE /trainers/{id}/` | Trainer CRUD. Filters: `is_active`, `specialization` |
| `GET/POST /trainer-availability/` · `.../{id}/` | Weekly working windows (`weekday` 0=Mon..6=Sun). Filters: `trainer`, `weekday`. Overlaps rejected |
| `GET/POST /sessions/` | List (filters: `status`, `trainer`, `client`, `start_from`, `start_to`) / book a session |
| `GET/PUT/PATCH /sessions/{id}/` | Retrieve / reschedule / edit notes (scheduled sessions only) |
| `POST /sessions/{id}/cancel/` | Body `{"reason": "..."}` optional. Frees the slot |
| `POST /sessions/{id}/complete/` | Mark a started session completed |
| `GET/POST /assessments/` · `GET/PUT/PATCH/DELETE /assessments/{id}/` | Assessments (BMI auto-calculated). Filters: `client`, `trainer`, `session`, `assessed_from`, `assessed_to` |
| `POST /assessments/{id}/report/` | Request PDF generation -> `202` (queued) or `200` (already pending/processing/completed). `?regenerate=true` rebuilds |
| `GET /assessments/{id}/report/` | Report status: `pending` / `processing` / `completed` / `failed`, summary, error, timestamps, `download_url` |
| `GET /assessments/{id}/report/download/` | The PDF (`409` unless `completed`) |
| `POST /device-readings/` | Ingest `{device_id, session, intensity (0-100), duration_seconds, temperature_celsius, recorded_at?}`. Accepts `X-Device-Key` **or** a user token |
| `GET /device-readings/` · `/{id}/` | Query telemetry (users only). Filters: `session`, `device_id`, `recorded_from`, `recorded_to` |
| `GET /health/` | Liveness/readiness (no auth) |

**Status codes:** `201` created · `202` report queued · `400` validation · `401` unauthenticated · `403` forbidden (device key reading data) ·
`404` · `409` booking conflict / invalid state / dependants exist · `422` trainer inactive or not working at that time.

### Example flow

```bash
H='Content-Type: application/json'; A='Authorization: Token <token>'
curl -X POST localhost:8000/api/v1/sessions/ -H "$H" -H "$A" -d '{
  "client": 1, "trainer": 1, "start_time": "2026-12-21T10:00:00+05:30", "end_time": "2026-12-21T11:00:00+05:30"}'
curl -X POST localhost:8000/api/v1/assessments/ -H "$H" -H "$A" -d '{
  "client": 1, "session": 1, "trainer": 1, "weight_kg": "70", "height_cm": "175",
  "body_fat_percentage": "22.5", "muscle_mass_kg": "30"}'                         # -> bmi 22.9
curl -X POST localhost:8000/api/v1/assessments/1/report/ -H "$A"                  # -> 202 pending
curl localhost:8000/api/v1/assessments/1/report/ -H "$A"                          # -> completed
curl -OJ localhost:8000/api/v1/assessments/1/report/download/ -H "$A"             # PDF
curl -X POST localhost:8000/api/v1/device-readings/ -H "$H" -H 'X-Device-Key: <key>' -d '{
  "device_id": "cryo-01", "session": 1, "intensity": 55, "duration_seconds": 600, "temperature_celsius": "36.5"}'
```

---

## 6. Testing & CI

```bash
pytest --cov=apps --cov-report=term-missing
```
Tests need PostgreSQL (the overlap guarantees are PostgreSQL features) - set the `POSTGRES_*` variables (or `.env`). They use `config.settings_test`
(eager Celery, temp media dir, fast hasher). Coverage of the suite:

* **Sessions:** create/retrieve, every overlap shape, client double-booking, back-to-back allowed, cancelled slot reusable, working-hours / midnight / merged-window rules,
  inactive participants, invalid data, reschedule (incl. conflict leaves data unchanged), cancel/complete state machine, filters,
  **DB-level exclusion & check constraints bypassing the API**, and a **two-thread concurrent booking race** (exactly one `201`, one `409`).
* **Assessments:** BMI calculation & recalculation, client-supplied BMI ignored, parametrised invalid measurements, cross-field rules, DB `CHECK`s.
* **Reports:** `pending -> completed` lifecycle, download, idempotency, regenerate, failure + retry, provider swap via settings, duplicate delivery, stale-claim recovery.
* **Devices:** key/token auth, invalid payloads, cancelled/unknown session, read isolation. **Platform:** health, OpenAPI contents, Swagger UI, token flow.

`.github/workflows/ci.yml` (Postgres service) runs: `manage.py check` -> `makemigrations --check` -> `migrate` -> `spectacular --validate` -> `pytest --cov`, then builds the Docker image and validates the compose file.

## 7. Known limitations / next steps

* PDFs use the built-in Helvetica font (Latin-1). Names in other scripts (e.g. Malayalam) need a bundled TTF registered with ReportLab.
* Trainer availability has no per-date exceptions (holidays/leave) - add an `AvailabilityException` model and check it in `_ensure_within_availability`.
* Throttling, audit logging and role-based permissions (trainer vs. admin) are not implemented; all authenticated users have full access.
* Report files are local-disk; use object storage when running more than one host.
