"""Split a Filing's HTML into Items, each a list of paragraphs and Tables.

Only text a reader can see is used. Filings also carry hidden XBRL tags that name and date
every figure. Reading those here would leak the answer key (docs/adr/0002), so this module
never looks at them.
"""

import re
import warnings
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, NavigableString, Tag, XMLParsedAsHTMLWarning

# Items every 10-K must have. 1C was added for fiscal years ending on or after 15 Dec 2023,
# and 9B, 9C and 16 are sometimes left out when there is nothing to report.
REQUIRED_ITEMS = {
    *("1", "1A", "1B", "2", "3", "4", "5", "6", "7", "7A", "8"),
    *("9", "9A", "10", "11", "12", "13", "14", "15"),
}

BLOCK_TAGS = {"div", "p", "table", "ul", "ol", "li", "hr", "h1", "h2", "h3", "h4", "h5", "h6"}
ITEM_HEADING = re.compile(r"^item\s*(\d{1,2}[abc]?)\s*[.:—–-]\s*(.*)$", re.IGNORECASE)
NUMBER = re.compile(r"^[$€£¥]?\s*[(-]?\s*[$€£¥]?\s*(\d[\d,]*(\.\d+)?|\.\d+)\s*%?\s*\)?\s*%?$")
UNITS = re.compile(r"\bin (?:millions|billions|thousands)\b[^):]*", re.IGNORECASE)
YEAR = re.compile(r"^(19|20)\d\d$")
# A marker such as "(a)" after a figure, pointing to a note. "(1)" is left out: it can be a figure.
FOOTNOTE = re.compile(r"\s*\([a-z]\)$")
FORM_TYPE = re.compile(r"(10-[KQ]|8-K|S-\d)(/A)?")
DASH = re.compile(r"^[$€£¥]?\s*[—–-]\s*%?$")
# The same header or footer on at least this many pages is page furniture, not content.
MIN_REPEATS = 5
MAX_CAPTION_BLOCKS = 4
MAX_CAPTION_BLOCK_LENGTH = 200


class ParseError(Exception):
    """The Filing is laid out in a way this parser does not handle."""


@dataclass
class Row:
    label: str
    cells: list[str]
    # The HTML cells each value came from, so tests can compare it with its XBRL tags.
    sources: list[list[Tag]] = field(repr=False, compare=False)


@dataclass
class Table:
    columns: list[str]
    rows: list[Row]
    caption: str = ""
    # As printed, such as "in millions, except per share data". Taken from the Table or, when
    # several Tables share one statement, from the closest one above it in the same Item.
    units: str = ""


@dataclass
class Item:
    number: str
    title: str
    blocks: list[str | Table] = field(default_factory=list)


class _PageBreak:
    pass


def parse_number(text: str) -> float | None:
    """Read a printed figure. Brackets mean negative, a dash means zero, and notes are ignored."""
    text = FOOTNOTE.sub("", text.strip())
    if DASH.match(text):
        return 0.0
    if not NUMBER.match(text):
        return None
    value = float(re.sub(r"[^\d.]", "", text))
    return -value if "(" in text or "-" in text else value


def parse_filing(html: bytes) -> list[Item]:
    """Return the Filing's Items in order. Raises ParseError if a required one is missing."""
    with warnings.catch_warnings():
        # These files are XHTML, and the HTML parser reads them correctly.
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(html, "lxml")
    for hidden in soup.find_all(_is_hidden):
        hidden.decompose()

    blocks: list[str | Table | _PageBreak] = []
    started = False  # The cover and contents pages come before the first Item and are left out.
    for block in _blocks(soup.body):
        # Some companies print an Item heading as a small table.
        text = _text(block) if isinstance(block, Tag) else block
        started = started or (isinstance(text, str) and bool(ITEM_HEADING.match(text)))
        if not isinstance(block, Tag):
            blocks.append(block)
        elif started:
            blocks.extend(_read_table(block))

    blocks.append(_PageBreak())  # The last page ends without one.

    items: list[Item] = []
    for block in _join_split_paragraphs(_drop_page_furniture(blocks)):
        heading = ITEM_HEADING.match(block) if isinstance(block, str) else None
        if heading and len(block) < 250:
            items.append(Item(heading[1].upper(), heading[2].strip()))
        elif items:
            items[-1].blocks.append(block)
    _check_items([item.number for item in items])
    for item in items:
        _describe_tables(item.blocks)
    return items


