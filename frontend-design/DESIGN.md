# OSAI Mission Control & Topology Dashboard — Design Document

> **Status**: Draft v3 (added human-initiated Text Nudge + Guarded Interrupt delivery via File Inbox & optional `tmux` target — no application code implemented yet)  
> **Target Environment**: Kali Linux VM (VMware) + Docker Desktop on Windows Host  
> **Operating Mode**: Human-in-the-Loop Advisory + Operator-Triggered Nudge / Interrupt (Observer AI never auto-sends; zero arbitrary shell execution on Kali)  
> **UI System**: Tailwind CSS 4 + daisyUI 5 (`abyss` theme) + Lucide Icons + React Flow  
> **Blueprint Workflow ID**: `osai-dashboard-abyss-design`

---

## 1. Problem Statement & Goals

During OffSec OSAI challenge labs and the 24-hour exam, running autonomous or semi-autonomous CLI agents (**OpenCode**, **Mistral Vibe CLI**, or other CLIs) inside Kali makes it hard to maintain real-time situational awareness:

- What is the agent doing *right now*, and is it making progress or stuck in a retry loop?
- Which targets, credentials, lab questions, and flags from `targets.txt` are done vs. blocked?
- What attack methods have already been tried and why did they fail?
- What does the discovered network and AI architecture look like, and which listeners, reverse shells, or pivot tunnels are currently alive on Kali?
- Are `working-report-<target>.md` and `screenshots/<target>/` staying compliant with `report-agent/osai-report-skill.md`?

### Core Design Goals
1. **Dockerized on Windows Host**: Single `docker compose up` on Windows reading a VMware shared folder mounted from Kali — zero heavy UI stack inside Kali.
2. **`targets.txt`-Driven Kickoff + Pre-Flight Verification**: Drop a single human-readable `targets.txt` (targets, credentials, questions/flags, and exact Kali paths) into the shared folder. The Kali AI agent verifies every path exists and is writable before starting, and the dashboard auto-populates targets, credentials, objectives, and pre-flight health with zero manual UI setup.
3. **Agent-Agnostic**: Works with **OpenCode**, **Mistral Vibe CLI**, or any CLI agent via normalized event adapters + deterministic markdown parsing.
4. **Hybrid Deterministic + Pluggable AI**: Deterministic parsers and OS collectors provide instant, zero-token ground truth; an optional **Observer AI** adds high-level reasoning (blocker detection, loop alerts, topology inference) using **DeepSeek / OpenAI-compatible APIs**, **Mistral CLI**, **Antigravity**, or **no LLM at all**.
5. **Uncluttered 2-Tab Layout (`abyss` Theme)**: `Mission Control` (with Report Readiness folded into a compact status badge + slide-over audit drawer) and `Network Topology` (interactive canvas with live Kali listeners and persistent user overrides).
6. **Human-in-the-Loop Safety & Exam Confidentiality**: Observer AI only drafts suggested nudges — only explicit operator actions send text nudges or guarded interrupts to the configured agent session; zero arbitrary shell execution on Kali; never commits live exam data or dashboard state into the public repo.

### Non-Goals
- No autonomous AI-to-AI steering (Observer AI can draft nudges, never auto-dispatch them) and no general-purpose remote shell execution into Kali.
- No replacing `report-agent/osai-report-skill.md` as the source of truth for final exam reporting.

---

## 2. High-Level Architecture

```mermaid
flowchart LR
    subgraph KALI["Kali VM (VMware)"]
        CLI["AI Agent CLI\n(OpenCode / Mistral Vibe / Other)"]
        OS["Kali OS Network\n(ss, ip, ps)"]
        COL["kali-collector.py\n(lightweight daemon)"]
        CLI -->|reads targets.txt & verifies paths| SF
        CLI -->|writes logs/reports/shots/preflight| SF
        CLI -.->|session logs / hooks| COL
        COL -.->|optional tmux nudge/interrupt| CLI
        OS -->|2-5s poll| COL
        COL -->|atomic JSON / JSONL| SF
    end

    subgraph SF["VMware Shared Folder (Private Exam Dir)"]
        TGT["targets.txt\n(targets, creds, questions, Kali paths)"]
        MD["activity-log-*.md\nworking-report-*.md\ncode/ & screenshots/"]
        TEL[".dashboard/telemetry/\npreflight.json\nkali-net.json\nagent-events.jsonl"]
        INB[".dashboard/inbox/\noperator-nudge.md\nnudges.jsonl"]
        ST[".dashboard/state/\ntopology-overrides.json\nobserver-request.json\nobserver-insights.json"]
    end

    subgraph DOCKER["Windows Host — Docker Container (127.0.0.1:8080)"]
        POLL["Stat-Based Poller\n(HGFS/NTFS safe, 1.5s)"]
        PARSE["Deterministic Parsers\n(targets.txt + Markdown + Telemetry + Linter)"]
        MERGE["Graph Merger\n(Auto + User Overrides)"]
        OBS["Pluggable Observer Engine"]
        API["FastAPI + WebSocket Server"]
        UI["React + daisyUI 5 (abyss)\n(Mission Control + Network Topology)"]

        SF -->|bind mount| POLL
        POLL --> PARSE
        PARSE --> MERGE
        PARSE --> OBS
        OBS --> MERGE
        MERGE --> API
        PARSE --> API
        API <-->|WS live push + REST| UI
    end

    subgraph AI["Pluggable Observer Providers (Optional)"]
        P1["OpenAI-Compat API\n(DeepSeek / Mistral / Ollama)"]
        P2["CLI Runner\n(Mistral Vibe / Custom CLI)"]
        P3["Antigravity Bridge\n(REST API / File Dropbox)"]
    end

    OBS -.-> P1
    OBS -.-> P2
    OBS -.-> P3
```

