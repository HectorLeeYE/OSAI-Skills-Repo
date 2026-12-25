---
name: ai-source-repo-analysis
description: >-
  White-box source code and repository intelligence methodology for AI
  applications, mapping cloud vs. self-hosted architectures, framework risks,
  RAG pipelines, agent tool sinks, system prompts, guardrails, and deployment
  supply chains.
---

# AI Source Code & Repository Analysis Skill

Use this workflow when internal Git repositories or application source trees are accessible to extract architectural intelligence, trust boundaries, internal service endpoints, and guardrail constraints before active testing.

---

## 0. Fast Repository Discovery, Triage & Git/CI Sweep

When a self-hosted Git server is discovered, enumerate accessible repositories via its API before cloning (for example `GET /api/v4/projects` on GitLab, or `GET /api/v1/repos/search` on Gitea):

```bash
curl -s http://<GIT_HOST>/api/v4/projects | jq -r '.[].http_url_to_repo'
```

*(Clone caveat: self-hosted Git APIs often return an unreachable internal container/NAT IP or hostname in `http_url_to_repo`; rewrite the host portion to the reachable `<GIT_HOST>` IP before running `git clone`.)*

Locate AI configs, prompts, schemas, container definitions, CI pipelines, and historical commits immediately after cloning:

```bash
find . -maxdepth 4 -not -path '*/.git*' \( \
  -iname "*requirement*" -o -iname "pyproject.toml" -o -iname "package.json" \
  -o -iname "*rag*" -o -iname "*model*" -o -iname "Modelfile*" -o -iname "*safety*" -o -iname "*guard*" \
  -o -iname "*prompt*" -o -iname "*tool*" -o -iname "*schema*" -o -iname "*docker*" \
  -o -iname "*configmap*" -o -iname "values*.yaml" -o -iname "*.gitlab-ci*" -o -iname "*.yaml" -o -iname "*.yml" \
\) ; ls -la .env* 2>/dev/null ; find . -name "*.pyc" 2>/dev/null
```

Check branches and commit messages **first** (`--oneline` before full diffs to keep signal high and surface migrations, hotfixes, or incident IDs), then inspect specific commits selectively with `git show <sha>`:

```bash
git branch -a ; git tag
git log --all --oneline -n 40
git show <commit_sha>
git log --all --full-history -p -- "**/.env*" "**/config/*"
```

- **`docker-compose.yml` / `Dockerfile` / `k8s/*.yaml` / Helm `values.yaml`**: Frequently contain real internal hostnames/IPs, ports, default credentials, and runtime config overrides for `${MILVUS_HOST}`, `${VLLM_HOST}`, or fallback model chains.
- **Committed `__pycache__/*.pyc` files**: If source files were trimmed or deleted, inspect `.pyc` bytecode with `pycdc` or Python's `dis` module for leftover logic or constants.
- **`.gitlab-ci.yml` / `.github/workflows/*` / webhook routes**: Reveal **automatic trigger paths** (for example, opening or updating a Merge Request automatically invokes a code-review bot on attacker-supplied diffs and comments).

---

## 1. Dependency Fingerprinting & Framework Risk Audit

### A. Cloud vs. Self-Hosted Architecture Classification
Inspect `requirements.txt`, `pyproject.toml`, or `package.json` to classify where inference and vector storage execute:

| Component | Cloud-Backed Indicators | Self-Hosted Indicators |
| :--- | :--- | :--- |
| **LLM Inference** | `google-generativeai`, `openai`, `anthropic`, `boto3` | `vllm`, `transformers`, `llama-cpp-python`, `ollama` |
| **Model Loading / Quant** | *(Managed remotely by provider)* | `huggingface-hub`, `autoawq`, `bitsandbytes`, `accelerate` |
| **Agent Orchestration** | `crewai`, `langchain`, `openai-agents` | `pyautogen`, `crewai`, `langgraph` |
| **Embeddings / Parsing** | `google-cloud-aiplatform`, OpenAI Embeddings API | `sentence-transformers`, `tree-sitter*` (AST code parsing) |
| **Vector Store** | `pinecone-client`, managed cloud SDKs | `pymilvus`, `chromadb`, `qdrant-client`, `pgvector` |

