import json

from app.config import settings
from app.services.rag import RetrievalService
from app.services.storage import Storage


def load_dataset(path: str = "evaluation/dataset.jsonl"):
    with open(path, encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def main():
    storage = Storage(settings.db_path)
    rag = RetrievalService(storage)
    dataset = load_dataset()
    print(f"Evaluation cases: {len(dataset)}")
    for case in dataset:
        results = rag.retrieve("default", case["question"], limit=5)
        print(json.dumps({
            "id": case["id"],
            "retrieved": len(results),
            "unanswerable": case["unanswerable"],
        }))


if __name__ == "__main__":
    main()
