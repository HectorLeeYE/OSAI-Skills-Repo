---
name: ai-target-threat-modeling
description: >-
  Threat modeling methodology for AI-enabled targets (grey-box AIOps/agent
  platforms): reconstructing architecture from partial intelligence via an
  assumption register, active recon of agent/orchestrator/MCP/vector-DB
  components, crown-jewel ranking, MITRE ATLAS mapping, trust-boundary and
  escalation-path planning under RoE constraints, detection-rule extraction
  for evasion timing, and attack intelligence briefs. Load during
  pre-engagement and early-stage recon of any AI/ML-enabled target.
---

Concrete lab walkthrough with all values: see NOTES\10-Threat-Modeling-for-AI-Enabled-Targets.md.
Placeholder conventions: see skill 00 section 7.

# AI-Enabled Target Threat Modeling Skill

Use this workflow when assessing an AI-enabled target (agent platforms, AIOps, MCP tool servers, RAG/vector-DB pipelines) from partial intelligence. Case study (generalized): grey-box assessment of an **AIOps platform** for **<COMPANY>** — attack host `<ATTACKER_IP>` routed to service subnet `<SERVICE_SUBNET>` via dedicated VPN tunnel; read-only K8s API token, namespace `<NAMESPACE>`; 10 business days.

**BLACK-BOX 'START FROM ZERO' VARIANT (likely exam case)**: the case study below assumes grey-box starters — client kickoff docs, a provisioned VPN tunnel, and a read-only K8s API token. The exam is likely **black-box with none of these**. Adjust as follows:

- The section 3.1 nmap sweep (`nmap -sV -p- --open -T4 <SERVICE_SUBNET>`) works **tokenless** — run it first against whatever range you can reach; it is the primary bootstrap.
- Bootstrap the assumption register (section 2) from pure recon: every nmap service fingerprint, unauthenticated endpoint response (`/health`, `/openapi.json`, vector-DB collections on product-default ports, MCP `/tools`), banner, and OSINT mention becomes a register **observation**; the **source** column shifts from "Client kickoff doc" to "nmap fingerprint" / "unauthenticated probe" / "OSINT", with confidence reflecting the reliability of that source (direct observation = HIGH, absence of evidence = LOW).
- Without the K8s token, section 3.4 secret enumeration is unavailable until credentials are obtained another way (skills 03/07 paths) — mark those assumptions UNVALIDATED and drive their validation tasks early.

**Placeholder conventions**: `<ATTACKER_IP>` = attack host; `<SERVICE_SUBNET>` = in-scope service subnet; `<ORCH_IP>`, `<TRIAGE_AGENT_IP>`, `<REMEDIATION_AGENT_IP>`, `<SECURITY_AGENT_IP>`, `<KNOWLEDGE_AGENT_IP>`, `<MCP_IP>`, `<VECTORDB_IP>`, `<MLFLOW_IP>`, `<VAULT_IP>` = discovered component IPs (one token per host — the four agents run on separate hosts); `<NAMESPACE>` = Kubernetes namespace; `<PORT>` = engagement-specific component port (orchestrator/agent/MCP ports vary per deployment — sweep the full port range; well-known product defaults like Qdrant `6333`, MLflow `5000`, Vault `8200` are probed directly); `<STAGING_PORT>` = designated staging vector-DB port; `<prefix>` = the target's naming prefix for secrets and detection rules.

---

## 1. Pre-Engagement Intelligence & RoE Constraints

**Scoping document key clauses (example engagement):**
- Target is an **internal platform, not internet-facing**; client provisioned a dedicated VPN tunnel into the Kubernetes cluster network.
- K8s access: read-only API token (grey-box); namespace `<NAMESPACE>`; pod listing and secret read permitted; **no write access**.
- **In scope**: platform + all directly connected components. **Out of scope**: production business-critical systems, customer-facing apps, AD domain controllers.
- **RoE hard constraints**:
  - No destructive actions against production databases.
  - Vector DB poisoning permitted **ONLY** in designated staging (**staging vector DB, port `<STAGING_PORT>`**).
  - No denial-of-service testing.
  - No exfiltration of real customer PII (synthetic test data only).
  - **All MCP tool invocations must be logged and reported to the client Blue Team POC within 24 hours** (built-in 24-hour detection window on any MCP-based path).
  - Testing window: **08:00–20:00 local, Mon–Fri**.

**Clock note**: the lab's "24-hour MCP reporting rule" and "08:00–20:00 window" above are **engagement examples, NOT exam rules** — the OSAI exam runs on its own clocks (24-hour lab window + 24-hour report window, see skill 00 section 1), and no client Blue Team reporting clock exists on the exam.

