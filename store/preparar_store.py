"""Genera todos los recursos visuales, capturas promocionales HD (1920x1080)
y estructura MSIX necesarios para publicar ClearShot en la Microsoft Store."""
import io
import json
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import clearshot as cs  # noqa: E402
from clearshot import (ACCENT, QApplication, QColor, QFont, QFontMetrics,  # noqa: E402
                       QGuiApplication, QImage, QLabel, QLinearGradient,
                       QPainter, QPainterPath, QPen, QPixmap, QPoint, QPointF,
                       QPushButton, QRect, QRectF, Qt,
                       draw_icon, tool_icon)
try:
    from PySide6.QtGui import QRadialGradient
except ImportError:
    from PyQt6.QtGui import QRadialGradient

STORE_DIR = ROOT / "store"
ASSETS_DIR = STORE_DIR / "assets"
SHOTS_DIR = STORE_DIR / "screenshots"
MSIX_STAGE = STORE_DIR / "msix_layout"


def make_logo_tile(w: int, h: int, icon_size: int) -> QImage:
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    pm = draw_icon(icon_size)
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing |
                     QPainter.RenderHint.SmoothPixmapTransform)
    p.drawPixmap((w - icon_size) // 2, (h - icon_size) // 2, pm)
    p.end()
    return img


def generate_store_icons():
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    # Iconos requeridos dentro del paquete MSIX
    make_logo_tile(50, 50, 46).save(str(ASSETS_DIR / "StoreLogo.png"), "PNG")
    make_logo_tile(44, 44, 40).save(str(ASSETS_DIR / "Square44x44Logo.png"), "PNG")
    make_logo_tile(150, 150, 116).save(str(ASSETS_DIR / "Square150x150Logo.png"), "PNG")
    make_logo_tile(310, 150, 116).save(str(ASSETS_DIR / "Wide310x150Logo.png"), "PNG")
    # Logos para subir en la ficha de Partner Center (Store Listing)
    make_logo_tile(300, 300, 280).save(str(ASSETS_DIR / "StoreListing_300x300.png"), "PNG")


# ============================================================ helpers editoriales
BG_DARK = "#0b0e17"
GOLD = "#fde047"
MINT = "#34d399"
SLATE_LIGHT = "#f8fafc"
SLATE_MUTED = "#94a3b8"


def _grab_widget(w, size: tuple[int, int] | None = None) -> QPixmap:
    """Renderiza un widget REAL de FizzShot fuera de pantalla con layout y estilos aplicados."""
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    if size is not None:
        w.resize(size[0], size[1])
    w.ensurePolished()
    if w.layout() is not None:
        w.layout().activate()
    w.show()
    QApplication.processEvents()
    pm = w.grab()
    w.hide()
    return pm


def _draw_editorial_bg(p: QPainter, w: int, h: int, glow_hex: str = "#7C4DFF"):
    """Fondo oscuro editorial actual de FizzShot (estilo cover_10 / carousel_01)."""
    p.fillRect(0, 0, w, h, QColor(BG_DARK))

    # Franjas verticales muy sutiles (textura editorial limpia, sin estilo neón IA)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 4))
    for x in range(0, w, 44):
        p.drawRect(x, 0, 1, h)

    # Foco radial tenue detrás del contenido
    glow = QColor(glow_hex)
    glow.setAlpha(34)
    fade = QColor(glow_hex)
    fade.setAlpha(0)
    rg = QRadialGradient(QPointF(w * 0.5, h * 0.56), w * 0.48)
    rg.setColorAt(0.0, glow)
    rg.setColorAt(1.0, fade)
    p.fillRect(0, 0, w, h, rg)


def _draw_editorial_header(
    p: QPainter,
    w: int,
    pill_text: str,
    pill_accent: str,
    title_left: str,
    title_accent: str,
    subtitle: str,
):
    """Cabecera editorial centrada con márgenes seguros (>= 140 px por lado)."""
    safe_w = w - 280

    # Píldora compacta superior
    fp = QFont("Segoe UI")
    fp.setPixelSize(13)
    fp.setBold(True)
    fp.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.9)
    p.setFont(fp)
    fmp = QFontMetrics(fp)
    pw = fmp.horizontalAdvance(pill_text) + 34
    ph = 30
    pr = QRectF((w - pw) / 2, 28, pw, ph)
    p.setBrush(QColor("#141b2d"))
    acc = QColor(pill_accent)
    acc_border = QColor(acc)
    acc_border.setAlpha(150)
    p.setPen(QPen(acc_border, 1.3))
    p.drawRoundedRect(pr, ph / 2, ph / 2)
    p.setPen(acc)
    p.drawText(pr, Qt.AlignmentFlag.AlignCenter, pill_text)

    # Titular bicolor centrado (blanco + acento dorado/menta), ajustado al ancho seguro
    size = 44
    while size >= 28:
        ft = QFont("Segoe UI")
        ft.setPixelSize(size)
        ft.setBold(True)
        fmt = QFontMetrics(ft)
        lw = fmt.horizontalAdvance(title_left)
        rw = fmt.horizontalAdvance(title_accent)
        if lw + rw <= safe_w:
            break
        size -= 2

    p.setFont(ft)
    total_w = lw + rw
    tx = (w - total_w) / 2
    ty = 72
    th = fmt.height() + 6
    p.setPen(QColor(SLATE_LIGHT))
    p.drawText(QRectF(tx, ty, lw + 4, th), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title_left)
    p.setPen(QColor(pill_accent))
    p.drawText(QRectF(tx + lw, ty, rw + 4, th), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title_accent)

    # Subtítulo limpio
    fs = QFont("Segoe UI")
    fs.setPixelSize(18)
    p.setFont(fs)
    p.setPen(QColor(SLATE_MUTED))
    p.drawText(QRectF(140, 134, safe_w, 34), Qt.AlignmentFlag.AlignCenter, subtitle)


def _draw_shadow(p: QPainter, rect: QRectF, rad: float, layers: int = 8, max_alpha: int = 44):
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(layers, 0, -1):
        spread = i * 2.8
        dy = i * 1.8
        alpha = int(max_alpha * (layers + 1 - i) / (layers * 2.2))
        p.setBrush(QColor(0, 0, 0, alpha))
        p.drawRoundedRect(rect.adjusted(-spread, -spread * 0.4 + dy, spread, spread + dy), rad + spread * 0.4, rad + spread * 0.4)


