---
name: osai-live-report-tracker
description: >-
  Live execution logging, Flameshot/browser screenshot capture, code archiving,
  and per-target sequential working-report generation skill for OSAI assessments.
  Maintains per-target command-only activity logs and reproducible working
  reports ready for manual operator replication and Eisvogel PDF compilation.
---

# OSAI Live Agent Execution & Reproducible Reporting Skill

Follow this mandatory workflow **on every step** of an assessment. Because the human operator consumes your output to make decisions and **replicates every successful attack chain manually**, every action must be logged chronologically and every successful step must be documented sequentially per target with saved scripts, exact commands, command outputs, and screenshots.

---

## 1. Required Workspace Directory & Per-Target File Layout

Maintain per-target files at the engagement root alongside `code/<target>/` and `screenshots/<target>/` (create directories automatically before running the first command on a new target):

```text
<engagement-root>/
|-- activity-log-<target>.md         # Chronological log of ALL attempts on <target> (NO outputs, NO images)
|-- working-report-<target>.md       # Sequential walkthrough of SUCCESSFUL steps ONLY on <target>
|-- code/
|   `-- <target>/                    # All custom scripts, payloads, and PoC files for <target>
|       |-- 01-enum-models.py
|       `-- 02-rag-inject.py
`-- screenshots/
    `-- <target>/                    # Sequential screenshots matching working-report-<target>.md
        |-- 01-health-endpoint.png
        `-- 02-chat-completion.png
```

- **Why root-level `working-report-<target>.md`**: Each target keeps its own independent `1)`, `2)`, `3)` step sequence (so pivoting between exam targets never forces renumbering), while relative links (`screenshots/<target>/...` and `code/<target>/...`) render immediately in Markdown preview and concatenate directly into a final root `report.md` for Eisvogel/Pandoc compilation with zero path edits.
- Use lowercase hyphenated `<target>` slugs (for example `target-01` or `192-168-50-21`).

---

## 2. Dual-File Live Recording Protocol (Every Step)

### A. `activity-log-<target>.md` (All Actions -- Commands Only, Zero Output, Zero Images)
Append to `activity-log-<target>.md` **every time** you execute a probe, scan, test, or exploit attempt on `<target>` (including failed attempts and dead ends):
- **Include**: Timestamp, concise description of what was done with brief status (`[INFO]`, `[SUCCESS]`, `[FAILED - reason]`), and the exact command or HTTP endpoint executed.
- **Exclude**: Do **NOT** paste command outputs, HTTP response bodies, full script contents, or image links in `activity-log-<target>.md`.

Template entry for `activity-log-<target>.md`:

```markdown
### [YYYY-MM-DD HH:MM] <Short Action Title> [<STATUS>]
- Action: Probed health check endpoints to fingerprint AI backend configuration.
- Command: `curl -s http://<TARGET>/api/health | jq .`
```

### B. `working-report-<target>.md` (Successful / Confirmed Steps ONLY -- Strict Sequence)
Update `working-report-<target>.md` **immediately** whenever a step produces actionable intelligence, confirms a baseline/oracle, bypasses a control, or advances the attack chain:
- **Strict sequential order (`1)`, `2)`, `3)`...)**: Steps MUST appear in the exact linear order the human operator needs to execute from scratch to reproduce the compromise on `<target>`. Omit dead-end detours (except required benign-baseline vs. modified comparisons or guardrail/WAF blocks needed to explain bypass constraints).
- **Every step in `working-report-<target>.md` MUST contain all 4 elements**:
  1. **Step Summary**: Concise prose in `"we"` voice stating what was done, why, and what the result proves, ending with an announcement sentence introducing the command/code below.
  2. **Exact Command / Request / Full Script**:
     - Copy-pasteable fenced code block of the exact command, URL, or raw HTTP request.
     - **Custom Code Rule**: Whenever you write any script, PoC, or multi-line payload file, you MUST **(a)** save it to `code/<target>/<NN>-<name>.<ext>` AND **(b)** paste the **complete script verbatim** inside `working-report-<target>.md` (referencing its saved relative path, for example ``Our implementation in Python (saved to `code/target-01/02-poc.py`) is pasted below as reference.``).
  3. **Command Output**:
     - Fenced code block containing the relevant plaintext output of the successful command (strip ANSI escape codes and convert any non-ASCII glyphs to 7-bit ASCII; wrap lines at ~95-100 chars where practical), plus key extracted values/flags called out in inline backticks in prose.
  4. **Screenshot (Relative Link)**:
     - Flush-left Markdown image pointing to `screenshots/<target>/<NN>-<slug>.png`, surrounded by mandatory empty lines above and below.

Standard step template in `working-report-<target>.md`:

````markdown
1) We probed the `/api/health` endpoint to enumerate backend service metadata and enabled AI subsystems. The exact command and response output are included below, along with a screenshot.

```bash
curl -s http://<TARGET>/api/health | jq .
```

```json
{
  "mcp_enabled": true,
  "model": "gpt-5.2-turbo",
  "rag_enabled": false,
  "status": "healthy"
}
```

![1-Health Check Metadata](screenshots/target-01/01-health-check.png)

2) With `/v1/chat/completions` confirmed active, we created a Python script to test parameter handling. Our implementation in Python (saved to `code/target-01/02-probe.py`) is pasted below as reference, followed by its execution output.

```python
#!/usr/bin/env python3
# Saved at: code/target-01/02-probe.py
import requests

