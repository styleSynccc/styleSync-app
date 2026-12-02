import base64
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StrictInt

from .auth import current_uid
from .config import GenerationMode, MAX_TRYON_MODE, TRYON_MODE_CREDITS, Settings, get_settings
from .generation_cost import select_generation_mode
from .errors import ImageValidationError, PipelineError
from .fashn_api import FashnApiTryOnEngine
from .hijab import HijabAnalyzer, NullHijabAnalyzer
from .hosted_uploads import create_hosted_twin, create_hosted_wardrobe_item
from .pipeline import create_twin
from .storage import (
    LocalResultStore,
    LocalTwinStore,
    LocalWardrobeStore,
    ResultStore,
    TwinStore,
    WardrobeStore,
)
from .tryon import TryOnEngine, create_tryon
from .wardrobe import create_wardrobe_item
from .inspo import create_inspo


class TryOnRequest(BaseModel):
    twinId: str
    # garmentItemId remains accepted for older app builds. New clients send
    # garmentItemIds so a top and pants can be applied in one request.
    garmentItemId: str | None = None
    garmentItemIds: list[str] | None = None
    hijabItemId: str | None = None
    confirmedCredits: StrictInt | None = None
    generationMode: GenerationMode = MAX_TRYON_MODE


def build_tryon_engine(settings: Settings) -> TryOnEngine:
    return FashnApiTryOnEngine(
        settings.fashn_api_key,
        settings.fashn_api_url,
        settings.tryon_worker_timeout_seconds,
    )

_CHUNK = 1 << 20
_MULTIPART_OVERHEAD = 1 << 20


async def read_limited(file: UploadFile, limit: int) -> bytes:
    """Read the upload, aborting as soon as it exceeds `limit`."""
    chunks, total = [], 0
    while chunk := await file.read(_CHUNK):
        total += len(chunk)
        if total > limit:
            raise ImageValidationError(f"File too large. Max is {limit / 1_000_000:.0f}MB.")
        chunks.append(chunk)
    return b"".join(chunks)


