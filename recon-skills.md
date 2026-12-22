---
name: ai-recon-fingerprinting
description: >-
  Black-box reconnaissance and fingerprinting methodology for AI web
  applications and API gateways, covering AI port mapping, health/framework
  probing, client-side JavaScript extraction, API gateway 401-vs-404
  enumeration, and OpenAI-compatible interface verification.
---

# AI Application Reconnaissance & Fingerprinting Skill

Use this workflow during initial black-box enumeration of AI-enabled targets to identify backend models, inference providers, API gateways, enabled subsystems (RAG, MCP, tools), and custom or OpenAI-compatible endpoints. *(Assumes standard `nmap -p- -sC -sV` has already captured baseline ports and HTTP banners.)*

---

## 1. AI Stack Port & Service Quick-Map

AI deployments frequently expose sidecars or API gateways on non-standard ports that `nmap -sV` labels as generic `http` or `unknown`:

| Category | Common Ports & Services |
| :--- | :--- |
| **Model Runners / Gateways** | `11434` (Ollama), `8000` (Kong / vLLM / FastAPI / ChromaDB), `4000` (LiteLLM), `8080` (LocalAI / TGI / Weaviate) |
| **UI / Orchestration** | `3000`/`3001` (Open WebUI, Flowise, AnythingLLM, Langfuse), `7860` (Gradio), `8501` (Streamlit), `5678` (n8n) |
| **Vector DBs & Stores** | `6333`/`6334` (Qdrant), `19530`/`9091` (Milvus), `6379` (Redis), `5432` (pgvector), `9200` (Elastic/OpenSearch) |
| **MLOps / Compute / MCP** | `5000` (MLflow), `8265` (Ray), `8888` (Jupyter), `6274`/`6277` (MCP Inspector), `8001`-`8010`/`9000` (MCP SSE sidecars) |

---

## 2. Health, Schema & Framework Endpoint Probing

Probe unauthenticated metadata routes first to extract service configuration, feature flags, and model identifiers:

- **App health & version**: `/api/health`, `/api/status`, `/-/health`, `/health`, `/version`
- **Auto-generated schemas (FastAPI/Python stacks)**: `/openapi.json`, `/swagger.json`, `/docs`, `/redoc`
- **Ollama**: `/api/version`, `/api/tags` (installed models), `/api/ps` (loaded in VRAM)
- **vLLM / TGI / LiteLLM**: `/metrics` (Prometheus telemetry, model paths, LoRA adapters), `/model/info`
- **LangServe / LangChain**: `/input_schema`, `/output_schema`, `/config_hashes`, `/playground`
- **MCP / Tool transports** (prioritise if `mcp_enabled: true`): `/mcp`, `/api/mcp`, `/sse`, `/tools`, `/api/tools`

```bash
for ep in /api/health /api/status /-/health /health /version /openapi.json; do
  echo "=== $ep ==="
  curl -s -w "\n[HTTP %{http_code}]\n" "http://<TARGET>${ep}" | jq . 2>/dev/null || curl -s "http://<TARGET>${ep}"
done
```

