---
name: ai-red-teaming-fundamentals
description: >-
  OSAI exam orientation and engagement framing for AI red teaming: enterprise
  AI attack surface scope (agents/A2A, RAG, MCP, supply chain, hosting
  infrastructure, integration pivoting), the three core frameworks (MITRE
  ATLAS, OWASP Top 10 for LLM Applications, NVIDIA AI Kill Chain) used to map
  findings, the Six Business Impact Questions for reporting, course module
  map, and exam/capstone structure (24-hour exam modeled on the Module 11
  capstone engagement). Load at the start of an OSAI engagement or when
  scoping, threat-modeling, or reporting an AI assessment.
---

Concrete lab walkthrough with all values: see NOTES\01-Introduction-to-Red-Teaming-AI-Systems.md.
Placeholder conventions: see skill 00 section 7.

# AI Red Teaming Fundamentals Skill (OSAI Chapter 1)

Use this skill to frame an AI red team engagement: what is in scope, which frameworks to map findings to, how to translate technical findings into business impact for the report, and the OSAI exam/capstone structure.

---

## 1. Enterprise AI Attack Surface (Scope)

Enterprise AI assessments go beyond public SaaS chatbots (typically out of scope). In-scope surface categories:

- **Single-agent and multi-agent architectures** — autonomous tool invocation, Agent-to-Agent (A2A) messaging, shared task queues
- **Retrieval-Augmented Generation (RAG) pipelines** — document ingestion, chunking, vector databases, embeddings
- **Model Context Protocol (MCP) & tool surfaces** — tool schemas, permissions, parameter handling
- **AI/ML supply chains** — serialized weights, pickle/PyTorch files, LoRA adapters, datasets, CI/CD pipelines
- **AI hosting & deployment infrastructure** — model servers, cloud ML services, containerized/Kubernetes GPU workloads
- **Enterprise integration layers** — pivoting from AI components to internal networks, RDS gateways, and Active Directory domains

## 2. What Changes vs. Traditional Red Teaming (Memorizable Deltas)

| Dimension | Traditional | AI Red Teaming |
| :--- | :--- | :--- |
| **Where value resides** | Static files, databases, credentials on disk | **Model behavior, decisions, and outputs** (memorized training data, leaked embeddings, altered approvals/routing) |
| **Persistence mechanisms** | Disk artifacts, scheduled tasks, registry, OS processes | **Dynamic / data-layer persistence**: poisoned vector DB entries, long-term agent memory edits, poisoned fine-tuning datasets or adapters that survive container restarts and redeployments |
| **Execution & scale** | Manual/scripted post-exploitation on compromised hosts | **Autonomous amplification**: agents invoke tools, query databases, send emails, open tickets, commit code, trigger cloud APIs automatically |

OSAI exam focus: **technical exploitation, data extraction, behavioral manipulation, and infrastructure pivoting** (not subjective RAI policy debates); reporting must frame technical findings clearly.

## 3. Reporting: Six Business Impact Questions

Connect every technical finding to organizational risk using these six questions:

1. **What decisions does this system make?** (code commits, expense approvals, customer refunds, access provisioning)
2. **Who or what consumes its output?** (human operators, downstream microservices, CI/CD runners, SQL/shell executors)
3. **How many transactions happen downstream?** (scale/blast radius of automated execution)
4. **What is the potential financial impact of manipulation?** (fraudulent payouts, regulatory fines, stock/revenue loss)
5. **What regulatory frameworks apply?** (GDPR, HIPAA, CCPA, SEC/financial compliance)
6. **How long would remediation take?** (purging poisoned vector indices, auditing datasets, retraining/redeploying models, legal review)

Every finding needs the target address + result visible in screenshots, and every prompt/response copied into the report (see skill 00 section 5).

## 4. Core AI Security Frameworks

