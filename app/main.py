"""App entry point: creates tables, registers routers and middleware."""
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # read .env before anything reads os.getenv

from fastapi import FastAPI, Request  # noqa: E402

from .database import Base, engine  # noqa: E402
from .routers import applications, mail, resumes  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("job_tracker")

# Fine for a small project. A larger one would use Alembic migrations instead.
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Job Application Tracker",
    description="Track job applications, the resume version sent to each, "
    "and update statuses automatically from your inbox.",
    version="1.0.0",
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Logs every request with its status code and how long it took."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.1f}"
    log.info("%s %s -> %s (%.1f ms)", request.method, request.url.path, response.status_code, elapsed_ms)
    return response


app.include_router(applications.router)
app.include_router(resumes.router)
app.include_router(mail.router)


# ---------- Django admin, mounted inside FastAPI ----------
# Django is a WSGI (sync) app and FastAPI is ASGI (async). a2wsgi's WSGIMiddleware
# adapts one to the other: requests under /admin go to Django, everything else
# stays in FastAPI. Both use the same database.
def _mount_django_admin(fastapi_app: FastAPI) -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "admin_panel.settings")
    import django
    from a2wsgi import WSGIMiddleware
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from fastapi.staticfiles import StaticFiles

    django.setup()
    # Creates only Django's own tables (users, sessions, admin log). The tracker
    # models are managed=False, so Django never touches the tables SQLAlchemy owns.
    # uvicorn imports this module inside its event loop, and Django refuses to run
    # DB code from async context, so the migration runs in a plain worker thread.
    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(call_command, "migrate", interactive=False, verbosity=0).result()

    admin_static = Path(django.__file__).parent / "contrib" / "admin" / "static"
    fastapi_app.mount("/admin-static", StaticFiles(directory=admin_static), name="admin-static")
    fastapi_app.mount("/admin", WSGIMiddleware(get_wsgi_application()), name="django-admin")


_mount_django_admin(app)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
