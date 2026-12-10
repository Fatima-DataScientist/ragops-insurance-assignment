
import os
import logging
from pathlib import Path
from collections import Counter

import pymupdf
import pytesseract
from PIL import Image

# Project directories
BASE_DIR = Path(__file__).resolve().parents[2]
DOCUMENTS_DIR = BASE_DIR / "data" / "documents"

# Configure Tesseract on Windows
if os.name == "nt":
    pytesseract.pytesseract.tesseract_cmd = os.getenv(
        "TESSERACT_CMD",
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )
else:
    pytesseract.pytesseract.tesseract_cmd = os.getenv(
        "TESSERACT_CMD",
        "/usr/bin/tesseract"
    )

# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | ingestion | %(message)s"
)

logger = logging.getLogger(__name__)

def extract_text_with_ocr(page):
    """Extract text from a scanned PDF page."""

    pixmap = page.get_pixmap(
        dpi=300,
        colorspace=pymupdf.csRGB,
        alpha=False
    )

    image = Image.frombytes(
        "RGB",
        (pixmap.width, pixmap.height),
        pixmap.samples
    )

    text = pytesseract.image_to_string(
        image,
        lang="eng",
        timeout=120
    )

    return text.strip()

def extract_pdf_text(pdf_path):
    """Extract text and metadata from a PDF document."""

    extracted_pages = []

    with pymupdf.open(pdf_path) as document:

        for page_number, page in enumerate(document, start=1):

            try:
                # Attempt normal text extraction
                text = page.get_text().strip()
                extraction_method = "native"

                # Use OCR if no readable text exists
                if not text:

                    logger.info(
                        f"Using OCR: {pdf_path.name}, "
                        f"page {page_number}"
                    )

                    text = extract_text_with_ocr(page)
                    extraction_method = "ocr"

                if not text:

                    logger.warning(
                        f"No readable text: {pdf_path.name}, "
                        f"page {page_number}"
                    )

                    continue

                # Store extracted text and metadata
                extracted_pages.append({
                    "document_name": pdf_path.name,
                    "page_number": page_number,
                    "text": text,
                    "extraction_method": extraction_method
                })

            except Exception as error:

                logger.error(
                    f"Failed to process {pdf_path.name}, "
                    f"page {page_number}: {error}"
                )

    return extracted_pages

def load_documents():
    """Load and process all insurance PDF documents."""

    all_pages = []

    pdf_files = sorted(DOCUMENTS_DIR.glob("*.pdf"))

    print(f"Found {len(pdf_files)} PDF documents.")

    for pdf_path in pdf_files:

        print(f"\nProcessing: {pdf_path.name}")

        try:
            pages = extract_pdf_text(pdf_path)

            all_pages.extend(pages)

            print(
                f"Extracted {len(pages)} pages successfully."
            )

        except Exception as error:

            logger.error(
                f"Failed to process {pdf_path.name}: {error}"
            )

    return all_pages

if __name__ == "__main__":

    documents = load_documents()

    native_pages = sum(
        page["extraction_method"] == "native"
        for page in documents
    )

    ocr_pages = sum(
        page["extraction_method"] == "ocr"
        for page in documents
    )

    print("\n" + "=" * 50)
    print("DOCUMENT EXTRACTION SUMMARY")
    print("=" * 50)

    print(f"Total extracted pages: {len(documents)}")
    print(f"Native extraction pages: {native_pages}")
    print(f"OCR extraction pages: {ocr_pages}")

    document_counts = Counter(
        page["document_name"]
        for page in documents
    )

    print("\nPages extracted per document:")

    for name, count in document_counts.items():
        print(f"{name}: {count} pages")

    ocr_documents = [
        page for page in documents
        if page["extraction_method"] == "ocr"
    ]

    if ocr_documents:

        print("\nSample OCR extracted text:")
        print(ocr_documents[0]["text"][:700])