import asyncio
import os
import secrets
import shutil
import tempfile
import time
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .audio import MAX_BYTES, Problem, frames, normalize, render
from .policy import DEFAULTS, Edits, Plan, analyze, spans, timeline, verify
from .speech import display, provider, transcribe


@dataclass
class Session:
    root: Path
    seen: float = field(default_factory=time.monotonic)
    stage: str = "idle"
    progress: str = ""
    error: str = ""
    cache: dict = field(default_factory=dict)
    checks: dict = field(default_factory=dict)
    rows: list = field(default_factory=list)
    labels: list = field(default_factory=list)
    decisions: dict = field(default_factory=dict)
    plan: Plan | None = None
    outputs: list = field(default_factory=list)
    cancelled: bool = False

    @property
    def source(self):
        return self.root / "original.wav"

    def update(self, message):
        if self.cancelled:
            raise Problem("Session deleted.")
        self.progress = message

    def prepare(self):
        upload = self.root / "upload"
        if upload.exists():
            normalize(upload, self.source)
            upload.unlink()
        words, _ = transcribe(self.source, self.cache, self.update)
        self.rows = timeline(words, frames(self.source))

    def clear_outputs(self):
        self.outputs = []
        for path in self.root.glob("edit-*.wav"):
            path.unlink(missing_ok=True)

    def detect(self, plan):
        self.clear_outputs()
        # A completed analysis can be explicitly rerun. Resume a failed or
        # partially classified run only for the exact same instruction and rules.
        if self.plan != plan or (
            self.labels and not any(row["review_required"] for row in self.labels)
        ):
            self.decisions.clear()
        self.labels = []
        self.plan = plan
        self.labels = analyze(self.rows, plan, self.update, cache=self.decisions)

    def build(self, edits):
        self.clear_outputs()
        for i, audience in enumerate(self.plan.audiences):
            path = self.root / f"edit-{i}.wav"
            self.stage = "edit"
            self.update(f"Editing {audience.name}")
            render(self.source, path, spans(self.rows, edits, i))
            self.stage = "verify"

            def status(msg, name=audience.name):
                self.update(f"{name} · {msg}")

            status("Re-transcribing export")
            try:
                warnings = verify(
                    path, self.checks, self.plan, self.rows, edits, i, status
                )
            except Problem as e:
                warnings = [f"Verification incomplete. {e}"]
            if any(
                row["review_required"] and actions[i] == "keep"
                for row, actions in zip(self.labels, edits.actions, strict=True)
            ):
                warnings.append(
                    "This version keeps speech without a valid AI decision. Listen before sharing."
                )
            self.outputs.append(
                {"name": audience.name, "warnings": warnings, "index": i}
            )
        for row, actions, reason in zip(
            self.labels, edits.actions, edits.reasons, strict=True
        ):
            row.update(actions=actions, reason=reason)


sessions: dict[str, Session] = {}


def discard(token):
    s = sessions.pop(token)
    s.cancelled = True
    if s.stage == "idle":
        shutil.rmtree(s.root, ignore_errors=True)


async def expire():
    while True:
        await asyncio.sleep(60)
        for key, s in list(sessions.items()):
            if s.stage == "idle" and time.monotonic() - s.seen > 1800:
                discard(key)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(expire())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        for token in list(sessions):
            discard(token)


app = FastAPI(title="VoiceSplit AI", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip().rstrip("/")
        for origin in os.getenv("FRONTEND_ORIGIN", "http://localhost:3000").split(",")
        if origin.strip()
    ],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Studio-Key"],
)


@app.middleware("http")
async def private(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {
            "detail": "Check the recording, instruction, unique audience names and edit choices."
        },
        status_code=422,
    )


def current(authorization: str = Header("")):
    token = authorization.removeprefix("Bearer ")
    s = sessions.get(token)
    if not s:
        raise HTTPException(404, "Session expired or deleted.")
    s.seen = time.monotonic()
    return s


def idle(s: Session = Depends(current)):
    if s.stage != "idle":
        raise HTTPException(409, "Processing is still in progress.")
    return s