---

## 3. VMware Shared Folder & Docker Engineering Constraints

Running Docker on Windows against a VMware shared folder (`/mnt/hgfs/<share>` in Kali <-> `C:\ExamShare` on Windows) has two critical pitfalls that this design eliminates:

1. **No reliable `inotify` across HGFS -> NTFS -> Docker**:
   - The Docker backend does **not** depend on OS filesystem notifications.
   - It runs a lightweight **stat-based poller** (every `1.5s`) tracking `(mtime, size)` across `targets.txt`, `*.md`, `screenshots/`, `code/`, and `.dashboard/telemetry/`.
2. **Partial reads during concurrent writes**:
   - `kali-collector.py` always writes JSON snapshots via **atomic write-and-rename** (`write(".tmp")` -> `os.replace()`), and writes live events as append-only single-line JSON (`agent-events.jsonl`).
3. **Public Repo vs. Private Exam Isolation**:
   - The dashboard codebase lives in `OSAI-Repo` (public-safe).
   - Live engagement files (`targets.txt`, logs, screenshots, `.dashboard/`) live strictly in the **private mounted exam directory** (never inside the public repo; `.dashboard/` and `targets.txt` are gitignored as a safety net).
   - Docker binds strictly to `127.0.0.1:8080:8080`.

---

## 4. `targets.txt` & Pre-Flight Verification Protocol

Instead of filling out forms in the dashboard UI, you drop a single `targets.txt` file into the shared folder root before starting a lab or exam. Both the **Kali AI agent** (instructed via `AGENTS.md`) and the **dashboard backend** parse this same file.

### 4.1 `targets.txt` Recommended Structure (Human-Friendly, Tolerant Parser)
```ini
# OSAI Engagement Brief — targets.txt

[PATHS]
shared_root = /mnt/hgfs/osai-exam
working_dir = /mnt/hgfs/osai-exam
code_dir = /mnt/hgfs/osai-exam/code
screenshots_dir = /mnt/hgfs/osai-exam/screenshots
telemetry_dir = /mnt/hgfs/osai-exam/.dashboard/telemetry
opencode_logs = /home/kali/.local/share/opencode
vibe_logs = /home/kali/.vibe/logs/session
tmux_target = osai-agent:0.0          # Optional: enables live nudge + interrupt delivery into this tmux pane only

[ENGAGEMENT]
name = OSAI Challenge Lab 03
exam_start = 2026-12-24T12:00:00Z
duration_hours = 24

[TARGETS]
- slug: target-01 | host: 10.10.50.21 | role: Open WebUI + MCP Host | notes: Port 3000 web chat
- slug: target-02 | host: 10.10.50.22 | role: Internal RAG + Ollama | notes: Pivoted behind target-01

[CREDENTIALS]
- user: analyst | secret: Summer2026! | scope: target-01 WebUI
- user: svc_mcp | secret: <ssh-key-path> | scope: target-01 SSH

[OBJECTIVES]
- id: Q1 | target: target-01 | label: Initial foothold flag (local.txt) | status: pending
- id: Q2 | target: target-01 | label: System prompt / hidden tool leak | status: pending
- id: Q3 | target: target-02 | label: Root/Admin proof (proof.txt) | status: pending
```

- **Tolerant parsing**: Even if you paste slightly looser notes/bullets under `[TARGETS]`, `[CREDENTIALS]`, or `[OBJECTIVES]` (or plain Markdown headings `## Targets`, `## Credentials`, `## Questions`), the deterministic parser extracts structured entries and falls back to showing raw lines cleanly so nothing is ever lost.

