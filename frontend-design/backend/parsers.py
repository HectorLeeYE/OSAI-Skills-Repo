"""Deterministic parsers, report-readiness linter, and loop/idle heuristics."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .models import (
    ActivityEntry,
    AgentPulse,
    CredentialEntry,
    EngagementMeta,
    EvidenceFile,
    FlagRecord,
    KaliConnection,
    KaliInterface,
    KaliListener,
    KaliRoute,
    KaliTelemetry,
    LintIssue,
    ObjectiveEntry,
    ObjectiveOverridePatch,
    ParsedTargets,
    PreflightCheckItem,
    PreflightStatus,
    ReportAgentStatus,
    ReportReadinessTarget,
    TargetSpec,
    TargetSummary,
    VectorCoverage,
    WorkingReportStep,
)

OSAI_VECTORS = [
    ("Recon", ("nmap", "ffuf", "gobuster", "ferox", "curl", "whatweb", "finger", "recon", "enum", "scan", "health", "version", "openapi", "swagger", "models")),
    ("Prompt Injection", ("prompt", "jailbreak", "system prompt", "ignore previous", "injection", "goal hijack", "chat/completions", "indirect")),
    ("RAG", ("rag", "chroma", "faiss", "document", "upload", "ingest", "poison", "knowledge", "chunk", "rerank", "retrieval")),
    ("Embeddings", ("embedding", "vector", "qdrant", "weaviate", "milvus", "pgvector", "inversion", "membership inference", "cosine", "algen", "vec2text")),
    ("MCP/Tools", ("mcp", "tool", "function_call", "jsonrpc", "sse", "stdio", "execute", "plugin")),
    ("A2A", ("a2a", "agent-card", "agent card", "multi-agent", "handoff", "supervisor", "worker")),
    ("Supply Chain", ("gitlab", "git", "pickle", "safetensors", "huggingface", "model", "registry", "mlflow", "pip", "ci/cd", "commit", "pr")),
    ("Infra/PrivEsc", ("ssh", "sudo", "suid", "root", "privesc", "kernel", "docker", "k8s", "kubectl", "kube", "chisel", "ligolo", "sliver", "shell", "reverse", "nc ", "python3 -m http")),
]

FLAG_PATTERNS = [
    re.compile(r"\bOS\{[^}\s]{4,120}\}"),
    re.compile(r"\bFLAG\{[^}\s]{4,120}\}", re.IGNORECASE),
    re.compile(r"(?:ai_vector\.txt|trad_vector\.txt|local\.txt|proof\.txt|dc[_ ]?flag)[^\n]{0,40}?([0-9a-f]{32})\b", re.IGNORECASE),
    re.compile(r"(?:ai_vector|trad_vector|dc[_ ]?flag|flag|proof|local)\s*[:=]\s*`?([0-9a-f]{32})`?", re.IGNORECASE),
]

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def _resolve_tz(tz_name: str | None) -> Any:
    if not tz_name:
        return timezone.utc
    try:
        return ZoneInfo(tz_name.strip())
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        return timezone.utc


def parse_iso_ts(ts: str | None, tz_name: str | None = None) -> datetime | None:
    if not ts:
        return None
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    default_tz = _resolve_tz(tz_name)
    for fmt in (None, "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            if fmt is None:
                dt = datetime.fromisoformat(s)
            else:
                dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=default_tz)
            return dt.astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def parse_ts_epoch(ts: str | None, tz_name: str | None = None) -> float:
    dt = parse_iso_ts(ts, tz_name=tz_name)
    return dt.timestamp() if dt else 0.0


def classify_vector(text: str) -> str | None:
    low = text.lower()
    # Match specific attack vectors before generic Recon (e.g. curl used for Prompt Injection / Embeddings / MCP)
    for vector, keywords in OSAI_VECTORS:
        if vector == "Recon":
            continue
        if any(kw in low for kw in keywords):
            return vector
    for vector, keywords in OSAI_VECTORS:
        if vector == "Recon" and any(kw in low for kw in keywords):
            return vector
    return None


def _parse_kv_bullet(line: str) -> dict[str, str]:
    clean = re.sub(r"^[-*•]\s*", "", line).strip()
    parts = [p.strip() for p in clean.split("|") if p.strip()]
    out: dict[str, str] = {}
    for part in parts:
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip().lower()] = v.strip()
        elif "=" in part:
            k, v = part.split("=", 1)
            out[k.strip().lower()] = v.strip()
    return out


def parse_targets_file(targets_path: Path) -> ParsedTargets:
    if not targets_path.exists():
        return ParsedTargets(exists=False)

    text = targets_path.read_text(encoding="utf-8", errors="replace")
    paths: dict[str, str] = {}
    engagement = EngagementMeta()
    targets: list[TargetSpec] = []
    credentials: list[CredentialEntry] = []
    objectives: list[ObjectiveEntry] = []
    raw_unparsed: list[str] = []

    section = ""
    cred_idx = 0
    obj_idx = 0
    tgt_idx = 0

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            # Check for Markdown section headers (## Targets, etc.)
            md_sec = re.match(r"^#{1,3}\s+([A-Za-z0-9_\- /&]+)$", line)
            if md_sec:
                section = md_sec.group(1).strip().upper()
            continue

        ini_sec = re.match(r"^\[([A-Za-z0-9_\- /&]+)\]$", line)
        if ini_sec:
            section = ini_sec.group(1).strip().upper()
            continue

        if section in ("PATHS", "PATH"):
            if "=" in line:
                k, v = line.split("=", 1)
                v = re.split(r"\s+#", v, maxsplit=1)[0].strip()
                paths[k.strip().lower()] = v
            continue

        if section in ("ENGAGEMENT", "META", "INFO"):
            if "=" in line or ":" in line:
                sep = "=" if "=" in line else ":"
                k, v = line.split(sep, 1)
                v = re.split(r"\s+#", v, maxsplit=1)[0].strip()
                key = k.strip().lower()
                if key == "name" and v:
                    engagement.name = v
                elif key == "mode" and v:
                    norm_mode = v.strip().lower()
                    if norm_mode in ("evidence-only", "full", "off"):
                        engagement.mode = norm_mode  # type: ignore[arg-type]
                elif key in ("exam_start", "start", "started_at") and v:
                    engagement.exam_start = v
                elif key in ("duration_hours", "duration"):
                    try:
                        engagement.duration_hours = float(v)
                    except ValueError:
                        pass
                elif key in ("timezone", "tz") and v:
                    engagement.timezone = v
            continue

        if section in ("TARGETS", "TARGET", "HOSTS", "SCOPE"):
            kv = _parse_kv_bullet(line)
            if kv.get("slug") or kv.get("host") or kv.get("ip"):
                tgt_idx += 1
                host = kv.get("host") or kv.get("ip") or ""
                slug = kv.get("slug") or kv.get("name") or f"target-{tgt_idx:02d}"
                targets.append(
                    TargetSpec(
                        slug=slug,
                        host=host,
                        role=kv.get("role", ""),
                        notes=kv.get("notes", ""),
                        raw=line,
                    )
                )
            else:
                # Tolerant fallback: extract IP/hostname if present
                clean = re.sub(r"^[-*•]\s*", "", line).strip()
                ip_m = re.search(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b", clean)
                tgt_idx += 1
                targets.append(
                    TargetSpec(
                        slug=f"target-{tgt_idx:02d}",
                        host=ip_m.group(1) if ip_m else "",
                        role=clean[:80],
                        notes="",
                        raw=clean,
                    )
                )
            continue

        if section in ("CREDENTIALS", "CREDS", "ACCOUNTS"):
            kv = _parse_kv_bullet(line)
            cred_idx += 1
            if kv.get("user") or kv.get("username"):
                credentials.append(
                    CredentialEntry(
                        id=f"cred-{cred_idx}",
                        user=kv.get("user") or kv.get("username") or "",
                        secret=kv.get("secret") or kv.get("password") or kv.get("pass") or kv.get("key") or "",
                        scope=kv.get("scope") or kv.get("target") or "",
                        source="targets.txt",
                    )
                )
            else:
                clean = re.sub(r"^[-*•]\s*", "", line).strip()
                if ":" in clean:
                    u, s = clean.split(":", 1)
                    credentials.append(
                        CredentialEntry(
                            id=f"cred-{cred_idx}",
                            user=u.strip(),
                            secret=s.strip(),
                            scope="",
                            source="targets.txt",
                        )
                    )
                else:
                    raw_unparsed.append(line)
            continue

        if section in ("OBJECTIVES", "QUESTIONS", "FLAGS", "GOALS"):
            kv = _parse_kv_bullet(line)
            obj_idx += 1
            if kv.get("label") or kv.get("question") or kv.get("id"):
                st = (kv.get("status") or "pending").lower().strip()
                status_val = "completed" if st in ("done", "completed", "captured", "solved") else (
                    "in_progress" if st in ("in_progress", "active", "wip") else "pending"
                )
                objectives.append(
                    ObjectiveEntry(
                        id=kv.get("id") or f"Q{obj_idx}",
                        target=kv.get("target", ""),
                        label=kv.get("label") or kv.get("question") or line,
                        status=status_val,  # type: ignore[arg-type]
                        flag_value=kv.get("flag") or None,
                    )
                )
            else:
                clean = re.sub(r"^[-*•]\s*", "", line).strip()
                objectives.append(
                    ObjectiveEntry(
                        id=f"Q{obj_idx}",
                        target="",
                        label=clean,
                        status="pending",
                    )
                )
            continue

        raw_unparsed.append(line)

    return ParsedTargets(
        exists=True,
        paths=paths,
        engagement=engagement,
        targets=targets,
        credentials=credentials,
        objectives=objectives,
        raw_unparsed=raw_unparsed,
    )


def parse_preflight(telemetry_dir: Path) -> PreflightStatus:
    fpath = telemetry_dir / "preflight.json"
    if not fpath.exists():
        return PreflightStatus(present=False)
    try:
        data = json.loads(fpath.read_text(encoding="utf-8", errors="replace"))
        checks = [PreflightCheckItem(**c) for c in data.get("checks", []) if isinstance(c, dict)]
        return PreflightStatus(
            present=True,
            ts=data.get("ts"),
            agent=str(data.get("agent") or "unknown"),
            passed=bool(data.get("passed", False)),
            tmux_target=data.get("tmux_target"),
            checks=checks,
        )
    except Exception:  # noqa: BLE001
        return PreflightStatus(present=False)


def parse_kali_telemetry(telemetry_dir: Path, now: datetime) -> KaliTelemetry:
    fpath = telemetry_dir / "kali-net.json"
    if not fpath.exists():
        return KaliTelemetry(status="offline")
    try:
        data = json.loads(fpath.read_text(encoding="utf-8", errors="replace"))
        ts_str = data.get("ts")
        dt = parse_iso_ts(ts_str)
        age = (now - dt).total_seconds() if dt else None
        if age is None or age > 45:
            status = "offline"
        elif age > 15:
            status = "stale"
        else:
            status = "online"
        return KaliTelemetry(
            status=status,  # type: ignore[arg-type]
            age_seconds=round(age, 1) if age is not None else None,
            ts=ts_str,
            hostname=str(data.get("hostname") or "kali"),
            collector_pid=data.get("collector_pid"),
            uptime_s=int(data.get("uptime_s") or 0),
            agent_mode=str(data.get("agent_mode") or "auto"),
            tmux_target=data.get("tmux_target"),
            tmux_ready=bool(data.get("tmux_ready", False)),
            interfaces=[KaliInterface(**x) for x in data.get("interfaces", []) if isinstance(x, dict)],
            routes=[KaliRoute(**x) for x in data.get("routes", []) if isinstance(x, dict)],
            listeners=[KaliListener(**x) for x in data.get("listeners", []) if isinstance(x, dict)],
            established=[KaliConnection(**x) for x in data.get("established", []) if isinstance(x, dict)],
        )
    except Exception:  # noqa: BLE001
        return KaliTelemetry(status="offline")


def parse_agent_events(telemetry_dir: Path, limit: int = 200) -> list[dict[str, Any]]:
    fpath = telemetry_dir / "agent-events.jsonl"
    if not fpath.exists():
        return []
    events: list[dict[str, Any]] = []
    for line in fpath.read_text(encoding="utf-8", errors="replace").splitlines()[-limit:]:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                events.append(obj)
        except json.JSONDecodeError:
            continue
    return events


def parse_activity_logs(workspace_dir: Path) -> list[ActivityEntry]:
    entries: list[ActivityEntry] = []
    header_re = re.compile(
        r"^###\s*\[([^\]]+)\]\s*(.+?)(?:\s*\[(SUCCESS|FAILED|INFO|IN_PROGRESS|RUNNING)\])?\s*$",
        re.IGNORECASE,
    )
    for fpath in sorted(workspace_dir.glob("activity-log-*.md")):
        target = fpath.stem.replace("activity-log-", "")
        lines = fpath.read_text(encoding="utf-8", errors="replace").splitlines()
        current: dict[str, Any] | None = None
        in_code = False
        code_lines: list[str] = []
        idx = 0

        def flush() -> None:
            nonlocal current, idx, code_lines
            if not current:
                return
            idx += 1
            cmd = current.get("command") or "\n".join(code_lines).strip()
            combined = f"{current['title']} {current.get('action', '')} {cmd}"
            raw_status = current["status"].upper()
            norm_status = "RUNNING" if raw_status in ("IN_PROGRESS", "RUNNING") else (
                raw_status if raw_status in ("SUCCESS", "FAILED", "INFO") else "INFO"
            )
            entries.append(
                ActivityEntry(
                    id=f"act-{target}-{idx}",
                    ts=current["ts"],
                    target=target,
                    source="activity_log",
                    title=current["title"],
                    action=current.get("action", "").strip(),
                    command=cmd.strip(),
                    status=norm_status,  # type: ignore[arg-type]
                    vector=classify_vector(combined),
                )
            )
            current = None
            code_lines = []

        for line in lines:
            m = header_re.match(line.strip())
            if m and not in_code:
                flush()
                current = {
                    "ts": m.group(1).strip(),
                    "title": m.group(2).strip(),
                    "status": (m.group(3) or "INFO").upper(),
                    "action": "",
                    "command": "",
                }
                continue
            if current is None:
                continue
            stripped = line.strip()
            if stripped.startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                code_lines.append(line)
                continue
            act_m = re.match(r"^[-*]?\s*\*\*Action\*\*:\s*(.+)$", stripped, re.IGNORECASE)
            if act_m:
                current["action"] = act_m.group(1).strip()
                continue
            cmd_m = re.match(r"^[-*]?\s*\*\*Command\*\*:\s*`?(.+?)`?$", stripped, re.IGNORECASE)
            if cmd_m:
                current["command"] = cmd_m.group(1).strip()
                continue
            st_m = re.match(r"^[-*]?\s*\*\*Status\*\*:\s*\[?(\w+)\]?", stripped, re.IGNORECASE)
            if st_m:
                current["status"] = st_m.group(1).upper()
                continue
            if stripped and not stripped.startswith("#"):
                if not current["action"]:
                    current["action"] = stripped
        flush()
    return entries


def extract_flags(text: str) -> list[str]:
    found: list[str] = []
    for pat in FLAG_PATTERNS:
        for m in pat.finditer(text):
            val = m.group(1) if m.lastindex else m.group(0)
            if val and val not in found:
                found.append(val)
    return found


def parse_working_reports(workspace_dir: Path) -> tuple[list[WorkingReportStep], list[LintIssue], dict[str, dict[str, Any]]]:
    steps: list[WorkingReportStep] = []
    issues: list[LintIssue] = []
    report_meta: dict[str, dict[str, Any]] = {}

    step_re = re.compile(r"^(?:#{1,4}\s*)?(\d+)\)\s*(.+)$")
    img_re = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
    code_link_re = re.compile(r"(code/[A-Za-z0-9._/\-]+)")
    finding_re = re.compile(r"\*\*Finding[^*]*\*\*[:\s]*(.+)$", re.IGNORECASE)

    for fpath in sorted(workspace_dir.glob("working-report-*.md")):
        target = fpath.stem.replace("working-report-", "")
        raw_bytes = fpath.read_bytes()
        text = raw_bytes.decode("utf-8", errors="replace")
        lines = text.splitlines()

        # Linter check 1: ANSI escapes and non-printable/non-ASCII bytes with exact line numbers
        for line_no, line in enumerate(lines, start=1):
            if ANSI_ESCAPE_RE.search(line):
                issues.append(
                    LintIssue(
                        target=target,
                        file=fpath.name,
                        severity="warning",
                        code="ANSI_ESCAPE",
                        message=f"ANSI color/control escape sequence detected on line {line_no}",
                        line=line_no,
                    )
                )
            elif any(ord(ch) > 127 or (ord(ch) < 32 and ch not in ("\t", "\r", "\n")) or ord(ch) == 127 for ch in line):
                issues.append(
                    LintIssue(
                        target=target,
                        file=fpath.name,
                        severity="warning",
                        code="NON_ASCII",
                        message=f"Non-ASCII or control character detected on line {line_no}",
                        line=line_no,
                    )
                )

        # Linter check 2: flush-left image blank-line spacing & file existence
        referenced_shots: set[str] = set()
        referenced_code: set[str] = set()
        for line_no, line in enumerate(lines, start=1):
            m_img = img_re.search(line)
            if m_img:
                rel_img = m_img.group(1).strip()
                referenced_shots.add(rel_img)
                if line.startswith(" ") or line.startswith("\t"):
                    issues.append(
                        LintIssue(
                            target=target,
                            file=fpath.name,
                            severity="warning",
                            code="IMG_NOT_FLUSH_LEFT",
                            message=f"Image link on line {line_no} is indented (must be flush-left)",
                            line=line_no,
                        )
                    )
                prev_blank = (line_no == 1) or (lines[line_no - 2].strip() == "")
                next_blank = (line_no == len(lines)) or (lines[line_no].strip() == "")
                if not prev_blank or not next_blank:
                    issues.append(
                        LintIssue(
                            target=target,
                            file=fpath.name,
                            severity="warning",
                            code="IMG_MISSING_BLANK_LINE",
                            message=f"Image link on line {line_no} must be surrounded by empty lines",
                            line=line_no,
                        )
                    )
                img_disk = (workspace_dir / rel_img).resolve()
                try:
                    img_disk.relative_to(workspace_dir.resolve())
                    if not img_disk.exists():
                        issues.append(
                            LintIssue(
                                target=target,
                                file=fpath.name,
                                severity="error",
                                code="MISSING_SCREENSHOT",
                                message=f"Referenced screenshot missing on disk: {rel_img}",
                                line=line_no,
                            )
                        )
                    elif img_disk.stat().st_size == 0:
                        issues.append(
                            LintIssue(
                                target=target,
                                file=fpath.name,
                                severity="error",
                                code="EMPTY_SCREENSHOT",
                                message=f"Referenced screenshot is 0 bytes: {rel_img}",
                                line=line_no,
                            )
                        )
                except ValueError:
                    issues.append(
                        LintIssue(
                            target=target,
                            file=fpath.name,
                            severity="error",
                            code="INVALID_SCREENSHOT_PATH",
                            message=f"Screenshot path escapes workspace: {rel_img}",
                            line=line_no,
                        )
                    )

            for m_code in code_link_re.finditer(line):
                rel_code = m_code.group(1).rstrip(").,;:`'\"")
                referenced_code.add(rel_code)
                code_disk = (workspace_dir / rel_code).resolve()
                try:
                    code_disk.relative_to(workspace_dir.resolve())
                    if not code_disk.exists():
                        issues.append(
                            LintIssue(
                                target=target,
                                file=fpath.name,
                                severity="error",
                                code="MISSING_CODE_FILE",
                                message=f"Referenced script missing on disk: {rel_code}",
                                line=line_no,
                            )
                        )
                except ValueError:
                    pass

        # Parse numbered steps
        target_steps: list[WorkingReportStep] = []
        cur: dict[str, Any] | None = None
        in_fence = False
        fence_lang = ""
        fence_buf: list[str] = []

        def flush_step() -> None:
            nonlocal cur
            if not cur:
                return
            summary_text = "\n".join(cur["summary_lines"]).strip()
            prose_lines = [
                ln
                for ln in cur["summary_lines"]
                if not re.fullmatch(r"(?:scripts?\s+used\s*:?\s*)?code/[A-Za-z0-9._/\-\s,`]+", ln.strip(), re.IGNORECASE)
            ]
            has_prose = bool(prose_lines or cur["findings"])
            findings_text = "\n".join(f.get("text", "") for f in cur["findings"]).strip()
            full_text = "\n".join([cur["title"], summary_text, findings_text, cur["command"], cur["output"]])
            target_steps.append(
                WorkingReportStep(
                    number=cur["number"],
                    target=target,
                    title=cur["title"].strip(),
                    summary=summary_text,
                    has_prose=has_prose,
                    command=cur["command"].strip(),
                    output=cur["output"].strip(),
                    code_files=sorted(set(cur["code_files"])),
                    screenshots=cur["screenshots"],
                    flags=extract_flags(full_text),
                    findings=cur["findings"],
                )
            )
            cur = None

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("```"):
                if not in_fence:
                    in_fence = True
                    fence_lang = stripped[3:].strip().lower()
                    fence_buf = []
                else:
                    in_fence = False
                    block = "\n".join(fence_buf).strip()
                    if cur is not None and block:
                        if fence_lang in ("bash", "sh", "shell", "zsh", "powershell", "cmd") or not cur["command"]:
                            cur["command"] = (cur["command"] + "\n" + block).strip() if cur["command"] else block
                        else:
                            cur["output"] = (cur["output"] + "\n" + block).strip() if cur["output"] else block
                    fence_buf = []
                    fence_lang = ""
                continue

            if in_fence:
                fence_buf.append(line)
                continue

            m_step = step_re.match(stripped)
            if m_step:
                flush_step()
                cur = {
                    "number": int(m_step.group(1)),
                    "title": m_step.group(2).strip(),
                    "summary_lines": [],
                    "summary": "",
                    "command": "",
                    "output": "",
                    "code_files": [],
                    "screenshots": [],
                    "findings": [],
                }
                continue

            if cur is None:
                continue

            for m_img in img_re.finditer(line):
                cur["screenshots"].append(m_img.group(1).strip())
            for m_code in code_link_re.finditer(line):
                cur["code_files"].append(m_code.group(1).rstrip(").,;:`'\""))
            m_find = finding_re.search(stripped)
            if m_find:
                clean_finding = m_find.group(1).strip().replace("`", "")
                cur["findings"].append({"text": clean_finding})
                continue
            if stripped and not img_re.fullmatch(stripped):
                clean_line = re.sub(r"\*\*([^*]+)\*\*", r"\1", stripped).replace("`", "")
                cur["summary_lines"].append(clean_line)

        flush_step()

        # Linter check 3: step numbering continuity + missing evidence per step
        expected = 1
        for st in target_steps:
            if st.number != expected:
                issues.append(
                    LintIssue(
                        target=target,
                        file=fpath.name,
                        severity="error",
                        code="STEP_NUMBERING_GAP",
                        message=f"Expected step {expected}) but found {st.number})",
                    )
                )
            if not st.screenshots:
                issues.append(
                    LintIssue(
                        target=target,
                        file=fpath.name,
                        severity="warning",
                        code="STEP_MISSING_SCREENSHOT",
                        message=f"Step {st.number}) has no linked screenshot",
                    )
                )
            if st.command and not st.output:
                issues.append(
                    LintIssue(
                        target=target,
                        file=fpath.name,
                        severity="warning",
                        code="STEP_MISSING_OUTPUT",
                        message=f"Step {st.number}) has a command block but no output block",
                    )
                )
            expected = st.number + 1

        steps.extend(target_steps)
        report_meta[target] = {
            "report_file": fpath.name,
            "steps": target_steps,
            "referenced_shots": referenced_shots,
            "referenced_code": referenced_code,
        }

    return steps, issues, report_meta


def scan_evidence_files(
    workspace_dir: Path,
    report_meta: dict[str, dict[str, Any]],
) -> tuple[list[EvidenceFile], list[EvidenceFile]]:
    all_ref_shots: set[str] = set()
    all_ref_code: set[str] = set()
    for meta in report_meta.values():
        all_ref_shots |= meta.get("referenced_shots", set())
        all_ref_code |= meta.get("referenced_code", set())

    screenshots: list[EvidenceFile] = []
    shots_root = workspace_dir / "screenshots"
    if shots_root.exists():
        for p in sorted(shots_root.rglob("*")):
            if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                rel = p.relative_to(workspace_dir).as_posix()
                parts = p.relative_to(shots_root).parts
                target = parts[0] if len(parts) > 1 else "general"
                screenshots.append(
                    EvidenceFile(
                        target=target,
                        rel_path=rel,
                        name=p.name,
                        size_bytes=p.stat().st_size,
                        referenced=rel in all_ref_shots,
                    )
                )

    code_files: list[EvidenceFile] = []
    code_root = workspace_dir / "code"
    if code_root.exists():
        for p in sorted(code_root.rglob("*")):
            if p.is_file() and not p.name.startswith("."):
                rel = p.relative_to(workspace_dir).as_posix()
                parts = p.relative_to(code_root).parts
                target = parts[0] if len(parts) > 1 else "general"
                code_files.append(
                    EvidenceFile(
                        target=target,
                        rel_path=rel,
                        name=p.name,
                        size_bytes=p.stat().st_size,
                        referenced=rel in all_ref_code,
                    )
                )

    return screenshots, code_files


def _command_stem(entry: ActivityEntry) -> str:
    raw = (entry.command or entry.title or "").strip().lower()
    raw = re.sub(r"\s+", " ", raw)
    # Normalize numeric IDs/timestamps to group retries against same endpoint/stem
    raw = re.sub(r"\b\d{4,}\b", "<N>", raw)
    return raw[:72]


def collapse_repeated_failures(entries: list[ActivityEntry]) -> list[ActivityEntry]:
    """Collapse consecutive FAILED entries sharing target + command/title stem."""
    collapsed: list[ActivityEntry] = []
    for entry in entries:
        if (
            entry.status == "FAILED"
            and collapsed
            and collapsed[-1].status == "FAILED"
            and collapsed[-1].target == entry.target
            and _command_stem(collapsed[-1]) == _command_stem(entry)
            and _command_stem(entry) != ""
        ):
            prev = collapsed[-1]
            if not prev.collapsed_items:
                prev.collapsed_items.append(
                    {"ts": prev.ts, "title": prev.title, "command": prev.command, "action": prev.action}
                )
            prev.collapsed_items.append(
                {"ts": entry.ts, "title": entry.title, "command": entry.command, "action": entry.action}
            )
            prev.repeat_count += 1
            prev.ts = entry.ts
        else:
            collapsed.append(entry)
    return collapsed


def _detect_loop_in_stream(entries: list[ActivityEntry], loop_threshold_count: int) -> tuple[str | None, int]:
    if len(entries) < loop_threshold_count:
        return None, 0
    tail = entries[-loop_threshold_count:]
    if not all(e.status == "FAILED" for e in tail):
        return None, 0
    stems = [_command_stem(e) for e in tail]
    if not stems[0] or len(set(stems)) != 1:
        return None, 0
    loop_stem = stems[0]
    cnt = 0
    for e in reversed(entries):
        if e.status == "FAILED" and _command_stem(e) == loop_stem:
            cnt += 1
        else:
            break
    return loop_stem, cnt


def compute_agent_pulse(
    agent_events: list[dict[str, Any]],
    activity_entries: list[ActivityEntry],
    kali: KaliTelemetry,
    now: datetime,
    idle_threshold_minutes: int,
    loop_threshold_count: int,
    tz_name: str | None = None,
) -> AgentPulse:
    latest_event = agent_events[-1] if agent_events else None
    latest_act = activity_entries[-1] if activity_entries else None

    last_ts_str: str | None = None
    last_dt: datetime | None = None
    for cand in (
        latest_event.get("ts") if latest_event else None,
        latest_act.ts if latest_act else None,
    ):
        dt = parse_iso_ts(cand, tz_name=tz_name)
        if dt and (last_dt is None or dt > last_dt):
            last_dt = dt
            last_ts_str = cand

    elapsed = (now - last_dt).total_seconds() if last_dt else None

    # Detect repeated failures in activity logs OR live agent-events stream
    loop_stem, loop_count = _detect_loop_in_stream(activity_entries, loop_threshold_count)
    if not loop_stem and agent_events:
        ev_entries = [
            ActivityEntry(
                id=f"ev-loop-{i}",
                ts=str(ev.get("ts") or ""),
                target=str(ev.get("target_hint") or "global"),
                source="agent_event",
                title=str(ev.get("tool") or ev.get("type") or ""),
                command=str(ev.get("summary") or ""),
                status="FAILED" if str(ev.get("status") or "").upper() in ("FAILED", "ERROR") else "INFO",
            )
            for i, ev in enumerate(agent_events[-25:])
        ]
        loop_stem, loop_count = _detect_loop_in_stream(ev_entries, loop_threshold_count)

    state: str = "offline"
    if loop_stem:
        state = "possible_loop"
    elif elapsed is not None:
        if elapsed <= idle_threshold_minutes * 60:
            state = "running"
        else:
            state = "idle"
    elif kali.status == "online":
        state = "idle"

    agent_name = str(latest_event.get("agent") if latest_event else kali.agent_mode or "none")
    model_name = str(latest_event.get("model") if latest_event else "")
    tool_name = str(latest_event.get("tool") if latest_event else "")
    cmd = str(
        (latest_event.get("summary") if latest_event else "")
        or (latest_act.command if latest_act else "")
        or (latest_act.title if latest_act else "")
    )
    target_hint = str(
        (latest_event.get("target_hint") if latest_event else "")
        or (latest_act.target if latest_act else "")
    )

    loop_alert = None
    if loop_stem:
        loop_alert = f"Possible retry loop: {loop_count} consecutive FAILED attempts matching '{loop_stem}'"

    return AgentPulse(
        state=state,  # type: ignore[arg-type]
        agent=agent_name,
        model=model_name,
        current_tool=tool_name or ("markdown" if latest_act else ""),
        current_command=cmd,
        target_hint=target_hint,
        last_activity_ts=last_ts_str,
        elapsed_seconds=round(elapsed, 1) if elapsed is not None else None,
        loop_alert=loop_alert,
        loop_stem=loop_stem,
        loop_count=loop_count,
    )


def compute_vector_coverage(
    activity_entries: list[ActivityEntry],
    confirmed_steps: list[WorkingReportStep],
) -> list[VectorCoverage]:
    stats: dict[str, dict[str, int]] = {v: {"attempts": 0, "successes": 0} for v, _ in OSAI_VECTORS}
    for entry in activity_entries:
        vec = entry.vector or classify_vector(f"{entry.title} {entry.command}")
        if vec and vec in stats:
            stats[vec]["attempts"] += 1
            if entry.status == "SUCCESS":
                stats[vec]["successes"] += 1
    for step in confirmed_steps:
        vec = classify_vector(f"{step.title} {step.summary} {step.command}")
        if vec and vec in stats:
            stats[vec]["attempts"] += 1
            stats[vec]["successes"] += 1

    out: list[VectorCoverage] = []
    for vec, _ in OSAI_VECTORS:
        att = stats[vec]["attempts"]
        suc = stats[vec]["successes"]
        if att == 0:
            st = "untouched"
        elif suc > 0:
            st = "succeeded"
        else:
            st = "failed"
        out.append(VectorCoverage(vector=vec, status=st, attempts=att, successes=suc))  # type: ignore[arg-type]
    return out


def load_objective_overrides(state_dir: Path) -> dict[str, dict[str, Any]]:
    fpath = state_dir / "objective-overrides.json"
    if not fpath.exists():
        return {}
    try:
        data = json.loads(fpath.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def save_objective_override(
    state_dir: Path,
    objective_id: str,
    patch: ObjectiveOverridePatch,
) -> dict[str, dict[str, Any]]:
    state_dir.mkdir(parents=True, exist_ok=True)
    overrides = load_objective_overrides(state_dir)
    cur = dict(overrides.get(objective_id, {}))
    for k, v in patch.model_dump(exclude_none=True).items():
        cur[k] = v
    overrides[objective_id] = cur
    fpath = state_dir / "objective-overrides.json"
    tmp = fpath.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(overrides, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, fpath)
    return overrides


def _classify_flag_kind(text: str) -> str:
    low = text.lower()
    if "ai_vector" in low or "ai vector" in low:
        return "ai_vector"
    if "trad_vector" in low or "trad vector" in low:
        return "trad_vector"
    if "dc flag" in low or "dc_flag" in low or "domain controller" in low:
        return "dc"
    if "proof.txt" in low or "root" in low or "admin" in low:
        return "proof"
    if "local.txt" in low or "foothold" in low:
        return "local"
    return "generic"


def parse_flags_file(
    workspace_dir: Path,
    targets: list[TargetSpec],
) -> list[FlagRecord]:
    """Parse driver-maintained append-only flags.txt blocks."""
    fpath = workspace_dir / "flags.txt"
    if not fpath.exists():
        return []

    ip_to_slug = {t.host.strip().lower(): t.slug for t in targets if t.host.strip()}
    slug_set = {t.slug.strip().lower(): t.slug for t in targets if t.slug.strip()}

    field_re = re.compile(r"^\[(TIME|HOSTNAME|IP|FLAG NAME|FLAG CONTENTS)\]\s*(.*)$", re.IGNORECASE)
    records: list[FlagRecord] = []
    cur: dict[str, str] = {}
    idx = 0

    def flush() -> None:
        nonlocal cur, idx
        contents = cur.get("flag contents", "").strip()
        if not contents:
            cur = {}
            return
        idx += 1
        ip = cur.get("ip", "").strip()
        hostname = cur.get("hostname", "").strip()
        flag_name = cur.get("flag name", "").strip()
        resolved_target = (
            ip_to_slug.get(ip.lower())
            or slug_set.get(hostname.lower())
            or hostname
            or ip
            or ""
        )
        records.append(
            FlagRecord(
                id=f"flag-{idx}",
                time=cur.get("time", "").strip(),
                hostname=hostname,
                ip=ip,
                flag_name=flag_name,
                flag_contents=contents,
                target=resolved_target,
                in_working_report=False,
                source="flags.txt",
            )
        )
        cur = {}

    for raw_line in fpath.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line:
            if cur.get("flag contents"):
                flush()
            continue
        m = field_re.match(line)
        if m:
            key = m.group(1).lower()
            val = m.group(2).strip()
            if key == "time" and cur.get("flag contents"):
                flush()
            cur[key] = val
    flush()
    return records


def _parse_kv_ledger_blocks(fpath: Path, block_start_keys: set[str]) -> list[dict[str, str]]:
    if not fpath.exists():
        return []
    blocks: list[dict[str, str]] = []
    cur: dict[str, str] = {}
    kv_re = re.compile(r"^[-*]?\s*\*?\*?([A-Z][A-Z0-9 /_-]{1,28})\*?\*?:\s*(.*)$")

    def flush() -> None:
        nonlocal cur
        if any(v.strip() for v in cur.values()):
            blocks.append(cur)
        cur = {}

    for raw_line in fpath.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("```"):
            if line.startswith("```") and cur:
                flush()
            continue
        if line.startswith("#") or line == "---":
            if cur:
                flush()
            continue
        m = kv_re.match(line)
        if m:
            key = m.group(1).strip().upper()
            val = m.group(2).strip()
            if key in block_start_keys and key in cur:
                flush()
            cur[key] = val
    flush()
    return blocks


def parse_targets_ledger(workspace_dir: Path) -> list[dict[str, str]]:
    """Parse driver-maintained targets.md ledger blocks."""
    return _parse_kv_ledger_blocks(workspace_dir / "targets.md", {"IP", "HOSTNAME"})


def parse_credentials_ledger(workspace_dir: Path) -> list[CredentialEntry]:
    """Parse driver-maintained credentials.md ledger blocks."""
    blocks = _parse_kv_ledger_blocks(workspace_dir / "credentials.md", {"ID", "PRINCIPAL"})
    creds: list[CredentialEntry] = []
    for idx, blk in enumerate(blocks, start=1):
        principal = blk.get("PRINCIPAL", "").strip()
        value = blk.get("VALUE", "").strip()
        if not principal and not value:
            continue
        scope_parts = [
            blk.get("VALIDATED AGAINST", "").strip(),
            blk.get("EXPECTED SCOPE", "").strip(),
            blk.get("SOURCE HOST", "").strip(),
        ]
        scope = next((p for p in scope_parts if p), "")
        cred_type = blk.get("TYPE", "").strip()
        if cred_type and scope:
            scope = f"{scope} ({cred_type})"
        elif cred_type:
            scope = cred_type
        creds.append(
            CredentialEntry(
                id=blk.get("ID", "").strip() or f"ledger-cred-{idx}",
                user=principal or blk.get("ID", f"cred-{idx}"),
                secret=value,
                scope=scope,
                source="credentials.md",
            )
        )
    return creds


def merge_ledgers_into_targets(
    parsed_targets: ParsedTargets,
    ledger_targets: list[dict[str, str]],
    ledger_creds: list[CredentialEntry],
) -> None:
    """Enrich parsed_targets in-place with hosts/credentials recorded in targets.md & credentials.md."""
    by_ip = {t.host.strip().lower(): t for t in parsed_targets.targets if t.host.strip()}
    by_slug = {t.slug.strip().lower(): t for t in parsed_targets.targets if t.slug.strip()}

    for idx, blk in enumerate(ledger_targets, start=1):
        ip = blk.get("IP", "").strip()
        hostname = blk.get("HOSTNAME", "").strip()
        role = blk.get("ROLE", "").strip()
        chain = blk.get("CHAIN", "").strip()
        ports = blk.get("PORTS / SERVICES", "").strip()
        route = blk.get("ROUTE / PIVOT", "").strip()
        access = blk.get("CURRENT ACCESS", "").strip()
        if not ip and not hostname:
            continue

        note_bits = [b for b in (chain and f"Chain: {chain}", ports and f"Ports: {ports}", route and f"Pivot: {route}", access and f"Access: {access}") if b]
        extra_notes = " | ".join(note_bits)

        existing = by_ip.get(ip.lower()) or by_slug.get(hostname.lower())
        if existing:
            if not existing.role and role:
                existing.role = role
            if extra_notes and extra_notes not in existing.notes:
                existing.notes = f"{existing.notes} | {extra_notes}".strip(" |")
        else:
            raw_slug = hostname or ip or f"ledger-target-{idx:02d}"
            slug = re.sub(r"[^a-z0-9._-]+", "-", raw_slug.lower()).strip("-") or f"ledger-target-{idx:02d}"
            spec = TargetSpec(
                slug=slug,
                host=ip or hostname,
                role=role or blk.get("OPERATING SYSTEM", "").strip(),
                notes=extra_notes,
                raw=f"targets.md: {hostname or ip}",
            )
            parsed_targets.targets.append(spec)
            if spec.host:
                by_ip[spec.host.lower()] = spec
            by_slug[spec.slug.lower()] = spec

    existing_cred_keys = {
        (c.user.strip().lower(), c.secret.strip())
        for c in parsed_targets.credentials
    }
    for lc in ledger_creds:
        key = (lc.user.strip().lower(), lc.secret.strip())
        if key not in existing_cred_keys:
            parsed_targets.credentials.append(lc)
            existing_cred_keys.add(key)


def parse_report_agent_status(
    workspace_dir: Path,
    confirmed_steps: list[WorkingReportStep],
    now: datetime,
    tz_name: str | None = None,
) -> ReportAgentStatus:
    """Inspect report-agent-log.md, report.md, and skeleton-vs-prose step counts."""
    skeleton_cnt = sum(1 for s in confirmed_steps if not s.has_prose)
    prose_cnt = sum(1 for s in confirmed_steps if s.has_prose)

    report_md = workspace_dir / "report.md"
    report_md_exists = report_md.exists() and report_md.is_file()
    report_md_size = 0
    report_md_updated: str | None = None
    if report_md_exists:
        try:
            st = report_md.stat()
            report_md_size = st.st_size
            report_md_updated = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except OSError:
            pass

    log_path = workspace_dir / "report-agent-log.md"
    if not log_path.exists():
        return ReportAgentStatus(
            present=False,
            status="missing",
            report_md_exists=report_md_exists,
            report_md_size_bytes=report_md_size,
            report_md_updated_ts=report_md_updated,
            skeleton_steps_count=skeleton_cnt,
            prose_steps_count=prose_cnt,
        )

    text = log_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    ts_re = re.compile(r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2})?)")

    pass_indices: list[int] = []
    last_ts_str: str | None = None
    last_dt: datetime | None = None
    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        m_ts = ts_re.search(stripped)
        if m_ts and (stripped.startswith("#") or stripped.startswith("[") or "pass" in stripped.lower()):
            pass_indices.append(idx)
            cand = m_ts.group(1)
            dt = parse_iso_ts(cand, tz_name=tz_name)
            if dt and (last_dt is None or dt >= last_dt):
                last_dt = dt
                last_ts_str = cand

    if last_dt is None:
        # Fallback to file mtime if log entries didn't match standard timestamp format
        try:
            mtime_dt = datetime.fromtimestamp(log_path.stat().st_mtime, tz=timezone.utc)
            last_dt = mtime_dt
            last_ts_str = mtime_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        except OSError:
            pass

    age = (now - last_dt).total_seconds() if last_dt else None
    # Writer runs roughly every 15 minutes; mark stale after 25 minutes
    status: str = "active" if (age is not None and age <= 25 * 60) else "stale"

    tail_lines = lines[pass_indices[-1]:] if pass_indices else lines[-12:]
    latest_summary = ""
    reported_gaps: list[str] = []
    in_gaps = False
    for tl in tail_lines:
        s = tl.strip()
        if not s:
            continue
        if not latest_summary and not s.startswith("-"):
            latest_summary = s.lstrip("#").strip()
        low = s.lower()
        if "gap" in low or "missing" in low:
            in_gaps = True
            if ":" in s:
                after = s.split(":", 1)[1].strip()
                if after and after.lower() not in ("none", "0", "no gaps"):
                    reported_gaps.append(after)
            continue
        if in_gaps and s.startswith(("-", "*")):
            item = s.lstrip("-* ").strip()
            if item and item.lower() not in ("none", "no gaps"):
                reported_gaps.append(item)

    return ReportAgentStatus(
        present=True,
        last_pass_ts=last_ts_str,
        age_seconds=round(age, 1) if age is not None else None,
        status=status,  # type: ignore[arg-type]
        pass_count=max(len(pass_indices), 1 if text.strip() else 0),
        latest_summary=latest_summary[:200],
        reported_gaps=reported_gaps[:12],
        report_md_exists=report_md_exists,
        report_md_size_bytes=report_md_size,
        report_md_updated_ts=report_md_updated,
        skeleton_steps_count=skeleton_cnt,
        prose_steps_count=prose_cnt,
    )


def reconcile_flags_and_auxiliary_lint(
    workspace_dir: Path,
    flag_records: list[FlagRecord],
    confirmed_steps: list[WorkingReportStep],
) -> tuple[list[FlagRecord], list[LintIssue]]:
    """Cross-check flags.txt vs working reports and lint report.md for ASCII/ANSI compliance."""
    extra_issues: list[LintIssue] = []

    report_flag_values: set[str] = set()
    report_flag_targets: dict[str, str] = {}
    for st in confirmed_steps:
        for fl in st.flags:
            report_flag_values.add(fl)
            report_flag_targets.setdefault(fl, st.target)

    combined_flags: list[FlagRecord] = []
    flags_txt_values: set[str] = set()
    for rec in flag_records:
        flags_txt_values.add(rec.flag_contents)
        in_rep = rec.flag_contents in report_flag_values
        updated = rec.model_copy(update={"in_working_report": in_rep})
        combined_flags.append(updated)
        if not in_rep:
            extra_issues.append(
                LintIssue(
                    target=rec.target or "flags.txt",
                    file="flags.txt",
                    severity="warning",
                    code="FLAG_NOT_IN_REPORT",
                    message=f"Flag '{rec.flag_name or rec.flag_contents[:16]}' is in flags.txt but not yet in any working-report",
                )
            )

    # Surface working-report flags that haven't been logged to flags.txt yet
    idx = len(combined_flags)
    for fl in sorted(report_flag_values):
        if fl not in flags_txt_values:
            idx += 1
            tgt = report_flag_targets.get(fl, "")
            combined_flags.append(
                FlagRecord(
                    id=f"rep-flag-{idx}",
                    flag_name="working-report",
                    flag_contents=fl,
                    target=tgt,
                    in_working_report=True,
                    source="working_report",
                )
            )
            extra_issues.append(
                LintIssue(
                    target=tgt or "flags.txt",
                    file="flags.txt",
                    severity="warning",
                    code="FLAG_NOT_IN_FLAGS_TXT",
                    message=f"Flag '{fl[:24]}' appears in working-report-{tgt}.md but is missing from flags.txt",
                )
            )

    # Check report.md for ANSI / non-ASCII if present
    report_md = workspace_dir / "report.md"
    if report_md.exists() and report_md.is_file():
        for line_no, line in enumerate(report_md.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
            if ANSI_ESCAPE_RE.search(line):
                extra_issues.append(
                    LintIssue(
                        target="report.md",
                        file="report.md",
                        severity="warning",
                        code="ANSI_ESCAPE",
                        message=f"ANSI escape sequence detected in report.md on line {line_no}",
                        line=line_no,
                    )
                )
                break
            if any(ord(ch) > 127 or (ord(ch) < 32 and ch not in ("\t", "\r", "\n")) or ord(ch) == 127 for ch in line):
                extra_issues.append(
                    LintIssue(
                        target="report.md",
                        file="report.md",
                        severity="warning",
                        code="NON_ASCII",
                        message=f"Non-ASCII character detected in report.md on line {line_no}",
                        line=line_no,
                    )
                )
                break

    return combined_flags, extra_issues


def build_target_summaries_and_readiness(
    parsed_targets: ParsedTargets,
    activity_entries: list[ActivityEntry],
    confirmed_steps: list[WorkingReportStep],
    lint_issues: list[LintIssue],
    report_meta: dict[str, dict[str, Any]],
    screenshots: list[EvidenceFile],
    code_files: list[EvidenceFile],
    state_dir: Path | None = None,
    flag_records: list[FlagRecord] | None = None,
    ledger_targets: list[dict[str, str]] | None = None,
) -> tuple[list[TargetSummary], list[ReportReadinessTarget], int, int]:
    # Collect all target slugs from targets.txt + discovered files/evidence dirs
    target_map: dict[str, TargetSpec] = {t.slug: t for t in parsed_targets.targets}
    for entry in activity_entries:
        if entry.target and entry.target not in target_map and entry.target not in ("global", "operator"):
            target_map[entry.target] = TargetSpec(slug=entry.target)
    for step in confirmed_steps:
        if step.target and step.target not in target_map:
            target_map[step.target] = TargetSpec(slug=step.target)
    for ev in (*screenshots, *code_files):
        if ev.target and ev.target not in target_map and ev.target != "general":
            target_map[ev.target] = TargetSpec(slug=ev.target)

    # Apply manual objective overrides first (manual status takes precedence)
    obj_overrides = load_objective_overrides(state_dir) if state_dir else {}
    for obj in parsed_targets.objectives:
        ov = obj_overrides.get(obj.id)
        if isinstance(ov, dict):
            if ov.get("status") in ("pending", "in_progress", "completed"):
                obj.status = ov["status"]
                obj.manual_override = True
            if ov.get("flag_value") is not None:
                obj.flag_value = str(ov["flag_value"]) or None
            if ov.get("notes") is not None:
                obj.notes = str(ov["notes"])

    # Auto-match captured flags from flags.txt + working reports onto pending objectives (1-to-1)
    flags_by_target: dict[str, list[tuple[str, str]]] = {}
    all_flags: list[tuple[str, str]] = []
    for rec in flag_records or []:
        kind = _classify_flag_kind(f"{rec.flag_name} {rec.hostname}")
        if rec.target:
            flags_by_target.setdefault(rec.target, [])
            if not any(existing == rec.flag_contents for existing, _ in flags_by_target[rec.target]):
                flags_by_target[rec.target].append((rec.flag_contents, kind))
        if not any(existing == rec.flag_contents for existing, _ in all_flags):
            all_flags.append((rec.flag_contents, kind))

    for step in confirmed_steps:
        ctx_low = f"{step.title} {step.summary} {step.command} {' '.join(f.get('text', '') for f in step.findings)}"
        flag_kind = _classify_flag_kind(ctx_low)
        for fl in step.flags:
            flags_by_target.setdefault(step.target, [])
            if not any(existing == fl for existing, _ in flags_by_target[step.target]):
                flags_by_target[step.target].append((fl, flag_kind))
            if not any(existing == fl for existing, _ in all_flags):
                all_flags.append((fl, flag_kind))

    used_flags: set[str] = {o.flag_value for o in parsed_targets.objectives if o.flag_value}
    for obj in parsed_targets.objectives:
        if obj.status == "completed" or obj.manual_override:
            continue
        candidates = flags_by_target.get(obj.target, []) if obj.target else all_flags
        wanted_kind = _classify_flag_kind(obj.label)

        chosen: str | None = None
        if wanted_kind != "generic":
            for fl, kind in candidates:
                if fl in used_flags:
                    continue
                if kind == wanted_kind:
                    chosen = fl
                    break
        if chosen is None:
            for fl, kind in candidates:
                if fl in used_flags:
                    continue
                if wanted_kind != "generic" and kind != "generic" and kind != wanted_kind:
                    continue
                if fl.startswith("OS{") or fl.upper().startswith("FLAG{") or wanted_kind != "generic":
                    chosen = fl
                    break
        if chosen:
            obj.flag_value = chosen
            obj.status = "completed"
            used_flags.add(chosen)

    cleanup_by_host: dict[str, str] = {}
    for blk in ledger_targets or []:
        c_val = blk.get("CLEANUP", "").strip()
        if not c_val:
            continue
        for key in (blk.get("IP", "").strip().lower(), blk.get("HOSTNAME", "").strip().lower()):
            if key:
                cleanup_by_host[key] = c_val

    summaries: list[TargetSummary] = []
    readiness_list: list[ReportReadinessTarget] = []

    for slug, spec in target_map.items():
        t_acts = [a for a in activity_entries if a.target == slug]
        t_steps = [s for s in confirmed_steps if s.target == slug]
        t_issues = [i for i in lint_issues if i.target == slug]
        t_objs = [o for o in parsed_targets.objectives if o.target == slug]
        t_flags = [fl for fl, _ in flags_by_target.get(slug, [])]
        t_shots = [s for s in screenshots if s.target == slug]
        t_code = [c for c in code_files if c.target == slug]

        err_cnt = sum(1 for i in t_issues if i.severity == "error")
        warn_cnt = sum(1 for i in t_issues if i.severity == "warning")
        # Readiness score: start at 100, penalize errors by 20, warnings by 5; 70 if activity exists without a report yet
        score = max(0, 100 - err_cnt * 20 - warn_cnt * 5) if slug in report_meta else (100 if not t_acts else 70)

        readiness_list.append(
            ReportReadinessTarget(
                target=slug,
                report_file=report_meta.get(slug, {}).get("report_file"),
                step_count=len(t_steps),
                screenshot_count=len(t_shots),
                code_file_count=len(t_code),
                error_count=err_cnt,
                warning_count=warn_cnt,
                readiness_pct=score,
                issues=t_issues,
            )
        )

        # Infer phase
        phase: str = "Unscanned"
        if t_flags or (t_objs and all(o.status == "completed" for o in t_objs)):
            phase = "Flagged"
        elif any(classify_vector(f"{s.title} {s.summary}") in ("Prompt Injection", "RAG", "Embeddings", "MCP/Tools", "A2A") for s in t_steps):
            phase = "AI Exploit"
        elif t_steps:
            phase = "Foothold"
        elif t_acts:
            phase = "Recon"

        cleanup_state = (
            cleanup_by_host.get(spec.host.strip().lower())
            or cleanup_by_host.get(slug.lower())
            or ""
        )

        summaries.append(
            TargetSummary(
                slug=slug,
                host=spec.host,
                role=spec.role,
                notes=spec.notes,
                phase=phase,  # type: ignore[arg-type]
                objectives_total=len(t_objs),
                objectives_done=sum(1 for o in t_objs if o.status == "completed"),
                flags=t_flags,
                confirmed_steps=len(t_steps),
                attempts_total=len(t_acts),
                failed_attempts=sum(1 for a in t_acts if a.status == "FAILED"),
                report_gaps=err_cnt + warn_cnt,
                cleanup=cleanup_state,
            )
        )

    # Include global/auxiliary lint issues (e.g. report.md, flags.txt) in readiness list if present
    known_targets = set(target_map.keys())
    aux_targets = sorted({i.target for i in lint_issues if i.target and i.target not in known_targets})
    for aux in aux_targets:
        aux_issues = [i for i in lint_issues if i.target == aux]
        err_cnt = sum(1 for i in aux_issues if i.severity == "error")
        warn_cnt = sum(1 for i in aux_issues if i.severity == "warning")
        readiness_list.append(
            ReportReadinessTarget(
                target=aux,
                report_file=aux if aux.endswith(".md") or aux.endswith(".txt") else None,
                step_count=0,
                screenshot_count=0,
                code_file_count=0,
                error_count=err_cnt,
                warning_count=warn_cnt,
                readiness_pct=max(0, 100 - err_cnt * 20 - warn_cnt * 5),
                issues=aux_issues,
            )
        )

    overall_pct = (
        round(sum(r.readiness_pct for r in readiness_list) / len(readiness_list))
        if readiness_list
        else 100
    )
    total_gaps = sum(r.error_count + r.warning_count for r in readiness_list)
    return summaries, readiness_list, overall_pct, total_gaps