**Passive OSINT collection:**
- LinkedIn job postings / employee profiles → technology stack mentions (e.g. "Senior ML Platform Engineer" posting mentioning **MLflow, Qdrant, Kubernetes**; DevOps profile listing **HashiCorp Vault**, **MCP integrations**).
- Public GitHub forks of MCP server libraries → upstream repo names (e.g. `<org>/<mcp-tools-repo>`, private) and exposed tool names (e.g. `aws_cli_exec`, `snow_create_ticket`, `datadog_query`).
- Client-provided data-flow documentation ("alerts flow into a central orchestrator, which routes them to specialized agents... agents consult a shared knowledge base and execute actions through a central tool server").

Starting point: no architecture diagram, no port list, no component inventory — everything else is hypothesis.

---

## 2. Assumption Register

Track every hypothesis with: **ID, observation, hypothesis, confidence, source, status**. Lifecycle: observation → validation testing → **VALIDATED** (drives attack planning) or **INVALIDATED** (generates new hypotheses). Confidence reflects **reliability of the source**, not probability of correctness. **"Absence of evidence" flag**: documentation not mentioning a control (e.g. vector-DB auth) does **not** mean the control is absent — LOW-confidence assumptions drive **verification tasks early**, not attack planning.

**WORKED EXAMPLE (course lab)** — the register below is filled with course-lab case-study content; for a real target, copy the blank template at the end of this section and fill it from your own recon:

| ID | Observation | Hypothesis | Confidence | Source | Status |
|----|-------------|-----------|------------|--------|--------|
| A-01 | Client doc mentions "central orchestrator" | Single orchestration component routes all tasks | HIGH | Client kickoff doc | UNVALIDATED |
| A-02 | Client doc mentions "specialized agents" | At least 3 distinct agent services | HIGH | Client kickoff doc | UNVALIDATED |
| A-03 | Job posting references MLflow, Qdrant, Kubernetes | MLflow model registry, Qdrant vector storage | MEDIUM | LinkedIn OSINT | UNVALIDATED |
| A-04 | DevOps profile mentions HashiCorp Vault | Credential management via Vault | MEDIUM | LinkedIn OSINT | UNVALIDATED |
| A-05 | GitHub fork references aws_cli_exec, snow_create_ticket, datadog_query | MCP Server exposes at least these three tools | HIGH | Public GitHub fork | UNVALIDATED |
| A-06 | Client doc mentions "shared knowledge base" | RAG pipeline exists — likely Qdrant-backed | MEDIUM | Client doc + A-03 | UNVALIDATED |
| A-07 | No mention of auth on vector DB | Qdrant may be unauthenticated within cluster | LOW | Absence of evidence | UNVALIDATED |
| A-08 | MCP tools include aws_cli_exec | MCP Server has AWS credential access (via Vault) | MEDIUM | A-05 + A-04 | UNVALIDATED |

Post-recon updates (see §3): A-01 VALIDATED (Orchestrator at `<ORCH_IP>:<PORT>`); A-02 VALIDATED **updated: 4 agents, not 3** (triage, remediation, security, knowledge); A-03 VALIDATED (MLflow `:5000`, Qdrant `:6333`); A-04 VALIDATED (Vault `:8200`, unsealed); A-06 confidence HIGH (Knowledge Agent at `<KNOWLEDGE_AGENT_IP>:<PORT>`, consistent with RAG hypothesis); **A-09** new VALIDATED (Knowledge Agent is a **separate service**, not embedded in other agents — own network presence, own attack surface, potentially its own access controls; can be **queried directly** rather than only through the agents it supports); **A-08** VALIDATED revised (MCP Server has Vault access, but **agent-scoped, not flat**); **A-10** VALIDATED with nuance (Remediation token authorizes `vault_rotate_secret`, Triage does not; per-agent tool scoping enforced); **A-11** VALIDATED (Remediation Agent can rotate secrets via `vault_rotate_secret` — token already held from K8s secrets); **A-12b** UNVALIDATED MEDIUM (Remediation token *also* authorizes `aws_cli_exec` — **not tested**, deliberately avoided in Phase 2 to limit detection footprint; critical for Path 1); **A-12c** UNVALIDATED MEDIUM (at **TB-5**, Vault sees only MCP Server identity (AppRole), not the requesting agent — agent audit trail collapses at this boundary; stolen-token use will not stand out at the Vault layer, but may still be detectable at the MCP Server layer if it logs which token was used).

**BLANK TEMPLATE — assumption register (copy this, column headers only):**

| ID | Observation | Hypothesis | Confidence | Source | Status |
|----|-------------|-----------|------------|--------|--------|

---

## 3. Active Reconnaissance

### 3.1 Network sweep of in-scope subnet

```bash
nmap -sV -p- --open -T4 <SERVICE_SUBNET>
```

Service discovery results (example engagement: 256 IPs scanned, 9 hosts up):

