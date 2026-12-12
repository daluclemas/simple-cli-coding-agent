"""Communicate with Ollama's local HTTP API without a cloud key."""
import json

import telemetry
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from config import CONTEXT_WINDOW, MODEL, OLLAMA_URL

ACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["list_files", "read_file", "write_file", "run_python", "finish"]},
        "path": {"type": "string"},
        "content": {"type": "string"},
        "message": {"type": "string"},
    },
    "required": ["action", "path", "content", "message"],
    "additionalProperties": False,
}


class OllamaError(Exception):
    """Model communication error."""


class OllamaClient:
    def __init__(self, model=MODEL, url=OLLAMA_URL):
        self.model = model
        self.url = url

    def ask(self, messages, allowed_actions=None):
        # Limit the JSON schema to finish for ordinary conversation.
        schema = ACTION_SCHEMA
        if allowed_actions is not None:
            schema = {
                **ACTION_SCHEMA,
                "properties": {
                    **ACTION_SCHEMA["properties"],
                    "action": {"type": "string", "enum": list(allowed_actions)},
                },
            }
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "format": schema,
            "options": {"temperature": 0, "num_ctx": CONTEXT_WINDOW, "num_predict": 900},
        }
        request = Request(
            f"{self.url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        # Ollama gives us true input/output token counts in its response.
        with telemetry.trace_span(
            f"chat {self.model}", "chat",
            **{
                "gen_ai.provider.name": "ollama",
                "gen_ai.request.model": self.model,
            },
        ) as span:
            telemetry.record_messages(span, "gen_ai.input.messages", messages)
            try:
                with urlopen(request, timeout=300) as response:
                    data = json.load(response)
            except HTTPError as error:
                telemetry.record_failure(span, "OllamaHTTPError")
                details = error.read(500).decode("utf-8", errors="replace")
                raise OllamaError(f"Ollama returned HTTP {error.code}: {details}") from error
            except (URLError, TimeoutError, OSError) as error:
                telemetry.record_failure(span, type(error).__name__)
                raise OllamaError(
                    f"Cannot reach Ollama. Start it and check installed model '{self.model}' with ollama list. ({error})"
                ) from error

            telemetry.record_ollama_usage(span, data)
            try:
                decision = json.loads(data["message"]["content"])
            except (KeyError, TypeError, json.JSONDecodeError) as error:
                telemetry.record_failure(span, "InvalidModelJSON")
                raise OllamaError("The model did not return valid JSON.") from error
            if not isinstance(decision, dict):
                telemetry.record_failure(span, "InvalidModelJSON")
                raise OllamaError("The model returned JSON but not an object.")
            telemetry.record_messages(
                span, "gen_ai.output.messages",
                [{"role": "assistant", "content": data["message"]["content"]}],
            )
            return decision
