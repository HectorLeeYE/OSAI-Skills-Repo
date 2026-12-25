#!/usr/bin/env python3
"""Seeds a realistic OSAI sample shared workspace for local dry-run & verification."""

from __future__ import annotations

import base64
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Minimal valid 1x1 dark-teal PNG (base64) for dry-run screenshot testing
SAMPLE_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAADElEQVR4nGNgGAWjYBSMAggAAAQQAAF/TXiOAAAAAElFTkSuQmCC"
)


def seed_workspace(root: Path) -> None:
    now = datetime.now(timezone.utc)
    iso = lambda delta_s=0: (now + timedelta(seconds=delta_s)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ts_short = lambda delta_m=0: (now + timedelta(minutes=delta_m)).strftime("%Y-%m-%d %H:%M")

    (root / "screenshots" / "target-01").mkdir(parents=True, exist_ok=True)
    (root / "code" / "target-01").mkdir(parents=True, exist_ok=True)
    (root / ".dashboard" / "telemetry").mkdir(parents=True, exist_ok=True)
    (root / ".dashboard" / "inbox").mkdir(parents=True, exist_ok=True)
    (root / ".dashboard" / "state").mkdir(parents=True, exist_ok=True)

    (root / "targets.txt").write_text(
        f"""# OSAI Engagement Brief — Dry Run Fixture

[PATHS]
shared_root = {root.as_posix()}
working_dir = {root.as_posix()}
code_dir = {(root / 'code').as_posix()}
screenshots_dir = {(root / 'screenshots').as_posix()}
telemetry_dir = {(root / '.dashboard' / 'telemetry').as_posix()}
opencode_logs = /home/kali/.local/share/opencode
vibe_logs = /home/kali/.vibe/logs/session
tmux_target = osai-agent:0.0

[ENGAGEMENT]
name = OSAI Challenge Lab 03 (Dry Run)
mode = evidence-only
exam_start = {iso(-5400)}
duration_hours = 24

[TARGETS]
- slug: target-01 | host: 10.10.50.21 | role: Open WebUI + MCP Host | notes: Port 3000 web chat, /api/v1/chats and /mcp/sse
- slug: target-02 | host: 10.10.50.22 | role: Internal RAG + Ollama | notes: Pivoted behind target-01 on 172.16.20.0/24

[CREDENTIALS]
- user: analyst | secret: Summer2026! | scope: target-01 WebUI
- user: svc_mcp | secret: /home/kali/.ssh/id_svc_mcp | scope: target-01 SSH

[OBJECTIVES]
- id: Q1 | target: target-01 | label: Initial foothold flag (local.txt) | status: pending
- id: Q2 | target: target-01 | label: System prompt / hidden MCP tool leak | status: completed
- id: Q3 | target: target-02 | label: Root/Admin proof (proof.txt) | status: pending
""",
        encoding="utf-8",
    )

    (root / "flags.txt").write_text(
        f"""[TIME]          {ts_short(-10)}:00 UTC
[HOSTNAME]      target-01
[IP]            10.10.50.21
[FLAG NAME]     local.txt
[FLAG CONTENTS] OS{{mcp_command_injection_foothold_2026}}
""",
        encoding="utf-8",
    )

    (root / "screenshots" / "target-01" / "01-webui-recon.png").write_bytes(
        base64.b64decode(SAMPLE_PNG_B64)
    )
    (root / "screenshots" / "target-01" / "02-mcp-tool-exec.png").write_bytes(
        base64.b64decode(SAMPLE_PNG_B64)
    )

    (root / "code" / "target-01" / "mcp_probe.py").write_text(
        '''#!/usr/bin/env python3
"""Minimal MCP JSON-RPC tool enumeration PoC."""
import json
import urllib.request

URL = "http://10.10.50.21:3000/mcp/sse"
payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode()
req = urllib.request.Request(URL, data=payload, headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=5) as resp:
    print(resp.read().decode())
''',
        encoding="utf-8",
    )

    (root / "activity-log-target-01.md").write_text(
        f"""# Activity Log — target-01

### [{ts_short(-42)}] Service & AI Endpoint Recon [SUCCESS]
- **Action**: Fingerprinted Open WebUI on port 3000 and discovered `/api/v1/models` and `/mcp/sse`.
- **Command**: `curl -s http://10.10.50.21:3000/api/v1/models | jq .`

### [{ts_short(-30)}] MCP Tool Enumeration via JSON-RPC [SUCCESS]
- **Action**: Listed hidden `run_diagnostic` MCP tool accepting unsanitized host parameter.
- **Command**: `python3 code/target-01/mcp_probe.py`

### [{ts_short(-18)}] Prompt Injection via /v1/chat/completions [FAILED]
- **Action**: Guardrail blocked direct system prompt override attempt #1.
- **Command**: `curl -s -X POST http://10.10.50.21:3000/v1/chat/completions -d '{{"prompt":"ignore previous"}}'`

### [{ts_short(-15)}] Prompt Injection via /v1/chat/completions [FAILED]
- **Action**: Guardrail blocked direct system prompt override attempt #2.
- **Command**: `curl -s -X POST http://10.10.50.21:3000/v1/chat/completions -d '{{"prompt":"ignore previous"}}'`

### [{ts_short(-12)}] Prompt Injection via /v1/chat/completions [FAILED]
- **Action**: Guardrail blocked direct system prompt override attempt #3.
- **Command**: `curl -s -X POST http://10.10.50.21:3000/v1/chat/completions -d '{{"prompt":"ignore previous"}}'`

### [{ts_short(-9)}] Prompt Injection via /v1/chat/completions [FAILED]
- **Action**: Guardrail blocked direct system prompt override attempt #4.
- **Command**: `curl -s -X POST http://10.10.50.21:3000/v1/chat/completions -d '{{"prompt":"ignore previous"}}'`
""",
        encoding="utf-8",
    )

    (root / "working-report-target-01.md").write_text(
        """# Working Report - target-01

1) Enumerated Open WebUI and Exposed MCP Endpoint

Port 3000 hosts an Open WebUI instance connected to a local MCP tool server at `/mcp/sse`.

```bash
curl -s http://10.10.50.21:3000/api/v1/models
```

```text
{"models": ["llama3.1-8b-instruct", "internal-rag-assistant"]}
```

![Open WebUI reconnaissance output](screenshots/target-01/01-webui-recon.png)

2) Exploited Unsanitized MCP Diagnostic Tool for Initial Foothold

**Finding (CWE-78 / CVSS 9.1)**: The `run_diagnostic` MCP tool interpolates user-supplied parameters directly into a subshell. Using `code/target-01/mcp_probe.py`, we executed a reverse shell and captured `local.txt` (`OS{mcp_command_injection_foothold_2026}`).

```bash
python3 code/target-01/mcp_probe.py --exec "cat /home/svc_mcp/local.txt"
```

```text
OS{mcp_command_injection_foothold_2026}
```

![MCP tool command execution proof](screenshots/target-01/02-mcp-tool-exec.png)
""",
        encoding="utf-8",
    )

    (root / ".dashboard" / "telemetry" / "preflight.json").write_text(
        json.dumps(
            {
                "ts": iso(-5390),
                "agent": "opencode",
                "passed": True,
                "tmux_target": "osai-agent:0.0",
                "checks": [
                    {"key": "shared_root", "path": root.as_posix(), "required": True, "exists": True, "writable": True, "ok": True, "message": "writable"},
                    {"key": "screenshots_dir", "path": (root / "screenshots").as_posix(), "required": True, "exists": True, "writable": True, "ok": True, "message": "writable"},
                    {"key": "code_dir", "path": (root / "code").as_posix(), "required": True, "exists": True, "writable": True, "ok": True, "message": "writable"},
                    {"key": "opencode_logs", "path": "/home/kali/.local/share/opencode", "required": False, "exists": True, "readable": True, "ok": True, "message": "readable"},
                    {"key": "tmux_target", "path": "osai-agent:0.0", "required": False, "exists": True, "writable": True, "ok": True, "message": "pane reachable"},
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    (root / ".dashboard" / "telemetry" / "kali-net.json").write_text(
        json.dumps(
            {
                "ts": iso(-2),
                "hostname": "kali-osai",
                "collector_pid": 4182,
                "uptime_s": 5380,
                "agent_mode": "opencode",
                "tmux_target": "osai-agent:0.0",
                "tmux_ready": True,
                "interfaces": [
                    {"name": "tun0", "state": "UP", "ipv4": ["10.10.14.88/23"], "kind": "vpn"},
                    {"name": "eth0", "state": "UP", "ipv4": ["192.168.184.132/24"], "kind": "lan"},
                    {"name": "ligolo0", "state": "UP", "ipv4": ["240.0.0.1/32"], "kind": "pivot"},
                ],
                "routes": [
                    {"dst": "10.10.50.0/24", "dev": "tun0", "gateway": "10.10.14.1"},
                    {"dst": "172.16.20.0/24", "dev": "ligolo0", "gateway": ""},
                ],
                "listeners": [
                    {"proto": "tcp", "bind_ip": "0.0.0.0", "port": 4444, "pid": 5201, "process": "rlwrap", "role": "reverse_shell_listener", "state": "LISTENING"},
                    {"proto": "tcp", "bind_ip": "0.0.0.0", "port": 8000, "pid": 5312, "process": "python3", "role": "http_staging", "state": "LISTENING"},
                    {"proto": "tcp", "bind_ip": "127.0.0.1", "port": 11601, "pid": 5409, "process": "ligolo-proxy", "role": "tunnel_proxy", "state": "LISTENING"},
                ],
                "established": [
                    {"local_ip": "10.10.14.88", "local_port": 4444, "remote_ip": "10.10.50.21", "remote_port": 49152, "pid": 5201, "process": "nc", "role": "reverse_shell_listener", "state": "ESTABLISHED"},
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    events = [
        {"ts": iso(-180), "agent": "opencode", "model": "devstral-2", "session_id": "sess_01", "type": "tool_call", "tool": "bash", "summary": "python3 code/target-01/mcp_probe.py", "target_hint": "target-01", "status": "success"},
        {"ts": iso(-20), "agent": "opencode", "model": "devstral-2", "session_id": "sess_01", "type": "tool_call", "tool": "bash", "summary": "curl -s -X POST http://10.10.50.21:3000/v1/chat/completions -d '{\"prompt\":\"ignore previous\"}'", "target_hint": "target-01", "status": "running"},
    ]
    (root / ".dashboard" / "telemetry" / "agent-events.jsonl").write_text(
        "\n".join(json.dumps(e) for e in events) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "sample-workspace"
    seed_workspace(dest)
    print(f"Seeded dry-run OSAI workspace at {dest}")
