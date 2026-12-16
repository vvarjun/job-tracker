# Job Application Tracker API

A FastAPI backend that tracks job applications and the resume version sent to each one. It reads your inbox and updates application statuses automatically: interview invites, assessments, offers and rejections.

**Stack:** Python · FastAPI · Django admin · SQLAlchemy 2.0 · Pydantic v2 · SQLite/PostgreSQL · IMAP · pytest

## Features

- **Applications:** full CRUD, filtering by status and company, pagination, and stats including a response rate
- **Resumes:** upload PDF/DOCX files with type and size checks, download them, and see how many applications used each version
- **Mail sync:** read recent emails over IMAP, detect what each one means, match it to the right company, and move the application's status forward
- **Django admin at `/admin`**, mounted inside the FastAPI app on the same database: search, filters, coloured status badges, bulk "mark as interview/offer/rejected" actions, and the matched emails shown inline on each application
- **Request logging middleware** with a timing header on every response
- **28 tests** that use a throwaway database and a fake mail server, including admin login and an admin → API round trip

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # optional: add your IMAP settings for mail sync
uvicorn app.main:app --reload
```

Then open **http://127.0.0.1:8000/docs**. You can try every endpoint there, including resume upload.

For the admin panel, create a login once, then open **http://127.0.0.1:8000/admin**:

```bash
python manage.py createsuperuser
```

```bash
pytest -q
```

## API

| Method | Path | What it does |
|---|---|---|
| POST | `/applications` | Create an application |
| GET | `/applications?status=interview&company=cek` | List with filters and pagination |
| GET | `/applications/stats` | Counts by status and response rate |
| GET / PATCH / DELETE | `/applications/{id}` | Read, partially update or delete one application |
| POST | `/resumes` | Upload a resume (multipart: `label` + `file`) |
| GET | `/resumes` | List resumes with how often each was used |
| GET | `/resumes/{id}/download` | Download the file |
| DELETE | `/resumes/{id}` | Delete a resume; its applications are kept |
| POST | `/mail/sync?days=14` | Read your inbox and update statuses |
| GET | `/mail/events?application_id=1` | Emails matched to an application |
| — | `/admin` | Django admin panel (login required) |

## Project structure

```
app/
├── main.py              # app setup, middleware, routers
├── database.py          # engine, session, get_db dependency
├── models.py            # SQLAlchemy tables: Application, Resume, EmailEvent
├── schemas.py           # Pydantic request/response models
├── routers/
│   ├── applications.py  # CRUD + stats
│   ├── resumes.py       # file upload/download
│   └── mail.py          # inbox sync
└── services/
    ├── email_parser.py  # classify(), match_company(), should_update(): pure functions
    └── mail_client.py   # IMAP client (third-party integration)
admin_panel/             # Django, used only for its admin site
├── settings.py          # reads the same DATABASE_URL as FastAPI
├── urls.py
└── tracker/
    ├── models.py        # Django models for the same tables, managed = False
    └── admin.py         # list pages, filters, badges, bulk actions, inlines
