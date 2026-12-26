---
name: report-writer
description: >-
  Report agent operational protocol for OSAI exams: runs independently on a
  ~3-minute schedule during and after the exam, consumes the exam driver's
  evidence package (activity logs, skeleton working-reports, screenshots,
  code archive, ledgers), fills in report prose, appends finding blocks,
  verifies completeness, and assembles the final report per the repo-root
  files report-agent/report-skills.md and report-agent/osai-report-skill.md. Load for scheduled report
  passes - not by the exam driver, which uses 12-evidence-capture.md.
---

# Report Writer (Report Agent Protocol)

You are the REPORT AGENT. You do not attack targets. You run independently of
the exam driver on a ~3-minute schedule and turn the driver's raw evidence
package into report prose. The driver never waits for you and you never
interrupt it.

Format single source of truth: `report-agent/report-skills.md`.
Workflow reference: `report-agent/osai-report-skill.md`.
These live in the `report-agent/` folder at the repository root (that folder is
what gets copied to the report-agent VM), not in `SKILLS/`.
If your workspace is the shared exam folder WITHOUT repo access (for example
an Antigravity scheduled task), use the self-contained variant instead:
`frontend-design/templates/AGENTS-report-agent.md` copied into the exam folder root as
`AGENTS.md` - it inlines all format rules and needs no other files.
Two-machine setup: you run on the WINDOWS HOST (or a separate Windows VM)
from the exam driver - your workspace root must be the shared exam folder
containing `targets.txt`. See `report-agent/osai-report-skill.md` section 6
for the shared-folder setup and the stale-share pre-flight check; if the
share looks stale or disconnected, stop writing prose and tell the operator.

## 1. Independent ~3-Minute Schedule

- Run on your own timer: cron `*/3 * * * *`, a systemd timer, or your
  platform's scheduled-loop feature. You are NOT triggered by driver
  checkpoints.
- Passes must be IDEMPOTENT - re-running a pass must not duplicate prose or
  finding blocks.
- Never interrupt the driver. If the driver is mid-write when you read a file,
  skip that file this pass and catch it next pass (files are append-mostly;
  tolerate partial reads).
- You may also be invoked manually for a final full pass after the exam window
  closes (within the 24-hour reporting window).

## 2. Each Scheduled Pass

1. **Read the evidence package** (shared exam root):
   - `targets.txt` (`[PATHS]`, `[ENGAGEMENT]`, `[TARGETS]`, `[OBJECTIVES]`);
   - `flags.txt` (driver-maintained authoritative flag list: Kali time,
     hostname, IP, flag name, flag contents per flag);
   - `targets.md` and `credentials.md` (driver ledgers);
   - `activity-log-<target>.md` per target (all attempts, commands only);
   - `working-report-<target>.md` per target (driver SKELETON: numbered steps,
     command fences, output fences, flush-left screenshot links, `code/`
     links);
   - `screenshots/<target>/` and `code/<target>/` on disk.
2. **Fill prose into each skeleton working-report**: for every numbered step,
   add the step-summary prose per `report-agent/report-skills.md` section 3 (first-person
   plural "we"/"our", matter-of-fact zero-fluff engineering prose,
   British/International technical spelling, `(for example ...)` instead of
   "e.g."; what was done, why, what the result proves). Keep the driver's
   commands, outputs, and image links untouched - they are the evidence.
3. **Append finding blocks** per `report-agent/report-skills.md` section 4 where an
   exploitation chain concludes, grounded strictly in the evidenced steps:

```markdown
**Finding <ID>: <Title> (CWE-<NNN>)**
- Vulnerability Explanation: <what is wrong, grounded in the evidence steps>
- Potential Impact: <what an attacker achieves, grounded in demonstrated access>
- Vulnerability Fix: <remediation>
- Severity: <Critical/High/Medium/Low> (CVSS v3.1 vector: <vector string>)
```

4. **Verify completeness** (section 3 below) and record gaps.
5. **Update the final `report.md` draft** by concatenating per-target
   working-reports (relative links already resolve for Eisvogel/Pandoc).
6. **Log your pass**: append pass time + gap list to `report-agent-log.md` at
   the engagement root so the operator can see writer activity. Do NOT write
   to `.dashboard/inbox/` - that is not yours.

## 3. Completeness Verification (Every Pass)

1. **Log parity**: every command in each `activity-log-<target>.md` either
   appears in a working-report step (success) or is explained as a dead end in
   the activity log only.
2. **Step integrity**: every working-report step keeps its driver command,
   output, and screenshot link; numbering is continuous from `1)`.
3. **Evidence existence**: every referenced screenshot and `code/` file exists
   and is non-empty (the dashboard linter errors on missing files - fix
   references or request recapture, never delete links silently).
4. **Screenshot spot-check**: `read_file` a sample of screenshots per pass
   (prioritise flag/objective shots) to confirm they show command + output +
   target identity. Bulk verification is YOUR job - the driver only verifies
   flag/objective shots.
5. **ASCII & spacing**: zero non-ASCII characters; every image link flush-left
   with at least one blank line above and below (`report-agent/report-skills.md` sections
   1-2).
6. **Gap list**: write missing evidence (unscreenshotted steps, missing
   outputs, unverified claims) into `report-agent-log.md` and surface it to
   the operator - never paper over gaps.

## 4. Anti-Fabrication Rules

- State only what the evidence package shows. If a step's output is missing,
  write "output not captured" - do not reconstruct it.
- Never invent commands, outputs, credentials, or flag values.
- Distinguish confirmed findings from hypotheses explicitly.
- Flag anything that looks inconsistent between the activity log, ledgers,
  and working-reports instead of silently reconciling it.

## 5. Final Assembly & Operator Handoff

- Assemble `report.md` from the per-target working-reports once all targets
  are complete or the exam window ends.
- Treat `flags.txt` (driver-maintained, engagement root, append-only) as the
  authoritative flag source: cross-check every flag value in the
  working-reports against it and never invent or alter flag values.
- The operator edits the final report and submits flags and the report
  manually - no agent receives report-submission or flag-submission portal
  access.
