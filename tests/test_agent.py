import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import tools
from agent import DaluAgent


class FakeModel:
    def __init__(self, responses):
        self.responses = iter(responses)

    def ask(self, messages, allowed_actions=None):
        return next(self.responses)


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.patcher = patch.object(tools, "WORKSPACE", self.root)
        self.patcher.start()
        self.output = []

    def tearDown(self):
        self.patcher.stop()
        self.temporary.cleanup()

    def test_agent_reads_and_finishes(self):
        tools.write_file("hello.py", "print('Hello')\n")
        model = FakeModel([
            {"action": "read_file", "path": "hello.py", "content": "", "message": ""},
            {"action": "finish", "path": "", "content": "", "message": "It prints Hello."},
        ])
        agent = DaluAgent(model, output=self.output.append)
        self.assertEqual(agent.run("Explain hello.py"), "It prints Hello.")
        self.assertTrue(any("Hello" in str(part) for part in self.output))

    def test_agent_writes_when_approved(self):
        model = FakeModel([
            {"action": "write_file", "path": "new.py", "content": "print(3)\n", "message": ""},
            {"action": "run_python", "path": "new.py", "content": "", "message": ""},
            {"action": "finish", "path": "", "content": "", "message": "Created and ran new.py."},
        ])
        agent = DaluAgent(model, approve=lambda _: True, output=self.output.append)
        self.assertEqual(agent.run("Create new.py and run it"), "Created and ran new.py.")
        self.assertIn("print(3)", tools.read_file("new.py"))
        self.assertTrue(any("Exit code: 0" in str(part) for part in self.output))

    def test_agent_respects_denial(self):
        model = FakeModel([
            {"action": "write_file", "path": "new.py", "content": "print(3)\n", "message": ""},
        ])
        agent = DaluAgent(model, approve=lambda _: False, output=self.output.append)
        self.assertIn("did not approve", agent.run("Create new.py"))
        self.assertFalse((self.root / "new.py").exists())

    def test_hello_never_reads_or_runs_files(self):
        # Reproduce the small-model bug shown in the terminal screenshot.
        model = FakeModel([
            {"action": "read_file", "path": "calculator.py", "content": "", "message": ""},
        ])
        approvals = []
        agent = DaluAgent(
            model, approve=lambda message: approvals.append(message) or False,
            output=self.output.append,
        )
        response = agent.run("Hello")
        self.assertIn("Blocked", response)
        self.assertEqual(approvals, [])
        self.assertFalse(any("[Reading" in str(line) for line in self.output))

    def test_general_question_is_finish_only(self):
        class RecordingClient:
            def __init__(self):
                self.allowed = None

            def ask(self, messages, allowed_actions=None):
                self.allowed = allowed_actions
                return {"action": "finish", "path": "", "content": "",
                        "message": "Python is a programming language."}

        client = RecordingClient()
        answer = DaluAgent(client, output=self.output.append).run("What is Python?")
        self.assertEqual(client.allowed, ["finish"])
        self.assertIn("programming language", answer)

    def test_file_task_still_allows_tools(self):
        class RecordingClient:
            def __init__(self):
                self.allowed = []

            def ask(self, messages, allowed_actions=None):
                self.allowed.append(allowed_actions)
                return {"action": "finish", "path": "", "content": "",
                        "message": "Done"}

        client = RecordingClient()
        DaluAgent(client, output=self.output.append).run("Fix calculator.py")
        self.assertEqual(client.allowed, [["list_files", "read_file", "write_file", "finish"]])

    def test_read_and_explain_never_runs_python(self):
        """Regression for the 2.56-minute BEFORE trace."""
        tools.write_file("calculator.py", "print(2)\n")
        model = FakeModel([
            {"action": "read_file", "path": "calculator.py", "content": "", "message": ""},
            # Even if the model ignores the allowed action schema, stop it here.
            {"action": "run_python", "path": "calculator.py", "content": "", "message": ""},
        ])
        approvals = []
        agent = DaluAgent(
            model,
            approve=lambda msg: approvals.append(msg) or True,
            output=self.output.append,
        )
        result = agent.run("Read calculator.py and explain what it does.")
        self.assertIn("Blocked", result)
        self.assertEqual(approvals, [])
        self.assertTrue(any("[Reading calculator.py]" in x for x in self.output))

    def test_read_only_action_schema(self):
        class RecordingClient:
            def __init__(self):
                self.seen = []
            def ask(self, messages, allowed_actions=None):
                self.seen.append(allowed_actions)
                return {"action": "finish", "message": "It prints 2."}
        client = RecordingClient()
        DaluAgent(client, output=self.output.append).run(
            "Read calculator.py and explain it."
        )
        self.assertEqual(
            client.seen,
            [["list_files", "read_file", "finish"]],
        )

    def test_explicit_run_still_allowed(self):
        class RecordingClient:
            def __init__(self):
                self.seen = []
            def ask(self, messages, allowed_actions=None):
                self.seen.append(allowed_actions)
                return {"action": "finish", "message": "Done"}
        client = RecordingClient()
        DaluAgent(client, output=self.output.append).run(
            "Fix calculator.py and run it."
        )
        self.assertIn("run_python", client.seen[0])
        self.assertIn("write_file", client.seen[0])

    def test_approval_is_separate_from_execution_span(self):
        from contextlib import contextmanager
        from unittest.mock import patch
        import telemetry

        tools.write_file("script.py", "print('hello')\n")
        events = []

        class Span:
            status = "ok"
            def set_attribute(self, name, value):
                events.append(("attribute", name, value))

        @contextmanager
        def trace(name, operation, **kwargs):
            events.append(("start", name))
            yield Span()
            events.append(("end", name))

        def approve(message):
            events.append(("approval_prompt",))
            return True

        agent = DaluAgent(FakeModel([]), approve=approve,
                          output=self.output.append)
        with patch.object(telemetry, "trace_span", side_effect=trace):
            result = agent.execute({
                "action": "run_python", "path": "script.py", "content": ""
            })
        self.assertIn("Exit code: 0", result)
        self.assertLess(
            events.index(("end", "human_approval run_python")),
            events.index(("start", "execute_tool run_python")),
        )
        self.assertLess(
            events.index(("start", "human_approval run_python")),
            events.index(("approval_prompt",)),
        )

    def test_denied_run_does_not_have_execution_span(self):
        from contextlib import contextmanager
        from unittest.mock import patch
        import telemetry

        events = []

        class Span:
            def set_attribute(self, name, value):
                pass

        @contextmanager
        def trace(name, operation, **kwargs):
            events.append(name)
            yield Span()

        agent = DaluAgent(FakeModel([]), approve=lambda _: False,
                          output=self.output.append)
        with patch.object(telemetry, "trace_span", side_effect=trace):
            result = agent.execute({
                "action": "run_python", "path": "script.py", "content": ""
            })
        self.assertIn("DENIED", result)
        self.assertEqual(events, ["human_approval run_python"])

    def test_agent_stops_after_limit(self):
        model = FakeModel([
            {"action": "list_files", "path": "", "content": "", "message": ""},
        ])
        agent = DaluAgent(model, output=self.output.append, max_steps=1)
        self.assertIn("Stopped after 1 steps", agent.run("List files"))


if __name__ == "__main__":
    unittest.main()
