---
name: migrating-to-newer-gemini
description: |
  Migrates existing Python, TypeScript, and Google ADK repositories from legacy Gemini models (1.5, 2.x, 3.x, or superseded 4.x tiers) and the classic generateContent API to newer Gemini models (currently Gemini Helium / Gemini 4+) and the Gemini Interactions API. Use when upgrading Gemini model strings, migrating from google-generativeai or generateContent to google-genai/@google/genai and Interactions API, upgrading google-adk to 2.x with use_interactions_api=True, or sweeping stale model overrides across existing configs, CI, and Terraform. Don't use for Gemini Live API audio/video streaming (use gemini-live-api-dev), Genie 4 world models, Veo/Omni video generation, or introducing net-new evaluation harnesses and unrelated infrastructure rewrites.
metadata:
  author: "Dazbo (GitHub: derailed-dash)"
  repository: https://github.com/derailed-dash/dazbo-agent-skills
---

# Migrating to Newer Gemini Models & the Interactions API

This skill guides an agent through a disciplined, end-to-end upgrade of an existing codebase from older Gemini models (`1.5`, `2.x`, `3.x`, or superseded `4.x` tiers) and the legacy `generateContent` API to the **latest GA Gemini models** (currently **Gemini Helium / Gemini 4**: `gemini-helium`, `gemini-4-neon`, `gemini-decision-2`) and the **Gemini Interactions API**.

Rather than relying on static model tables that drift over time, the workflow **always** queries live official documentation and package registries first, audits the repository for both code and config/CI model overrides, applies battle-tested thinking/caching/streaming/timeout fixes, and verifies the upgrade using the repository's existing checks.

## Table of Contents

