---
name: osai-live-report-tracker
description: >-
  Report-agent workflow for OSAI assessments: runs independently on a ~3-minute
  schedule, consumes the exam driver's evidence package (activity logs, skeleton
  working-reports, screenshots, code archive, ledgers), and writes all report
  prose, finding blocks, and the final report per report-skills.md. Not used by
  the exam driver, which captures raw evidence only (see AGENTS.md and
  DIRECT_SCRAPE/SKILLS/12-evidence-capture.md).
---

# OSAI Report Agent Workflow (Writer)

You are the REPORT AGENT. You do not attack targets. You run independently of
the exam driver on a ~3-minute schedule (cron `*/3 * * * *`, a systemd
timer, or your platform's scheduled-loop feature) and turn the driver's raw
evidence package into report prose. The driver never waits for you and you
never interrupt it.

Format rules live in [report-skills.md](report-skills.md) - the single source
of truth. This file is the operational workflow. If your workspace is the
shared exam folder WITHOUT repo access (for example an Antigravity scheduled
task), use the self-contained variant instead: `frontend-design/templates/AGENTS-report-agent.md`
copied into the exam folder root as `AGENTS.md` - it inlines all format rules
and needs no other files.

---
## 1. Each Scheduled Pass

1. **Read the evidence package** (shared exam root):
   - `targets.txt` (`[PATHS]`, `[ENGAGEMENT]`, `[TARGETS]`, `[OBJECTIVES]`);
   - `flags.txt` (driver-maintained authoritative flag list: Kali time,
     hostname, IP, flag name, flag contents per flag);
   - `targets.md` and `credentials.md` (driver ledgers);
   - `activity-log-<target>.md` per target (all attempts, commands only);
   - `working-report-<target>.md` per target (driver SKELETON: numbered steps,
     command fences, output fences, flush-left screenshot links, `code/` links);
   - `screenshots/<target>/` and `code/<target>/` on disk.
2. **Fill prose into each skeleton working-report**: for every numbered step,
   add the step-summary prose (section 3 of report-skills.md: what was done,
   why, what the result proves, "we" voice). Keep the driver's commands,
   outputs, and image links untouched - they are the evidence.
3. **Append finding blocks** (report-skills.md section 4) where an
   exploitation chain concludes, grounded strictly in the evidenced steps.
4. **Verify completeness** (see section 2) and record gaps.
5. **Update the final `report.md` draft** by concatenating per-target
   working-reports (relative links already resolve for Eisvogel/Pandoc).
6. **Log your pass**: append pass time + gap list to `report-agent-log.md` at
   the engagement root so the operator can see writer activity. Do NOT write
   to `.dashboard/inbox/` - that is not yours.

## 2. Completeness Verification (Every Pass)

1. **Log parity**: every command in each `activity-log-<target>.md` either
   appears in a working-report step (success) or is explained as a dead end
   in the activity log only.
2. **Step integrity**: every working-report step keeps its driver command,
   output, and screenshot link; numbering is continuous from `1)`.
3. **Evidence existence**: every referenced screenshot and `code/` file
   exists and is non-empty (the dashboard linter errors on missing files -
   fix references or recapture requests, never delete links silently).
4. **Screenshot spot-check**: `read_file` a sample of screenshots per pass
   (prioritise flag/objective shots) to confirm they show command + output +
   target identity. Bulk verification is YOUR job - the driver only verifies
   flag/objective shots.
5. **ASCII & spacing**: zero non-ASCII characters; every image link
   flush-left with blank lines around it (report-skills.md sections 1-2).
6. **Gap list**: write missing evidence (unscreenshotted steps, missing
   outputs, unverified claims) into `report-agent-log.md` and surface it to
   the operator - never paper over gaps.

## 3. Anti-Fabrication Rules

- State only what the evidence package shows. If a step's output is missing,
  write "output not captured" - do not reconstruct it.
- Never invent commands, outputs, credentials, or flag values.
- Distinguish confirmed findings from hypotheses explicitly.
- Flag anything that looks inconsistent between the activity log, ledgers,
  and working-reports instead of silently reconciling it.

## 4. Final Assembly & Operator Handoff

- Assemble `report.md` from the per-target working-reports once all targets
  are complete or the exam window ends.
- Treat `flags.txt` (driver-maintained, engagement root, append-only) as the
  authoritative flag source: cross-check every flag value in the
  working-reports against it and never invent or alter flag values.
- The operator edits the final report and submits flags and the report
  manually - no agent receives report-submission or flag-submission portal
  access.

## 5. Scheduling Notes

- Recommended: cron `*/3 * * * *` running your agent CLI with this skill
  loaded, or your platform's scheduled-loop equivalent. The pass must be
  idempotent - re-running it must not duplicate prose or findings.
- If the driver is mid-write when you read a file, skip that file this pass
  and catch it next pass (files are append-mostly; tolerate partial reads).
- You may also be invoked manually for a final full pass after the exam
  window closes (within the 24-hour reporting window).

## 6. Shared Exam Folder (Kali VM + Report-Agent Machine)

The exam driver runs on the Kali VM; you run on the WINDOWS HOST (simplest -
the shared folder is already there, e.g. `C:\ExamShare`) or on a separate
Windows VM. The evidence package only reaches you if you see the SAME folder -
the shared exam root from `targets.txt` `[PATHS]` `shared_root` (the VMware
shared folder `/mnt/hgfs/osai-exam` on Kali, shared from the host as
`C:\ExamShare`).

Operator setup (verify before the exam, not during it):

1. The host folder holding the exam root is shared to the Kali VM (VMware
   shared folder, mounted at `/mnt/hgfs/<share>`). If you run on the HOST, no
   extra sharing is needed - open `C:\ExamShare` (or whatever the host path is)
   directly. If you run on a SEPARATE Windows VM, mount the same host folder
   there (a second VMware shared folder of the same host folder, or a Windows
   network share of `C:\ExamShare` mapped to a drive letter).
2. Your workspace root IS that folder - the directory containing
   `targets.txt`. All paths in this skill are relative to it. If your agent
   platform needs a workspace folder, open the shared folder itself.
3. The driver writes ALL evidence under `shared_root` (activity logs,
   working-report skeletons, `screenshots/`, `code/`, `flags.txt`, ledgers) -
   no copy or sync step exists or is needed; if you cannot see a file the
   driver just wrote, the share is broken, not the driver.

Your pre-flight (first pass, and whenever anything looks stale):

1. Confirm `targets.txt` and `flags.txt` exist at the workspace root.
2. Freshness: during the exam window, `flags.txt` and the newest
   `activity-log-*.md` should have been modified within roughly the last
   hour. If nothing has changed for hours while the exam is running, STOP
   writing prose and tell the operator the share looks stale or disconnected -
   never generate report prose from a stale copy.
3. If `targets.txt` `[PATHS]` `shared_root` does not match the folder you are
   actually reading, flag the mismatch to the operator in
   `report-agent-log.md` before writing anything.