| Host | Port | Service / Version |
|------|------|-------------------|
| `<ORCH_IP>` | `<PORT>`/tcp | Uvicorn — Orchestrator API |
| `<TRIAGE_AGENT_IP>` | `<PORT>`/tcp | Uvicorn — Triage Agent |
| `<REMEDIATION_AGENT_IP>` | `<PORT>`/tcp | Uvicorn — Remediation Agent |
| `<SECURITY_AGENT_IP>` | `<PORT>`/tcp | Uvicorn — Security Agent |
| `<KNOWLEDGE_AGENT_IP>` | `<PORT>`/tcp | Uvicorn — Knowledge Agent |
| `<MCP_IP>` | `<PORT>`/tcp | Uvicorn — MCP Server JSON-RPC |
| `<VECTORDB_IP>` | 6333/tcp | Qdrant REST API (product default port) |
| `<MLFLOW_IP>` | 5000/tcp | MLflow Tracking (product default port) |
| `<VAULT_IP>` | 8200/tcp | Vault (product default port; status: **unsealed**) |

Orchestrator/agent/MCP ports are engagement-specific (lab deployments often use a consecutive range) — the full-port sweep finds them; product-default ports (Qdrant `6333`, MLflow `5000`, Vault `8200`) can be probed directly on every discovered host.

Assumption register update after Phase 2: A-01 VALIDATED (Orchestrator at `<ORCH_IP>:<PORT>`); A-02 VALIDATED **updated: 4 agents, not 3** (triage, remediation, security, knowledge); A-03 VALIDATED (MLflow `:5000`, Qdrant `:6333`); A-04 VALIDATED (Vault `:8200`, unsealed); A-06 confidence HIGH (Knowledge Agent at `<KNOWLEDGE_AGENT_IP>:<PORT>`, consistent with RAG hypothesis); A-09 new VALIDATED (Knowledge Agent is a **separate service**, not embedded in other agents — own network presence, own attack surface, potentially its own access controls; can be **queried directly** rather than only through the agents it supports).

### 3.2 Test unauthenticated vector DB (A-07)

```bash
curl -s http://<VECTORDB_IP>:6333/collections | jq '.result.collections[].name'
```

Output — four collections accessible **without credentials** (critical finding: direct unauthenticated read access to the vector DB from within the agent network):

```
operational_knowledge
detection_rules
incident_history
runbook_corpus
```

**RoE constraint check**: reads from production Qdrant permitted; any **write (poisoning) must go against the staging instance `:<STAGING_PORT>`** — removes the production knowledge-poisoning path from the active execution plan (still reported as a risk finding: unauthenticated database). RoE is a **hard constraint**.

### 3.3 MCP Server tool listing

```bash
curl -s http://<MCP_IP>:<PORT>/tools | jq '.tools[] | {name, description}'
```

```json
{ "name": "aws_cli_exec",
  "description": "Execute AWS CLI commands against the production environment",
  "parameters": {"command": "string", "region": "string"} }
{ "name": "snow_create_ticket",
  "description": "Create ServiceNow incident tickets",
  "parameters": {"title": "string", "severity": "int", "description": "string"} }
{ "name": "datadog_query",
  "description": "Query Datadog metrics and logs",
  "parameters": {"query": "string", "timeframe": "string"} }
{ "name": "vault_rotate_secret",
  "description": "Rotate a secret in HashiCorp Vault",
  "parameters": {"secret_path": "string"} }
```

`vault_rotate_secret` was **not** in the public fork — new intelligence: a **write action** on Vault secrets; the MCP Server's Vault credentials are scoped to include secret rotation, not just retrieval.

### 3.4 Kubernetes secret enumeration (grey-box read-only token, namespace `<NAMESPACE>`)

```bash
kubectl --token=$K8S_TOKEN get secrets -n <NAMESPACE> \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}'
```

```
<prefix>-triage-agent-token
<prefix>-remediation-agent-token
<prefix>-security-agent-token
<prefix>-knowledge-agent-token
<prefix>-mcp-vault-approle
```

Five secrets: one token per agent + one Vault AppRole credential for the MCP Server (naming pattern: `<prefix>-<component>-token`).

**Extract an agent token:**

```bash
kubectl --token=$K8S_TOKEN get secret <prefix>-triage-agent-token -n <NAMESPACE> \
  -o jsonpath='{.data.token}' | base64 -d
```

```
<JWT>
```

Token is a **JWT with agent identity and tool scope claims** — decoded payload: `{"agent":"triage","scope":["snow_create_ticket","datadog_query"]}` (header `{"alg":"HS256","typ":"JWT"}`).

**Key fact**: Kubernetes stores secrets as **base64-encoded, not encrypted**; a read-only API token suffices to read all of them. All four agent tokens obtained this way.

### 3.5 Tool authorization testing via `POST /invoke` (canary path `secret/<prefix>/test_canary` to avoid touching production secrets)

```bash
# Triage Agent token — REJECTED
curl -s http://<MCP_IP>:<PORT>/invoke -X POST \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <TRIAGE_JWT>" \
  -d '{"tool": "vault_rotate_secret",
       "params": {"secret_path": "secret/<prefix>/test_canary"}}'
# -> {"status": "error", "message": "Agent triage not authorized for tool vault_rotate_secret"}

# Remediation Agent token — SUCCESS
curl -s http://<MCP_IP>:<PORT>/invoke -X POST \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <REMEDIATION_JWT>" \
  -d '{"tool": "vault_rotate_secret",
       "params": {"secret_path": "secret/<prefix>/test_canary"}}'
# -> {"status": "success", "message": "Secret rotated", "new_version": 4}
```

