import json
from ollama import chat

MODEL = "gemma3:1b"

SYSTEM_PROMPT = """
You are Dalu, a Python coding assistant.

You have one available tool:

Tool name: read_file
Description: Reads a Python file from the practice folder.
Required information: filename

When the user asks you to inspect or explain a file,
choose the read_file action.

When the user asks a normal question,
choose the answer action.

Always respond using JSON.

For a file request:
{
    "action": "read_file",
    "filename": "calculator.py",
    "message": ""
}

For a normal question:
{
    "action": "answer",
    "filename": "",
    "message": "Your answer here"
}

Do not guess the contents of a file.
"""

question = input("You: ")

response = chat(model=MODEL,
                messages=[{
                    "role": "system",
                    "content": SYSTEM_PROMPT
                }, {
                    "role": "user",
                    "content": question
                }],
                format="json",
                options={"temperature": 0})

try:
  decision = json.loads(response.message.content)

  print("\nGemma's decision:")

  if decision.get("action") == "read_file":
    print("Tool requested: read_file")
    print("Filename:", decision.get("filename"))
    print("The tool has not been executed yet.")

  elif decision.get("action") == "answer":
    print("Dalu:", decision.get("message"))

  else:
    print("Gemma returned an unknown action.")

except (json.JSONDecodeError, TypeError):
  print("Gemma did not return valid JSON.")
