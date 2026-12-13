import asyncio
import os
import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from . import agent, files, speech

KEY = secrets.token_urlsafe(32)
STATIC = files.BASE / "voice/static"


@asynccontextmanager
async def startup(app):
    files.seed()
    yield


app = FastAPI(lifespan=startup, docs_url=None, redoc_url=None, openapi_url=None)
app.state.port = 8011
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def local(request: Request, call_next):
    h = request.headers
    host = h.get("host")
    port = app.state.port
    if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
        return JSONResponse({"detail": "Echo 1.1: otwórz adres z terminala."}, 403)
    # The landing page contains no API key or user data. Some browsers omit
    # navigation metadata or send Origin: null when following an external link.
    landing = (
        request.method == "GET"
        and request.url.path == "/"
        and h.get("sec-fetch-dest") in (None, "document")
    )
    if not landing and (
        h.get("origin") not in (None, "http://" + host)
        or h.get("sec-fetch-site") == "cross-site"
    ):
        return JSONResponse(
            {"detail": "Echo 1.1: wymagane lokalne źródło żądania."}, 403
        )
    if request.method == "POST":
        if h.get("x-echo-key") != KEY:
            return JSONResponse({"detail": "Odśwież stronę."}, 403)
        audio = request.url.path == "/api/speech"
        n = h.get("content-length", "")
        if not n.isdecimal() or len(n) > 6 or int(n) > (640000 if audio else 4096):
            return JSONResponse({"detail": "Nieprawidłowy rozmiar."}, 413)
        if h.get("content-type", "").split(";")[0] != (
            "application/octet-stream" if audio else "application/json"
        ):
            return JSONResponse({"detail": "Nieprawidłowy format."}, 415)
    response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
            "Permissions-Policy": "microphone=(self), camera=()",
        }
    )
    return response


@app.exception_handler(ValueError)
async def error(request, exc):
    return JSONResponse({"detail": str(exc)}, 400)


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/info")
def info():
    return dict(
        key=KEY,
        files=[p.name for p in files.files()],
        folder=str(files.ROOT),
        commands={k: v[0] for k, v in agent.COMMANDS.items()},
        voice=speech.PATH.exists() and not os.getenv("ECHO_TEXT_ONLY"),
        model=os.getenv("ECHO_MODEL", ""),
        code=bool(agent.code_path()),
    )


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Command(Body):
    text: str = Field(min_length=1, max_length=250)
    name: str = ""
    ai: StrictBool = False


class Confirm(Body):
    token: str
    approve: StrictBool


@app.post("/api/speech")
async def recognize(request: Request):
    if os.getenv("ECHO_TEXT_ONLY"):
        raise HTTPException(503, "Tryb tekstowy.")
    try:
        return {
            "text": await asyncio.to_thread(speech.transcribe, await request.body())
        }
    except (ImportError, OSError, RuntimeError) as e:
        raise HTTPException(503, "Sprawdź instalację Whisper lub wpisz komendę.") from e


@app.post("/api/plan")
def plan(c: Command):
    return agent.plan(c.text, c.name, c.ai)


@app.post("/api/confirm")
def confirm(c: Confirm):
    p = agent.take(c.token)
    if not c.approve:
        return {"text": "Anulowano."}
    try:
        return {"text": asyncio.run(agent.execute(p))}
    except ValueError:
        raise
    except Exception as e:
        raise HTTPException(
            503, "Operacja nie powiodła się. Sprawdź plik lub instalację."
        ) from e