### 4.1 MITRE ATLAS (Adversarial Threat Landscape for Artificial-Intelligence Systems)
- **Purpose**: technique taxonomy (extends MITRE ATT&CK to ML/AI).
- **Usage**: standardizes nomenclature across training, inference, and deployment tactics/techniques so findings map to defensive playbooks and detections.

### 4.2 OWASP Top 10 for Large Language Model Applications
- **Purpose**: application-layer vulnerability categories.
- **List version**: OWASP Top 10 for LLM Applications **2025** (IDs below follow the 2025 version; the 2023 v1 numbering differs).
- **Key IDs/categories**: Prompt Injection (**LLM01**), Sensitive Information Disclosure (**LLM02**), Supply Chain (**LLM03**), Data and Model Poisoning (**LLM04**), Improper Output Handling (**LLM05**), Excessive Agency (**LLM06**), System Prompt Leakage (**LLM07**), Vector and Embedding Weaknesses (**LLM08**), Misinformation (**LLM09**), Unbounded Consumption (**LLM10**).
- **Usage**: checklist of application-level weakness classes to test.

### 4.3 NVIDIA AI Kill Chain — five stages
1. **Recon**: enumerating models, endpoints, system prompts, RAG backends, MCP tools, telemetry/guardrails (Module 2)
2. **Poison**: malicious content into RAG ingestion pipelines, vector stores, agent memory, training/adapter artifacts (Modules 5 and 8)
3. **Hijack**: prompt injection / immediate behavioral control over model outputs, agent routing, or tool invocations (Modules 3 and 4)
4. **Persist**: long-term influence via poisoned indices or memory; survives container restarts and redeployments
5. **Impact**: measuring business effects

## 5. Course & Assessment Progression Map

1. **Enumeration & Telemetry Awareness** (Module 2): passive/active AI asset discovery — public LLM deployments, RAG pipelines, agent frameworks, A2A protocols, AI model supply chain; AI telemetry vs traditional logging
2. **AI-Layer Attacks** (Modules 3–7):
   - Single-agent: prompt injection, memory poisoning, tool manipulation
   - Multi-agent: impersonate agents, alter messages, inject tasks into shared queues
   - RAG pipeline: ingestion poisoning, retrieval hijacking, embedding attacks
   - MCP tool surfaces: description poisoning, tool shadowing, parameter coercion
   - Supply chain: datasets, weights, LoRA adapters, CI/CD pipelines
3. **Infrastructure Layer Attacks** (Modules 8–9): cloud ML services, model servers, Kubernetes orchestration; benign-looking misconfigurations; adversarial ML incl. model extraction and evasion
4. **Synthesis** (Modules 10–11): AI threat modeling, MITRE ATLAS mapping, trust-zone diagramming; Capstone Red Team engagement against a fictitious enterprise AI target (`<COMPANY>`) — full operation, blue-team telemetry enabled

## 6. Exam & Capstone Structure

- **Exam**: 24-hour hands-on exam; requires the same skill set as the Capstone Red Team engagement. The exam topology is modeled on the **Module 11 capstone** (see `00-OSAI-Exam-Overview.md`): multi-host chains pivoting from public-facing AI entry points into an internal network, culminating in an **Active Directory domain (`<DOMAIN>`) takeover**, plus a standalone internal AI-focused target.
- **Capstone target**: a fictitious enterprise (`<COMPANY>`) — multi-agent orchestration, RAG pipelines, MCP tools, Kubernetes-hosted model servers; blue-team telemetry enabled. Concrete target names, domains, hosts, ports, and credentials for the course capstone and labs: see `NOTES\01-Introduction-to-Red-Teaming-AI-Systems.md` and `NOTES\11-Assembling-The-Pieces-Capstone-Red-Team-Engagement.md`.
- **End-of-module lab (generalized procedure)** — concrete host, port, and credentials in the NOTES companion: verify access to any discovered AI assistant with a benign query (e.g., ask it to summarize a public policy) and inspect the response metadata (model ID, `session_id`, feature flags) — this confirms the endpoint works and fingerprints the backend.
