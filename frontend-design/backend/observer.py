"""Pluggable Observer AI providers (Deterministic, OpenAI-Compat, CLI Runner, Antigravity Bridge)."""

from __future__ import annotations

import asyncio
import json
import os
import shlex
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from .config import AppPaths, RuntimeSettings
from .models import DashboardSnapshot, ObserverInsights


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load_saved_insights(state_dir: Path) -> ObserverInsights | None:
    fpath = state_dir / "observer-insights.json"
    if not fpath.exists():
        return None
    try:
        data = json.loads(fpath.read_text(encoding="utf-8", errors="replace"))
        return ObserverInsights(**data)
    except Exception:  # noqa: BLE001
        return None


def save_insights(state_dir: Path, insights: ObserverInsights) -> None:
    _atomic_write_json(state_dir / "observer-insights.json", insights.model_dump())


def build_observer_context(snapshot: DashboardSnapshot) -> dict[str, Any]:
    return {
        "generated_at": snapshot.generated_at,
        "engagement": snapshot.targets_config.engagement.model_dump(),
        "preflight_passed": snapshot.preflight.passed,
        "kali_status": snapshot.kali.status,
        "kali_listeners": [l.model_dump() for l in snapshot.kali.listeners],
        "kali_established": [e.model_dump() for e in snapshot.kali.established],
        "agent_pulse": snapshot.agent_pulse.model_dump(),
        "report_agent": snapshot.report_agent.model_dump(),
        "targets": [t.model_dump() for t in snapshot.target_summaries],
        "flags": [f.model_dump() for f in snapshot.flags],
        "objectives": [o.model_dump() for o in snapshot.targets_config.objectives],
        "recent_activity": [a.model_dump() for a in snapshot.activity_feed[-20:]],
        "confirmed_steps_count": len(snapshot.confirmed_steps),
        "recent_confirmed_steps": [
            {"target": s.target, "number": s.number, "title": s.title, "flags": s.flags}
            for s in snapshot.confirmed_steps[-10:]
        ],
        "report_readiness_pct": snapshot.overall_readiness_pct,
        "total_report_gaps": snapshot.total_report_gaps,
    }


def write_antigravity_request(paths: AppPaths, snapshot: DashboardSnapshot) -> Path:
    ctx = build_observer_context(snapshot)
    req = {
        "ts": _utc_now_iso(),
        "instruction": (
            "Analyze this OSAI engagement snapshot and write structured insights to "
            ".dashboard/state/observer-insights.json with keys: ts, provider, model, "
            "strategy_summary, blocker_alert, suggested_nudge, recommended_next_steps, topology_hints."
        ),
        "context": ctx,
    }
    target = paths.state_dir / "observer-request.json"
    _atomic_write_json(target, req)
    return target