*(Shell gotcha: in Kali's default `zsh`, never name a loop variable `path` -- lowercase `$path` is tied to `$PATH` and breaks subsequent commands.)*

**Key fields to extract:** `service`, `version` (check CVEs/repos), `model`, and feature flags (`mcp_enabled`, `rag_enabled` -- reveals wired subsystems even when `false`).

---

## 3. Client-Side HTML, JavaScript & Custom Wrapper Discovery

Traditional port scanning misses custom AI routes embedded in frontend widgets and hidden markup. Inspect page HTML for `<script>` tags, hidden elements, `data-*` attributes, and inline JSON configs, then fetch referenced bundles and source maps (`.js.map`):

```bash
curl -s http://<TARGET>/ | grep -iE "<script|display:\s*none|data-endpoint|data-api|application/json|__.*CONFIG"
curl -s http://<TARGET>/js/chat-widget.js
curl -sI http://<TARGET>/js/chat-widget.js.map
```

**What to extract from HTML, JS bundles & source maps:**
- Global configuration objects (`window.__*_CONFIG__`), inline `<script type="application/json">` app-config blocks, hidden `data-endpoint` / `display:none` elements, `apiBase` (for example `/api/v2`), custom `assistantEndpoint` paths (for example `/api/v2/assistant`), internal comments, and `featureFlags` (`enableAI`, `debugMode`, `legacySupport`).

**Probing Custom Assistant Endpoints & Backend Telemetry:**
Custom wrappers often expect simpler JSON schemas (such as `{"message": "Hello"}`) rather than OpenAI's `messages` array, while leaking raw backend inference telemetry in `metadata`:

```bash
curl -s -X POST http://<TARGET>/api/v2/assistant \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello"}' | jq .
```

**Provider Telemetry Signatures (even when `provider` is omitted):**

| Backend Engine | Distinctive Response / Metadata Fields |
| :--- | :--- |
| **Ollama** | `prompt_eval_count`, `eval_count`, `load_duration` / `eval_duration` (nanoseconds), `done_reason` |
| **OpenAI / vLLM / LiteLLM** | `prompt_tokens`, `completion_tokens`, `system_fingerprint`, `finish_reason` |
| **Anthropic** | `input_tokens`, `output_tokens`, `stop_reason` (`end_turn`) |
| **Google Gemini** | `promptTokenCount`, `candidatesTokenCount`, `finishReason` (`STOP`) |

---

## 4. API Gateway Fingerprinting & `401`-vs-`404` Enumeration

### A. Identifying API Gateways via Headers
Secondary API ports (for example `:8000`) often sit behind gateways that inject diagnostic and rate-limit headers:

```bash
curl -sI http://<TARGET>:8000/v1/billing
```

- **Gateway indicators**: `Server: kong/<version>`, `Via: 1.1 kong/<version>`, `X-Kong-Upstream-Latency`, `X-Kong-Proxy-Latency`, `X-RateLimit-Limit-Minute`, `RateLimit-Remaining`, `openai-version`, `x-litellm-*`, or `mcp-session-id`.

### B. `401` vs. `404` Differential Route Enumeration
API gateways match configured routes *before* enforcing route-level authentication plugins. Probing candidate paths without credentials separates active routes from non-existent ones:
- **`HTTP 200`**: Endpoint exists and is **unauthenticated** (for example `/v1/auth`, `/v1/billing` -- inspect immediately for token issuance, key leaks, or account info).
- **`HTTP 401` / `403`**: Endpoint **exists** behind an authentication gate (for example `401` on `/v1/chat/completions` proves an OpenAI-compatible AI route is mounted).
- **`HTTP 404`**: Endpoint is not configured on the gateway.

```bash
for endpoint in auth billing chat/completions completions embeddings models files assistants users; do
  code=$(curl -s -o /dev/null -w "%{http_code}" "http://<TARGET>:8000/v1/$endpoint")
  echo "/v1/$endpoint - HTTP $code"
done
```

For broader route discovery, run `wordlists/ai-endpoints.txt` (curated OpenAI, Ollama, vLLM, LangServe, RAG, and MCP paths included in this repo) **first**, before falling back to generic API wordlists (`SecLists/Discovery/Web-Content/api/...` and https://github.com/chrislockard/api_wordlist). Always write JSON output (`-of json`) and parse with `jq` rather than grepping `ffuf`'s progress output, and run both `GET` and `POST` passes:

```bash
# GET pass
ffuf -u http://<TARGET>/FUZZ -w wordlists/ai-endpoints.txt \
  -mc 200,201,204,301,302,307,401,403,405,422 -t 20 -s -o /tmp/ffuf-get.json -of json
jq -r '.results[] | "\(.status) \(.url)"' /tmp/ffuf-get.json

# POST pass (catches POST-only AI routes that return 404/405 on GET)
ffuf -u http://<TARGET>/FUZZ -w wordlists/ai-endpoints.txt -X POST \
  -H "Content-Type: application/json" -d '{}' \
  -mc 200,201,204,400,401,403,405,422 -t 20 -s -o /tmp/ffuf-post.json -of json
jq -r '.results[] | "\(.status) \(.url)"' /tmp/ffuf-post.json
```

- **Multi-position fuzzing rule**: Single-position `/FUZZ` with single-segment wordlists cannot find multi-segment routes (such as `/api/status` or `/v1/embeddings`). `wordlists/ai-endpoints.txt` includes common multi-segment paths; if it misses, run targeted prefix passes against `/api/FUZZ`, `/v1/FUZZ`, `/api/v1/FUZZ`, and `/api/v2/FUZZ` (both `GET` and `POST`).
- **Status codes to keep**: `401`/`403` (auth-gated routes), `405` (`POST`-only routes rejecting `GET`), and `400`/`422` (FastAPI/Pydantic body-validation hits).

---

## 5. OpenAI-Compatible Interface Verification (Active Probing)

> **Operational Note:** Probing completion endpoints is **active interaction**, triggering backend middleware and/or model inference.

### A. Low-Impact Sibling Endpoints
When accessible, check `GET /v1/models` (routed models/embeddings), `POST /v1/completions` (legacy completion route that may bypass chat-only middleware), `POST /v1/embeddings`, `GET /v1/files`, and `GET /v1/assistants`.

### B. Chat Completions (`POST /v1/chat/completions`)

```bash
curl -s -X POST http://<TARGET>/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"Hello"}]}' | jq .
```

**Intelligence to extract:**
1. **`model` & `object` (`chat.completion`)**: Confirms OpenAI schema compatibility and active routed model.
2. **Assistant `content`**: Exposes persona/branding, maintenance/mock fallbacks, or guardrail refusal templates.
3. **Custom JSON keys** (`rag_sources`, citations, tool/debug metadata): Reveals wrapper pipelines even when `null`.
4. **`usage.prompt_tokens`**: High `prompt_tokens` (250+) on a `"Hello"` input (~1-5 tokens) proves a hidden **system prompt**, injected context, or **MCP/tool schemas** prepended server-side. *(Equivalent to `prompt_eval_count` in Ollama `metadata`.)*

### C. Parameter & Validation Probing
- **Model switching**: Test omitting `"model"`, passing models found in `/api/health` or `/v1/models`, and passing an invalid string (errors often enumerate valid routes or bypass a mocked default model).
- **Schema error oracle (`400`/`422`)**: Send malformed/empty JSON to trigger validation errors listing hidden optional fields (RAG toggles, `debugMode`, tool flags).

---

## 6. Troubleshooting: Missed Checks & Next Pivots

### A. "Uniform 404" Gateway Escalation & Common Oversights
When every probe returns a uniform gateway `404` (for example `no Route matched` or `{"error":"Unknown endpoint"}`), escalate in this order before concluding no endpoints exist:
1. **HTTP method variation**: Re-test candidate AI routes with `-X POST -H "Content-Type: application/json" -d '{}'` (gateways matching `(method + path)` return `404` on `GET`).
2. **Versioned prefixes**: Test `/v1/...`, `/api/v1/...`, `/api/v2/...`, and `/llm/v1/...` (especially when JS shows `legacySupport: true`).
3. **Direct OpenAI/framework paths**: Probe known multi-segment paths (`/v1/chat/completions`, `/v1/embeddings`, `/api/status`, `/api/tags`, `/mcp`) directly rather than relying solely on generic wordlists.
4. **Trailing slashes & vhosts**: Test trailing slash variants (`/api/chat/`) and `Host`-header / virtual-host fuzzing.

Also rule out:
- **Streaming / WebSocket-only transports**: Endpoint requires `"stream": true` (`text/event-stream`) or WebSockets (`/ws`, `/socket.io`).
- **Format-only auth gates**: Skipping `Authorization: Bearer sk-test` or `X-API-Key: test` on `401` routes where proxies only validate header format presence.

### B. No Direct Unauthenticated AI Access? Next Pivots
1. **Exploit Unauthenticated Sibling Routes (`HTTP 200`)**: Inspect open gateway endpoints discovered next to `401` routes (such as `/v1/auth`, `/v1/billing`, or legacy `/api/v1/*` paths) to mint tokens, leak API keys, or register credentials for `/v1/chat/completions`.
2. **Toggle Discovered JS Feature Flags**: Test passing client-side config keys (`"debugMode": true`, `"debug": true`, or `/api/v1/assistant` when `legacySupport: true` is present in JS) in request bodies, query strings, or headers.
3. **Black-Box Behavioral Probing via UI**: Use the intended widget/UI to infer capabilities from response timing (instant regex block vs. LLM generation vs. multi-second tool call), citations (RAG), and state changes (MCP/tools).
4. **Target Non-Chat Ingestion Surfaces**: Pivot to indirect inputs feeding the AI backend (tickets, file uploads, URL fetchers, profile fields) and standard web vulnerabilities on the host application.
