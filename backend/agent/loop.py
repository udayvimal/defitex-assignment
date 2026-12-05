"""The agent loop: model -> tools -> model ... -> answer with checked citations.

`run_events` is a generator of events so the same code serves the JSON
endpoint (collect everything) and the streaming endpoint (send each event as
it happens: "Searching candidates…", "Found 3").
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Iterator

from django.utils import timezone

from agent import tools as agent_tools
from actions.views import serialize_proposal
from agent.llm import LLMClient, LLMError, get_client

PROMPTS_DIR = Path(__file__).parent / "prompts"
MAX_TOOL_ROUNDS = 6
MAX_TOOL_RESULT_CHARS = 12_000
HISTORY_LIMIT = 12
CITATION_RE = re.compile(r"\[((?:[CJP]\d+)(?:\s*,\s*[CJP]\d+)*)\]")


@lru_cache(maxsize=None)
def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")


def system_prompt(user) -> str:
    return load_prompt("system").format(
        today=timezone.localdate().strftime("%d %b %Y"),
        user_name=user.display_name,
        user_role=user.get_role_display(),
    )


def tool_schemas() -> list[dict]:
    return agent_tools.SCHEMAS


def execute_tool(name: str, raw_args: str, ctx: agent_tools.ToolContext) -> tuple[dict, dict]:
    """Returns (args, result). Errors become results so the model can recover."""
    try:
        args = json.loads(raw_args or "{}")
        if not isinstance(args, dict):
            raise ValueError
    except ValueError:
        return {}, {"error": "Arguments were not valid JSON. Try again."}
    fn = agent_tools.ALL_TOOLS.get(name)
    if fn is None:
        return args, {"error": f"Unknown tool '{name}'."}
    try:
        return args, fn(ctx, **args)
    except agent_tools.ToolError as exc:
        return args, {"error": str(exc)}
    except TypeError as exc:  # unexpected/missing argument names
        return args, {"error": f"Bad arguments: {exc}"}


def check_citations(answer: str, sources: dict[str, dict]) -> tuple[str, list[dict], list[str]]:
    """Keep citations a tool actually returned; drop invented ones.

    Returns (answer with invalid ids removed, cited sources in order, invalid ids).
    """
    cited: list[str] = []
    invalid: list[str] = []

    def replace(match: re.Match) -> str:
        ids = [i.strip() for i in match.group(1).split(",")]
        good = [i for i in ids if i in sources]
        invalid.extend(i for i in ids if i not in sources)
        for i in good:
            if i not in cited:
                cited.append(i)
        return f"[{', '.join(good)}]" if good else ""

    cleaned = CITATION_RE.sub(replace, answer)
    cleaned = re.sub(r"[ \t]+([.,;:])", r"\1", cleaned).strip()
    return cleaned, [sources[i] for i in cited], invalid


def run_events(user, history: list[dict], llm: LLMClient | None = None) -> Iterator[dict]:
    """Yields {"type": "step" | "answer" | "error", ...} events."""
    ctx = agent_tools.ToolContext(user=user)
    messages = [{"role": "system", "content": system_prompt(user)}, *history[-HISTORY_LIMIT:]]
    try:
        llm = llm or get_client()
        for _ in range(MAX_TOOL_ROUNDS):
            reply = llm.chat(messages, tools=tool_schemas())
            if not reply.tool_calls:
                answer, cited, invalid = check_citations(reply.content, ctx.sources)
                yield {"type": "answer", "content": answer, "sources": cited, "invalid_citations": invalid}
                return
            messages.append(reply.as_message())
            for call in reply.tool_calls:
                yield {"type": "step", "status": "running", "id": call.id, "tool": call.name,
                       "label": agent_tools.describe_call(call.name, _safe_args(call.arguments))}
                proposals_before = len(ctx.proposals)
                args, result = execute_tool(call.name, call.arguments, ctx)
                yield {"type": "step", "status": "done", "id": call.id, "tool": call.name,
                       "label": agent_tools.describe_result(call.name, result), "args": args}
                for action in ctx.proposals[proposals_before:]:
                    yield {"type": "proposal", "proposal": serialize_proposal(action)}
                content = json.dumps(result, default=str)
                if len(content) > MAX_TOOL_RESULT_CHARS:
                    content = content[:MAX_TOOL_RESULT_CHARS] + '..."(truncated: narrow the search)"'
                messages.append({"role": "tool", "tool_call_id": call.id, "content": content})
        yield {"type": "answer", "sources": [], "invalid_citations": [],
               "content": "I couldn't finish that within my step limit. Try asking a narrower question."}
    except LLMError as exc:
        yield {"type": "error", "message": str(exc)}


def _safe_args(raw: str) -> dict:
    try:
        args = json.loads(raw or "{}")
        return args if isinstance(args, dict) else {}
    except ValueError:
        return {}


def run(user, history: list[dict], llm: LLMClient | None = None) -> dict:
    """Non-streaming: collect all events into one response."""
    steps: list[dict] = []
    result = {"answer": "", "sources": [], "invalid_citations": [], "steps": steps, "proposals": [], "error": None}
    for event in run_events(user, history, llm):
        if event["type"] == "step" and event["status"] == "done":
            steps.append({k: event[k] for k in ("tool", "label", "args")})
        elif event["type"] == "proposal":
            result["proposals"].append(event["proposal"])
        elif event["type"] == "answer":
            result.update(answer=event["content"], sources=event["sources"],
                          invalid_citations=event["invalid_citations"])
        elif event["type"] == "error":
            result["error"] = event["message"]
    return result
