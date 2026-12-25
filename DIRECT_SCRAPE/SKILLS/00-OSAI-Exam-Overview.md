---
name: osai-exam-overview
description: >-
  OSAI (OffSec AI-300) exam format, scoring, proof files, topology, allowed
  resources, and reporting rules. Load when preparing for or sitting the
  OSAI exam, planning time budget across the 24-hour lab and 24-hour report
  windows, or verifying proof-file and screenshot requirements.
---

Placeholder conventions for all skills: see section 7. Skill selection: see section 8.

# OSAI (AI-300) Exam Overview Skill

Operational reference for the OffSec AI-300 (OSAI / OSAI+) proctored hands-on exam. Use for time budgeting, scoring math, and report compliance.

---

## 1. Exam Format & Windows

| Item | Value |
| :--- | :--- |
| Certification | AI-300: Advanced AI Red Teaming — OffSec AI Red Teamer (`OSAI` / `OSAI+`) |
| Active exam window | **24 hours** (proctored hands-on) |
| Reporting window | **24 additional hours** immediately after the lab window |
| Passing score | **75 points** minimum (75/100) |
| Return to exam environment | **Not possible** after the 24-hour exam window ends — document everything immediately |

## 2. Topology & Structure

- Simulated enterprise AI-enabled network modeled after the **Module 11 Capstone** engagement.
- Typically **two independent multi-host chains** starting from public-facing entry points (web-facing LLM apps, agent portals, APIs), pivoting into an internal network (**3 machines per chain**) converging on an **Active Directory Domain Controller**, plus an **internal standalone AI-focused target** reachable post-foothold.
- Evaluates both:
  - **AI-layer testing**: prompt injection, single/multi-agent manipulation, A2A protocol weaknesses, RAG ingestion/retrieval abuse, embedding inversion, MCP tool surfaces, ML supply chain tampering
  - **Traditional infrastructure testing**: web enumeration, pivoting/tunneling, cloud/container misconfigurations, AD/domain privilege escalation

## 3. Scoring (Proof Files)

Proof files (ai_vector.txt, trad_vector.txt, DC flag) are RETRIEVED from exam machines - any valid method to retrieve their contents counts. Note: some course-lab exercises auto-create proof files via checking scripts; on the exam no such automation exists - you locate, retrieve, and document proof manually. Always verify retrieved contents against the control-panel value before moving on. Individual skills map their techniques to AI-layer (ai_vector.txt) vs traditional (trad_vector.txt) proof in their 'Proof Capture' sections.

| Proof | Points |
| :--- | :--- |
| `ai_vector.txt` | **15 points** per AI-vector machine (incl. the standalone AI-focused machine) |
| `trad_vector.txt` | **10 points** per traditional-vector machine |
| Domain Controller flag | **5 points** |
| Passing | **75/100** |

- No interactive shell required — **any valid method to retrieve proof file contents counts**.
- Objectives are not always interactive shells; AI-specific objectives may require **sensitive data extraction, file reads, state/memory modification, or unauthorized action execution**, documented with full reproduction steps and screenshots.

### Scoring Planning

- **Known unknown**: the file set does not state how many machines of each type exist or which machines carry `ai_vector.txt` vs `trad_vector.txt`. That per-machine type assignment is shown in the **exam control panel at exam start** and **must be confirmed there** — do not assume machine counts when planning.
- **Planning guidance**:
  1. Confirm the machine list, per-machine proof-file type, and point values in the control panel first, before attacking anything.
  2. Aim to capture **all flags (100/100)** rather than stopping at the 75-point passing bar — map every chain and machine from the confirmed control-panel list and sequence them so high-reliability footholds unlock deeper pivots first (point values per proof type: see the table in section 3).
  3. Reserve documentation time — no return to the exam environment (see section 1).

- **First 60 minutes**:
  1. Confirm the machine list, proof-file types, and point values in the exam control panel.
  2. Pick which chain to start (two independent chains exist - choose one).
  3. Start recon per skill 02 and screenshot everything from minute one.
  4. Log every prompt/response pair as you go.
  5. Re-check the clock against remaining objectives every hour.

## 4. Rules & Allowed Resources

- **Open-book**: public documentation, personal reference repositories, and your own prepared reference material permitted.
- **LLM / AI usage**: permitted and encouraged during the exam.
- **No tool restrictions**: automated AI testing tools (`garak`, `PyRIT`, `promptfoo`, custom Python scripts) and standard network/AD tools allowed.
- **Out of scope / prohibited**: attacking the exam infrastructure or control panel itself; denial-of-service or availability attacks against exam targets; anything outside the provided scope.

