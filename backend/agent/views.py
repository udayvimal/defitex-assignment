import json

from django.http import StreamingHttpResponse
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from agent import loop
from core.errors import DomainError

MAX_MESSAGES = 20
MAX_CHARS = 4000


class ChatThrottle(UserRateThrottle):
    rate = "30/min"  # each message can cost several LLM calls


def _history(request) -> list[dict]:
    """Only plain user/assistant text is accepted: the client cannot inject system or tool messages."""
    messages = request.data.get("messages")
    if not isinstance(messages, list) or not messages:
        raise DomainError("Send 'messages': a list of {role, content}.")
    if len(messages) > MAX_MESSAGES:
        messages = messages[-MAX_MESSAGES:]
    history = []
    for m in messages:
        if not isinstance(m, dict) or m.get("role") not in ("user", "assistant"):
            raise DomainError("Each message needs role 'user' or 'assistant'.")
        content = m.get("content")
        if not isinstance(content, str) or not content.strip():
            raise DomainError("Each message needs non-empty text content.")
        if len(content) > MAX_CHARS:
            raise DomainError(f"Messages are limited to {MAX_CHARS} characters.")
        history.append({"role": m["role"], "content": content})
    if history[-1]["role"] != "user":
        raise DomainError("The last message must be from the user.")
    return history


@api_view(["POST"])
@throttle_classes([ChatThrottle])
def chat(request):
    result = loop.run(request.user, _history(request))
    return Response(result, status=503 if result["error"] else 200)


@api_view(["POST"])
@throttle_classes([ChatThrottle])
def chat_stream(request):
    """Server-sent events: one `data:` line per step, then the answer."""
    history = _history(request)
    user = request.user

    def events():
        for event in loop.run_events(user, history):
            yield f"data: {json.dumps(event, default=str)}\n\n"
        yield "data: {\"type\": \"done\"}\n\n"

    response = StreamingHttpResponse(events(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response
