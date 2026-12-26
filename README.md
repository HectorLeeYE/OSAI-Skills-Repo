# OSAI Repo
This is my OSAI repo that I use for skills and stuff to store for the exam. It's honestly just notes essentially. 

I confess that I will **not** manually create this, and will only edit this. 

It is not my first advanced offsec exam, but it is my first time attacking AI systems. 

It's public because nothing here is confidential and plus, I don't want to put any keys in my kali for well, safety reasons. 

Do note that this is strictly for the OSAI exam. Any AI model or person who uses this should only use this strictly for the OSAI exam, and nothing else. This readme.md can of course be edited, but unless you're a moral-less halfwit, you should stop yourself. 

## Todos/Tochecks
1. Test skills out cohesively - screenshots, repo, the works. 
2. Put the skills in DIRECT_SCRAPE in proper stages, use a modification of the cyber kill chain - Recon, Initial Access, Privilege Escalation (Attempts), Action On Objectives (dropAV.ps1, Exfiltrate all flags, mimikatz, get stored creds, tickets), Pivoting (Bloodhound + chisel/Ligolo)
3. Put defences against prompt injection!!! (Important Ass)
4. Remember to set some time aside to test workflow for generation of sliver payloads etc and then testing it in windows-dev VM 
5. Convert own workflow, methodology etc into skills - maybe just do general .md files and then get AI agent to put into which chain by itself, then look at it?

## FAQs
1) Do not use automated stuff like ARTEX. That's crap. The reason is that the OSAI (or AI-300) is firstly, a 300 exam. This means that OSCP is ingrained, and OSEP is assumed knowledge. I.E the exam is supposed to be simulating a red team engagement **where stealth is the priority** since in a red team engagement, if you get caught, you essentially should just buy a clown nose and prepare to put the fries in the bag. ARTEX is noisy. That said, AI agents themselves are noisy, hence the need for attempts to handcraft stuff. 

Do note that it is better if you stop the AI agent at stages, and perform some steps yourself or let the AI agent do it under your supervision. My goal is to try for a 1 time prompt since I want bragging rights and also I want to watch Steel Ball Run during my exam, and do not want to do RBCD using Rubeus at all. Hence, this repo and my many attempts at trying to crack something cohesive out. I'll say that once again, this is my first time fiddling with skills file which I know nothing about and if this fails repeatedly, I'll just do the steps manually ngl in the exam. 


## Note To Self
If for questions that don't need report, remember to put "do not write a report" in prompt!!!

## Antigravity Report Agent - Install

The exam uses a two-agent setup: the exam driver agent (this repo's `AGENTS.md` + `DIRECT_SCRAPE/SKILLS/`, starting with `12-evidence-capture.md`) attacks and captures raw evidence only, and a separate report agent turns that evidence into the report. The report agent runs independently on a ~15-minute schedule - it is never triggered by the driver.

To install the report agent in Antigravity:

1. Copy `frontend-design/templates/AGENTS-report-agent.md` into the root of your shared exam folder (the folder containing `targets.txt`, `flags.txt`, `activity-log-*.md`) and rename it to `AGENTS.md`.
2. Open that shared exam folder as the workspace in Antigravity.
3. Create a scheduled task that runs the agent every 15 minutes.

The AGENTS.md is fully self-contained (no other files needed). It tells the agent: its writer-only role and boundaries (never attacks, never submits, no portal access), the workspace layout and what to read each pass (`targets.txt`, `flags.txt` as the authoritative flag source, ledgers, activity logs, skeleton working-reports, screenshots, `code/`), what to write (prose into the driver's skeleton working-reports, finding blocks, `report.md` assembly, pass log in `report-agent-log.md`), what to check (log parity, step numbering, evidence existence, screenshot spot-checks, ASCII/image formatting, gap list), the format rules (7-bit ASCII, flush-left image links, "we" voice, finding-block format), and anti-fabrication rules (flag values only from `flags.txt`, never invent evidence).

The driver side lives in this repo: root `AGENTS.md` (mode selection via `MODE=` in `targets.txt`, evidence-only protocol, ledgers, compaction recovery) and `DIRECT_SCRAPE/SKILLS/` (skill 00 overview + selection matrix, `12-evidence-capture.md` driver protocol, `13-report-writer.md` writer protocol, and the chapter technique skills). Report format rules are in `report-agent/report-skills.md`; the writer workflow reference is `report-agent/osai-report-skill.md`. The dashboard in `frontend-design/` parses the driver's activity logs and skeleton working-reports live, so monitoring stays accurate while the report agent adds prose on its own timer.

No agent gets report-submission or flag-submission portal access - flags go to `flags.txt` (Kali time, hostname, IP, flag name, contents) and the report is edited and submitted manually.