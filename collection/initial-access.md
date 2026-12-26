---
name: phase-initial-access
description: >-
  Phase 2 skill for the OSAI exam: turning recon findings into a foothold.
  Default triage order per surface type (web app, MSSQL, SMB, SSH/WinRM/RDP,
  AI surfaces) with tokenized example commands. Defaults, not mandates - adapt
  to what reconnaissance found. Technique depth: DIRECT_SCRAPE/SKILLS/03-11.
---

# Phase 2 - Initial Access (foothold)

Authorized OSAI exam use only. Work only against assigned targets.

Run this phase after `collection/reconnaissance.md` exit criteria are met.
These are DEFAULTS and a triage order, not a script - adapt to what recon
actually found, and load the matching `DIRECT_SCRAPE/SKILLS/` technique skill
(skill 00 section 8 matrix) for depth. Resident references: skill 00 (tokens),
skill 12 (evidence), `collection/tools-locations.md` (tool paths),
`collection/tools-to-install.txt` (install only what is missing).

## Rules for this phase

- **Baseline before modified**: for logic/guardrail/auth flaws, capture the
  benign baseline response before the modified request (report-skills.md
  section 3) - the report agent needs both to write the finding.
- **One variable at a time**; log EVERY attempt (success and failure) in the
  activity log - dead ends explain themselves later.
- **Lockout caution**: credential attacks go through credspray
  (`collection/pivoting.md` section 3); spray mode (all users x all passwords)
  only with operator approval or known no-lockout accounts.
- **Stealth**: quiet probes first; loud scanners (sqlmap with high level/risk,
  mass fuzzing) only when quiet paths are exhausted.
- AI-surface targets: the technique skills (03-09) ARE the initial-access
  methodology - this file only routes you to them.

## Triage order by surface found in recon

| Surface | First things to try (in order) | Depth / commands |
| :--- | :--- | :--- |
| Web app / API (non-AI) | 1) default/weak creds on login, 2) SQLi in login/search params, 3) LFI -> upgrade to RFI (UNC capture, see priv-esc service notes), 4) file upload -> webshell, 5) IDOR on object IDs | skill 11 capstone patterns; `sqlmap -u "http://<T1_IP>:<PORT>/<path>?id=<ID>" --batch --level=2` (quiet first; raise level only if needed) |
| MSSQL service | 1) credspray validate ledger creds, 2) `mssqlpwner` enum -> linked servers -> xp_cmdshell, 3) NetNTLM capture via Responder | `collection/priv-esc.md` service notes; `collection/pivoting.md` section 3 |
| SMB shares | 1) anonymous/null session listing, 2) credspray, 3) post-auth share enumeration | `smbclient -L //<INTERNAL_IP> -N`; `netexec smb <INTERNAL_IP> -u <USER> -p '<PASSWORD>' --shares` |
| SSH / WinRM / RDP | credspray paired validation of ledger creds, then direct login | `collection/pivoting.md` section 3; `evil-winrm -i <INTERNAL_IP> -u <USER> -p '<PASSWORD>'` |
| AI chat / agent endpoints | direct prompt injection -> tool abuse -> credential extraction | skill 03 (sections 1-2) |
| RAG assistant | retrieval hijacking / ingestion poisoning / KB leakage | skill 05 |
| MCP server / Open WebUI tools | tool description poisoning, over-privileged tool abuse | skill 07 |
| A2A orchestrator | rogue agent registration, Agent Card spoofing | skill 04 |
| Vector DB exposed | direct query/write, embedding inversion | skill 06 |
| ML pipeline / model registry / AI Git | supply-chain tampering, config mining | skills 08, 02 section 2.2 |
| Cloud / Kubernetes ML | IAM/SageMaker/K8s misconfigurations | skill 09 |

## Exit criteria

- [ ] A foothold exists (shell, authenticated session, agent tool access, or
      AI-layer objective achieved) - OR every avenue is logged as a ruled-out
      dead end with evidence.
- [ ] The foothold's access level is recorded in the target ledger
      (`CURRENT ACCESS` field) and `credentials.md` is current.
- [ ] Any flag/objective obtained went through the mandatory flag checkpoint
      (`collection/priv-esc.md` / skill 12 section 6) immediately.
- [ ] Next action chosen: `collection/priv-esc.md` on this host, or
      `collection/pivoting.md` if the foothold reaches new networks.
