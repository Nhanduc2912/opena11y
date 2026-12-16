"""Lightweight HTML DOM tree parser with source position tracking."""

from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser


VOID_ELEMENTS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})


@dataclass
class HtmlNode:
    """Represents an element in the parsed HTML tree."""

    tag: str
    attrs: dict[str, str | None] = field(default_factory=dict)
    line: int = 1
    column: int = 1
    text_parts: list[str] = field(default_factory=list)
    children: list[HtmlNode] = field(default_factory=list)
    parent: HtmlNode | None = field(default=None, repr=False)

    def attr(self, name: str, default: str | None = None) -> str | None:
        return self.attrs.get(name.lower(), default)

    def has_attr(self, name: str) -> bool:
        return name.lower() in self.attrs

    def full_text(self) -> str:
        """Return combined text of this node and its descendants."""
        parts = list(self.text_parts)
        for child in self.children:
            parts.append(child.full_text())
        return " ".join(" ".join(parts).split())

    def walk(self) -> list[HtmlNode]:
        """Pre-order traversal of this node and all descendants."""
        nodes = [self]
        for child in self.children:
            nodes.extend(child.walk())
        return nodes


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = HtmlNode(tag="#document")
        self._stack: list[HtmlNode] = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        line, col = self.getpos()
        attr_dict = {k.lower(): v for k, v in attrs}
        node = HtmlNode(
            tag=tag_lower,
            attrs=attr_dict,
            line=line,
            column=col + 1,
            parent=self._stack[-1],
        )
        self._stack[-1].children.append(node)
        if tag_lower not in VOID_ELEMENTS:
            self._stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        line, col = self.getpos()
        attr_dict = {k.lower(): v for k, v in attrs}
        node = HtmlNode(
            tag=tag_lower,
            attrs=attr_dict,
            line=line,
            column=col + 1,
            parent=self._stack[-1],
        )
        self._stack[-1].children.append(node)

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        for idx in range(len(self._stack) - 1, 0, -1):
            if self._stack[idx].tag == tag_lower:
                del self._stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        if data.strip():
            self._stack[-1].text_parts.append(data.strip())


def parse_html(html_text: str) -> HtmlNode:
    """Parse HTML text into an HtmlNode tree."""
    builder = _TreeBuilder()
    builder.feed(html_text)
    builder.close()
    return builder.root
