"""Render administrator-authored content for public and preview pages."""

import nh3
from markdown_it import MarkdownIt

_MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
_ATTRIBUTES = {tag: set(attributes) for tag, attributes in nh3.ALLOWED_ATTRIBUTES.items()}
_ATTRIBUTES.setdefault("*", set()).update({"class", "style"})
_CLEANER = nh3.Cleaner(
    attributes=_ATTRIBUTES,
    filter_style_properties={
        "background", "border", "border-radius", "color", "display", "font-size",
        "font-style", "font-weight", "gap", "grid-template-columns", "height",
        "line-height", "margin", "margin-top", "max-width", "padding",
        "text-align", "text-decoration", "width",
    },
)


def clean_page(html: str) -> str:
    return _CLEANER.clean(html)


def render_newsletter(markdown: str) -> str:
    return clean_page(_MARKDOWN.render(markdown))
