"""Business contract of a server template (Phase 05, D-062).

A template-level design change may reorder blocks, add or remove neutral wrappers (div/span) and change classes.
It may not change what the server, the browser or assistive technology depend on:

* string.Template placeholders (data bindings), as a multiset;
* every non-wrapper element with all its attributes except `class` (forms, fields, hidden CSRF values, buttons, links,
  ids, label `for`, ARIA, roles, data-*, tabindex, headings, tables, meters, landmarks…), keyed by its semantic
  ancestor path — so moving an input out of its <label> or a cell out of its table is a change;
* visible text, keyed the same way;
* no new scripts, frames, embedded objects, <base>/<meta>/<link>/<style>, inline event handlers, inline styles or
  javascript: URLs.

Reading order may change (that is the point of a block reorganisation); it is reported for review.
This is a conservative structural check, not an HTML sanitizer or a proof of behavioural equivalence.
"""
from __future__ import annotations

import re
from collections import Counter
from html.parser import HTMLParser

WRAPPERS = {"div", "span"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
FORBIDDEN = {"script", "iframe", "frame", "frameset", "object", "embed", "applet", "base", "meta", "link", "style", "template", "noscript"}
PLACEHOLDER = re.compile(r"\$(?:\{([_a-zA-Z][_a-zA-Z0-9]*)\}|([_a-zA-Z][_a-zA-Z0-9]*))")


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool]] = []        # (tag, semantic?)
        self.elements: Counter = Counter()
        self.text: Counter = Counter()
        self.order: list[str] = []
        self.risky: Counter = Counter()
        self.tags: Counter = Counter()

    def _path(self):
        return tuple(t for t, sem in self.stack if sem)

    def handle_starttag(self, tag, attrs):
        self.tags[tag] += 1
        keep = tuple(sorted((k, v or "") for k, v in attrs if k != "class"))
        if tag in FORBIDDEN:
            self.risky[("tag", tag, keep)] += 1
        for k, v in attrs:
            if k.startswith("on") or k == "style" or k == "srcdoc":
                self.risky[("attr", tag, k, v or "")] += 1
            if k in ("href", "src", "action", "formaction", "xlink:href") and re.match(r"\s*(javascript|vbscript|data):", v or "", re.I):
                self.risky[("url", tag, k, v)] += 1
        semantic = not (tag in WRAPPERS and not keep)
        if semantic:
            self.elements[(self._path(), tag, keep)] += 1
        if tag not in VOID:
            self.stack.append((tag, semantic))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.stack[-1][0] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        t = re.sub(r"\s+", " ", data).strip()
        if t:
            self.text[(self._path(), t)] += 1
            self.order.append(t)


def contract(html: str) -> dict:
    p = _Parser()
    p.feed(html)
    p.close()
    return {"placeholders": Counter(a or b for a, b in PLACEHOLDER.findall(html.replace("$$", ""))),
            "elements": p.elements, "text": p.text, "order": p.order, "risky": p.risky, "tags": p.tags}


def _show(c: Counter, n=4):
    return [f"{k} ×{v}" for k, v in list(c.items())[:n]]


def check(before: str, after: str) -> dict:
    """Compare two templates. Returns {ok, violations: [...], readingOrderChanged, wrappers: {tag: delta}}."""
    a, b = contract(before), contract(after)
    v = []
    for key, label in (("placeholders", "data binding placeholders"), ("elements", "business/semantic elements"), ("text", "visible text")):
        removed, added = a[key] - b[key], b[key] - a[key]
        if removed or added:
            v.append(f"{label} changed: removed {_show(removed)}; added {_show(added)}")
    new_risky = b["risky"] - a["risky"]
    if new_risky:
        v.append(f"new script/frame/style/event-handler/URL content: {_show(new_risky)}")
    wrappers = {t: b["tags"][t] - a["tags"][t] for t in WRAPPERS if b["tags"][t] != a["tags"][t]}
    return {"ok": not v, "violations": v, "readingOrderChanged": a["order"] != b["order"], "wrappers": wrappers,
            "elements": sum(a["elements"].values()), "placeholders": sorted(a["placeholders"])}
