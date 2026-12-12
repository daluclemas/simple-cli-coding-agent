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
        self.assertEqual(agent.run("Create new.py"), "Created and ran new.py.")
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
        self.assertIn("without opening files", response)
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
        self.assertEqual(client.allowed, [None])

    def test_agent_stops_after_limit(self):
        model = FakeModel([
            {"action": "list_files", "path": "", "content": "", "message": ""},
        ])
        agent = DaluAgent(model, output=self.output.append, max_steps=1)
        self.assertIn("Stopped after 1 steps", agent.run("List files"))


if __name__ == "__main__":
    unittest.main()