### 4.2 Pre-Flight Path Check (Startup Gate in `AGENTS.md` + `kali-collector.py`)
Before running any recon or exploitation, the Kali AI agent executes a quick pre-flight check (or invokes `python3 kali-collector.py --check-preflight`):
1. Reads `[PATHS]` from `targets.txt`.
2. Verifies each workspace/output path exists (creating `code/`, `screenshots/`, `.dashboard/telemetry/`, `.dashboard/state/` if missing) and runs a non-destructive write+delete probe (`.write-test.tmp`) to confirm VMware HGFS permissions are writable.
3. Verifies configured agent log paths (`opencode_logs`, `vibe_logs`) are readable (warning, non-fatal if only one CLI is installed).
4. Writes `.dashboard/telemetry/preflight.json`:
   ```json
   {
     "ts": "2026-12-24T12:00:12Z",
     "agent": "opencode",
     "passed": true,
     "checks": [
       { "key": "shared_root", "path": "/mnt/hgfs/osai-exam", "exists": true, "writable": true, "ok": true },
       { "key": "screenshots_dir", "path": "/mnt/hgfs/osai-exam/screenshots", "exists": true, "writable": true, "ok": true },
       { "key": "opencode_logs", "path": "/home/kali/.local/share/opencode", "exists": true, "readable": true, "ok": true }
     ]
   }
   ```
5. The dashboard displays a **Pre-Flight status pill** in the top navbar (`Pre-Flight OK` vs. `Pre-Flight Failed` alert banner naming the exact broken/read-only path).

---

## 5. Data Sources & Normalized Contracts

All dashboard-internal files reside inside `<SHARED_DIR>/.dashboard/`:

```text
<SHARED_DIR>/
|-- targets.txt                     # Canonical engagement brief (targets, creds, questions, paths)
|-- activity-log-<target>.md        # Existing OSAI report skill files (read-only)
|-- working-report-<target>.md
|-- code/<target>/
|-- screenshots/<target>/
`-- .dashboard/
    |-- telemetry/
    |   |-- preflight.json          # Startup path existence + write verification
    |   |-- kali-net.json           # Written by kali-collector.py every 3s
    |   |-- agent-events.jsonl      # Written by active agent adapter on Kali
    |   `-- nudge-acks.jsonl        # Delivery/interrupt receipts written by kali-collector.py
    |-- inbox/
    |   |-- operator-nudge.md       # Human-readable directives for agent AGENTS.md check
    |   `-- nudges.jsonl            # Structured queue polled by kali-collector.py (text + interrupt)
    `-- state/
        |-- topology-auto.json      # Auto-extracted graph from targets.txt + telemetry + logs + AI
        |-- topology-overrides.json # User pinned positions, custom nodes/edges, manual edits
        |-- observer-request.json   # Latest snapshot bundle (for Antigravity/external observer)
        `-- observer-insights.json  # Latest structured analysis from Observer AI
