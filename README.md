# Dalu — Open-Source Python Coding Agent

Dalu is a small command-line **coding harness** written in Python. It uses a local Ollama AI model, defaulting to **Gemma 3 1B**, with no paid AI API key.

The agent can chat, list/read code files, suggest and write new code with your approval, run approved Python files, inspect results, and repeat until the task is finished or a step limit is reached.

## Requirements

- Python 3.10 or newer
- Ollama installed, running locally
- Gemma 3 1B downloaded (or another compatible Ollama model)
- Git Bash or another modern terminal on Windows, Linux or macOS

## Install and run (Windows Git Bash)

If you have not downloaded the model already:

~~~bash
ollama pull gemma3:1b
~~~

From your cloned repository:

~~~bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python main.py
~~~

If you previously created a .venv for this repo, activate it and just install the requirements.

## Test Dalu

Try the direct commands first:

~~~text
/files
/read calculator.py
~~~

Then ask Dalu in ordinary English:

~~~text
Find the bug in calculator.py, fix it, and run the file.
~~~

Watch the proposed change and **only approve it if it is safe**. Dalu runs Python on your real computer, not inside a secure sandbox.

Other commands:

- /help — show help
- /files — list workspace files
- /read calculator.py — show code with syntax highlighting
- /run calculator.py — run a Python file after approval
- /model gemma3:1b — switch Ollama models
- /reset — clear history
- /exit or /quit — leave Dalu

To run a single request from the terminal:

~~~bash
python main.py --prompt "Explain the bug in calculator.py"
~~~

## Markdown and code formatting in the terminal

