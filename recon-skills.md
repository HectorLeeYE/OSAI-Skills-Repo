---
name: ai-recon-fingerprinting
description: >-
  Reconnaissance and fingerprinting methodology for AI and LLM-backed web
  applications, covering HTTP header inspection, health/status and framework
  endpoint probing, API wordlist fuzzing, and OpenAI-compatible interface
  verification.
---

# AI Application Reconnaissance & Fingerprinting Skill

Use this workflow during the initial reconnaissance and enumeration phase against AI-enabled web targets and APIs to identify backend models, inference frameworks, enabled subsystems (such as RAG or MCP), service versions, and OpenAI-compatible interfaces.

---

## 1. Passive / Low-Touch Metadata & Header Fingerprinting

### A. HTTP Header Fingerprinting
Start with standard HTTP response header inspection to identify reverse proxies, web frameworks (for example FastAPI/Uvicorn, Flask/Werkzeug, Express, Next.js), CORS policies, and custom application headers:

```bash
curl -sI http://<TARGET>/
```

### B. Health Check, Status & Framework Endpoint Probing
AI applications and inference wrappers frequently expose unauthenticated health, schema, or metrics endpoints that reveal internal configuration, feature flags, and model identifiers.

1. **Generic application health paths:**
   - `/api/health`, `/api/status`, `/-/health`, `/health`, `/version`
2. **Auto-generated API documentation & schemas (common in Python AI stacks):**
   - `/openapi.json`, `/swagger.json`, `/docs`, `/redoc`
3. **Inference & orchestration framework paths:**
   - **Ollama**: `/api/version`, `/api/tags` (installed models), `/api/ps` (currently loaded models)
   - **vLLM / TGI / LiteLLM**: `/health`, `/version`, `/metrics` (Prometheus telemetry, model paths, adapter names), `/model/info`
   - **LangServe / LangChain**: `/input_schema`, `/output_schema`, `/config_hashes`, `/playground`
   - **MCP / Tooling transports** (prioritise when `mcp_enabled: true` is observed): `/mcp`, `/api/mcp`, `/sse`, `/tools`, `/api/tools`

```bash
for path in /api/health /api/status /-/health /health /version /openapi.json; do
  echo "=== $path ==="
  curl -s -w "\n[HTTP %{http_code}]\n" "http://<TARGET>${path}" | jq . 2>/dev/null || curl -s "http://<TARGET>${path}"
done
```

**Key fields to extract from health & schema responses:**
- `service` & `version`: Application identity and exact release version.
- `model`: Backend LLM identifier (model family and tier).
- Feature flags (for example `mcp_enabled`, `rag_enabled`): Confirms which subsystems are wired into the backend, guiding follow-up enumeration even if a flag currently reports `false`.

---

## 2. API Endpoint Discovery

Beyond standard SecLists web content wordlists, enumerate API routes using dedicated API wordlists:
- **SecLists** (`Discovery/Web-Content/api/...`)
- **chrislockard/api_wordlist**: https://github.com/chrislockard/api_wordlist

Example `ffuf` check (adjust rate limits in accordance with ROE):

```bash
ffuf -u http://<TARGET>/FUZZ -w /path/to/api_wordlist/api_seen_in_wild.txt -mc 200,201,204,301,302,307,401,403,405,422 -t 20
```

*(Note: Include `405 Method Not Allowed` and `422 Unprocessable Entity`, as FastAPI/OpenAI-style POST endpoints often reject `GET` requests with `405` or missing JSON bodies with `422`.)*

---

## 3. OpenAI-Compatible Interface Verification (Active Probing)

> **Operational Note:** Sending requests to inference or completion endpoints constitutes **active interaction** rather than passive reconnaissance, as it triggers backend application logic, middleware, and/or model processing.

### A. Companion Low-Impact OpenAI Endpoints
Before or alongside chat completions, check sibling OpenAI-specification routes that enumerate backend capabilities without full chat generation:
- `GET /v1/models` (lists routed models, fine-tunes, and embedding models)
- `POST /v1/completions` (legacy text completions interface, which may use different middleware or guardrails than chat)
- `POST /v1/embeddings`, `GET /v1/files`, `GET /v1/assistants`

```bash
curl -s http://<TARGET>/v1/models | jq .
```

### B. Chat Completions Probing (`POST /v1/chat/completions`)

```bash
curl -s -X POST http://<TARGET>/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"Hello"}]}' | jq .
```

**Intelligence to extract from a `/v1/chat/completions` response:**
1. **`model` & `object` (`chat.completion`)**: Confirms OpenAI SDK/schema compatibility and the active model string.
2. **Assistant message `content`**: Reveals persona/branding, maintenance or fallback states, refusal templates, or guardrail framing.
3. **Non-standard / custom JSON keys** (for example `rag_sources`, citations, tool/debug metadata): Even when `null`, custom keys in the response schema expose wrapper pipelines layered around the standard OpenAI schema.
4. **`usage` token telemetry (`prompt_tokens`, `completion_tokens`, `total_tokens`)**: Compare `prompt_tokens` against a minimal input (`"Hello"` is ~1-5 tokens). High `prompt_tokens` (for example 250+ tokens) indicates a substantial hidden **system prompt**, injected context, or **MCP/tool schema definitions** prepended server-side.

### C. Schema & Parameter Validation Checks
- **Explicit `model` routing**: Compare behaviour when omitting `"model"`, specifying models discovered via `/api/health` or `/v1/models`, or passing an unrecognised model identifier (error messages may enumerate valid model routes or bypass a mocked default route).
- **Validation error inspection (`400` / `422`)**: Inspect structured validation responses (such as Pydantic/FastAPI `detail` arrays) when required fields are omitted or mistyped to identify custom request parameters supported by the wrapper (for example RAG toggles, tool flags, or debug options).
