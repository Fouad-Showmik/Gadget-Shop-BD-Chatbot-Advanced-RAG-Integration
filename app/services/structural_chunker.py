import re
import tiktoken

from app.core.config import settings


class StructuralChunker:

    def __init__(self):

        self.encoder = tiktoken.get_encoding("cl100k_base")

    def token_count(self, text):

        return len(self.encoder.encode(text))

    # Split an oversized paragraph using:
    # Sentence boundaries
    # Clause boundaries
    # Token boundaries as the final fallback
    # No fixed token overlap is applied.

    def split_long_paragraph(self, text, max_tokens):

        # First, split at sentence boundaries.
        sentences = re.split(r"(?<=[.!?])\s+", text.strip())

        units = []

        for sentence in sentences:

            if not sentence.strip():
                continue

            if self.token_count(sentence) <= max_tokens:

                units.append(sentence)
                continue

            # If a sentence is too large,
            # split it at clause boundaries.
            clauses = re.split(r"(?<=[;:])\s+|(?<=—)\s+", sentence)

            for clause in clauses:

                if not clause.strip():
                    continue

                if self.token_count(clause) <= max_tokens:

                    units.append(clause)
                    continue

                # Final fallback: token-level splitting.
                tokens = self.encoder.encode(clause)

                overlap = min(settings.token_fallback_overlap, max_tokens - 1)

                step = max_tokens - overlap

                for start in range(0, len(tokens), step):

                    end = min(start + max_tokens, len(tokens))

                    piece = self.encoder.decode(tokens[start:end])

                    units.append(piece)

                    if end >= len(tokens):
                        break

        # Pack smaller sentences/clauses together
        # without exceeding the available token budget.
        result = []
        current = []

        for unit in units:

            candidate = " ".join(current + [unit])

            if current and self.token_count(candidate) > max_tokens:

                result.append(" ".join(current))

                current = []

            current.append(unit)

        if current:

            result.append(" ".join(current))

        return result

    def build_chunks(self, page_batches, metadata):

        chunks = []

        current_h1 = None
        current_h2 = None

        paragraphs = []

        def flush():

            nonlocal paragraphs

            if not paragraphs:
                return

            section_path = [value for value in (current_h1, current_h2) if value]

            prefix = (
                f"Document: {metadata['document_title']}\n"
                f"Document ID: {metadata['document_id']}\n"
                f"Section: {' > '.join(section_path)}\n\n"
                "Content:\n"
            )

            max_tokens = settings.max_chunk_tokens

            # Reserve space for the document/section prefix
            # and a small tokenization safety margin.
            body_budget = max_tokens - self.token_count(prefix) - 8

            if body_budget <= 0:

                raise ValueError(
                    "Document and section prefix " "exceed the chunk token limit."
                )

            current_parts = []
            current_pages = set()

            def save():

                if not current_parts:
                    return

                content = prefix + "\n".join(current_parts)

                chunks.append(
                    {
                        "text": content,
                        "metadata": {
                            **metadata,
                            "section_h1": current_h1,
                            "section_h2": current_h2,
                            "section_path": section_path,
                            "page_numbers": sorted(current_pages),
                        },
                    }
                )

            for text, page in paragraphs:

                # Preserve the complete paragraph
                # whenever it fits.
                if self.token_count(prefix + text) > max_tokens:

                    pieces = self.split_long_paragraph(text, body_budget)

                else:

                    pieces = [text]

                for piece in pieces:

                    candidate = "\n".join(current_parts + [piece])

                    if (
                        current_parts
                        and self.token_count(prefix + candidate) > max_tokens
                    ):

                        save()

                        current_parts = []
                        current_pages = set()

                    current_parts.append(piece)
                    current_pages.add(page)

            save()

            paragraphs = []

        for page_batch in page_batches:

            for page in page_batch:

                for element in page["elements"]:

                    level = element["heading_level"]

                    if level == 1:

                        flush()

                        current_h1 = element["text"]
                        current_h2 = None

                    elif level == 2:

                        flush()

                        current_h2 = element["text"]

                    else:

                        paragraphs.append((element["text"], element["page"]))

        flush()

        return chunks


structural_chunker = StructuralChunker()
