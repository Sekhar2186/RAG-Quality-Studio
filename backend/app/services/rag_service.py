
import json
import os
from urllib import error, request


OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://127.0.0.1:11434",
).rstrip("/")

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen2.5:1.5b",
)


class RAGGenerationError(Exception):
    pass


def build_prompt(question: str, chunks: list[dict]) -> str:
    passages = []

    for index, chunk in enumerate(chunks, start=1):
        source_id = chunk["vector_id"]

        passages.append(
            f"[Source {index}: {source_id}]\n"
            f"{chunk['text']}"
        )

    context = "\n\n".join(passages)

    return f"""You are a university helpdesk assistant.

Answer the student's question using ONLY the
provided source passages.

Rules:
1. Do not use outside knowledge.
2. Do not invent university policies.
3. If the sources do not contain the answer,
   respond: "I could not find this information
   in the uploaded university documents."
4. Keep the answer clear and concise.
5. When making a factual claim, cite its source
   using the exact source ID in square brackets,
   for example [chunk_12].
6. Never cite a source that was not provided.

SOURCE PASSAGES:
{context}

STUDENT QUESTION:
{question}

ANSWER:"""


def generate_with_ollama(
    prompt: str,
    model: str = OLLAMA_MODEL,
) -> dict:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0,
            "num_predict": 256,
            "num_ctx": 2048,
        },
    }

    data = json.dumps(payload).encode("utf-8")

    http_request = request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=data,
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
        raise RAGGenerationError(
            f"Ollama returned HTTP {exc.code}. "
            "Check that the requested model is installed."
        ) from exc

    except (error.URLError, TimeoutError) as exc:
        raise RAGGenerationError(
            "Cannot connect to Ollama, or generation timed out. "
            "Check that Ollama is running."
        ) from exc

    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RAGGenerationError(
            "Ollama returned an invalid response."
        ) from exc

    answer = result.get("response", "").strip()

    if not answer:
        raise RAGGenerationError(
            "Ollama returned an empty answer."
        )

    return {
        "answer": answer,
        "model": result.get("model", model),
        "total_duration": result.get("total_duration"),
        "eval_count": result.get("eval_count"),
    }
