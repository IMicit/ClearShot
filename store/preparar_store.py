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
from clearshot import (ACCENT, BEAUTIFY_THEMES, QApplication, QColor, QFont,  # noqa: E402
                       QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                       QPointF, QPolygonF, QRect, QRectF, Qt, apply_beautifier,
                       draw_icon, tool_icon)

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


def _draw_taskbar(p: QPainter, w: int, h: int):
    """Barra de tareas limpia de Windows 11."""
    tb = QRectF(0, h - 52, w, 52)
    p.setBrush(QColor(22, 24, 30, 245))
    p.setPen(QPen(QColor("#333845"), 1))
    p.drawRect(tb)
    start_x = (w - 220) // 2
    for row in (0, 1):
        for col in (0, 1):
            p.setBrush(QColor("#0078d4"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRect(QRectF(start_x + col * 10, h - 38 + row * 10, 8, 8))
    p.setPen(QPen(QColor("#94a3b8"), 1.8))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(start_x + 48, h - 26), 6, 6)
    p.drawLine(start_x + 52, h - 22, start_x + 58, h - 16)
    # Chrome-like browser icon
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#38bdf8"))
    p.drawEllipse(QPointF(start_x + 92, h - 26), 12, 12)
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(start_x + 92, h - 26), 5, 5)
    # FizzShot active icon
    p.drawPixmap(start_x + 124, h - 40, draw_icon(28))
    p.setBrush(QColor(ACCENT))
    p.drawRoundedRect(QRectF(start_x + 132, h - 8, 12, 3), 1.5, 1.5)
    # WhatsApp-like green chat icon
    p.setBrush(QColor("#25d366"))
    p.drawEllipse(QPointF(start_x + 178, h - 26), 12, 12)
    p.setBrush(QColor("white"))
    p.drawRoundedRect(QRectF(start_x + 172, h - 30, 12, 8), 3, 3)


def _draw_wallpaper(p: QPainter, w: int, h: int, style: str = "blue"):
    grad = QLinearGradient(0, 0, w, h)
    if style == "blue":
        grad.setColorAt(0.0, QColor("#0f172a"))
        grad.setColorAt(0.55, QColor("#1e293b"))
        grad.setColorAt(1.0, QColor("#1e1b4b"))
    elif style == "warm":
        grad.setColorAt(0.0, QColor("#14111f"))
        grad.setColorAt(0.5, QColor("#1f1633"))
        grad.setColorAt(1.0, QColor("#0f172a"))
    else:
        grad.setColorAt(0.0, QColor("#0c1220"))
        grad.setColorAt(0.5, QColor("#172033"))
        grad.setColorAt(1.0, QColor("#111827"))
    p.fillRect(0, 0, w, h, grad)


