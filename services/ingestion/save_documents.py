
import json
from pathlib import Path
from pdf_parser import load_documents


BASE_DIR = Path(__file__).resolve().parents[2]

OUTPUT_DIR = BASE_DIR / "data" / "processed"

OUTPUT_FILE = OUTPUT_DIR / "extracted_pages.json"


def save_documents():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    documents = load_documents()

    if not documents:
        raise RuntimeError("No documents extracted.")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:

        json.dump(
            documents,
            file,
            ensure_ascii=False,
            indent=4
        )

    print(f"\nTotal pages saved: {len(documents)}")
    print(f"Saved extracted text to: {OUTPUT_FILE}")


if __name__ == "__main__":
    save_documents()
