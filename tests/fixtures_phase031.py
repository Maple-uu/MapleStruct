"""Synthetic fixtures for Phase 03.1 tests (no third-party page content)."""


def capture(cid="sample", url="https://example.org/dashboard", sidebar=True, cards=8, shadow=6, border=2, radius=8, maxw=None,
            heading=("Example Sans", 28, "600", "none"), body_bg="rgb(248, 250, 252)", button="rgb(37, 99, 235)"):
    metrics = {
        "title": "Synthetic", "lang": "en", "viewport": [1440, 900],
        "counts": {"header": 1, "nav": 1, "main": 1, "aside": 1 if sidebar else 0, "footer": 0, "h1": 1, "h2": 3, "h3": 0, "table": 1,
                   "form": 0, "input": 2, "button": 6, "link": 20, "img": 0, "svg": 10, "iframe": 0},
        "headings": [["h1", "Overview"]],
        "headingFamily": heading[0], "headingSize": heading[1], "headingWeight": heading[2], "headingTransform": heading[3],
        "canvas": body_bg, "overlaySkipped": False,
        "interactive": [[button, 9], ["rgb(15, 23, 42)", 5]],
        "typography": {"families": [["Segoe UI", 3000], [heading[0], 40]], "sizes": [["14", 2500], ["28", 40], ["12", 300]],
                       "weights": [["400", 2500]], "lineHeights": [["1.43", 2000]]},
        "color": {"text": [["rgb(15, 23, 42)", 2000], ["rgb(100, 116, 139)", 600]],
                  "backgrounds": [[body_bg, 900], ["rgb(255, 255, 255)", 500]], "body": body_bg, "html": "rgba(0, 0, 0, 0)"},
        "shape": {"radii": [[radius, 20]], "shadowShare": 0.3, "borderShare": 0.4, "cards": cards, "cardShadow": shadow, "cardBorder": border,
                  "cardRadiusMedian": radius},
        "spacing": [["16", 40], ["8", 30], ["24", 20], ["12", 10]],
        "layout": {"sidebar": {"tag": "aside", "x": 0, "y": 0, "w": 240, "h": 900, "pos": "fixed", "bg": "rgb(255, 255, 255)"} if sidebar else None,
                   "topbar": None if sidebar else {"tag": "header", "x": 0, "y": 0, "w": 1440, "h": 56, "pos": "static", "bg": "rgb(255, 255, 255)"},
                   "landmarks": [], "contentMaxWidth": maxw, "mainWidth": 1200, "gridContainers": 4, "tableRowHeightMedian": 40,
                   "controlHeightMedian": 36, "scrollHeight": 2000, "horizontalOverflow": 0}}
    return {"id": cid, "url": url, "capturedAt": "2026-12-06T10:00:00.000Z", "browser": "158.0.0.0", "tool": "playwright-core test",
            "blocked": [], "viewports": [{"viewport": [1440, 900], "status": 200, "finalUrl": url, "metrics": metrics,
                                          "screenshot": {"file": "1440x900.png", "sha256": "0" * 64},
                                          "axe": {"version": "4.14.1", "violations": [{"id": "color-contrast", "impact": "serious", "nodes": 2, "help": "x"}]}}]}


OD_DESIGN_MD = """# Design System Inspired by Testbrand

> Category: Layout & Structure
> Surface: web

Tiles on a light canvas.

## 2. Color

- **Background:** `#F7F8FA`
- **Text:** `#111827`
- **Primary:** `#2563EB`
- **Border:** `#D0D5DD`
"""

OD_TOKENS = """:root {
  --bg: #f7f8fa;
  --surface: #ffffff;
  --fg: #111827;
  --accent: #2563eb;
  --font-display: Inter, system-ui, sans-serif;
  --font-body: Inter, system-ui, sans-serif;
  --text-base: 16px;
  --space-4: 16px;
  --radius-md: 16px;
  --elev-raised: 0 20px 52px rgba(16, 24, 40, 0.11);
}
"""