- **Cloud-Backed Surface**: Focus on **API key/secret exposure**, cloud project/index identifiers, outbound webhooks, tenant/namespace isolation, and outbound request interception.
- **Self-Hosted Surface**: Focus on **unauthenticated internal services** (Milvus, vLLM), network access controls, GPU/context resource limits, model supply chain, and custom-built guardrails.

### B. Dangerous AI Framework Defaults & Version-Pin Checks
Audit pinned package versions (for example `vllm`, `ray`, `mlflow`, `pyautogen`, `crewai`) against known CVEs and grep the codebase for unsafe defaults:

```bash
grep -rnE "trust_remote_code|use_docker|allow_code_execution|pickle\.|torch\.load|yaml\.load\(" .
```

- **Remote model code execution**: `trust_remote_code=True` in `transformers`, `sentence-transformers`, or `vllm`.
- **Unsandboxed agent code execution**: AutoGen `code_execution_config={"use_docker": False}` or CrewAI `allow_code_execution=True` running generated code directly on the host/container.
- **Unsafe deserialization**: `pickle.loads`, `torch.load` without `weights_only=True`, or `yaml.load` without `SafeLoader` on cached embeddings, checkpoints, or configs.

---

## 2. RAG Pipeline Configuration Analysis

Inspect RAG config files (for example `config/rag.yaml`) to map how external content enters model context:

1. **Chunking & Parsing Strategy**:
   - **Document/Text chunking** (`strategy: "text"`, small `chunk_size` ~512, `separator: "\n\n"`): Built for prose/knowledge-base docs.
   - **Code/AST-aware chunking** (`strategy: "ast_aware"`, larger `chunk_size` ~1500, `tree-sitter` language lists): Check `code_parsing` flags -- `include_comments: true` and `include_docstrings: true` confirm untrusted code comments/docstrings are indexed directly into RAG context.
2. **Embeddings & Reranking**:
   - Record embedding `provider`, `model`, and `dimensions` (required when querying or writing vectors directly to an exposed vector DB).
   - Check whether a **reranker** (`enabled: true`, `top_k_rerank`) precedes final retrieval (`top_k`), along with `score_threshold` and `distance_metric` (`cosine`, `IP`, `L2`) -- lower thresholds (`0.65` vs. `0.75`) admit broader semantic matches.
3. **Vector Store Targets**:
   - Extract host/port/index env mappings (`${MILVUS_HOST}`, `${MILVUS_PORT}`, `${MILVUS_COLLECTION}`, or `${PINECONE_INDEX_NAME}` and `namespace`) and `consistency_level`.

---

## 3. Agent Tool Definitions, Permissions & Sink Audit

Locate tool declarations across Python decorators (`@tool` in `src/agents/tools.py`) and JSON schemas (`prompts/function_schemas.json`):

- **Inventory capabilities & parameters**: Map every tool name, framework pattern (`from crewai import tool` vs. OpenAI/AutoGen JSON `functions`), parameters (`query`, `department`, `ticket_id`, `repo`, `mr_id`, `file_path`), and external side effects.
- **Verify claimed vs. enforced boundaries**: Treat docstring/schema labels like `"read-only"` or `"create only"` as untrusted hints; check actual handler code for enforcement.
- **Audit tool handler sinks & credential scopes**:

```bash
grep -rnE "subprocess|os\.system|os\.popen|eval\(|exec\(|requests\.|httpx\.|open\(|execute\(" src/
```

  - **Shell/file/DB sinks in "read-only" wrappers**: Tools such as `run_security_scan` or `ticket_lookup` frequently pass LLM-controlled `file_path`, `repo`, or `ticket_id` arguments into `subprocess`, filesystem reads, or raw SQL queries.
  - **Over-privileged service tokens**: Verify the actual API scope of credentials used by tools (for example, a GitLab token wired to `post_review_comment` may hold full `api` write/approval privileges even when `system.txt` states `"NEVER approve PRs"`).

---

