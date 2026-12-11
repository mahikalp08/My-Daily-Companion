"""test_models.py - finds which Groq models support tool calling for your key."""

import os
import sys

from openai import OpenAI

key = os.environ.get("GROQ_API_KEY")
if not key:
    sys.exit("GROQ_API_KEY is not set in this terminal.")

client = OpenAI(api_key=key, base_url="https://api.groq.com/openai/v1")

SKIP = ("whisper", "guard", "tts", "orpheus", "playai", "embed", "safeguard")

tool = {
    "type": "function",
    "function": {
        "name": "get_time",
        "description": "Returns the current time.",
        "parameters": {"type": "object", "properties": {}},
    },
}

models = sorted(m.id for m in client.models.list().data)
working = []

for model in models:
    if any(word in model.lower() for word in SKIP):
        continue
    try:
        r = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "What time is it? Use the tool."}],
            tools=[tool],
            tool_choice="auto",
            max_tokens=100,
        )
        called = bool(r.choices[0].message.tool_calls)
        print(f"OK     {model}  (used the tool: {'yes' if called else 'no'})")
        working.append((model, called))
    except Exception as exc:
        reason = str(exc).replace("\n", " ")[:70]
        print(f"FAILED {model}  - {reason}")

print()
good = [m for m, called in working if called]
if good:
    print("Best choices (they called the tool correctly):")
    for m in good:
        print("  ", m)
else:
    print("No model called the tool. Paste this output to Claude.")
