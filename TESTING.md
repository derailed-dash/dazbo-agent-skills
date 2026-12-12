# Testing & Skill Evaluations

This repository uses a two-layer verification strategy to keep skills, helper scripts, and documentation reliable without requiring API keys for everyday development or CI.

## Table of Contents

- [Layer 1: Offline Static Checks & Unit Tests (`make check`)](#layer-1-offline-static-checks--unit-tests-make-check)
- [Layer 2: Opt-In Live Behavioural Evals (`make eval`)](#layer-2-opt-in-live-behavioural-evals-make-eval)
- [Environment Setup for Live Evals](#environment-setup-for-live-evals)
- [When to Run Each Layer](#when-to-run-each-layer)

## Layer 1: Offline Static Checks & Unit Tests (`make check`)

Run the full offline gate at any time with zero network calls, zero API keys, and `$0` cost:

```bash
make check
```

This executes:

1. **Spelling (`uv run codespell -s`)** — catches typos across skills, scripts, tests, and docs.
2. **Lint & formatting (`uv run ruff check .` and `uv run ruff format --check --diff .`)** — enforces Python style and import hygiene.
3. **Type checking (`uv run pyright`)** — validates Python `>= 3.12` type annotations across `skills/*/scripts` and `tests/`.
4. **Offline unit tests (`uv run pytest tests/unit`)**:
   - `tests/unit/test_eval_rubric.py` — deterministic tests for the `tiered-rubric-loop` evaluator script.
   - `tests/unit/test_migrating_to_gemini_4.py` — structural and invariant tests for `skills/migrating-to-gemini-4/SKILL.md` (strict YAML frontmatter, `< 500` lines, blank lines after headings, valid ToC `#anchor` links, audit regex validation, public-repo hygiene, and `README.md` registration).

## Layer 2: Opt-In Live Behavioural Evals (`make eval`)

Because a skill is an instruction set for an LLM, offline unit tests can only verify *structure* — not whether a model actually follows the instructions cleanly.

The `tests/evals/` suite (`@pytest.mark.eval`) sends each skill's `SKILL.md` alongside realistic mini-repository prompts to **Gemini 4 Hydrogen** (`gemini-4-hydrogen`) via the stateless **Gemini Interactions API** (`store=False`), then grades the output using both deterministic code-block assertions and a stateless structured-JSON judge.

Currently covered scenarios (`tests/evals/test_migrating_to_gemini_4_eval.py`):

- **`direct_python_sdk_migration`**: Verifies migration from `google-generativeai` + `gemini-2.5-flash` + `generate_content` + `temperature=0.7` to `google-genai` + stateless `interactions.create(store=False)` + `gemini-4-hydrogen` with valid `thinking_level` and `max_output_tokens`.
- **`adk_2x_and_sse_streaming_migration`**: Verifies upgrading `google-adk` to 2.x (keeping `google-genai` compatible), enabling `use_interactions_api=True`, filtering `part.thought`, replacing `HttpOptions(timeout=...)` with outer `asyncio.timeout(...)`, and moving SSE `[DONE]` out of `event.turn_complete`.
- **`scope_boundaries_and_config_sweep`**: Verifies sweeping stale `_MODEL` overrides in existing CI configs, handing off Live API files to `gemini-live-api-dev`, and refusing to invent net-new eval/rubric harnesses or rewrite unrelated Dockerfiles.

## Environment Setup for Live Evals

1. Copy the template to a git-ignored `.env` file:

```bash
cp .env.template .env
```

2. Add your Google AI Studio key to `.env` (`export GEMINI_API_KEY="..."`).
3. Export it into your shell and run the eval suite:

```bash
set -a && source .env && set +a && make eval
```

If `GEMINI_API_KEY` (and `GOOGLE_API_KEY`) is unset, `make eval` skips cleanly (`sss`) rather than failing. Pass `-rs` to see skip reasons:

```bash
uv run pytest -rs -m eval tests/evals
```

## When to Run Each Layer

| Change Type | `make check` (Offline) | `make eval` (Live, Opt-In) |
| :--- | :--- | :--- |
| Editing docs, `README.md`, or `Makefile` | Required | Not needed |
| Editing helper scripts under `skills/*/scripts/` | Required | Not needed |
| Editing a skill's `SKILL.md` instructions or guardrails | Required | Recommended |
| Updating target Gemini model tiers or SDK patterns | Required | Recommended |
| Automated GitHub Actions PR checks | Runs automatically | Skipped (no API key required) |
