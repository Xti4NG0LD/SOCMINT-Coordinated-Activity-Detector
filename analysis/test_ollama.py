
import json
import urllib.request

OLLAMA_URL = "http://localhost:11434/api/chat"

payload = {
    "model": "qwen3.5:4b",
    "messages": [
        {
            "role": "user",
            "content": (
                "Extract the factual claims from this text. "
                "Return JSON with a claims array containing "
                "claim_text, entities, and claim_type. "
                "Text: Microsoft announced a security vulnerability "
                "affecting Azure API Management."
            )
        }
    ],
    "stream": False,
    "format": "json"
}

request = urllib.request.Request(
    OLLAMA_URL,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST"
)

try:
    with urllib.request.urlopen(request, timeout=120) as response:
        result = json.loads(response.read().decode("utf-8"))

    ai_output = json.loads(result["message"]["content"])

    print("OLLAMA CONNECTION SUCCESSFUL")
    print(json.dumps(ai_output, indent=4, ensure_ascii=False))

except Exception as error:
    print("OLLAMA CONNECTION FAILED")
    print(error)
