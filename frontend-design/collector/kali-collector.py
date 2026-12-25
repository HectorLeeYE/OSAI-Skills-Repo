#!/usr/bin/env python3
"""
OSAI Dashboard — Kali Telemetry Collector & Guarded Nudge/Interrupt Bridge.

Zero third-party dependencies (Python 3 standard library only).
Runs inside the Kali VM against the VMware shared exam folder:
  python3 kali-collector.py --targets /mnt/hgfs/osai-exam/targets.txt --agent auto
  python3 kali-collector.py --targets /mnt/hgfs/osai-exam/targets.txt --check-preflight
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
    data = json.dumps(payload, indent=2, ensure_ascii=True) + "\n"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_path, path)


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=True) + "\n"
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(line)
        fh.flush()


def parse_paths_from_targets(targets_file: Path) -> dict[str, str]:
    paths: dict[str, str] = {}
    if not targets_file.exists():
        return paths
    in_paths = False
    for raw_line in targets_file.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            md_match = re.match(r"^#{1,3}\s+(.+)$", line)
            if md_match:
                in_paths = md_match.group(1).strip().upper() == "PATHS"
            continue
        sec_match = re.match(r"^\[([A-Za-z0-9_\- ]+)\]$", line)
        if sec_match:
            in_paths = sec_match.group(1).strip().upper() == "PATHS"
            continue
        if in_paths and "=" in line:
            key, val = line.split("=", 1)
            val = re.split(r"\s+#", val, maxsplit=1)[0].strip()
            key = key.strip().lower()
            if key and val:
                paths[key] = val
    return paths


def run_cmd(cmd: list[str], timeout: float = 4.0) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except FileNotFoundError:
        return 127, "", f"command not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, "", f"timeout running: {' '.join(cmd)}"
    except Exception as exc:  # noqa: BLE001
        return 1, "", str(exc)


def check_tmux_pane(tmux_target: str) -> tuple[bool, str]:
    if not tmux_target:
        return False, "tmux_target not configured"
    rc, _, err = run_cmd(["tmux", "display-message", "-p", "-t", tmux_target, "#{pane_id}"])
    if rc == 0:
        return True, "pane reachable"
    session_name = tmux_target.split(":", 1)[0]
    rc2, _, err2 = run_cmd(["tmux", "has-session", "-t", session_name])
    if rc2 == 0:
        return False, f"session '{session_name}' exists, pane '{tmux_target}' not found"
    return False, (err or err2 or "tmux session unavailable").strip()


def run_preflight(
    targets_file: Path,
    shared_root: Path,
    paths_cfg: dict[str, str],
    agent_mode: str,
    tmux_target: str,
) -> dict[str, Any]:
    telemetry_dir = Path(paths_cfg.get("telemetry_dir", str(shared_root / ".dashboard" / "telemetry")))
    inbox_dir = shared_root / ".dashboard" / "inbox"
    state_dir = shared_root / ".dashboard" / "state"
    code_dir = Path(paths_cfg.get("code_dir", str(shared_root / "code")))
    screenshots_dir = Path(paths_cfg.get("screenshots_dir", str(shared_root / "screenshots")))
    working_dir = Path(paths_cfg.get("working_dir", str(shared_root)))

    # Halt only when evidence paths are broken; dashboard telemetry/inbox/state are non-critical (warn-and-continue)
    writable_targets = [
        ("shared_root", shared_root, True),
        ("working_dir", working_dir, True),
        ("code_dir", code_dir, True),
        ("screenshots_dir", screenshots_dir, True),
        ("telemetry_dir", telemetry_dir, False),
        ("inbox_dir", inbox_dir, False),
        ("state_dir", state_dir, False),
    ]

    checks: list[dict[str, Any]] = []
    all_required_ok = True

    for key, dir_path, required in writable_targets:
        exists = False
        writable = False
        error_msg = ""
        try:
            dir_path.mkdir(parents=True, exist_ok=True)
            exists = dir_path.exists() and dir_path.is_dir()
            if exists:
                probe = dir_path / f".write-test.{os.getpid()}.tmp"
                probe.write_text("ok\n", encoding="utf-8")
                probe.unlink(missing_ok=True)
                writable = True
        except Exception as exc:  # noqa: BLE001
            error_msg = str(exc)
        ok = exists and writable
        if required and not ok:
            all_required_ok = False
        checks.append(
            {
                "key": key,
                "path": str(dir_path),
                "required": required,
                "exists": exists,
                "writable": writable,
                "ok": ok,
                "message": error_msg or ("writable" if ok else "not writable"),
            }
        )

    for key in ("opencode_logs", "vibe_logs"):
        raw = paths_cfg.get(key)
        if not raw:
            continue
        p = Path(os.path.expanduser(raw))
        exists = p.exists()
        readable = exists and os.access(p, os.R_OK)
        checks.append(
            {
                "key": key,
                "path": str(p),
                "required": False,
                "exists": exists,
                "readable": readable,
                "ok": readable,
                "message": "readable" if readable else "not found (non-fatal if other CLI active)",
            }
        )

    if tmux_target:
        tmux_ok, tmux_msg = check_tmux_pane(tmux_target)
        checks.append(
            {
                "key": "tmux_target",
                "path": tmux_target,
                "required": False,
                "exists": tmux_ok,
                "writable": tmux_ok,
                "ok": tmux_ok,
                "message": tmux_msg,
            }
        )

    result = {
        "ts": utc_now_iso(),
        "agent": agent_mode,
        "targets_file": str(targets_file),
        "passed": all_required_ok,
        "tmux_target": tmux_target or None,
        "checks": checks,
    }
    try:
        atomic_write_json(telemetry_dir / "preflight.json", result)
    except Exception:  # noqa: BLE001
        pass
    return result


def read_proc_cmdline(pid: int | None) -> str:
    if not pid or pid <= 0:
        return ""
    proc_path = Path(f"/proc/{pid}/cmdline")
    try:
        raw = proc_path.read_bytes()
        if not raw:
            return ""
        return " ".join(part.decode("utf-8", errors="replace") for part in raw.split(b"\x00") if part).strip()
    except OSError:
        return ""


def classify_process(process_name: str, port: int, cmdline: str = "") -> str:
    proc = (process_name or "").lower()
    cmd = (cmdline or "").lower()
    combined = f"{proc} {cmd}".strip()

    # High-specificity cmdline inspection first (distinguishes python3 http.server vs pwncat vs impacket)
    if any(tok in cmd for tok in ("smbserver", "impacket", "responder", "ldaprelay", "ntlmrelayx", "evil-winrm")):
        return "smb_ldap_exfil"
    if any(tok in cmd for tok in ("pwncat", "penelope", "msfconsole", "reverse_shell", "pty.spawn", "sliver", "havoc")):
        return "reverse_shell_listener"
    if any(tok in cmd for tok in ("http.server", "simplehttpserver", "updog", "uvicorn", "flask", "gunicorn")):
        return "http_staging"
    if "ssh" in combined and re.search(r"(?:^|\s)-[dlrw]\b", cmd):
        return "tunnel_proxy"
    if any(tok in combined for tok in ("chisel", "ligolo", "sshuttle", "proxychains", "gost", "frpc", "frps")):
        return "tunnel_proxy"

    # Binary name checks
    if any(tok in proc for tok in ("nc", "ncat", "netcat", "rlwrap", "pwncat", "socat", "msfconsole", "sliver", "havoc")):
        return "reverse_shell_listener"
    if any(tok in proc for tok in ("smbserver", "responder", "impacket", "evil-winrm", "ldap")):
        return "smb_ldap_exfil"
    if any(tok in proc for tok in ("updog", "caddy", "nginx", "apache", "php", "uvicorn")):
        return "http_staging"

    # Port-based hints (Sliver mTLS default 8888, zero-loader HTTPS staging default 8443)
    if port in (4444, 4445, 9001, 9002, 1337, 8888):
        return "reverse_shell_listener"
    if port in (80, 8000, 8080, 8081, 8443):
        return "http_staging"
    if port in (1080, 1081, 11601):
        return "tunnel_proxy"
    if port in (445, 389, 1389):
        return "smb_ldap_exfil"

    if any(tok in proc for tok in ("python", "node")):
        return "http_staging"
    if "ssh" in proc:
        return "tunnel_proxy"
    return "other"


def split_host_port(addr: str) -> tuple[str, int]:
    addr = addr.strip()
    if addr.startswith("["):
        m = re.match(r"^\[([^\]]+)\]:(\d+|\*)$", addr)
        if m:
            return m.group(1), int(m.group(2)) if m.group(2).isdigit() else 0
    if ":" in addr:
        host, port_str = addr.rsplit(":", 1)
        host = host.split("%", 1)[0]
        return host, int(port_str) if port_str.isdigit() else 0
    return addr, 0


def parse_ss_process(text: str) -> tuple[int | None, str]:
    m = re.search(r'users:\(\("([^"]+)",pid=(\d+)', text)
    if m:
        return int(m.group(2)), m.group(1)
    m2 = re.search(r'"([^"]+)"', text)
    if m2:
        return None, m2.group(1)
    return None, ""


def collect_interfaces() -> list[dict[str, Any]]:
    interfaces: list[dict[str, Any]] = []
    rc, out, _ = run_cmd(["ip", "-j", "addr"])
    if rc == 0 and out.strip():
        try:
            data = json.loads(out)
            for item in data:
                ifname = item.get("ifname", "")
                if ifname == "lo":
                    continue
                addrs: list[str] = []
                for info in item.get("addr_info", []):
                    if info.get("family") == "inet" and info.get("local"):
                        prefix = info.get("prefixlen", "")
                        addrs.append(f"{info['local']}/{prefix}" if prefix != "" else info["local"])
                kind = "other"
                if ifname.startswith(("tun", "wg", "utun")):
                    kind = "vpn"
                elif "ligolo" in ifname or ifname.startswith("tap"):
                    kind = "pivot"
                elif ifname.startswith(("eth", "ens", "enp", "wlan")):
                    kind = "lan"
                interfaces.append(
                    {
                        "name": ifname,
                        "state": item.get("operstate", "UNKNOWN"),
                        "ipv4": addrs,
                        "kind": kind,
                    }
                )
            return interfaces
        except json.JSONDecodeError:
            pass
    return interfaces


def collect_routes() -> list[dict[str, Any]]:
    routes: list[dict[str, Any]] = []
    rc, out, _ = run_cmd(["ip", "-j", "route"])
    if rc == 0 and out.strip():
        try:
            data = json.loads(out)
            for item in data:
                dst = item.get("dst", "")
                dev = item.get("dev", "")
                gw = item.get("gateway", "")
                if dst:
                    routes.append({"dst": dst, "dev": dev, "gateway": gw})
        except json.JSONDecodeError:
            pass
    return routes


def collect_listeners() -> list[dict[str, Any]]:
    rc, out, _ = run_cmd(["ss", "-tulnpH"])
    if rc != 0:
        rc, out, _ = run_cmd(["ss", "-tulnH"])
    if rc != 0:
        return []
    listeners: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int]] = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        proto = parts[0].lower()
        state = parts[1].upper()
        if proto.startswith("tcp") and state != "LISTEN":
            continue
        local_addr = parts[4]
        bind_ip, port = split_host_port(local_addr)
        if port == 0:
            continue
        key = (proto, bind_ip, port)
        if key in seen:
            continue
        seen.add(key)
        tail = " ".join(parts[6:]) if len(parts) > 6 else ""
        pid, proc_name = parse_ss_process(tail)
        cmdline = read_proc_cmdline(pid)
        role = classify_process(proc_name, port, cmdline)
        listeners.append(
            {
                "proto": proto,
                "bind_ip": bind_ip,
                "port": port,
                "pid": pid,
                "process": proc_name or "unknown",
                "role": role,
                "state": "LISTENING",
            }
        )
    listeners.sort(key=lambda x: (x["port"], x["proto"]))
    return listeners


def collect_established() -> list[dict[str, Any]]:
    rc, out, _ = run_cmd(["ss", "-tnpH", "state", "established"])
    if rc != 0:
        rc, out, _ = run_cmd(["ss", "-tnH", "state", "established"])
    if rc != 0:
        return []
    conns: list[dict[str, Any]] = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        local_ip, local_port = split_host_port(parts[2])
        remote_ip, remote_port = split_host_port(parts[3])
        if remote_ip in ("127.0.0.1", "::1", ""):
            continue
        tail = " ".join(parts[4:]) if len(parts) > 4 else ""
        pid, proc_name = parse_ss_process(tail)
        cmdline = read_proc_cmdline(pid)
        role = classify_process(proc_name, local_port, cmdline)
        conns.append(
            {
                "local_ip": local_ip,
                "local_port": local_port,
                "remote_ip": remote_ip,
                "remote_port": remote_port,
                "pid": pid,
                "process": proc_name or "unknown",
                "role": role,
                "state": "ESTABLISHED",
            }
        )
    return conns


class AgentLogTailer:
    """Binary-safe, throttled log tailer for OpenCode, Mistral Vibe, and generic markdown."""

    def __init__(
        self,
        events_file: Path,
        shared_root: Path,
        agent_mode: str,
        opencode_dir: str | None,
        vibe_dir: str | None,
        discovery_interval_s: float = 20.0,
    ) -> None:
        self.events_file = events_file
        self.shared_root = shared_root
        self.agent_mode = agent_mode
        self.opencode_dir = Path(os.path.expanduser(opencode_dir)) if opencode_dir else None
        self.vibe_dir = Path(os.path.expanduser(vibe_dir)) if vibe_dir else None
        self.discovery_interval_s = discovery_interval_s

        self.file_offsets: dict[str, int] = {}
        self.partial_buffers: dict[str, bytes] = {}
        self.discovered_files: dict[str, list[Path]] = {}
        self.last_discovery: dict[str, float] = {}
        self.initialized_dirs: set[str] = set()
        self.md_mtimes: dict[str, float] = {}

    def _emit(
        self,
        agent: str,
        event_type: str,
        summary: str,
        tool: str = "",
        model: str = "",
        session_id: str = "",
        target_hint: str = "",
        status: str = "info",
    ) -> None:
        append_jsonl(
            self.events_file,
            {
                "ts": utc_now_iso(),
                "agent": agent,
                "model": model,
                "session_id": session_id,
                "type": event_type,
                "tool": tool,
                "summary": summary[:400],
                "target_hint": target_hint,
                "status": status,
            },
        )

    def _refresh_candidates(self, directory: Path, dir_key: str) -> list[Path]:
        now_m = time.monotonic()
        if dir_key not in self.last_discovery or (now_m - self.last_discovery[dir_key]) >= self.discovery_interval_s:
            found: list[Path] = []
            try:
                for p in directory.rglob("*"):
                    if p.is_file() and p.suffix.lower() in (".jsonl", ".log"):
                        found.append(p)
                found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            except OSError:
                found = []
            self.discovered_files[dir_key] = found[:5]
            self.last_discovery[dir_key] = now_m
        return self.discovered_files.get(dir_key, [])

    def _tail_jsonl_dir(self, directory: Path, agent_label: str) -> None:
        if not directory or not directory.exists():
            return
        dir_key = str(directory)
        is_initial_scan = dir_key not in self.initialized_dirs
        candidates = self._refresh_candidates(directory, dir_key)

        for fpath in candidates:
            key = str(fpath)
            try:
                size = fpath.stat().st_size
            except OSError:
                continue

            if key not in self.file_offsets:
                if is_initial_scan:
                    # Existing historical log at collector startup: start cleanly at EOF
                    self.file_offsets[key] = size
                    self.partial_buffers[key] = b""
                    continue
                # Brand-new session file created after startup: read from byte 0
                self.file_offsets[key] = 0
                self.partial_buffers[key] = b""

            if size < self.file_offsets[key]:
                # File rotated/truncated
                self.file_offsets[key] = 0
                self.partial_buffers[key] = b""
            if size == self.file_offsets[key]:
                continue

            try:
                with open(fpath, "rb") as fh:
                    fh.seek(self.file_offsets[key])
                    raw_chunk = fh.read()
                    self.file_offsets[key] = fh.tell()
            except OSError:
                continue

            if not raw_chunk:
                continue

            buf = self.partial_buffers.get(key, b"") + raw_chunk
            lines = buf.split(b"\n")
            # Keep trailing incomplete line (without newline) buffered until next poll
            self.partial_buffers[key] = lines.pop() if buf and not buf.endswith(b"\n") else b""

            for raw_line in lines:
                text_line = raw_line.decode("utf-8", errors="replace").strip()
                if text_line:
                    self._parse_agent_line(agent_label, fpath.stem, text_line)

        self.initialized_dirs.add(dir_key)

    def _parse_agent_line(self, agent_label: str, session_id: str, line: str) -> None:
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                tool = str(obj.get("tool") or obj.get("tool_name") or obj.get("name") or "")
                model = str(obj.get("model") or "")
                ev_type = str(obj.get("type") or obj.get("role") or "event")
                status = str(obj.get("status") or ("running" if tool else "info")).lower()
                raw_summary = (
                    obj.get("summary")
                    or obj.get("command")
                    or (obj.get("args", {}).get("command") if isinstance(obj.get("args"), dict) else None)
                    or (obj.get("arguments", {}).get("command") if isinstance(obj.get("arguments"), dict) else None)
                    or obj.get("content")
                    or obj.get("message")
                    or ""
                )
                if isinstance(raw_summary, (dict, list)):
                    raw_summary = json.dumps(raw_summary, ensure_ascii=True)
                summary = str(raw_summary).strip()
                if not summary and not tool:
                    return
                target_hint = ""
                m_tgt = re.search(r"(target-[a-zA-Z0-9_-]+)", summary)
                if m_tgt:
                    target_hint = m_tgt.group(1)
                self._emit(
                    agent=agent_label,
                    event_type="tool_call" if tool else ev_type,
                    summary=summary or f"{tool} invoked",
                    tool=tool,
                    model=model,
                    session_id=str(obj.get("session_id") or session_id),
                    target_hint=target_hint,
                    status=status,
                )
                return
        except json.JSONDecodeError:
            pass
        if any(kw in line.lower() for kw in ("tool", "exec", "bash", "cmd", "curl", "nmap", "error", "failed")):
            self._emit(
                agent=agent_label,
                event_type="log",
                summary=line,
                session_id=session_id,
                status="failed" if "error" in line.lower() or "fail" in line.lower() else "info",
            )

    def _poll_generic_markdown(self) -> None:
        for pattern in ("activity-log-*.md", "working-report-*.md"):
            for fpath in self.shared_root.glob(pattern):
                key = str(fpath)
                try:
                    mtime = fpath.stat().st_mtime
                except OSError:
                    continue
                if key not in self.md_mtimes:
                    self.md_mtimes[key] = mtime
                    continue
                if mtime != self.md_mtimes[key]:
                    self.md_mtimes[key] = mtime
                    target_hint = fpath.stem.replace("activity-log-", "").replace("working-report-", "")
                    self._emit(
                        agent="generic",
                        event_type="workspace_write",
                        tool="markdown",
                        summary=f"Updated {fpath.name}",
                        target_hint=target_hint,
                        status="success",
                    )

    def poll(self) -> None:
        if self.agent_mode in ("auto", "opencode") and self.opencode_dir:
            self._tail_jsonl_dir(self.opencode_dir, "opencode")
        if self.agent_mode in ("auto", "mistral-vibe") and self.vibe_dir:
            self._tail_jsonl_dir(self.vibe_dir, "mistral-vibe")
        self._poll_generic_markdown()


def sanitize_tmux_text(message: str) -> str:
    """Collapse newlines/tabs to single spaces so TUI input isn't prematurely submitted."""
    return re.sub(r"[\r\n\t]+", " ", message).strip()