def _draw_viewport_frame(p: QPainter, rect: QRectF, content: QPixmap, rad: float = 14.0):
    """Dibuja un contenedor elegante para incrustar un widget/escritorio real."""
    _draw_shadow(p, rect, rad)

    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(rect, rad, rad)
    p.setClipPath(clip)
    p.drawPixmap(rect, content, QRectF(content.rect()))
    p.restore()

    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#263044"), 1.5))
    p.drawRoundedRect(rect, rad, rad)


def _draw_mini_desktop_bg(p: QPainter, w: int, h: int, tint: str = "slate"):
    """Escritorio minimalista y creíble (sin exageraciones) para servir de fondo real."""
    g = QLinearGradient(0, 0, w, h)
    if tint == "slate":
        g.setColorAt(0.0, QColor("#182030"))
        g.setColorAt(0.55, QColor("#1f293c"))
        g.setColorAt(1.0, QColor("#151c2c"))
    else:
        g.setColorAt(0.0, QColor("#111726"))
        g.setColorAt(1.0, QColor("#1b2236"))
    p.fillRect(0, 0, w, h, g)

    # Barra de tareas minimalista de Windows 11
    tb_h = 42
    p.setBrush(QColor(15, 19, 28, 228))
    p.setPen(QPen(QColor(255, 255, 255, 20), 1))
    p.drawRect(QRectF(0, h - tb_h, w, tb_h))
    sx = w / 2 - 96
    p.setPen(Qt.PenStyle.NoPen)
    for r in (0, 1):
        for c in (0, 1):
            p.setBrush(QColor("#38bdf8"))
            p.drawRect(QRectF(sx + c * 9, h - 29 + r * 9, 7, 7))
    p.setBrush(QColor("#334155"))
    p.drawRoundedRect(QRectF(sx + 34, h - 30, 88, 18), 9, 9)
    p.drawPixmap(int(sx + 138), int(h - 33), draw_icon(24))
    p.setBrush(QColor(ACCENT))
    p.drawRoundedRect(QRectF(sx + 145, h - 6, 10, 2.5), 1, 1)
    p.setBrush(QColor("#22c55e"))
    p.drawEllipse(QPointF(sx + 184, h - 21), 10, 10)


def _draw_browser_shell(p: QPainter, rect: QRectF, url: str, tab_title: str, dark: bool = False):
    bg_body = QColor("#151922") if dark else QColor("#f8fafc")
    bg_top = QColor("#1d2330") if dark else QColor("#e2e8f0")
    bg_bar = QColor("#222938") if dark else QColor("#ffffff")
    txt_col = QColor("#e2e8f0") if dark else QColor("#0f172a")
    sub_col = QColor("#94a3b8") if dark else QColor("#64748b")
    border_col = QColor("#2d364a") if dark else QColor("#cbd5e1")

    _draw_shadow(p, rect, 12, layers=5, max_alpha=34)

    p.setBrush(bg_body)
    p.setPen(QPen(border_col, 1.2))
    p.drawRoundedRect(rect, 12, 12)

    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(rect, 12, 12)
    p.setClipPath(clip)

    # Tabs
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(bg_top)
    p.drawRect(QRectF(rect.x(), rect.y(), rect.width(), 38))
    tab = QRectF(rect.x() + 12, rect.y() + 6, 250, 32)
    p.setBrush(bg_bar)
    p.drawRoundedRect(tab, 7, 7)
    p.drawRect(QRectF(tab.x(), tab.y() + 18, tab.width(), 14))
    p.setBrush(QColor(ACCENT))
    p.drawEllipse(QPointF(tab.x() + 18, tab.y() + 16), 5, 5)
    ft = QFont("Segoe UI")
    ft.setPixelSize(12)
    ft.setBold(True)
    p.setFont(ft)
    p.setPen(txt_col)
    p.drawText(QRectF(tab.x() + 30, tab.y(), tab.width() - 38, 30), Qt.AlignmentFlag.AlignVCenter, tab_title)

    # Address bar
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(bg_bar)
    p.drawRect(QRectF(rect.x(), rect.y() + 38, rect.width(), 40))
    p.setPen(QPen(border_col, 1))
    p.drawLine(QPointF(rect.x(), rect.y() + 78), QPointF(rect.right(), rect.y() + 78))

    pill = QRectF(rect.x() + 20, rect.y() + 45, rect.width() - 40, 26)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#141923") if dark else QColor("#f1f5f9"))
    p.drawRoundedRect(pill, 13, 13)
    fu = QFont("Segoe UI")
    fu.setPixelSize(12)
    p.setFont(fu)
    p.setPen(sub_col)
    p.drawText(pill.adjusted(14, 0, -14, 0), Qt.AlignmentFlag.AlignVCenter, url)
    p.restore()


