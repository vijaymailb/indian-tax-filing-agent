"""End-to-end run: extract -> aggregate -> Claude agents (regime-advisor, return-reviewer) -> private/report.md.

Uses the Claude Agent SDK so the project's CLAUDE.md, subagents, skills, permissions and hooks all apply.
"""
import asyncio
import os
from pathlib import Path

from .aggregate import write_summary
from .extract import extract_inbox, format_report
from .figures import normalise_fy

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private"

AGENT_PROMPT = """Financial year {fy}. Work only with files in private/.
1. Read private/my-tax-data.md (if present) and private/summary.json.
2. Confirm residential status from my-tax-data.md (use `python -m itrhelper calc residency ...` if days are given).
3. Use the regime-advisor subagent to compare old vs new regime with `python -m itrhelper calc compare ...`
   (or `calc nri-interest` for NRIs with mainly NRO interest), using only numbers from the files.
4. Use the return-reviewer subagent for an independent check.
5. Write private/report.md with: residency, which ITR form, income summary, regime comparison with calculator
   outputs and warnings, TDS reconciliation (26AS/AIS), issues ranked by risk, deadlines, open items.
   Do not invent numbers. Do not claim to file anything."""


async def _run_agent(fy):
    from claude_agent_sdk import ClaudeAgentOptions, query  # lazy import
    opts = ClaudeAgentOptions(
        cwd=str(ROOT),
        setting_sources=["project"],  # loads CLAUDE.md, .claude/agents, skills, settings.json, hooks
        # "Task" and "Agent" are both listed because the subagent tool name differs between versions.
        allowed_tools=["Read", "Write", "Glob", "Grep", "Task", "Agent",
                       "Bash(python -m itrhelper calc:*)", "Bash(python3 -m itrhelper calc:*)"],
        permission_mode="default",
        max_turns=40,
    )
    async for msg in query(prompt=AGENT_PROMPT.format(fy=fy), options=opts):
        for block in getattr(msg, "content", []) or []:
            text = getattr(block, "text", None)
            if text:
                print(text)


def require_api_key():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise ValueError("ANTHROPIC_API_KEY is not set. Export your own key first (see README).")


def run(fy, inbox=None, confirm_upload=True, skip_extract=False, skip_agent=False, force=False):
    fy = normalise_fy(fy)
    inbox = Path(inbox) if inbox else PRIVATE / "inbox"
    extracted = PRIVATE / "extracted"
    if not skip_extract and inbox.exists() and any(inbox.iterdir()):
        require_api_key()
        if confirm_upload:
            ans = input(f"Send documents in {inbox} to the Anthropic API for extraction? [y/N] ")
            if ans.strip().lower() != "y":
                print("Aborted. Nothing was sent.")
                return
        print(format_report(extract_inbox(inbox, extracted, force=force)))
    s = write_summary(extracted, PRIVATE, fy)
    print(f"Summary written to private/extracted-summary.md ({len(s['needs_review'])} item(s) need review).")
    if not skip_agent:
        require_api_key()
        asyncio.run(_run_agent(fy))
        print("Done. Read private/report.md and check every open item before filing on incometax.gov.in.")
