"""Offline structural and invariant tests for the migrating-to-newer-gemini skill."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_PATH = REPO_ROOT / "skills" / "migrating-to-newer-gemini" / "SKILL.md"
README_PATH = REPO_ROOT / "README.md"


def _github_slug(heading: str) -> str:
    slug = heading.strip().lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    return slug.replace(" ", "-")


def test_skill_frontmatter_and_length() -> None:
    text = SKILL_PATH.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert len(lines) < 500, f"SKILL.md exceeds 500 lines ({len(lines)})"
    assert lines[0] == "---"
    end_idx = lines.index("---", 1)
    frontmatter = "\n".join(lines[1:end_idx])

    assert "name: migrating-to-newer-gemini" in frontmatter
    assert "Use when" in frontmatter
    assert "Don't use" in frontmatter
    assert 'author: "Dazbo (GitHub: derailed-dash)"' in frontmatter
    assert "repository: https://github.com/derailed-dash/dazbo-agent-skills" in frontmatter
    # Guard against unquoted ": " inside YAML scalar values (breaks strict YAML parsers)
    for fm_line in lines[1:end_idx]:
        if ":" in fm_line and not fm_line.startswith("  ") or fm_line.strip().startswith("author:"):
            _, _, val = fm_line.partition(":")
            val = val.strip()
            if val and val != "|" and not (val.startswith('"') and val.endswith('"')):
                assert ": " not in val, f"Unquoted ': ' in YAML scalar: {fm_line}"
    assert "## Table of Contents" in text


def test_skill_markdown_invariants() -> None:
    text = SKILL_PATH.read_text(encoding="utf-8")
    lines = text.splitlines()

    # B4 / B5 / B8 checks
    assert "file:///" not in text
    assert "```mermaid" not in text
    for box_char in ("┌", "┐", "└", "┘", "─", "│"):
        assert box_char not in text, f"Unexpected box-drawing char {box_char!r}"
    for private_ref in ("rickbot-adk-dev", "rickbot-adk-prd", "dazbo-portfolio"):
        assert private_ref not in text, f"Private repo reference leaked: {private_ref}"

    # B2: every heading outside code fences is followed by a blank line & collect slugs
    in_fence = False
    heading_slugs: set[str] = set()
    for idx, line in enumerate(lines):
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = re.match(r"^(#{1,4})\s+(.+)$", line)
        if match:
            heading_slugs.add(_github_slug(match.group(2)))
            assert idx + 1 < len(lines) and lines[idx + 1] == "", (
                f"Heading on line {idx + 1} is not followed by a blank line: {line}"
            )

    # Every ToC #anchor link resolves to an actual heading slug
    for anchor in re.findall(r"\[[^\]]+\]\(#([^)]+)\)", text):
        assert anchor in heading_slugs, f"Broken internal anchor: #{anchor}"


def test_skill_covers_adk2_packages_and_scope_boundaries() -> None:
    text = SKILL_PATH.read_text(encoding="utf-8")
    required_terms = [
        "google-adk",
        "google-adk[mcp]",
        "google-genai",
        "@google/genai",
        "use_interactions_api=True",
        "interactions.create",
        "ThinkingLevel",
        'getattr(part, "thought", False)',
        "asyncio.timeout",
        "Runner.run_async",
        "ContextCacheConfig",
        "google-cloud-aiplatform",
        "No net-new evals or rubrics",
        "gemini-live-api-dev",
    ]
    for term in required_terms:
        assert term in text, f"Expected term missing from SKILL.md: {term}"


def test_readme_registers_skill_in_all_sections() -> None:
    readme = README_PATH.read_text(encoding="utf-8")
    assert "| **Migrating to Newer Gemini** |" in readme
    assert "--skill migrating-to-newer-gemini" in readme
    assert "├── migrating-to-newer-gemini/" in readme


def test_audit_regex_matches_legacy_patterns() -> None:
    text = SKILL_PATH.read_text(encoding="utf-8")
    match = re.search(r'rg -n "([^"]+)"', text)
    assert match is not None, "Expected rg audit command in SKILL.md"
    pattern = re.compile(match.group(1))

    should_match = [
        'MODEL = "gemini-2.5-flash"',
        'MODEL = "gemini-3-flash-preview"',
        'MODEL = "gemini-3.8-flash"',
        "import google-generativeai",
        '"@google/generative-ai": "^0.21.0"',
        "client.models.generate_content(model=m)",
        "ai.models.generateContent({ model })",
        "temperature=0.7",
        "ThinkingLevel.MINIMAL",
        "_genai_api_client.retry_args",
        "HttpOptions(timeout=45000)",
        "ClientSession._validate_tool_result",
        "Agent.run_async",
    ]
    for sample in should_match:
        assert pattern.search(sample), f"Audit regex failed to match: {sample}"

    assert pattern.search('MODEL = "gemini-4-hydrogen"') is None
    assert pattern.search('MODEL = "gemini-helium"') is None
