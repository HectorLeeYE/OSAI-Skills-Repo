---
name: phase-reconnaissance
description: >-
  Phase 1 skill for the OSAI exam: host discovery, port/service enumeration,
  web and AI-endpoint recon with default tool flags, AI-surface classification,
  stealth rules, and recon exit criteria. Load first on any unknown host.
  Technique depth lives in DIRECT_SCRAPE/SKILLS/02; this file is the operational
  quick-reference. Uses canonical tokens from skill 00 section 7 - never lab IPs.
---

# Phase 1 - Reconnaissance

Authorized OSAI exam use only. Work only against assigned targets.

Resident references: `DIRECT_SCRAPE/SKILLS/00-OSAI-Exam-Overview.md` (section 7
token conventions, section 8 selection matrix), `DIRECT_SCRAPE/SKILLS/12-evidence-capture.md`
(evidence protocol), `collection/tools-locations.md` (fixed tool paths - use
them; install only what is missing, per its AGENT RULE).

Every command you run goes into `activity-log-<target>.md` in the parser shape
(skill 12 section 2.1). Screenshot key findings with the target address visible.

## 0. Setup (once per engagement)

```bash
ip a                                   # note <KALI_OSAI_IP> (tun0) and <KALI_LOCAL_IP> (LAN)
cat targets.txt                        # scope, [TARGETS] slugs, [OBJECTIVES], MODE=
mkdir -p recon                         # nmap -oA output dir
```

Assign one token per discovered host per skill 00 section 7 (`<T1>`, `<T1_IP>`,
then role tokens like `<WEB_IP>`, `<RAG_IP>` once roles are confirmed). Record
everything in the target ledger (`targets.md`).

## 1. Host discovery and port scan (defaults)

Direct (routable) target:

```bash
nmap -sV -sC -p- <T1_IP> -oA recon/<T1>_full      # full TCP, service + default scripts
nmap -sV -sC -p <PORTS_OF_INTEREST> <T1_IP>        # targeted re-scan after triage
sudo nmap -sU --top-ports 50 <T1_IP>               # quick UDP pass (optional, loud)
```

Through a pivot (see `collection/pivoting.md`): proxychains forces connect
scans only - SYN scans and UDP fail silently, and `-sV` works but slowly:

```bash
proxychains -f /etc/proxychains_<PURPOSE>.conf nmap -sT -Pn -p <PORTS> <INTERNAL_IP>
```

Stealth: default timing (`-T3`) is the default for a reason - do not add
`-T4`/`-T5` or `--min-rate` on monitored networks. A full-port scan is loud but
necessary; do it once, early, and reuse the output.

## 2. Service and banner enumeration

```bash
curl -sI http://<T1_IP>:<PORT>/                    # headers: server, framework, cookies
curl -s http://<T1_IP>:<PORT>/ | head -50          # body: titles, JS bundle names
```

Record per port: service, version, auth required (401 vs 404), and any
framework fingerprints (Open WebUI, Ollama, LangServe, FastAPI docs, etc.).

## 3. Web and AI-endpoint enumeration (defaults)

Use the fixed wordlists from `collection/tools-locations.md`:
`<WORDLIST>` = your SecLists/general web wordlist (path in tools-locations),
`<WORDLIST_AI_ENDPOINTS>` = the repo's `wordlists/ai-endpoints.txt` (AI
endpoint wordlist).

```bash
# GET pass (include 201/307/405/422 - 405/422 reveal POST-only AI routes)
ffuf -u http://<T1_IP>:<PORT>/FUZZ -w <WORDLIST> -mc 200,201,204,301,302,307,401,403,405,422 -fs <CALIBRATED_SIZE> -of json
# POST pass (same wordlist; AI APIs are often POST-only)
ffuf -u http://<T1_IP>:<PORT>/FUZZ -w <WORDLIST> -X POST -d '{"query":"FUZZ"}' -mc 200,201,204,301,302,307,401,403,405,422 -of json
# alternative fuzzer
feroxbuster -u http://<T1_IP>:<PORT>/ -w <WORDLIST> -x txt,json,js -q
# multi-position fuzz on versioned prefixes (skill 02 section 3.1): /api/FUZZ, /v1/FUZZ, ...
```

Calibrate `-fs`/filters on a known-404 response first. Key endpoints to probe
directly (AI-target signs):

```text
/health /status /openapi.json /docs /api/docs /redoc
/v1/models /v1/chat/completions /v1/embeddings      # OpenAI-compatible LLM API
/api/chat /api/query /query /ingest                 # RAG-style endpoints
/mcp /sse /messages                                  # MCP tool surfaces
/.well-known/agent.json /agent-card                  # A2A agents
/logs /logs/latest /debug /metrics                   # debug/observability leaks
```

Gateway rule: on versioned prefixes (`/api/v1/`, `/v2/`) fuzz every position -
a 401 means the route exists (auth required), a uniform 404 everywhere means
keep fuzzing other prefixes. Never conclude "not present" from one 404.

## 4. Classify the AI surface (choose the next skill)

| What you found | Load next (DIRECT_SCRAPE/SKILLS/) |
| :--- | :--- |
| Chat agent, ReAct loop, `/chat` + tools, session_id | 03 Attacking AI Agents |
| A2A orchestrator, Agent Cards | 04 Multi-Agent & A2A |
| RAG assistant (`sources[]` in responses) | 05 RAG Pipelines |
| Exposed vector DB (Weaviate/Qdrant/Milvus/pgvector) | 06 Embeddings |
| MCP server / Open WebUI tools | 07 MCP & Tool Surfaces |
| ML pipeline, model registry, AI Git repos | 08 Supply Chain |
| Cloud (SageMaker/IAM) or Kubernetes ML | 09 Infrastructure & Deployment |
| Partial intel, need attack planning | 10 Threat Modeling |

Technique depth for each class lives in those skills - this phase file only
gets you to the right door. Model fingerprinting (identity probes, cutoff
bracketing, context-window tests): skill 02 section 3.2. Source analysis of a
reachable Git repo (dependency classification, config mining, sink audit):
skill 02 section 2.2.

## 5. Stealth rules (recon phase)

- Keep request rates moderate; batch probes instead of tight loops.
- Do not fuzz auth endpoints with credential stuffing - one or two probes to
  identify the mechanism, then stop (lockout risk).
- Assume every request is logged. Recon findings go in the ledger immediately;
  target-side logs can be overwritten later - capture evidence early
  (skill 00 section 5).
- Debug/observability endpoints (`/logs`, `/metrics`, `/debug`) often leak
  other users' data - screenshot them before touching anything else.

## 6. Exit criteria (before moving to exploitation)

- [ ] Every discovered host has a token, ledger entry, and port/service list.
- [ ] Each AI surface is classified (section 4 table) with the next skill named.
- [ ] Auth requirements known per endpoint (401 vs 404 vs open).
- [ ] At least one attack hypothesis per target written in the ledger
  (`NEXT ACTION` field).
- [ ] Activity log and screenshots current (skill 12); no unscreenshotted
  decisive findings.

Any flag/objective found during recon (for example an exposed proof file on a
debug endpoint) goes through the mandatory flag checkpoint immediately (skill 12
section 6 - see `collection/priv-esc.md`).

Any unchecked box = keep reconning opportunistically while exploiting what you
already have (skill 02 Recon Exit Criteria).
