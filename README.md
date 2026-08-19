# Multi-Audience Release Notes Agent

A small prototype: feed it raw ticket/change data for a release, and it generates
three tailored release notes from the same source data:

- **Engineering** - technical detail, affected systems, risk level, rollout status
- **Customer-facing** - plain language, no jargon, no internal ticket IDs
- **Executive** - business impact and risk framing, no technical detail

This is the kind of thing a program manager would use to stop hand-writing three
versions of the same update for three audiences every release.

## How it works

1. `sample_tickets.json` holds a mock sprint's worth of tickets (features, bug
   fixes, an infra migration), the kind of data you'd normally pull from Jira.
2. `generate_release_notes.py` builds an audience-specific prompt for each of the
   three versions and sends it to an AI provider.
3. If you don't have an API key set for either provider, it falls back to a
   simple template so the script still runs end to end, useful for a quick
   demo, but the real value is in the AI-generated versions.

## Providers

The script supports two AI providers:

- **Claude** - set `ANTHROPIC_API_KEY`, uses the `anthropic` package
- **Gemini** - set `GEMINI_API_KEY`, uses the `google-genai` package (defaults to `gemini-3.6-flash`)

By default (`--provider auto`) it picks whichever key it finds, preferring
Claude if both are set. You can force one with `--provider claude` or
`--provider gemini`, or force the offline demo with `--provider template`.

## Running it

```bash
# install dependencies (only need the SDK for whichever provider you use)
pip install anthropic        # for Claude
pip install google-genai     # for Gemini

# with Claude
export ANTHROPIC_API_KEY=your-key-here
python3 generate_release_notes.py sample_tickets.json --out output/

# with Gemini
export GEMINI_API_KEY=your-key-here
python3 generate_release_notes.py sample_tickets.json --provider gemini --out output/

# without any key (template fallback, for a quick offline demo)
python3 generate_release_notes.py sample_tickets.json --out output/

# override the model
python3 generate_release_notes.py sample_tickets.json --provider gemini --model gemini-3.7-flash
```

Outputs land in `output/release_notes_engineering.md`,
`output/release_notes_customer.md`, and `output/release_notes_executive.md`,
and print to the console as they're generated.

## Swapping in real data

Replace `sample_tickets.json` with your own export, same shape, keyed by
`release`, `release_date`, and a `tickets` array. In a real setup, this step
would be a Jira API pull instead of a static file (query the sprint/release's
tickets and recent commits, filter to what's user-facing or notable).

## Where this goes next

This is deliberately the smallest useful slice of the bigger idea: an AI layer
that sits on top of Jira/Slack, keeps status synced automatically, and only
surfaces to a human program manager when something needs judgment (a
discrepancy between what a ticket says and what a Slack thread says, a risk
that needs sign-off, an audience-specific nuance the model got wrong). The
release notes step is a good first build because it's low-risk, high-visibility,
and easy to demo, the harder governance question (who owns catching it when
the AI is wrong) is the next layer up.
