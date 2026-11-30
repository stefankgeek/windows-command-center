"""Génère icons/app.ico (16 à 256 px) et icons/app.png à partir d'un dessin vectoriel Qt.

Usage : python tools/make_icon.py
Le fichier .ico contient des images PNG (format accepté par Windows depuis Vista).
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen

ROOT = Path(__file__).resolve().parent.parent
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def draw(size: int) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 256.0
    # Fond : carré arrondi anthracite avec léger dégradé
    rect = QRectF(8 * s, 8 * s, 240 * s, 240 * s)
    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0, QColor("#33363c"))
    grad.setColorAt(1, QColor("#1e1f22"))
    p.setBrush(grad)
    p.setPen(QPen(QColor("#5b9bd5"), max(1.0, 8 * s)))
    p.drawRoundedRect(rect, 44 * s, 44 * s)
    # Barre de titre de la console
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#5b9bd5"))
    # Barre = haut du carré arrondi, découpée à 60 px (intersection, pas d'union de formes)
    outer = QPainterPath()
    outer.addRoundedRect(rect, 44 * s, 44 * s)
    top = QPainterPath()
    top.addRect(QRectF(0, 0, size, 60 * s))
    p.drawPath(outer.intersected(top))
    if size >= 32:
        p.setBrush(QColor("#1e1f22"))
        for i in range(3):
            p.drawEllipse(QPointF(196 * s - i * 30 * s, 34 * s), 9 * s, 9 * s)
    # Invite « > _ » (traits seuls, sans remplissage)
    p.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(QColor("#e3e5e8"), max(1.6, 22 * s), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    chevron = QPainterPath(QPointF(62 * s, 104 * s))
    chevron.lineTo(QPointF(118 * s, 152 * s))
    chevron.lineTo(QPointF(62 * s, 200 * s))
    p.drawPath(chevron)
    p.setPen(QPen(QColor("#5b9bd5"), max(1.6, 22 * s), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(140 * s, 200 * s), QPointF(196 * s, 200 * s))
    p.end()
    return img


def png_bytes(img: QImage) -> bytes:
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(data)


def write_ico(path: Path, images: list[tuple[int, bytes]]) -> None:
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, data in images:
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset + len(blobs))
        blobs += data
    path.write_bytes(header + entries + blobs)


def main() -> int:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)  # noqa: F841
    out = ROOT / "icons"
    out.mkdir(exist_ok=True)
    images = [(size, png_bytes(draw(size))) for size in SIZES]
    write_ico(out / "app.ico", images)
    draw(256).save(str(out / "app.png"))
    print(f"Icône créée : {out / 'app.ico'} ({len(SIZES)} tailles)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