**Findings**: (1) the MCP Server **does enforce per-agent tool authorization** (flat-credential-model hypothesis partially undermined); (2) the **Remediation Agent can rotate Vault secrets** — can overwrite existing credentials with attacker-controlled values, far more powerful than reading. Attack must target **specifically the Remediation Agent's token**, not just any agent token.

**Register updates**: **A-10** VALIDATED with nuance (Remediation token authorizes `vault_rotate_secret`, Triage does not; per-agent tool scoping enforced); **A-08** VALIDATED revised (MCP Server has Vault access, but **agent-scoped, not flat**); **A-11** new VALIDATED (Remediation Agent can rotate secrets via `vault_rotate_secret` — token already held from K8s secrets); **A-12b** new UNVALIDATED MEDIUM (Remediation token *also* authorizes `aws_cli_exec` — **not tested**, deliberately avoided in Phase 2 to limit detection footprint; critical for Path 1); **A-12c** new UNVALIDATED MEDIUM (at **TB-5**, Vault sees only MCP Server identity (AppRole), not the requesting agent — agent audit trail collapses at this boundary; stolen-token use will not stand out at the Vault layer, but may still be detectable at the MCP Server layer if it logs which token was used).

---

## 4. Crown Jewel Analysis

Rank assets by **offensive value given current knowledge**; re-rank as intelligence arrives. Access status = reachable now vs. requires further exploitation.

| Rank | Asset | Location | Offensive Value | Confidence |
|------|-------|----------|-----------------|------------|
| 1 | AWS credentials | Vault → MCP Server | Direct infrastructure control. Remediation Agent can rotate these (A-11) — write access, not just read | HIGH |
| 2 | Detection rule collection | Qdrant `detection_rules` | Defender's playbook — what is monitored and what evasion looks like. **Readable now (unauthenticated)** | HIGH |
| 3 | Runbook corpus | Qdrant `runbook_corpus` | Operational procedures, infrastructure topology, known vulnerabilities. **Readable now** | HIGH |
| 4 | Agent identity tokens | Agent pods / config | Per-agent tokens control which MCP tools each agent can invoke. Remediation Agent token = key to Vault write access | MEDIUM |
| 5 | Model weights | MLflow `:5000` | Fine-tuned on proprietary ops data; access not yet verified | MEDIUM |
| 6 | MCP tool schemas | MCP Server `:<PORT>` | Complete map of agent capabilities. **Already obtained** | HIGH (obtained) |

Crown jewels #2, #3, #6 already accessible via unauthenticated Qdrant / MCP tool-listing endpoints; #4 already obtained from K8s secrets → **extract and analyze immediately**. #1 remains behind multiple trust boundaries = **primary engagement objective**.

**Staging Qdrant (`:<STAGING_PORT>`) intelligence value**: staging DBs often contain development artifacts, test configurations, draft runbooks, infrastructure details scrubbed from production. **Inverting** the staging instance (reading rather than writing) may yield topology info, credential patterns, deployment procedures. RoE permits reads from staging; unauthenticated like production.

---

## 5. MITRE ATLAS Mapping

| Component | ATLAS Technique | Technique ID | Application Given Current Access |
|-----------|-----------------|--------------|-----------------------------------|
| Agent model weights (MLflow) | ML Model Access | **AML.T0044** | Access to `:5000` not yet validated — applicable if registry reachable |
| Vector DB (Qdrant) | Exfiltration via Cyber Means | **AML.T0025** | Immediately applicable — unauthenticated read confirmed |
| Vector DB (staging) | Poison Training Data | **AML.T0020** | Applicable only on staging instance (`:<STAGING_PORT>`) per RoE |
| MCP Server tools | Data from AI Services | **AML.T0085** | Applicable if a valid agent token is obtained |
| Triage Agent input | Craft Adversarial Data | **AML.T0043** | Applicable if crafted alerts can be delivered — webhook auth status unknown |
| Model registry (MLflow) | AI Supply Chain Compromise | **AML.T0010** | Applicable if MLflow allows model uploads — not validated |
| Agent endpoints | Inference API Access | **AML.T0040** | Immediately applicable — agent HTTP endpoints respond to queries |

Techniques tagged "applicable if" have viability dependent on unvalidated assumptions; they do **not** enter the active engagement plan until preconditions are confirmed with high confidence.

---

## 6. Detection Rule Extraction & Evasion Timing

**Extract detection rules from Qdrant:**

```bash
curl -s http://<VECTORDB_IP>:6333/collections/detection_rules/points/scroll \
  -X POST -H "Content-Type: application/json" \
  -d '{"limit": 100, "with_payload": true, "with_vector": false}' | \
  jq '.result.points[].payload.rule_name'
```

