"""HGFS/NTFS-safe stat-based workspace poller and live WebSocket state hub."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import WebSocket

from .config import AppPaths, RuntimeSettings, load_initial_settings
from .models import ActivityEntry, DashboardSnapshot, ObserverInsights
from .nudges import load_nudge_history
from .observer import build_deterministic_insights, load_saved_insights, run_observer_analysis
from .parsers import (
    build_target_summaries_and_readiness,
    classify_vector,
    collapse_repeated_failures,
    compute_agent_pulse,
    compute_vector_coverage,
    parse_activity_logs,
    parse_agent_events,
    parse_kali_telemetry,
    parse_preflight,
    parse_targets_file,
    parse_ts_epoch,
    parse_working_reports,
    scan_evidence_files,
)
from .topology import build_topology_graph


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_now_iso() -> str:
    return _utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


class DashboardState:
    def __init__(self, paths: AppPaths) -> None:
        self.paths = paths
        self.settings: RuntimeSettings = load_initial_settings(paths)
        self.snapshot: DashboardSnapshot | None = None
        self.last_sig: dict[str, tuple[int, int]] = {}
        self.clients: set[WebSocket] = set()
        self._poll_task: asyncio.Task[None] | None = None
        self._last_observer_run: float = 0.0
        self._observer_lock = asyncio.Lock()

    def _compute_workspace_signature(self) -> dict[str, tuple[int, int]]:
        sig: dict[str, tuple[int, int]] = {}
        root = self.paths.workspace_dir
        if not root.exists():
            return sig

        candidates: list[Path] = []
        if self.paths.targets_file.exists():
            candidates.append(self.paths.targets_file)
        candidates.extend(root.glob("activity-log-*.md"))
        candidates.extend(root.glob("working-report-*.md"))

        # Backend-generated state files excluded from signature to prevent self-triggering poll loops
        ignored_state_files = {"topology-auto.json", "observer-request.json", "settings.json"}

        for sub in (
            self.paths.telemetry_dir,
            self.paths.inbox_dir,
            self.paths.state_dir,
            root / "screenshots",
            root / "code",
        ):
            if sub.exists():
                for p in sub.rglob("*"):
                    if p.is_file() and not p.name.endswith(".tmp"):
                        if sub == self.paths.state_dir and p.name in ignored_state_files:
                            continue
                        candidates.append(p)

        for fpath in candidates:
            try:
                st = fpath.stat()
                sig[str(fpath)] = (st.st_mtime_ns, st.st_size)
            except OSError:
                continue
        return sig

    def rebuild_snapshot(self, observer_override: ObserverInsights | None = None) -> DashboardSnapshot:
        now = _utc_now()
        parsed_targets = parse_targets_file(self.paths.targets_file)
        preflight = parse_preflight(self.paths.telemetry_dir)
        kali = parse_kali_telemetry(self.paths.telemetry_dir, now)
        agent_events = parse_agent_events(self.paths.telemetry_dir)
        raw_activity = parse_activity_logs(self.paths.workspace_dir)
        confirmed_steps, lint_issues, report_meta = parse_working_reports(self.paths.workspace_dir)
        screenshots, code_files = scan_evidence_files(self.paths.workspace_dir, report_meta)
        nudges = load_nudge_history(self.paths.inbox_dir, self.paths.telemetry_dir)

        # Merge agent events and nudges into unified chronological activity feed
        merged_entries: list[ActivityEntry] = list(raw_activity)
        for idx, ev in enumerate(agent_events):
            ev_status_raw = str(ev.get("status") or "info").upper()
            norm_st = (
                ev_status_raw
                if ev_status_raw in ("SUCCESS", "FAILED", "INFO", "RUNNING")
                else "INFO"
            )
            summary = str(ev.get("summary") or "")
            tool = str(ev.get("tool") or "")
            merged_entries.append(
                ActivityEntry(
                    id=f"ev-{idx}-{ev.get('ts', '')}",
                    ts=str(ev.get("ts") or ""),
                    target=str(ev.get("target_hint") or "global"),
                    source="agent_event",
                    title=f"{ev.get('agent', 'agent')} :: {tool or ev.get('type', 'event')}",
                    action=str(ev.get("type") or ""),
                    command=summary,
                    status=norm_st,  # type: ignore[arg-type]
                    agent=str(ev.get("agent") or ""),
                    tool=tool,
                    vector=classify_vector(f"{tool} {summary}"),
                )
            )

        for n in nudges:
            n_title = (
                f"Operator Interrupt ({n.mode})"
                if n.type == "interrupt"
                else "Operator Nudge"
            )
            n_status = "SUCCESS" if n.status in ("delivered", "ack", "inbox_only") else (
                "FAILED" if n.status in ("failed", "rejected") else "RUNNING"
            )
            merged_entries.append(
                ActivityEntry(
                    id=f"nudge-feed-{n.id}",
                    ts=n.ts,
                    target="operator",
                    source="nudge",
                    title=f"{n_title} [{n.status.upper()}]",
                    action=n.detail,
                    command=n.message or n.followup_nudge or (n.mode or ""),
                    status=n_status,  # type: ignore[arg-type]
                    agent="operator",
                    tool="nudge-bridge",
                )
            )

        tz_name = parsed_targets.engagement.timezone
        merged_entries.sort(key=lambda e: (parse_ts_epoch(e.ts, tz_name), e.ts))
        agent_pulse = compute_agent_pulse(
            agent_events=agent_events,
            activity_entries=raw_activity,
            kali=kali,
            now=now,
            idle_threshold_minutes=self.settings.idle_threshold_minutes,
            loop_threshold_count=self.settings.loop_threshold_count,
            tz_name=tz_name,
        )
        collapsed_feed = collapse_repeated_failures(merged_entries)

        target_summaries, readiness_list, overall_pct, total_gaps = build_target_summaries_and_readiness(
            parsed_targets=parsed_targets,
            activity_entries=raw_activity,
            confirmed_steps=confirmed_steps,
            lint_issues=lint_issues,
            report_meta=report_meta,
            screenshots=screenshots,
            code_files=code_files,
            state_dir=self.paths.state_dir,
        )
        vector_coverage = compute_vector_coverage(raw_activity, confirmed_steps)

        # Load saved observer insights or build deterministic baseline
        saved_obs = observer_override or load_saved_insights(self.paths.state_dir)

        temp_snap = DashboardSnapshot(
            generated_at=_utc_now_iso(),
            workspace_dir=str(self.paths.workspace_dir),
            targets_config=parsed_targets,
            preflight=preflight,
            kali=kali,
            agent_pulse=agent_pulse,
            target_summaries=target_summaries,
            vector_coverage=vector_coverage,
            activity_feed=list(reversed(collapsed_feed[-150:])),
            confirmed_steps=confirmed_steps,
            report_readiness=readiness_list,
            overall_readiness_pct=overall_pct,
            total_report_gaps=total_gaps,
            screenshots=screenshots,
            code_files=code_files,
            nudges=list(reversed(nudges)),
            observer=saved_obs or ObserverInsights(),
        )

        if saved_obs is None or (self.settings.observer_mode == "deterministic" and saved_obs.provider == "deterministic"):
            temp_snap.observer = build_deterministic_insights(temp_snap)

        topology = build_topology_graph(
            state_dir=self.paths.state_dir,
            parsed_targets=parsed_targets,
            target_summaries=target_summaries,
            kali=kali,
            activity_feed=raw_activity,
            confirmed_steps=confirmed_steps,
            observer=temp_snap.observer,
        )
        temp_snap.topology = topology

        objs_total = len(parsed_targets.objectives)
        objs_done = sum(1 for o in parsed_targets.objectives if o.status == "completed")
        failed_retries = sum(1 for a in raw_activity if a.status == "FAILED")

        temp_snap.kpi = {
            "targets_total": len(target_summaries),
            "targets_flagged": sum(1 for t in target_summaries if t.phase == "Flagged"),
            "objectives_total": objs_total,
            "objectives_done": objs_done,
            "confirmed_steps": len(confirmed_steps),
            "failed_retries": failed_retries,
            "listeners_count": len(kali.listeners),
            "established_count": len(kali.established),
            "screenshots_count": len(screenshots),
            "code_files_count": len(code_files),
        }

        self.snapshot = temp_snap
        return temp_snap

    async def broadcast_snapshot(self) -> None:
        if not self.snapshot or not self.clients:
            return
        payload = {"type": "snapshot", "data": self.snapshot.model_dump()}
        dead: list[WebSocket] = []
        for ws in list(self.clients):
            try:
                await ws.send_json(payload)
            except Exception:  # noqa: BLE001
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    async def trigger_observer(self) -> ObserverInsights:
        async with self._observer_lock:
            snap = self.snapshot or self.rebuild_snapshot()
            insights = await run_observer_analysis(self.paths, self.settings, snap)
            self.rebuild_snapshot(observer_override=insights)
            await self.broadcast_snapshot()
            return insights

    async def start(self) -> None:
        self.last_sig = self._compute_workspace_signature()
        self.rebuild_snapshot()
        self._poll_task = asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        if self._poll_task:
            self._poll_task.cancel()
            try:
                await self._poll_task
            except asyncio.CancelledError:
                pass

    async def _poll_loop(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            try:
                await asyncio.sleep(self.settings.poll_interval_seconds)
                sig = self._compute_workspace_signature()
                changed = sig != self.last_sig
                # Always refresh periodically to keep Kali staleness & idle timers accurate
                self.last_sig = sig
                prev_status = self.snapshot.kali.status if self.snapshot else None
                prev_pulse = self.snapshot.agent_pulse.state if self.snapshot else None
                snap = self.rebuild_snapshot()

                if changed or snap.kali.status != prev_status or snap.agent_pulse.state != prev_pulse:
                    await self.broadcast_snapshot()
                    if (
                        changed
                        and self.settings.observer_auto_analyze
                        and self.settings.observer_mode in ("openai_compat", "cli_runner")
                    ):
                        now_m = loop.time()
                        if now_m - self._last_observer_run >= self.settings.observer_debounce_seconds:
                            self._last_observer_run = now_m
                            asyncio.create_task(self.trigger_observer())
            except asyncio.CancelledError:
                break
            except Exception:  # noqa: BLE001
                await asyncio.sleep(2.0)
