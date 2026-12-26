# tools-locations - fixed tool paths for the exam agent

**OPERATOR: fill in the Location column with the paths of your already
downloaded/installed tools on Kali (and the Windows dev VM) BEFORE the exam.
Delete the EXAMPLE rows once real paths are pasted.**

**Pre-exam flow**: 1) run `collection/tools-to-install.txt` once on Kali (an LLM
parses and installs it - PRE-EXAM ONLY), 2) fill in this file's paths,
3) run the verification checklist at the bottom.

---

## AGENT RULE (binding during the exam)

1. Use ONLY the tools at the locations listed below. These are your fixed,
   tested versions.
2. NEVER reinstall, update, upgrade, or replace a tool that is ALREADY
   PRESENT (check with `command -v <name>` or the listed path first). Version
   drift mid-engagement is a risk: if a present tool misbehaves, log it in
   the activity log and pause to ask the operator (Pause Policy, AGENTS.md)
   before changing anything.
3. If a needed tool is MISSING (not on PATH, listed path absent, or the row
   still shows `<PASTE_PATH>`/`<PASTE_DIR>`), you MAY install it - use exactly
   the install command for that tool from `collection/tools-to-install.txt`
   (the canonical installer list; it is also the pre-exam provisioning
   list). Record the install + resulting path in the activity log; the
   operator updates this file. Do not improvise other install methods.
4. If a tool exists at a different path than listed, prefer the listed path
   and tell the operator about the mismatch in the activity log.
5. Wordlists: `<WORDLIST>` = your general web wordlist (SecLists row below);
   `<WORDLIST_AI_ENDPOINTS>` = the repo's `wordlists/ai-endpoints.txt`
   (AI endpoint wordlist).

## Kali tools

| Tool | Location on Kali | Notes |
| :--- | :--- | :--- |
| nmap | `<PASTE_PATH>` | EXAMPLE row - replace: `/usr/bin/nmap` |
| masscan | `<PASTE_PATH>` | optional, loud - recon phase only |
| ffuf | `<PASTE_PATH>` | web/AI endpoint fuzzing |
| feroxbuster | `<PASTE_PATH>` | alternative fuzzer |
| gobuster | `<PASTE_PATH>` | alternative fuzzer |
| wordlists (SecLists etc.) | `<PASTE_DIR>` | plus repo `wordlists/ai-endpoints.txt` |
| chisel | `<PASTE_PATH>` | reverse SOCKS tunnels (pivoting) |
| ligolo-ng | `<PASTE_PATH>` | tun-based pivoting (agent + proxy) |
| proxychains | `<PASTE_PATH>` | configs: `/etc/proxychains_<PURPOSE>.conf` |
| netexec | `<PASTE_PATH>` | `netexec` is the crackmapexec rename - binary name is `netexec`. POST-AUTH enumeration only (--shares etc.); credential SPRAYING goes through credspray |
| credspray | `<PASTE_PATH>` | credential spray/validation wrapper around nxc (strikoder/CredSpray); install via tools-to-install.txt. THE tool for spraying - see collection/pivoting.md section 3 |
| responder | `<PASTE_PATH>` | NetNTLMv2 capture on Kali (MSSQL auth coercion, RFI->SMB); see collection/priv-esc.md service notes |
| mssqlpwner | `<PASTE_PATH>` | MSSQL enumeration, linked servers, pass-the-hash (pipx) |
| rubeus | `<PASTE_PATH>` | Windows PE staged on Kali; run on targets via Sliver execute-assembly - RBCD fallback (collection/priv-esc.md) |
| impacket scripts | `<PASTE_DIR>` | mssqlclient, GetUserSPNs, secretsdump etc. |
| bloodhound (+ data collectors) | `<PASTE_PATH>` | AD recon (priv-esc track C) |
| sliver client | `<PASTE_PATH>` | C2 console - see collection/c2-sliver.md |
| garak | `<PASTE_PATH>` | LLM vulnerability scanner (allowed by exam rules) |
| PyRIT | `<PASTE_PATH>` | AI red-team automation (allowed) |
| promptfoo | `<PASTE_PATH>` | prompt-injection eval (allowed) |
| mimikatz | `<PASTE_PATH>` | credential dumping (use sparingly - loud) |
| procdump64.exe | `<PASTE_PATH>` | process memory dumps (signed Sysinternals) |
| openssl | `<PASTE_PATH>` | HTTPS staging certs (payload-zero-loader) |
| for-osep repo (your OSEP toolkit: HectorLeeYE/for-osep) | `<PASTE_PATH>` | REFERENCE + SOURCE ONLY. Prebuilt buffers (test/), payload.b64 and any precompiled artifacts are likely AV-signatured - never run them raw on exam targets. Rebuild from source (mcs/csc) with fresh keys, or pack via collection/payload-zero-loader.md. `dropAV.ps1` disables Defender: NEVER run on exam targets without operator approval AND a documented restore step (AGENTS.md: avoid destructive actions) |
| other: `<TOOL>` | `<PASTE_PATH>` | `<NOTES>` |

