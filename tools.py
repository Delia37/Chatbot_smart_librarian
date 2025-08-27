from typing import Dict
import json
from pathlib import Path

DATA_PATH = Path(__file__).parent / "data" / "book_summaries.json"

def load_summaries_dict() -> Dict[str, str]:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return {item["title"]: item["summary"] for item in data}

def get_summary_by_title(title: str) -> str:
    summaries = load_summaries_dict()
    if title in summaries:
        return summaries[title]
    for k, v in summaries.items():
        if k.lower() == title.lower():
            return v
    return "No summary found for this title."
