"""Small inline SVG icons.

No icon font, no CDN, no download: the shapes are inline SVG so they draw on a machine with no
internet, take the colour of the text around them, and mirror correctly in Arabic.
"""
from __future__ import annotations

_S = ('<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{body}</svg>')

_SHAPES = {
    "upload": '<path d="M12 16V4"/><path d="M7 9l5-5 5 5"/><path d="M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>',
    "clean": '<path d="M12 3l1.6 4.4L18 9l-4.4 1.6L12 15l-1.6-4.4L6 9l4.4-1.6z"/><path d="M18 15l.8 2.2L21 18l-2.2.8L18 21l-.8-2.2L15 18l2.2-.8z"/>',
    "chart": '<path d="M4 20V6"/><path d="M4 20h16"/><rect x="7" y="12" width="3" height="5" rx="1"/><rect x="12" y="8" width="3" height="9" rx="1"/><rect x="17" y="10" width="3" height="7" rx="1"/>',
    "ask": '<path d="M20 15a3 3 0 0 1-3 3H9l-4 3v-4a3 3 0 0 1-1-2.2V7a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3z"/><path d="M8.5 10.5h7"/><path d="M8.5 13.5h4"/>',
    "report": '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4"/><path d="M10 12h6"/><path d="M10 16h4"/>',
    "lock": '<rect x="4.5" y="10" width="15" height="10" rx="2.5"/><path d="M8 10V7.5a4 4 0 0 1 8 0V10"/><path d="M12 14v2.5"/>',
    "eye": '<path d="M2.5 12S6 6.5 12 6.5 21.5 12 21.5 12 18 17.5 12 17.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>',
    "users": '<circle cx="9" cy="8" r="3.2"/><path d="M3.5 19a5.5 5.5 0 0 1 11 0"/><path d="M16 6.2a3 3 0 0 1 0 5.6"/><path d="M17.5 19a5.6 5.6 0 0 0-1.6-3.9"/>',
    "box": '<path d="M12 3l8 4.2v9.6L12 21l-8-4.2V7.2z"/><path d="M4 7.2l8 4.2 8-4.2"/><path d="M12 11.4V21"/>',
    "money": '<rect x="3" y="6" width="18" height="12" rx="2.5"/><circle cx="12" cy="12" r="2.6"/><path d="M6.5 9.5v5"/><path d="M17.5 9.5v5"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><path d="M12 3v2.2M12 18.8V21M3 12h2.2M18.8 12H21M5.6 5.6l1.6 1.6M16.8 16.8l1.6 1.6M18.4 5.6l-1.6 1.6M7.2 16.8l-1.6 1.6"/>',
    "db": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.66 3.13 3 7 3s7-1.34 7-3V6"/><path d="M5 12v6c0 1.66 3.13 3 7 3s7-1.34 7-3v-6"/>',
    "sliders": '<path d="M4 7h9"/><circle cx="16.5" cy="7" r="2.3"/><path d="M20 17h-9"/><circle cx="7.5" cy="17" r="2.3"/>',
    "percent": '<path d="M6 18L18 6"/><circle cx="7.5" cy="7.5" r="2.2"/><circle cx="16.5" cy="16.5" r="2.2"/>',
    "alert": '<path d="M12 4.5l8.5 15H3.5z"/><path d="M12 10v4"/><path d="M12 17h.01"/>',
    "trend": '<path d="M4 17l5.5-5.5 3.5 3.5L20 7"/><path d="M15 7h5v5"/>',
    "calendar": '<rect x="3.5" y="5.5" width="17" height="15" rx="2.5"/><path d="M3.5 10h17"/><path d="M8 3.5v4"/><path d="M16 3.5v4"/>',
    "pulse": '<path d="M3 12.5h4l2.5-6 4 12 2.5-6h5"/>',
    "arrow": '<path d="M5 12h14"/><path d="M13 6l6 6-6 6"/>',
}

# icons that point somewhere must flip when the page reads right to left
_DIRECTIONAL = {"arrow"}


def icon(name: str, cls: str = "bl-ic") -> str:
    body = _SHAPES.get(name, _SHAPES["chart"])
    svg = _S.format(cls=cls, body=body)
    if name in _DIRECTIONAL:
        svg = svg.replace('<svg class="', '<svg data-dir="1" class="', 1)
    return svg


def names() -> list[str]:
    return sorted(_SHAPES)
