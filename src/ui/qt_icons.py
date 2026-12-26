"""Small, dependency-free-to-download vector icon collection for ZapSnap Qt.

Stroke-only icons share one 24px viewBox and follow the current theme palette.
"""
from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# Original simple vector geometry; consistent stroke width and rounded joins.
SHAPES = {
    'dashboard': '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/>',
    'channels': '<path d="M4 5h16M4 10h16M4 15h16M4 20h11"/><circle cx="3" cy="5" r=".6"/>',
    'favorites': '<path d="M12 3l2.8 5.8 6.4.9-4.6 4.5 1.1 6.4-5.7-3-5.7 3 1.1-6.4-4.6-4.5 6.4-.9z"/>',
    'compare': '<rect x="2.5" y="4" width="8" height="16" rx="1.5"/><rect x="13.5" y="4" width="8" height="16" rx="1.5"/><path d="M5 9h3M16 9h3M5 14h3M16 14h3"/>',
    'analysis': '<path d="M3 20V12M8 20V5M13 20V9M18 20V3M2 21h20"/>',
    'classification': '<path d="M3 6h18M3 12h13M3 18h9"/><circle cx="19" cy="17" r="2"/>',
    'satellite': '<path d="M5 19l5-5M7 12a5 5 0 0 0 5 5M4 9a9 9 0 0 0 11 11M13 8l3-3 3 3-3 3zM17 4l3-2 2 3-3 2"/>',
    'device': '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
    'recover': '<path d="M4 11a8 8 0 1 1 3 7M4 4v7h7"/><path d="M12 7v5l4 2"/>',
    'update': '<path d="M20 9a8 8 0 0 0-14-4L3 8M4 15a8 8 0 0 0 14 4l3-3M3 3v5h5M21 21v-5h-5"/>',
    'history': '<path d="M3 12a9 9 0 1 1 3 7M3 5v7h7M12 7v5l4 2"/>',
    'settings': '<circle cx="12" cy="12" r="3"/><path d="M10 2h4l1 3 2 1 3-1 2 4-2 2v2l2 2-2 4-3-1-2 1-1 3h-4l-1-3-2-1-3 1-2-4 2-2v-2L2 9l2-4 3 1 2-1z"/>',
}


def icon(name: str, color: str = '#A8B7CC', size: int = 24) -> QIcon:
    shape = SHAPES.get(name, SHAPES['dashboard'])
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
           f'viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
           f'{shape}</svg>')
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(QByteArray(svg.encode('utf-8')))
    if renderer.isValid():
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
    return QIcon(pixmap)
