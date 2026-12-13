"""Cut a parsed Filing into Chunks, the pieces that are indexed and retrieved."""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from filings_rag.parse import Item, Row, Table


@dataclass(frozen=True)
class Chunking:
    """The settings, which are part of a Configuration."""

    max_tokens: int = 500
    overlap_tokens: int = 0
    tables: Literal["markdown", "rows"] = "markdown"

    @property
    def id(self) -> str:
        return f"{self.max_tokens}-{self.overlap_tokens}-{self.tables}"


@dataclass(frozen=True)
class Chunk:
    item: str
    text: str  # Starts with a line saying which Filing and Item it is from.
    # For a Table only. The number counts Tables through the Filing, so the parts of a split Table
    # share one, and it stays the same when the Chunking changes.
    table_number: int | None = None
    caption: str | None = None


def count_tokens(text: str) -> int:
    """Estimate the tokens in a text: one per short word, three digits or punctuation mark.

    The real count depends on the embedding model. Check it once that is chosen (Phase 2).
    """
    return len(re.findall(r"[^\W\d_]{1,8}|\d{1,3}|[^\w\s]|_", text))


def chunk_filing(items: list[Item], source: str, settings: Chunking) -> list[Chunk]:
    """Cut each Item into Chunks. `source` names the Filing, as in "Apple (AAPL) | 2025 Filing"."""
    chunks: list[Chunk] = []
    table_number = 0
    for item in items:
        first_line = f"{source} | Item {item.number}: {item.title}".rstrip(": ") + "\n"
        limit = settings.max_tokens - count_tokens(first_line)
        text: list[str] = []
        for block, notes in _with_notes(item.blocks):
            if isinstance(block, str):
                text.append(block)
                continue
            table_number += 1
            if count_tokens("\n".join([block.caption, *notes])) > limit / 2:
                text += notes
                notes = []
            chunks += [
                Chunk(item.number, first_line + part, table_number, block.caption)
                for part in _table_parts(block, notes, limit, settings.tables)
            ]
        chunks += [
            Chunk(item.number, first_line + part)
            for part in _text_parts(text, limit, settings.overlap_tokens)
        ]
    return chunks


# --- Text ---


def _text_parts(blocks: list[str], limit: int, overlap: int) -> Iterator[str]:
    """Group whole paragraphs up to the limit. One that is too long by itself is split."""
    paragraphs = [part for block in blocks for part in _split(block, limit)]
    current: list[str] = []
    for paragraph in paragraphs:
        if current and count_tokens("\n".join([*current, paragraph])) > limit:
            # A heading at the end belongs with what follows it.
            end = len(current)
            while end > 1 and _leads_on(current[end - 1]):
                end -= 1
            yield "\n".join(current[:end])
            carried = current[end:]
            current = [*_last(current[:end], overlap), *carried]
            while current and count_tokens("\n".join([*current, paragraph])) > limit:
                if len(current) <= len(carried):
                    yield "\n".join(current)  # No room for the headings either.
                    current = carried = []
                else:
                    current.pop(0)
        current.append(paragraph)
    if current:
        yield "\n".join(current)


def _leads_on(paragraph: str) -> bool:
    """Is this a heading, or a line such as "The following table shows:"?"""
    if paragraph.startswith("•"):
        return False
    return paragraph.endswith(":") or (count_tokens(paragraph) <= 20 and paragraph[-1] not in ".;")


def _last(paragraphs: list[str], tokens: int) -> list[str]:
    """Return as many whole paragraphs from the end as fit in this many tokens."""
    start = len(paragraphs)
    while start and count_tokens("\n".join(paragraphs[start - 1 :])) <= tokens:
        start -= 1
    return paragraphs[start:]


def _split(text: str, limit: int) -> list[str]:
    """Cut a paragraph that is over the limit between sentences, or between words if it must."""
    if count_tokens(text) <= limit:
        return [text]
    parts = [""]
    for sentence in re.split(r"(?<=[.!?;])(?<!U\.S\.)(?=\s)|(?=\n)", text):
        fits = count_tokens(sentence) <= limit
        for piece in [sentence] if fits else re.split(r"(?=\s)", sentence):
            if parts[-1] and count_tokens(parts[-1] + piece) > limit:
                parts.append("")
            parts[-1] += piece
    return [part.strip() for part in parts if part.strip()]


# --- Tables ---


def _with_notes(blocks: list[str | Table]) -> Iterator[tuple[str | Table, list[str]]]:
    """Pair each Table with the notes printed below it, such as "(1) Includes…"."""
    i = 0
    while i < len(blocks):
        block, notes = blocks[i], []
        i += 1
        if isinstance(block, Table):
            printed = "\n".join(
                [*block.columns, *(text for row in block.rows for text in (row.label, *row.cells))]
            )
            while i < len(blocks) and isinstance(blocks[i], str):
                marker = re.match(r"\(\w{1,2}\)|[*†]+", blocks[i])
                if not marker or marker[0] not in printed:
                    break
                notes.append(blocks[i])
                i += 1
        yield block, notes


def _table_parts(table: Table, notes: list[str], limit: int, style: str) -> Iterator[str]:
    """Write out a Table. One over the limit is split between rows, and each part is complete."""
    before = [table.caption] if table.caption else []
    if style == "markdown":
        before += [_markdown([table.units, *table.columns]), "|" + "-|" * (len(table.columns) + 1)]
        rows = [_markdown([row.label, *row.cells]) for row in table.rows]
    else:
        rows = [_sentence(row, table) for row in table.rows]
    current: list[str] = []
    for row in rows:
        if current and count_tokens("\n".join([*before, *current, row, *notes])) > limit:
            yield "\n".join([*before, *current, *notes])
            current = []
        current.append(row)
    yield "\n".join([*before, *current, *notes])


def _markdown(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _sentence(row: Row, table: Table) -> str:
    """Write a row with its headers, as in "iPhone, in millions: 2025: $209,586; 2024: $201,183"."""
    values = [
        f"{column}: {cell}" if column else cell
        for column, cell in zip(table.columns, row.cells, strict=True)
        if cell
    ]
    if not values:
        return row.label  # A heading for the rows below it.
    label = ", ".join(filter(None, [row.label, table.units]))
    return f"{label}: {'; '.join(values)}" if label else "; ".join(values)
