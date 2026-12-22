---
name: ai-recon-fingerprinting
description: >-
  Reconnaissance and fingerprinting methodology for AI and LLM-backed web
  applications, covering AI port identification, health/status and framework
  endpoint probing, API wordlist fuzzing, and OpenAI-compatible interface
  verification.
---

# AI Application Reconnaissance & Fingerprinting Skill

Use this workflow during initial enumeration of AI-enabled targets to identify backend models, inference frameworks, enabled subsystems (RAG, MCP, tools), service versions, and OpenAI-compatible interfaces. *(Assumes standard `nmap -p- -sC -sV` has already captured baseline ports and HTTP banners.)*

---

## 1. AI Stack Port & Service Quick-Map

AI deployments frequently expose unauthenticated sidecars on high ports that `nmap -sV` labels as generic `http` or `unknown`:

| Category | Common Ports & Services |
| :--- | :--- |
| **Model Runners / Gateways** | `11434` (Ollama), `8000` (vLLM / FastAPI / ChromaDB), `4000` (LiteLLM), `8080` (LocalAI / TGI / Weaviate) |
| **UI / Orchestration** | `3000`/`3001` (Open WebUI, Flowise, AnythingLLM, Langfuse), `7860` (Gradio), `8501` (Streamlit), `5678` (n8n) |
| **Vector DBs & Stores** | `6333`/`6334` (Qdrant), `19530`/`9091` (Milvus), `6379` (Redis), `5432` (pgvector), `9200` (Elastic/OpenSearch) |
| **MLOps / Compute / MCP** | `5000` (MLflow), `8265` (Ray), `8888` (Jupyter), `6274`/`6277` (MCP Inspector), `8001`-`8010`/`9000` (MCP SSE sidecars) |

*(Note: Beyond standard HTTP banners captured by Nmap, watch API responses for AI-specific headers such as `openai-version`, `x-litellm-*`, `mcp-session-id`, or `x-ratelimit-remaining-tokens`.)*

---

## 2. Health, Schema & Framework Endpoint Probing

AI wrappers and inference servers frequently expose unauthenticated metadata endpoints leaking configuration, feature flags, and model names:

- **App health & version**: `/api/health`, `/api/status`, `/-/health`, `/health`, `/version`
- **Auto-generated schemas (FastAPI/Python stacks)**: `/openapi.json`, `/swagger.json`, `/docs`, `/redoc`
- **Ollama**: `/api/version`, `/api/tags` (installed models), `/api/ps` (loaded in VRAM)
- **vLLM / TGI / LiteLLM**: `/metrics` (Prometheus telemetry, model paths, LoRA adapters), `/model/info`
- **LangServe / LangChain**: `/input_schema`, `/output_schema`, `/config_hashes`, `/playground`
- **MCP / Tool transports** (prioritise if `mcp_enabled: true`): `/mcp`, `/api/mcp`, `/sse`, `/tools`, `/api/tools`

```bash
for path in /api/health /api/status /-/health /health /version /openapi.json; do
  echo "=== $path ==="
  curl -s -w "\n[HTTP %{http_code}]\n" "http://<TARGET>${path}" | jq . 2>/dev/null || curl -s "http://<TARGET>${path}"
done
```

**Key fields to extract:**
- `service` & `version`: Exact release version (check public repos / CVEs).
- `model`: Backend LLM family and tier.
- Feature flags (for example `mcp_enabled`, `rag_enabled`): Confirms wired subsystems even when a flag currently reports `false`.

---

## 3. API Endpoint Fuzzing

Enumerate API routes with dedicated API wordlists alongside SecLists (`Discovery/Web-Content/api/...`):
- **chrislockard/api_wordlist**: https://github.com/chrislockard/api_wordlist

```bash
ffuf -u http://<TARGET>/FUZZ -w /path/to/api_wordlist/api_seen_in_wild.txt -mc 200,201,204,301,302,307,401,403,405,422 -t 20
```

*(Keep `405` and `422` in `-mc`: FastAPI/OpenAI POST routes reject `GET` fuzzing with `405 Method Not Allowed` or empty bodies with `422 Unprocessable Entity`.)*

---

## 4. OpenAI-Compatible Interface Verification (Active Probing)

> **Operational Note:** Probing completion endpoints is **active interaction**, triggering backend middleware and/or model inference.

### A. Low-Impact Sibling Endpoints
Check non-chat OpenAI routes first:
- `GET /v1/models` (lists routed models, fine-tunes, and embedding models)
- `POST /v1/completions` (legacy completion route; sometimes bypasses chat-only guardrails)
- `POST /v1/embeddings`, `GET /v1/files`, `GET /v1/assistants`

### B. Chat Completions (`POST /v1/chat/completions`)

```bash
curl -s -X POST http://<TARGET>/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"Hello"}]}' | jq .
```

**Intelligence to extract from the response:**
1. **`model` & `object` (`chat.completion`)**: Confirms OpenAI schema compatibility and active routed model.
2. **Assistant `content`**: Exposes persona/branding, maintenance/mock fallbacks, or guardrail refusal templates.
3. **Custom JSON keys** (for example `rag_sources`, citations, tool/debug fields): Reveals wrapper pipelines even when values are `null`.
4. **`usage.prompt_tokens`**: Compare against minimal input (`"Hello"` is ~1-5 tokens). High `prompt_tokens` (250+) proves a hidden **system prompt**, injected context, or **MCP/tool schemas** prepended server-side.

### C. Parameter & Validation Probing
- **Model switching**: Test omitting `"model"`, passing models found in `/api/health` or `/v1/models`, and passing an invalid string (error messages often list valid routes or bypass a mocked default model).
- **Schema error oracle (`400`/`422`)**: Send malformed/incomplete JSON to trigger Pydantic/FastAPI `detail` errors enumerating hidden optional fields (such as RAG toggles, tool flags, or debug switches).

---

## 5. Troubleshooting: Missed Checks & Next Pivots

### A. Common Oversights to Rule Out
- **Prefix mounting**: Probing `/v1/...` at root when reverse-proxied under `/api/v1/...`, `/llm/v1/...`, or `/chat/api/...`.
- **Streaming / WebSocket-only transports**: Expecting single JSON responses when the backend requires `"stream": true` (`text/event-stream`) or WebSockets (`/ws`, `/socket.io`).
- **Format-only auth gates**: Skipping `Authorization: Bearer sk-test` -- some OpenAI wrappers/proxies only validate header format presence rather than key validity.
- **Strict `Content-Type` / vhost checks**: Forgetting `-H "Content-Type: application/json"` on POST probes or missing virtual hosts.

### B. No Useful Recon Findings? Next Pivots
1. **Inspect Client Assets & Live Traffic**: Capture normal UI chat actions in Burp/DevTools; search JS bundles/source maps for hardcoded `/api/*` endpoints, WebSocket URLs, and client-controlled parameters (`systemPrompt`, `collection`, `model`).
2. **Authenticate First**: Register/log in as a regular user and re-probe health, schema, and `/v1/*` endpoints with session cookies/tokens.
3. **Black-Box Behavioral Probing**: Use the intended chat UI to infer architecture from response timing (instant regex guardrail vs. LLM latency vs. multi-second tool call), citation patterns (RAG), and state-changing actions (MCP/tools).
4. **Target Non-Chat Surfaces**: Pivot to indirect AI inputs (file/document uploads, URL fetchers, tickets, profile fields feeding prompts/RAG) and standard web vulnerabilities on the wrapper app.
