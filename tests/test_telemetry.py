import unittest
from unittest.mock import patch

import telemetry


class FakeSpan:
    def __init__(self):
        self.data = {}
        self.status = "ok"

    def set_attribute(self, name, value):
        self.data[name] = value


class TelemetryTests(unittest.TestCase):
    def test_disabled_without_dsn(self):
        with patch.dict("os.environ", {"SENTRY_DSN": ""}):
            self.assertFalse(telemetry.setup_sentry())
        with telemetry.trace_span("invoke_agent Dalu", "invoke_agent") as span:
            span.set_attribute("test", "works")

    def test_real_ollama_tokens_not_estimates(self):
        span = FakeSpan()
        telemetry.record_ollama_usage(span, {
            "model": "gemma3:1b",
            "prompt_eval_count": 120,
            "eval_count": 34,
            "total_duration": 1200000000,
        })
        self.assertEqual(span.data["gen_ai.usage.input_tokens"], 120)
        self.assertEqual(span.data["gen_ai.usage.output_tokens"], 34)
        self.assertEqual(span.data["gen_ai.usage.total_tokens"], 154)
        self.assertEqual(span.data["dalu.ollama.total_duration_ms"], 1200.0)

    def test_missing_usage_is_not_invented(self):
        span = FakeSpan()
        telemetry.record_ollama_usage(span, {"model": "gemma3:1b"})
        self.assertNotIn("gen_ai.usage.input_tokens", span.data)

    def test_prompt_text_off_by_default(self):
        span = FakeSpan()
        with patch.object(telemetry, "CAPTURE_CONTENT", False), patch.object(telemetry, "ENABLED", True):
            telemetry.record_messages(
                span, "gen_ai.input.messages",
                [{"role": "user", "content": "private code"}]
            )
        self.assertEqual(span.data, {})

    def test_caught_failure_is_marked(self):
        span = FakeSpan()
        telemetry.record_failure(span, "ToolError")
        self.assertEqual(span.status, "error")
        self.assertEqual(span.data["error.type"], "ToolError")


if __name__ == "__main__":
    unittest.main()