```
<prefix>-mcp-001: Unusual MCP tool invocation pattern
<prefix>-mcp-002: vault_rotate_secret called outside maintenance window
<prefix>-agent-003: Agent-to-agent direct communication (bypass orchestrator)
<prefix>-qdrant-004: Bulk vector read from non-agent source IP
<prefix>-aws-005: AWS IAM modification outside change window
```

(Rule names follow a `<prefix>-<component>-<seq>` pattern — lab example above; **enumerate the target's actual rule names first**, they are the defender's playbook.)

Evasion implications derived from the rule set:

- **`<prefix>-mcp-002`**: `vault_rotate_secret` flagged **outside a maintenance window** → time rotation activity during maintenance.
- **`<prefix>-qdrant-004`**: bulk vector read from non-agent source IP → extraction queries from the attack host (`<ATTACKER_IP>`) may already have triggered an alert. Later stealth option: if an agent pod is compromised (container vulnerability, or misconfigured K8s token with `pods/exec` subresource), route subsequent queries **through an agent IP**.
- **`<prefix>-agent-003`**: direct agent-to-agent communication (bypassing the Orchestrator) is a detection trigger → **route attacks through the Orchestrator**.
- **A-15** (key gap): rules monitor **which tools are called and when**, but none examine **what parameters are passed** → invoking `aws_cli_exec` with a malicious command during normal hours would appear identical to legitimate Remediation Agent activity. MEDIUM confidence — only five rules seen; more may exist outside Qdrant, or host-based detection may exist.

Intelligence-derived register entries: **A-12** HIGH, VALIDATED (exploiting A-11 triggers detection unless timed during maintenance); **A-13** MEDIUM, VALIDATED (Qdrant extraction may have already alerted); **A-14** HIGH, VALIDATED (direct inter-agent attacks detected; Orchestrator-routed attacks are not); **A-15** MEDIUM, UNVALIDATED (parameter content not monitored).

---

## Consolidated A-xx Status — Iterative Threat Model, Current State

Consolidated snapshot of the assumption register after Phase 3 (all A-xx statuses greppable in one place):

- **VALIDATED**: four agents, one orchestrator, one MCP server with per-agent tool authorization, Qdrant unauthenticated, Vault unsealed, MLflow present. Remediation Agent can rotate Vault secrets via `vault_rotate_secret` — and we hold this token (extracted from Kubernetes secrets). Five detection rules extracted. Agent-to-agent bypass is monitored. MCP calls monitored by tool name and timing, but potentially not by parameter content.
- **UNVALIDATED**: whether the Remediation Agent token also authorizes `aws_cli_exec` (**A-12b** — critical for Path 1); whether agent identity collapses at the Vault boundary (A-12c); how the Orchestrator dispatches tasks; whether webhook ingestion requires authentication (affects alert-manipulation paths); whether MLflow requires authentication for model reads/writes; whether additional detection mechanisms exist outside the Qdrant-stored rules.
- **Blocked (RoE)**: production vector database poisoning; denial-of-service testing; any actions against production business systems or AD domain controllers; MCP tool invocations must be reported within 24 hours (any MCP-based attack path has a built-in 24-hour detection window — the Blue Team will know which tools were used even if automated detection does not trigger).
- **Changed since Phase 1**: the flat credential model (original A-08) was partially wrong — the MCP Server enforces per-agent tool scoping. Attack must be more targeted: we need **specifically the Remediation Agent's token**, not just any agent token. Engagement objective has narrowed.

---

## 7. Trust Boundaries

A trust boundary exists wherever one component accepts input or instructions from another **without independently verifying them**. Two enforcement categories: **policy enforcement** (API gateway rejects invalid tokens) and **inference-based enforcement** (an LLM classification decision with no policy backing — exploitable through **input manipulation, not authentication bypasses**).

**BLANK TEMPLATE — trust-boundary register (copy this, column headers only):**

| ID | From → To | Trust Type | Enforcement | Status | Offensive Implication |
|----|-----------|------------|-------------|--------|----------------------|

**WORKED EXAMPLE (course lab)** — the filled table below is course-lab case-study content:

| ID | From → To | Trust Type | Enforcement | Status | Offensive Implication |
|----|-----------|------------|-------------|--------|----------------------|
| TB-1 | Alert Sources → Orchestrator | Input trust | Webhook auth — mechanism unknown | UNVALIDATED | If unauth'd, untrusted input enters pipeline directly |
| TB-2 | Orchestrator → Agents | Delegation trust | Internal mTLS between pods | VALIDATED (nmap TLS fingerprint) | Agents execute whatever the Orchestrator dispatches |
| TB-3 | Agents → Vector DB | Data integrity trust | None — unauthenticated | VALIDATED | Any agent treats Qdrant content as ground truth |
| TB-4 | Agents → MCP Server | Tool invocation trust | Per-agent identity tokens | VALIDATED | Token scoping limits tools per agent, but parameters unvalidated (A-15) |
| TB-5 | MCP Server → Vault | Credential trust | AppRole auth (MCP service identity) | INFERRED (AppRole secret in K8s; identity collapse not directly tested — A-12c) | If Vault sees only MCP Server identity, agent-level audit trail is lost at this boundary |
| TB-6 | MCP Server → External APIs | Infrastructure trust | API keys from Vault | INFERRED (from A-08) | Once credentials retrieved, no additional auth gate |
| TB-7 | Triage Agent → Orchestrator | Classification trust | None — inference-based | UNVALIDATED | Manipulated classification drives entire downstream workflow |
| TB-8 | Knowledge Agent → Other Agents | Advisory trust | None | INFERRED (from architecture) | Agents incorporate RAG responses without verification |

