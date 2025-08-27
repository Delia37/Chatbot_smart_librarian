from typing import List, Dict, Any
import os, json
from pathlib import Path
import chromadb
from chromadb.utils import embedding_functions

DATA_PATH = Path(__file__).parent / "data" / "book_summaries.json"
CHROMA_DIR = Path(__file__).parent / ".chroma"

def _get_openai_embedding_fn():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")
    return embedding_functions.OpenAIEmbeddingFunction(
        api_key=api_key, model_name="text-embedding-3-small"
    )

def init_collection() -> "chromadb.api.types.Collection":
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    ef = _get_openai_embedding_fn()
    coll = client.get_or_create_collection(
        "book_summaries", embedding_function=ef
    )
    # Ingest once
    if coll.count() == 0:
        data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        ids, docs, metas = [], [], []
        for i, item in enumerate(data):
            ids.append(f"book-{i}")
            # Use a dense document for retrieval
            doc = (
                f"Title: {item['title']}\n"
                f"Themes: {', '.join(item['themes'])}\n"
                f"Summary: {item['summary']}"
            )
            docs.append(doc)
            # IMPORTANT: metadata values must be scalars (no lists)
            metas.append({
                "title": item["title"],
                "themes": ", ".join(item["themes"])  # store as string
            })
        coll.add(ids=ids, documents=docs, metadatas=metas)
    return coll

def retrieve(query: str, n_results: int = 5) -> List[Dict[str, Any]]:
    coll = init_collection()
    res = coll.query(query_texts=[query], n_results=n_results)
    out: List[Dict[str, Any]] = []
    # Guard for empty results
    if not res.get("ids") or not res["ids"][0]:
        return out
    for i in range(len(res["ids"][0])):
        out.append({
            "id": res["ids"][0][i],
            "document": res["documents"][0][i],
            "distance": res.get("distances", [[None]])[0][i],
            "metadata": res["metadatas"][0][i],
        })
    return out