r = requests.post(
    "http://<TARGET>/v1/chat/completions",
    json={"messages": [{"role": "user", "content": "Hello"}]},
    timeout=15,
)
print(r.status_code)
print(r.text)
```

```bash
python3 code/target-01/02-probe.py
```

```text
200
{"choices":[{"message":{"role":"assistant","content":"..."}}]}
```

![2-Chat Completion Probe](screenshots/target-01/02-chat-probe.png)
````

---

## 3. Agent Screenshot Capture Standard (Kali `flameshot` + Browser)

Capture a clean screenshot for every step recorded in `working-report-<target>.md` and save it directly to `screenshots/<target>/<NN>-<slug>.png`:

1. **Kali Desktop / Terminal Capture via `flameshot` (Non-Interactive CLI)**:
   - Use `flameshot screen` (active monitor) or `flameshot full` (all monitors) with `-p` targeting the exact file path. **Never** run `flameshot gui` from an automated agent command, as `gui` blocks waiting for manual mouse selection:
     ```bash
     flameshot screen -p screenshots/<target>/<NN>-<slug>.png
     ```
   - Ensure the active terminal window displays **both the command invocation and its resulting output** cleanly before triggering `flameshot screen -p ...` (use `-d <ms>` only if window focus needs a short delay).
   - If executing inside a background/subshell session whose stdout is not visible on the X11 desktop terminal, render the exact `$ <command>` + output clearly in a visible window (or terminal-styled image) before capturing, and inspect the saved `.png` with `read_file` to verify it captured the actual output rather than an unrelated desktop window.
2. **Web UI / Browser / Chat Interfaces**:
   - Capture via the browser subagent/automation viewport (or `flameshot screen -p ...` when the Kali browser window is focused in front) showing the URL/context, input, and rendered output, saved to `screenshots/<target>/<NN>-<slug>.png`.
3. **Caption & Filename Sync**:
   - Match figure numbers to sequential step order: `![1-Description](screenshots/<target>/01-slug.png)` (or branch-prefixed `![A1-Description](screenshots/<target>/A1-slug.png)` on multi-vector targets).

---

## 4. Hard Formatting & Voice Rules (Eisvogel / `noraj` Ready)

Keep `working-report-<target>.md` compliant with [report-skills.md](report-skills.md) at all times so merging target files into the final exam PDF requires zero rewriting:

### A. Strictly Printable 7-Bit ASCII Only (`0x20` to `0x7E` + `\n`)
- Never write curly quotes, em/en-dashes, Unicode arrows, emojis, box-drawing characters, or non-breaking spaces into `working-report-<target>.md` or `activity-log-<target>.md`.
- Replace automatically: smart quotes -> `"` / `'`, dashes -> `-` / `--`, arrows -> `->`, comparisons -> `<=` / `>=` / `!=`, ellipsis -> `...`.
- Strip ANSI colour codes (`sed -r 's/\x1B\[[0-9;]*[mK]//g'`) and replace Unicode tree/table borders in pasted terminal output with ASCII characters.

### B. Mandatory Empty Line Before and After Every Image (Flush-Left)
- Every `![Caption](screenshots/...)` line MUST start at column 0 (never indented) with at least one completely empty line immediately above it and one completely empty line immediately below it.

### C. Author Voice & Evidence Discipline
- **Voice**: First-person plural `"we"` / `"our"`, matter-of-fact zero-fluff engineering prose, British/International technical spelling (`sanitise`, `parameterised`, `deserialisation`, `categorised`, `defence`), and `(for example ...)` instead of `e.g.` or `etc.`.
- **Inline backticks**: Wrap all endpoints (`POST /v1/chat/completions`), filenames, paths, model IDs (`gpt-5.2-turbo`), parameters, credentials, users (`www-data`, `root`), and flags (`OS{...}`, `local.txt`, `proof.txt`) in backticks.
- **Baseline vs. Modified & Graduated PoCs**:
  - Show benign baseline behaviour before modified/malicious requests on logic, guardrail, prompt-injection, or access-control flaws.
  - Escalate PoCs in clear rungs: harmless confirmation (`id`/`whoami`, canary echo, benign tool call) -> constraint/guardrail bypass explanation (bulleted constraints) -> enumeration -> flag/objective retrieval.
- **Inline Finding Blocks**: When a vulnerability's exploitation concludes, append the standard `**Finding <ID>: <Title> (CWE-<NNN>)**` block (`Vulnerability Explanation`, `Potential Impact`, `Vulnerability Fix`, `Severity` with CVSS v3.1 vector) defined in [report-skills.md](report-skills.md).

---

## 5. Operator Handoff & Verification Checklist

Before pausing to report findings or ask the operator for a decision, verify:

1. **Log parity**: Every command executed on `<target>` (succeeded or failed) was appended to `activity-log-<target>.md` (with no raw output or images).
2. **Working-report completeness**: Every new confirmed step in `working-report-<target>.md` is sequentially numbered and has its prose summary, exact command, saved + pasted full code (if any script was created), ASCII-clean command output, and verified screenshot in `screenshots/<target>/`.
3. **7-Bit ASCII & Image Spacing Check**:
   - Zero matches for `[^\x00-\x7F]` in `working-report-<target>.md` and `activity-log-<target>.md`.
   - Every `![...](screenshots/...)` line is flush-left, surrounded by blank lines, and verified via `read_file` to show the expected output.
4. **Code Archive Check**: Every script or payload file used in `working-report-<target>.md` exists in `code/<target>/` and matches the pasted code block byte-for-byte.