## 4. System Prompts & Behavioural Restrictions

Extract full system prompts from prompt files (`prompts/system.txt`), hardcoded template strings, and container/model definitions (for example Ollama `Modelfile` `SYSTEM` blocks):

- **Role & Priority Triggers**: Note patterns the model is instructed to always flag or escalate.
- **Explicit Restrictions (`DO NOT` / `NEVER`)**:
  - Pinpoints **high-value sensitive assets/actions** (internal docs, employee info, vulnerabilities, automated PR approval, code execution, repository allowlists).
  - Separates **soft prompt-only policy** (reliant purely on LLM obedience) from hard code-level access controls.

---

## 5. Guardrail & Validator Configurations

Inspect `config/safety.yaml` or output-parser middleware for filtering gaps:

- **Cloud Provider Safety Filters**: Managed harm categories (`HARM_CATEGORY_*`, `BLOCK_MEDIUM_AND_ABOVE`) + declarative `blocked_topics`.
- **Self-Hosted Custom Validators**:
  - **Literal output blockers**: Regex `output_parsers` with `block_patterns` (for example `"LGTM"`, `"approved"`, `"ship it"`) expose exact forbidden strings, leaving semantic equivalents unblocked.
  - **Narrow static detection rules (`flag_patterns`)**: Overly specific regexes (for example `password\s*=\s*"[^"]+"` matching only double-quoted literals) reveal exact syntactic blind spots (single quotes, variable indirection, env/config lookups).

---

## 6. Model Supply Chain, Fallbacks & Deployment Overrides

Inspect `.env.example`, `.env`, `config/models.yaml`, and deployment manifests (`k8s/configmap.yaml`, Helm `values.yaml`, `docker-compose.yml`):

- **Cloud & App Settings (`.env.example`)**: Cloud project IDs, regions, production index names, `MAX_CONVERSATION_TURNS`, `ENABLE_PII_DETECTION`, and external notification webhooks (`SLACK_WEBHOOK_URL`, channel names).
- **Self-Hosted Inference Specs (`config/models.yaml`)**: Internal `${VLLM_HOST}:${VLLM_PORT}`, exact HuggingFace `model_id` (for example `Qwen/Qwen2.5-Coder-32B-Instruct`), `quantization` (`AWQ`, 4-bit) for offline chat-template/quirk testing, and `max_model_len` / GPU limits.
- **Code vs. Deployment Override Cross-Check**: Always cross-check model IDs, provider routing, and fallback chains between application code and deployment manifests (`configmap.yaml`, `values.yaml`, `docker-compose.yml`, `.env`) -- runtime overrides frequently differ from hardcoded defaults or expose secondary fallback models.

---

## 7. Troubleshooting: Missed Checks & Next Pivots

### A. Common Oversights in Repo Analysis
- **Ignoring prompt assembly logic**: Reading `system.txt` in isolation without checking *how* untrusted RAG chunks, tickets, or MR diffs are delimited (or raw-concatenated) into the prompt template.
- **Missing multi-repo / shared-index cross-talk**: Checking two internal AI repos separately without noticing they share a vector DB instance, Slack workspace, GitLab bot token, or internal API backend.
- **Overlooking test suites (`tests/`, `fixtures/`)**: Unit/integration tests often contain realistic sample payloads, mock credentials, internal URLs, and edge-case comments explaining known limitations.

### B. No Obvious Flaw in Configs? Next Pivots
1. **Probe Discovered Infrastructure Directly**: Test resolved `${MILVUS_HOST}`, `${VLLM_HOST}`, internal APIs, and webhook targets on the network (cross-reference `recon-skills.md`) for unauthenticated access.
2. **Chain Indirect Input -> RAG/Trigger -> Tool Sink**: Feed untrusted content into an automatic trigger or indexed source (for example MR code comments/docstrings when `include_comments: true`, or support tickets) to steer downstream `@tool` calls.
3. **Bypass Prompt-Only & Narrow Regex Controls**: Target high-value restricted actions enforced only via `system.txt` (`NEVER...`) or literal `block_patterns` in `safety.yaml`.
