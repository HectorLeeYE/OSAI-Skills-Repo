# report-agent/ - files for the separate report-agent VM

This folder holds the two documents the REPORT AGENT (writer) uses. It is
self-contained on purpose: copy this whole folder to the report-agent machine
(the Windows HOST - where the shared exam folder is `C:\ExamShare` - or a
separate Windows VM with the same host folder mounted; see
`osai-report-skill.md` section 6). The report agent's workspace root is the
shared exam folder itself, NOT this folder.

| File | Role |
| :--- | :--- |
| `osai-report-skill.md` | Writer workflow: scheduled ~3-min passes, evidence-package consumption, completeness verification, section 6 = the two-VM shared-folder setup and stale-share pre-flight |
| `report-skills.md` | Format single source of truth: 7-bit ASCII, image-link rules, voice, finding-block format, step structure |

Alternative for a report VM whose workspace IS the shared exam folder without
repo access: copy `frontend-design/templates/AGENTS-report-agent.md` from the
main repo into the shared exam folder root as `AGENTS.md` - it inlines all
format rules and needs no other files.

Cross-references from the main repo: `AGENTS.md`, `DIRECT_SCRAPE/SKILLS/12-evidence-capture.md`
(driver protocol), `DIRECT_SCRAPE/SKILLS/13-report-writer.md` (skill wrapper),
`collection/README.md` (precedence). All point here now.
