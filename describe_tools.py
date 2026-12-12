import json
from ollama import chat

MODEL = "gemma3:1b"

SYSTEM_PROMPT = """
You are Dalu, a Python coding agent.

You can perform the following actions:

1. list_files
  Use this when you need to see what files exist.

2. read_file
  Use this when you need to read a file.

3. write_file
  Use this when you need to create a new file
  or change an existing file.

4. run_python
  Use this when you need to run Python code.

5. finish
  Use this when you have completed the task
  or need to answer a normal question.

Always choose the action needed to complete
the user's request.

If you need to perform several actions,
choose one action at a time.

Always respond with JSON.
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