class NudgeBridge:
    """Polls .dashboard/inbox/nudges.jsonl and dispatches text nudges or guarded interrupts via tmux."""

    def __init__(self, shared_root: Path, telemetry_dir: Path, tmux_target: str) -> None:
        self.inbox_jsonl = shared_root / ".dashboard" / "inbox" / "nudges.jsonl"
        self.acks_jsonl = telemetry_dir / "nudge-acks.jsonl"
        self.tmux_target = tmux_target
        self.processed_ids: set[str] = set()
        self._load_existing_acks()

    def _load_existing_acks(self) -> None:
        if not self.acks_jsonl.exists():
            return
        for line in self.acks_jsonl.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                if rec.get("id"):
                    self.processed_ids.add(str(rec["id"]))
            except json.JSONDecodeError:
                continue

    def _ack(self, nudge_id: str, nudge_type: str, status: str, detail: str) -> None:
        self.processed_ids.add(nudge_id)
        append_jsonl(
            self.acks_jsonl,
            {
                "id": nudge_id,
                "ts": utc_now_iso(),
                "type": nudge_type,
                "status": status,
                "tmux_target": self.tmux_target or None,
                "detail": detail,
            },
        )

    def _send_text_to_tmux(self, message: str) -> tuple[bool, str]:
        safe_msg = sanitize_tmux_text(message)
        if not safe_msg:
            return False, "empty message after sanitization"
        # Use `--` so messages starting with `-` are never parsed as tmux flags
        rc1, _, err1 = run_cmd(["tmux", "send-keys", "-t", self.tmux_target, "-l", "--", safe_msg])
        if rc1 != 0:
            return False, f"tmux send-keys -l failed: {err1.strip()}"
        rc2, _, err2 = run_cmd(["tmux", "send-keys", "-t", self.tmux_target, "Enter"])
        if rc2 != 0:
            return False, f"tmux send-keys Enter failed: {err2.strip()}"
        return True, f"delivered text nudge to {self.tmux_target}"

    def poll(self) -> None:
        if not self.inbox_jsonl.exists():
            return
        for raw_line in self.inbox_jsonl.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except json.JSONDecodeError:
                continue
            nudge_id = str(req.get("id") or "")
            if not nudge_id or nudge_id in self.processed_ids:
                continue

            nudge_type = str(req.get("type") or "text_nudge")
            requested_target = str(req.get("tmux_target") or "").strip()

            # Strict target allowlist check
            if requested_target and self.tmux_target and requested_target != self.tmux_target:
                self._ack(
                    nudge_id,
                    nudge_type,
                    "rejected",
                    f"target '{requested_target}' does not match startup allowlist '{self.tmux_target}'",
                )
                continue

            if not self.tmux_target:
                if nudge_type == "text_nudge":
                    self._ack(nudge_id, nudge_type, "inbox_only", "written to operator-nudge.md (tmux_target unset)")
                else:
                    self._ack(nudge_id, nudge_type, "failed", "interrupt requires tmux_target configured at startup")
                continue

            pane_ok, pane_msg = check_tmux_pane(self.tmux_target)
            if not pane_ok:
                self._ack(nudge_id, nudge_type, "failed", f"tmux pane unavailable: {pane_msg}")
                continue

            if nudge_type == "text_nudge":
                msg = str(req.get("message") or "").strip()
                if not msg:
                    self._ack(nudge_id, nudge_type, "rejected", "empty message")
                    continue
                ok, detail = self._send_text_to_tmux(msg)
                self._ack(nudge_id, nudge_type, "delivered" if ok else "failed", detail)
            elif nudge_type == "interrupt":
                mode = str(req.get("mode") or "soft_escape")
                key_name = "Escape" if mode == "soft_escape" else "C-c"
                rc, _, err = run_cmd(["tmux", "send-keys", "-t", self.tmux_target, key_name])
                if rc != 0:
                    self._ack(nudge_id, nudge_type, "failed", f"tmux {key_name} failed: {err.strip()}")
                    continue
                followup = str(req.get("followup_nudge") or "").strip()
                if followup:
                    time.sleep(0.5)
                    ok2, detail2 = self._send_text_to_tmux(followup)
                    if not ok2:
                        self._ack(nudge_id, nudge_type, "failed", f"sent {key_name} but followup failed: {detail2}")
                        continue
                    self._ack(nudge_id, nudge_type, "delivered", f"sent {key_name} + followup to {self.tmux_target}")
                else:
                    self._ack(nudge_id, nudge_type, "delivered", f"sent {key_name} to {self.tmux_target}")
            else:
                self._ack(nudge_id, nudge_type, "rejected", f"unsupported nudge type: {nudge_type}")


