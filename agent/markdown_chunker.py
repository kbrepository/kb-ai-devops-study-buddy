"""Heading-aware Markdown chunks with a soft word budget.

Preserve original paragraph/list/table/code formatting, repeat heading paths
and never split fenced code. A long indivisible block may exceed the target.
This intentionally supports ATX headings, not a full Markdown AST.
"""

import re
from dataclasses import dataclass

CHUNKER_VERSION = "markdown-atx-v1"
TARGET_WORDS = 180
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)\s*$")
RULE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")


@dataclass(frozen=True)
class Chunk:
    content: str
    heading_path: tuple[str, ...]


def split_markdown(content, target_words=TARGET_WORDS):
    """Return chunks in source order; headings inside fenced code are literal."""
    if target_words < 1:
        raise ValueError("target_words must be positive.")

    result = []
    headings = []
    blocks = []
    block = []
    fence = None

    def flush_block():
        if block:
            text = "\n".join(block).strip("\n")
            if text.strip():
                blocks.append(text)
            block.clear()

    def flush_section():
        flush_block()
        prefix = "\n".join("#" * level + " " + name for level, name in headings)
        prefix_words = len(prefix.split())
        pending = []

        def emit():
            body = "\n\n".join(pending)
            rendered = prefix + "\n\n" + body if prefix else body
            result.append(Chunk(rendered, tuple(name for _, name in headings)))
            pending.clear()

        words = prefix_words
        for part in blocks:
            count = len(part.split())
            if pending and words + count > target_words:
                emit()
                words = prefix_words
            pending.append(part)
            words += count
        if pending:
            emit()
        blocks.clear()

    for line in content.splitlines():
        marker = FENCE.match(line)
        if fence:
            block.append(line)
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
                flush_block()
            continue

        if marker:
            flush_block()
            fence = marker[1]
            block.append(line)
            continue

        heading = HEADING.match(line)
        if heading:
            flush_section()
            level = len(heading[1])
            name = re.sub(r"\s+#+\s*$", "", heading[2])
            while headings and headings[-1][0] >= level:
                headings.pop()
            headings.append((level, name))
        elif RULE.match(line):
            flush_block()  # Decorative divider, not evidence on its own.
        elif not line.strip():
            # Keep blank lines inside multi-paragraph lists and tables as
            # boundaries between blocks; never collapse nonblank lines.
            flush_block()
        else:
            block.append(line)
    if fence:
        raise ValueError("Unclosed Markdown code fence.")
    flush_section()
    return result