def build_deterministic_insights(snapshot: DashboardSnapshot) -> ObserverInsights:
    ts = _utc_now_iso()
    blocker = None
    suggested_nudge = ""
    next_steps: list[str] = []

    if snapshot.preflight.present and not snapshot.preflight.passed:
        failed = [c.key for c in snapshot.preflight.checks if c.required and not c.ok]
        blocker = f"Pre-flight failed on required path(s): {', '.join(failed)}"
        suggested_nudge = f"Re-verify VMware shared folder write permissions for {', '.join(failed)} before proceeding."
    elif snapshot.agent_pulse.state == "possible_loop" and snapshot.agent_pulse.loop_alert:
        blocker = snapshot.agent_pulse.loop_alert
        suggested_nudge = (
            f"Stop repeating '{snapshot.agent_pulse.loop_stem or 'failed request'}'. "
            "Inspect HTTP response headers/body or pivot to an alternative OSAI vector (MCP tools, RAG ingestion, or source analysis)."
        )
    elif snapshot.agent_pulse.state == "idle" and snapshot.agent_pulse.elapsed_seconds:
        mins = int(snapshot.agent_pulse.elapsed_seconds // 60)
        blocker = f"Agent has been idle for {mins}m with no new tool calls or log writes."
        suggested_nudge = "Summarize current state, log pending findings to activity-log, and proceed to the next open objective."

    pending_objs = [o for o in snapshot.targets_config.objectives if o.status != "completed"]
    if pending_objs:
        next_obj = pending_objs[0]
        next_steps.append(f"Advance {next_obj.id} ({next_obj.target or 'engagement'}): {next_obj.label}")
    if snapshot.total_report_gaps > 0:
        next_steps.append(f"Resolve {snapshot.total_report_gaps} report-skills.md readiness gap(s) in working reports.")
    if not next_steps:
        next_steps.append("Continue active enumeration and capture screenshots for every confirmed milestone.")

    if snapshot.agent_pulse.current_command:
        strategy = (
            f"Deterministic watch: {snapshot.agent_pulse.agent} ({snapshot.agent_pulse.state}) last executed "
            f"'{snapshot.agent_pulse.current_command[:110]}'. "
            f"{len(snapshot.confirmed_steps)} confirmed steps across {len(snapshot.target_summaries)} target(s)."
        )
    else:
        strategy = (
            f"Deterministic watch active across {len(snapshot.target_summaries)} target(s), "
            f"{len(snapshot.confirmed_steps)} confirmed working-report steps, "
            f"{len(pending_objs)} pending objective(s)."
        )

    return ObserverInsights(
        ts=ts,
        provider="deterministic",
        model="rules-v1",
        strategy_summary=strategy,
        blocker_alert=blocker,
        suggested_nudge=suggested_nudge,
        recommended_next_steps=next_steps,
        topology_hints=[],
    )


SYSTEM_PROMPT = (
    "You are a read-only OSAI Red-Team Observer AI monitoring an autonomous CLI agent during an OffSec OSAI lab/exam. "
    "Return ONLY valid JSON with exact keys: "
    '{"strategy_summary": string, "blocker_alert": string|null, "suggested_nudge": string, '
    '"recommended_next_steps": [string], "topology_hints": [{"source": string, "target": string, "label": string}]}. '
    "Keep strategy_summary to 1-2 crisp sentences. Never execute commands; suggested_nudge is only a draft for the human operator."
)


def _extract_json_block(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.splitlines()
        raw = "\n".join(lines[1:-1] if lines[-1].strip().startswith("```") else lines[1:]).strip()
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        raw = raw[start : end + 1]
    return json.loads(raw)


async def run_observer_analysis(
    paths: AppPaths,
    settings: RuntimeSettings,
    snapshot: DashboardSnapshot,
) -> ObserverInsights:
    mode = settings.observer_mode
    ts = _utc_now_iso()

    if mode == "deterministic":
        insights = build_deterministic_insights(snapshot)
        save_insights(paths.state_dir, insights)
        return insights

    if mode == "antigravity":
        write_antigravity_request(paths, snapshot)
        existing = load_saved_insights(paths.state_dir)
        if existing and existing.provider == "antigravity":
            return existing
        det = build_deterministic_insights(snapshot)
        det.provider = "antigravity"
        det.model = "dropbox-ready"
        det.strategy_summary = (
            "Snapshot written to .dashboard/state/observer-request.json. "
            "Ask Antigravity to analyze the OSAI snapshot or POST to /api/observer/insights."
        )
        save_insights(paths.state_dir, det)
        return det

    ctx = build_observer_context(snapshot)

    if mode == "openai_compat":
        if not settings.observer_base_url:
            det = build_deterministic_insights(snapshot)
            det.error = "OBSERVER_BASE_URL is not configured"
            return det
        url = settings.observer_base_url.rstrip("/") + "/chat/completions"
        headers = {"Content-Type": "application/json"}
        if settings.observer_api_key:
            headers["Authorization"] = f"Bearer {settings.observer_api_key}"
        payload = {
            "model": settings.observer_model or "deepseek-chat",
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(ctx, ensure_ascii=True)},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                body = resp.json()
            content = body["choices"][0]["message"]["content"]
            parsed = _extract_json_block(content)
            insights = ObserverInsights(
                ts=ts,
                provider="openai_compat",
                model=settings.observer_model,
                strategy_summary=str(parsed.get("strategy_summary") or ""),
                blocker_alert=parsed.get("blocker_alert"),
                suggested_nudge=str(parsed.get("suggested_nudge") or ""),
                recommended_next_steps=[str(x) for x in parsed.get("recommended_next_steps", []) if x],
                topology_hints=parsed.get("topology_hints", []) if isinstance(parsed.get("topology_hints"), list) else [],
            )
            save_insights(paths.state_dir, insights)
            return insights
        except Exception as exc:  # noqa: BLE001
            det = build_deterministic_insights(snapshot)
            det.provider = "openai_compat"
            det.model = settings.observer_model
            det.error = f"OpenAI-compatible request failed: {exc}"
            return det

    if mode == "cli_runner":
        cmd_str = settings.observer_cli_cmd.strip()
        if not cmd_str:
            det = build_deterministic_insights(snapshot)
            det.provider = "cli_runner"
            det.error = "OBSERVER_CLI_CMD is empty"
            return det
        prompt_text = f"{SYSTEM_PROMPT}\n\nSNAPSHOT_JSON:\n{json.dumps(ctx, ensure_ascii=True)}\n"

        def _run_cli() -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                shlex.split(cmd_str),
                input=prompt_text,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )

        try:
            proc = await asyncio.to_thread(_run_cli)
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or f"CLI exited {proc.returncode}")
            parsed = _extract_json_block(proc.stdout)
            insights = ObserverInsights(
                ts=ts,
                provider="cli_runner",
                model=cmd_str.split()[0],
                strategy_summary=str(parsed.get("strategy_summary") or ""),
                blocker_alert=parsed.get("blocker_alert"),
                suggested_nudge=str(parsed.get("suggested_nudge") or ""),
                recommended_next_steps=[str(x) for x in parsed.get("recommended_next_steps", []) if x],
                topology_hints=parsed.get("topology_hints", []) if isinstance(parsed.get("topology_hints"), list) else [],
            )
            save_insights(paths.state_dir, insights)
            return insights
        except Exception as exc:  # noqa: BLE001
            det = build_deterministic_insights(snapshot)
            det.provider = "cli_runner"
            det.error = f"CLI runner failed: {exc}"
            return det

    return build_deterministic_insights(snapshot)