def main() -> int:
    parser = argparse.ArgumentParser(description="OSAI Dashboard Kali Telemetry Collector & Nudge Bridge")
    parser.add_argument("--targets", required=True, help="Path to targets.txt in the VMware shared folder")
    parser.add_argument(
        "--agent",
        choices=["auto", "opencode", "mistral-vibe", "generic"],
        default="auto",
        help="Active CLI agent adapter",
    )
    parser.add_argument("--interval", type=float, default=3.0, help="Network telemetry poll interval (seconds)")
    parser.add_argument("--nudge-interval", type=float, default=1.5, help="Nudge inbox poll interval (seconds)")
    parser.add_argument("--tmux-target", default="", help="Override tmux_target pane (strictly allowlisted)")
    parser.add_argument("--check-preflight", action="store_true", help="Run pre-flight check once and exit")
    parser.add_argument("--once", action="store_true", help="Run one telemetry + nudge poll cycle and exit")
    args = parser.parse_args()

    targets_file = Path(args.targets).resolve()
    paths_cfg = parse_paths_from_targets(targets_file)
    shared_root = Path(paths_cfg.get("shared_root", str(targets_file.parent)))
    telemetry_dir = Path(paths_cfg.get("telemetry_dir", str(shared_root / ".dashboard" / "telemetry")))
    tmux_target = (args.tmux_target or paths_cfg.get("tmux_target") or "").strip()

    preflight = run_preflight(targets_file, shared_root, paths_cfg, args.agent, tmux_target)
    if args.check_preflight:
        print(json.dumps(preflight, indent=2))
        return 0 if preflight["passed"] else 1

    stop_requested = False

    def _handle_stop(_signum: int, _frame: Any) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)

    start_mono = time.monotonic()
    hostname = socket.gethostname()
    tailer = AgentLogTailer(
        events_file=telemetry_dir / "agent-events.jsonl",
        shared_root=shared_root,
        agent_mode=args.agent,
        opencode_dir=paths_cfg.get("opencode_logs"),
        vibe_dir=paths_cfg.get("vibe_logs"),
    )
    bridge = NudgeBridge(shared_root=shared_root, telemetry_dir=telemetry_dir, tmux_target=tmux_target)

    last_net_poll = 0.0
    print(
        f"[kali-collector] started pid={os.getpid()} shared_root={shared_root} "
        f"agent={args.agent} tmux_target={tmux_target or 'none'} preflight={'OK' if preflight['passed'] else 'FAIL'}",
        flush=True,
    )

    while not stop_requested:
        now_mono = time.monotonic()
        if now_mono - last_net_poll >= args.interval or last_net_poll == 0.0:
            tmux_ok, _ = check_tmux_pane(tmux_target) if tmux_target else (False, "")
            snapshot = {
                "ts": utc_now_iso(),
                "hostname": hostname,
                "collector_pid": os.getpid(),
                "uptime_s": int(now_mono - start_mono),
                "agent_mode": args.agent,
                "tmux_target": tmux_target or None,
                "tmux_ready": tmux_ok,
                "interfaces": collect_interfaces(),
                "routes": collect_routes(),
                "listeners": collect_listeners(),
                "established": collect_established(),
            }
            try:
                atomic_write_json(telemetry_dir / "kali-net.json", snapshot)
            except Exception as exc:  # noqa: BLE001
                print(f"[kali-collector] failed to write kali-net.json: {exc}", file=sys.stderr, flush=True)
            last_net_poll = now_mono

        try:
            tailer.poll()
        except Exception as exc:  # noqa: BLE001
            print(f"[kali-collector] tailer error: {exc}", file=sys.stderr, flush=True)

        try:
            bridge.poll()
        except Exception as exc:  # noqa: BLE001
            print(f"[kali-collector] nudge bridge error: {exc}", file=sys.stderr, flush=True)

        if args.once:
            break
        time.sleep(max(0.25, min(args.nudge_interval, args.interval)))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
