import re
import pymupdf


def normalize_text(text):

    return re.sub(r"\s+", " ", text).strip().casefold()


def get_heading_map(document):

    heading_map = {}

    for level, title, page_number in document.get_toc():

        if level not in (1, 2):
            continue

        heading_map[(page_number, normalize_text(title))] = level

    return heading_map


def detect_heading(text, page_number, is_bold, heading_map):

    key = (page_number, normalize_text(text))

    if key in heading_map:

        return heading_map[key]

    # H1: 1. PURPOSE
    # H1: 12. REVISION HISTORY

    h1 = re.match(r"^(?:[1-9]|1[0-2])\.\s+[A-Z][A-Z0-9\s,&()'/-]+$", text)

    if h1 and is_bold:

        return 1

    # H2: 5.1 Unused return
    # H2: 10.2 Compatibility dispute

    h2 = re.match(r"^(?:[1-9]|1[0-2])\.\d{1,2}\s+.+$", text)

    if h2 and is_bold:

        return 2

    return None


def extract_block(block):

    lines = []

    font_sizes = []
    bold_flags = []

    for line in block.get("lines", []):

        spans = line.get("spans", [])

        text = "".join(span["text"] for span in spans).strip()

        if not text:
            continue

        lines.append(text)

        for span in spans:

            font_sizes.append(span["size"])

            font_name = span["font"].lower()

            bold_flags.append("bold" in font_name or bool(span.get("flags", 0) & 16))

    text = " ".join(lines)

    return {
        "text": text,
        "font_size": max(font_sizes, default=0),
        "is_bold": any(bold_flags),
    }


def extract_pdf_batches(pdf_path, batch_size=10):

    document = pymupdf.open(pdf_path)

    try:

        heading_map = get_heading_map(document)

        for start in range(0, len(document), batch_size):

            end = min(start + batch_size, len(document))

            page_batch = []

            for page_index in range(start, end):

                page = document[page_index]

                elements = []

                blocks = page.get_text("dict", sort=True)["blocks"]

                for block in blocks:

                    if block.get("type") != 0:
                        continue

                    x0, y0, x1, y1 = block["bbox"]

                    # Remove recurring header/footer.
                    if y0 < 45:
                        continue

                    if y1 > page.rect.height - 35:
                        continue

                    element = extract_block(block)

                    text = element["text"]

                    if not text:
                        continue

                    if text.upper() == "END OF DOCUMENT":
                        continue

                    heading_level = detect_heading(
                        text, page_index + 1, element["is_bold"], heading_map
                    )

                    elements.append(
                        {
                            **element,
                            "page": page_index + 1,
                            "heading_level": heading_level,
                        }
                    )

                page_batch.append({"page": page_index + 1, "elements": elements})

            yield page_batch

    finally:

        document.close()