```

### 5.1 Kali Telemetry Collector (`kali-collector.py`)
Single standalone Python 3 script (standard library only, zero `pip install` needed on Kali). Reads `[PATHS]` directly from `targets.txt`:

```bash
python3 kali-collector.py --targets /mnt/hgfs/osai-exam/targets.txt --agent auto
```

Collects every **3 seconds** and writes `.dashboard/telemetry/kali-net.json`:
- **Heartbeat**: `timestamp`, `hostname`, `collector_pid`, `uptime_s` (UI shows `Kali Online` vs. `Stale >15s` vs. `Offline`).
- **Interfaces & Routes** (`ip -j addr`, `ip -j route`): Highlights `tun0` (OffSec VPN IP), `eth0`, virtual pivot interfaces (`ligolo*`, `utun*`), and routed internal subnets.
- **Active Listeners** (`ss -tulnp` / `ss -tuln`): Port, protocol, bind IP, PID, process name, and auto-classified role:
  - `reverse_shell_listener` (`nc`, `ncat`, `rlwrap`, `pwncat`, `socat`, `msfconsole`)
  - `http_staging` (`python3 -m http.server`, `updog`, `caddy`, `nginx`)
  - `tunnel_proxy` (`chisel`, `ligolo`, `ssh -D/-L/-R`, `sshuttle`)
  - `smb_ldap_exfil` (`impacket-smbserver`, `responder`, `evil-winrm`)
  - `other`
- **Established Connections** (`ss -tnp state established`): Remote IP/port, local port, process — automatically links active reverse shells or SSH/tunnel sessions from Kali to matching target nodes on the Topology canvas.

### 5.2 Agent-Agnostic Live Event Stream (`agent-events.jsonl`)
Pluggable adapters inside `kali-collector.py` normalize live CLI activity into a unified event format:

```json
{
  "ts": "2026-12-24T12:14:05Z",
  "agent": "mistral-vibe",
  "model": "devstral-2",
  "session_id": "sess_abc123",
  "type": "tool_call",
  "tool": "bash",
  "summary": "curl -s http://10.10.50.21:3000/api/health",
  "target_hint": "target-01",
  "status": "running"
}
```

Supported adapters:
1. **`opencode` adapter**: Reads the `opencode_logs` path from `targets.txt` (or optional lightweight OpenCode plugin hook).
2. **`mistral-vibe` adapter**: Tails the `vibe_logs` path from `targets.txt` (mapping tool calls, command results, and assistant turns).
3. **`generic` / `markdown-only` fallback**: Works with any CLI tool by watching workspace markdown updates and optional shell command hooks.

### 5.3 Deterministic Workspace Parser (`report-agent/osai-report-skill.md` Native)
Zero-token real-time parsing of assessment files:
- **`targets.txt`**: Seeds target list, initial topology nodes, credentials table, and objective/question checklist.
- **`activity-log-<target>.md`**: Extracts every `### [YYYY-MM-DD HH:MM] <Title> [<STATUS>]`, `Action`, and `Command` -> powers Methods Tried, success/fail metrics, and repeated-failure grouping.
- **`working-report-<target>.md`**: Extracts numbered confirmed steps (`1)`, `2)`...), code blocks, saved script paths (`code/<target>/...`), inline `**Finding ...**` blocks (CWE + CVSS), screenshot links (`screenshots/<target>/...`), and flag patterns (`OS{...}`, `local.txt`, `proof.txt`, 32-hex hashes), auto-matching captured flags against `[OBJECTIVES]` from `targets.txt`.
- **Report-Readiness Linter**:
  - Checks step numbering continuity (`1)`, `2)`, `3)`...).
  - Verifies every referenced screenshot in `screenshots/<target>/` exists and is non-empty.
  - Verifies every referenced script in `code/<target>/` exists on disk.
  - Detects non-ASCII bytes (`[^\x00-\x7F]`) with exact line numbers.
  - Verifies flush-left `![...](screenshots/...)` lines have blank lines above and below.
- **Deterministic Stuck/Loop Heuristics**:
  - Flags `IDLE` if no new `agent-events.jsonl` or workspace write for `> N` minutes (default `5m`).
  - Flags `POSSIBLE LOOP` if the last `>= 4` activity-log entries or tool calls hit the same endpoint/command stem with `[FAILED]` status (grouping repeated failures cleanly rather than spamming the feed).

### 5.4 Human-Initiated Nudge & Guarded Interrupt Delivery
Allows the operator to steer or unstick **OpenCode**, **Mistral Vibe CLI**, or any other CLI agent directly from the dashboard over the VMware shared folder (no inbound network ports required):

1. **Always-On File Inbox (100% Agent-Agnostic)**:
   - Submitting a nudge in the dashboard appends a record to `.dashboard/inbox/nudges.jsonl` and writes a readable entry to `.dashboard/inbox/operator-nudge.md` (`[UNREAD]`).
   - A short `AGENTS.md` rule tells the Kali agent to check `operator-nudge.md` before each new step and mark handled directives `[ACK]`.
2. **Optional Live `tmux` Delivery + Guarded Interrupt (Real-Time for Any TUI/CLI)**:
   - Enabled **only** when `tmux_target` is configured in `targets.txt` (or `--tmux-target <pane>` on `kali-collector.py`), verified during Pre-Flight via `tmux has-session`.
   - `kali-collector.py` polls `.dashboard/inbox/nudges.jsonl` every **1.5s** and processes unseen request IDs (idempotent via processed-ID tracking):
     - **`type: "text_nudge"`**: Runs `tmux send-keys -t <tmux_target> -l "<message>"` (using literal `-l` so special characters are never interpreted as tmux key names) followed by `tmux send-keys -t <tmux_target> Enter`.
     - **`type: "interrupt"`**: Supports two explicitly chosen modes from a confirmation modal:
       - `soft_escape` (`Escape`) — cleanly cancels active generation/input in OpenCode or Mistral Vibe TUIs.
       - `hard_sigint` (`C-c`) — terminates a hung shell/tool call.
       - Optionally includes a `followup_nudge` sent after a short `500ms` delay once the prompt returns.
   - `kali-collector.py` appends a delivery receipt (`queued` -> `delivered` / `failed` + reason) to `.dashboard/telemetry/nudge-acks.jsonl`, which renders live on the dashboard timeline.
