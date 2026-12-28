"""Strict HTML sanitization and editorial text utilities to prevent XSS."""

import html
import math
import re
from html.parser import HTMLParser
from typing import Dict, List, Set, Tuple
from urllib.parse import urlparse

ALLOWED_TAGS: Set[str] = {
    "p", "br", "hr",
    "h1", "h2", "h3", "h4", "h5", "h6",
    "strong", "b", "em", "i", "u", "s", "del", "mark",
    "ul", "ol", "li",
    "blockquote", "pre", "code",
    "a", "img", "figure", "figcaption",
    "table", "thead", "tbody", "tr", "th", "td",
    "span", "div",
}

VOID_TAGS: Set[str] = {"br", "hr", "img"}
STRIP_CONTENT_TAGS: Set[str] = {"script", "style", "iframe", "object", "embed", "svg", "math", "form"}

ALLOWED_ATTRS: Dict[str, Set[str]] = {
    "a": {"href", "title", "target", "rel"},
    "img": {"src", "alt", "title", "width", "height", "loading"},
    "code": {"class"},
    "pre": {"class"},
    "span": {"class"},
    "div": {"class"},
    "th": {"colspan", "rowspan"},
    "td": {"colspan", "rowspan"},
}

SAFE_URL_SCHEMES: Set[str] = {"http", "https", "mailto"}


def _is_safe_url(value: str) -> bool:
    cleaned = value.strip()
    if not cleaned:
        return False
    if cleaned.startswith("/"):
        return not cleaned.startswith("//")
    parsed = urlparse(cleaned)
    return parsed.scheme.lower() in SAFE_URL_SCHEMES


class _SanitizingHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self._chunks: List[str] = []
        self._strip_depth = 0
        self._tag_stack: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if tag_l in STRIP_CONTENT_TAGS:
            self._strip_depth += 1
            return
        if self._strip_depth > 0 or tag_l not in ALLOWED_TAGS:
            return

        allowed = ALLOWED_ATTRS.get(tag_l, set())
        safe_attrs: List[str] = []
        has_blank_target = False

        for attr_name, attr_val in attrs:
            name_l = attr_name.lower()
            if name_l.startswith("on") or name_l not in allowed or attr_val is None:
                continue
            val = attr_val.strip()
            if name_l in {"href", "src"} and not _is_safe_url(val):
                continue
            if name_l == "target":
                if val == "_blank":
                    has_blank_target = True
                else:
                    val = "_self"
            if name_l == "class":
                # Keep only benign highlight/typography class tokens
                tokens = [t for t in val.split() if re.match(r"^[a-zA-Z0-9_-]{1,40}$", t)]
                if not tokens:
                    continue
                val = " ".join(tokens)
            safe_attrs.append(f'{name_l}="{html.escape(val, quote=True)}"')

        if tag_l == "a" and has_blank_target:
            safe_attrs = [a for a in safe_attrs if not a.startswith("rel=")]
            safe_attrs.append('rel="noopener noreferrer nofollow"')

        attr_str = (" " + " ".join(safe_attrs)) if safe_attrs else ""
        self._chunks.append(f"<{tag_l}{attr_str}>")
        if tag_l not in VOID_TAGS:
            self._tag_stack.append(tag_l)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l in STRIP_CONTENT_TAGS:
            if self._strip_depth > 0:
                self._strip_depth -= 1
            return
        if self._strip_depth > 0 or tag_l not in ALLOWED_TAGS or tag_l in VOID_TAGS:
            return
        if tag_l in self._tag_stack:
            while self._tag_stack:
                top = self._tag_stack.pop()
                self._chunks.append(f"</{top}>")
                if top == tag_l:
                    break

    def handle_data(self, data: str) -> None:
        if self._strip_depth == 0:
            self._chunks.append(html.escape(data, quote=False))

    def handle_entityref(self, name: str) -> None:
        if self._strip_depth == 0:
            self._chunks.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        if self._strip_depth == 0:
            self._chunks.append(f"&#{name};")

    def get_html(self) -> str:
        while self._tag_stack:
            self._chunks.append(f"</{self._tag_stack.pop()}>")
        return "".join(self._chunks).strip()


def sanitize_html(raw_html: str) -> str:
    """Sanitize rich-text HTML to neutralize XSS payloads."""
    if not raw_html:
        return ""
    parser = _SanitizingHTMLParser()
    parser.feed(raw_html)
    parser.close()
    return parser.get_html()


def strip_plain_text(value: str) -> str:
    """Strip HTML tags and normalize whitespace for excerpts and plain text fields."""
    no_tags = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(no_tags)).strip()


def compute_reading_metrics(markdown_text: str, html_text: str = "") -> Tuple[int, int]:
    """Return (word_count, estimated_reading_time_minutes)."""
    source = markdown_text.strip() or strip_plain_text(html_text)
    words = re.findall(r"\b\w+\b", source)
    count = len(words)
    minutes = max(1, math.ceil(count / 225)) if count > 0 else 1
    return count, minutes


def slugify(text: str, fallback: str = "story") -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return (cleaned[:96].strip("-")) or fallback