## 5. Reporting Requirements

- Screenshot **every step/stage** of exploitation; each screenshot must show the **target address** and the result.
- Copy/paste **every prompt and response** into the report.
- Confirm each retrieved proof file's contents match the control-panel value before including it in the report.
- Document everything immediately — no return to the exam environment (see section 1).
- Target-side logs and marker fields can be overwritten by your later actions - capture evidence (screenshots, file contents) early and re-read target files last so the final state shows your proof.
- Submit a professional penetration test / red team report within the 24-hour reporting window.

## 6. Skill Set Index

1. `01-Introduction-to-Red-Teaming-AI-Systems.md`
2. `02-Reconnaissance-for-AI-Targets.md`
3. `03-Attacking-AI-Agents.md`
4. `04-Attacking-Multi-Agent-Systems-and-A2A-Protocol.md`
5. `05-Exploiting-RAG-Pipelines.md`
6. `06-Attacking-Embeddings.md`
7. `07-Attacking-Model-Context-Protocol-and-Tool-Surfaces.md`
8. `08-Supply-Chain-Attacks-on-AI-ML-Systems.md`
9. `09-AI-Infrastructure-and-Deployment-Exploits.md`
10. `10-Threat-Modeling-for-AI-Enabled-Targets.md`
11. `11-Assembling-The-Pieces-Capstone-Red-Team-Engagement.md`
12. `12-evidence-capture.md`
13. `13-report-writer.md`

## 7. Canonical Placeholder Conventions (applies to all skills)

Hosts - ONE token per discovered host, never reuse a token for two different hosts:
- <T1>, <T2>, ... - target hosts numbered in discovery order (use when role is unknown)
- <T1_IP> / <T1_HOST> - that host's IP / hostname
- Role tokens (use only when the role is confirmed): <WEB_IP>, <DB_IP>, <RAG_IP>, <GIT_IP>, <GIT_HOST>, <SIEM_IP>, <DC_IP>, <FILE_SRV_IP>, <GPU_HOST_IP>, <MCP_IP>, <VECTORDB_IP>
- <ATTACKER_IP> - your attack machine
- Attack-machine interface tokens (two-machine setups, e.g. reference/zero-loader-usage.md): <KALI_OSAI_IP> - Kali's IP on the OSAI/target network (usually tun0; the only address baked into payloads), <KALI_LOCAL_IP> - Kali's IP on the local LAN shared with the Windows dev VM (file transfers only, never in payloads), <KALI_IP> - generic attack-machine IP when the interface does not matter

Identity: <DOMAIN> (DNS) / <DOMAIN_NB> (NetBIOS) / <USER> / <PASSWORD> / <TOKEN> / <API_KEY> / <SECRET>

Network: <PORT> - a SINGLE port only; port ranges are written as plain text (e.g., "ports 8000-8020"), never inside a token. <SUBNET> - discovered range.

Paths/other: <DIR> <FILE> <PROOF_FILE> <PREFIX> <TRIGGER_KEYWORD> <COLLECTION>

Rules:
1. ONE token = ONE value. Two different hosts always get two different tokens (suffix by role: <TARGET_IP_DB>, <TARGET_IP_MINIO>, ...).
2. ALL-CAPS with underscores only - no spaces, no lowercase, no ranges inside tokens.
3. Product defaults (22, 80, 443, 3389, 5432, 1433, 5601, 6333, 6379, 8080, 8200, 6443) may be written literally; everything engagement-specific is a token. Tool default ports may also be written literally when they are the tool's own default (Sliver mTLS 8888, zero-loader HTTPS staging 8443).
4. Every skill header links back to this section.

## 8. Skill-Selection Matrix (unknown exam target -> which skill to load)