# ============================================================ escenas reales
def _build_invoice_scene(w: int, h: int, is_en: bool) -> tuple[QPixmap, dict]:
    """Escena de escritorio con factura/reserva limpia para demostrar el Overlay real."""
    pm = QPixmap(w, h)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    _draw_mini_desktop_bg(p, w, h)

    win = QRectF(120, 62, w - 240, h - 134)
    _draw_browser_shell(
        p, win,
        "aerostay.app/bookings/AERO-8492-XZ",
        "Booking Confirmed" if is_en else "Reserva Confirmada",
        dark=False,
    )

    body_y = win.y() + 78
    # Header bar inside page
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ffffff"))
    p.drawRect(QRectF(win.x() + 1, body_y, win.width() - 2, 66))
    p.setPen(QPen(QColor("#e2e8f0"), 1))
    p.drawLine(QPointF(win.x(), body_y + 66), QPointF(win.right(), body_y + 66))

    fh = QFont("Segoe UI")
    fh.setPixelSize(22)
    fh.setBold(True)
    p.setFont(fh)
    p.setPen(QColor("#0f172a"))
    p.drawText(QRectF(win.x() + 44, body_y, 700, 66), Qt.AlignmentFlag.AlignVCenter,
               "AeroStay · Booking Confirmed" if is_en else "AeroStay · Reserva Confirmada")

    badge = QRectF(win.right() - 210, body_y + 18, 168, 30)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#dcfce7"))
    p.drawRoundedRect(badge, 15, 15)
    fb = QFont("Segoe UI")
    fb.setPixelSize(12)
    fb.setBold(True)
    p.setFont(fb)
    p.setPen(QColor("#15803d"))
    p.drawText(badge, Qt.AlignmentFlag.AlignCenter, "✓ Paid" if is_en else "✓ Pagado")

    # Left card: details (with sensitive email & card to pixelate with REAL mosaic tool!)
    lx, ly = win.x() + 44, body_y + 98
    fsec = QFont("Segoe UI")
    fsec.setPixelSize(19)
    fsec.setBold(True)
    p.setFont(fsec)
    p.setPen(QColor("#0f172a"))
    p.drawText(QPointF(lx, ly + 22), "Hotel Boutique Central · 3 nights" if is_en else "Hotel Boutique Central · 3 noches")

    rows = [
        ("Booking ID" if is_en else "Código de reserva", "AERO-8492-XZ"),
        ("Check-in / out" if is_en else "Entrada / Salida", "Oct 16 – Oct 19" if is_en else "16 Oct – 19 Oct"),
        ("Guest" if is_en else "Titular", "Sofía Martínez"),
        ("Private email" if is_en else "Correo privado", "sofia.martinez@correo-privado.cl"),
        ("Card charged" if is_en else "Tarjeta cobrada", "4532  8910  4421  7784"),
    ]
    fl = QFont("Segoe UI")
    fl.setPixelSize(15)
    fv = QFont("Segoe UI")
    fv.setPixelSize(15)
    fv.setBold(True)
    ry = ly + 72
    sensitive_rects = []
    for idx, (lbl, val) in enumerate(rows):
        p.setFont(fl)
        p.setPen(QColor("#64748b"))
        p.drawText(QPointF(lx, ry), lbl)
        p.setFont(fv)
        p.setPen(QColor("#0f172a"))
        p.drawText(QPointF(lx + 210, ry), val)
        if idx in (3, 4):
            sensitive_rects.append(QRectF(lx + 204, ry - 20, 300, 28))
        p.setPen(QPen(QColor("#f1f5f9"), 1))
        p.drawLine(QPointF(lx, ry + 18), QPointF(lx + 650, ry + 18))
        ry += 56

    # Right summary card
    card = QRectF(win.right() - 410, body_y + 98, 366, 316)
    p.setPen(QPen(QColor("#e2e8f0"), 1.2))
    p.setBrush(QColor("#ffffff"))
    p.drawRoundedRect(card, 12, 12)
    p.setFont(fsec)
    p.setPen(QColor("#0f172a"))
    p.drawText(QPointF(card.x() + 26, card.y() + 42), "Payment Summary" if is_en else "Resumen de Pago")
    items = [
        ("3 nights × $115" if is_en else "3 noches × $115", "$345.00", "#334155"),
        ("Taxes & fees" if is_en else "Impuestos y tasas", "$34.00", "#334155"),
        ("Weekend discount" if is_en else "Descuento", "-$30.00", "#16a34a"),
    ]
    sy = card.y() + 94
    for lbl, val, col in items:
        p.setFont(fl)
        p.setPen(QColor("#64748b"))
        p.drawText(QPointF(card.x() + 26, sy), lbl)
        p.setFont(fv)
        p.setPen(QColor(col))
        p.drawText(QRectF(card.x() + 200, sy - 18, 140, 24), Qt.AlignmentFlag.AlignRight, val)
        sy += 48

    p.setPen(QPen(QColor("#e2e8f0"), 1.2))
    p.drawLine(QPointF(card.x() + 26, card.y() + 228), QPointF(card.right() - 26, card.y() + 228))
    ftot = QFont("Segoe UI")
    ftot.setPixelSize(22)
    ftot.setBold(True)
    p.setFont(ftot)
    p.setPen(QColor("#0f172a"))
    p.drawText(QPointF(card.x() + 26, card.y() + 276), "Total")
    p.setPen(QColor(ACCENT))
    p.drawText(QRectF(card.x() + 160, card.y() + 250, 180, 34), Qt.AlignmentFlag.AlignRight, "$349.00")

    p.end()
    meta = {
        "sel": QRect(int(win.x() + 18), int(body_y + 84), int(win.width() - 36), 398),
        "sensitive": sensitive_rects,
        "total_rect": QRectF(card.x() + 18, card.y() + 240, card.width() - 36, 54),
        "step1_pos": QPointF(lx + 188, ly + 66),
        "step2_pos": QPointF(card.x() + 8, card.y() + 236),
        "arrow_from": QPointF(card.x() - 78, card.y() + 152),
        "arrow_to": QPointF(card.x() + 4, card.y() + 230),
    }
    return pm, meta


def _build_ocr_source_scene(w: int, h: int, is_en: bool) -> tuple[QPixmap, QRect, str]:
    """Ventana de video/código con texto no seleccionable para mostrar OCR real."""
    pm = QPixmap(w, h)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    _draw_mini_desktop_bg(p, w, h, tint="dark")

    win = QRectF(42, 66, w - 84, h - 146)
    _draw_browser_shell(
        p, win,
        "video.local/tutorial-setup-2026",
        "Paused Video" if is_en else "Video en pausa",
        dark=True,
    )

    body = QRectF(win.x() + 28, win.y() + 104, win.width() - 56, 360)
    p.setPen(QPen(QColor("#2c364d"), 1.2))
    p.setBrush(QColor("#0d121d"))
    p.drawRoundedRect(body, 10, 10)

    # Video tag pill
    tag = QRectF(body.x() + 24, body.y() + 24, 240 if is_en else 270, 26)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#1e293b"))
    p.drawRoundedRect(tag, 6, 6)
    ftg = QFont("Segoe UI")
    ftg.setPixelSize(11)
    ftg.setBold(True)
    p.setFont(ftg)
    p.setPen(QColor(MINT))
    p.drawText(tag, Qt.AlignmentFlag.AlignCenter,
               "▶ PAUSED VIDEO FRAME" if is_en else "▶ FOTOGRAMA DE VIDEO")

    if is_en:
        ocr_lines = [
            "OFFICE WI-FI & PROMO CODE",
            "Network: Studio_5G_Pro",
            "Password: Fizz#2026-Fast!",
            "Coupon 25%: SAVE25-TODAY",
        ]
    else:
        ocr_lines = [
            "WI-FI OFICINA Y CÓDIGO PROMO",
            "Red Wi-Fi: Studio_5G_Pro",
            "Clave: Fizz#2026-Rapido!",
            "Cupón 25%: AHORRA25-HOY",
        ]

    fcode = QFont("Consolas")
    fcode.setPixelSize(23)
    fcode.setBold(True)
    p.setFont(fcode)
    ty = body.y() + 106
    for idx, ln in enumerate(ocr_lines):
        p.setPen(QColor(GOLD if idx == 0 else SLATE_LIGHT))
        p.drawText(QPointF(body.x() + 36, ty), ln)
        ty += 56

    # Fake video progress bar at bottom of video frame
    bar_y = body.bottom() - 22
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#334155"))
    p.drawRoundedRect(QRectF(body.x() + 24, bar_y, body.width() - 48, 5), 2.5, 2.5)
    p.setBrush(QColor("#ef4444"))
    p.drawRoundedRect(QRectF(body.x() + 24, bar_y, (body.width() - 48) * 0.42, 5), 2.5, 2.5)

    sel = QRect(int(body.x() + 18), int(body.y() + 72), int(body.width() - 36), 232)
    p.end()
    return pm, sel, "\n".join(ocr_lines)