- [Scope & Non-Goals](#scope--non-goals)
- [Migration Workflow](#migration-workflow)
  - [Step 1: Pull Live Official References & Versions](#step-1-pull-live-official-references--versions)
  - [Step 2: Audit the Repository](#step-2-audit-the-repository)
  - [Step 3: Confirm Target Model Tiers & Plan](#step-3-confirm-target-model-tiers--plan)
  - [Step 4: Upgrade SDKs & Dependencies](#step-4-upgrade-sdks--dependencies)
  - [Step 5: Migrate Code to Newer Gemini & Interactions API](#step-5-migrate-code-to-newer-gemini--interactions-api)
  - [Step 6: Sweep Existing Configs, Update Existing Tests & Verify](#step-6-sweep-existing-configs-update-existing-tests--verify)
- [Newer Gemini & Interactions API Gotchas](#newer-gemini--interactions-api-gotchas)
- [Legacy Workarounds Checklist](#legacy-workarounds-checklist)

## Scope & Non-Goals

**In scope:**

- Upgrading `google-genai`, `@google/genai`, `google-adk`, and companion GCP SDKs (and removing deprecated `google-generativeai` / `@google/generative-ai` packages where replaced).
- Migrating `generateContent` / legacy chat sessions to the **Gemini Interactions API** (`interactions.create` / ADK `use_interactions_api=True`).
- Mapping legacy Gemini models to current GA tiers and adjusting thinking, explicit-cache config removal, output-token headroom, streaming, and timeout handling.
- Updating legacy model strings and deprecated Gemini env vars in **existing** config, CI/CD, Terraform, and documentation files so deploy overrides do not silently revert the model.
- Updating **existing** unit/integration tests and mocks broken by the SDK or API change, then running the repository's existing verification suite.

**Explicitly out of scope (do not creep into these):**

- **No net-new evals or rubrics:** Do not introduce new evaluation harnesses, rubric files, or LLM-as-judge frameworks if the repository does not already have them (leave that to dedicated skills such as `tiered-rubric-loop`).
- **No unrelated infrastructure or runtime overhauls:** Do not rewrite Dockerfiles, upgrade React/Next.js/Node/Python base images, or refactor IAM/auth/Secret Manager unless directly required by an SDK minimum version constraint.
- **No Live API, Genie 4, or video generation migrations:** If the codebase uses real-time WebSocket audio/video or video generation, flag it and hand off to `gemini-live-api-dev`, `genie-4-live-world`, or `gemini-omni-flash-api`.
- **No automatic commits, pushes, or deployments:** Always leave final review and `git commit` / `git push` / `terraform apply` decisions to the user.

## Migration Workflow

Copy this checklist and track progress as you work:

```text
Gemini Migration Progress:
- [ ] Step 1: Query live official docs, skills, and package versions
- [ ] Step 2: Audit code, tests, and existing config/CI/IaC for legacy models & APIs
- [ ] Step 3: Present model tier mapping and migration plan for user approval
- [ ] Step 4: Upgrade SDKs and resolve dependency constraints
- [ ] Step 5: Migrate API calls, ADK config, thinking, caching, streaming, and timeouts
- [ ] Step 6: Sweep existing config/CI/IaC model strings, update existing tests, and verify
```

### Step 1: Pull Live Official References & Versions

Before editing any code, ground your plan in current upstream documentation rather than pre-training memory:

1. **Query official Gemini API docs (MCP):**
   - If the `gemini-api_gemini-api-docs` MCP server is available, call `gemini_search_docs` with `scope="migration"` (**omit `language`** — migration guides are language-agnostic and return `0` hits when filtered by `language`) and separately with `scope="sdk"` filtered by the repository's `language` (e.g. `python` or `javascript`) to confirm current Interactions API signatures, model IDs, and deprecation notices.
2. **Query Google Developer Knowledge (MCP):**
   - If `google-cloud-developer_developer-knowledge` (or `google-developer-knowledge-wrapper`) is available, call `search_documents` / `answer_query` for current `google-adk` `use_interactions_api` behaviour, supported regions, and Gemini Platform naming.
3. **Check installed companion skills:**
   - If `gemini-api-dev` is installed in the environment, read its `SKILL.md` for current SDK conventions before writing code.
4. **Check live package versions & constraints:**
   - Inspect `pyproject.toml` / `package.json` and check live PyPI / npm metadata (e.g. `uv` resolver, PyPI JSON API, or `npm view @google/genai version`).
   - Check upper bounds across the **entire** Google SDK graph, not just `google-adk`: for example, `google-adk 2.17+` allows `google-genai<4,>=2.34` and moves MCP support into `google-adk[mcp]`, while `google-cloud-aiplatform 2.13+` may still pin `google-genai<3.0.0` (resolving the combined workspace to `google-genai==2.34.0`, where `client.decisions` is unavailable).

### Step 2: Audit the Repository

Run a targeted search across the repository to inventory every legacy model, SDK, API call, caching config, workaround, and deployment override (use `gemini-(1\.5|2|3)` rather than requiring a dot after `3`, so IDs such as `gemini-3-flash-preview` are caught):

```bash
rg -n "gemini-(1\.5|2|3)|google-generativeai|@google/generative-ai|generate_content|generateContent|ContextCacheConfig|temperature|ThinkingLevel|MINIMAL|minimal|retry_args|HttpOptions|_validate_tool_result|Agent\.run_async" \
  --glob '!*lock*' --glob '!node_modules/**' --glob '!.venv/**'
```

If `rg` is not installed in the environment, fall back to `git grep -n -E` with the same pattern (excluding lockfiles, `node_modules`, and generated assets).

Categorise every match into four buckets:

1. **SDK & dependencies:** `pyproject.toml`, `requirements*.txt`, `package.json`.
2. **Application code:** model constants, `generate_content` / `generateContent` / `chats.create` calls, ADK `Gemini(...)` / `Agent(...)` definitions, `ContextCacheConfig`, SSE/streaming handlers, timeout settings, and legacy retry/MCP monkey-patches.
3. **Existing config, CI & IaC:** `.env.template`, `Makefile`, `.cloudbuild/*.yaml`, `.github/workflows/*.yml`, `deployment/terraform/**/*.tf` and `*.tfvars`, existing eval configs (`judgeModel`), and docs that specify model names or retired AI platform names.
4. **Existing tests:** unit/integration tests asserting old model strings or mocking `generate_content` / `Agent.run_async`.

### Step 3: Confirm Target Model Tiers & Plan

Before modifying dependencies or IaC, present a concise migration summary grounded in Step 1's live model catalogue and ask for confirmation on:

1. **Model tier mapping (current Gemini Helium / Gemini 4 baseline — always verify against Step 1 live docs):**
   - **`gemini-helium`** — Default fast daily driver for chat, tool-calling agents, extraction, and summaries (direct successor to `gemini-4-hydrogen` at the same `$1.50`/`$7.50` pricing with >40% fewer output tokens, 1M unified context, implicit caching, and 5 thinking levels including `minimal`; note no `4` in ID, and `global`/`us` only at launch — retain `gemini-4-hydrogen` only if `eu` residency is mandatory).
   - **`gemini-4-neon`** — Smart/reasoning tier for complex multi-hop reasoning, coding, or deeply grounded synthesis where extra quality justifies higher cost.
   - **`gemini-decision-2`** — Optional replacement *only* if the codebase already performs binary/choice/rubric classification and uses a `google-genai` version (`>= 3.2.0`) that exposes `client.decisions`. It is available on both the Gemini Developer API and **Gemini Platform** (`global`, `us`, `eu`, Preview) over Google Cloud IAM / WIF — omit `api_version` on `client.decisions.create(...)` when `vertexai=True` so the SDK preserves the `/projects/{project}/locations/{location}` path prefix. *(In runtimes where `google-cloud-aiplatform` still pins `google-genai<3.0.0`, `client.decisions` stays blocked in-process, though it can run out-of-band in isolated `uv run` scripts such as `eval_rubric.py`.)* When upgrading from `gemini-decision-1`, `noul` spans `[0, 1]` instead of `[0.01, 0.99]`, `score` `confidence` uses clustering around `score`, and fixed thresholds must be recalibrated.
2. **Thinking allocation:**
   - `MEDIUM` (or `HIGH`) for primary reasoning/analytical agents.
   - `LOW` (or `MINIMAL` on `gemini-helium`) for fast routing, search, RAG, extraction, or classification sub-agents.
   - Never `"minimal"` on `gemini-4-*` models (`gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`) — they reject `"minimal"` with HTTP `400` (`gemini-helium` supports `"minimal"`).
   - For repos that already drive model selection via `.env` / Terraform / CI, consider externalising `MODEL_THINKING_LEVEL` / `FAST_MODEL_THINKING_LEVEL` alongside `MODEL` / `FAST_MODEL`, backed by a shared validation helper that accepts a per-tier `default` (so a blank/unset env var never silently downgrades reasoning agents to `LOW`) — and add Terraform `validation` blocks on the thinking-level variables to catch typos at `terraform plan` time.
3. **Dependency changes and any existing IaC/CI model-string updates** that will require a subsequent deploy or `terraform apply`.

### Step 4: Upgrade SDKs & Dependencies

1. **Python (`uv` / `pyproject.toml`):**
   - Replace deprecated `google-generativeai` with `google-genai`.
   - If using Google ADK, upgrade `google-adk` (adding `[mcp]` if the codebase uses MCP toolsets) and align `google-genai` within the **tightest** constraint across `google-adk` and companion SDKs (such as `google-cloud-aiplatform` constraining `google-genai<3.0.0`).
   - Synchronise workspace member `pyproject.toml` files, lock and sync (`uv lock && uv sync`), and regenerate compiled `requirements.txt` if used for deployment.
2. **TypeScript / JavaScript (`package.json`):**
   - Replace deprecated `@google/generative-ai` with `@google/genai` and update lockfiles (`npm install` / `pnpm install`).
3. **Verify clean imports & types immediately** before refactoring call sites.

### Step 5: Migrate Code to Newer Gemini & Interactions API

Apply the migration cleanly for each pattern present in the codebase:

#### Direct SDK Calls (Python / TypeScript)

- Migrate single-turn `client.models.generate_content(...)` / `client.aio.models.generate_content(...)` calls to **stateless Interactions API** calls:

```python
interaction = client.interactions.create(
    model="gemini-helium",
    input=prompt,
    store=False,
    response_format=json_schema,  # omit for plain text
    generation_config={"thinking_level": "low", "max_output_tokens": 2048},
)
text = interaction.output_text or ""
```

- Set `store=False` for stateless single-turn extractions, summaries, or judges so server-side state is not retained unnecessarily.
- For multi-turn state managed server-side, pass `previous_interaction_id=prev.id` (with `store=True`, the default) instead of legacy `chats.create(...)`.
- Remove explicit `temperature`, `top_p`, `top_k`, and `thinking_budget` arguments (newer Gemini thinking models use default decoding and reject `thinking_budget`).
- When `thinking_level` is enabled, ensure `max_output_tokens` is large enough to cover **both** reasoning tokens and the structured/text output (at least `1024`–`2048` for small JSON payloads; never `256`).

#### Google ADK Agents (`google-adk` 2.x)

- Enable `use_interactions_api=True` on `Gemini(...)`, and pass `generate_content_config` (carrying `ThinkingConfig`) on **`Agent(...)` / `LlmAgent(...)`** — **not** on `Gemini(...)`:

```python
from google.adk.agents import Agent
from google.adk.models import Gemini
from google.genai import types

agent = Agent(
    name="analyst",
    model=Gemini(
        model="gemini-helium",
        use_interactions_api=True,
    ),
    generate_content_config=types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(
            thinking_level=types.ThinkingLevel.MEDIUM,
        ),
    ),
    instruction="...",
)
```

- Remove `temperature` from `GenerateContentConfig` and config settings.
- **Remove explicit `App(context_cache_config=ContextCacheConfig(...))`:** Newer Gemini 4 / Helium models use **implicit caching only** (95% hit discount automatically starting at 4,096 tokens); explicit `cachedContents` is unsupported.
- Use `ThinkingLevel.LOW` for sub-agents that only perform routing, search, or RAG retrieval.
- Filter thought parts out of streamed responses and caches (`if getattr(part, "thought", False) is True: continue`) so internal reasoning never leaks into user-facing text.
- **Check `mode="task"` subagents under `google-adk 2.17.1`:** With `use_interactions_api=True`, turn 2+ sets `previous_interaction_id`, routing `_get_current_turn_contents()` inside `isolation_scope` where it returns `[]` and silently drops every tool response (tracked upstream in [`google/adk-python#8644`](https://github.com/google/adk-python/issues/8644) / PR `#8645`). Always verify multi-turn `mode="task"` subagents with live tool-calling evals; keep `use_interactions_api=False` on `mode="task"` subagents until the upstream fix ships (while keeping `use_interactions_api=True` on `root_agent`, `single_turn` subagents, and direct `client.interactions.create` calls).
- Preserve existing API backend flags (for example, keep `GOOGLE_GENAI_USE_VERTEXAI=False` if the application uses Gemini Developer API File Search Stores that require it).

#### Streaming, Timeouts & Multi-Turn Tool Loops

Under `use_interactions_api=True` with `ThinkingLevel.MEDIUM`, multi-hop tool calls can take 20–30+ seconds:

- **Do not rely on `HttpOptions(timeout=...)` in ADK:** ADK's Interactions adapter can ignore `http_options.timeout`. Wrap `runner.run_async(...)` in an explicit outer `asyncio.timeout(...)` (e.g. `90.0s`) and keep a client-side `AbortController` failsafe where a frontend exists.
- **Do not emit SSE `data: [DONE]` on `event.turn_complete`:** Multi-turn tool calls set `turn_complete=True` on intermediate tool-request turns. Emit `[DONE]` **once** after the `try ... except` loop completes (and not inside `finally:`, so client disconnects unwind cleanly).

### Step 6: Sweep Existing Configs, Update Existing Tests & Verify

1. **Targeted config/CI/IaC model-string sweep:**
   - Update legacy model strings (`gemini-1.5-*`, `gemini-2.*`, `gemini-3.*`, superseded `4.x` IDs) and deleted `TEMPERATURE` / `GEMINI_TEMP` vars in **existing** `.env.template`, Terraform `*.tf`/`*.tfvars`, `.cloudbuild/*.yaml`, `.github/workflows/*.yml`, existing eval configs (`judgeModel`), and `README.md` / design docs.
   - Where touched in docs/comments, replace retired Google Cloud AI product names (*Vertex AI*, *Vertex AI Agent Builder*, *Agent Engine*) with **Gemini Platform** / **Agent Platform** and **Agent Runtime**.
2. **Update existing tests:**
   - Update mocks targeting `generate_content` to target `interactions.create`.
   - In ADK 2.x, `Runner._run_node_async` bypasses `Agent.run_async` / `LlmAgent.run_async` — update integration mocks to target `Runner.run_async` or `Gemini.generate_content_async`.
   - Update model-name and config assertions (verifying target model IDs, `use_interactions_api=True`, `ThinkingLevel`, removal of `ContextCacheConfig`, and absence of `temperature`).
   - Add unit tests confirming `part.thought` parts (`thought=True`) are excluded from **both** cached responses and SSE/streaming output.
3. **Run the repository's existing verification gate:**
   - Run the project's configured linter, type-checker (prefer non-incremental checks such as `mypy --no-incremental` / `pyright` to catch stale cache issues), and unit/integration test suites.
   - Report all changes clearly, call out any Terraform/CI triggers that need re-applying, and pause before committing or pushing.

## Newer Gemini & Interactions API Gotchas

| Symptom / Trap | Root Cause | Fix |
| :--- | :--- | :--- |
| HTTP `400` on `thinking_level="minimal"` | `gemini-4-*` (Hydrogen/Neon/Carbon) reject `"minimal"` thinking | Use `"low"`, `"medium"`, `"high"`, or `"xhigh"` on `gemini-4-*`, or upgrade to `gemini-helium` (which supports `"minimal"`). |
| `TypeError` / ignored `generate_content_config` on `Gemini(...)` | In `google-adk`, `generate_content_config` belongs on `Agent(...)` / `LlmAgent(...)` | Move `generate_content_config=types.GenerateContentConfig(...)` onto `Agent(...)`. |
| Explicit context cache errors on Gemini 4 / Helium | Models support **implicit caching only**; explicit `cachedContents` unsupported | Remove `App(context_cache_config=ContextCacheConfig(...))`. |
| `JSONDecodeError` on structured output | Reasoning tokens consume `max_output_tokens` | Raise `max_output_tokens` (e.g. `1024`–`2048` for small JSON, higher for long outputs). |
| Internal reasoning printed to UI or saved in cache | `part.thought` blocks emitted alongside answer text | Skip parts where `getattr(part, "thought", False) is True`. |
| Premature SSE stream termination | `event.turn_complete` fires on intermediate tool turns | Emit `[DONE]` once after the event loop finishes, outside `finally:`. |
| Hanging agent stream despite `HttpOptions.timeout` | ADK Interactions adapter ignores `HttpOptions.timeout` | Wrap `runner.run_async(...)` in `asyncio.timeout(...)` and add client abort timeout. |
| `google-adk 2.17.1` `mode="task"` subagents claim tools returned no data | `_get_current_turn_contents()` returns `[]` inside `isolation_scope` when `previous_interaction_id` is set (`google/adk-python#8644`, fix pending in PR `#8645`) | Keep `use_interactions_api=False` on `mode="task"` subagents until upstream merges the fix; keep `use_interactions_api=True` on `root_agent`, `single_turn` subagents, and direct `client.interactions.create` calls. |
| Dependency resolver conflict on `google-genai>=3` | `google-cloud-aiplatform` 2.13+ still pins `google-genai<3.0.0` (even though `google-adk` 2.17+ allows `<4`) | Pin `google-genai` within the tightest workspace bound (`>=2.34.0,<3.0.0`). |
| `ImportError` on MCP tools after ADK upgrade | ADK 2.15+ moved `mcp` into optional `[mcp]` extra | Declare `google-adk[mcp]` in dependencies. |
| `gemini_search_docs(..., scope="migration")` returns 0 hits | Migration guides are language-agnostic | Omit the `language` filter when searching `scope="migration"`. |
| Deployed service reverts to old model | Stale `_MODEL` / `model` in Cloud Build trigger or `*.tfvars` | Sweep existing CI/IaC substitutions and remind the user to apply Terraform. |

## Legacy Workarounds Checklist

When auditing an older Gemini 2.x/3.x codebase, check whether these legacy patches can now be deleted or updated:

- **Custom `Agent` subclasses patching `_genai_api_client.retry_args`:** Delete — legacy `aiohttp` retry hacks are obsolete under the Interactions API (`httpx` transport).
- **Explicit `temperature` settings (`GEMINI_TEMP`, `temperature=0.7`):** Delete — let newer Gemini thinking models use default decoding.
- **Explicit `ContextCacheConfig` on ADK `App(...)`:** Delete — implicit caching replaces explicit `cachedContents` on Gemini 4 / Helium.
- **`HttpOptions(timeout=...)` on `GenerateContentConfig`:** Delete — replace with outer `asyncio.timeout(...)` and tool-level timeouts.
- **Private `mcp 1.x` `ClientSession._validate_tool_result` patches:** If still required by a downstream MCP server under `mcp 2.x`, update to the public `ClientSession.validate_tool_result` method and set an explicit connection timeout.
