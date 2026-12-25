"""Human-initiated Operator Nudge & Guarded Interrupt inbox management."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from .models import NudgeRecord


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _append_jsonl(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, ensure_ascii=True) + "\n")
        fh.flush()


def _append_nudge_markdown(inbox_dir: Path, nudge_id: str, ts: str, message: str, target_hint: str | None) -> None:
    inbox_dir.mkdir(parents=True, exist_ok=True)
    md_path = inbox_dir / "operator-nudge.md"
    if not md_path.exists():
        md_path.write_text("# Operator Nudge Directives\n\n", encoding="utf-8")
    scope = f" (target: {target_hint})" if target_hint else ""
    block = f"## [{ts}] {nudge_id}{scope} [UNREAD]\n{message.strip()}\n\n"
    with open(md_path, "a", encoding="utf-8") as fh:
        fh.write(block)
        fh.flush()


def enqueue_text_nudge(
    inbox_dir: Path,
    message: str,
    tmux_target: str | None,
    target_hint: str | None = None,
) -> NudgeRecord:
    nudge_id = f"nudge-{uuid.uuid4().hex[:8]}"
    ts = _utc_now_iso()
    record = {
        "id": nudge_id,
        "ts": ts,
        "type": "text_nudge",
        "message": message.strip(),
        "target_hint": target_hint or "",
        "tmux_target": tmux_target or "",
    }
    _append_jsonl(inbox_dir / "nudges.jsonl", record)
    _append_nudge_markdown(inbox_dir, nudge_id, ts, message, target_hint)
    return NudgeRecord(
        id=nudge_id,
        ts=ts,
        type="text_nudge",
        message=message.strip(),
        tmux_target=tmux_target,
        status="queued" if tmux_target else "inbox_only",
        detail="Queued for tmux + operator-nudge.md" if tmux_target else "Written to operator-nudge.md (File Inbox)",
    )


def enqueue_interrupt(
    inbox_dir: Path,
    mode: Literal["soft_escape", "hard_sigint"],
    followup_nudge: str,
    tmux_target: str | None,
) -> NudgeRecord:
    nudge_id = f"intr-{uuid.uuid4().hex[:8]}"
    ts = _utc_now_iso()
    record = {
        "id": nudge_id,
        "ts": ts,
        "type": "interrupt",
        "mode": mode,
        "followup_nudge": followup_nudge.strip(),
        "tmux_target": tmux_target or "",
    }
    _append_jsonl(inbox_dir / "nudges.jsonl", record)
    if followup_nudge.strip():
        _append_nudge_markdown(inbox_dir, nudge_id, ts, f"[INTERRUPT:{mode}] {followup_nudge.strip()}", None)
    return NudgeRecord(
        id=nudge_id,
        ts=ts,
        type="interrupt",
        mode=mode,
        followup_nudge=followup_nudge.strip(),
        tmux_target=tmux_target,
        status="queued" if tmux_target else "failed",
        detail=f"Queued {mode} for {tmux_target}" if tmux_target else "No tmux_target configured",
    )


def load_nudge_history(inbox_dir: Path, telemetry_dir: Path) -> list[NudgeRecord]:
    nudges_path = inbox_dir / "nudges.jsonl"
    acks_path = telemetry_dir / "nudge-acks.jsonl"
    md_path = inbox_dir / "operator-nudge.md"

    acks_by_id: dict[str, dict] = {}
    if acks_path.exists():
        for line in acks_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                if rec.get("id"):
                    acks_by_id[str(rec["id"])] = rec
            except json.JSONDecodeError:
                continue

    md_acked_ids: set[str] = set()
    if md_path.exists():
        for line in md_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if "[ACK]" in line:
                for token in line.split():
                    if token.startswith(("nudge-", "intr-")):
                        md_acked_ids.add(token)

    records: list[NudgeRecord] = []
    if nudges_path.exists():
        for line in nudges_path.read_text(encoding="utf-8", errors="replace").splitlines()[-50:]:
            line = line.strip()
            if not line:
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError:
                continue
            nid = str(raw.get("id") or "")
            if not nid:
                continue
            ack = acks_by_id.get(nid)
            has_tmux = bool(str(raw.get("tmux_target") or "").strip())
            nudge_type = raw.get("type", "text_nudge")
            status = "queued" if (has_tmux or nudge_type == "interrupt") else "inbox_only"
            detail = (
                ""
                if status == "queued"
                else "Written to operator-nudge.md (File Inbox)"
            )
            ack_ts = None
            if ack:
                status = str(ack.get("status") or "delivered")
                detail = str(ack.get("detail") or "")
                ack_ts = ack.get("ts")
            if nid in md_acked_ids:
                status = "ack"
                detail = (detail + " | Agent marked [ACK]").strip(" |")

            records.append(
                NudgeRecord(
                    id=nid,
                    ts=str(raw.get("ts") or ""),
                    type=raw.get("type", "text_nudge"),
                    message=str(raw.get("message") or ""),
                    mode=raw.get("mode"),
                    followup_nudge=str(raw.get("followup_nudge") or ""),
                    tmux_target=raw.get("tmux_target") or None,
                    status=status,  # type: ignore[arg-type]
                    detail=detail,
                    ack_ts=ack_ts,
                )
            )
    return records


def resend_nudge_by_id(
    inbox_dir: Path,
    telemetry_dir: Path,
    nudge_id: str,
    tmux_target: str | None,
) -> NudgeRecord | None:
    history = load_nudge_history(inbox_dir, telemetry_dir)
    match = next((n for n in history if n.id == nudge_id), None)
    if not match:
        return None
    if match.type == "text_nudge":
        return enqueue_text_nudge(
            inbox_dir=inbox_dir,
            message=match.message,
            tmux_target=tmux_target,
            target_hint=None,
        )
    if match.type == "interrupt":
        return enqueue_interrupt(
            inbox_dir=inbox_dir,
            mode=match.mode or "soft_escape",
            followup_nudge=match.followup_nudge,
            tmux_target=tmux_target,
        )
    return None
