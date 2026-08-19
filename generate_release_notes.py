#!/usr/bin/env python3
"""
Multi-audience release notes generator.

Takes a JSON file of tickets/changes for a release and produces three
tailored release notes from the same underlying data:

  - engineering:   technical detail, affected systems, risk/known issues
  - customer:      plain-language summary, no internal jargon
  - executive:     business impact, risk/status framing, no ticket IDs

Supports two AI providers:
  - Claude   (set ANTHROPIC_API_KEY, uses the `anthropic` package)
  - Gemini   (set GEMINI_API_KEY, uses the `google-genai` package)

If neither key is set, the script falls back to a deterministic template so
it still runs end to end for a demo (clearly labeled as template mode).

Usage:
    python generate_release_notes.py sample_tickets.json
    python generate_release_notes.py sample_tickets.json --out output/
    python generate_release_notes.py sample_tickets.json --provider gemini
    python generate_release_notes.py sample_tickets.json --provider claude --model claude-opus-4-1
"""

import argparse
import json
import os
import sys
from pathlib import Path

AUDIENCE_PROMPTS = {
    "engineering": {
        "label": "Engineering",
        "instructions": (
            "Write release notes for an internal engineering audience. "
            "Include the ticket ID, what changed technically, which systems "
            "were affected, the risk level, and rollout status for each item. "
            "Group by type (Feature, Bug Fix, Infra). Be precise and technical, "
            "this audience wants to know exactly what changed and what to watch. "
            "Keep each field (technical detail, affected systems, risk, status) "
            "to 1-2 sentences max, this needs to stay skimmable even when a "
            "release has 20+ items, not just the 6 in this sample."
        ),
    },
    "customer": {
        "label": "Customer-Facing",
        "instructions": (
            "Write release notes for external customers. Only include items "
            "that a customer would notice or care about (skip pure infra/internal "
            "changes unless they fix a customer-visible bug). Use plain language, "
            "no internal ticket IDs, no internal system names, no jargon. Frame "
            "everything as a benefit or a fix. Tone should be professional and "
            "matter-of-fact, like a real company's changelog, not promotional "
            "copy: no exclamation points, no superlatives (\"better than ever\", "
            "\"amazing\"), no marketing language. State what changed and why it "
            "matters in plain terms, one to two sentences per item."
        ),
    },
    "executive": {
        "label": "Executive / Leadership",
        "instructions": (
            "Write a short executive summary of this release for leadership. "
            "No ticket IDs, no deep technical detail. For each notable item, "
            "state the business impact (reliability, cost, customer experience, "
            "revenue risk) in one or two sentences. Call out anything high-risk "
            "or high-effort (e.g. major migrations) and its current status. "
            "Keep the whole thing to a few short paragraphs or a tight bulleted "
            "summary, this audience wants signal, not detail. Target under 300 "
            "words total, and do not pad items that have no real business impact "
            "just to make the list longer."
        ),
    },
}

DEFAULT_MODELS = {
    "claude": "claude-sonnet-4-5-20250929",
    "gemini": "gemini-2.5-flash",
}


def load_release(path: str) -> dict:
    with open(path, "r") as f:
        return json.load(f)


def build_prompt(release: dict, audience_key: str) -> str:
    audience = AUDIENCE_PROMPTS[audience_key]
    tickets_json = json.dumps(release["tickets"], indent=2)
    return f"""You are helping a technical program manager draft release notes.

Release: {release.get('release', 'Untitled release')}
Date: {release.get('release_date', 'unknown')}

Here is the raw ticket/change data for this release:

{tickets_json}

{audience['instructions']}

Write the release notes now. Output only the release notes, no preamble."""


