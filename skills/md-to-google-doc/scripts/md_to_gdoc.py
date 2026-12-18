#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "markdown-it-py>=3.0",
#   "linkify-it-py>=2.0",
#   "requests>=2.31",
# ]
# ///
"""Convert a markdown file into a Google Doc with proper formatting.

Uses the Google Docs API (`documents.batchUpdate`) to render markdown into
real headings, tables, hyperlinks, monospace spans and lists — not a plain
text dump.

Auth: reuses `gcloud auth print-access-token`.

Usage:
    uv run skills/md-to-google-doc/scripts/md_to_gdoc.py \\
        --md path/to/report.md \\
        --doc-url 'https://docs.google.com/document/d/<DOC_ID>/edit' \\
        --mode replace
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Optional

import requests
from markdown_it import MarkdownIt

# ──────────────────────────────────────────────────────────────────────────────
# Auth: Google OAuth user credentials
# ──────────────────────────────────────────────────────────────────────────────


_TOKEN_CACHE: dict[str, Any] = {"token": "", "expires": 0.0}


def get_access_token() -> str:
    if _TOKEN_CACHE["token"] and time.time() < _TOKEN_CACHE["expires"]:
        return str(_TOKEN_CACHE["token"])
    try:
        out = subprocess.run(
            ["gcloud", "auth", "print-access-token"],
            check=True, capture_output=True, text=True, timeout=15,
        )
    except FileNotFoundError as e:
        raise SystemExit("gcloud not found in PATH; install it and run `gcloud auth login`.") from e
    except subprocess.CalledProcessError as e:
        raise SystemExit(
            f"gcloud auth failed: {e.stderr.strip()}\n"
            "Run: gcloud auth login\n"
        ) from e
    token = out.stdout.strip()
    if not token:
        raise SystemExit("gcloud returned an empty token. Run: gcloud auth login")
    _TOKEN_CACHE["token"] = token
    _TOKEN_CACHE["expires"] = time.time() + 50 * 60
    return token


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {get_access_token()}",
        "Content-Type": "application/json",
    }


# ──────────────────────────────────────────────────────────────────────────────
# Doc URL parsing + Docs API helpers
# ──────────────────────────────────────────────────────────────────────────────


def parse_doc_id(doc_url_or_id: str) -> str:
    m = re.search(r"/document/d/([a-zA-Z0-9_-]+)", doc_url_or_id)
    if m:
        return m.group(1)
    if re.fullmatch(r"[a-zA-Z0-9_-]{20,}", doc_url_or_id):
        return doc_url_or_id
    raise SystemExit(f"Could not parse Google Doc ID from: {doc_url_or_id!r}")


def docs_get(doc_id: str) -> dict:
    r = requests.get(
        f"https://docs.googleapis.com/v1/documents/{doc_id}",
        headers=_headers(),
        timeout=30,
    )
    if r.status_code == 404:
        raise SystemExit(f"Document {doc_id} not found (404).")
    if r.status_code == 403:
        raise SystemExit(
            f"Document {doc_id} access denied (403). "
            "Confirm the authenticated user has edit access."
        )
    r.raise_for_status()
    return r.json()


def docs_batch_update(doc_id: str, requests_list: list[dict]) -> dict:
    """Batch-update with exponential backoff on 429 (quota: 60 writes/min/user)."""
    if not requests_list:
        return {}
    delay = 5.0
    for attempt in range(6):
        r = requests.post(
            f"https://docs.googleapis.com/v1/documents/{doc_id}:batchUpdate",
            headers=_headers(),
            json={"requests": requests_list},
            timeout=60,
        )
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429 and attempt < 5:
            print(f"[md_to_gdoc] 429 quota; sleeping {delay:.0f}s and retrying...", file=sys.stderr)
            time.sleep(delay)
            delay = min(delay * 2, 70.0)
            continue
        raise SystemExit(f"batchUpdate failed ({r.status_code}): {r.text[:1000]}")
    raise SystemExit("batchUpdate failed: exhausted retries on 429.")


def docs_update_title(doc_id: str, title: str) -> None:
    """Use Drive API to rename the doc."""
    r = requests.patch(
        f"https://www.googleapis.com/drive/v3/files/{doc_id}",
        headers=_headers(),
        json={"name": title},
        timeout=30,
    )
    r.raise_for_status()


def doc_end_index(doc: dict) -> int:
    end = 1
    for el in doc.get("body", {}).get("content", []):
        if "endIndex" in el:
            end = max(end, el["endIndex"])
    return end


def find_marker_index(doc: dict, marker: str) -> Optional[int]:
    for el in doc.get("body", {}).get("content", []):
        para = el.get("paragraph")
        if not para:
            continue
        for run in para.get("elements", []):
            content = (run.get("textRun") or {}).get("content", "")
            if marker in content:
                offset = content.index(marker)
                return run.get("startIndex", 0) + offset
    return None


# ──────────────────────────────────────────────────────────────────────────────
# Rendering pipeline
# ──────────────────────────────────────────────────────────────────────────────


# A flat block produced by the MD walker. The renderer turns each block into
# Google Docs API requests.
@dataclass
class TextSpan:
    text: str
    bold: bool = False
    italic: bool = False
    code: bool = False
    link: Optional[str] = None


@dataclass
class Block:
    kind: str  # heading|paragraph|list_item|hr|code_block|table
    spans: list[TextSpan] = field(default_factory=list)
    level: int = 0          # heading level / list nesting depth
    ordered: bool = False   # for list_item
    table_rows: list[list[list[TextSpan]]] = field(default_factory=list)
    code_lang: str = ""
    code_text: str = ""


HEADING_STYLES = {
    1: "TITLE",
    2: "HEADING_1",
    3: "HEADING_2",
    4: "HEADING_3",
    5: "HEADING_4",
    6: "HEADING_5",
}

LINK_COLOR = {"red": 0.0667, "green": 0.3333, "blue": 0.8}     # ~#1155CC
GRAY_BG = {"red": 0.95, "green": 0.95, "blue": 0.95}
HEADER_ROW_BG = {"red": 0.93, "green": 0.93, "blue": 0.93}
CODE_BLOCK_BG = {"red": 0.965, "green": 0.965, "blue": 0.965}
CODE_BLOCK_BORDER = {"red": 0.82, "green": 0.82, "blue": 0.82}


# ── Markdown parsing ─────────────────────────────────────────────────────────


def parse_markdown(md_text: str) -> list[Block]:
    # Enable `linkify` so bare URLs in body text and table cells (e.g. GitHub
    # PR links inside Root Cause cells) render as real, blue, underlined
    # hyperlinks rather than plain text.
    md = (
        MarkdownIt("commonmark", {"html": False, "linkify": True})
        .enable("table")
        .enable("strikethrough")
        .enable("linkify")
    )
    tokens = md.parse(md_text)
    return _walk_tokens(tokens)


def _walk_inline(inline_tok) -> list[TextSpan]:
    """Convert a markdown-it inline token into flat TextSpan list."""
    spans: list[TextSpan] = []
    bold = italic = code = False
    link: Optional[str] = None

    for child in inline_tok.children or []:
        t = child.type
        if t == "text":
            spans.append(TextSpan(child.content, bold=bold, italic=italic, code=code, link=link))
        elif t == "softbreak":
            # Soft line breaks inside a paragraph: emit a "shift+enter" linebreak
            # (vertical tab) so multi-line MD paragraphs render with linebreaks
            # instead of being collapsed to a single line.
            spans.append(TextSpan("\u000B", bold=bold, italic=italic, code=code, link=link))
        elif t == "hardbreak":
            spans.append(TextSpan("\u000B", bold=bold, italic=italic, code=code, link=link))
        elif t == "code_inline":
            spans.append(TextSpan(child.content, bold=bold, italic=italic, code=True, link=link))
        elif t == "strong_open":
            bold = True
        elif t == "strong_close":
            bold = False
        elif t == "em_open":
            italic = True
        elif t == "em_close":
            italic = False
        elif t == "link_open":
            link = child.attrs.get("href", "") if hasattr(child, "attrs") else dict(child.attrGet("href") or {}).get("href")
            # markdown-it-py exposes attrs as either dict or list-of-pairs depending on version
            if isinstance(link, dict):
                link = link.get("href", "")
            if not link:
                link = (child.attrGet("href") or "")
        elif t == "link_close":
            link = None
        elif t == "image":
            # Drop images in v1, keep alt text
            alt = child.content or ""
            if alt:
                spans.append(TextSpan(f"[image: {alt}]", italic=True, bold=bold, code=code, link=link))
        elif t == "html_inline":
            # Skip inline HTML (e.g. <!-- comment -->); commonly used as markers
            continue
        else:
            # Unknown inline token: ignore but keep parent style.
            pass
    return spans


def _walk_tokens(tokens) -> list[Block]:
    blocks: list[Block] = []
    i = 0
    n = len(tokens)
    list_stack: list[bool] = []  # True if ordered

    while i < n:
        tok = tokens[i]
        t = tok.type

        if t == "heading_open":
            level = int(tok.tag.lstrip("h"))
            inline = tokens[i + 1]
            spans = _walk_inline(inline)
            blocks.append(Block(kind="heading", spans=spans, level=level))
            i += 3  # heading_open, inline, heading_close
            continue

        if t == "paragraph_open":
            inline = tokens[i + 1]
            spans = _walk_inline(inline)
            if list_stack:
                blocks.append(Block(kind="list_item", spans=spans,
                                    level=len(list_stack), ordered=list_stack[-1]))
            else:
                blocks.append(Block(kind="paragraph", spans=spans))
            i += 3
            continue

        if t == "bullet_list_open":
            list_stack.append(False)
            i += 1
            continue
        if t == "ordered_list_open":
            list_stack.append(True)
            i += 1
            continue
        if t in ("bullet_list_close", "ordered_list_close"):
            if list_stack:
                list_stack.pop()
            i += 1
            continue
        if t in ("list_item_open", "list_item_close"):
            i += 1
            continue

        if t == "hr":
            blocks.append(Block(kind="hr"))
            i += 1
            continue

        if t == "fence" or t == "code_block":
            blocks.append(Block(kind="code_block", code_lang=tok.info or "", code_text=tok.content.rstrip("\n")))
            i += 1
            continue

        if t == "table_open":
            # Walk through rows
            rows: list[list[list[TextSpan]]] = []
            j = i + 1
            while j < n and tokens[j].type != "table_close":
                if tokens[j].type == "tr_open":
                    cells: list[list[TextSpan]] = []
                    j += 1
                    while j < n and tokens[j].type != "tr_close":
                        if tokens[j].type in ("th_open", "td_open"):
                            inline = tokens[j + 1]
                            cells.append(_walk_inline(inline))
                            j += 3
                        else:
                            j += 1
                    rows.append(cells)
                j += 1
            blocks.append(Block(kind="table", table_rows=rows))
            i = j + 1  # past table_close
            continue

        if t == "blockquote_open":
            # Find matching close, render contents as italicized paragraph(s) prefixed with "> "
            depth = 1
            j = i + 1
            inner_blocks: list[Block] = []
            inner_tokens = []
            while j < n and depth > 0:
                if tokens[j].type == "blockquote_open":
                    depth += 1
                if tokens[j].type == "blockquote_close":
                    depth -= 1
                    if depth == 0:
                        break
                inner_tokens.append(tokens[j])
                j += 1
            inner_blocks = _walk_tokens(inner_tokens)
            for b in inner_blocks:
                if b.kind == "paragraph":
                    b.spans = [TextSpan("» ", italic=True)] + [
                        TextSpan(s.text, bold=s.bold, italic=True, code=s.code, link=s.link) for s in b.spans
                    ]
                blocks.append(b)
            i = j + 1
            continue

        # Skip everything else
        i += 1

    return blocks


# ── Rendering blocks → Docs requests ─────────────────────────────────────────


DEFAULT_BODY_FONT_SIZE_PT = 11


@dataclass
class RenderState:
    requests: list[dict] = field(default_factory=list)
    cursor: int = 1   # current insertion index in target doc
    style_ranges: list[tuple[int, int, dict]] = field(default_factory=list)  # (start, end, textStyle)
    para_styles: list[tuple[int, int, dict]] = field(default_factory=list)   # (start, end, paragraphStyle)
    bullets: list[tuple[int, int, str]] = field(default_factory=list)  # (start, end, glyphPreset)
    body_ranges: list[tuple[int, int]] = field(default_factory=list)   # ranges that should get the body font size (everything except headings)
    body_font_size: int = DEFAULT_BODY_FONT_SIZE_PT


def _emit_text(state: RenderState, text: str, style: dict | None = None) -> tuple[int, int]:
    if not text:
        return state.cursor, state.cursor
    start = state.cursor
    state.requests.append({
        "insertText": {
            "location": {"index": start},
            "text": text,
        }
    })
    end = start + len(text)
    state.cursor = end
    if style:
        state.style_ranges.append((start, end, style))
    return start, end


def _spans_textstyle(span: TextSpan) -> dict:
    style: dict[str, Any] = {}
    if span.bold:
        style["bold"] = True
    if span.italic:
        style["italic"] = True
    if span.code:
        style["weightedFontFamily"] = {"fontFamily": "Roboto Mono", "weight": 400}
        style["backgroundColor"] = {"color": {"rgbColor": GRAY_BG}}
    if span.link:
        style["link"] = {"url": span.link}
        style["foregroundColor"] = {"color": {"rgbColor": LINK_COLOR}}
        style["underline"] = True
    return style


def _style_fields(style: dict) -> str:
    """Compute the `fields` mask from the keys present in a textStyle dict."""
    keys = list(style.keys())
    return ",".join(keys) if keys else "*"


def _render_spans(state: RenderState, spans: list[TextSpan]) -> tuple[int, int]:
    block_start = state.cursor
    for s in spans:
        if not s.text:
            continue
        style = _spans_textstyle(s)
        _emit_text(state, s.text, style if style else None)
    return block_start, state.cursor


def _render_block(state: RenderState, block: Block) -> None:
    if block.kind == "heading":
        start = state.cursor
        _render_spans(state, block.spans)
        # Newline closing the paragraph
        _emit_text(state, "\n", None)
        named = HEADING_STYLES.get(block.level, "NORMAL_TEXT")
        state.para_styles.append((start, state.cursor, {"namedStyleType": named}))
        return

    if block.kind == "paragraph":
        start = state.cursor
        _render_spans(state, block.spans)
        _emit_text(state, "\n", None)
        # Body spacing: 6pt after, line spacing 1.15.
        state.para_styles.append((start, state.cursor, {
            "namedStyleType": "NORMAL_TEXT",
            "spaceBelow": {"magnitude": 6, "unit": "PT"},
            "lineSpacing": 115,
        }))
        state.body_ranges.append((start, state.cursor))
        return

    if block.kind == "list_item":
        start = state.cursor
        _render_spans(state, block.spans)
        _emit_text(state, "\n", None)
        preset = "BULLET_DISC_CIRCLE_SQUARE" if not block.ordered else "NUMBERED_DECIMAL_ALPHA_ROMAN"
        state.bullets.append((start, state.cursor, preset))
        state.body_ranges.append((start, state.cursor))
        return

    if block.kind == "hr":
        # Subtle breather: an empty paragraph.
        start = state.cursor
        _emit_text(state, "\n", None)
        state.body_ranges.append((start, state.cursor))
        return

    if block.kind == "code_block":
        start = state.cursor
        # Fenced code blocks should look like a block, not just inline code.
        # Google Docs has no first-class Markdown code block, so use paragraph
        # shading, light borders, indentation, and monospace text.
        _emit_text(state, block.code_text + "\n", {
            "weightedFontFamily": {"fontFamily": "Roboto Mono", "weight": 400},
            "fontSize": {"magnitude": max(state.body_font_size - 1, 8), "unit": "PT"},
        })
        state.para_styles.append((start, state.cursor, {
            "namedStyleType": "NORMAL_TEXT",
            "spaceAbove": {"magnitude": 4, "unit": "PT"},
            "spaceBelow": {"magnitude": 8, "unit": "PT"},
            "indentStart": {"magnitude": 12, "unit": "PT"},
            "indentEnd": {"magnitude": 12, "unit": "PT"},
            "shading": {"backgroundColor": {"color": {"rgbColor": CODE_BLOCK_BG}}},
            "borderTop": {
                "color": {"color": {"rgbColor": CODE_BLOCK_BORDER}},
                "width": {"magnitude": 0.5, "unit": "PT"},
                "padding": {"magnitude": 4, "unit": "PT"},
                "dashStyle": "SOLID",
            },
            "borderBottom": {
                "color": {"color": {"rgbColor": CODE_BLOCK_BORDER}},
                "width": {"magnitude": 0.5, "unit": "PT"},
                "padding": {"magnitude": 4, "unit": "PT"},
                "dashStyle": "SOLID",
            },
            "borderLeft": {
                "color": {"color": {"rgbColor": CODE_BLOCK_BORDER}},
                "width": {"magnitude": 0.5, "unit": "PT"},
                "padding": {"magnitude": 4, "unit": "PT"},
                "dashStyle": "SOLID",
            },
            "borderRight": {
                "color": {"color": {"rgbColor": CODE_BLOCK_BORDER}},
                "width": {"magnitude": 0.5, "unit": "PT"},
                "padding": {"magnitude": 4, "unit": "PT"},
                "dashStyle": "SOLID",
            },
        }))
        state.body_ranges.append((start, state.cursor))
        return

    if block.kind == "table":
        # Tables are handled in a dedicated post-pass so they don't break our index tracker.
        # We stamp a placeholder character that we'll later locate, replace with insertTable,
        # and fill in cells in a separate batch.
        # The placeholder is a unique sentinel paragraph so that downstream finds work.
        sentinel = f"\u2063TABLE_{id(block)}\u2063\n"
        _emit_text(state, sentinel, {"foregroundColor": {"color": {"rgbColor": {"red": 1.0, "green": 1.0, "blue": 1.0}}}})
        # Stash the table on the state for the post-pass.
        if not hasattr(state, "_pending_tables"):
            setattr(state, "_pending_tables", [])
        state._pending_tables.append((sentinel, block))  # type: ignore[attr-defined]
        return


# ── Style request emission ───────────────────────────────────────────────────


def _emit_style_requests(state: RenderState) -> list[dict]:
    """Emit requests in order: paragraph styles first (these can reset child
    text styles when namedStyleType changes), then text styles, then bullets.
    Sending text styles AFTER paragraph styles ensures bold/italic/links
    survive the namedStyleType assignment."""
    out: list[dict] = []

    for start, end, pstyle in state.para_styles:
        if end <= start:
            continue
        out.append({
            "updateParagraphStyle": {
                "range": {"startIndex": start, "endIndex": end},
                "paragraphStyle": pstyle,
                "fields": ",".join(pstyle.keys()),
            }
        })

    for start, end, preset in state.bullets:
        if end <= start:
            continue
        out.append({
            "createParagraphBullets": {
                "range": {"startIndex": start, "endIndex": end},
                "bulletPreset": preset,
            }
        })

    # Body font size: applied AFTER paragraph styles (so namedStyleType doesn't
    # override) but BEFORE specific text styles (so bold/mono/links keep their
    # font size since fields=fontSize composes with fields=bold etc.).
    for start, end in state.body_ranges:
        if end <= start:
            continue
        out.append({
            "updateTextStyle": {
                "range": {"startIndex": start, "endIndex": end},
                "textStyle": {"fontSize": {"magnitude": state.body_font_size, "unit": "PT"}},
                "fields": "fontSize",
            }
        })

    for start, end, style in state.style_ranges:
        if end <= start:
            continue
        out.append({
            "updateTextStyle": {
                "range": {"startIndex": start, "endIndex": end},
                "textStyle": style,
                "fields": _style_fields(style),
            }
        })

    return out


# ── Tables: separate batch after main render ─────────────────────────────────


def _render_tables(
    doc_id: str,
    pending: list[tuple[str, Block]],
    body_font_size: int = DEFAULT_BODY_FONT_SIZE_PT,
) -> int:
    """For each table sentinel paragraph, find its position in the doc, replace
    with an insertTable, and fill the cells. Returns number of tables rendered."""
    rendered = 0
    for sentinel, block in pending:
        rows = block.table_rows
        if not rows:
            continue
        n_rows = len(rows)
        n_cols = max(len(r) for r in rows)

        # Find the sentinel's position by re-fetching the doc.
        doc = docs_get(doc_id)
        idx = find_marker_index(doc, sentinel.split("\n", 1)[0])
        if idx is None:
            print(f"[md_to_gdoc] WARNING: could not locate table sentinel; skipping table.", file=sys.stderr)
            continue

        # Delete the sentinel paragraph (sentinel + trailing newline).
        # The sentinel content includes the trailing "\n" we inserted.
        sentinel_len = len(sentinel)
        docs_batch_update(doc_id, [{
            "deleteContentRange": {
                "range": {"startIndex": idx, "endIndex": idx + sentinel_len},
            }
        }])

        # Insert the table at the sentinel's old start position.
        docs_batch_update(doc_id, [{
            "insertTable": {
                "location": {"index": idx},
                "rows": n_rows,
                "columns": n_cols,
            }
        }])

        # Refetch and find the new table's cell start indices.
        doc = docs_get(doc_id)
        table_start, cells_indices = _find_table_cell_indices(doc, idx)
        if not cells_indices or len(cells_indices) != n_rows:
            print(
                f"[md_to_gdoc] WARNING: cell index mismatch after table insert "
                f"(idx={idx}, found_table_start={table_start}, rows_found={len(cells_indices)}, expected={n_rows}).",
                file=sys.stderr,
            )
            continue

        # Fill each cell IN REVERSE (last cell first) so earlier indices stay stable.
        all_requests: list[dict] = []
        flat_cells: list[tuple[int, int, list[TextSpan], bool]] = []  # (row, col, spans, is_header)
        for row_idx, row in enumerate(rows):
            for col_idx in range(n_cols):
                spans = row[col_idx] if col_idx < len(row) else []
                flat_cells.append((row_idx, col_idx, spans, row_idx == 0))
        # Sort descending by (row, col) so we fill from last to first.
        flat_cells.sort(key=lambda t: (t[0], t[1]), reverse=True)

        for row_idx, col_idx, spans, is_header in flat_cells:
            cell_start = cells_indices[row_idx][col_idx]
            cell_text = ""
            cell_style_ranges: list[tuple[int, int, dict]] = []
            local_idx = 0
            for s in spans:
                if not s.text:
                    continue
                seg_start = cell_start + 1 + local_idx  # +1 to skip cell's own paragraph start
                cell_text += s.text
                style = _spans_textstyle(s)
                if is_header:
                    style["bold"] = True
                if style:
                    cell_style_ranges.append((seg_start, seg_start + len(s.text), style))
                local_idx += len(s.text)

            # Force every cell's paragraph to NORMAL_TEXT — without this, cell
            # paragraphs sometimes inherit the namedStyleType of whatever heading
            # paragraph the table was inserted into, which inflates font size on
            # the trailing newlines. Apply BEFORE insertText so the range refers
            # to the empty cell paragraph that exists at this point in the batch.
            all_requests.append({
                "updateParagraphStyle": {
                    "range": {"startIndex": cell_start, "endIndex": cell_start + 1},
                    "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
                    "fields": "namedStyleType",
                }
            })
            if cell_text:
                all_requests.append({
                    "insertText": {
                        "location": {"index": cell_start + 1},
                        "text": cell_text,
                    }
                })
                # Apply body font size to the entire cell text + trailing newline,
                # so the cell-closing \n doesn't keep an inflated heading size.
                all_requests.append({
                    "updateTextStyle": {
                        "range": {
                            "startIndex": cell_start + 1,
                            "endIndex": cell_start + 1 + len(cell_text) + 1,
                        },
                        "textStyle": {"fontSize": {"magnitude": body_font_size, "unit": "PT"}},
                        "fields": "fontSize",
                    }
                })
                for s_start, s_end, st in cell_style_ranges:
                    all_requests.append({
                        "updateTextStyle": {
                            "range": {"startIndex": s_start, "endIndex": s_end},
                            "textStyle": st,
                            "fields": _style_fields(st),
                        }
                    })
            else:
                all_requests.append({
                    "updateTextStyle": {
                        "range": {"startIndex": cell_start + 1, "endIndex": cell_start + 2},
                        "textStyle": {"fontSize": {"magnitude": body_font_size, "unit": "PT"}},
                        "fields": "fontSize",
                    }
                })

        # Apply per-cell shading on the header row.
        if cells_indices and cells_indices[0]:
            for col_idx in range(n_cols):
                # We need the table's own range; instead, set background color of cell 0..n_cols-1 row 0.
                pass  # Cell shading via tableCellStyle requires the row/col location object.

        # Header-row shading via updateTableCellStyle (range-based).
        all_requests.append({
            "updateTableCellStyle": {
                "tableRange": {
                    "tableCellLocation": {
                        "tableStartLocation": {"index": table_start},
                        "rowIndex": 0,
                        "columnIndex": 0,
                    },
                    "rowSpan": 1,
                    "columnSpan": n_cols,
                },
                "tableCellStyle": {
                    "backgroundColor": {"color": {"rgbColor": HEADER_ROW_BG}},
                    "paddingTop": {"magnitude": 6, "unit": "PT"},
                    "paddingBottom": {"magnitude": 6, "unit": "PT"},
                    "paddingLeft": {"magnitude": 8, "unit": "PT"},
                    "paddingRight": {"magnitude": 8, "unit": "PT"},
                },
                "fields": "backgroundColor,paddingTop,paddingBottom,paddingLeft,paddingRight",
            }
        })

        # Body-row padding (apply to all rows; header gets overridden by the request above order).
        all_requests.insert(0, {
            "updateTableCellStyle": {
                "tableStartLocation": {"index": table_start},
                "tableCellStyle": {
                    "paddingTop": {"magnitude": 6, "unit": "PT"},
                    "paddingBottom": {"magnitude": 6, "unit": "PT"},
                    "paddingLeft": {"magnitude": 8, "unit": "PT"},
                    "paddingRight": {"magnitude": 8, "unit": "PT"},
                },
                "fields": "paddingTop,paddingBottom,paddingLeft,paddingRight",
            }
        })

        # Submit in chunks (Docs limits batches; ~1000 reqs is fine but be safe).
        for chunk in _chunks(all_requests, 400):
            docs_batch_update(doc_id, chunk)
        rendered += 1
        print(f"[md_to_gdoc] table {rendered}: {n_rows}x{n_cols} rendered.", file=sys.stderr)

    return rendered


def _find_table_cell_indices(doc: dict, near_index: int) -> tuple[int, list[list[int]]]:
    """Find the first table at-or-after `near_index`, returning (table_start, cell-index-matrix)."""
    best: tuple[int, list[list[int]]] | None = None
    for el in doc.get("body", {}).get("content", []):
        table = el.get("table")
        if not table:
            continue
        si = el.get("startIndex", -1)
        if si < near_index:
            continue
        # First table at-or-after near_index wins.
        result: list[list[int]] = []
        for row in table.get("tableRows", []):
            row_cells = []
            for cell in row.get("tableCells", []):
                row_cells.append(cell.get("startIndex", -1))
            result.append(row_cells)
        return si, result
    return -1, []


def _chunks(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i + n]


# ── Monospace post-pass ──────────────────────────────────────────────────────


DEFAULT_MONOSPACE_PATTERNS = [
    r"\bQ[A-Z0-9]{13,15}\b",                                   # PagerDuty IDs
    r"\b[A-Z]{2,5}-\d{1,6}\b",                                  # JIRA tickets
    r"\b\d{4}-\d{2}-\d{2} \d{1,2}:\d{2} ?(?:AM|PM)? ?P[DS]T\b", # PDT timestamps
]


def apply_monospace_post_pass(doc_id: str, patterns: list[str]) -> int:
    """Scan the doc body, find regex matches in plain text, and apply Roboto Mono."""
    if not patterns:
        return 0
    doc = docs_get(doc_id)
    matches: list[tuple[int, int]] = []  # (start, end) global doc indices
    for el in doc.get("body", {}).get("content", []):
        para = el.get("paragraph")
        if not para:
            continue
        for run in para.get("elements", []):
            tr = run.get("textRun")
            if not tr:
                continue
            content = tr.get("content", "")
            base = run.get("startIndex", 0)
            for pat in patterns:
                for m in re.finditer(pat, content):
                    matches.append((base + m.start(), base + m.end()))
    # Also scan inside table cells.
    for el in doc.get("body", {}).get("content", []):
        table = el.get("table")
        if not table:
            continue
        for row in table.get("tableRows", []):
            for cell in row.get("tableCells", []):
                for inner in cell.get("content", []):
                    para = inner.get("paragraph")
                    if not para:
                        continue
                    for run in para.get("elements", []):
                        tr = run.get("textRun")
                        if not tr:
                            continue
                        content = tr.get("content", "")
                        base = run.get("startIndex", 0)
                        for pat in patterns:
                            for m in re.finditer(pat, content):
                                matches.append((base + m.start(), base + m.end()))

    if not matches:
        return 0
    requests_list = [
        {
            "updateTextStyle": {
                "range": {"startIndex": s, "endIndex": e},
                "textStyle": {"weightedFontFamily": {"fontFamily": "Roboto Mono", "weight": 400}},
                "fields": "weightedFontFamily",
            }
        }
        for s, e in matches
    ]
    for chunk in _chunks(requests_list, 400):
        docs_batch_update(doc_id, chunk)
    return len(matches)


# ──────────────────────────────────────────────────────────────────────────────
# Main pipeline
# ──────────────────────────────────────────────────────────────────────────────


def wipe_body(doc_id: str) -> int:
    doc = docs_get(doc_id)
    end = doc_end_index(doc)
    if end <= 2:
        return 0
    docs_batch_update(doc_id, [{
        "deleteContentRange": {"range": {"startIndex": 1, "endIndex": end - 1}}
    }])
    return end - 2


def render_md_to_doc(
    md_text: str,
    doc_id: str,
    *,
    mode: str = "insert-before",
    insert_before: str = "<!-- INSERT HERE -->",
    extra_monospace: list[str] | None = None,
    use_default_monospace: bool = True,
    title: Optional[str] = None,
    dry_run: bool = False,
    body_font_size: int = DEFAULT_BODY_FONT_SIZE_PT,
) -> None:
    blocks = parse_markdown(md_text)

    # Determine starting cursor.
    if dry_run:
        print(f"[dry-run] {len(blocks)} blocks parsed. Mode={mode}.", file=sys.stderr)
        for b in blocks[:30]:
            print(f"  - {b.kind} (level={b.level}, spans={len(b.spans)})", file=sys.stderr)
        return

    if mode == "replace":
        deleted = wipe_body(doc_id)
        print(f"[md_to_gdoc] wiped {deleted} chars from doc body.", file=sys.stderr)
        start_index = 1
    elif mode == "append":
        doc = docs_get(doc_id)
        start_index = max(doc_end_index(doc) - 1, 1)
    elif mode == "insert-before":
        doc = docs_get(doc_id)
        idx = find_marker_index(doc, insert_before)
        if idx is None:
            print(
                f"[md_to_gdoc] WARNING: marker {insert_before!r} not found; falling back to append.",
                file=sys.stderr,
            )
            start_index = max(doc_end_index(doc) - 1, 1)
        else:
            start_index = idx
    else:
        raise SystemExit(f"unknown mode: {mode}")

    state = RenderState(cursor=start_index, body_font_size=body_font_size)
    for b in blocks:
        _render_block(state, b)
    # Ensure doc ends with a newline (helps spacing if appending).
    _emit_text(state, "\n", None)

    # 1) Submit text inserts (forward order works because all inserts are at
    #    state.cursor which we've been advancing manually).
    insert_chunks = [r for r in state.requests]
    print(f"[md_to_gdoc] inserting {len(insert_chunks)} text ops...", file=sys.stderr)
    for chunk in _chunks(insert_chunks, 400):
        docs_batch_update(doc_id, chunk)

    # 2) Apply text/paragraph styles + bullets.
    style_reqs = _emit_style_requests(state)
    print(f"[md_to_gdoc] applying {len(style_reqs)} style ops...", file=sys.stderr)
    for chunk in _chunks(style_reqs, 400):
        docs_batch_update(doc_id, chunk)

    # 3) Render real tables in place of sentinels.
    pending_tables = getattr(state, "_pending_tables", [])
    if pending_tables:
        print(f"[md_to_gdoc] rendering {len(pending_tables)} tables...", file=sys.stderr)
        _render_tables(doc_id, pending_tables, body_font_size=body_font_size)

    # 4) Monospace post-pass.
    patterns: list[str] = []
    if use_default_monospace:
        patterns.extend(DEFAULT_MONOSPACE_PATTERNS)
    if extra_monospace:
        patterns.extend(extra_monospace)
    if patterns:
        n = apply_monospace_post_pass(doc_id, patterns)
        print(f"[md_to_gdoc] applied monospace to {n} regex matches.", file=sys.stderr)

    # 5) Optional title.
    if title:
        docs_update_title(doc_id, title)
        print(f"[md_to_gdoc] updated doc title to {title!r}.", file=sys.stderr)


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────


def main() -> int:
    p = argparse.ArgumentParser(description="Convert markdown into a Google Doc.")
    p.add_argument("--md", required=True, help="Path to the markdown source file.")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--doc-url", help="Google Doc URL.")
    g.add_argument("--doc-id", help="Google Doc ID.")
    p.add_argument("--mode", choices=["replace", "insert-before", "append"], default="insert-before")
    p.add_argument("--insert-before", default="<!-- INSERT HERE -->",
                   help="Marker text in the target doc (insert-before mode only).")
    p.add_argument("--monospace-regex", action="append", default=[],
                   help="Extra regex pattern to render in monospace (repeatable).")
    p.add_argument("--no-default-monospace", action="store_true",
                   help="Disable built-in monospace patterns (PD IDs, JIRA, PDT timestamps).")
    p.add_argument("--title", help="Update the doc title.")
    p.add_argument("--font-size", type=int, default=DEFAULT_BODY_FONT_SIZE_PT,
                   help=f"Body text font size in points (default: {DEFAULT_BODY_FONT_SIZE_PT}). Headings keep their default sizes.")
    p.add_argument("--dry-run", action="store_true", help="Print plan without calling the API.")
    args = p.parse_args()

    doc_id = parse_doc_id(args.doc_url or args.doc_id)
    try:
        with open(args.md, "r", encoding="utf-8") as f:
            md_text = f.read()
    except OSError as e:
        raise SystemExit(f"could not read {args.md}: {e}")

    print(f"[md_to_gdoc] target doc: {doc_id}", file=sys.stderr)
    render_md_to_doc(
        md_text,
        doc_id,
        mode=args.mode,
        insert_before=args.insert_before,
        extra_monospace=args.monospace_regex,
        use_default_monospace=not args.no_default_monospace,
        title=args.title,
        dry_run=args.dry_run,
        body_font_size=args.font_size,
    )
    print(f"[md_to_gdoc] done. https://docs.google.com/document/d/{doc_id}/edit", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