def _check_items(numbers: list[str]) -> None:
    missing = sorted(REQUIRED_ITEMS - set(numbers))
    repeated = sorted(n for n, count in Counter(numbers).items() if count > 1)
    if missing or repeated:
        raise ParseError(f"Items missing: {missing or 'none'}, repeated: {repeated or 'none'}")


def _is_hidden(tag: Tag) -> bool:
    style = (tag.get("style") or "").replace(" ", "").lower()
    # This includes table cells. A browser gives a hidden cell no column, so counting one would
    # shift the rest of its row under the wrong headers.
    return tag.name == "ix:header" or "display:none" in style


def _text(node: Tag | NavigableString) -> str:
    if isinstance(node, Tag):
        node = "".join(" " if n.name == "br" else n for n in _strings_and_breaks(node))
    return re.sub(r"\s+", " ", node.replace("\xa0", " ")).strip()


def _strings_and_breaks(node: Tag) -> Iterator[Tag | NavigableString]:
    for child in node.descendants:
        if type(child) is NavigableString or (isinstance(child, Tag) and child.name == "br"):
            yield child


def _blocks(node: Tag) -> Iterator[str | Tag | _PageBreak]:
    """Yield paragraphs, tables and page breaks in reading order."""
    inline: list[str] = []

    def flush() -> Iterator[str]:
        text = re.sub(r"\s+", " ", "".join(inline).replace("\xa0", " ")).strip()
        inline.clear()
        if text:
            yield text

    for child in node.children:
        if type(child) is NavigableString:
            inline.append(child)
        elif not isinstance(child, Tag):
            continue
        elif child.name in ("table", "hr"):
            yield from flush()
            yield child if child.name == "table" else _PageBreak()
        elif child.name in BLOCK_TAGS or child.find(BLOCK_TAGS):
            yield from flush()
            yield from _blocks(child)
        elif child.name == "br":
            inline.append(" ")
        else:
            inline.append("".join(" " if n.name == "br" else n for n in _strings_and_breaks(child)))
    yield from flush()


def _drop_page_furniture(blocks: list) -> list:
    """Remove running headers, footers and page numbers, and the page breaks themselves."""

    def shape(text: str) -> str:
        return re.sub(r"\d+", "#", text)

    beside_break: list[int] = []
    for i, block in enumerate(blocks):
        if isinstance(block, _PageBreak):
            for step in (-1, 1):
                for j in (i + step, i + 2 * step):
                    if not 0 <= j < len(blocks) or not isinstance(blocks[j], str):
                        break
                    beside_break.append(j)
    counts = Counter(shape(blocks[i]) for i in set(beside_break))
    furniture = {i for i in beside_break if counts[shape(blocks[i])] >= MIN_REPEATS}
    return [b for i, b in enumerate(blocks) if i not in furniture and not isinstance(b, _PageBreak)]


def _join_split_paragraphs(blocks: list) -> list:
    """Rejoin paragraphs that a page break cut in two."""
    joined: list = []
    for block in blocks:
        previous = joined[-1] if joined else None
        if (
            isinstance(block, str)
            and isinstance(previous, str)
            and block[0].islower()
            and len(previous) > 60
            and previous[-1] not in ".:;!?"
        ):
            joined[-1] = f"{previous} {block}"
        else:
            joined.append(block)
    return joined


# --- Tables ---