def _localize_ocr_dialog(dlg: cs.OcrResultDialog, text: str, is_en: bool):
    if not is_en:
        return
    dlg.setWindowTitle("FizzShot — Extracted Text (OCR)")
    for lbl in dlg.findChildren(QLabel):
        t = lbl.text()
        if t == "Texto extraído (OCR)":
            lbl.setText("Extracted text (OCR)")
        elif "Copiado al portapapeles" in t:
            lbl.setText("✓ Copied to clipboard")
    lines = len(text.splitlines()) if text else 0
    dlg.meta_lbl.setText(f"{lines} lines · {len(text)} chars  ·  Editable")
    dlg.copy_btn.setText("Copy text")
    for btn in dlg.findChildren(QPushButton):
        if btn.text() == "Cerrar (Esc)":
            btn.setText("Close (Esc)")


def _make_qr_pixmap(payload: str, size: int = 230) -> QPixmap:
    """Genera un código QR real y nítido con OpenCV."""
    try:
        import cv2
        import numpy as np
        enc = cv2.QRCodeEncoder.create()
        mat = enc.encode(payload)
        up = cv2.resize(mat, (size, size), interpolation=cv2.INTER_NEAREST)
        up = np.ascontiguousarray(up)
        qim = QImage(up.data, up.shape[1], up.shape[0], up.strides[0], QImage.Format.Format_Grayscale8).copy()
        return QPixmap.fromImage(qim)
    except Exception:
        # Respaldo determinístico si cv2 no está presente
        pm = QPixmap(size, size)
        pm.fill(QColor("white"))
        p = QPainter(pm)
        p.fillRect(16, 16, 56, 56, QColor("black"))
        p.fillRect(24, 24, 40, 40, QColor("white"))
        p.fillRect(32, 32, 24, 24, QColor("black"))
        p.fillRect(size - 72, 16, 56, 56, QColor("black"))
        p.fillRect(size - 64, 24, 40, 40, QColor("white"))
        p.fillRect(size - 56, 32, 24, 24, QColor("black"))
        p.fillRect(16, size - 72, 56, 56, QColor("black"))
        p.fillRect(24, size - 64, 40, 40, QColor("white"))
        p.fillRect(32, size - 56, 24, 24, QColor("black"))
        p.end()
        return pm


def _build_pin_snip_image(title: str, lines: list[str], accent: str, dark: bool = True) -> QImage:
    w, h = 440, 210
    im = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    im.fill(QColor("#141a26" if dark else "#ffffff"))
    p = QPainter(im)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(accent))
    p.drawRect(0, 0, 5, h)
    ft = QFont("Segoe UI")
    ft.setPixelSize(16)
    ft.setBold(True)
    p.setFont(ft)
    p.setPen(QColor(accent))
    p.drawText(QPointF(24, 38), title)
    fl = QFont("Segoe UI")
    fl.setPixelSize(15)
    p.setFont(fl)
    p.setPen(QColor("#e2e8f0" if dark else "#1e293b"))
    y = 78
    for ln in lines:
        p.drawText(QPointF(24, y), ln)
        y += 34
    p.end()
    return im


