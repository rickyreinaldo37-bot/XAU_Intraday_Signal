"""Minimal, dependency-free Markdown -> HTML converter for the email channel.

Supports exactly what the outlook reports use: headings, paragraphs, bullet
lists, tables, blockquotes, horizontal rules, bold/italic/code spans. Not a
general-purpose Markdown engine.
"""
from __future__ import annotations

import html
import re

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<!\*)\*([^*]+?)\*(?!\*)")
_CODE = re.compile(r"`([^`]+?)`")


def _inline(text: str) -> str:
    out = html.escape(text, quote=False)
    out = _BOLD.sub(r"<strong>\1</strong>", out)
    out = _ITALIC.sub(r"<em>\1</em>", out)
    out = _CODE.sub(r"<code>\1</code>", out)
    return out


def _is_table_divider(line: str) -> bool:
    body = line.strip().strip("|").strip()
    return bool(body) and all(set(cell.strip()) <= {"-", ":"} for cell in body.split("|"))


def _table_cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def markdown_to_html(markdown: str) -> str:
    lines = markdown.splitlines()
    out: list[str] = []
    i = 0
    in_list = False

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            close_list()
            i += 1
            continue

        if stripped.startswith("#"):
            close_list()
            level = min(len(stripped) - len(stripped.lstrip("#")), 6)
            out.append(f"<h{level}>{_inline(stripped[level:].strip())}</h{level}>")
            i += 1
            continue

        if stripped in ("---", "***", "___"):
            close_list()
            out.append("<hr/>")
            i += 1
            continue

        if stripped.startswith(">"):
            close_list()
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append("<blockquote><p>" + _inline(" ".join(quote_lines)) + "</p></blockquote>")
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and _is_table_divider(lines[i + 1]):
            close_list()
            headers = _table_cells(stripped)
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_table_cells(lines[i]))
                i += 1
            out.append('<table border="1" cellpadding="6" cellspacing="0">')
            out.append(
                "<thead><tr>" + "".join(f"<th>{_inline(h)}</th>" for h in headers) + "</tr></thead>"
            )
            out.append("<tbody>")
            for row in rows:
                out.append("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in row) + "</tr>")
            out.append("</tbody></table>")
            continue

        if stripped.startswith(("- ", "* ")):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{_inline(stripped[2:].strip())}</li>")
            i += 1
            continue

        close_list()
        out.append(f"<p>{_inline(stripped)}</p>")
        i += 1

    close_list()
    return "\n".join(out)


def wrap_email_html(body_html: str, title: str) -> str:
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'/></head>"
        "<body style=\"font-family: Georgia, 'Times New Roman', serif; color: #1a1a1a; "
        "max-width: 760px; margin: 0 auto; padding: 24px; line-height: 1.55;\">"
        f"<div style='font-size: 12px; color: #8a6d1d; letter-spacing: 1px; "
        f"text-transform: uppercase;'>Daily Research — {_inline(title)}</div>"
        f"{body_html}"
        "</body></html>"
    )