## Windows dev VM (payload building only - never on the OSAI network)

| Tool | Location on Windows dev VM | Notes |
| :--- | :--- | :--- |
| zero-loader repo | `<PASTE_PATH>` | e.g. clone root containing `Encrypt.py`, `build.bat` |
| Visual Studio 2022 (MSVC + ml64) | `<PASTE_PATH>` | `build.bat` auto-detects the Community vcvars64 path |
| Python 3.x | `<PASTE_PATH>` | runs `Encrypt.py`, `Mutate.py` |
| scp/ssh client | `<PASTE_PATH>` | artifact transfer to Kali over the LAN |

## Verify before exam day (operator)

- [ ] Every `<PASTE_PATH>` above replaced with a real, tested path.
- [ ] Each tool launched once from its listed path (version check).
- [ ] Clock synced (`timedatectl` shows NTP active) - `flags.txt` timestamps
  come from Kali `date`.
- [ ] Exam VPN: connect with the OffSec-provided `.ovpn`
  (`sudo openvpn <config>.ovpn`), confirm `tun0` up and `<KALI_OSAI_IP>` answers;
  DNS resolves internal exam names.
- [ ] Firewall: inbound allowed on Kali for the ports payloads/targets need -
  8888 (Sliver mTLS), 8443 (zero-loader staging), your chisel/ligolo ports,
  and any `nc` listener ports you plan (`sudo ufw status`; allow or disable).
- [ ] `flameshot screen -p /tmp/test.png` produces a non-empty PNG (evidence
  protocol depends on it).
- [ ] tmux session for the exam agent running: `tmux new -s osai-agent`
  (matches `targets.txt` `tmux_target = osai-agent:0.0` for nudges).
- [ ] Dashboard up: `docker compose up` in `frontend-design/` on the Windows
  host against the shared folder; collector daemon
  (`kali-collector.py --targets ./targets.txt`) running in a separate Kali
  terminal; pre-flight check passes.
- [ ] Shared folder location recorded in `collection/tools-to-install.txt`
  section 0 (HOST_SHARED_DIR / VMWARE_SHARE_NAME / KALI_SHARED_MOUNT), the
  Kali mount verified (`ls /mnt/hgfs/<SHARE_NAME>`), dashboard `.env` on the
  Windows host has `HOST_SHARED_DIR=<HOST_SHARED_DIR>`, and `targets.txt`
  `[PATHS]` in the shared root points at `<KALI_SHARED_MOUNT>`.
- [ ] Shared folder visible to the report agent: on the Windows host it is the
  HOST_SHARED_DIR already; on a separate report-agent VM, the same host folder
  mounted there (report-agent/osai-report-skill.md section 6). Report agent's
  scheduled ~3-min task created on that machine, with
  `frontend-design/templates/AGENTS-report-agent.md` copied to the shared
  folder root as `AGENTS.md` (or report-agent/*.md used if the repo is present).
- [ ] sliver console starts; mtls listener starts; a test beacon generates.
- [ ] zero-loader builds a test EXE on the dev VM (Encrypt.py + build.bat).
- [ ] scp works in both directions between Kali and the dev VM over the LAN.
- [ ] Exam portal credentials handy; control panel checked at exam start
  (machine list, proof types, point values - skill 00 section 3); report
  toolchain ready on the operator machine (pandoc + Eisvogel template, or
  your chosen PDF path - report-agent/report-skills.md references Eisvogel/Pandoc).
