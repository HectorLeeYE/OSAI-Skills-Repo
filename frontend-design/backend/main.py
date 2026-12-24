"""FastAPI + WebSocket server for OSAI Mission Control & Network Topology Dashboard."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .config import (
    AppPaths,
    PublicSettings,
    SettingsUpdate,
    save_settings,
    to_public_settings,
)
from .models import (
    DashboardSnapshot,
    InterruptRequest,
    NudgeRecord,
    NudgeRequest,
    ObjectiveOverridePatch,
    ObserverInsights,
    TopologyEdge,
    TopologyNodeOverride,
)
from .nudges import enqueue_interrupt, enqueue_text_nudge, resend_nudge_by_id
from .observer import build_observer_context, save_insights, write_antigravity_request
from .parsers import save_objective_override
from .state import DashboardState
from .topology import (
    add_custom_edge,
    apply_node_override,
    delete_edge,
    reset_all_positions,
    reset_node_position,
)


def _resolve_paths() -> AppPaths:
    workspace = Path(os.getenv("WORKSPACE_DIR", "./sample-workspace")).resolve()
    static = Path(os.getenv("STATIC_DIR", "./static")).resolve()
    return AppPaths(workspace_dir=workspace, static_dir=static)


paths = _resolve_paths()
state = DashboardState(paths)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await state.start()
    try:
        yield
    finally:
        await state.stop()


app = FastAPI(
    title="OSAI Mission Control & Topology Dashboard",
    version="1.0.0",
    lifespan=lifespan,
)

LOCAL_ORIGINS = {
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8080",
    "http://localhost:8080",
}

app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(LOCAL_ORIGINS),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def local_origin_guard(request: Request, call_next):
    """Reject cross-origin / DNS-rebinding mutating requests from non-local hosts."""
    if request.method in ("POST", "PUT", "DELETE", "PATCH"):
        host = (request.headers.get("host") or "").split(":", 1)[0].lower()
        if host and host not in ("127.0.0.1", "localhost", "testserver"):
            return JSONResponse(status_code=403, content={"detail": "Non-local Host rejected"})
        origin = (request.headers.get("origin") or "").rstrip("/").lower()
        if origin and origin not in LOCAL_ORIGINS and not origin.startswith(("http://127.0.0.1:", "http://localhost:")):
            return JSONResponse(status_code=403, content={"detail": "Cross-origin mutation rejected"})
    return await call_next(request)


def _safe_workspace_file(rel_path: str, expected_prefix: str) -> Path:
    norm = rel_path.lstrip("/").replace("\\", "/")
    if not norm.startswith(expected_prefix):
        raise HTTPException(status_code=403, detail="Path outside allowed evidence directory")
    resolved = (paths.workspace_dir / norm).resolve()
    try:
        resolved.relative_to((paths.workspace_dir / expected_prefix.rstrip("/")).resolve())
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Path traversal rejected") from exc
    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(status_code=404, detail="Evidence file not found")
    return resolved


@app.get("/api/health")
async def health() -> dict[str, Any]:
    snap = state.snapshot or state.rebuild_snapshot()
    return {
        "ok": True,
        "workspace_dir": str(paths.workspace_dir),
        "targets_exists": snap.targets_config.exists,
        "kali_status": snap.kali.status,
        "observer_mode": state.settings.observer_mode,
    }


@app.get("/api/snapshot", response_model=DashboardSnapshot)
async def get_snapshot() -> DashboardSnapshot:
    return state.snapshot or state.rebuild_snapshot()


@app.get("/api/settings", response_model=PublicSettings)
async def get_settings() -> PublicSettings:
    return to_public_settings(state.settings)


@app.put("/api/settings", response_model=PublicSettings)
async def update_settings(patch: SettingsUpdate) -> PublicSettings:
    current = state.settings.model_dump()
    if patch.clear_observer_api_key:
        current["observer_api_key"] = ""
    for key, val in patch.model_dump(exclude_none=True, exclude={"clear_observer_api_key"}).items():
        if key == "observer_api_key" and val == "":
            continue
        current[key] = val
    # observer_cli_cmd is strictly env-configured (never mutated via REST)
    current["observer_cli_cmd"] = state.settings.observer_cli_cmd
    state.settings = state.settings.__class__(**current)
    save_settings(paths, state.settings)
    state.rebuild_snapshot()
    await state.broadcast_snapshot()
    return to_public_settings(state.settings)


@app.post("/api/nudges", response_model=NudgeRecord)
async def post_nudge(req: NudgeRequest) -> NudgeRecord:
    snap = state.snapshot or state.rebuild_snapshot()
    tmux_target = snap.kali.tmux_target or snap.targets_config.paths.get("tmux_target") or None
    record = enqueue_text_nudge(
        inbox_dir=paths.inbox_dir,
        message=req.message,
        tmux_target=tmux_target,
        target_hint=req.target_hint,
    )
    state.rebuild_snapshot()
    await state.broadcast_snapshot()
    return record


@app.post("/api/nudges/{nudge_id}/resend", response_model=NudgeRecord)
async def post_resend_nudge(nudge_id: str) -> NudgeRecord:
    snap = state.snapshot or state.rebuild_snapshot()
    tmux_target = snap.kali.tmux_target or snap.targets_config.paths.get("tmux_target") or None
    record = resend_nudge_by_id(
        inbox_dir=paths.inbox_dir,
        telemetry_dir=paths.telemetry_dir,
        nudge_id=nudge_id,
        tmux_target=tmux_target,
    )
    if not record:
        raise HTTPException(status_code=404, detail=f"Nudge '{nudge_id}' not found")
    state.rebuild_snapshot()
    await state.broadcast_snapshot()
    return record


@app.put("/api/objectives/{objective_id}", response_model=DashboardSnapshot)
async def update_objective(objective_id: str, patch: ObjectiveOverridePatch) -> DashboardSnapshot:
    save_objective_override(paths.state_dir, objective_id, patch)
    snap = state.rebuild_snapshot()
    await state.broadcast_snapshot()
    return snap


@app.post("/api/interrupt", response_model=NudgeRecord)
async def post_interrupt(req: InterruptRequest) -> NudgeRecord:
    if not req.confirmed:
        raise HTTPException(status_code=400, detail="Interrupt requires explicit human confirmation")
    snap = state.snapshot or state.rebuild_snapshot()
    tmux_target = snap.kali.tmux_target or snap.targets_config.paths.get("tmux_target") or None
    if not tmux_target:
        raise HTTPException(status_code=409, detail="Interrupt unavailable: tmux_target is not configured")
    record = enqueue_interrupt(
        inbox_dir=paths.inbox_dir,
        mode=req.mode,
        followup_nudge=req.followup_nudge,
        tmux_target=tmux_target,
    )
    state.rebuild_snapshot()
    await state.broadcast_snapshot()
    return record


@app.post("/api/observer/analyze", response_model=ObserverInsights)
async def analyze_now() -> ObserverInsights:
    return await state.trigger_observer()


@app.get("/api/observer/context")
async def get_observer_context() -> dict[str, Any]:
    snap = state.snapshot or state.rebuild_snapshot()
    write_antigravity_request(paths, snap)
    return build_observer_context(snap)


@app.post("/api/observer/insights", response_model=ObserverInsights)
async def push_observer_insights(insights: ObserverInsights) -> ObserverInsights:
    if not insights.provider:
        insights.provider = "antigravity"
    save_insights(paths.state_dir, insights)
    state.rebuild_snapshot(observer_override=insights)
    await state.broadcast_snapshot()
    return insights


@app.put("/api/topology/node/{node_id}")
async def update_topology_node(node_id: str, patch: TopologyNodeOverride) -> DashboardSnapshot:
    apply_node_override(paths.state_dir, node_id, patch)
    snap = state.rebuild_snapshot()
    await state.broadcast_snapshot()
    return snap


@app.post("/api/topology/node/{node_id}/reset-position")
async def reset_topology_node_position(node_id: str) -> DashboardSnapshot:
    reset_node_position(paths.state_dir, node_id)
    snap = state.rebuild_snapshot()
    await state.broadcast_snapshot()
    return snap


@app.post("/api/topology/reset-layout", response_model=DashboardSnapshot)
async def reset_topology_layout() -> DashboardSnapshot:
    reset_all_positions(paths.state_dir)
    snap = state.rebuild_snapshot()
    await state.broadcast_snapshot()
    return snap


@app.post("/api/topology/edge")
async def create_topology_edge(edge: TopologyEdge) -> DashboardSnapshot:
    add_custom_edge(paths.state_dir, edge)
    snap = state.rebuild_snapshot()
    await state.broadcast_snapshot()
    return snap


@app.delete("/api/topology/edge/{edge_id}")
async def remove_topology_edge(edge_id: str) -> DashboardSnapshot:
    delete_edge(paths.state_dir, edge_id)
    snap = state.rebuild_snapshot()
    await state.broadcast_snapshot()
    return snap


@app.get("/api/evidence/screenshot/{rel_path:path}")
async def get_screenshot(rel_path: str) -> FileResponse:
    fpath = _safe_workspace_file(rel_path, "screenshots/")
    return FileResponse(fpath)


@app.get("/api/evidence/code/{rel_path:path}", response_class=PlainTextResponse)
async def get_code_file(rel_path: str) -> PlainTextResponse:
    fpath = _safe_workspace_file(rel_path, "code/")
    content = fpath.read_text(encoding="utf-8", errors="replace")
    return PlainTextResponse(content)


@app.websocket("/ws/live")
async def ws_live(websocket: WebSocket) -> None:
    await websocket.accept()
    state.clients.add(websocket)
    try:
        snap = state.snapshot or state.rebuild_snapshot()
        await websocket.send_json({"type": "snapshot", "data": snap.model_dump()})
        while True:
            # Keep connection alive; accept ping/refresh commands from UI
            msg = await websocket.receive_text()
            if msg.strip() == "refresh":
                snap = state.rebuild_snapshot()
                await websocket.send_json({"type": "snapshot", "data": snap.model_dump()})
    except WebSocketDisconnect:
        state.clients.discard(websocket)
    except Exception:  # noqa: BLE001
        state.clients.discard(websocket)


# Serve built React SPA if present
if paths.static_dir.exists() and (paths.static_dir / "index.html").exists():
    assets_dir = paths.static_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        candidate = (paths.static_dir / full_path).resolve()
        if full_path and candidate.exists() and candidate.is_file():
            try:
                candidate.relative_to(paths.static_dir)
                return FileResponse(candidate)
            except ValueError:
                pass
        return FileResponse(paths.static_dir / "index.html")