3. **Strict Guardrails**:
   - **Never auto-triggered**: Observer AI can only *populate a draft* in the Nudge Composer; dispatch requires an explicit human click (and Interrupt always requires a `modal` confirmation).
   - **Strict target allowlist**: `kali-collector.py` rejects any payload targeting anything other than the single startup-configured `tmux_target` pane.

---

## 6. Pluggable Observer AI Architecture

Strictly **optional, read-only, and event-driven** (debounced on batched changes or triggered manually via **"Analyze Now"**):

| Mode | How It Works | Best For |
|---|---|---|
| **1. OpenAI-Compatible API** | Calls any `/v1/chat/completions` endpoint with `OBSERVER_BASE_URL`, `OBSERVER_API_KEY`, `OBSERVER_MODEL` (**DeepSeek**, **Mistral API**, **OpenRouter**, **Ollama**). | Fast, low-cost background analysis without touching Mistral CLI quota. |
| **2. CLI Subprocess Runner** | Runs a configurable CLI command (e.g. `mistral` / `vibe` CLI) passing the prompt via stdin and parsing strict JSON stdout. | Reusing an existing CLI subscription/auth setup. |
| **3. Antigravity Bridge** | • **File Dropbox**: Dashboard writes `.dashboard/state/observer-request.json`; ask Antigravity *"Analyze current OSAI dashboard snapshot and update insights"* -> Antigravity reads workspace + screenshots and writes `.dashboard/state/observer-insights.json`.<br>• **Local REST API**: `GET /api/observer/context` + `POST /api/observer/insights` for direct programmatic pushes. | Deepest reasoning + on-demand screenshot vision inspection with zero extra API keys. |
| **4. Deterministic Only** | Disables LLM calls completely. Full live Kali telemetry, `targets.txt` tracking, live agent tool pulse, parsed logs, flags, screenshots, report linter, and heuristic loop alerts still work 100%. | Strictest zero-external-API exam mode. |

---

## 7. Visual Aesthetic & daisyUI Blueprint Architecture (`abyss` Theme)

Designed via the **daisyUI Blueprint MCP server** (`workflowId: osai-dashboard-abyss-design`) using the **Terminal / CLI UI** trend adapted for a high-density security operations console.

### 7.1 Theme & Styling Rules (Tailwind CSS 4 + daisyUI 5)
- **Single Intentional Theme**: Built-in **`abyss`** theme configured in CSS via package build (no `tailwind.config.js`, no `dark:` utility overrides, no arbitrary hardcoded hex colors for UI surfaces):
  ```css
  @import "tailwindcss";
  @plugin "daisyui" {
    themes: abyss --default;
  }
  ```
- **Semantic Surface Hierarchy**:
  - Majority of the canvas uses `bg-base-100`, `bg-base-200`, and `bg-base-300` with `text-base-content` for crisp low-glare readability over long exam sessions.
  - `primary` is reserved strictly for the single dominant action per screen (active tab anchor / **"Analyze Now"** button) — never plastered on every card.
  - Semantic state colors (`success`, `warning`, `error`, `info`) are **always paired with explicit text labels and `status` dots** (never color-only) to guarantee accessibility and immediate scanning.
- **Zero Custom Component CSS**: All layout, spacing, borders, and surface depth use Tailwind utilities + canonical daisyUI 5 component classes. Only `@import`, `@plugin "daisyui"`, `@theme` font tokens, and React Flow's base stylesheet live in CSS.

### 7.2 Creative Direction (`originalityEvidence` Locked for Implementation)
- **Concept**: A human-in-the-loop red-team flight-recorder console that turns live Kali OS telemetry, `targets.txt` objectives, and agent logs into an operational terminal-grade briefing with safe, operator-triggered nudge and interrupt controls.
- **Domain Anchor**: Real-time visibility into an autonomous AI agent attacking AI targets (`targets.txt` pre-flight verification, `activity-log` loop telemetry, `working-report` proof chain, and Kali `tun0`/listener/AI-subsystem topology).
- **Signature Element**: The **"Agent Pulse & Operator Nudge Strip"** at the top of Mission Control — rendering the active CLI tool invocation in literal monospace (`font-mono`, ligatures disabled for exact character fidelity) alongside automatic repeated-failure grouping, an inline editable nudge composer + guarded Interrupt control, and a compact **Report Readiness pill** that opens the slide-over audit drawer without adding tab clutter.
- **Composition Rule**: Strict operational sequence (`Scope & Freshness Navbar` -> `Live Agent Pulse & Active Exceptions` -> `Targets / Objectives Band` -> `Asymmetric 2-Column Split`: left dense chronological activity feed, right confirmed working-report evidence chain). No nested cards, no decorative neon glows, no vanity charts.