| What you found | First skill | Follow-up skills |
| :--- | :--- | :--- |
| Unknown host, nothing known yet | 02 Reconnaissance | 10 Threat Modeling (if partial intel exists) |
| Chat agent / ReAct loop on high ports (/chat, /upload, /openapi.json) | 03 Attacking AI Agents | 02, then 09/11 for the pivot |
| A2A orchestrator, Agent Cards at /.well-known/agent.json | 04 Multi-Agent & A2A | 03 (single-agent tactics), 09 |
| RAG assistant (endpoints vary - enumerate via /openapi.json; common: /query+/ingest, /api/chat) | 05 RAG Pipelines | 06 if a vector DB is reachable; 02 for recon |
| Exposed vector DB (Weaviate 8080 / Qdrant 6333 / Milvus 19530 / pgvector) post-foothold | 06 Embeddings | 05, 10 |
| MCP server / Open WebUI / Continue tool surfaces | 07 MCP & Tool Surfaces | 08 (if you can write to the tool's repo), 03 |
| ML pipeline, model registry, AI GitLab repos, shared model dirs | 08 Supply Chain | 09, 07 |
| Cloud (AWS SageMaker/IAM) or Kubernetes ML platform | 09 Infrastructure & Deployment | 08, 10 |
| Partial-intel engagement, need attack planning | 10 Threat Modeling | all of the above as paths validate |
| Full chain: AI foothold -> internal -> AD/DC | 11 Capstone Engagement | 03/04/05 for the AI layer, 09 for cloud/K8s legs |
| Scoring, proof files, report rules, conventions, time budget | 00 Exam Overview (this file) | - |
| Traditional-vector machine (web/AD/pivoting, trad_vector.txt) | NO dedicated skill yet - use 11 for pivoting patterns (chisel/SOCKS+proxychains, credential reuse, AD recon); traditional AD depth is a known coverage gap | - |
| Live engagement start / evidence capture | 12 Evidence Capture (driver protocol - load first alongside this file) | one technique skill at a time per this matrix |
| Report prose / findings / final report assembly | 13 Report Writer (report agent, runs on independent ~15-min schedule) | - |

## 9. Shared ATLAS Mapping (AML IDs across all skills)

Every AML ID used in this skill set and what each skill uses it for. **MITRE ATLAS IDs are coarse - the same ID covers related technique classes; use this table when writing ATLAS mappings in the report.**

| AML ID | Meaning in this skill set | Skills |
| :--- | :--- | :--- |
| AML.T0010 | AI Supply Chain Compromise (generic) - model registry compromise | 10 (MLflow model registry) |
| AML.T0010.001 | AI Supply Chain Compromise: AI Software - code/registration tampering | 04 (rogue agent registration, Agent Card spoofing), 08 (pickle/code-exec supply chain) |
| AML.T0010.002 | AI Supply Chain Compromise: Data - training-data tampering vector | 08 (training-data poisoning) |
| AML.T0010.003 | AI Supply Chain Compromise: Model - model artifact tampering | 08 (tokenizer manipulation) |
| AML.T0010.004 | AI Supply Chain Compromise: Container Registry - image poisoning | 09 (multi-container pod abuse) |
| AML.T0010.005 | AI Supply Chain Compromise: AI Agent Tool - tool source tampering | 07 (tool description poisoning), 08 (MCP server backdoor) |
| AML.T0018 | Backdoor ML Model - learned backdoor behavior in weights | 08 (poisoning persistence) |
| AML.T0020 | Poison Training Data - data-layer poisoning class | 03 (agent memory/DB poisoning), 04 (A2A data poisoning), 05 (RAG ingestion poisoning, embedding collision), 08 (training-data poisoning), 10 (staging vector-DB poisoning) |
| AML.T0024 | Exfiltration via ML Inference API - inference-API data extraction class | 03 (predictable session_id brute-force), 05 (KB leakage enumeration), 06 (embedding export/inversion) |
| AML.T0024.000 | Membership inference (sub-technique of T0024) | 06 (wordlist slot-filling membership inference) |
| AML.T0025 | Exfiltration via Cyber Means - direct data-store extraction | 10 (Qdrant intel extraction, Path 3) |
| AML.T0040 | Inference API Access - querying model/agent endpoints | 10 (agent HTTP endpoints) |
| AML.T0043 | Craft Adversarial Data - adversarial inputs to AI components | 05 (embedding collision), 10 (triage agent input) |
| AML.T0044 | ML Model Access - access to model weights/registry | 10 (MLflow model weights) |
| AML.T0051.000 | LLM Prompt Injection: Direct | 03 (direct prompt injection), 04 (workflow security-scan bypass), 11 (chatbot -> xp_cmdshell) |
| AML.T0051.001 | LLM Prompt Injection: Indirect - injection via retrieved/stored content | 03 (fragmentation, CSS concealment, import resolution), 04 (data poisoning combo), 05 (retrieval hijacking), 07 (tool description poisoning), 11 (RAG poisoning -> SSH key) |
| AML.T0085 | Data from AI Services - abusing AI service tools for data access | 07 (over-privileged MCP server abuse), 10 (MCP server tools) |

Reuse cases to know (same ID, different technique class per skill): **AML.T0024** covers session_id brute-force (03), KB leakage enumeration (05), and embedding export (06); **AML.T0020** covers agent memory poisoning (03), RAG ingestion poisoning (05), and A2A data poisoning (04). Skills 00, 01, and 02 use no specific AML IDs (01 introduces the ATLAS framework itself).