@dataclass
class _Cell:
    start: int
    end: int
    text: str
    sources: list[Tag]


def _grid(table: Tag) -> list[list[_Cell]]:
    """Place every non-empty cell by column position, following colspan and rowspan."""
    rows: list[list[_Cell]] = []
    occupied: dict[int, int] = {}  # column position -> rows still covered from above
    for tr in table.find_all("tr"):
        row, position, taken = [], 0, {c for c, left in occupied.items() if left}
        occupied = {c: left - 1 for c, left in occupied.items() if left}
        for td in tr.find_all(["td", "th"], recursive=False):
            while position in taken:
                position += 1
            width, height = int(td.get("colspan") or 1), int(td.get("rowspan") or 1)
            if text := _text(td):
                row.append(_Cell(position, position + width, text, [td]))
            if height > 1:
                occupied.update(dict.fromkeys(range(position, position + width), height - 1))
            position += width
        rows.append(_merge_symbols(row))
    return [row for row in rows if row]


def _merge_symbols(row: list[_Cell]) -> list[_Cell]:
    """Join currency signs, brackets and percent signs to the figure they belong to."""
    merged: list[_Cell] = []
    prefix: _Cell | None = None
    for cell in row:
        if re.fullmatch(r"[$€£¥(]+", cell.text.replace(" ", "")):
            prefix = cell
        elif merged and re.fullmatch(r"[)%]+", cell.text.replace(" ", "")):
            merged[-1].text += cell.text
            merged[-1].end = cell.end
            merged[-1].sources += cell.sources
        elif merged and _is_value(merged[-1]) and FOOTNOTE.fullmatch(cell.text):
            merged[-1].text += f" {cell.text}"
            merged[-1].end = cell.end
        elif prefix:
            merged.append(_Cell(prefix.start, cell.end, prefix.text + cell.text, cell.sources))
            prefix = None
        else:
            merged.append(cell)
    return merged


def _is_value(cell: _Cell) -> bool:
    """Is this a figure, or a range such as "3.6% - 5.4%"?"""
    # "2025" is a year in a heading. A figure of that size is printed with a comma.
    parts = re.split(r"(?<=[\d%—])\s*[–-]\s*(?=[\d$.])", cell.text)
    return len(parts) <= 2 and all(parse_number(p) is not None and not YEAR.match(p) for p in parts)


def _read_table(html_table: Tag) -> list[Table] | list[str]:
    """Return the Tables in an HTML table, or its text when it only lays out words."""
    grid = _grid(html_table)
    body = [row for row in grid if not _is_value(row[0]) and any(map(_is_value, row[1:]))]
    figures = sum(_is_value(cell) for row in body for cell in row[1:])
    # A list of exhibits has numbers in it, but they name documents.
    is_exhibit_list = sum(bool(FORM_TYPE.fullmatch(c.text)) for row in grid for c in row) >= 3
    # The numbers under a chart: one row, with the headers in the picture.
    is_chart = len(body) == 1 and body[0] is grid[0]
    too_few = figures < 3 or figures < sum(len(row) - 1 for row in body) / 3
    if too_few or is_exhibit_list or is_chart:
        text = "\n".join(" ".join(cell.text for cell in row) for row in grid)
        return [text] if text else []

    first = next(i for i, row in enumerate(grid) if row is body[0])
    columns = _columns(grid[first:])
    # Some tables stack one year above another, each under its own headers. A row of words with
    # no label starts the next one.
    starts = [0]
    for i in range(first, len(grid)):
        if _is_header(grid[i], columns) and not _is_header(grid[i - 1], columns):
            starts.append(i)
    ends = [*starts[1:], len(grid)]
    return [_one_table(grid[a:b], columns) for a, b in zip(starts, ends, strict=True)]


def _is_header(row: list[_Cell], columns: list[tuple[int, int]]) -> bool:
    return bool(_hits(row[0], columns)) and not any(map(_is_value, row))


