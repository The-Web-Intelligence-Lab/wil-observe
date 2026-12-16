"""Deterministic comparisons of decoded JSON, plain text and static HTML."""

from difflib import SequenceMatcher
from html.parser import HTMLParser
from math import isfinite

_SKIP = {"head", "script", "style", "template", "noscript", "title"}
_HEAD_CONTENT = {
    "base",
    "basefont",
    "bgsound",
    "link",
    "meta",
    "noframes",
    "noscript",
    "script",
    "style",
    "template",
    "title",
}
_VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}
_BLOCK = {
    "address",
    "article",
    "aside",
    "blockquote",
    "br",
    "dd",
    "div",
    "dl",
    "dt",
    "fieldset",
    "figcaption",
    "figure",
    "footer",
    "form",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "hr",
    "li",
    "main",
    "nav",
    "ol",
    "p",
    "pre",
    "section",
    "table",
    "td",
    "th",
    "tr",
    "ul",
}


class _VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skipped = []

    def handle_starttag(self, tag, attrs):
        # HTML permits the end tag of head to be omitted.
        if self.skipped == ["head"] and tag not in _HEAD_CONTENT:
            self.skipped.clear()
        if self.skipped or tag in _SKIP or "hidden" in dict(attrs):
            if tag not in _VOID:
                self.skipped.append(tag)
        elif tag in _BLOCK:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.skipped:
            if tag in self.skipped:
                while self.skipped.pop() != tag:
                    pass
        elif tag in _BLOCK:
            self.parts.append(" ")

    def handle_data(self, data):
        if self.skipped == ["head"] and data.strip():
            self.skipped.clear()
        if not self.skipped:
            self.parts.append(data)


def _visible(html):
    parser = _VisibleText()
    parser.feed(html)
    parser.close()
    return " ".join("".join(parser.parts).split())


def _validate(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError("JSON object keys must be strings")
            _validate(item)
    elif isinstance(value, list):
        for item in value:
            _validate(item)
    elif isinstance(value, float):
        if not isfinite(value):
            raise ValueError("JSON numbers must be finite")
    elif value is not None and not isinstance(value, (str, int)):
        raise TypeError("Expected a decoded JSON value")


def _changes(before, after, path):
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(before.keys() | after.keys()):
            child = path + "/" + key.replace("~", "~0").replace("/", "~1")
            if key not in before:
                yield {"op": "add", "path": child, "after": after[key]}
            elif key not in after:
                yield {"op": "remove", "path": child, "before": before[key]}
            else:
                yield from _changes(before[key], after[key], child)
    elif isinstance(before, list) and isinstance(after, list):
        common = min(len(before), len(after))
        for i in range(common):
            yield from _changes(before[i], after[i], f"{path}/{i}")
        for i in reversed(range(common, len(before))):
            yield {"op": "remove", "path": f"{path}/{i}", "before": before[i]}
        for i in range(common, len(after)):
            yield {"op": "add", "path": f"{path}/{i}", "after": after[i]}
    elif isinstance(before, bool) != isinstance(after, bool) or before != after:
        yield {"op": "replace", "path": path, "before": before, "after": after}


def diff(before, after, kind="json") -> list[dict]:
    """Return add/remove/replace records with before and/or after values.

    JSON uses JSON Pointer paths (empty at root) and positional arrays.
    HTML compares whitespace-normalized visible text at root without CSS or JS.
    Text preserves line endings and reports zero-based starting line offsets
    in each input. An empty list means no change under the selected comparison.
    """
    if kind == "json":
        _validate(before)
        _validate(after)
        return list(_changes(before, after, ""))
    if kind not in ("html", "text"):
        raise ValueError("kind must be 'json', 'html' or 'text'")
    if not isinstance(before, str) or not isinstance(after, str):
        raise TypeError(f"{kind} inputs must be strings")
    if kind == "html":
        return list(_changes(_visible(before), _visible(after), ""))

    left = before.splitlines(keepends=True)
    right = after.splitlines(keepends=True)
    changes = []
    for tag, i, end_i, j, end_j in SequenceMatcher(
        None, left, right, autojunk=False
    ).get_opcodes():
        if tag == "equal":
            continue
        op = {"insert": "add", "delete": "remove", "replace": "replace"}[tag]
        change = {"op": op, "before_line": i, "after_line": j}
        if i < end_i:
            change["before"] = "".join(left[i:end_i])
        if j < end_j:
            change["after"] = "".join(right[j:end_j])
        changes.append(change)
    return changes