The interface uses [Rich](https://rich.readthedocs.io/). Markdown answers display as formatted text, and fenced Python code blocks are syntax-highlighted without showing the literal triple backtick markers. The /read command shows highlighted code and line numbers, while file-edit previews display a colored diff before approval.

## How the harness works

1. **llm.py** asks Ollama for one structured JSON action (read, write, list, run, or finish).
2. **agent.py** validates the requested action, invokes the tool, and returns results to the model.
3. **tools.py** checks allowed file paths and limits file sizes.
4. **ui.py** displays Markdown, Python code, file changes, results and approval prompts.
5. The loop runs at most 12 steps by default.

This is a JSON-guided approach rather than native model tool calling, because the standard Gemma 3 1B model does not officially support native tool calls. Small models can make mistakes; the harness is functional but cannot guarantee that Gemma will choose the right action on every attempt.

## Folder structure

~~~text
main.py              Command-line entry point
agent.py             Action/check/execute/repeat loop
llm.py               Local Ollama connection
tools.py             File tools and execution checks
config.py            Model settings and limits
ui.py                Rich terminal formatting
workspace/           Folder Dalu is allowed to access
tests/               Automated Python unit tests
requirements.txt     Rich dependency
LICENSE              MIT license
~~~

The older lesson files describe_tools.py and practice/calculator.py are retained for learning. The **real agent** runs from main.py and works in workspace/, not practice/.

## Safety

- File operations are restricted to approved extensions inside workspace.
- Writes show a diff and require your permission.
- Running a Python file always requires permission.
- Python execution is **not sandboxed**. Even an approved script may access other files or the internet. Review code carefully and do not put private data into workspace.
- Commands other than running one approved Python file are not supported.
- Ollama runs at the local URL by default; be careful if you configure a remote server.

## Run automated tests

~~~bash
python -m unittest discover -s tests -v
~~~

The tests use fake model answers, so you do not need an AI model running to test the Python harness. Local end-to-end quality with Gemma needs to be tested on your own computer.

## Open source and MLH attribution

Built as a Python learning project inspired by Jon Gottfried's [15-minute Ruby coding agent workshop](https://github.com/jonmarkgo/15mincodingagent). Dalu implements its own Python harness and uses the MIT License. Gemma and Ollama have their own terms.

**Before submitting to MLH:** Make the GitHub repo public; do not commit secrets, personal files, or the virtual environment.


## Chat versus coding tasks

Messages such as `Hello` or `What is Python?` are treated as conversation.
For these requests Dalu limits the model to `finish`, so it cannot read or run
files accidentally. Requests such as `Read calculator.py`, `Fix calculator.py`,
or `Create hello.py and run it` enable the workspace tools.

This is a conservative, rule-based safeguard for the small Gemma 3 1B model.
For best results, mention the filename and desired action explicitly.


## Sentry Agent Tracing (optional)

Dalu can send **agent runs, Gemma/Ollama calls, tool calls, errors, and token counts**
to [Sentry](https://sentry.io/), using the Sentry Python SDK and manual agent tracing.
It works with the **same local Gemma model**. You do not need a paid model API.

**Privacy:** Sentry is an external online service. The model still runs locally,
but telemetry is sent to Sentry when you enable this feature. Tracing is OFF when
`SENTRY_DSN` is not set. By default Dalu records operation names, filenames,
durations, tool outcomes and token counts, **not prompt text, generated code or
file contents**. Only test with harmless example files.

1. Create a Sentry account and a **Python** project at https://sentry.io/.
2. In the Sentry project's **Client Keys (DSN)** settings, copy its DSN.
3. In **Git Bash** (do not paste your actual DSN into GitHub or screenshots):

   ~~~bash
   export SENTRY_DSN='paste-your-project-dsn-here'
   python -m pip install -r requirements.txt
   python main.py
   ~~~

4. In Dalu, ask: `Read calculator.py and explain the problem.`
   Then try `Fix calculator.py and run it.` Review every permission request.
5. In Sentry, open **Explore → Agents** or **Dashboards → AI Agents**
   and inspect the trace waterfall. You should see an `invoke_agent Dalu` span
   with child `chat gemma3:1b` and `execute_tool read_file` spans.
6. Check the model spans for `gen_ai.usage.input_tokens` and
   `gen_ai.usage.output_tokens`. These are the actual counts reported by Ollama,
   not guesses. Tool errors have an error status and an error type.
7. Take **real** screenshots of your own traces, find a failure or delay,
   improve the code, and capture another run for the challenge write-up.

If you want the **Conversations** view to show actual text, use **only fake
test prompts and files**, then opt in BEFORE starting Dalu:

~~~bash
export DALU_SENTRY_CAPTURE_CONTENT=1
python main.py
~~~

This deliberately sends user messages, system context including any visible tool
results, and model responses to Sentry. Do not enable it for private code.
Turn it off with `unset DALU_SENTRY_CAPTURE_CONTENT`.
To stop sending telemetry altogether, use `unset SENTRY_DSN` and restart Dalu.

Local Gemma does not have a per-token paid API fee. Sentry may not know this
custom model's price and may show unavailable/estimated cost. Your computer's
electricity and hardware costs are **not** measured by Sentry.

Sentry's manual instrumentation docs:
https://docs.sentry.io/platforms/python/agent-tracing/manual-instrumentation/
Sentry challenge: https://dev.to/challenges/sentry-2026-12-02

For the DEV submission, show a working demo, a Sentry trace screenshot,
measured latency, actual input/output token counts, a real problem found through
the traces, and a change you made because of it. Never invent Sentry measurements.


## Sentry challenge: action safety and accurate timing (after the first trace)

The original Sentry run showed an unnecessary `run_python` request after
a read-only task. It also showed a long `run_python` span because the trace
included time spent waiting for a person to approve execution.

**Updated behavior:**

- Dalu chooses the allowed actions from the user's request.
- `Read calculator.py and explain it` permits `list_files`, `read_file`,
  and `finish`. The model's JSON schema is restricted to these actions.
- Python checks the same action permission again before executing a tool.
- `Fix calculator.py and run it` permits reading, editing and executing
  because the user explicitly requested those actions.
- In Sentry, `human_approval run_python` measures waiting for a response.
  `execute_tool run_python` measures only the actual Python execution.
- If execution is denied, there is no `execute_tool run_python` span.

For an AFTER demonstration, ask the **same read-only question** used in your
BEFORE recording, then compare the tool names and duration. Keep genuine
screenshots from both versions; results can differ with the local model.