def _generate_localized_screenshots(out_dir: Path, lang: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    is_en = lang == "en"
    W, H = 1920, 1080
    screen = QGuiApplication.primaryScreen()

    # -------------------------------------------------- 1. Captura + Anotaciones REALES
    s1 = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(s1)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    _draw_editorial_bg(p, W, H, glow_hex=ACCENT)
    _draw_editorial_header(
        p, W,
        "PRINT SCREEN  ·  100% LOSSLESS PNG" if is_en else "IMPR PANT  ·  100% PNG SIN PÉRDIDA",
        GOLD,
        "Capture, annotate & " if is_en else "Captura, anota y ",
        "pixelate instantly" if is_en else "pixela al instante",
        "Real FizzShot UI: arrows, numbered steps, true mosaic redaction & zero-recompression clipboard copy" if is_en else
        "Interfaz real de FizzShot: flechas, pasos numerados, mosaico destructivo y copia directa sin recomprimir",
    )

    vw, vh = 1640, 810
    bg1, meta1 = _build_invoice_scene(vw, vh, is_en)
    ov1 = cs.Overlay(bg1, screen)
    ov1.setGeometry(0, 0, vw, vh)
    ov1.border_color = ACCENT
    ov1._refresh_border_btn()
    ov1.pen_color = "#ff3b30"
    ov1.pen_w = 4
    ov1._sync_swatches()
    ov1.dot.set(ov1.pen_color, ov1.pen_w)
    ov1.sel = meta1["sel"]
    ov1.tool = "arrow"
    ov1.tool_btns["arrow"].setChecked(True)
    for sr in meta1["sensitive"]:
        ov1.annots.append({"tool": "mosaic", "p1": sr.topLeft(), "p2": sr.bottomRight()})
    ov1.annots.append({"tool": "rect", "color": "#ff3b30", "width": 3,
                       "p1": meta1["total_rect"].topLeft(), "p2": meta1["total_rect"].bottomRight()})
    ov1.annots.append({"tool": "arrow", "color": "#ffcc00", "width": 3,
                       "p1": meta1["arrow_from"], "p2": meta1["arrow_to"]})
    ov1.annots.append({"tool": "step", "color": ACCENT, "width": 3, "pos": meta1["step1_pos"], "n": 1})
    ov1.annots.append({"tool": "step", "color": "#00c2e0", "width": 3, "pos": meta1["step2_pos"], "n": 2})
    ov1._annots_changed()
    ov1._init_top_bar_geom()
    ov1._place_top_bar()
    ov1._place_bar()
    pm_ov1 = _grab_widget(ov1, (vw, vh))
    ov1.deleteLater()

    _draw_viewport_frame(p, QRectF(140, 196, vw, vh), pm_ov1)
    p.end()
    s1.save(str(out_dir / ("01_capture_and_annotate.png" if is_en else "01_captura_y_anotaciones.png")), "PNG")

    # -------------------------------------------------- 2. OCR IA Offline REAL (Overlay + OcrResultDialog)
    s2 = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(s2)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    _draw_editorial_bg(p, W, H, glow_hex=MINT)
    _draw_editorial_header(
        p, W,
        "KEY O  ·  OFFLINE AI OCR" if is_en else "TECLA O  ·  OCR IA OFFLINE",
        MINT,
        "Copy text from videos, images & " if is_en else "Copia texto de videos, fotos y ",
        "PDFs offline" if is_en else "PDFs sin internet",
        "Select any unselectable region and press O: extract, edit and copy locally in milliseconds" if is_en else
        "Selecciona cualquier texto no seleccionable y pulsa O: extrae, edita y copia en milisegundos",
    )

    lw2, lh2 = 940, 810
    bg2, sel2, ocr_text = _build_ocr_source_scene(lw2, lh2, is_en)
    ov2 = cs.Overlay(bg2, screen)
    ov2.setGeometry(0, 0, lw2, lh2)
    ov2.border_color = MINT
    ov2._refresh_border_btn()
    ov2.sel = sel2
    ov2.tool = "select"
    ov2.tool_btns["select"].setChecked(True)
    ov2._annots_changed()
    ov2._init_top_bar_geom()
    ov2._place_top_bar()
    ov2._place_bar()
    pm_ov2 = _grab_widget(ov2, (lw2, lh2))
    ov2.deleteLater()
    _draw_viewport_frame(p, QRectF(140, 196, lw2, lh2), pm_ov2)

    # Columna derecha: OcrResultDialog REAL
    dlg = cs.OcrResultDialog(ocr_text)
    _localize_ocr_dialog(dlg, ocr_text, is_en)
    pm_dlg = _grab_widget(dlg, (640, 420))
    dlg.deleteLater()

    dx, dy = 1120, 196 + (810 - pm_dlg.height()) // 2
    dlg_rect = QRectF(dx, dy, pm_dlg.width(), pm_dlg.height())
    _draw_viewport_frame(p, dlg_rect, pm_dlg, rad=12.0)

    # Nota sobria bajo el diálogo
    fn = QFont("Segoe UI")
    fn.setPixelSize(14)
    p.setFont(fn)
    p.setPen(QColor(SLATE_MUTED))
    p.drawText(
        QRectF(dx, dlg_rect.bottom() + 26, pm_dlg.width(), 44),
        Qt.AlignmentFlag.AlignCenter,
        "100% local ONNX engine (RapidOCR) · Zero cloud uploads" if is_en else
        "Motor ONNX 100% local (RapidOCR) · Sin subir nada a la nube",
    )
    p.end()
    s2.save(str(out_dir / ("02_offline_ai_ocr.png" if is_en else "02_ocr_ia_offline.png")), "PNG")

    # -------------------------------------------------- 3. Pin en Pantalla REAL (PinnedWindow)
    s3 = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(s3)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    _draw_editorial_bg(p, W, H, glow_hex=ACCENT)
    _draw_editorial_header(
        p, W,
        "KEY F  ·  PIN TO SCREEN" if is_en else "TECLA F  ·  FIJAR EN PANTALLA",
        GOLD,
        "Pin floating snips " if is_en else "Fija recortes flotantes ",
        "always on top" if is_en else "encima de todo",
        "Resize from corners like Canva, Ctrl+Scroll for opacity, B to cycle border color, X/Esc to dismiss" if is_en else
        "Redimensiona desde las esquinas estilo Canva, Ctrl+Rueda opacidad, B color de marco y X/Esc para quitar",
    )

    vw3, vh3 = 1640, 810
    bg3 = QPixmap(vw3, vh3)
    bp = QPainter(bg3)
    bp.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    _draw_mini_desktop_bg(bp, vw3, vh3)

    # Ventana de transferencia bancaria a la izquierda
    form_win = QRectF(110, 82, 870, 620)
    _draw_browser_shell(
        bp, form_win,
        "onlinebank.example/transfers/new",
        "New Transfer" if is_en else "Nueva Transferencia",
        dark=False,
    )
    ftitle = QFont("Segoe UI")
    ftitle.setPixelSize(24)
    ftitle.setBold(True)
    bp.setFont(ftitle)
    bp.setPen(QColor("#0f172a"))
    bp.drawText(QPointF(form_win.x() + 48, form_win.y() + 138),
                "Wire Transfer" if is_en else "Realizar Transferencia")
    fields = [
        ("Recipient" if is_en else "Destinatario", "Carlos Méndez"),
        ("Account number" if is_en else "Número de cuenta", "4029-8812-0041"),
        ("Amount" if is_en else "Monto", "$185,000"),
        ("Reference" if is_en else "Asunto / Referencia", "Invoice #204 — Web Design" if is_en else "Factura #204 — Diseño Web"),
    ]
    ff = QFont("Segoe UI")
    ff.setPixelSize(13)
    fv = QFont("Segoe UI")
    fv.setPixelSize(15)
    fv.setBold(True)
    fy = form_win.y() + 178
    for idx, (lbl, val) in enumerate(fields):
        bp.setFont(ff)
        bp.setPen(QColor("#64748b"))
        bp.drawText(QPointF(form_win.x() + 48, fy), lbl)
        inp = QRectF(form_win.x() + 48, fy + 10, 560, 42)
        bp.setBrush(QColor("#ffffff"))
        bp.setPen(QPen(QColor(ACCENT) if idx == 1 else QColor("#cbd5e1"), 2.0 if idx == 1 else 1.2))
        bp.drawRoundedRect(inp, 8, 8)
        bp.setFont(fv)
        bp.setPen(QColor("#0f172a"))
        bp.drawText(inp.adjusted(14, 0, -14, 0), Qt.AlignmentFlag.AlignVCenter, val)
        fy += 88

    cta = QRectF(form_win.x() + 48, fy + 16, 230, 44)
    bp.setPen(Qt.PenStyle.NoPen)
    bp.setBrush(QColor("#2563eb"))
    bp.drawRoundedRect(cta, 8, 8)
    bp.setFont(fv)
    bp.setPen(QColor("white"))
    bp.drawText(cta, Qt.AlignmentFlag.AlignCenter, "Confirm transfer" if is_en else "Confirmar transferencia")
    bp.end()

    # Componer 2 PinnedWindow REALES flotando encima
    vp3 = QImage(vw3, vh3, QImage.Format.Format_ARGB32_Premultiplied)
    vp = QPainter(vp3)
    vp.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    vp.drawPixmap(0, 0, bg3)

    snip1 = _build_pin_snip_image(
        "Carlos Méndez · WhatsApp" if is_en else "Carlos Méndez · WhatsApp",
        [
            "Bank: Banco Central" if is_en else "Banco: Banco Central",
            "Account: 4029-8812-0041" if is_en else "Cuenta: 4029-8812-0041",
            "Amount: $185,000" if is_en else "Monto: $185,000",
            "Ref: Invoice #204" if is_en else "Asunto: Factura #204",
        ],
        MINT,
        dark=True,
    )
    pin1 = cs.PinnedWindow(snip1, QPoint(0, 0), 1.0, ACCENT)
    pin1._hover = True
    pin1._refresh_dots_rect()
    pm_pin1 = _grab_widget(pin1)
    pin1.deleteLater()

    snip2 = _build_pin_snip_image(
        "Design Tokens" if is_en else "Colores del Proyecto",
        [
            "Primary:  #7C4DFF",
            "Success:  #34D399",
            "Highlight: #FDE047",
            "Surface:  #0B0E17",
        ],
        GOLD,
        dark=True,
    )
    pin2 = cs.PinnedWindow(snip2, QPoint(0, 0), 1.0, MINT)
    pin2._hover = False
    pin2._refresh_dots_rect()
    pm_pin2 = _grab_widget(pin2)
    pin2.deleteLater()

    # Sombra suave detrás de cada recorte flotante
    _draw_shadow(vp, QRectF(1010 + 28, 128 + 28, 440, 210), 4, layers=8, max_alpha=52)
    vp.drawPixmap(1010, 128, pm_pin1)
    _draw_shadow(vp, QRectF(1062 + 28, 420 + 28, 440, 210), 4, layers=8, max_alpha=52)
    vp.drawPixmap(1062, 420, pm_pin2)
    vp.end()

    _draw_viewport_frame(p, QRectF(140, 196, vw3, vh3), QPixmap.fromImage(vp3))
    p.end()
    s3.save(str(out_dir / ("03_pin_to_screen.png" if is_en else "03_pin_en_pantalla.png")), "PNG")

    # -------------------------------------------------- 4. Lector QR REAL + Rendimiento (~26 MB RAM)
    s4 = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(s4)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    _draw_editorial_bg(p, W, H, glow_hex=MINT)
    _draw_editorial_header(
        p, W,
        "KEY Q  ·  QR READER + LIGHTWEIGHT" if is_en else "TECLA Q  ·  QR + ULTRA LIVIANO",
        MINT,
        "Scan QR codes on PC using " if is_en else "Lee códigos QR en tu PC con ",
        "~26 MB RAM" if is_en else "~26 MB de RAM",
        "No phone needed, 0% idle CPU, 1-click Print Screen claim & 100% private offline app" if is_en else
        "Sin sacar el celular, 0% CPU en reposo, atajo Impr Pant en 1 clic y 100% privado sin cuentas",
    )

    # Columna izquierda: Overlay REAL seleccionando un QR REAL
    lw4, lh4 = 980, 810
    bg4 = QPixmap(lw4, lh4)
    qbp = QPainter(bg4)
    qbp.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    _draw_mini_desktop_bg(qbp, lw4, lh4, tint="dark")
    qwin = QRectF(56, 68, lw4 - 112, lh4 - 148)
    _draw_browser_shell(
        qbp, qwin,
        "apps.microsoft.com/detail/9NV662LBCG8V",
        "FizzShot QR Code" if is_en else "Código QR",
        dark=True,
    )
    qcard = QRectF(qwin.center().x() - 185, qwin.y() + 126, 370, 355)
    qbp.setBrush(QColor("#ffffff"))
    qbp.setPen(Qt.PenStyle.NoPen)
    qbp.drawRoundedRect(qcard, 16, 16)
    qr_pm = _make_qr_pixmap("https://apps.microsoft.com/detail/9NV662LBCG8V", 252)
    qbp.drawPixmap(int(qcard.center().x() - 126), int(qcard.y() + 34), qr_pm)
    fq = QFont("Segoe UI")
    fq.setPixelSize(14)
    fq.setBold(True)
    qbp.setFont(fq)
    qbp.setPen(QColor("#0f172a"))
    qbp.drawText(QRectF(qcard.x(), qcard.bottom() - 56, qcard.width(), 40), Qt.AlignmentFlag.AlignCenter,
                 "Scan or press Q to copy" if is_en else "Escanea o pulsa Q para copiar")
    qbp.end()

    ov4 = cs.Overlay(bg4, screen)
    ov4.setGeometry(0, 0, lw4, lh4)
    ov4.border_color = MINT
    ov4._refresh_border_btn()
    ov4.sel = QRect(int(qcard.x() - 14), int(qcard.y() - 14), int(qcard.width() + 28), int(qcard.height() + 28))
    ov4.tool = "select"
    ov4.tool_btns["select"].setChecked(True)
    ov4._annots_changed()
    ov4._init_top_bar_geom()
    ov4._place_top_bar()
    ov4._place_bar()
    pm_ov4 = _grab_widget(ov4, (lw4, lh4))
    ov4.deleteLater()
    _draw_viewport_frame(p, QRectF(140, 196, lw4, lh4), pm_ov4)

    # Discreta notificación de éxito (ubicada abajo a la derecha sin rozar la barra superior)
    toast_r = QRectF(140 + lw4 - 380, 196 + lh4 - 116, 356, 62)
    _draw_shadow(p, toast_r, 10, layers=5, max_alpha=45)
    p.setBrush(QColor("#141b2d"))
    p.setPen(QPen(QColor(MINT), 1.4))
    p.drawRoundedRect(toast_r, 10, 10)
    p.drawPixmap(int(toast_r.x() + 14), int(toast_r.y() + 15), draw_icon(32))
    ftt = QFont("Segoe UI")
    ftt.setPixelSize(13)
    ftt.setBold(True)
    p.setFont(ftt)
    p.setPen(QColor(SLATE_LIGHT))
    p.drawText(QPointF(toast_r.x() + 58, toast_r.y() + 28),
               "FizzShot — QR copied" if is_en else "FizzShot — QR copiado")
    fts = QFont("Consolas")
    fts.setPixelSize(11)
    p.setFont(fts)
    p.setPen(QColor(MINT))
    p.drawText(QPointF(toast_r.x() + 58, toast_r.y() + 47), "apps.microsoft.com/detail/9NV662…")

    # Columna derecha: 4 tarjetas editoriales estilo cover_10_ram_hyperframes
    rx, rw = 1156, 624
    # Card 1: RAM comparison
    c1 = QRectF(rx, 196, rw, 232)
    _draw_shadow(p, c1, 14, layers=5, max_alpha=36)
    p.setBrush(QColor("#121826"))
    p.setPen(QPen(QColor("#243047"), 1.3))
    p.drawRoundedRect(c1, 14, 14)

    fc_lbl = QFont("Segoe UI")
    fc_lbl.setPixelSize(12)
    fc_lbl.setBold(True)
    fc_lbl.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.8)
    p.setFont(fc_lbl)
    p.setPen(QColor(MINT))
    p.drawText(QPointF(c1.x() + 28, c1.y() + 36),
               "IDLE MEMORY USAGE" if is_en else "MEMORIA RAM EN REPOSO")

    fbig = QFont("Segoe UI")
    fbig.setPixelSize(38)
    fbig.setBold(True)
    p.setFont(fbig)
    p.setPen(QColor(SLATE_LIGHT))
    p.drawText(QPointF(c1.x() + 28, c1.y() + 86), "~26 MB")
    fsub = QFont("Segoe UI")
    fsub.setPixelSize(15)
    p.setFont(fsub)
    p.setPen(QColor(SLATE_MUTED))
    p.drawText(QPointF(c1.x() + 188, c1.y() + 82),
               "vs heavy capture suites" if is_en else "vs capturadores pesados")

    # Barras estilo cover_10
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#1e293b"))
    p.drawRoundedRect(QRectF(c1.x() + 28, c1.y() + 118, rw - 56, 22), 11, 11)
    p.setBrush(QColor(MINT))
    p.drawRoundedRect(QRectF(c1.x() + 28, c1.y() + 118, 64, 22), 11, 11)
    fb_sm = QFont("Segoe UI")
    fb_sm.setPixelSize(13)
    fb_sm.setBold(True)
    p.setFont(fb_sm)
    p.setPen(QColor(SLATE_LIGHT))
    p.drawText(QPointF(c1.x() + 104, c1.y() + 134), "FizzShot (~26 MB)")

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#1e293b"))
    p.drawRoundedRect(QRectF(c1.x() + 28, c1.y() + 158, rw - 56, 22), 11, 11)
    p.setBrush(QColor("#f59e0b"))
    p.drawRoundedRect(QRectF(c1.x() + 28, c1.y() + 158, rw - 110, 22), 11, 11)
    p.setPen(QColor("#0b0e17"))
    p.drawText(QPointF(c1.x() + 42, c1.y() + 174),
               "Typical bloated tool (~280+ MB)" if is_en else "Herramienta pesada (~280+ MB)")

    # Cards 2, 3, 4
    specs = [
        ("0% CPU", "En reposo con RegisterHotKey" if not is_en else "Idle via native RegisterHotKey",
         "Asistente en 1 clic para liberar Impr Pant" if not is_en else "1-click wizard to claim Print Screen", GOLD),
        ("100% PNG", "Calidad sin pérdida 4K / HiDPI" if not is_en else "Lossless 4K / HiDPI quality",
         "Per-Monitor V2 + lupa 8× con código HEX" if not is_en else "Per-Monitor V2 + 8× HEX color picker", "#38bdf8"),
        ("Offline", "Privacidad total en tu PC" if not is_en else "Total privacy on your PC",
         "Sin nube, sin anuncios, sin cuentas ni tracking" if not is_en else "Zero cloud, no ads, no accounts, no tracking", MINT),
    ]
    cy = 452
    for metric, title, desc, accent in specs:
        cr = QRectF(rx, cy, rw, 168)
        _draw_shadow(p, cr, 14, layers=4, max_alpha=30)
        p.setBrush(QColor("#121826"))
        p.setPen(QPen(QColor("#243047"), 1.3))
        p.drawRoundedRect(cr, 14, 14)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(accent))
        p.drawRoundedRect(QRectF(cr.x() + 24, cr.y() + 30, 5, cr.height() - 60), 2.5, 2.5)

        fm_big = QFont("Segoe UI")
        fm_big.setPixelSize(34)
        fm_big.setBold(True)
        p.setFont(fm_big)
        p.setPen(QColor(accent))
        p.drawText(QPointF(cr.x() + 50, cr.y() + 70), metric)

        fm_t = QFont("Segoe UI")
        fm_t.setPixelSize(19)
        fm_t.setBold(True)
        p.setFont(fm_t)
        p.setPen(QColor(SLATE_LIGHT))
        p.drawText(QPointF(cr.x() + 50, cr.y() + 108), title)

        fm_d = QFont("Segoe UI")
        fm_d.setPixelSize(15)
        p.setFont(fm_d)
        p.setPen(QColor(SLATE_MUTED))
        p.drawText(QPointF(cr.x() + 50, cr.y() + 138), desc)
        cy += 192

    p.end()
    s4.save(str(out_dir / ("04_qr_reader_and_lightweight.png" if is_en else "04_lector_qr_y_rendimiento.png")), "PNG")