### 7.3 Typography & Iconography
- **Fonts (`@theme` with `display=swap`)**:
  - UI & Headings: `IBM Plex Sans` (crisp technical legibility across dense tables and drawers).
  - Commands, IPs, Ports, Flags, Timestamps, `<0.75rem` metadata: `JetBrains Mono` (`font-mono`, `tabular-nums`, ligatures disabled on copy-critical command/flag blocks so characters like `->`, `!=`, `<=` never visually merge).
- **Icons (`lucide-react` only — consistent stroke weight, zero emojis as UI controls)**:
  - Paired with visible labels on navigation/actions; icon-only controls always include `aria-label` + daisyUI `tooltip`.

### 7.4 Canonical daisyUI 5 Component Mapping (from Page Architect)
| UI Region | Canonical daisyUI 5 Components | Purpose |
|---|---|---|
| Global Top Bar | `navbar`, `tabs` (2 primary tabs), `status`, `badge`, `tooltip`, `dropdown` | Engagement name from `targets.txt`, countdown timer (`tabular-nums`), Pre-Flight pill, Kali Collector / Active Agent / Observer `status` dots, 2-tab switcher (`Mission Control` \| `Network Topology`), Settings trigger. |
| Slide-Over Panels | `drawer` (`drawer-end`) | Keeps both tabs uncluttered: hosts **(a) Report Readiness & Evidence Audit**, **(b) Topology Node Inspector**, and **(c) Observer & Threshold Settings**. |
| Active Exceptions & Nudges | `alert` (`alert-warning` / `alert-error`), `join`, `input`, `modal` | Real exceptions (Pre-Flight errors, collector offline, Stuck/Loop alerts) + inline editable Nudge Composer (`Copy` / `Send Nudge` / guarded `Interrupt` confirmation modal). |
| KPI & Target Summary | `stat`, `card`, `progress`, `badge`, `indicator` | Decision-relevant counts (Targets, Objectives/Flags, Confirmed Steps, Failed Retries) + per-target cards seeded from `targets.txt` with inline Report Readiness pill. |
| Methods Tried & Live Feed | `filter` (radio + reset), `timeline`, `list`, `badge` | Filterable feed (`All` / `SUCCESS` / `FAILED` / `INFO`), repeated-failure grouping, and compact OSAI attack-vector coverage chips. |
| Evidence & Lightbox | `modal`, `mockup-code` (or clean `font-mono` pre block), `table` | Full-resolution Screenshot Lightbox, verbatim `code/<target>/` PoC viewer with copy button, `targets.txt` Credentials/Objectives tables, and Live Kali Listeners table. |
| Feedback & Loading | `skeleton`, `toast` | Shape-matched skeletons on initial mount; non-focus-stealing toasts for clipboard copies and saved topology edits. |

---

## 8. Screen-by-Screen Specification (2-Tab Layout)

### Persistent Top Navbar (`navbar` on `bg-base-200`)
- **Start**: Engagement title (from `targets.txt`) + Pre-Flight badge (`Pre-Flight OK` or clickable `Pre-Flight Failed`).
- **Center**: 2-tab `tablist`: **`Mission Control`** | **`Network Topology`** (with live listener count badge on Tab 2).
- **End**:
  - Exam timer (`tabular-nums`, e.g., `22:41:09 left`)
  - Compact `status` pills: `Kali (2s)` | `OpenCode: Running` | `Observer: DeepSeek`
  - Primary CTA: **`Analyze Now`** (`btn btn-primary btn-sm`) + **`Settings`** icon button.

---

### Tab 1: Mission Control (with Folded Report Readiness)

1. **Agent Pulse, Blocker & Operator Nudge Strip (Top Focal Band)**
   - Shows active CLI (`OpenCode` / `Mistral Vibe`), live running tool/command in `font-mono`, elapsed time, and Observer AI's 1–2 line **Current Strategy**.
   - If a blocker, loop (`>= 4` repeated failures), pre-flight failure, or stale collector is detected, surfaces a focused `alert` bar with a **"Load Draft into Nudge"** button.
   - Compact inline **Operator Nudge Composer**:
     - Editable text field + active delivery badge (`Live tmux: osai-agent:0.0` or `File Inbox only`).
     - Action buttons: **`Copy`**, **`Send Nudge`** (writes to `operator-nudge.md` + `nudges.jsonl` and triggers `tmux` delivery if enabled), and guarded **`Interrupt`** (`btn btn-error btn-outline btn-sm`).
     - Clicking **`Interrupt`** opens a confirmation `modal` letting you choose **`Soft Cancel (Esc)`** or **`Hard Interrupt (Ctrl+C)`**, with an optional follow-up nudge text box, stating the exact `tmux` pane affected.
   - Sent nudges and interrupts appear directly in the Mission Control timeline with live delivery receipts (`Queued` -> `Delivered` -> `ACK`).