def _draw_browser_frame(p: QPainter, rect: QRectF, url: str, tab_title: str, dark: bool = False):
    """Dibuja una ventana de navegador realista (Edge/Chrome en Windows 11)."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 110))
    p.drawRoundedRect(rect.adjusted(0, 12, 0, 12), 12, 12)

    bg_body = QColor("#181a20") if dark else QColor("#f8fafc")
    bg_top = QColor("#20232b") if dark else QColor("#e2e8f0")
    bg_bar = QColor("#262a34") if dark else QColor("#ffffff")
    txt_col = QColor("#e2e8f0") if dark else QColor("#0f172a")
    sub_col = QColor("#94a3b8") if dark else QColor("#475569")

    p.setBrush(bg_body)
    p.setPen(QPen(QColor("#334155") if dark else QColor("#cbd5e1"), 1.5))
    p.drawRoundedRect(rect, 12, 12)

    # Barra de pestañas
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(bg_top)
    p.drawRoundedRect(QRectF(rect.x(), rect.y(), rect.width(), 44), 12, 12)
    p.drawRect(QRectF(rect.x(), rect.y() + 24, rect.width(), 20))

    # Pestaña activa
    tab_r = QRectF(rect.x() + 14, rect.y() + 8, 290, 36)
    p.setBrush(bg_bar)
    p.drawRoundedRect(tab_r, 8, 8)
    p.drawRect(QRectF(tab_r.x(), tab_r.y() + 20, tab_r.width(), 16))
    p.setBrush(QColor(ACCENT))
    p.drawEllipse(QPointF(tab_r.x() + 20, tab_r.y() + 18), 6, 6)
    ft = QFont("Segoe UI", 10)
    ft.setBold(True)
    p.setFont(ft)
    p.setPen(txt_col)
    p.drawText(QRectF(tab_r.x() + 34, tab_r.y(), tab_r.width() - 44, 34),
               Qt.AlignmentFlag.AlignVCenter, tab_title)

    # Controles Windows a la derecha
    rx = rect.right() - 125
    ry = rect.y() + 20
    p.setPen(QPen(sub_col, 1.4))
    p.drawLine(int(rx), int(ry), int(rx + 12), int(ry))
    p.drawRect(int(rx + 42), int(ry - 6), 11, 11)
    p.drawLine(int(rx + 84), int(ry - 6), int(rx + 95), int(ry + 5))
    p.drawLine(int(rx + 95), int(ry - 6), int(rx + 84), int(ry + 5))

    # Barra de direcciones
    addr_bg = QRectF(rect.x(), rect.y() + 44, rect.width(), 46)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(bg_bar)
    p.drawRect(addr_bg)
    p.setPen(QPen(QColor("#334155") if dark else QColor("#e2e8f0"), 1))
    p.drawLine(int(rect.x()), int(rect.y() + 90), int(rect.right()), int(rect.y() + 90))

    url_pill = QRectF(rect.x() + 96, rect.y() + 52, rect.width() - 190, 30)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#181a20") if dark else QColor("#f1f5f9"))
    p.drawRoundedRect(url_pill, 15, 15)
    fu = QFont("Segoe UI", 10)
    p.setFont(fu)
    p.setPen(sub_col)
    p.drawText(url_pill.adjusted(18, 0, -12, 0), Qt.AlignmentFlag.AlignVCenter, f"🔒  {url}")


def _draw_fizzshot_toolbar(p: QPainter, cx: float, y: float, is_en: bool):
    """Dibuja la barra flotante real de FizzShot debajo de la selección."""
    bw, bh = 790, 56
    r = QRectF(cx - bw / 2, y, bw, bh)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 130))
    p.drawRoundedRect(r.adjusted(0, 6, 0, 6), 14, 14)
    p.setBrush(QColor("#1b1d24"))
    p.setPen(QPen(QColor("#3c4257"), 1.5))
    p.drawRoundedRect(r, 14, 14)

    tools = ["pen", "line", "arrow", "rect", "ellipse", "marker", "text", "step", "mosaic"]
    x = r.x() + 14
    for idx, tkey in enumerate(tools):
        btn_r = QRectF(x, r.y() + 10, 36, 36)
        if tkey in ("arrow", "mosaic"):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(ACCENT) if tkey == "arrow" else QColor("#2c303b"))
            p.drawRoundedRect(btn_r, 8, 8)
        ic = tool_icon(tkey)
        pm = ic.pixmap(20, 20)
        p.drawPixmap(int(btn_r.x() + 8), int(btn_r.y() + 8), pm)
        x += 42

    # Separador
    p.setPen(QPen(QColor("#3c4257"), 1.2))
    p.drawLine(int(x + 4), int(r.y() + 12), int(x + 4), int(r.bottom() - 12))
    x += 16

    # Swatches de color
    for col in ("#ff3b30", "#ffcc00", "#34c759", "#00c2e0", "#7C4DFF"):
        p.setPen(QPen(QColor("white"), 1.5) if col == "#ffcc00" else Qt.PenStyle.NoPen)
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(x + 9, r.center().y()), 8, 8)
        x += 24

    x += 10
    # Botón Copiar (morado)
    copy_r = QRectF(x, r.y() + 10, 114, 36)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(ACCENT))
    p.drawRoundedRect(copy_r, 9, 9)
    fb = QFont("Segoe UI", 11)
    fb.setBold(True)
    p.setFont(fb)
    p.setPen(QColor("white"))
    p.drawText(copy_r, Qt.AlignmentFlag.AlignCenter, "Copy (Enter)" if is_en else "Copiar")

    # Botón Guardar (verde)
    save_r = QRectF(copy_r.right() + 8, r.y() + 10, 110, 36)
    p.setBrush(QColor("#16a34a"))
    p.drawRoundedRect(save_r, 9, 9)
    p.drawText(save_r, Qt.AlignmentFlag.AlignCenter, "Save PNG" if is_en else "Guardar")


def _draw_banner_header(p: QPainter, title: str, subtitle: str, badge_text: str = ""):
    r = QRectF(0, 0, 1920, 124)
    p.setPen(Qt.PenStyle.NoPen)
    bg = QLinearGradient(0, 0, 1920, 0)
    bg.setColorAt(0.0, QColor(14, 17, 26, 245))
    bg.setColorAt(1.0, QColor(28, 22, 52, 245))
    p.setBrush(bg)
    p.drawRect(r)
    p.setPen(QPen(QColor(124, 77, 255, 120), 2))
    p.drawLine(0, 123, 1920, 123)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawPixmap(48, 24, draw_icon(76))
    ft = QFont("Segoe UI", 26)
    ft.setBold(True)
    p.setFont(ft)
    p.setPen(QColor("white"))
    p.drawText(QRectF(144, 18, 1460, 48), Qt.AlignmentFlag.AlignVCenter, title)
    fs = QFont("Segoe UI", 15)
    p.setFont(fs)
    p.setPen(QColor("#38bdf8"))
    p.drawText(QRectF(144, 68, 1500, 36), Qt.AlignmentFlag.AlignVCenter, subtitle)
    if badge_text:
        br = QRectF(1624, 36, 248, 48)
        p.setBrush(QColor(ACCENT))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(br, 24, 24)
        fb = QFont("Segoe UI", 13)
        fb.setBold(True)
        p.setFont(fb)
        p.setPen(QColor("white"))
        p.drawText(br, Qt.AlignmentFlag.AlignCenter, badge_text)


def _draw_webpage_order_content(p: QPainter, win: QRectF, is_en: bool):
    """Dibuja una página web realista de reserva/pedido online dentro del navegador."""
    x0 = win.x() + 56
    y0 = win.y() + 116
    cw = win.width() - 112

    # Header de la tienda
    f_logo = QFont("Segoe UI", 18)
    f_logo.setBold(True)
    p.setFont(f_logo)
    p.setPen(QColor("#0f172a"))
    p.drawText(QRectF(x0, y0, 560, 36), Qt.AlignmentFlag.AlignVCenter,
               "AeroStay · Booking Confirmed" if is_en else "AeroStay · Reserva Confirmada")

    # Badge verde confirmado
    b_ok = QRectF(x0 + cw - 190, y0 + 2, 190, 34)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#dcfce7"))
    p.drawRoundedRect(b_ok, 17, 17)
    fb = QFont("Segoe UI", 11)
    fb.setBold(True)
    p.setFont(fb)
    p.setPen(QColor("#15803d"))
    p.drawText(b_ok, Qt.AlignmentFlag.AlignCenter, "✓ Paid & Confirmed" if is_en else "✓ Pagado y Confirmado")

    # Tarjeta principal blanca del pedido
    card = QRectF(x0, y0 + 54, cw, 470)
    p.setBrush(QColor("#ffffff"))
    p.setPen(QPen(QColor("#e2e8f0"), 1.5))
    p.drawRoundedRect(card, 14, 14)

    # Columna izquierda: Detalles del viaje/compra
    fh = QFont("Segoe UI", 16)
    fh.setBold(True)
    p.setFont(fh)
    p.setPen(QColor("#0f172a"))
    p.drawText(QRectF(card.x() + 34, card.y() + 28, 620, 36), Qt.AlignmentFlag.AlignVCenter,
               "Boutique Hotel Central · 3 Nights" if is_en else "Hotel Boutique Central · 3 Noches")

    fsub = QFont("Segoe UI", 12)
    p.setFont(fsub)
    p.setPen(QColor("#475569"))
    rows_l = [
        ("Booking Code:", "AERO-8492-XZ"),
        ("Check-in / Check-out:", "Fri, Oct 16  →  Mon, Oct 19"),
        ("Guest Name:", "Sofia Martinez"),
        ("Private Email:", "sofia.martinez.92@gmail.com"),
        ("Card Charged:", "VISA  ••••  ••••  ••••  4829"),
    ] if is_en else [
        ("Código de reserva:", "AERO-8492-XZ"),
        ("Entrada / Salida:", "Vie 16 Oct  →  Lun 19 Oct"),
        ("Titular:", "Sofía Martínez"),
        ("Correo privado:", "sofia.martinez.92@gmail.com"),
        ("Tarjeta cobrada:", "VISA  ••••  ••••  ••••  4829"),
    ]
    for i, (k, v) in enumerate(rows_l):
        ry = card.y() + 92 + i * 62
        p.setPen(QColor("#64748b"))
        p.setFont(QFont("Segoe UI", 12))
        p.drawText(QRectF(card.x() + 34, ry, 230, 34), Qt.AlignmentFlag.AlignVCenter, k)
        fv = QFont("Segoe UI", 13)
        fv.setBold(True)
        p.setFont(fv)
        p.setPen(QColor("#0f172a"))
        p.drawText(QRectF(card.x() + 265, ry, 420, 34), Qt.AlignmentFlag.AlignVCenter, v)

    # Columna derecha: Resumen de precio
    summary = QRectF(card.right() - 410, card.y() + 30, 376, 390)
    p.setBrush(QColor("#f8fafc"))
    p.setPen(QPen(QColor("#e2e8f0"), 1.5))
    p.drawRoundedRect(summary, 12, 12)
    p.setFont(fh)
    p.setPen(QColor("#0f172a"))
    p.drawText(QRectF(summary.x() + 24, summary.y() + 22, 320, 34), Qt.AlignmentFlag.AlignVCenter,
               "Price Summary" if is_en else "Resumen de Pago")

    price_rows = [
        ("3 nights × $115", "$345.00"),
        ("Taxes & fees", "$34.00"),
        ("Weekend discount", "-$30.00"),
    ] if is_en else [
        ("3 noches × $115", "$345.00"),
        ("Impuestos y tasas", "$34.00"),
        ("Descuento fin de semana", "-$30.00"),
    ]
    for i, (lbl, amt) in enumerate(price_rows):
        ry = summary.y() + 82 + i * 52
        p.setFont(QFont("Segoe UI", 12))
        p.setPen(QColor("#475569"))
        p.drawText(QRectF(summary.x() + 24, ry, 230, 30), Qt.AlignmentFlag.AlignVCenter, lbl)
        p.setPen(QColor("#16a34a") if amt.startswith("-") else QColor("#0f172a"))
        p.drawText(QRectF(summary.x() + 230, ry, 120, 30),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, amt)

    p.setPen(QPen(QColor("#cbd5e1"), 1.5))
    p.drawLine(int(summary.x() + 24), int(summary.y() + 258), int(summary.right() - 24), int(summary.y() + 258))

    ftot = QFont("Segoe UI", 17)
    ftot.setBold(True)
    p.setFont(ftot)
    p.setPen(QColor("#0f172a"))
    p.drawText(QRectF(summary.x() + 24, summary.y() + 278, 160, 40), Qt.AlignmentFlag.AlignVCenter, "Total")
    p.setPen(QColor("#7C4DFF"))
    p.drawText(QRectF(summary.x() + 180, summary.y() + 278, 170, 40),
               Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "$349.00")


def _draw_instagram_card(p: QPainter, rect: QRectF, is_en: bool):
    """Dibuja una tarjeta realista estilo publicación de Instagram / red social."""
    p.setBrush(QColor("#ffffff"))
    p.setPen(QPen(QColor("#e2e8f0"), 1.2))
    p.drawRoundedRect(rect, 14, 14)

    # Header de perfil estilo Instagram
    av_g = QLinearGradient(rect.x() + 20, rect.y() + 16, rect.x() + 62, rect.y() + 58)
    av_g.setColorAt(0.0, QColor("#f58529"))
    av_g.setColorAt(0.5, QColor("#dd2a7b"))
    av_g.setColorAt(1.0, QColor("#8134af"))
    p.setBrush(av_g)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(rect.x() + 42, rect.y() + 38), 21, 21)
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(rect.x() + 42, rect.y() + 38), 16, 16)
    p.setBrush(QColor("#38bdf8"))
    p.drawEllipse(QPointF(rect.x() + 42, rect.y() + 38), 13, 13)

    fn = QFont("Segoe UI", 12)
    fn.setBold(True)
    p.setFont(fn)
    p.setPen(QColor("#0f172a"))
    p.drawText(QRectF(rect.x() + 74, rect.y() + 18, 260, 24), Qt.AlignmentFlag.AlignVCenter, "design.daily")
    p.setFont(QFont("Segoe UI", 10))
    p.setPen(QColor("#64748b"))
    p.drawText(QRectF(rect.x() + 74, rect.y() + 40, 260, 20), Qt.AlignmentFlag.AlignVCenter,
               "Featured Tip · 2h ago" if is_en else "Tip Destacado · hace 2h")

    # Imagen del post (degradado atractivo + tipografía editorial)
    img_r = QRectF(rect.x() + 18, rect.y() + 72, rect.width() - 36, rect.height() - 150)
    pg = QLinearGradient(img_r.topLeft(), img_r.bottomRight())
    pg.setColorAt(0.0, QColor("#0f172a"))
    pg.setColorAt(0.55, QColor("#312e81"))
    pg.setColorAt(1.0, QColor("#0e7490"))
    p.setBrush(pg)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(img_r, 10, 10)

    fp = QFont("Segoe UI", 22)
    fp.setBold(True)
    p.setFont(fp)
    p.setPen(QColor("white"))
    post_title = ("5 Windows Shortcuts\nThat Save 1 Hour/Day" if is_en else
                  "5 Atajos de Windows\nQue Ahorran 1 Hora al Día")
    p.drawText(img_r.adjusted(28, 34, -28, -90), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, post_title)

    # Chip dentro del post
    chip = QRectF(img_r.x() + 28, img_r.bottom() - 78, 290, 44)
    p.setBrush(QColor(255, 255, 255, 32))
    p.drawRoundedRect(chip, 22, 22)
    fc = QFont("Segoe UI", 12)
    fc.setBold(True)
    p.setFont(fc)
    p.setPen(QColor("#e0f2fe"))
    p.drawText(chip, Qt.AlignmentFlag.AlignCenter,
               "PrintScreen → Instant Capture" if is_en else "Impr Pant → Captura al Instante")

    # Footer de likes estilo Instagram
    p.setFont(fn)
    p.setPen(QColor("#0f172a"))
    p.drawText(QRectF(rect.x() + 24, rect.bottom() - 62, rect.width() - 48, 28),
               Qt.AlignmentFlag.AlignVCenter, "♥  4,820 likes   💬  142   ↗  Share" if is_en else
               "♥  4.820 Me gusta   💬  142   ↗  Enviar")
    p.setFont(QFont("Segoe UI", 10))
    p.setPen(QColor("#475569"))
    p.drawText(QRectF(rect.x() + 24, rect.bottom() - 34, rect.width() - 48, 24),
               Qt.AlignmentFlag.AlignVCenter,
               "design.daily  Clean screenshots make every post pop ✨" if is_en else
               "design.daily  Capturas nítidas que destacan en redes ✨")


def _generate_localized_screenshots(out_dir: Path, lang: str):
    """Genera 4 capturas promocionales 1920x1080 aplicadas al mundo real ('en' o 'es')."""
    out_dir.mkdir(parents=True, exist_ok=True)
    is_en = (lang == "en")

    # =========================================================================
    # CAPTURA 1: Página web real + Anotaciones + Pixelar datos privados + Barra real
    # =========================================================================
    s1 = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(s1)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    _draw_wallpaper(p, 1920, 1080, "blue")
    _draw_taskbar(p, 1920, 1080)

    win1 = QRectF(210, 150, 1500, 790)
    _draw_browser_frame(
        p, win1,
        "aerostay.com/bookings/AERO-8492-XZ",
        "Booking Confirmed — AeroStay" if is_en else "Reserva Confirmada — AeroStay",
        dark=False,
    )
    _draw_webpage_order_content(p, win1, is_en)

    # Captura brillante antes de oscurecer el overlay
    bright1 = s1.copy()
    p.fillRect(0, 124, 1920, 1080 - 124, QColor(0, 0, 0, 125))

    # Zona seleccionada por FizzShot sobre la tarjeta de reserva
    sel1 = QRect(252, 304, 1416, 496)
    p.drawImage(sel1, bright1, sel1)
    p.setPen(QPen(QColor(ACCENT), 3.5))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(QRectF(sel1))

    # Pixelado REAL (usando el algoritmo de FizzShot) sobre el correo y tarjeta privados
    cs.draw_annotation(p, {"tool": "mosaic", "color": "#000000", "width": 10,
                           "p1": QPointF(526, 586), "p2": QPointF(945, 706)}, bright1, 1.0)
    # Etiqueta sutil junto al pixelado
    red_tag = QRectF(958, 622, 185, 36)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#1b1d24"))
    p.drawRoundedRect(red_tag, 8, 8)
    ftg = QFont("Segoe UI", 11)
    ftg.setBold(True)
    p.setFont(ftg)
    p.setPen(QColor("#f87171"))
    p.drawText(red_tag, Qt.AlignmentFlag.AlignCenter,
               "Private data blurred" if is_en else "Datos pixelados")

    # Rectángulo rojo + Flecha amarilla + Pasos numerados 1 y 2
    cs.draw_annotation(p, {"tool": "rect", "color": "#ff3b30", "width": 4,
                           "p1": QPointF(1264, 616), "p2": QPointF(1596, 686)}, bright1, 1.0)
    cs.draw_annotation(p, {"tool": "arrow", "color": "#ffcc00", "width": 5,
                           "p1": QPointF(1120, 520), "p2": QPointF(1258, 626)}, bright1, 1.0)
    cs.draw_annotation(p, {"tool": "step", "color": "#7C4DFF", "width": 5,
                           "pos": QPointF(506, 424), "n": 1}, bright1, 1.0)
    cs.draw_annotation(p, {"tool": "step", "color": "#00C2E0", "width": 5,
                           "pos": QPointF(1264, 616), "n": 2}, bright1, 1.0)

    # Barra de herramientas flotante real de FizzShot
    _draw_fizzshot_toolbar(p, 960, 822, is_en)

    _draw_banner_header(
        p,
        "Capture Any Webpage, Annotate & Blur Private Info" if is_en else
        "Captura Cualquier Página, Anota y Pixela Datos Privados",
        "Highlight prices, add step numbers, and pixelate emails or cards in seconds · 100% Lossless PNG" if is_en else
        "Destaca precios, agrega pasos numerados y oculta correos o tarjetas al instante · PNG sin pérdida",
        "ANNOTATE & BLUR" if is_en else "ANOTA Y PIXELA"
    )
    p.end()
    s1.save(str(out_dir / ("01_capture_and_annotate.png" if is_en else "01_captura_y_anotaciones.png")), "PNG")

    # =========================================================================
    # CAPTURA 2: Compartir en Instagram y WhatsApp con Modo Fondo Bonito (Beautifier)
    # =========================================================================
    s2 = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(s2)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    _draw_wallpaper(p, 1920, 1080, "warm")
    _draw_taskbar(p, 1920, 1080)

    # Izquierda: Post de Instagram envuelto en el Beautifier REAL de FizzShot
    ig_raw = QImage(660, 560, QImage.Format.Format_ARGB32_Premultiplied)
    ig_raw.fill(Qt.GlobalColor.transparent)
    pi = QPainter(ig_raw)
    pi.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    _draw_instagram_card(pi, QRectF(0, 0, 660, 560), is_en)
    pi.end()

    beautified = apply_beautifier(ig_raw, 1.0, 1)  # Tema Atardecer (Sunset)
    scaled_b = beautified.scaled(820, 690, Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
    bx = 120
    by = 175
    p.drawImage(bx, by, scaled_b)

    # Selector de los 5 temas debajo del Beautifier
    theme_y = by + scaled_b.height() + 26
    p.setFont(QFont("Segoe UI", 12))
    p.setPen(QColor("#cbd5e1"))
    p.drawText(QRectF(bx, theme_y, 330, 34), Qt.AlignmentFlag.AlignVCenter,
               "5 Beautifier Themes (Shift+B):" if is_en else "5 Fondos Bonitos (Shift+B):")
    tx = bx + 280
    for idx, (_, c1, c2) in enumerate(BEAUTIFY_THEMES):
        tg = QLinearGradient(tx, theme_y, tx + 34, theme_y + 34)
        tg.setColorAt(0.0, QColor(c1))
        tg.setColorAt(1.0, QColor(c2))
        p.setBrush(tg)
        p.setPen(QPen(QColor("white"), 2.5) if idx == 1 else QPen(QColor("#475569"), 1))
        p.drawEllipse(QPointF(tx + 17, theme_y + 17), 16, 16)
        tx += 46

    # Derecha: Ventana realista de WhatsApp Web recibiendo la captura nítida
    wa = QRectF(1030, 175, 770, 770)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 130))
    p.drawRoundedRect(wa.adjusted(0, 12, 0, 12), 14, 14)
    p.setBrush(QColor("#0b141a"))
    p.setPen(QPen(QColor("#233138"), 1.5))
    p.drawRoundedRect(wa, 14, 14)

    # Header de WhatsApp
    wa_h = QRectF(wa.x(), wa.y(), wa.width(), 68)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#202c33"))
    p.drawRoundedRect(wa_h, 14, 14)
    p.drawRect(QRectF(wa.x(), wa.y() + 44, wa.width(), 24))
    p.setBrush(QColor("#25d366"))
    p.drawEllipse(QPointF(wa.x() + 44, wa.y() + 34), 20, 20)
    fwa = QFont("Segoe UI", 14)
    fwa.setBold(True)
    p.setFont(fwa)
    p.setPen(QColor("#e9edef"))
    p.drawText(QRectF(wa.x() + 78, wa.y() + 12, 420, 26), Qt.AlignmentFlag.AlignVCenter,
               "Marketing Team · WhatsApp" if is_en else "Equipo Marketing · WhatsApp")
    p.setFont(QFont("Segoe UI", 10))
    p.setPen(QColor("#8696a0"))
    p.drawText(QRectF(wa.x() + 78, wa.y() + 38, 300, 20), Qt.AlignmentFlag.AlignVCenter,
               "online" if is_en else "en línea")

    # Burbuja recibida (izquierda)
    b_in = QRectF(wa.x() + 28, wa.y() + 94, 440, 56)
    p.setBrush(QColor("#202c33"))
    p.drawRoundedRect(b_in, 12, 12)
    p.setFont(QFont("Segoe UI", 12))
    p.setPen(QColor("#e9edef"))
    p.drawText(b_in.adjusted(18, 0, -18, 0), Qt.AlignmentFlag.AlignVCenter,
               "Can you send me that post cleanly?" if is_en else "¿Me pasas ese post limpio y nítido?")

    # Burbuja enviada (derecha verde WhatsApp) con la captura embellecida pegada
    b_out = QRectF(wa.right() - 520, wa.y() + 174, 492, 470)
    p.setBrush(QColor("#005c4b"))
    p.drawRoundedRect(b_out, 14, 14)
    mini_b = beautified.scaled(464, 385, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
    p.drawImage(int(b_out.x() + (b_out.width() - mini_b.width()) / 2), int(b_out.y() + 14), mini_b)
    p.setFont(QFont("Segoe UI", 12))
    p.setPen(QColor("#e9edef"))
    p.drawText(QRectF(b_out.x() + 18, b_out.bottom() - 62, 400, 32), Qt.AlignmentFlag.AlignVCenter,
               "Done! Pasted straight from FizzShot ✨" if is_en else "¡Listo! Pegado directo con FizzShot ✨")
    p.setFont(QFont("Segoe UI", 10))
    p.setPen(QColor("#53bdeb"))
    p.drawText(QRectF(b_out.right() - 90, b_out.bottom() - 32, 74, 24),
               Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "10:42 ✓✓")

    # Caja de escribir mensaje abajo
    wa_in = QRectF(wa.x() + 24, wa.bottom() - 64, wa.width() - 48, 44)
    p.setBrush(QColor("#2a3942"))
    p.drawRoundedRect(wa_in, 22, 22)
    p.setFont(QFont("Segoe UI", 11))
    p.setPen(QColor("#8696a0"))
    p.drawText(wa_in.adjusted(22, 0, -22, 0), Qt.AlignmentFlag.AlignVCenter,
               "Ctrl+V to paste lossless PNG..." if is_en else "Ctrl+V para pegar en PNG sin pérdida...")

    _draw_banner_header(
        p,
        "Share Studio-Quality Captures on WhatsApp & Instagram" if is_en else
        "Comparte Capturas Profesionales en WhatsApp e Instagram",
        "1-Click Beautifier with 5 gradient themes, rounded corners & soft shadows — press B" if is_en else
        "Modo Fondo Bonito en 1 clic con 5 degradados, esquinas redondeadas y sombra suave (tecla B)",
        "1-CLICK BEAUTIFIER" if is_en else "FONDO BONITO"
    )
    p.end()
    s2.save(str(out_dir / ("02_beautifier_mode.png" if is_en else "02_modo_fondo_bonito.png")), "PNG")

    # =========================================================================
    # CAPTURA 3: Fijar en Pantalla (Pin) — Mensaje de WhatsApp flotando sobre Banco/Formulario
    # =========================================================================
    s3 = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(s3)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    _draw_wallpaper(p, 1920, 1080, "blue")
    _draw_taskbar(p, 1920, 1080)

    # Fondo: Navegador con formulario de transferencia bancaria / pago online
    win3 = QRectF(170, 155, 1320, 790)
    _draw_browser_frame(
        p, win3,
        "mybank.com/transfers/new",
        "New Bank Transfer — MyBank" if is_en else "Nueva Transferencia — MiBanco",
        dark=False,
    )
    fx = win3.x() + 68
    fy = win3.y() + 126
    fh3 = QFont("Segoe UI", 20)
    fh3.setBold(True)
    p.setFont(fh3)
    p.setPen(QColor("#0f172a"))
    p.drawText(QRectF(fx, fy, 600, 42), Qt.AlignmentFlag.AlignVCenter,
               "Send Bank Transfer" if is_en else "Realizar Transferencia")

    fields = [
        ("Recipient Name", "Carlos Mendez"),
        ("Account Number", "4029-8812-0041"),
        ("Amount (USD)", "$185.00"),
        ("Reference / Note", "Invoice #204 — Design Sprint"),
    ] if is_en else [
        ("Nombre del destinatario", "Carlos Méndez"),
        ("Número de cuenta", "4029-8812-0041"),
        ("Monto a transferir", "$185.000"),
        ("Asunto / Referencia", "Factura #204 — Diseño Web"),
    ]
    for i, (lbl, val) in enumerate(fields):
        iy = fy + 66 + i * 112
        p.setFont(QFont("Segoe UI", 12))
        p.setPen(QColor("#475569"))
        p.drawText(QRectF(fx, iy, 400, 26), Qt.AlignmentFlag.AlignVCenter, lbl)
        inp = QRectF(fx, iy + 32, 620, 54)
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(QColor("#7C4DFF") if i == 1 else QColor("#cbd5e1"), 2 if i == 1 else 1.5))
        p.drawRoundedRect(inp, 10, 10)
        fv = QFont("Segoe UI", 14)
        fv.setBold(i == 1)
        p.setFont(fv)
        p.setPen(QColor("#0f172a"))
        p.drawText(inp.adjusted(18, 0, -18, 0), Qt.AlignmentFlag.AlignVCenter, val)

    # Botón azul Enviar
    send_b = QRectF(fx, fy + 528, 250, 52)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#2563eb"))
    p.drawRoundedRect(send_b, 10, 10)
    fsb = QFont("Segoe UI", 13)
    fsb.setBold(True)
    p.setFont(fsb)
    p.setPen(QColor("white"))
    p.drawText(send_b, Qt.AlignmentFlag.AlignCenter, "Confirm Transfer" if is_en else "Confirmar Transferencia")

    # VENTANA FLOTANTE FIJADA (PIN) de un mensaje de WhatsApp con los datos bancarios
    pin_r = QRectF(1040, 310, 720, 445)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 165))
    p.drawRoundedRect(pin_r.adjusted(-10, 12, 10, 20), 14, 14)
    p.setBrush(QColor("#0b141a"))
    p.drawRoundedRect(pin_r, 10, 10)

    # Contenido del recorte fijado (mensaje de WhatsApp)
    p.setBrush(QColor("#202c33"))
    p.drawRoundedRect(QRectF(pin_r.x() + 26, pin_r.y() + 74, pin_r.width() - 52, 336), 14, 14)
    fw_n = QFont("Segoe UI", 13)
    fw_n.setBold(True)
    p.setFont(fw_n)
    p.setPen(QColor("#25d366"))
    p.drawText(QRectF(pin_r.x() + 48, pin_r.y() + 92, 460, 28), Qt.AlignmentFlag.AlignVCenter,
               "Carlos Mendez (WhatsApp)" if is_en else "Carlos Méndez (WhatsApp)")

    pin_lines = [
        "Hey! Here are my bank details:",
        "• Name: Carlos Mendez",
        "• Account: 4029-8812-0041",
        "• Amount: $185.00",
        "• Ref: Invoice #204 — Design Sprint",
    ] if is_en else [
        "¡Hola! Aquí tienes mis datos para transferir:",
        "• Nombre: Carlos Méndez",
        "• Cuenta: 4029-8812-0041",
        "• Monto: $185.000",
        "• Asunto: Factura #204 — Diseño Web",
    ]
    p.setFont(QFont("Segoe UI", 14))
    p.setPen(QColor("#e9edef"))
    for i, ln in enumerate(pin_lines):
        p.drawText(QRectF(pin_r.x() + 48, pin_r.y() + 140 + i * 48, pin_r.width() - 96, 36),
                   Qt.AlignmentFlag.AlignVCenter, ln)

    # Borde característico de Pin de FizzShot + botón X en esquina superior derecha
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(ACCENT), 4))
    p.drawRoundedRect(pin_r, 10, 10)

    # Pill indicador superior del Pin
    p_badge = QRectF(pin_r.x() + 22, pin_r.y() + 18, 560, 38)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(24, 26, 36, 240))
    p.drawRoundedRect(p_badge, 8, 8)
    fpb = QFont("Segoe UI", 12)
    fpb.setBold(True)
    p.setFont(fpb)
    p.setPen(QColor("white"))
    p.drawText(p_badge, Qt.AlignmentFlag.AlignCenter,
               "Pinned on Top (F) · Scroll Zoom · Ctrl+Scroll Opacity" if is_en else
               "Fijada Encima (F) · Rueda Zoom · Ctrl+Rueda Opacidad")

    # Botón X de cierre rápido en el Pin
    x_btn = QRectF(pin_r.right() - 48, pin_r.y() + 18, 32, 32)
    p.setBrush(QColor(220, 38, 38, 220))
    p.drawEllipse(x_btn)
    p.setPen(QPen(QColor("white"), 2))
    p.drawLine(int(x_btn.x() + 10), int(x_btn.y() + 10), int(x_btn.right() - 10), int(x_btn.bottom() - 10))
    p.drawLine(int(x_btn.right() - 10), int(x_btn.y() + 10), int(x_btn.x() + 10), int(x_btn.bottom() - 10))

    _draw_banner_header(
        p,
        "Pin WhatsApp Messages or Notes Always on Top (Key F)" if is_en else
        "Fija Mensajes de WhatsApp o Datos Siempre Encima (Tecla F)",
        "No more Alt+Tab — keep bank details, addresses, or designs floating over any window" if is_en else
        "Adiós al Alt+Tab — deja transferencias, direcciones o diseños flotando sobre cualquier ventana",
        "PIN TO SCREEN" if is_en else "FIJAR PANTALLA"
    )
    p.end()
    s3.save(str(out_dir / ("03_pin_to_screen.png" if is_en else "03_pin_y_ocr_offline.png")), "PNG")

    # =========================================================================
    # CAPTURA 4: OCR IA Offline en Video de YouTube / Post de Instagram (texto no seleccionable)
    # =========================================================================
    s4 = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(s4)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    _draw_wallpaper(p, 1920, 1080, "dark")
    _draw_taskbar(p, 1920, 1080)

    # Izquierda: Reproductor de video / YouTube o imagen donde NO se puede seleccionar texto
    yt = QRectF(110, 175, 920, 740)
    _draw_browser_frame(
        p, yt,
        "youtube.com/watch?v=coffee-recipe-tutorial",
        "YouTube — Tutorial & Promo" if is_en else "YouTube — Tutorial y Cupón",
        dark=True,
    )
    # Pantalla del video dentro del navegador
    vid = QRectF(yt.x() + 28, yt.y() + 114, yt.width() - 56, 480)
    vg = QLinearGradient(vid.topLeft(), vid.bottomRight())
    vg.setColorAt(0.0, QColor("#1e293b"))
    vg.setColorAt(1.0, QColor("#0f172a"))
    p.setBrush(vg)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(vid, 12, 12)

    # Texto dentro del video (no seleccionable con el ratón!)
    p.setFont(QFont("Segoe UI", 12))
    p.setPen(QColor("#38bdf8"))
    p.drawText(QRectF(vid.x() + 42, vid.y() + 34, 500, 30), Qt.AlignmentFlag.AlignVCenter,
               "▶  PAUSED VIDEO FRAME (TEXT NOT SELECTABLE)" if is_en else
               "▶  VIDEO PAUSADO (TEXTO NO SELECCIONABLE)")

    # Cuadro verde de selección OCR de FizzShot
    ocr_sel = QRectF(vid.x() + 36, vid.y() + 86, vid.width() - 72, 290)
    p.setBrush(QColor(34, 197, 94, 24))
    p.setPen(QPen(QColor("#22c55e"), 3.5))
    p.drawRoundedRect(ocr_sel, 10, 10)

    f_vid = QFont("Segoe UI", 17)
    f_vid.setBold(True)
    p.setFont(f_vid)
    p.setPen(QColor("white"))
    vid_lines = [
        "OFFICE WI-FI & GUEST ACCESS",
        "Network:  Studio_5G_Pro",
        "Password:  Fizz#2026-Fast!",
        "Promo Code:  SAVE25-TODAY",
    ] if is_en else [
        "WI-FI OFICINA Y CÓDIGO PROMO",
        "Red Wi-Fi:  Studio_5G_Pro",
        "Clave:  Fizz#2026-Rapido!",
        "Cupón 25%:  AHORRA25-HOY",
    ]
    for i, ln in enumerate(vid_lines):
        p.setPen(QColor("#fbbf24") if i == 0 else QColor("#f8fafc"))
        p.drawText(QRectF(ocr_sel.x() + 32, ocr_sel.y() + 28 + i * 60, ocr_sel.width() - 64, 44),
                   Qt.AlignmentFlag.AlignVCenter, ln)

    # Barra roja de progreso de YouTube
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#334155"))
    p.drawRoundedRect(QRectF(vid.x() + 28, vid.bottom() - 36, vid.width() - 56, 6), 3, 3)
    p.setBrush(QColor("#ef4444"))
    p.drawRoundedRect(QRectF(vid.x() + 28, vid.bottom() - 36, 360, 6), 3, 3)

    # Título debajo del video
    fyt = QFont("Segoe UI", 15)
    fyt.setBold(True)
    p.setFont(fyt)
    p.setPen(QColor("#f1f5f9"))
    p.drawText(QRectF(yt.x() + 30, yt.y() + 616, yt.width() - 60, 34), Qt.AlignmentFlag.AlignVCenter,
               "Copy text straight from YouTube videos, Instagram posts or locked PDFs" if is_en else
               "Copia texto directo desde videos de YouTube, posts de Instagram o PDFs")
    p.setFont(QFont("Segoe UI", 11))
    p.setPen(QColor("#94a3b8"))
    p.drawText(QRectF(yt.x() + 30, yt.y() + 654, yt.width() - 60, 28), Qt.AlignmentFlag.AlignVCenter,
               "124K views · Just press PrintScreen → select → press O" if is_en else
               "124 mil vistas · Solo pulsa Impr Pant → selecciona → pulsa O")

    # Derecha: Ventana real de OcrResultDialog con texto extraído listo para editar y copiar
    dlg = QRectF(1080, 230, 730, 620)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 165))
    p.drawRoundedRect(dlg.adjusted(0, 14, 0, 14), 16, 16)
    p.setBrush(QColor("#181b24"))
    p.setPen(QPen(QColor("#3c4257"), 2))
    p.drawRoundedRect(dlg, 16, 16)

    p.drawPixmap(int(dlg.x() + 26), int(dlg.y() + 24), draw_icon(30))
    ft_d = QFont("Segoe UI", 16)
    ft_d.setBold(True)
    p.setFont(ft_d)
    p.setPen(QColor("white"))
    p.drawText(QRectF(dlg.x() + 68, dlg.y() + 20, 620, 38), Qt.AlignmentFlag.AlignVCenter,
               "FizzShot — Extracted Text (Offline AI OCR)" if is_en else
               "FizzShot — Texto Extraído (OCR IA Offline)")

    box = QRectF(dlg.x() + 28, dlg.y() + 80, dlg.width() - 56, 420)
    p.setBrush(QColor("#10131b"))
    p.setPen(QPen(QColor("#2c3244"), 1.5))
    p.drawRoundedRect(box, 12, 12)
    fc = QFont("Consolas", 15)
    p.setFont(fc)
    p.setPen(QColor("#e2e8f0"))
    for i, ln in enumerate(vid_lines):
        p.drawText(QPointF(box.x() + 28, box.y() + 68 + i * 64), ln)

    # Cursor de edición verde
    p.setPen(QPen(QColor("#22c55e"), 2.5))
    p.drawLine(int(box.x() + 338), int(box.y() + 240), int(box.x() + 338), int(box.y() + 268))

    # Botón Copiar texto
    btn = QRectF(dlg.right() - 278, dlg.bottom() - 84, 250, 54)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#22c55e"))
    p.drawRoundedRect(btn, 10, 10)
    fb2 = QFont("Segoe UI", 14)
    fb2.setBold(True)
    p.setFont(fb2)
    p.setPen(QColor("white"))
    p.drawText(btn, Qt.AlignmentFlag.AlignCenter,
               "Copy Text (Ctrl+C)" if is_en else "Copiar Texto (Ctrl+C)")

    p.setPen(QColor("#94a3b8"))
    p.setFont(QFont("Segoe UI", 12))
    p.drawText(QRectF(dlg.x() + 28, dlg.bottom() - 84, 380, 54), Qt.AlignmentFlag.AlignVCenter,
               "100% Offline · Zero cloud uploads" if is_en else
               "100% Offline · Sin subir nada a la nube")

    _draw_banner_header(
        p,
        "Copy Text From Instagram, YouTube & PDFs Instantly (Key O)" if is_en else
        "Copia Texto de Instagram, YouTube o PDFs al Instante (Tecla O)",
        "Offline AI OCR extracts unselectable text in <1 second — edit & copy with total privacy" if is_en else
        "OCR IA offline extrae texto de cualquier imagen o video en <1s — edita y copia con privacidad total",
        "OFFLINE AI OCR" if is_en else "OCR IA LOCAL"
    )
    p.end()
    s4.save(str(out_dir / ("04_offline_ai_ocr.png" if is_en else "04_ocr_ia_offline.png")), "PNG")


def generate_promotional_screenshots():
    """Genera 4 capturas promocionales 1920x1080 en Español (raíz) e Inglés (en-us/)."""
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
