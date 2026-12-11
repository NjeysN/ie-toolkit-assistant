"""Prints the model names this API key can use for text generation (listing doesn't use generation quota)."""
import os

from google import genai

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
for m in client.models.list():
    actions = getattr(m, "supported_actions", None) or []
    if "generateContent" in actions:
        print(m.name.removeprefix("models/"), "|", m.display_name)
