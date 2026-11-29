
import os
from pathlib import Path
from threading import Lock

import chromadb
from sentence_transformers import SentenceTransformer


BACKEND_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_VECTOR_DIR = BACKEND_ROOT / "data" / "chroma"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

COLLECTION_NAME = "rag_document_chunks"

_model = None
_model_lock = Lock()


def get_embedding_model():
    global _model

    if _model is None:
        with _model_lock:
            if _model is None:
                _model = SentenceTransformer(
                    MODEL_NAME,
                    device="cpu",
                )

    return _model


class VectorService:
    def __init__(self, persist_directory=None):
        directory = (
            persist_directory
            or os.getenv("CHROMA_PERSIST_DIR")
            or str(DEFAULT_VECTOR_DIR)
        )

        Path(directory).mkdir(
            parents=True,
            exist_ok=True,
        )

        self.client = chromadb.PersistentClient(
            path=str(directory),
        )

        self.collection = (
            self.client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
        )

    def embed_texts(self, texts):
        if not texts:
            return []

        model = get_embedding_model()

        vectors = model.encode(
            texts,
            batch_size=16,
            normalize_embeddings=True,
            show_progress_bar=False,
        )

        return vectors.tolist()

    @staticmethod
    def vector_id(chunk_id):
        return f"chunk_{chunk_id}"

    def index_chunks(self, project_id, chunks):
        if not chunks:
            return 0

        texts = [chunk.text for chunk in chunks]
        embeddings = self.embed_texts(texts)

        ids = [
            self.vector_id(chunk.id)
            for chunk in chunks
        ]

        metadatas = [
            {
                "project_id": int(project_id),
                "document_id": int(chunk.document_id),
                "chunk_id": int(chunk.id),
                "chunk_index": int(chunk.chunk_index),
            }
            for chunk in chunks
        ]

        for start in range(0, len(ids), 100):
            end = start + 100

            self.collection.upsert(
                ids=ids[start:end],
                documents=texts[start:end],
                embeddings=embeddings[start:end],
                metadatas=metadatas[start:end],
            )

        return len(ids)

    def search(self, project_id, question, top_k=3):
        if not question.strip():
            raise ValueError(
                "Question cannot be empty."
            )

        if top_k < 1 or top_k > 20:
            raise ValueError(
                "top_k must be between 1 and 20."
            )

        query_vector = self.embed_texts([question])[0]

        results = self.collection.query(
            query_embeddings=[query_vector],
            n_results=top_k,
            where={"project_id": int(project_id)},
            include=[
                "documents",
                "metadatas",
                "distances",
            ],
        )

        ids = results["ids"][0]
        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]

        matches = []

        for index, vector_id in enumerate(ids):
            metadata = metadatas[index]
            distance = float(distances[index])

            matches.append(
                {
                    "vector_id": vector_id,
                    "chunk_id": metadata["chunk_id"],
                    "document_id": metadata["document_id"],
                    "chunk_index": metadata["chunk_index"],
                    "text": documents[index],
                    "similarity": round(
                        max(0.0, min(1.0, 1.0 - distance)),
                        4,
                    ),
                }
            )

        return matches

    def delete_document(self, document_id):
        self.collection.delete(
            where={"document_id": int(document_id)}
        )

    def count(self):
        return self.collection.count()