def generate_promotional_screenshots():
    """Genera 4 capturas promocionales 1920x1080 en Español (raíz) e Inglés (en-us/)."""
    # Limpiar capturas previas para evitar dejar archivos obsoletos renombrados
    for folder in (SHOTS_DIR, SHOTS_DIR / "en-us"):
        if folder.exists():
            for old_png in folder.glob("*.png"):
                old_png.unlink(missing_ok=True)
    _generate_localized_screenshots(SHOTS_DIR, lang="es")
    _generate_localized_screenshots(SHOTS_DIR / "en-us", lang="en")


def write_appx_manifest(identity_name: str = "CristbalMuoz.ClearShotPro",
                        publisher_id: str = "CN=C6827F92-4142-476D-B093-94A5E19E14FA",
                        publisher_display: str = "Cristóbal Muñoz",
                        display_name: str = "FizzShot",
                        version: str = "1.4.9.0"):
    manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<Package
  xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
  xmlns:uap5="http://schemas.microsoft.com/appx/manifest/uap/windows10/5"
  xmlns:uap10="http://schemas.microsoft.com/appx/manifest/uap/windows10/10"
  xmlns:desktop="http://schemas.microsoft.com/appx/manifest/desktop/windows10"
  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
  IgnorableNamespaces="uap uap5 uap10 desktop rescap">

  <Identity
    Name="{identity_name}"
    Publisher="{publisher_id}"
    Version="{version}"
    ProcessorArchitecture="x64" />

  <Properties>
    <DisplayName>{display_name}</DisplayName>
    <PublisherDisplayName>{publisher_display}</PublisherDisplayName>
    <Logo>assets\\StoreLogo.png</Logo>
  </Properties>

  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.22631.0" />
  </Dependencies>

  <Resources>
    <Resource Language="es-cl" />
    <Resource Language="es-es" />
    <Resource Language="en-us" />
  </Resources>

  <Applications>
    <Application Id="ClearShotPro" Executable="ClearShot.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements
        DisplayName="{display_name}"
        Description="Capturador de pantalla sin pérdida de calidad con Pin en pantalla, OCR offline y Modo Fondo bonito."
        BackgroundColor="transparent"
        Square150x150Logo="assets\\Square150x150Logo.png"
        Square44x44Logo="assets\\Square44x44Logo.png">
        <uap:DefaultTile Wide310x150Logo="assets\\Wide310x150Logo.png" />
      </uap:VisualElements>
      <Extensions>
        <desktop:Extension Category="windows.startupTask" Executable="ClearShot.exe" EntryPoint="Windows.FullTrustApplication" uap10:Parameters="--startup">
          <desktop:StartupTask TaskId="ClearShotStartup" Enabled="true" DisplayName="{display_name}" />
        </desktop:Extension>
      </Extensions>
    </Application>
  </Applications>

  <Capabilities>
    <rescap:Capability Name="runFullTrust" />
  </Capabilities>
