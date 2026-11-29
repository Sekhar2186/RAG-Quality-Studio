
import json
import os
from urllib import error, request


OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://127.0.0.1:11434",
).rstrip("/")

JUDGE_MODEL = os.getenv(
    "OLLAMA_JUDGE_MODEL",
    "qwen2.5:1.5b",
)


class FaithfulnessError(Exception):
    pass


def call_faithfulness_judge(prompt: str) -> dict:
    """
    Send a prompt to the local Ollama model
    and return its parsed JSON response.
    """
    payload = {
        "model": JUDGE_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0,
            "num_predict": 700,
            "num_ctx": 3072,
        },
    }

    body = json.dumps(payload).encode("utf-8")

    http_request = request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=body,
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with request.urlopen(
            http_request,
            timeout=180,
        ) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

    except error.HTTPError as exc:
        raise FaithfulnessError(
            f"Ollama judge returned HTTP {exc.code}."
        ) from exc

    except (error.URLError, TimeoutError) as exc:
        raise FaithfulnessError(
            "Cannot connect to the local Ollama judge."
        ) from exc

    except (ValueError, UnicodeDecodeError) as exc:
        raise FaithfulnessError(
            "Ollama returned invalid response JSON."
        ) from exc

    raw_response = result.get("response", "")

    try:
        parsed = json.loads(raw_response)
    except (TypeError, ValueError) as exc:
        raise FaithfulnessError(
            "Judge output is not valid JSON."
        ) from exc

    if not isinstance(parsed, dict):
        raise FaithfulnessError(
            "Judge output must be a JSON object."
        )

    return parsed