manage.py                # createsuperuser and other Django commands
tests/                   # pytest: API, uploads, email logic, sync, admin
```

---

# Interview walkthrough

## How it maps to the job description

| Requirement | Where it is |
|---|---|
| Python backend services | The whole `app/` package, split into routers (HTTP), services (logic) and models (data) |
| REST APIs with FastAPI | `routers/`: correct methods, status codes (201, 204, 400, 404, 413, 415, 422, 502, 503), validation |
| Databases | SQLAlchemy ORM, relationships, foreign keys with `ON DELETE`, `GROUP BY` queries; switch to PostgreSQL with one env var |
| Clean, reusable code | Pure functions in `email_parser.py`, a shared `_get_or_404`, and dependency injection with `Depends` |
| Third-party integration | `mail_client.py`: IMAP with a timeout, read-only mailbox access and clear error types |
| Debug and optimize | Timing middleware; avoiding N+1 queries in `list_resumes`; reading only 5 MB + 1 byte of an upload |
| Git and best practices | `.gitignore` keeps out secrets and data, config comes from `.env`, and there are tests |

## The 60-second pitch

> "I built a job application tracker in FastAPI. It's a REST API with SQLAlchemy, where each application is linked to the resume version I sent. The interesting part is the email integration. It reads my inbox over IMAP, works out whether each email is an interview invite, an assessment or a rejection, matches it to the right company, and updates the status. I kept the email logic as pure functions so it's easy to unit test, and I made the sync idempotent and forward-only, so syncing twice or reading an old email never corrupts the data. It has 22 pytest tests, including the sync endpoint tested with a fake mail client."

## Design decisions you should be able to explain

1. **Routers, services and models are separate.** Routers only handle HTTP. `email_parser.py` has no database or network code, so its tests run in milliseconds. This is the same idea as Controller → Service → Repository in Spring.
2. **The sync is idempotent.** Each email's `Message-ID` is stored with a `UNIQUE` constraint, and already-seen IDs are skipped. You can run the sync any number of times and get the same result.
3. **Statuses only move forward** (`should_update`). Emails are processed oldest first. An old "thanks for applying" email can't move an application back from *interview*, and *rejected* is final. Without this rule, the order the emails arrive in would corrupt the data.
4. **Rejection is checked before interview.** Rejection emails often say "thank you for interviewing with us… unfortunately…". The test `test_rejection_wins_over_interview_words` covers this.
5. **Uploads are handled safely.** The extension is checked against an allow-list. Only `MAX_BYTES + 1` bytes are read, so a huge file is rejected without loading it into memory. The file is saved under a random UUID, never the user's filename, which blocks path traversal like `../../evil.pdf` (there's a test for this). The file is deleted only after the database commit succeeds.
6. **No N+1 queries.** `list_resumes` gets every resume and its usage count in a single `LEFT JOIN … GROUP BY` query instead of one query per resume.
7. **PATCH uses `exclude_unset=True`,** so it only changes the fields the client actually sent. That's the difference between PATCH and PUT.
8. **Errors are mapped clearly.** Missing mail config returns 503. If the mail server fails, the API returns 502 (bad gateway) because the problem is the external service, not the request.
9. **Secrets come from environment variables.** There are no passwords in the code, `.env` is in `.gitignore`, and Gmail needs an App Password rather than your real one. The mailbox is opened read-only and messages are fetched with `BODY.PEEK[]`, so nothing is marked as read.
10. **The tests are isolated.** Each test gets a fresh database and upload folder. The mail client is replaced with `app.dependency_overrides`, the same idea as Mockito's `@MockBean`.
11. **Django and FastAPI run in one app.** FastAPI is ASGI (async) and Django is WSGI (sync). `a2wsgi.WSGIMiddleware` adapts Django so it can be mounted at `/admin`. Every other path stays in FastAPI. I used Django only for what it does best, the admin panel, rather than rebuilding one.
12. **SQLAlchemy owns the schema; Django only reads and writes rows.** The Django models use `managed = False` and the same table names, so Django never creates or changes these tables. Django's `migrate` creates only its own tables (users, sessions). SQLAlchemy stores enum *names* such as `INTERVIEW`, so the Django `choices` use the same values. The test `test_change_in_admin_is_visible_to_api` checks that the two agree.
13. **A Django pitfall: async context.** uvicorn imports the app inside its event loop, and Django refuses to run database code there (`SynchronousOnlyOperation`). The one-time startup migration therefore runs in a worker thread. Requests are fine, because the WSGI adapter already runs Django in a threadpool.
14. **Admin and API rules are kept in step.** Resumes can't be added in the admin, because uploads must go through `POST /resumes` for type and size checks. Deleting a resume in the admin also deletes its file, just like the API.

## Likely follow-up questions

- **"How would you scale the sync?"** Move it out of the request into a background job (Celery/RQ or FastAPI `BackgroundTasks`) on a schedule. Store the last synced date so only new mail is fetched. Use the Gmail API with OAuth instead of IMAP.
- **"Why not keep the files in the database?"** Large binary data makes the database bigger and backups slower. In production I'd use S3 and keep only the key in the database.
- **"How would you add users?"** Add a `users` table and JWT auth with `OAuth2PasswordBearer`, then put a `user_id` foreign key on every table and filter every query by the current user.
- **"What are the limits of keyword matching?"** Unusual wording gets missed, and a company name that's a common word can cause false matches. Next steps would be matching on the sender's domain, or an LLM classifier, with a review screen for low-confidence matches.
- **"Why use both Django and FastAPI?"** FastAPI suits the API: it's async-friendly, uses Pydantic and generates docs automatically. Django's admin gives me a complete back office for free. In a bigger system I'd run them as separate services sharing the database. Mounting them together keeps one process for a small project. The trade-off is that the table structure is described twice, so the tests check that both sides agree.
- **"Why `create_all` instead of migrations?"** It's fine for a demo. In production I'd use Alembic so schema changes are versioned, like Flyway or Liquibase.
- **"Sync or async endpoints?"** The routes are plain `def`, so FastAPI runs them in a threadpool. That's correct here because SQLAlchemy sessions and `imaplib` are blocking. `async def` only helps if the libraries are async too.

## Ideas to extend it

- A simple frontend: a Streamlit or React page that shows applications as a kanban board
- Scheduled sync and a weekly email summary
- Gmail API with OAuth2 instead of IMAP
- Docker and docker-compose with PostgreSQL