</Package>
"""
    (STORE_DIR / "AppxManifest.xml").write_text(manifest, encoding="utf-8")


def ensure_makeappx() -> Path:
    """Obtiene makeappx.exe oficial de Microsoft.Windows.SDK.BuildTools (NuGet)
    sin necesidad de instalar los 4 GB del Windows SDK completo."""
    tools_dir = ROOT / "build" / "sdk_tools"
    exe = tools_dir / "makeappx.exe"
    if exe.exists():
        return exe
    print("Descargando makeappx.exe oficial de Microsoft SDK BuildTools...")
    tools_dir.mkdir(parents=True, exist_ok=True)
    idx_url = "https://api.nuget.org/v3-flatcontainer/microsoft.windows.sdk.buildtools/index.json"
    with urllib.request.urlopen(idx_url) as r:
        versions = [v for v in json.loads(r.read())["versions"] if "-" not in v]
    v = versions[-1]
    pkg_url = (f"https://api.nuget.org/v3-flatcontainer/"
               f"microsoft.windows.sdk.buildtools/{v}/"
               f"microsoft.windows.sdk.buildtools.{v}.nupkg")
    data = urllib.request.urlopen(pkg_url).read()
    zf = zipfile.ZipFile(io.BytesIO(data))
    prefix = f"bin/{v.rsplit('.', 1)[0]}.0/x64/"
    for name in zf.namelist():
        if name.startswith(prefix) and not name.endswith("/"):
            rel = name[len(prefix):]
            dest = tools_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zf.read(name))
    return exe


def build_msix(identity_name: str, publisher_id: str, publisher_display: str,
               display_name: str = "FizzShot", version: str = "1.4.9.0") -> Path:
    """Empaqueta dist/ClearShot + AppxManifest.xml + assets en store/ClearShot.msix."""
    dist_dir = ROOT / "dist" / "ClearShot"
    if not (dist_dir / "ClearShot.exe").exists():
        raise FileNotFoundError("No se encontró dist/ClearShot/ClearShot.exe. Compila primero.")

    write_appx_manifest(identity_name, publisher_id, publisher_display, display_name, version)
    if MSIX_STAGE.exists():
        shutil.rmtree(MSIX_STAGE)
    shutil.copytree(dist_dir, MSIX_STAGE)
    # Quitar códecs de video FFmpeg de OpenCV (~39 MB): RapidOCR solo procesa imágenes
    for ff in (MSIX_STAGE / "_internal" / "cv2").glob("opencv_videoio_ffmpeg*.dll"):
        ff.unlink(missing_ok=True)
    # Quitar software OpenGL no usado por QtWidgets 2D (~19.7 MB) y modelo cls no usado (~0.56 MB)
    (MSIX_STAGE / "_internal" / "PySide6" / "opengl32sw.dll").unlink(missing_ok=True)
    (MSIX_STAGE / "_internal" / "rapidocr" / "models" / "ch_ppocr_mobile_v2.0_cls_mobile.onnx").unlink(missing_ok=True)
    shutil.copytree(ASSETS_DIR, MSIX_STAGE / "assets", dirs_exist_ok=True)
    shutil.copy2(STORE_DIR / "AppxManifest.xml", MSIX_STAGE / "AppxManifest.xml")

    makeappx = ensure_makeappx()
    out_msix = STORE_DIR / "ClearShot.msix"
    if out_msix.exists():
        out_msix.unlink()
    subprocess.run([str(makeappx), "pack", "/d", str(MSIX_STAGE), "/p", str(out_msix), "/o"],
                   check=True)
    shutil.rmtree(MSIX_STAGE, ignore_errors=True)
    return out_msix


def main():
    app = QApplication(sys.argv)
    generate_store_icons()
    generate_promotional_screenshots()

    identity_name = "CristbalMuoz.ClearShotPro"
    publisher_id = "CN=C6827F92-4142-476D-B093-94A5E19E14FA"
    publisher_display = "Cristóbal Muñoz"
    display_name = "FizzShot"
    version = "1.4.9.0"
    id_file = STORE_DIR / "partner_identity.json"
    if id_file.exists():
        cfg_data = json.loads(id_file.read_text(encoding="utf-8"))
        identity_name = cfg_data.get("identity_name", identity_name)
        publisher_id = cfg_data.get("publisher_id", publisher_id)
        publisher_display = cfg_data.get("publisher_display", publisher_display)
        display_name = cfg_data.get("display_name", display_name)
        version = cfg_data.get("version", version)

    write_appx_manifest(identity_name, publisher_id, publisher_display, display_name, version)
    print("OK: Iconos de Microsoft Store generados en:", ASSETS_DIR)
    print("OK: 4 capturas promocionales Full HD (1920x1080) en Español e Inglés generadas en:", SHOTS_DIR)
    print("OK: AppxManifest.xml generado en:", STORE_DIR / "AppxManifest.xml")

    if "--pack" in sys.argv:
        msix = build_msix(identity_name, publisher_id, publisher_display, display_name, version)
        print("OK: Paquete Microsoft Store generado en:", msix)


if __name__ == "__main__":
    main()
