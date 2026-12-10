
import re
import json
import unicodedata
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    BASE_DIR / "data" / "processed" / "extracted_pages.json"
)

OUTPUT_FILE = (
    BASE_DIR / "data" / "processed" / "cleaned_pages.json"
)


def clean_text(text):

    # Normalize Unicode characters
    text = unicodedata.normalize("NFC", text)

    # Remove invisible characters
    text = text.replace("\u200b", "")
    text = text.replace("\ufeff", "")

    # Normalize line endings
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Replace tabs with spaces
    text = text.replace("\t", " ")

    # Remove repeated spaces
    text = re.sub(r"[ ]{2,}", " ", text)

    # Remove unnecessary spaces around line breaks
    text = re.sub(r" *\n *", "\n", text)

    # Remove excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def preprocess_documents():

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        documents = json.load(file)

    cleaned_documents = []

    original_characters = 0
    cleaned_characters = 0

    for document in documents:

        original_text = document["text"]

        cleaned_text = clean_text(original_text)

        original_characters += len(original_text)
        cleaned_characters += len(cleaned_text)

        if not cleaned_text:
            continue

        cleaned_documents.append({
            **document,
            "text": cleaned_text
        })

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:

        json.dump(
            cleaned_documents,
            file,
            ensure_ascii=False,
            indent=4
        )

    print("=" * 50)
    print("TEXT CLEANING SUMMARY")
    print("=" * 50)

    print(f"Original pages: {len(documents)}")
    print(f"Cleaned pages: {len(cleaned_documents)}")

    print(f"Original characters: {original_characters}")
    print(f"Cleaned characters: {cleaned_characters}")

    print(f"Output file: {OUTPUT_FILE}")

    if cleaned_documents:

        print("\nSample cleaned text:")
        print(cleaned_documents[0]["text"][:700])


if __name__ == "__main__":
    preprocess_documents()
