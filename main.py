"""Dalu command-line coding agent. Run with: python main.py."""
import argparse

import telemetry

from agent import DaluAgent
from config import MAX_STEPS, MODEL, WORKSPACE
from llm import OllamaClient
from tools import ToolError, list_files, read_file, run_python
from ui import DaluUI

HELP = """/help                  Show all commands
/files                 List files in workspace/
/read calculator.py    Display a file with syntax highlighting
/run calculator.py     Run one Python file (asks permission)
/model gemma3:1b       Change the AI model
/reset                 Clear chat history
/exit or /quit         Close Dalu

Or type a normal request:
  Find the bug in calculator.py, fix it, and run it.
  Create hello.py that prints Hello World, then run it.
"""


def start():
    parser = argparse.ArgumentParser(description="Dalu: local Python coding agent")
    parser.add_argument("--model", default=MODEL, help="Ollama model name")
    parser.add_argument("--prompt", help="Run one task without interactive chat")
    parser.add_argument("--steps", type=int, default=MAX_STEPS, help="Max actions per task")
    args = parser.parse_args()

    WORKSPACE.mkdir(parents=True, exist_ok=True)
    ui = DaluUI()
    tracing_enabled = telemetry.setup_sentry()
    if tracing_enabled:
        ui.info("Sentry tracing enabled. Agent, model, tool and token data will be sent.")
    client = OllamaClient(model=args.model)
    agent = DaluAgent(
        client, approve=ui.approval, output=ui.event,
        max_steps=max(1, min(args.steps, 30)),
    )
    ui.banner(client.model, WORKSPACE)

    if args.prompt:
        ui.answer(agent.run(args.prompt))
        return

    while True:
        try:
            text = ui.input().strip()
        except (EOFError, KeyboardInterrupt):
            ui.info("Goodbye!")
            break
        if not text:
            continue
        command = text.lower()
        if command in ("/exit", "/quit"):
            ui.info("Goodbye!")
            break
        if command == "/help":
            ui.help(HELP)
            continue
        if command == "/files":
            ui.files(list_files())
            continue
        if command == "/reset":
            agent.reset()
            telemetry.new_conversation()
            ui.info("Conversation reset.")
            continue
        if command.startswith("/model "):
            model_name = text[7:].strip()
            if not model_name:
                ui.error("You must provide a model name.")
                continue
            client.model = model_name
            agent.reset()
            telemetry.new_conversation()
            ui.info(f"Now using {client.model}")
            continue
        if command.startswith("/read "):
            filename = text[6:].strip()
            try:
                ui.code(read_file(filename), filename)
            except ToolError as error:
                ui.error(error)
            continue
        if command.startswith("/run "):
            filename = text[5:].strip()
            if not ui.approval(
                f"Run {filename}? Python code executes on your real computer, not a sandbox."
            ):
                ui.warn("Not run.")
                continue
            try:
                ui.files(run_python(filename))
            except ToolError as error:
                ui.error(error)
            continue
        ui.info("Thinking…")
        ui.answer(agent.run(text))


if __name__ == "__main__":
    try:
        start()
    finally:
        telemetry.flush()
