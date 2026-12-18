"""Optional, privacy-first Sentry Agent Tracing for Dalu.

No DSN means no data leaves the computer. Raw code/prompt capture is opt-in.
Requires sentry-sdk 3.x when enabled.
"""
import json
import os
import uuid
from contextlib import contextmanager

try:
    import sentry_sdk
    import sentry_sdk.ai
except ImportError:
    sentry_sdk = None

ENABLED = False
CAPTURE_CONTENT = os.getenv("DALU_SENTRY_CAPTURE_CONTENT", "0") == "1"


class _NoopSpan:
    status = "ok"

    def set_attribute(self, name, value):
        pass


def setup_sentry():
    """Turn tracing on only when the user supplies their Sentry DSN."""
    global ENABLED
    dsn = os.getenv("SENTRY_DSN", "").strip()
    if not dsn:
        ENABLED = False
        return False
    if sentry_sdk is None:
        raise RuntimeError("Install dependencies with: python -m pip install -r requirements.txt")
    sentry_sdk.init(
        dsn=dsn,
        traces_sample_rate=1.0,
        environment="dalu-local",
        # Sentry SDK 3 removed send_default_pii. Restrict data collection
        # explicitly so we do not upload private prompts or local variables.
        data_collection={
            "user_info": False,
            "gen_ai": {"inputs": False, "outputs": False},
            "stack_frame_variables": False,
            "frame_context_lines": 0,
            "http_bodies": [],
            "graphql": {"document": False, "variables": False},
            "database_query_data": False,
            "queues": False,
            "http_headers": {"request": {"mode": "off"}},
            "cookies": {"mode": "off"},
            "url_query_params": {"mode": "off"},
        },
    )
    ENABLED = True
    new_conversation()
    return True


def new_conversation():
    """Use a random session ID to group related AI spans."""
    if ENABLED:
        sentry_sdk.ai.set_conversation_id(str(uuid.uuid4()))


def flush():
    """Upload pending spans before the short-running CLI process exits."""
    if ENABLED:
        sentry_sdk.flush(timeout=4)


@contextmanager
def trace_span(name, operation, **attributes):
    """Agent/model/tool span, or a no-op when Sentry is not configured."""
    if not ENABLED:
        yield _NoopSpan()
        return
    fields = {
        "sentry.op": f"gen_ai.{operation}",
        "gen_ai.operation.name": operation,
        "gen_ai.agent.name": "Dalu",
        **attributes,
    }
    with sentry_sdk.start_span(name=name, attributes=fields) as span:
        yield span


def record_failure(span, error_type, message=""):
    """Let Sentry find caught tool/model failures too."""
    span.status = "error"
    span.set_attribute("error.type", error_type)
    if message:
        span.set_attribute("sentry.status.message", message[:180])


def record_ollama_usage(span, result):
    """Read actual token usage returned by Ollama, not rough estimates."""
    span.set_attribute("gen_ai.response.model", str(result.get("model") or "unknown"))
    input_tokens = result.get("prompt_eval_count")
    output_tokens = result.get("eval_count")
    if isinstance(input_tokens, int) and input_tokens >= 0:
        span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
    if isinstance(output_tokens, int) and output_tokens >= 0:
        span.set_attribute("gen_ai.usage.output_tokens", output_tokens)
    if isinstance(input_tokens, int) and isinstance(output_tokens, int):
        span.set_attribute("gen_ai.usage.total_tokens", input_tokens + output_tokens)
    duration = result.get("total_duration")
    if isinstance(duration, int) and duration >= 0:
        span.set_attribute("dalu.ollama.total_duration_ms", round(duration / 1_000_000, 2))


def record_messages(span, field, messages):
    """OFF by default: manual Sentry attributes do not get automatic redaction."""
    if not CAPTURE_CONTENT or not ENABLED:
        return
    safe_shape = []
    for message in messages:
        content = message.get("content", "")
        if isinstance(content, str):
            safe_shape.append({
                "role": message.get("role", "user"),
                "parts": [{"type": "text", "content": content[:4000]}],
            })
    span.set_attribute(field, json.dumps(safe_shape))