def execute(s, operation, *args):
    try:
        operation(*args)
    except Problem as e:
        s.error = str(e)
    except Exception:
        s.error = (
            "Processing failed. No result was certified. Retry with a shorter clip."
        )
    finally:
        s.progress = ""
        s.seen = time.monotonic()
        s.stage = "idle"
        if s.cancelled:
            shutil.rmtree(s.root, ignore_errors=True)


def start(s, tasks, stage, operation, *args):
    s.error = ""
    s.stage = stage
    tasks.add_task(execute, s, operation, *args)
    return {"stage": stage}


@app.get("/config")
async def config():
    return {
        "audiences": DEFAULTS,
        "configured": bool(provider()),
        "locked": bool(os.getenv("STUDIO_KEY")),
    }


@app.post("/sessions", status_code=202)
async def create(
    file: UploadFile, tasks: BackgroundTasks, x_studio_key: str = Header("")
):
    if not secrets.compare_digest(
        os.getenv("STUDIO_KEY", "").encode(), x_studio_key.encode()
    ):
        raise HTTPException(403, "Check your studio access key.")
    if not provider():
        raise HTTPException(
            503,
            "Set GEMINI_API_KEY or SARVAM_API_KEY in backend/.env and restart the server.",
        )
    if Path(file.filename or "").suffix.lower() not in (".wav", ".mp3", ".m4a"):
        raise HTTPException(415, "Upload a WAV, MP3 or M4A.")
    if not file.size or file.size > MAX_BYTES:
        raise HTTPException(413, "Choose a nonempty recording up to 64 MiB.")
    if len(sessions) >= 6:
        raise HTTPException(
            503, "Studio busy. Delete an unused session or try again later."
        )
    token = secrets.token_urlsafe(32)
    s = Session(Path(tempfile.mkdtemp(prefix="voicesplit-")))
    sessions[token] = s
    s.stage = "upload"
    try:
        with (s.root / "upload").open("wb") as target:
            while data := await file.read(1024 * 1024):
                target.write(data)
    except BaseException:
        s.stage = "idle"
        discard(token)
        raise
    return {"token": token, **start(s, tasks, "transcribe", s.prepare)}


@app.get("/session")
async def status(s: Session = Depends(current)):
    return {
        "stage": s.stage,
        "message": s.progress,
        "error": s.error,
        "rows": s.labels or [display(r) for r in s.rows] if s.stage == "idle" else [],
        "outputs": s.outputs if s.stage == "idle" else [],
    }


@app.post("/transcribe", status_code=202)
async def retry(tasks: BackgroundTasks, s: Session = Depends(idle)):
    if s.rows:
        raise HTTPException(409, "Recording already transcribed.")
    return start(s, tasks, "transcribe", s.prepare)


@app.post("/analyze", status_code=202)
async def detect(plan: Plan, tasks: BackgroundTasks, s: Session = Depends(idle)):
    if not s.rows:
        raise HTTPException(409, "Transcribe first.")
    return start(s, tasks, "detect", s.detect, plan)


@app.post("/export", status_code=202)
async def build(edits: Edits, tasks: BackgroundTasks, s: Session = Depends(idle)):
    if (
        not s.labels
        or len(edits.actions) != len(s.rows)
        or len(edits.reasons) != len(s.rows)
        or any(len(a) != len(s.plan.audiences) for a in edits.actions)
        or any(len(r) > 600 for r in edits.reasons)
    ):
        raise HTTPException(
            422, "Review every segment for every audience before export."
        )
    return start(s, tasks, "edit", s.build, edits)


@app.get("/audio/{index}")
async def audio(index: int, s: Session = Depends(idle)):
    if index == -1 and s.rows:
        return FileResponse(s.source, media_type="audio/wav")
    if not 0 <= index < len(s.outputs):
        raise HTTPException(404, "Export unavailable.")
    return FileResponse(s.root / f"edit-{index}.wav", media_type="audio/wav")


@app.delete("/session")
async def delete(authorization: str = Header(""), s: Session = Depends(current)):
    discard(authorization.removeprefix("Bearer "))
    return {"deleted": True}
