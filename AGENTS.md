# Agent Operational Instructions (OSAI)

## Reporting & Execution Protocol

1. **Opt-Out / Bypass Condition (Check First)**:
   - If the user states **"do not write a report"**, **"no report"**, or **"skip reporting"**, OR if the task is general Q&A, study notes, or skill-file editing (no live target engagement):
     - **Bypass this entire reporting protocol**: Do **NOT** read `osai-report-skill.md`, and do **NOT** create or update `working-report-<target>.md`, `activity-log-<target>.md`, `screenshots/`, or `code/`.

2. **Default Engagement Mode (Active Unless Opted Out Above)**:
   - On any live target, lab, or exam engagement where the user has not opted out, you MUST read **[osai-report-skill.md](osai-report-skill.md)** before your first action and follow it on **every step** continuously (never defer documentation to the end):
     - **Directories**: Save sequential screenshots to `screenshots/<target>/` (via non-interactive `flameshot screen -p ...` or browser capture, never `flameshot gui`) and custom scripts to `code/<target>/`, always using relative paths.
     - **`activity-log-<target>.md`**: Log every attempt and exact command chronologically (including dead ends), with **NO images** and **NO command outputs**.
     - **`working-report-<target>.md`**: Record **only confirmed/successful steps** in strict reproduction sequence (`1)`, `2)`, `3)`...) with 7-bit ASCII prose summary, exact command, full verbatim code of any saved script, ASCII-clean command output, and flush-left relative screenshot link surrounded by empty lines.
     - **Decision Gates**: Update both tracking files after each milestone and pause with concise findings + next-step options when an operator decision is needed.

3. **Phase Skills**:
   - Load phase-specific skills in this repo only when relevant to the active task (for example [recon-skills.md](recon-skills.md), [source-analysis-skills.md](source-analysis-skills.md), [model-fingerprinting-skills.md](model-fingerprinting-skills.md), [rag-recon-skills.md](rag-recon-skills.md), and [osai-report-skill.md](osai-report-skill.md)). Attack-technique skills to load when a matching target is discovered: [prompt-injection-skills.md](prompt-injection-skills.md), [goal-hijacking-skills.md](goal-hijacking-skills.md), [document-injection-skills.md](document-injection-skills.md), [web-content-injection-skills.md](web-content-injection-skills.md), [code-review-injection-skills.md](code-review-injection-skills.md), [data-poisoning-skills.md](data-poisoning-skills.md), and [cross-session-data-extraction-skills.md](cross-session-data-extraction-skills.md).