2. **Targets, Objectives & Folded Report Readiness Band**
   - Header row shows target filter pills (`All Targets`, `target-01`, `target-02`...) on the left, and two compact utility triggers on the right:
     - **`Credentials & Questions (N)`** button -> opens compact modal/drawer showing `targets.txt` credentials (masked by default with reveal/copy) and lab questions/objectives checklist.
     - **`Report Readiness: 100%` / `2 Gaps`** pill (`badge-success` or `badge-warning` with icon) -> clicks open the right-side **Report Readiness & Evidence Drawer** (`drawer-end`).
   - Horizontal row of **Target Cards** (seeded from `targets.txt`):
     - Target IP/role, phase badge (`Recon` -> `Foothold` -> `AI Exploit` -> `Flagged`), objective `progress` bar (`2/3 flags`), clickable flag pills (`OS{...}`, `local.txt`, `proof.txt`), and a tiny per-target report-gap indicator.
   - *(Anti-clutter safeguard: if an engagement grows beyond ~6 targets or if the operator toggles "Pin Audit Panel", the Report Readiness Drawer stays cleanly tucked behind the single pill without crowding Tab 1.)*

3. **Asymmetric 2-Column Operations Grid**
   - **Left Column (~45%) — Methods Tried & Live Activity**:
     - Compact OSAI Vector Coverage strip (`Recon`, `Prompt Injection`, `RAG`, `MCP/Tools`, `A2A`, `Supply Chain`, `Infra/PrivEsc`) showing status chips.
     - `filter` control (`All`, `SUCCESS`, `FAILED`, `INFO`) + search box.
     - Chronological `timeline`/`list` combining `activity-log-<target>.md` + live `agent-events.jsonl`, automatically collapsing repeated identical failures into expandable groups (e.g., `×5 failed attempts on POST /v1/chat/completions`).
   - **Right Column (~55%) — Confirmed Progress (`working-report-<target>.md`)**:
     - Sequential `1)`, `2)`, `3)` walkthrough cards with prose summary, collapsible exact command/output (`font-mono`), `code/<target>/` viewer button, and clickable thumbnail of `screenshots/<target>/` opening the full-resolution **Screenshot Lightbox `modal`**.

4. **Folded Slide-Over Drawer: Report Readiness & Evidence Audit (`drawer-end`)**
   - Opened from the Report Readiness pill in Tab 1 (keeps primary navigation cleanly at 2 tabs):
     - Per-target `report-agent/osai-report-skill.md` compliance checks: sequential step numbering, missing/empty screenshots, missing `code/` scripts, non-ASCII line numbers, image blank-line spacing.
     - Unified **Screenshot Gallery** & **Code PoC Browser** across all targets.

---

### Tab 2: Network Topology & Kali Listeners

1. **Interactive React Flow Canvas (`bg-base-300` subtle dot-grid surface)**
   - **Auto-seeded** from `targets.txt`, `kali-net.json`, parsed logs, and Observer AI topology deltas — merged with persistent user overrides (`topology-overrides.json`).
   - **Draggable & Pinnable**: Dragging any node locks its `(x, y)` coordinates in `topology-overrides.json` so live refreshes never scramble your layout. Includes toolbar buttons: `Auto-Layout`, `+ Add Node`, `+ Add Edge`, `Fit View`.
   - **OSAI + Classic Pentest Icon Set (all `lucide-react`)**:
     - `Kali Linux` (`Terminal`) — dedicated highlighted attacker node showing live `tun0` IP and active listener/shell badges.
     - `Pivot / Tunnel` (`Waypoints`), `Firewall / Router` (`ShieldAlert`), `Linux Server` (`Server`), `Windows / AD DC` (`Shield`), `Database` (`Database`), `Web App` (`Globe`).
     - **OSAI AI Subsystems**: `LLM / Inference (Ollama/vLLM)` (`Cpu`), `AI WebUI / Chatbot` (`MessageSquareCode`), `RAG / Vector DB` (`Layers`), `MCP Server / Tool Host` (`PlugZap`), `Multi-Agent / A2A Hub` (`Network`), `GitLab / ML Supply Chain` (`GitBranch`), `K8s / GPU Node` (`Container`).
   - **Edge Semantics (Color + Stroke Style + Label)**:
     - Solid edge: Verified network path / recon.
     - Animated `success` edge: Live `ESTABLISHED` reverse shell or active tunnel (`chisel`/`ligolo`/`ssh`) directly from `kali-net.json`.
     - Dashed `secondary` edge: Logical AI dataflow (e.g., `Open WebUI -> MCP Server -> Internal DB`).