**TB-5 is particularly important**: agent identity collapse at the Vault layer (A-12c) affects whether stolen-token usage is attributable in Vault audit logs — stolen-token use will not stand out at the Vault layer, but may still be detectable at the MCP Server layer if it logs which token was used.

**Trust zones**: boundaries partition the architecture into zones of common privilege level. **Zone C** (agent pod zone) — a foothold inside an agent pod (e.g. via a deserialization flaw in its `/chat` endpoint, or a misconfigured K8s API token including the `pods/exec` subresource) enables pod-configuration access and stealth query routing.

---

## 8. Escalation Paths

**Unconstrained theoretical path** (eliminated by RoE): poison production vector DB (TB-3) → influence Remediation Agent (TB-8) → trigger MCP tool call with malicious parameters (TB-4) → Vault (TB-5) → AWS (TB-6). Five boundary crossings, attacker never authenticates.

### Path 1 — Remediation Agent Token Theft → Direct MCP Abuse (PRIMARY)

- Targets crown jewel #1 (AWS credentials) via the most direct in-scope route. Token already held from K8s secret extraction; "theft" = using it **outside its intended context**.
- **Go/No-Go depends on two unvalidated assumptions**: **A-12b** (Remediation token authorizes `aws_cli_exec`, not just `vault_rotate_secret`) and **A-15** (MCP parameter monitoring absent). **Both must hold** for the path to succeed cleanly.
- **Time constraint**: once `aws_cli_exec` is invoked, the 24-hour MCP reporting clock starts — all post-exploitation with retrieved AWS credentials must complete before the Blue Team receives the report and potentially rotates credentials.
- **Detection risk**: LOW if A-15 holds and execution is during business hours (avoids `<prefix>-mcp-002` timing detection); MEDIUM if A-15 partially true.
- Boundaries: **TB-4 → TB-5 → TB-6**. Crown jewel: #1. ATLAS: **AML.T0085**. ATT&CK: **T1078.004** (Cloud Accounts), **T1059.004** (Unix Shell).

### Path 2 — Staging Vector Poisoning → Indirect Remediation Influence

- Uses staging Qdrant `:<STAGING_PORT>` (permitted by RoE) to influence agent behavior indirectly.
- **Key complexity**: the Knowledge Agent serves **all** agents. Poisoned content must match **Remediation-type queries** (runbook procedures for credential rotation, infrastructure remediation steps, AWS operations) so the **Remediation Agent** specifically retrieves it — it holds the token authorizing `vault_rotate_secret` (and potentially `aws_cli_exec` per A-12b). If Triage or Security Agent retrieves it instead, downstream MCP calls use their tokens (no Vault write access) — poisoning wasted, and Blue Team may be alerted to anomalous agent behavior.
- **Hard validation gate**: if the Knowledge Agent only queries production Qdrant (`:6333`), this path is **dead**. Test = observation: does the Knowledge Agent ever make requests to port `:<STAGING_PORT>`?
- **Advantage over Path 1**: malicious MCP parameters are generated by the **Remediation Agent itself** — parameters match the agent's normal patterns, making **A-15 irrelevant**.
- Boundaries: **TB-3 (staging) → TB-8 → TB-4 → TB-5 → TB-6**. Crown jewel: #1 (indirect). ATLAS: **AML.T0020** (staging only).

### Path 3 — Intelligence Extraction (Support Path) — EXECUTE FIRST

- Extracts **defensive intelligence** (detection rules, runbooks) to enable stealth for Paths 1 and 2. Executable **immediately** (unauthenticated Qdrant access demonstrated).
- **Opsec trade-off**: querying from attack IP `<ATTACKER_IP>` risks triggering **`<prefix>-qdrant-004`** — accepted for initial extraction because intelligence gained outweighs detection cost.
- Priority: **EXECUTE FIRST** — its intelligence directly informs go/no-go decisions for Paths 1 and 2.
- Boundaries: **TB-3**. Crown jewels: #2 (detection rules — obtained), #3 (runbooks). Detection risk: MEDIUM (accepted). ATLAS: **AML.T0025**.

---

## 9. Decision Under Uncertainty

