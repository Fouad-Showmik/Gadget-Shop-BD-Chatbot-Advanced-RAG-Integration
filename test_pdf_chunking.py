
from pathlib import Path
import argparse

from app.core.config import settings
from app.services.pdf_extractor import extract_pdf_batches
from app.services.structural_chunker import StructuralChunker


DEFAULT_PDF = (
    Path(settings.documents_dir)
    / "08_accessories_peripherals_return_damage_rules.pdf"
)


def test_pdf_chunking(pdf_path: Path):

    print("\nStarting PDF extraction and structural chunking test...")
    print(f"PDF: {pdf_path}")
    print("-" * 60)

    # 1. Validate PDF file
    if not pdf_path.exists():
        raise FileNotFoundError(
            f"PDF not found: {pdf_path}"
        )

    # 2. Extract PDF in configured page batches
    page_batches = list(
        extract_pdf_batches(
            pdf_path,
            batch_size=settings.pdf_page_batch_size
        )
    )

    pages = [
        page
        for batch in page_batches
        for page in batch
    ]

    if not pages:
        raise AssertionError("No PDF pages were extracted.")

    elements = [
        element
        for page in pages
        for element in page["elements"]
    ]

    # 3. Check heading detection
    h1_headings = [
        element["text"]
        for element in elements
        if element["heading_level"] == 1
    ]

    h2_headings = [
        element["text"]
        for element in elements
        if element["heading_level"] == 2
    ]

    print("\nPDF Extraction Results")
    print(f"Pages extracted: {len(pages)}")
    print(f"Text elements extracted: {len(elements)}")
    print(f"H1 headings detected: {len(h1_headings)}")
    print(f"H2 headings detected: {len(h2_headings)}")

    if not h1_headings:
        raise AssertionError("No H1 headings detected.")

    if not h2_headings:
        raise AssertionError("No H2 headings detected.")

    print("\nDetected H1 headings:")

    for heading in h1_headings:
        print(f"  - {heading}")

    print("\nDetected H2 headings:")

    for heading in h2_headings:
        print(f"  - {heading}")

    # 4. Prepare document metadata
    metadata = {
        "document_id": "GS-POL-008",
        "title": "Accessories and Peripherals Policy",
        "filename": pdf_path.name,
        "document_type": "POLICY"
    }

    # 5. Perform structural chunking
    chunker = StructuralChunker()

    chunks = chunker.build_chunks(
        page_batches,
        metadata
    )

    if not chunks:
        raise AssertionError("No chunks were generated.")

    print("\nStructural Chunking Results")
    print(f"Total chunks generated: {len(chunks)}")

    # 6. Validate generated chunks
    for index, chunk in enumerate(chunks, start=1):

        text = chunk["text"]

        chunk_metadata = chunk["metadata"]

        token_count = chunker.token_count(text)

        if token_count > settings.max_chunk_tokens:

            raise AssertionError(
                f"Chunk {index} exceeds the token limit: "
                f"{token_count} tokens"
            )

        if not chunk_metadata["page_numbers"]:

            raise AssertionError(
                f"Chunk {index} has no source page numbers."
            )

        if not isinstance(
            chunk_metadata["page_numbers"],
            list
        ):

            raise AssertionError(
                f"Chunk {index} has invalid page metadata."
            )

    # 7. Display chunk details
    print("\nGenerated Chunk Details")
    print("-" * 60)

    for index, chunk in enumerate(chunks, start=1):

        chunk_metadata = chunk["metadata"]

        token_count = chunker.token_count(
            chunk["text"]
        )

        print(f"\nChunk {index}")
        print(f"Tokens: {token_count}")

        print(
            "H1:",
            chunk_metadata["section_h1"]
        )

        print(
            "H2:",
            chunk_metadata["section_h2"]
        )

        print(
            "Pages:",
            chunk_metadata["page_numbers"]
        )

        print(
            "Preview:",
            chunk["text"][:250].replace("\n", " ")
        )

    print("\n" + "=" * 60)
    print("ALL PDF CHUNKING TESTS PASSED!")
    print("=" * 60)


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Test PDF extraction and structural chunking."
    )

    parser.add_argument(
        "pdf_path",
        nargs="?",
        default=str(DEFAULT_PDF),
        help="Path to the PDF document."
    )

    args = parser.parse_args()

    test_pdf_chunking(Path(args.pdf_path))