def generate_with_claude(client, model: str, prompt: str) -> str:
    resp = client.messages.create(
        model=model,
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(
        block.text for block in resp.content if getattr(block, "type", None) == "text"
    ).strip()


def generate_with_gemini(client, model: str, prompt: str) -> str:
    resp = client.models.generate_content(model=model, contents=prompt)
    return (resp.text or "").strip()


def generate_with_template(release: dict, audience_key: str) -> str:
    """Deterministic fallback so the script runs without an API key."""
    tickets = release["tickets"]
    lines = [f"# {release.get('release', 'Release Notes')} ({audience_key} - template mode)\n"]

    if audience_key == "engineering":
        by_type = {}
        for t in tickets:
            by_type.setdefault(t["type"], []).append(t)
        for ttype, items in by_type.items():
            lines.append(f"## {ttype}")
            for t in items:
                lines.append(f"- **{t['id']}: {t['title']}**")
                lines.append(f"  - {t['summary']}")
                lines.append(f"  - Affected: {', '.join(t['affected_systems'])}")
                lines.append(f"  - Risk: {t['risk']}")
                lines.append(f"  - Status: {t['status']}")
            lines.append("")

    elif audience_key == "customer":
        lines.append("## What's new")
        for t in tickets:
            if t["type"] == "Infra":
                continue
            lines.append(f"- {t['title'].strip().rstrip('.')}.")
        lines.append("")

    else:  # executive
        lines.append("## Summary")
        for t in tickets:
            lines.append(f"- **{t['title']}** - status: {t['status']}. Risk: {t['risk'].split(' - ')[0]}.")
        lines.append("")

    lines.append("_Generated in template mode. Set ANTHROPIC_API_KEY or GEMINI_API_KEY for AI-generated summaries._")
    return "\n".join(lines)


def resolve_provider(requested: str):
    """Returns (provider_name_or_None, client_or_None). None means template mode."""
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    gemini_key = os.environ.get("GEMINI_API_KEY")

    def make_claude():
        try:
            import anthropic
            return anthropic.Anthropic(api_key=anthropic_key)
        except ImportError:
            print("anthropic package not installed (pip install anthropic).", file=sys.stderr)
            return None

    def make_gemini():
        try:
            from google import genai
            return genai.Client(api_key=gemini_key)
        except ImportError:
            print("google-genai package not installed (pip install google-genai).", file=sys.stderr)
            return None

    if requested == "template":
        return None, None

    if requested == "claude":
        if not anthropic_key:
            print("ANTHROPIC_API_KEY not set, falling back to template mode.", file=sys.stderr)
            return None, None
        client = make_claude()
        return ("claude", client) if client else (None, None)

    if requested == "gemini":
        if not gemini_key:
            print("GEMINI_API_KEY not set, falling back to template mode.", file=sys.stderr)
            return None, None
        client = make_gemini()
        return ("gemini", client) if client else (None, None)

    # auto: prefer whichever key is set, Claude first if both are present
    if anthropic_key:
        client = make_claude()
        if client:
            return "claude", client
    if gemini_key:
        client = make_gemini()
        if client:
            return "gemini", client
    return None, None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", help="Path to release/ticket JSON file")
    parser.add_argument("--out", default="output", help="Output directory (default: output/)")
    parser.add_argument(
        "--provider",
        choices=["auto", "claude", "gemini", "template"],
        default="auto",
        help="Which AI provider to use (default: auto-detect from whichever API key is set)",
    )
    parser.add_argument("--model", default=None, help="Model name override (defaults per provider)")
    args = parser.parse_args()

    release = load_release(args.input)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    provider, client = resolve_provider(args.provider)
    model = args.model or (DEFAULT_MODELS.get(provider) if provider else None)

    if provider:
        print(f"Using provider: {provider} (model: {model})\n")
    else:
        print("Falling back to template mode (see any message above for the reason).\n")

    for audience_key, audience in AUDIENCE_PROMPTS.items():
        if client:
            prompt = build_prompt(release, audience_key)
            try:
                if provider == "claude":
                    text = generate_with_claude(client, model, prompt)
                else:
                    text = generate_with_gemini(client, model, prompt)
            except Exception as e:
                print(f"{provider} call failed for {audience_key} ({e}), falling back to template.", file=sys.stderr)
                text = generate_with_template(release, audience_key)
        else:
            text = generate_with_template(release, audience_key)

        out_path = out_dir / f"release_notes_{audience_key}.md"
        out_path.write_text(text + "\n")
        print(f"=== {audience['label']} ===")
        print(text)
        print()
        print(f"(written to {out_path})\n")


if __name__ == "__main__":
    main()
