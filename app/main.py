"""App entry point: creates tables, registers routers and middleware."""
import logging
import time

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


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