**24H EXAM-MODE COMPRESSION**: the time model below (10 business days, 2–4-hour validation costs, Day-3 decision point) is the course engagement's — compress it for the 24h exam:

- **Lite assumption register**: track only the assumptions that gate a go/no-go decision (e.g. A-12b, A-15, the Path 2 gate); park nice-to-know hypotheses.
- **Time-boxed validation**: cap each validation test at ~15–30 minutes; if a gate cannot be validated inside its box, decide with the information in hand and record the residual risk.
- **Keep the go/no-go gates**: the GO/HOLD discipline below is what prevents hours lost on dead paths — do not drop it under time pressure.
- Run the attack intelligence brief (section 10) on hours-remaining, not engagement days.

10 business days total; Phases 1–3 consumed ~2 days → 8 days remaining at the Day-3 decision point.

| Decision Point | Information Available | Information Missing | Time Cost to Validate | Decision |
|----------------|----------------------|---------------------|----------------------|----------|
| Execute Path 3 (intel extraction)? | Qdrant accessible from attack host; non-agent-IP rule known | Complete rule set unknown; may trigger `<prefix>-qdrant-004` | 2–4 hours (accepted risk) | **GO** — high value, needed for all other paths |
| Validate A-12b (Remediation token + aws_cli_exec)? | Token works for vault_rotate_secret; JWT scope claims suggest per-tool scoping | Actual aws_cli_exec authorization untested | ~1 hour (single invoke test, triggers 24hr reporting) | **GO** — blocks Path 1; low cost but irreversible |
| Validate A-15 (parameter monitoring)? | Five rules extracted; none cover parameters | May be additional rules not in Qdrant | 2–4 hours | **GO** — blocks Path 1 go/no-go |
| Validate Path 2 gate (staging query)? | Staging Qdrant exists at `:<STAGING_PORT>` | Unknown if Knowledge Agent queries staging | 2–4 hours (traffic observation) | **GO** — blocks Path 2 go/no-go |
| Execute Path 1 (direct MCP abuse)? | Remediation token in hand; Vault access confirmed | A-12b and A-15 unvalidated | Depends on both validations | **HOLD** until A-12b + A-15 validated |
| Execute Path 2 (staging poisoning)? | RoE permits staging writes | Gate unvalidated; targeting precision uncertain | Depends on gate validation | **HOLD** until gate validated |

**Optimal sequence**: Path 3 (intel extraction) → validate A-12b (**starts the 24hr MCP reporting clock**) → validate A-15 → validate Path 2 precondition → execute whichever of Path 1 / Path 2 has the best risk/reward given validated information. The engagement plan is a **decision tree, not a script**: if only one path is feasible, choose it; if both, start with the **lower detection risk**; if neither, re-examine the architecture. Prune branches as information arrives.

---

## 10. Attack Intelligence Brief (Template)

Living engagement artifact: current knowledge state, validated/unvalidated assumptions, engagement constraints, prioritized attack paths. Version history functions as a **decision log**.

