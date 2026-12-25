# collection/ - OSAI exam phase skills (canonical operational set)

Phase-titled operational skills for the OSAI exam driver agent. These are the
quick-reference layer: defaults, decision rules, stealth rules, and phase exit
criteria. Technique depth lives in `DIRECT_SCRAPE/SKILLS/`.

## Files

| File | Phase / role |
| :--- | :--- |
| `reconnaissance.md` | Phase 1 - host/port/web/AI-endpoint recon, default tool flags, surface classification, exit criteria |
| (no Phase 2 file by design) | Phase 2 - exploitation / initial access: choose the technique skill via the skill 00 section 8 matrix (`DIRECT_SCRAPE/SKILLS/` 03-11) |
| `priv-esc.md` | Phase 3 - privilege escalation: AI-layer, traditional host (Linux/Windows), domain/AD + mandatory flag checkpoint |
| `pivoting.md` | Phase 4 - tunnels (chisel/ssh/socat/ligolo/Sliver), proxychains discipline, lateral movement |
| `c2-sliver.md` | Supporting - minimal Sliver C2 (listener, beacon/session generation, beacon->session) |
| `payload-zero-loader.md` | Supporting - zero-loader packing of Sliver shellcode across the two machines (Kali + Windows dev VM) |
| `tools-locations.md` | OPERATOR-FILLED - fixed tool paths; the agent must not download tools during the exam |
| `tools-to-install.txt` | Provisioning + fallback installer list (LLM-parseable `name | command | notes` lines). Pre-exam: run once. Exam-day: use ONLY to install a tool that is missing - never to reinstall/update present tools (tools-locations.md AGENT RULE) |

## Precedence (resolves any conflict between documents)

1. Repo-root `AGENTS.md` - protocol, mode selection, evidence rules, hard exam
   rules. Highest authority for process.
2. `collection/` (this folder) - phase orchestration, tool defaults, and
   C2/payload-packing command invocation. Canonical for tool commands.
3. `DIRECT_SCRAPE/SKILLS/` (00-13) - technique depth per target type
   (attack methodology). Skill 00 section 7 defines the canonical placeholder
   tokens used everywhere; section 8 is the selection matrix.
4. `reference/` - legacy tool notes, SUPERSEDED by `collection/c2-sliver.md`
   and `collection/payload-zero-loader.md` for C2/packing.
5. `Archive/` - legacy drafts, not exam-facing.

If two documents disagree on a command, the higher number in this list loses.

## Suggested loading order (driver)

1. Resident: `AGENTS.md` + skill 00 + skill 12 (evidence protocol) +
   `collection/tools-locations.md` (once filled in).
2. Per phase: load the matching `collection/` phase skill, then ONE technique
   skill from `DIRECT_SCRAPE/SKILLS/` per the skill 00 section 8 matrix.
3. Supporting skills (`c2-sliver.md`, `payload-zero-loader.md`) load when C2
   or payload packing is needed.

## Conventions

- No hardcoded lab IPs/hostnames anywhere in this folder - canonical tokens
  only (skill 00 section 7): `<T1_IP>`, `<ATTACKER_IP>`, `<KALI_OSAI_IP>`,
  `<KALI_LOCAL_IP>`, `<PORT>`, `<DOMAIN>`, `<USER>`, `<PASSWORD>`, role tokens.
- Product default ports may be written literally (22, 80, 443, 3389, 5985,
  5986, 8888 Sliver mTLS, 8443 zero-loader staging).
- Exam aim: maintain stealth AND capture all flags - every phase skill carries
  stealth rules and points at the mandatory flag checkpoint (skill 12
  section 6) after every privilege change or objective.
- Exam rules (skill 00 section 4): open-book and AI tools are allowed, but NO
  denial-of-service/availability attacks, and NEVER attack the exam
  infrastructure or the control panel itself.

## Exam loop, time budget & reporting (OSAI)

Loop per target until its objectives are done:

```text
reconnaissance.md -> exploitation via the matching DIRECT_SCRAPE technique skill (skill 00 section 8 matrix)
-> priv-esc.md -> pivoting.md -> reconnaissance.md again on newly reachable hosts
```

Repeat across targets; re-rank targets after every new credential, route, or
privilege boundary (AGENTS.md Examination Workflow).

Time budget (24h proctored lab window; pass at 75/100 - skill 00 section 3):

1. Hour 0-1: read the exam control panel FIRST (machine list, per-machine proof
   type, point values - skill 00 section 3), pick the first chain, start recon,
   screenshot from minute one, log every prompt/response pair as you go.
2. Re-check the clock against remaining objectives every hour.
3. Reserve the last 2-3 lab hours for evidence completion only: flags.txt
   cross-check, flag-shot screenshot verification, ledger completion. There is NO
   return to the lab after the window ends (skill 00 section 1).
4. The 24h reporting window follows immediately. The report agent
   (13-report-writer.md, on its own schedule) consumes the evidence package
   from the shared exam root - keep the driver-side evidence complete and
   current throughout (skill 12); the operator edits and submits report.md
   and flags manually.