def _one_table(grid: list[list[_Cell]], columns: list[tuple[int, int]]) -> Table:
    figures_from = next((i for i, r in enumerate(grid) if any(map(_is_value, r))), len(grid))
    # Headers end at the last row above the figures that has text over a column. Anything after
    # that, such as "Net sales:", is a heading for the rows below it.
    first = max(
        (i + 1 for i, row in enumerate(grid[:figures_from]) if any(_hits(c, columns) for c in row)),
        default=0,
    )
    headers: list[list[str]] = [[] for _ in columns]
    corner: list[str] = []
    for row in grid[:first]:
        for cell in row:
            hits = _hits(cell, columns)
            for i in hits:
                headers[i].append(cell.text)
            if not hits:
                corner.append(cell.text)

    rows = []
    for row in grid[first:]:
        label, values, sources = [], [""] * len(columns), [[]] * len(columns)
        for cell in row:
            hits = _hits(cell, columns)
            if not hits:
                label.append(cell.text)
            elif values[hits[0]]:
                raise ParseError(f"Two values in one column: {[c.text for c in row]}")
            else:
                values[hits[0]], sources[hits[0]] = cell.text, cell.sources
        rows.append(Row(" ".join(label), values, sources))
    if not rows:
        raise ParseError(f"Table with headers but no rows: {headers}")
    return Table([" ".join(h) for h in headers], rows, caption="\n".join(corner))


def _hits(cell: _Cell, columns: list[tuple[int, int]]) -> list[int]:
    """Return which columns a cell sits over. One that starts left of them all is a label."""
    if cell.start < columns[0][0]:
        return []
    return [i for i, (start, end) in enumerate(columns) if cell.start < end and cell.end > start]


def _columns(rows: list[list[_Cell]]) -> list[tuple[int, int]]:
    """Find the columns by merging the overlapping positions of everything after the labels."""
    columns: list[tuple[int, int]] = []
    for start, end in sorted((c.start, c.end) for row in rows for c in row[1:]):
        if columns and start < columns[-1][1]:
            columns[-1] = (columns[-1][0], max(end, columns[-1][1]))
        else:
            columns.append((start, end))
    return columns


def _describe_tables(blocks: list[str | Table]) -> None:
    """Give each Table in an Item its caption and units, from the text around it."""
    units = above = ""
    for i, block in enumerate(blocks):
        if isinstance(block, str):
            if found := UNITS.findall(block):
                units = found[-1]
            continue
        stacked = i > 0 and isinstance(blocks[i - 1], Table)
        above = above if stacked else _caption(blocks[:i])
        if stacked and not any(block.columns):
            # It continues the Table above, which is the one that has the headers.
            if len(block.columns) == len(blocks[i - 1].columns):
                block.columns = blocks[i - 1].columns
        block.caption = "\n".join(filter(None, [above, block.caption]))
        by_column = {found[0].strip() for c in block.columns if (found := UNITS.search(c))}
        if len(by_column) > 1:
            # Each header states its own units, so none of them carries to the next Table.
            block.units = "; ".join(sorted(by_column))
            continue
        inside = [block.caption, *block.columns, *(row.label for row in block.rows)]
        if found := UNITS.search("\n".join(inside)):
            units = found[0]
        block.units = units.strip()


def _caption(before: list[str | Table]) -> str:
    """Take the short lines just above a Table, or the last sentence of a long paragraph.

    Further up, a line that ends in a full stop belongs to the text before.
    """
    lines: list[str] = []
    for block in reversed(before):
        if not isinstance(block, str) or len(lines) == MAX_CAPTION_BLOCKS:
            break
        if len(block) > MAX_CAPTION_BLOCK_LENGTH:
            if not lines:
                lines.append(re.split(r"(?<=[.!?])\s+(?=[A-Z])", block)[-1])
            break
        if lines and block.endswith("."):
            break
        lines.append(block)
    return "\n".join(reversed(lines))
