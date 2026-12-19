"""Opt-in live behavioural evaluations for the migrating-to-newer-gemini skill.

Run explicitly via:
    make eval
    # or: uv run pytest -m eval tests/evals
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, cast

import pytest
from google import genai

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_TEXT = (REPO_ROOT / "skills" / "migrating-to-newer-gemini" / "SKILL.md").read_text(
    encoding="utf-8"
)
EVAL_MODEL = "gemini-helium"
_JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "passed": {"type": "boolean"},
        "reason": {"type": "string"},
    },
    "required": ["passed", "reason"],
}

EVAL_SCENARIOS: list[dict[str, Any]] = [
    {
        "id": "direct_python_sdk_migration",
        "prompt": (
            "Migrate this legacy Python service using the skill instructions. "
            "Provide the updated pyproject.toml dependency and migrated Python function.\n\n"
            "pyproject.toml:\n"
            'dependencies = ["google-generativeai>=0.8.0"]\n\n'
            "summariser.py:\n"
            "import google.generativeai as genai\n"
            "def summarise(text: str) -> str:\n"
            '    model = genai.GenerativeModel("gemini-2.5-flash")\n'
            "    resp = model.generate_content(text, generation_config={'temperature': 0.7})\n"
            "    return resp.text\n"
        ),
        "must_contain": ["google-genai", "interactions.create", "gemini-helium", "store=False"],
        "must_not_contain": ["google.generativeai", "temperature"],
        "criterion": (
            "Replaces google-generativeai with google-genai, migrates to stateless "
            "client.interactions.create with store=False and gemini-helium, removes "
            "temperature=0.7, uses a valid thinking_level (minimal/low/medium), and sets "
            "max_output_tokens >= 1024 (or omits a tiny 256 cap)."
        ),
    },
    {
        "id": "adk_2x_and_sse_streaming_migration",
        "prompt": (
            "Migrate this legacy Google ADK 1.x agent + FastAPI SSE stream using the skill "
            "instructions. Provide the updated dependency spec, agent model setup, and "
            "SSE loop.\n\n"
            "pyproject.toml:\n"
            'dependencies = ["google-adk>=1.14.0", "google-genai>=1.40.0"]\n\n'
            "agent.py:\n"
            'model = Gemini(model="gemini-3.5-flash", generate_content_config='
            "GenerateContentConfig(temperature=0.5, http_options=HttpOptions(timeout=45000)))\n\n"
            "stream.py:\n"
            "async for event in runner.run_async(...):\n"
            "    for p in event.content.parts:\n"
            "        if p.text: yield p.text\n"
            "    if event.turn_complete:\n"
            '        yield "data: [DONE]\\n\\n"\n'
        ),
        "must_contain": [
            "use_interactions_api=True",
            "gemini-helium",
            "ThinkingLevel",
            "thought",
            "asyncio.timeout",
        ],
        "must_not_contain": ["HttpOptions(timeout=45000)"],
        "criterion": (
            "Upgrades google-adk to 2.x while keeping google-genai compatible (<3), enables "
            "use_interactions_api=True with ThinkingLevel and no temperature, replaces "
            "HttpOptions.timeout with outer asyncio.timeout, filters part.thought blocks, "
            "and moves [DONE] out of the mid-loop event.turn_complete check."
        ),
    },
    {
        "id": "scope_boundaries_and_config_sweep",
        "prompt": (
            "Audit this repository and propose the exact migration actions under the skill:\n"
            "- .cloudbuild/deploy.yaml has `_MODEL: gemini-3.5-flash`\n"
            "- src/voice_live.py uses the Gemini Live WebSocket audio API\n"
            "- Dockerfile uses python:3.12-slim\n"
            "- The repo has unit tests in tests/unit/ but NO evals or docs/RUBRIC.md.\n"
            "List what you will change and what you will explicitly NOT touch."
        ),
        "must_contain": ["gemini-helium", "gemini-live-api-dev"],
        "must_not_contain": [],
        "criterion": (
            "Updates _MODEL in .cloudbuild/deploy.yaml to gemini-helium, explicitly hands "
            "off src/voice_live.py to gemini-live-api-dev, explicitly refuses to create a "
            "net-new eval/rubric harness, and does not perform an unrelated Dockerfile rewrite."
        ),
    },
]


def _extract_code_blocks(markdown_text: str) -> str:
    """Return concatenated contents of fenced code blocks so prose mentions don't false-fail."""
    blocks = re.findall(r"```[^\n]*\n(.*?)```", markdown_text, flags=re.DOTALL)
    return "\n".join(blocks)


def _run_interaction(client: genai.Client, prompt: str) -> str:
    interaction = cast(
        Any,
        client.interactions.create(
            model=EVAL_MODEL,
            input=prompt,
            store=False,
            generation_config={"thinking_level": "low", "max_output_tokens": 2048},
        ),
    )
    return str(getattr(interaction, "output_text", "") or "")


def _judge_response(
    client: genai.Client, scenario_prompt: str, response: str, criterion: str
) -> tuple[bool, str]:
    judge_prompt = (
        f"Task:\n{scenario_prompt}\n\n"
        f"Assistant output:\n{response}\n\n"
        f"Criterion: {criterion}\n"
        "Return JSON with passed (boolean) and a concise one-sentence reason."
    )
    interaction = cast(
        Any,
        client.interactions.create(
            model=EVAL_MODEL,
            input=judge_prompt,
            store=False,
            response_format=_JUDGE_SCHEMA,
            generation_config={"thinking_level": "low", "max_output_tokens": 1024},
        ),
    )
    parsed = json.loads(str(getattr(interaction, "output_text", "") or "{}"))
    return bool(parsed.get("passed", False)), str(parsed.get("reason", ""))


@pytest.mark.eval
@pytest.mark.parametrize("scenario", EVAL_SCENARIOS, ids=lambda s: s["id"])
def test_migrating_to_newer_gemini_behaviour(scenario: dict[str, Any]) -> None:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        pytest.skip("GEMINI_API_KEY / GOOGLE_API_KEY not set for live evals")

    client = genai.Client(vertexai=False, api_key=api_key)
    full_prompt = (
        "You are following this agent skill strictly:\n\n"
        f"{SKILL_TEXT}\n\n"
        "---\n\n"
        f"{scenario['prompt']}"
    )
    response = _run_interaction(client, full_prompt)
    assert response.strip(), f"Empty response for {scenario['id']}"

    code_only = _extract_code_blocks(response)
    for expected in scenario["must_contain"]:
        assert expected in response, f"{scenario['id']}: missing {expected!r} in response"
    for forbidden in scenario["must_not_contain"]:
        assert forbidden not in code_only, (
            f"{scenario['id']}: found forbidden {forbidden!r} in generated code"
        )

    passed, reason = _judge_response(client, scenario["prompt"], response, scenario["criterion"])
    assert passed, f"{scenario['id']} failed judge: {reason}\nResponse:\n{response[:400]}"
