
import hashlib
import io
import re

import fitz


MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_TEXT_LENGTH = 1_000_000

CHUNK_SIZE = 800
CHUNK_OVERLAP = 150


class DocumentProcessingError(ValueError):
    pass


def calculate_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def extract_text(
    filename: str,
    content: bytes,
) -> str:
    if not content:
        raise DocumentProcessingError(
            "The uploaded file is empty."
        )

    if len(content) > MAX_FILE_SIZE:
        raise DocumentProcessingError(
            "File exceeds the 5 MB limit."
        )

    extension = filename.lower().rsplit(".", 1)[-1]

    if extension == "txt":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise DocumentProcessingError(
                "TXT files must use UTF-8 encoding."
            )

    elif extension == "pdf":
        if not content.startswith(b"%PDF-"):
            raise DocumentProcessingError(
                "Invalid PDF file."
            )

        try:
            with fitz.open(
                stream=content,
                filetype="pdf",
            ) as document:
                if document.needs_pass:
                    raise DocumentProcessingError(
                        "Password-protected PDFs are not supported."
                    )

                pages = [
                    page.get_text("text")
                    for page in document
                ]

                text = "\n".join(pages)

        except DocumentProcessingError:
            raise
        except Exception as exc:
            raise DocumentProcessingError(
                "Unable to read the PDF."
            ) from exc

    else:
        raise DocumentProcessingError(
            "Only PDF and TXT files are supported."
        )

    text = clean_text(text)

    if not text:
        raise DocumentProcessingError(
            "No extractable text found in the document."
        )

    if len(text) > MAX_TEXT_LENGTH:
        raise DocumentProcessingError(
            "Extracted text exceeds the supported limit."
        )

    return text


def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")
    text = text.replace("\x00", "")

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def chunk_text(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[dict]:
    if chunk_size < 1:
        raise ValueError(
            "chunk_size must be positive"
        )

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "overlap must be between 0 and chunk_size - 1"
        )

    if not text.strip():
        return []

    chunks = []
    start = 0
    index = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))

        if end < len(text):
            minimum_end = start + chunk_size // 2

            candidates = [
                text.rfind("\n\n", minimum_end, end),
                text.rfind(". ", minimum_end, end),
                text.rfind(" ", minimum_end, end),
            ]

            boundary = max(candidates)

            if boundary > start:
                end = boundary + (
                    2 if text[boundary:boundary + 2]
                    in ("\n\n", ". ")
                    else 1
                )

        chunk = text[start:end]

        if chunk.strip():
            chunks.append(
                {
                    "chunk_index": index,
                    "text": chunk,
                    "start_char": start,
                    "end_char": end,
                }
            )
            index += 1

        if end >= len(text):
            break

        next_start = end - overlap

        if next_start <= start:
            next_start = start + 1

        start = next_start

    return chunks