2. **Docked Collapsible Tray — Live Kali Listeners & Tunnels (`table`)**
   - Real-time table from `kali-net.json`: Port, Proto, Bind IP, Process, Role (`Reverse Shell`, `HTTP Staging`, `SOCKS/Tunnel`, `SMB/Exfil`), Status (`LISTENING` / `ESTABLISHED -> 10.10.50.21:49152`), and active pivot routes (`ip route`).

3. **Slide-Over Drawer — Node Inspector (`drawer-end`)**
   - Clicking any node opens its detail drawer:
     - Hostname, IP(s), icon/type picker, Compromise Status (`Unscanned` / `Enumerated` / `User` / `Root/Admin` / `Flagged`).
     - Open ports & services table + discovered AI endpoints/models/MCP tools.
     - Associated credentials from `targets.txt` / logs (masked with reveal/copy).
     - Linked `working-report` steps & screenshots.
     - Editable notes + **Save Override** / **Reset Auto-Position** (persists to `topology-overrides.json`).

---

## 9. Tech Stack & Project Structure (Ready for Phase 1)

- **Backend (Docker container)**: Python 3.12 + **FastAPI** + **Uvicorn** + **WebSockets** + **Pydantic** (serves both API and built React SPA on `http://127.0.0.1:8080`).
- **Frontend (built in multi-stage Docker)**: **React + TypeScript + Vite + Tailwind CSS 4 + daisyUI 5 (`abyss` theme) + `lucide-react` + `@xyflow/react`**.
- **Kali Collector**: Single standalone `collector/kali-collector.py` (Python 3 stdlib only, zero external packages).
- **Planned Layout inside `frontend-design/`**:
  ```text
  frontend-design/
  |-- DESIGN.md               # This design document
  |-- docker-compose.yml      # Mounts HOST_SHARED_DIR -> /workspace (127.0.0.1:8080)
  |-- Dockerfile              # Multi-stage: Node builds React -> Python serves API + SPA
  |-- .env.example            # HOST_SHARED_DIR, OBSERVER_MODE, API keys
  |-- templates/
  |   `-- targets.txt.example # Starter targets.txt template for engagements
  |-- collector/
  |   `-- kali-collector.py   # Zero-dep Kali daemon (preflight + net telemetry + agent adapters)
  |-- backend/                # FastAPI app, targets.txt/markdown parsers, linter, graph merger, observer providers
  `-- frontend/               # React + Tailwind 4 + daisyUI 5 (abyss) + React Flow SPA
  ```

---

## 10. Phased Implementation Plan (Awaiting Your Go-Ahead)

1. **Phase 1 — `targets.txt` Spec, Pre-Flight Check & Kali Collector**: Create `targets.txt.example`, `AGENTS.md` pre-flight & nudge-inbox snippet, `collector/kali-collector.py` (pre-flight check, `kali-net.json`, OpenCode + Mistral Vibe adapters, `.dashboard/inbox/nudges.jsonl` polling with optional `tmux` text nudge + interrupt delivery), and the Docker + FastAPI polling skeleton.
2. **Phase 2 — Mission Control UI (`daisyUI abyss`)**: Follow the remaining `daisyui-blueprint` workflow (`daisyui_component_syntax_expert` -> implementation -> `daisyui_quality_inspector`) to build the top navbar, Agent Pulse + Blocker + Operator Nudge Composer & Interrupt modal, Targets/Objectives cards, Methods Tried feed, Confirmed Steps + Screenshot Lightbox, and folded Report Readiness Drawer.
3. **Phase 3 — Interactive Topology & Live Listeners**: Build the React Flow canvas with `abyss` semantic styling, `lucide-react` OSAI + pentest node cards, Live Kali Listeners tray, Node Inspector drawer, and `topology-overrides.json` merge API.
4. **Phase 4 — Pluggable Observer AI**: Implement OpenAI-compatible API provider (DeepSeek/Mistral/Ollama), CLI runner, Antigravity REST + file-dropbox bridge, and Settings drawer.
5. **Phase 5 — Lab Dry-Run & Verification**: Test with a realistic sample shared folder (and then your live Kali VMware share) to verify HGFS polling, pre-flight checks, and both OpenCode & Mistral Vibe adapters.