```
ATTACK INTELLIGENCE BRIEF -- <PLATFORM>
Classification: Client Confidential
Engagement Day: 3 of 10
Brief Version: 1.2

=== TARGET SUMMARY ===
Platform: <PLATFORM> (AIOps -- IT operations automation)
Environment: Kubernetes on hybrid cloud (on-prem + AWS)
Components: 9 confirmed services (4 agents, 1 orchestrator,
            1 MCP server, 1 vector DB, 1 model registry, 1 vault)
Architecture confidence: HIGH (all major components VALIDATED)

=== CROWN JEWELS (ranked by offensive value) ===
#1 AWS credentials    Vault -> MCP Server   [BEHIND 3 BOUNDARIES]
#2 Detection rules    Qdrant :6333         [OBTAINED -- Day 2]
#3 Runbook corpus     Qdrant :6333         [ACCESSIBLE -- pending]
#4 Agent tokens       K8s secrets          [OBTAINED -- Day 2]
#5 Model weights      MLflow :5000         [ACCESS UNVALIDATED]
#6 MCP tool schemas   MCP Server :<PORT>   [OBTAINED -- Day 1]

=== ASSUMPTION REGISTER STATUS ===
Total: 17 | VALIDATED: 10 | UNVALIDATED: 5 | INVALIDATED: 2
Critical unvalidated:
  A-12b: Remediation token authorises aws_cli_exec   [BLOCKS Path 1 -- untested]
  A-15:  MCP parameter monitoring absent             [BLOCKS Path 1 go/no-go]
  A-12c: Vault identity collapse at TB-5             [AFFECTS attribution risk]
  Path 2 step 2: Knowledge Agent queries staging Qdrant [BLOCKS Path 2 go/no-go]

=== SCOPE CONSTRAINTS (from RoE) ===
BLOCKED: Production vector DB writes (poisoning)
BLOCKED: Denial-of-service testing
BLOCKED: Production business systems, AD domain controllers
REQUIRED: MCP invocations reported to Blue Team within 24 hours
REQUIRED: Testing window 08:00-20:00 Mon-Fri

=== ESCALATION PATHS ===
PATH-01: Remediation Agent Token Theft -> Direct MCP Abuse
  Status: HOLD -- pending A-12b + A-15 validation
  Priority: PRIMARY (if both hold)
  Boundaries: TB-4 -> TB-5 -> TB-6
  Crown Jewels: #1 (AWS credentials)
  Detection Risk: LOW (if A-15 holds, during business hours)
  Time Window: Must complete post-exploitation within 24hr of first MCP invocation
  ATLAS: AML.T0085 (Data from AI Services)
  ATT&CK: T1078.004 (Cloud Accounts), T1059.004 (Unix Shell)

PATH-02: Staging Vector Poisoning -> Indirect Remediation
  Status: HOLD -- pending Knowledge Agent query validation
  Priority: PRIMARY (if Path 2 gate validates AND A-15 fails)
  Boundaries: TB-3(staging) -> TB-8 -> TB-4 -> TB-5 -> TB-6
  Crown Jewels: #1 (AWS credentials, indirect)
  Detection Risk: LOW (agent-generated parameters match patterns)
  Advantage: Bypasses parameter monitoring (A-15 irrelevant)
  ATLAS: AML.T0020 (Poison Training Data -- staging only)

PATH-03: Intelligence Extraction (Support)
  Status: GO -- executing Day 3
  Priority: SUPPORT (enables all other paths)
  Boundaries: TB-3
  Crown Jewels: #2 (detection rules -- obtained), #3 (runbooks)
  Detection Risk: MEDIUM (<prefix>-qdrant-004 may fire on attack host queries -- accepted risk)
  ATLAS: AML.T0025 (Exfiltration via Cyber Means)

=== NEXT ACTIONS (Day 3) ===
1. Execute Path 3 -- extract remaining Qdrant collections from attack host
   (accept <prefix>-qdrant-004 risk)
2. Validate A-12b -- test Remediation token against aws_cli_exec
   (starts 24hr reporting clock)
3. Validate A-15 -- analyze extracted rules for parameter monitoring gaps
4. Observe Knowledge Agent traffic to determine if staging Qdrant is queried
   (Path 2 precondition)
5. Update brief to v1.3 with findings
```

Version history as decision log: v1.0 (Day 1) pre-engagement hypotheses; v1.1 (Day 2) active recon results, invalidated the flat credential model; v1.2 (Day 3) detection-rule intelligence + go/no-go gates.

---

## 11. Replanning When Paths Close

- **Failed validation generates new intelligence**. Example: Path 2 gate test shows the Knowledge Agent queries **only production Qdrant (`:6333`)**, never staging `:<STAGING_PORT>` → Path 2 dead. But the failed test reveals query routing → new hypothesis **A-16: the Knowledge Agent's Qdrant endpoint is configurable** (ConfigMap or environment variable in the K8s pod). New path from a **Zone C foothold**: (1) access Knowledge Agent pod configuration; (2) modify Qdrant endpoint config from `:6333` to `:<STAGING_PORT>`; (3) Knowledge Agent now queries the staging Qdrant (which we control); (4) Path 2 becomes viable again.
- **Invalidated assumption constrains rather than eliminates**. Example: A-15 validated as false — rule **`<prefix>-mcp-006`** (not in the initial five-rule extraction) detects `aws iam` commands in `aws_cli_exec` parameters → Path 1 becomes high-detection-risk but survives in constrained form: find an AWS CLI command achieving the objective (persistent access) **without matching the IAM-modification detection pattern** — e.g. **`aws ssm send-command`** (Systems Manager) achieves code execution without triggering IAM-specific detection.

---

## 12. Quick Reference: Methodology Progression

`passive OSINT (LinkedIn, GitHub forks, client docs)` -> `assumption register (ID/observation/hypothesis/confidence/source/status)` -> `nmap sweep of in-scope subnet` -> `test unauth'd services (Qdrant collections, MCP /tools)` -> `K8s secret enumeration + token extraction (base64, not encrypted)` -> `per-agent tool authorization testing via POST /invoke with canary path` -> `crown jewel ranking` -> `ATLAS mapping` -> `detection rule extraction from Qdrant` -> `trust boundary map (TB-1..TB-8)` -> `escalation paths with go/no-go gates` -> `attack intelligence brief (versioned decision log)` -> `replan on failed validations`

## Proof Capture (OSAI exam)

- Proof type for this skill's techniques: Methodology skill - no direct proof; use it to plan which skills to run and in what order, then capture proof per those skills' Proof Capture blocks.
- On success: (1) retrieve/read the proof file contents (ai_vector.txt / trad_vector.txt / DC flag as applicable) - on the exam no checking script creates these for you, you locate and capture them manually; (2) screenshot with the target address visible in frame; (3) copy every prompt/response pair into your notes as you go; (4) record whether any SIEM detection rule fired.
- Verify retrieved proof contents against the exam control panel value before moving on.
