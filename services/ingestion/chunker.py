
import json
import uuid
import hashlib
import argparse
from pathlib import Path
from collections import Counter

from transformers import PreTrainedTokenizerFast
from huggingface_hub import hf_hub_download


BASE_DIR = Path(__file__).resolve().parents[2]

PROCESSED_DIR = BASE_DIR / "data" / "processed"

INPUT_FILE = PROCESSED_DIR / "cleaned_pages.json"

MODEL_NAME = "nomic-ai/nomic-embed-text-v1.5"


def load_tokenizer():

    tokenizer_path = hf_hub_download(
        repo_id=MODEL_NAME,
        filename="tokenizer.json"
    )

    return PreTrainedTokenizerFast(
        tokenizer_file=tokenizer_path
    )


def detect_section(text):
    """Identify a possible section heading."""

    for line in text.splitlines():

        line = line.strip()

        if (
            3 <= len(line) <= 100
            and line.isupper()
            and any(c.isalpha() for c in line)
        ):
            return line

    return "Unknown"


def chunk_documents(chunk_size=512, overlap_percent=10):

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if not 0 <= overlap_percent < 100:
        raise ValueError("Overlap must be between 0 and 99.")

    overlap = int(chunk_size * overlap_percent / 100)

    step = chunk_size - overlap

    print("Loading tokenizer...")

    tokenizer = load_tokenizer()

    print("Tokenizer loaded successfully.")

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        documents = json.load(file)

    all_chunks = []

    document_hashes = {}

    for document in documents:

        text = document["text"]

        document_name = document["document_name"]

        page_number = document["page_number"]

        if document_name not in document_hashes:

            pdf_path = (
                BASE_DIR / "data" / "documents" / document_name
            )

            document_hashes[document_name] = hashlib.sha256(
                pdf_path.read_bytes()
            ).hexdigest()

        document_id = document_hashes[document_name]

        encoded = tokenizer(
            text,
            add_special_tokens=False,
            return_offsets_mapping=True,
            truncation=False
        )

        tokens = encoded["input_ids"]

        offsets = encoded["offset_mapping"]

        chunk_number = 0

        current_section = "Unknown"

        for start in range(0, len(tokens), step):

            end = min(start + chunk_size, len(tokens))

            char_start = offsets[start][0]
            char_end = offsets[end - 1][1]

            chunk_text = text[char_start:char_end].strip()

            if chunk_text:

                chunk_number += 1

                detected_section = detect_section(chunk_text)

                if detected_section != "Unknown":
                    current_section = detected_section

                # Deterministic chunk ID
                unique_key = (
                    f"{document_id}:"
                    f"{page_number}:"
                    f"{chunk_size}:"
                    f"{overlap_percent}:"
                    f"{start}"
                )

                chunk_id = str(
                    uuid.uuid5(
                        uuid.NAMESPACE_URL,
                        unique_key
                    )
                )

                all_chunks.append({
                    "chunk_id": chunk_id,
                    "document_id": document_id,
                    "document_name": document_name,
                    "page_number": page_number,
                    "chunk_number": chunk_number,
                    "section": current_section,
                    "text": chunk_text,
                    "token_count": end - start,
                    "chunk_size": chunk_size,
                    "overlap_percent": overlap_percent,
                    "extraction_method": document.get(
                        "extraction_method",
                        "unknown"
                    )
                })

            if end >= len(tokens):
                break

    output_file = (
        PROCESSED_DIR /
        f"chunks_{chunk_size}_{overlap_percent}.json"
    )

    with open(output_file, "w", encoding="utf-8") as file:

        json.dump(
            all_chunks,
            file,
            ensure_ascii=False,
            indent=4
        )

    print("\n" + "=" * 50)
    print("CHUNKING SUMMARY")
    print("=" * 50)

    print(f"Total input pages: {len(documents)}")
    print(f"Chunk size: {chunk_size} tokens")
    print(f"Overlap: {overlap_percent}%")
    print(f"Overlap tokens: {overlap}")
    print(f"Total chunks created: {len(all_chunks)}")

    if all_chunks:

        token_counts = [
            chunk["token_count"]
            for chunk in all_chunks
        ]

        print(f"Minimum tokens: {min(token_counts)}")

        print(f"Maximum tokens: {max(token_counts)}")

        print(
            f"Average tokens: "
            f"{sum(token_counts) / len(token_counts):.2f}"
        )

        unique_ids = {
            chunk["chunk_id"]
            for chunk in all_chunks
        }

        assert len(unique_ids) == len(all_chunks)
        assert max(token_counts) <= chunk_size

        print("Chunk validation: PASSED")

    counts = Counter(
        chunk["document_name"]
        for chunk in all_chunks
    )

    print("\nChunks per document:")

    for name, count in counts.items():
        print(f"{name}: {count} chunks")

    print(f"\nSaved chunks to: {output_file}")

    if all_chunks:

        print("\nSample chunk:")

        print(
            json.dumps(
                all_chunks[0],
                indent=4,
                ensure_ascii=False
            )
        )

    return all_chunks


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--chunk-size",
        type=int,
        default=512
    )

    parser.add_argument(
        "--overlap",
        type=int,
        default=10
    )

    args = parser.parse_args()

    chunk_documents(
        chunk_size=args.chunk_size,
        overlap_percent=args.overlap
    )
