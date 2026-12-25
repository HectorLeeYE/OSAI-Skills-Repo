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
    merge_ledgers_into_targets,
    parse_activity_logs,
    parse_agent_events,
    parse_credentials_ledger,
    parse_flags_file,
    parse_iso_ts,
    parse_kali_telemetry,
    parse_preflight,
    parse_report_agent_status,
    parse_targets_file,
    parse_targets_ledger,
    parse_ts_epoch,
    parse_working_reports,
    reconcile_flags_and_auxiliary_lint,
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
        for root_file in (
            "targets.txt",
            "flags.txt",
            "targets.md",
            "credentials.md",
            "report-agent-log.md",
            "report.md",
        ):
            fpath = root / root_file
            if fpath.exists():
                candidates.append(fpath)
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

    def _build_handoff_block(self, snap: DashboardSnapshot, now: datetime) -> str:
        eng = snap.targets_config.engagement
        time_rem = f"{eng.duration_hours:g}h window"
        start_dt = parse_iso_ts(eng.exam_start, tz_name=eng.timezone)
        if start_dt:
            end_s = start_dt.timestamp() + eng.duration_hours * 3600
            rem = int(end_s - now.timestamp())
            if rem <= 0:
                time_rem = "00:00:00 elapsed"
            else:
                h, r = divmod(rem, 3600)
                m, s = divmod(r, 60)
                time_rem = f"{h:02d}:{m:02d}:{s:02d} left"

        pending_objs = [o for o in snap.targets_config.objectives if o.status != "completed"]
        objective_line = (
            f"Capture all remaining objectives ({len(pending_objs)}/{len(snap.targets_config.objectives)} open): "
            + "; ".join(f"{o.id} ({o.target or 'scope'}): {o.label}" for o in pending_objs[:4])
            if pending_objs
            else f"All {len(snap.targets_config.objectives)} tracked objectives completed; verify flags.txt and final report.md."
        )

        cur_target = snap.agent_pulse.target_hint or (snap.target_summaries[0].slug if snap.target_summaries else "unassigned")
        access_items = [f"{t.slug} ({t.host or 'no-ip'}): {t.phase}" for t in snap.target_summaries if t.phase != "Unscanned"]
        if snap.kali.established:
            access_items.extend(
                f"LIVE {c.process} {c.local_ip}:{c.local_port}->{c.remote_ip}:{c.remote_port}"
                for c in snap.kali.established[:4]
            )
        route_items = [f"{r.dst} via {r.gateway or r.dev} ({r.dev})" for r in snap.kali.routes[:6]]
        cred_items = [
            f"{c.user} [{c.scope or 'scope-unset'}] (source: {c.source}; secret in targets.txt/credentials.md)"
            for c in snap.targets_config.credentials[:8]
        ]
        flag_items = [
            f"{f.flag_name or f.target}: {f.flag_contents} ({f.source})"
            for f in snap.flags
        ]
        failed_items = [
            f"{a.target}: {a.title} (x{a.repeat_count})"
            for a in snap.activity_feed
            if a.status == "FAILED"
        ][:6]
        missing_items = [
            f"{rr.target} [{iss.code}]: {iss.message}"
            for rr in snap.report_readiness
            for iss in rr.issues
        ][:6]
        next_action = (
            snap.observer.recommended_next_steps[0]
            if snap.observer.recommended_next_steps
            else (f"Continue on {pending_objs[0].target or pending_objs[0].id}: {pending_objs[0].label}" if pending_objs else "Verify cleanup and report completeness")
        )

        return "\n".join(
            [
                f"OBJECTIVE: {objective_line}",
                f"TIME REMAINING: {time_rem}",
                f"CURRENT TARGET / USER: {cur_target} (agent: {snap.agent_pulse.agent}, state: {snap.agent_pulse.state})",
                f"ACCESS / SESSION: {'; '.join(access_items) if access_items else 'None confirmed yet'}",
                f"ROUTES / PIVOTS: {'; '.join(route_items) if route_items else 'Standard VPN/direct route'}",
                f"CREDENTIALS OR TOKENS: {'; '.join(cred_items) if cred_items else 'None recorded'}",
                f"CONFIRMED FINDINGS / FLAGS: {'; '.join(flag_items) if flag_items else 'None captured yet'}",
                f"ATTEMPTED AND RULED OUT: {'; '.join(failed_items) if failed_items else 'None logged'}",
                f"EVIDENCE CAPTURED: {len(snap.confirmed_steps)} working-report steps, {len(snap.screenshots)} screenshots, {len(snap.code_files)} code files, {len(snap.flags)} flags",
                f"MISSING EVIDENCE: {'; '.join(missing_items) if missing_items else 'No linter gaps detected'}",
                f"NEXT BEST ACTION: {next_action}",
            ]
        )

    def rebuild_snapshot(self, observer_override: ObserverInsights | None = None) -> DashboardSnapshot:
        now = _utc_now()
        parsed_targets = parse_targets_file(self.paths.targets_file)
        ledger_targets = parse_targets_ledger(self.paths.workspace_dir)
        ledger_creds = parse_credentials_ledger(self.paths.workspace_dir)
        merge_ledgers_into_targets(parsed_targets, ledger_targets, ledger_creds)

        preflight = parse_preflight(self.paths.telemetry_dir)
        kali = parse_kali_telemetry(self.paths.telemetry_dir, now)
        agent_events = parse_agent_events(self.paths.telemetry_dir)
        raw_activity = parse_activity_logs(self.paths.workspace_dir)
        confirmed_steps, lint_issues, report_meta = parse_working_reports(self.paths.workspace_dir)
        raw_flags = parse_flags_file(self.paths.workspace_dir, parsed_targets.targets)
        flags, aux_issues = reconcile_flags_and_auxiliary_lint(
            self.paths.workspace_dir,
            raw_flags,
            confirmed_steps,
        )
        all_lint_issues = list(lint_issues) + aux_issues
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
            lint_issues=all_lint_issues,
            report_meta=report_meta,
            screenshots=screenshots,
            code_files=code_files,
            state_dir=self.paths.state_dir,
            flag_records=flags,
            ledger_targets=ledger_targets,
        )
        vector_coverage = compute_vector_coverage(raw_activity, confirmed_steps)
        report_agent = parse_report_agent_status(
            self.paths.workspace_dir,
            confirmed_steps,
            now,
            tz_name=tz_name,
        )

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
            flags=flags,
            report_agent=report_agent,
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
            "flags_captured": len(flags),
            "confirmed_steps": len(confirmed_steps),
            "failed_retries": failed_retries,
            "listeners_count": len(kali.listeners),
            "established_count": len(kali.established),
            "screenshots_count": len(screenshots),
            "code_files_count": len(code_files),
        }
        temp_snap.handoff_block = self._build_handoff_block(temp_snap, now)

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