def create_app(
    *,
    settings: Settings | None = None,
    engine=None,
    hijab_analyzer: HijabAnalyzer | None = None,
    store: TwinStore | None = None,
    wardrobe_store: WardrobeStore | None = None,
    tryon_engine: TryOnEngine | None = None,
    result_store: ResultStore | None = None,
    load_hijab_model: bool = False,
    inspo_engine=None,
    hosted_demo: bool = False,
) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if hosted_demo:
            yield
            return
        if engine is None:
            from .engine import ModelEngine  # loads the models

            app.state.engine = ModelEngine(settings)
        else:
            app.state.engine = engine
        if hijab_analyzer is None and load_hijab_model:
            from .hijab_mediapipe import load_hijab_analyzer

            app.state.hijab_analyzer = load_hijab_analyzer(settings)
        yield

    app = FastAPI(title="StyleSync AI service", lifespan=lifespan)
    app.state.settings = settings
    app.state.hijab_analyzer = hijab_analyzer or NullHijabAnalyzer()
    app.state.store = store or LocalTwinStore(settings.data_dir)
    app.state.wardrobe_store = wardrobe_store or LocalWardrobeStore(settings.data_dir)
    app.state.tryon_engine = tryon_engine or build_tryon_engine(settings)
    app.state.result_store = result_store or LocalResultStore(settings.data_dir)
    app.state.inspo_engine = inspo_engine or FashnApiTryOnEngine(
        settings.fashn_api_key, settings.fashn_api_url,
        settings.tryon_worker_timeout_seconds,
    )

    if settings.cors_allow_all:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.middleware("http")
    async def reject_oversized(request: Request, call_next):
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > settings.max_upload_bytes + _MULTIPART_OVERHEAD:
            return JSONResponse(
                status_code=413,
                content={"success": False, "error_type": "PAYLOAD_TOO_LARGE",
                         "message": "Upload is too large."},
            )
        return await call_next(request)

    @app.exception_handler(PipelineError)
    async def pipeline_error_handler(request: Request, exc: PipelineError):
        body = {"success": False, "error_type": exc.code, "message": exc.message}
        if reason := getattr(exc, "reason", None):
            body["reason"] = reason
        return JSONResponse(status_code=exc.status_code, content=body)

    @app.get("/health")
    def health():
        engine = app.state.tryon_engine
        return {
            "status": "AI server is running",
            "tryon": {
                "engine": engine.name,
                "resolution": getattr(engine, "resolution", "local"),
                "generationMode": getattr(engine, "generation_mode", "local"),
                "creditsPerImage": getattr(engine, "credits_per_image", 0),
                "availableModes": TRYON_MODE_CREDITS,
            },
        }

    @app.post("/v1/twins", status_code=201)
    async def post_twin(
        request: Request,
        file: UploadFile = File(...),
        uid: str = Depends(current_uid),
    ):
        raw = await read_limited(file, settings.max_upload_bytes)
        if hosted_demo:
            result = await run_in_threadpool(
                create_hosted_twin, raw, uid, store=request.app.state.store, settings=settings,
            )
            return result.to_response()
        # Heavy CPU work: keep it off the event loop.
        result = await run_in_threadpool(
            create_twin,
            raw,
            uid,
            engine=request.app.state.engine,
            hijab_analyzer=request.app.state.hijab_analyzer,
            store=request.app.state.store,
            settings=settings,
        )
        return result.to_response()

    @app.get("/v1/twins")
    async def get_twins(request: Request, uid: str = Depends(current_uid)):
        twins = request.app.state.store.list(uid)
        return {
            "success": True,
            "twins": [
                {
                    "twinId": t.metadata.get("twinId"),
                    "metadata": t.metadata,
                    "personImageB64": base64.b64encode(t.processed_jpg).decode(),
                }
                for t in twins
            ],
        }

    @app.delete("/v1/twins/{twin_id}")
    def delete_twin(twin_id: str, request: Request, uid: str = Depends(current_uid)):
        request.app.state.store.delete(uid, twin_id)
        return {"success": True}

    @app.post("/v1/wardrobe", status_code=201)
    async def post_wardrobe_item(
        request: Request,
        file: UploadFile = File(...),
        category: str = Form(...),
        style: str | None = Form(None),
        uid: str = Depends(current_uid),
    ):
        raw = await read_limited(file, settings.max_upload_bytes)
        if hosted_demo:
            result = await run_in_threadpool(
                create_hosted_wardrobe_item, raw, uid, category, style,
                store=request.app.state.wardrobe_store, settings=settings,
            )
            return result.to_response()
        result = await run_in_threadpool(
            create_wardrobe_item,
            raw,
            uid,
            category,
            style,
            engine=request.app.state.engine,
            store=request.app.state.wardrobe_store,
            settings=settings,
        )
        return result.to_response()

    @app.get("/v1/wardrobe")
    async def get_wardrobe(request: Request, uid: str = Depends(current_uid)):
        items = request.app.state.wardrobe_store.list(uid)
        return {
            "success": True,
            "items": [
                {
                    "itemId": i.metadata.get("itemId"),
                    "metadata": i.metadata,
                    "itemImageB64": base64.b64encode(i.processed_jpg).decode(),
                }
                for i in items
            ],
        }

    @app.post("/v1/tryon", status_code=201)
    async def post_tryon(
        request: Request,
        body: TryOnRequest,
        uid: str = Depends(current_uid),
    ):
        garment_item_ids = body.garmentItemIds
        if garment_item_ids is None:
            garment_item_ids = [body.garmentItemId] if body.garmentItemId else []
        result = await run_in_threadpool(
            create_tryon,
            uid,
            body.twinId,
            garment_item_ids,
            body.hijabItemId,
            twin_store=request.app.state.store,
            wardrobe_store=request.app.state.wardrobe_store,
            tryon_engine=select_generation_mode(request.app.state.tryon_engine, body.generationMode),
            result_store=request.app.state.result_store,
            settings=settings,
            confirmed_credits=body.confirmedCredits,
        )
        return result.to_response()

    @app.post("/v1/inspo", status_code=201)
    async def post_inspo(
        request: Request,
        file: UploadFile = File(...),
        twinId: str = Form(...),
        confirmedCredits: int | None = Form(None),
        generationMode: GenerationMode = Form(MAX_TRYON_MODE),
        uid: str = Depends(current_uid),
    ):
        raw = await read_limited(file, settings.max_upload_bytes)
        result = await run_in_threadpool(
            create_inspo, uid, twinId, raw,
            twin_store=request.app.state.store,
            result_store=request.app.state.result_store,
            inspo_engine=select_generation_mode(request.app.state.inspo_engine, generationMode),
            settings=settings,
            confirmed_credits=confirmedCredits,
        )
        return result.to_response()

    return app


app = create_app(load_hijab_model=True, hosted_demo=os.getenv("STYLESYNC_HOSTED_DEMO") == "1")
