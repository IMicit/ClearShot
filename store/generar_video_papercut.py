"""Motor de Motion Graphics 2D estilo 'Editorial Paper-Cutout' (1 escena = 1 frase)
para FizzShot — soporta 9:16 (TikTok/Reels 1080x1920) y 16:9 (Microsoft Store 1920x1080).

Estética inspirada en videos virales de storytelling editorial:
- Fondo azul marino con grano de papel + foco de luz cónico desde arriba (spotlight)
- 6 micro-escenas vectoriales animadas con recortes de papel, sombras y manos entrando
- Subtítulos compactos tipo cinta de papel crema (#f3ede2) + cinta naranja (#ef6c2f) inclinadas
- Visualizador de onda de audio vivo en la parte inferior
"""
import argparse
import asyncio
import json
import math
import random
import struct
import sys
import wave
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (QColor, QFont, QImage, QLinearGradient,  # noqa: E402
                           QPainter, QPainterPath, QPen, QPolygonF)
from PySide6.QtWidgets import QApplication  # noqa: E402
from clearshot import draw_icon  # noqa: E402

OUT_ROOT = ROOT / "store" / "papercut"
FPS = 30

# Paleta Editorial Paper-Cutout
BG_NAVY = "#1a253b"
BG_DARK = "#121a2b"
PAPER_CREAM = "#f3ede2"
PAPER_WARM = "#e8dfd0"
TAPE_ORANGE = "#ef6c2f"
GOLD_YELLOW = "#eab308"
RADAR_GREEN = "#22c55e"
WA_GREEN = "#25d366"
WA_DARK = "#152329"
ACCENT_PURPLE = "#7C4DFF"
ACCENT_CYAN = "#38bdf8"
INK_DARK = "#182235"

SCRIPTS = {
    "es": {
        "voice": "es-ES-AlvaroNeural",
        "rate": "+18%",
        "pitch": "+4Hz",
        "segments": [
            ("intro", "¿Capturas borrosas en Windows matando tu flow? ¡Llegó FizzShot!"),
            ("annotate", "Anota webs, pixela secretos, listo en un segundo exacto."),
            ("social", "Fondo bonito de un clic y tus posts en WhatsApp e Instagram brillan."),
            ("pin", "Fija datos bancarios arriba, olvida el baile del Alt Tab."),
            ("ocr", "Saca texto de YouTube o PDFs offline con magia de OCR IA."),
            ("outro", "Gratis en Microsoft Store, sin cuentas, sin excusas."),
        ],
    },
    "en": {
        "voice": "en-US-EmmaMultilingualNeural",
        "rate": "+18%",
        "pitch": "+5Hz",
        "segments": [
            ("intro", "Blurry Windows screenshots ruining your vibe? Enter FizzShot!"),
            ("annotate", "Annotate pages, blur secrets, done in one second flat."),
            ("social", "One-click Beautifier makes WhatsApp and Insta posts pop instantly."),
            ("pin", "Pin bank details on top, ditch the Alt Tab dance forever."),
            ("ocr", "Grab text from YouTube or PDFs offline with AI OCR magic."),
            ("outro", "Free on Microsoft Store, zero accounts, zero excuses."),
        ],
    },
}


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def make_paper_bg(w: int, h: int) -> QImage:
    """Precalcula el fondo azul marino texturizado con grano de papel + foco cónico."""
    img = QImage(w, h, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)

    # Gradiente azul marino editorial
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0.0, QColor("#1e2b45"))
    g.setColorAt(0.55, QColor("#19243a"))
    g.setColorAt(1.0, QColor("#121a2b"))
    p.fillRect(0, 0, w, h, g)

    # Rayas verticales ultra sutiles tipo papel tapiz vintage (como el referente)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 5))
    stripe_w = max(28, w // 36)
    for x in range(0, w, stripe_w * 2):
        p.drawRect(x, 0, stripe_w, h)

    # Foco de luz cónico desde arriba (spotlight característico)
    cone = QPolygonF([
        QPointF(w * 0.42, 0),
        QPointF(w * 0.58, 0),
        QPointF(w * 0.92, h * 0.88),
        QPointF(w * 0.08, h * 0.88),
    ])
    sg = QLinearGradient(w * 0.5, 0, w * 0.5, h * 0.88)
    sg.setColorAt(0.0, QColor(255, 248, 225, 42))
    sg.setColorAt(0.45, QColor(255, 248, 225, 16))
    sg.setColorAt(1.0, QColor(255, 248, 225, 0))
    p.setBrush(sg)
    p.drawPolygon(cone)

    # Grano de papel sutil (puntos deterministas)
    rng = random.Random(42)
    for _ in range(int((w * h) / 260)):
        gx = rng.randint(0, w - 1)
        gy = rng.randint(0, h - 1)
        a = rng.randint(6, 18)
        p.setPen(QColor(255, 255, 255, a) if rng.random() > 0.5 else QColor(0, 0, 0, a))
        p.drawPoint(gx, gy)

    p.end()
    return img


def draw_paper_tag(p: QPainter, cx: float, cy: float, text: str, bg: str = PAPER_CREAM,
                   fg: str = INK_DARK, angle: float = -2.0, font_pt: int = 20, pad_x: int = 22, pad_y: int = 10):
    """Dibuja una etiqueta estilo recorte de papel ligeramente inclinada con sombra."""
    p.save()
    p.translate(cx, cy)
    p.rotate(angle)
    f = QFont("Segoe UI", font_pt)
    f.setBold(True)
    p.setFont(f)
    fm = p.fontMetrics()
    tw = fm.horizontalAdvance(text)
    th = fm.height()
    r = QRectF(-(tw / 2 + pad_x), -(th / 2 + pad_y), tw + pad_x * 2, th + pad_y * 2)

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 75))
    p.drawRoundedRect(r.translated(4, 6), 5, 5)

    p.setBrush(QColor(bg))
    p.drawRoundedRect(r, 5, 5)

    p.setPen(QColor(fg))
    p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)
    p.restore()


def draw_cartoon_arm(p: QPainter, x: float, y: float, angle: float = 0.0, scale: float = 1.0):
    """Brazo minimalista paper-cutout entrando desde abajo (como en el referente)."""
    p.save()
    p.translate(x, y)
    p.rotate(angle)
    p.scale(scale, scale)
    p.setPen(Qt.PenStyle.NoPen)
    # Manga azul grisáceo
    p.setBrush(QColor("#526582"))
    p.drawRoundedRect(QRectF(-26, 40, 52, 260), 10, 10)
    # Puño crema
    p.setBrush(QColor(PAPER_CREAM))
    p.drawRoundedRect(QRectF(-28, 22, 56, 22), 4, 4)
    # Mano piel cálida
    p.setBrush(QColor("#f2c7a5"))
    p.drawRoundedRect(QRectF(-22, -26, 44, 52), 14, 14)
    # Dedo índice señalando arriba
    p.drawRoundedRect(QRectF(-8, -58, 16, 42), 8, 8)
    p.restore()


def draw_scene_intro(p: QPainter, cx: float, cy: float, sc: float, prog: float, is_en: bool):
    """Escena 1: Monitor retro + brazos entrando desde abajo pulsando Impr Pant."""
    e = ease_out_back(min(1.0, prog * 2.2))
    arm_e = ease_out_cubic(min(1.0, max(0.0, (prog - 0.15) * 2.0)))

    p.save()
    p.translate(cx, cy)
    p.scale(sc, sc)

    # Etiqueta superior inclinada
    draw_paper_tag(p, 0, -290, "WINDOWS 11 / 10", PAPER_CREAM, INK_DARK, -2.5, 18)

    # Monitor retro paper-cutout
    p.save()
    p.scale(e, e)
    mon = QRectF(-220, -210, 440, 310)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 90))
    p.drawRoundedRect(mon.translated(10, 14), 24, 24)
    p.setBrush(QColor(PAPER_WARM))
    p.drawRoundedRect(mon, 24, 24)

    # Pantalla interna oscura
    scr = QRectF(-192, -182, 384, 232)
    p.setBrush(QColor("#1c313a"))
    p.drawRoundedRect(scr, 14, 14)

    # Logo FizzShot nítido apareciendo en pantalla
    p.drawPixmap(-48, -124, draw_icon(96))
    ft = QFont("Segoe UI", 22)
    ft.setBold(True)
    p.setFont(ft)
    p.setPen(QColor(PAPER_CREAM))
    p.drawText(QRectF(-170, -10, 340, 40), Qt.AlignmentFlag.AlignCenter, "FizzShot")

    # 3 puntitos del monitor abajo derecha
    for i in range(3):
        p.setBrush(QColor("#8c99ad"))
        p.drawEllipse(QPointF(140 + i * 18, 76), 5, 5)
    p.restore()

    # Tecla 'Impr Pant' / 'PrintScreen' abajo + brazo pulsándola
    key_y = 175
    press_offset = 10 * math.sin(max(0.0, prog - 0.45) * 14.0) if prog > 0.45 else 0.0
    key_r = QRectF(-125, key_y + press_offset, 250, 72)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#b84b1b"))
    p.drawRoundedRect(QRectF(-125, key_y + 10, 250, 72), 14, 14)
    p.setBrush(QColor(TAPE_ORANGE))
    p.drawRoundedRect(key_r, 14, 14)
    fk = QFont("Segoe UI", 20)
    fk.setBold(True)
    p.setFont(fk)
    p.setPen(QColor("white"))
    p.drawText(key_r, Qt.AlignmentFlag.AlignCenter, "PrintScreen" if is_en else "Impr Pant")

    # Brazo entrando desde abajo
    draw_cartoon_arm(p, 35, 420 - 150 * arm_e + press_offset, -12, 1.05)
    p.restore()


def draw_scene_annotate(p: QPainter, cx: float, cy: float, sc: float, prog: float, is_en: bool):
    """Escena 2: Página web crema + flecha naranja + pixelado vivo sobre correo/tarjeta."""
    e = ease_out_back(min(1.0, prog * 2.4))
    blur_p = ease_out_cubic(min(1.0, max(0.0, (prog - 0.25) * 2.2)))

    p.save()
    p.translate(cx, cy)
    p.scale(sc, sc)

    draw_paper_tag(p, -150, -280, "1 SECOND" if is_en else "1 SEGUNDO", GOLD_YELLOW, INK_DARK, -4.0, 18)

    # Hoja/página web en papel crema
    p.save()
    p.scale(e, e)
    card = QRectF(-250, -210, 500, 390)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 90))
    p.drawRoundedRect(card.translated(10, 14), 16, 16)
    p.setBrush(QColor(PAPER_CREAM))
    p.drawRoundedRect(card, 16, 16)

    # Barra superior del navegador
    p.setBrush(QColor("#d6ccbc"))
    p.drawRoundedRect(QRectF(-250, -210, 500, 46), 16, 16)
    p.drawRect(QRectF(-250, -184, 500, 20))
    for i, c in enumerate(("#ef4444", "#eab308", "#22c55e")):
        p.setBrush(QColor(c))
        p.drawEllipse(QPointF(-220 + i * 22, -187), 6, 6)

    # Contenido de reserva
    fh = QFont("Segoe UI", 20)
    fh.setBold(True)
    p.setFont(fh)
    p.setPen(QColor(INK_DARK))
    p.drawText(QRectF(-215, -142, 430, 36), Qt.AlignmentFlag.AlignVCenter,
               "Order #8492 · $349.00" if is_en else "Reserva #8492 · $349.00")

    # Líneas simuladas + datos privados
    fl = QFont("Consolas", 15)
    p.setFont(fl)
    p.setPen(QColor("#475569"))
    p.drawText(QRectF(-215, -80, 430, 32), Qt.AlignmentFlag.AlignVCenter, "Email: sofia.92@gmail.com")
    p.drawText(QRectF(-215, -30, 430, 32), Qt.AlignmentFlag.AlignVCenter, "VISA:  4532 •••• •••• 4829")

    # Bloques mosaico de pixelado deslizándose en vivo sobre los datos privados
    mosaic_w = 340 * blur_p
    if mosaic_w > 6:
        cols = int(mosaic_w // 22)
        shades = ("#94a3b8", "#64748b", "#cbd5e1", "#475569", "#b0bec5")
        for r_i in range(4):
            for c_i in range(cols):
                p.setBrush(QColor(shades[(r_i * 3 + c_i * 7) % len(shades)]))
                p.drawRect(QRectF(-135 + c_i * 22, -84 + r_i * 22, 22, 22))

    # Flecha naranja animada señalando el precio + círculo paso 1
    if prog > 0.2:
        ae = ease_out_back(min(1.0, (prog - 0.2) * 3.0))
        p.setPen(QPen(QColor(TAPE_ORANGE), 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(140, 80), QPointF(140 - 70 * ae, -100 + 180 * (1 - ae)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ACCENT_PURPLE))
        p.drawEllipse(QPointF(185, -125), 24 * ae, 24 * ae)
        p.setPen(QColor("white"))
        p.setFont(fh)
        p.drawText(QRectF(160, -148, 50, 46), Qt.AlignmentFlag.AlignCenter, "1")

    # Etiqueta naranja de pixelado
    draw_paper_tag(p, 0, 118, "PRIVATE DATA HIDDEN" if is_en else "DATOS PIXELADOS",
                   TAPE_ORANGE, "white", 2.0, 16)
    p.restore()
    p.restore()


def draw_scene_social(p: QPainter, cx: float, cy: float, sc: float, prog: float, is_en: bool):
    """Escena 3: Tarjeta Instagram cayendo en marco Beautifier + burbuja WhatsApp."""
    e1 = ease_out_back(min(1.0, prog * 2.2))
    e2 = ease_out_back(min(1.0, max(0.0, (prog - 0.30) * 2.5)))

    p.save()
    p.translate(cx, cy)
    p.scale(sc, sc)

    draw_paper_tag(p, 130, -285, "1-CLICK BEAUTIFIER" if is_en else "FONDO BONITO",
                   TAPE_ORANGE, "white", 3.0, 17)

    # Marco degradado Beautifier
    p.save()
    p.rotate(-3.0 * e1)
    p.scale(e1, e1)
    frame = QRectF(-230, -210, 420, 340)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 95))
    p.drawRoundedRect(frame.translated(10, 14), 22, 22)
    bg = QLinearGradient(frame.topLeft(), frame.bottomRight())
    bg.setColorAt(0.0, QColor("#ff512f"))
    bg.setColorAt(0.55, QColor("#dd2476"))
    bg.setColorAt(1.0, QColor("#7C4DFF"))
    p.setBrush(bg)
    p.drawRoundedRect(frame, 22, 22)

    # Tarjeta estilo Instagram adentro
    ig = frame.adjusted(26, 26, -26, -26)
    p.setBrush(QColor(PAPER_CREAM))
    p.drawRoundedRect(ig, 14, 14)
    p.setBrush(QColor("#dd2a7b"))
    p.drawEllipse(QPointF(ig.x() + 30, ig.y() + 28), 14, 14)
    fn = QFont("Segoe UI", 14)
    fn.setBold(True)
    p.setFont(fn)
    p.setPen(QColor(INK_DARK))
    p.drawText(QRectF(ig.x() + 54, ig.y() + 14, 240, 28), Qt.AlignmentFlag.AlignVCenter, "instagram · post")

    inner = ig.adjusted(18, 54, -18, -46)
    p.setBrush(QColor("#1e293b"))
    p.drawRoundedRect(inner, 10, 10)
    p.setPen(QColor("white"))
    ft = QFont("Segoe UI", 19)
    ft.setBold(True)
    p.setFont(ft)
    p.drawText(inner, Qt.AlignmentFlag.AlignCenter,
               "100% Lossless\nPNG Quality ✨" if is_en else "Calidad 100%\nSin Pérdida ✨")
    p.restore()

    # Burbuja de WhatsApp entrando desde abajo derecha
    if e2 > 0.01:
        p.save()
        p.translate(105, 165)
        p.rotate(2.5)
        p.scale(e2, e2)
        wa = QRectF(-185, -55, 370, 110)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawRoundedRect(wa.translated(6, 8), 18, 18)
        p.setBrush(QColor("#005c4b"))
        p.drawRoundedRect(wa, 18, 18)
        p.setBrush(QColor(WA_GREEN))
        p.drawEllipse(QPointF(-145, 0), 22, 22)
        p.setPen(QColor("white"))
        fw = QFont("Segoe UI", 16)
        fw.setBold(True)
        p.setFont(fw)
        p.drawText(QRectF(-108, -32, 270, 34), Qt.AlignmentFlag.AlignVCenter, "WhatsApp · Ctrl+V")
        p.setFont(QFont("Segoe UI", 14))
        p.setPen(QColor("#a7f3d0"))
        p.drawText(QRectF(-108, 4, 270, 30), Qt.AlignmentFlag.AlignVCenter,
                   "Sent crystal clear ✓✓" if is_en else "Enviado súper nítido ✓✓")
        p.restore()
    p.restore()


def draw_scene_pin(p: QPainter, cx: float, cy: float, sc: float, prog: float, is_en: bool):
    """Escena 4: Formulario bancario + nota WhatsApp fijada encima con chincheta naranja."""
    e1 = ease_out_cubic(min(1.0, prog * 2.5))
    pin_drop = ease_out_back(min(1.0, max(0.0, (prog - 0.25) * 2.4)))

    p.save()
    p.translate(cx, cy)
    p.scale(sc, sc)

    # Formulario bancario detrás
    form = QRectF(-250, -200, 400, 380)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 80))
    p.drawRoundedRect(form.translated(8, 12), 14, 14)
    p.setBrush(QColor(PAPER_CREAM))
    p.drawRoundedRect(form, 14, 14)
    fh = QFont("Segoe UI", 18)
    fh.setBold(True)
    p.setFont(fh)
    p.setPen(QColor(INK_DARK))
    p.drawText(QRectF(-220, -172, 340, 36), Qt.AlignmentFlag.AlignVCenter,
               "Bank Transfer" if is_en else "Transferencia")
    for i in range(3):
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(QColor("#cbd5e1"), 2))
        p.drawRoundedRect(QRectF(-220, -112 + i * 74, 340, 48), 8, 8)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#2563eb"))
    p.drawRoundedRect(QRectF(-220, 114, 180, 44), 8, 8)

    # Tarjeta fijada (WhatsApp) flotando encima con chincheta
    if pin_drop > 0.01:
        p.save()
        p.translate(85, -10 - 110 * (1.0 - pin_drop))
        p.rotate(3.5)
        note = QRectF(-175, -125, 350, 250)
        p.setBrush(QColor(0, 0, 0, 120))
        p.drawRoundedRect(note.translated(12, 16), 14, 14)
        p.setBrush(QColor(WA_DARK))
        p.setPen(QPen(QColor(ACCENT_PURPLE), 5))
        p.drawRoundedRect(note, 14, 14)

        p.setPen(QColor(WA_GREEN))
        p.setFont(fh)
        p.drawText(QRectF(-148, -95, 296, 32), Qt.AlignmentFlag.AlignVCenter, "WhatsApp · Pin (F)")
        p.setPen(QColor(PAPER_CREAM))
        p.setFont(QFont("Consolas", 15))
        p.drawText(QRectF(-148, -44, 296, 130),
                   "Acc: 4029-8812-0041\nName: Carlos M.\nRef: Invoice #204"
                   if is_en else
                   "Cta: 4029-8812-0041\nTitular: Carlos M.\nRef: Factura #204")

        # Chincheta física naranja arriba al centro
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#9a3412"))
        p.drawEllipse(QPointF(2, -122), 20, 20)
        p.setBrush(QColor(TAPE_ORANGE))
        p.drawEllipse(QPointF(0, -128), 20, 20)
        p.setBrush(QColor("#fed7aa"))
        p.drawEllipse(QPointF(-5, -133), 6, 6)
        p.restore()

    draw_paper_tag(p, -95, -265, "BYE ALT+TAB" if is_en else "ADIÓS ALT+TAB",
                   TAPE_ORANGE, "white", -3.0, 18)
    p.restore()


def draw_scene_ocr(p: QPainter, cx: float, cy: float, sc: float, prog: float, is_en: bool):
    """Escena 5: Radar verde escaneando un video + tiras de texto saliendo al portapapeles."""
    e = ease_out_back(min(1.0, prog * 2.2))

    p.save()
    p.translate(cx, cy)
    p.scale(sc, sc)

    draw_paper_tag(p, 0, -295, "100% OFFLINE AI OCR" if is_en else "OCR IA SIN INTERNET",
                   PAPER_CREAM, INK_DARK, -2.0, 18)

    # Radar circular verde (guiño directo al video de referencia!)
    p.save()
    p.translate(-60, -40)
    p.scale(e, e)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 95))
    p.drawEllipse(QPointF(8, 12), 188, 188)
    p.setBrush(QColor(PAPER_CREAM))
    p.drawEllipse(QPointF(0, 0), 188, 188)
    p.setBrush(QColor("#143326"))
    p.drawEllipse(QPointF(0, 0), 168, 168)

    # Anillos y cruceta del radar
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(34, 197, 94, 90), 2))
    p.drawEllipse(QPointF(0, 0), 112, 112)
    p.drawEllipse(QPointF(0, 0), 56, 56)
    p.drawLine(-168, 0, 168, 0)
    p.drawLine(0, -168, 0, 168)

    # Haz giratorio del radar
    sweep_deg = prog * 360.0 * 1.4
    p.save()
    p.rotate(sweep_deg)
    cone = QPolygonF([QPointF(0, 0), QPointF(0, -166), QPointF(105, -130)])
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(34, 197, 94, 75))
    p.drawPolygon(cone)
    p.setPen(QPen(QColor("#4ade80"), 4))
    p.drawLine(0, 0, 0, -166)
    p.restore()

    # Texto detectado dentro del radar
    fc = QFont("Consolas", 15)
    fc.setBold(True)
    p.setFont(fc)
    p.setPen(QColor("#bbf7d0"))
    p.drawText(QRectF(-135, -36, 270, 72), Qt.AlignmentFlag.AlignCenter,
               "Wi-Fi: Studio_5G\nPass: Fizz#2026!")
    p.restore()

    # Tarjeta de texto copiado saliendo hacia la derecha
    if prog > 0.30:
        ce = ease_out_back(min(1.0, (prog - 0.30) * 2.6))
        p.save()
        p.translate(145, 95)
        p.rotate(3.0)
        p.scale(ce, ce)
        pad = QRectF(-155, -80, 310, 160)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 95))
        p.drawRoundedRect(pad.translated(8, 10), 12, 12)
        p.setBrush(QColor(PAPER_CREAM))
        p.drawRoundedRect(pad, 12, 12)
        p.setBrush(QColor(RADAR_GREEN))
        p.drawRoundedRect(QRectF(-135, 22, 270, 42), 8, 8)
        p.setPen(QColor(INK_DARK))
        p.setFont(QFont("Consolas", 14))
        p.drawText(QRectF(-135, -62, 270, 72), Qt.AlignmentFlag.AlignVCenter,
                   "Studio_5G\nFizz#2026!")
        p.setPen(QColor("white"))
        fb = QFont("Segoe UI", 14)
        fb.setBold(True)
        p.setFont(fb)
        p.drawText(QRectF(-135, 22, 270, 42), Qt.AlignmentFlag.AlignCenter,
                   "✓ Copied (Key O)" if is_en else "✓ Copiado (Tecla O)")
        p.restore()
    p.restore()


def draw_scene_outro(p: QPainter, cx: float, cy: float, sc: float, prog: float, is_en: bool):
    """Escena 6: Logo FizzShot + cinta crema GRATIS SIN CUENTA + cinta naranja Microsoft Store."""
    e = ease_out_back(min(1.0, prog * 2.4))
    e2 = ease_out_back(min(1.0, max(0.0, (prog - 0.20) * 2.6)))

    p.save()
    p.translate(cx, cy)
    p.scale(sc, sc)

    # Logo central
    p.save()
    p.scale(e, e)
    p.drawPixmap(-95, -260, draw_icon(190))
    p.restore()

    ft = QFont("Segoe UI", 42)
    ft.setBold(True)
    p.setFont(ft)
    p.setPen(QColor(PAPER_CREAM))
    p.drawText(QRectF(-340, -52, 680, 64), Qt.AlignmentFlag.AlignCenter, "FizzShot")

    if e2 > 0.01:
        p.save()
        p.scale(e2, e2)
        draw_paper_tag(p, 0, 52,
                       "FREE · NO ACCOUNT NEEDED" if is_en else "GRATIS · SIN CUENTA",
                       PAPER_CREAM, INK_DARK, -2.0, 22, 28, 12)
        draw_paper_tag(p, 0, 140, "Microsoft Store", TAPE_ORANGE, "white", 2.2, 26, 36, 14)
        p.restore()
    p.restore()


def draw_waveform(p: QPainter, w: int, h: int, t: float, speaking: bool):
    """Pequeño visualizador de ondas de audio estilo referente en el borde inferior."""
    bars = 19
    bw = 6
    gap = 7
    total_w = bars * bw + (bars - 1) * gap
    sx = (w - total_w) / 2
    by = h - 46
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(bars):
        dist = abs(i - bars // 2) / (bars / 2)
        amp = (0.35 + 0.65 * abs(math.sin(t * 11.0 + i * 0.9))) if speaking else 0.16
        bh = max(6.0, 32.0 * amp * (1.15 - 0.7 * dist))
        p.setBrush(QColor(PAPER_CREAM) if i % 2 == 0 else QColor(ACCENT_CYAN))
        p.drawRoundedRect(QRectF(sx + i * (bw + gap), by - bh / 2, bw, bh), 3, 3)


def build_subtitle_groups(words: list[dict], segments: list[tuple[str, str]]) -> list[list[dict]]:
    """Agrupa las palabras respetando estrictamente signos de puntuación (comas, puntos,
    interrogación, exclamación) para nunca cortar una frase a la mitad."""
    import re
    if not words:
        return []
    # Construye los tokens originales con puntuación por cláusula natural
    clauses: list[list[str]] = []
    for _, seg_txt in segments:
        # Divide por pausas naturales manteniendo la puntuación pegada a la palabra final
        parts = [p.strip() for p in re.split(r"(?<=[,.?!—;:])\s+", seg_txt.strip()) if p.strip()]
        for part in parts:
            toks = part.split()
            # Si una cláusula supera 4 palabras, pártela equilibradamente (ej. 6 -> 3+3, 5 -> 3+2)
            while len(toks) > 4:
                split_at = 3 if len(toks) in (5, 6) else 4
                clauses.append(toks[:split_at])
                toks = toks[split_at:]
            if toks:
                clauses.append(toks)

    # Alinea los timestamps de edge_tts (palabras limpias) a cada cláusula puntuada
    groups: list[list[dict]] = []
    wi = 0
    total_w = len(words)
    for cl in clauses:
        grp = []
        for display_tok in cl:
            if wi < total_w:
                w = words[wi]
                grp.append({"word": display_tok, "start": w["start"], "end": w["end"]})
                wi += 1
            elif grp:
                grp.append({"word": display_tok, "start": grp[-1]["end"], "end": grp[-1]["end"] + 0.15})
        if grp:
            groups.append(grp)
    # Cualquier palabra sobrante al final
    if wi < total_w:
        tail = [{"word": w["word"], "start": w["start"], "end": w["end"]} for w in words[wi:]]
        if tail:
            groups.append(tail)
    return groups


def draw_papercut_subtitles(p: QPainter, w: int, h: int, groups: list[list[dict]], t: float, is_vert: bool):
    """Subtítulos compactos tipo recorte de papel crema + palabra activa en cinta naranja,
    respetando cortes de puntuación y cláusulas naturales."""
    if not groups:
        return
    active_g_idx = -1
    active_w_idx = -1
    for gi, grp in enumerate(groups):
        g_start = grp[0]["start"] - 0.04
        g_end = grp[-1]["end"] + 0.14
        if g_start <= t <= g_end:
            active_g_idx = gi
            for wi, wd in enumerate(grp):
                if wd["start"] - 0.04 <= t <= wd["end"] + 0.12:
                    active_w_idx = wi
                    break
            if active_w_idx < 0:
                active_w_idx = len(grp) - 1
            break
    if active_g_idx < 0:
        return

    group = groups[active_g_idx]
    font_pt = 22 if is_vert else 23
    f = QFont("Segoe UI", font_pt)
    f.setBold(True)
    p.setFont(f)
    fm = p.fontMetrics()

    full_str = " ".join(x["word"] for x in group)
    tw = fm.horizontalAdvance(full_str)
    th = fm.height()
    y_pos = h - (180 if is_vert else 120)

    p.save()
    p.translate(w / 2, y_pos)
    p.rotate(-1.3 if active_g_idx % 2 == 0 else 1.3)
    bg_r = QRectF(-(tw / 2 + 22), -(th / 2 + 9), tw + 44, th + 18)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 85))
    p.drawRoundedRect(bg_r.translated(4, 5), 6, 6)
    p.setBrush(QColor(PAPER_CREAM))
    p.drawRoundedRect(bg_r, 6, 6)

    cx = -tw / 2
    space_w = fm.horizontalAdvance(" ")
    for idx_in_g, wd in enumerate(group):
        txt = wd["word"]
        w_px = fm.horizontalAdvance(txt)
        is_act = (idx_in_g == active_w_idx)
        if is_act:
            hi_r = QRectF(cx - 7, -(th / 2 + 5), w_px + 14, th + 10)
            p.setBrush(QColor(TAPE_ORANGE))
            p.drawRoundedRect(hi_r, 5, 5)
            p.setPen(QColor("white"))
        else:
            p.setPen(QColor(INK_DARK))
        p.drawText(QRectF(cx, -th / 2, w_px + 2, th), Qt.AlignmentFlag.AlignVCenter, txt)
        p.setPen(Qt.PenStyle.NoPen)
        cx += w_px + space_w
    p.restore()


def build_meta_from_external_voice(lang: str, voice_file: Path) -> dict:
    """Genera timestamps alineados a pausas reales y duración exacta de un MP3/WAV externo
    (por ejemplo de ElevenLabs o grabación propia) + sintetiza el beat 122 BPM exacto."""
    import subprocess
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    # Convierte a WAV mono 16kHz temporal para medir duración y envolvente de voz
    tmp_wav = OUT_ROOT / f"_ext_{lang}.wav"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-i", str(voice_file), "-ac", "1", "-ar", "16000", str(tmp_wav)],
        check=True,
    )
    with wave.open(str(tmp_wav), "rb") as wf:
        sr = wf.getframerate()
        n = wf.getnframes()
        raw = wf.readframes(n)
    samples = struct.unpack(f"<{n}h", raw)
    voice_dur = n / sr

    # Encuentra inicio/fin real del habla (ignora silencio inicial/final)
    win = int(sr * 0.03)  # ventanas de 30ms
    energies = []
    for i in range(0, len(samples), win):
        chunk = samples[i:i + win]
        if not chunk:
            continue
        rms = math.sqrt(sum(s * s for s in chunk) / len(chunk)) / 32768.0
        energies.append(rms)
    thr = max(0.015, (max(energies) if energies else 0.1) * 0.08)
    first_i = next((i for i, e in enumerate(energies) if e > thr), 0)
    last_i = next((i for i in range(len(energies) - 1, -1, -1) if energies[i] > thr), len(energies) - 1)
    speech_start = max(0.0, first_i * 0.03)
    speech_end = min(voice_dur, (last_i + 1) * 0.03)
    speech_span = max(1.0, speech_end - speech_start)

    cfg = SCRIPTS[lang]
    # Pondera tiempo por longitud de caracteres + pausas de puntuación
    seg_weights = []
    all_word_items = []
    for sid, txt in cfg["segments"]:
        toks = txt.split()
        w_list = []
        for tk in toks:
            bonus = 4.5 if tk[-1] in ".?!" else (2.5 if tk[-1] in ",;:" else 0.0)
            w_list.append(max(2.0, len(tk)) + bonus)
        seg_weights.append((sid, toks, w_list))
        for tk, wt in zip(toks, w_list):
            all_word_items.append((sid, tk, wt))

    total_wt = sum(wt for _, _, wt in all_word_items)
    words = []
    cur_t = speech_start
    cuts_map: dict[str, list[float]] = {}
    for sid, tk, wt in all_word_items:
        dur = speech_span * (wt / max(1.0, total_wt))
        st = cur_t
        en = cur_t + max(0.08, dur * 0.92)
        words.append({"word": tk, "start": st, "end": en})
        if sid not in cuts_map:
            cuts_map[sid] = [st, en]
        else:
            cuts_map[sid][1] = en
        cur_t += dur

    cuts = []
    for i, (sid, _, _) in enumerate(seg_weights):
        t0, t1 = cuts_map[sid]
        if i == 0:
            t0 = 0.0
        cuts.append({"id": sid, "start": t0, "end": t1})
    for i in range(len(cuts) - 1):
        cuts[i]["end"] = cuts[i + 1]["start"]
    total_dur = voice_dur + 1.0
    cuts[-1]["end"] = total_dur

    meta = {"duration": total_dur, "cuts": cuts, "words": words}
    (OUT_ROOT / f"_meta_{lang}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp_wav.unlink(missing_ok=True)

    # Copia el audio original al slot esperado y sintetiza el beat 122 BPM exacto
    import shutil
    shutil.copy2(voice_file, OUT_ROOT / f"_voice_{lang}.mp3")
    _synthesize_beat(OUT_ROOT / f"_beat_{lang}.wav", total_dur, [c["start"] for c in cuts[1:]])
    print(f"OK External Voice ({lang}): {len(words)} words, {total_dur:.2f}s <- {voice_file}")
    return meta


def _synthesize_beat(wav: Path, total_dur: float, cut_ts: list[float]):
    """Beat 122 BPM limpio + swoosh sutil en cortes."""
    sr = 48000
    n_samples = int(sr * (total_dur + 0.4))
    beat_dur = 60.0 / 122.0
    step_dur = beat_dur / 4.0
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63),
              (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    bass_n = [110.0, 87.31, 130.81, 98.0]
    seed = 987654
    buf = bytearray(n_samples * 4)
    for i in range(n_samples):
        t = i / sr
        bf = t / beat_dur
        bbar = bf % 4.0
        bfrac = bf % 1.0
        bar = int(bf // 4.0) % 4
        sfrac = (t / step_dur) % 1.0
        sidx = int(t / step_dur) % 16
        seed = (1103515245 * seed + 12345) & 0x7FFFFFFF
        noise = (seed / 0x3FFFFFFF) - 1.0

        kick = 0.48 * math.exp(-bfrac * 24.0) * math.sin(2 * math.pi * (140 * math.exp(-bfrac * 18) + 48) * bfrac * beat_dur) if bfrac < 0.18 else 0.0
        snare = 0.20 * math.exp(-(bbar - (1.0 if bbar < 2.0 else 3.0)) * 28.0) * noise if (1.0 <= bbar < 1.15 or 3.0 <= bbar < 3.15) else 0.0
        hat = 0.10 * math.exp(-sfrac * 22.0) * noise if (sidx in (2, 6, 10, 14) and sfrac < 0.35) else 0.0
        bass = 0.18 * math.sin(2 * math.pi * bass_n[bar] * t)
        c1, c2, c3 = chords[bar]
        pe = math.exp(-sfrac * 5.0) if sidx in (0, 3, 6, 10, 12) else 0.22
        ch = 0.075 * min(1.0, bfrac * 4.5) * pe * (math.sin(2 * math.pi * c1 * t) + math.sin(2 * math.pi * c2 * t) + math.sin(2 * math.pi * c3 * t))
        sfx = 0.0
        for ct in cut_ts:
            dt = t - ct
            if 0.0 <= dt < 0.12:
                sfx += 0.24 * math.exp(-dt * 32.0) * math.sin(2 * math.pi * (480 + dt * 2200) * dt)
        fade = min(1.0, t / 0.25) * (max(0.0, (total_dur - t) / 0.8) if t > total_dur - 0.8 else 1.0)
        v = max(-0.95, min(0.95, (kick + snare + hat + bass + ch + sfx) * fade))
        iv = int(v * 32767)
        struct.pack_into("<hh", buf, i * 4, iv, iv)
    with wave.open(str(wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(buf)


async def ensure_tts_and_beat(lang: str) -> dict:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    mp3 = OUT_ROOT / f"_voice_{lang}.mp3"
    meta_p = OUT_ROOT / f"_meta_{lang}.json"
    wav = OUT_ROOT / f"_beat_{lang}.wav"

    cfg = SCRIPTS[lang]
    full_text = " ".join(txt for _, txt in cfg["segments"])
    comm = edge_tts.Communicate(
        full_text,
        voice=cfg["voice"],
        rate=cfg["rate"],
        pitch=cfg["pitch"],
        volume="+15%",
        boundary="WordBoundary",
    )
    words = []
    with open(mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                st = chunk["offset"] / 10_000_000.0
                du = chunk["duration"] / 10_000_000.0
                words.append({"word": chunk["text"], "start": st, "end": st + max(0.08, du)})

    seg_wc = [len(txt.split()) for _, txt in cfg["segments"]]
    tot_t = sum(seg_wc)
    tot_a = len(words)
    cuts = []
    idx = 0
    for si, (sid, _) in enumerate(cfg["segments"]):
        end_i = tot_a if si == len(cfg["segments"]) - 1 else min(tot_a, max(idx + 1, idx + round(seg_wc[si] * tot_a / max(1, tot_t))))
        t0 = 0.0 if si == 0 else words[min(idx, tot_a - 1)]["start"]
        t1 = words[min(end_i - 1, tot_a - 1)]["end"] if words else 3.0
        cuts.append({"id": sid, "start": t0, "end": t1})
        idx = end_i
    for i in range(len(cuts) - 1):
        cuts[i]["end"] = cuts[i + 1]["start"]
    total_dur = (words[-1]["end"] if words else 18.0) + 1.1
    cuts[-1]["end"] = total_dur

    meta = {"duration": total_dur, "cuts": cuts, "words": words}
    meta_p.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    _synthesize_beat(wav, total_dur, [c["start"] for c in cuts[1:]])
    print(f"OK Audio ({lang}): {len(words)} words, {total_dur:.2f}s")
    return meta


def render_aspect(lang: str, aspect: str, meta: dict):
    is_en = (lang == "en")
    is_vert = (aspect == "9:16")
    w, h = (1080, 1920) if is_vert else (1920, 1080)
    tag = "9x16" if is_vert else "16x9"
    frames_dir = OUT_ROOT / f"_frames_{lang}_{tag}"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("*.jpg"):
        old.unlink()

    bg_img = make_paper_bg(w, h)
    cuts = meta["cuts"]
    words = meta["words"]
    groups = build_subtitle_groups(words, SCRIPTS[lang]["segments"])
    total_dur = meta["duration"]
    total_frames = int(math.ceil(total_dur * FPS))
    stage_cx = w / 2.0
    stage_cy = h * (0.45 if is_vert else 0.44)
    stage_sc = 1.42 if is_vert else 1.24

    draw_fn = {
        "intro": draw_scene_intro,
        "annotate": draw_scene_annotate,
        "social": draw_scene_social,
        "pin": draw_scene_pin,
        "ocr": draw_scene_ocr,
        "outro": draw_scene_outro,
    }

    frame = QImage(w, h, QImage.Format.Format_RGB32)
    for f in range(total_frames):
        t = f / FPS
        seg = cuts[-1]
        for c in cuts:
            if c["start"] <= t < c["end"]:
                seg = c
                break
        prog = min(1.0, max(0.0, (t - seg["start"]) / max(0.1, seg["end"] - seg["start"])))
        speaking = any(wd["start"] <= t <= wd["end"] + 0.08 for wd in words)

        p = QPainter(frame)
        p.setRenderHints(QPainter.RenderHint.Antialiasing |
                         QPainter.RenderHint.TextAntialiasing |
                         QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(0, 0, bg_img)
        draw_fn[seg["id"]](p, stage_cx, stage_cy, stage_sc, prog, is_en)
        draw_papercut_subtitles(p, w, h, groups, t, is_vert)
        draw_waveform(p, w, h, t, speaking)
        p.end()
        frame.save(str(frames_dir / f"frame_{f:04d}.jpg"), "JPG", 90)

    print(f"OK Frames ({lang} {aspect}): {total_frames} frames -> {frames_dir}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="es", choices=["es", "en"])
    ap.add_argument("--aspect", default="both", choices=["9:16", "16:9", "both"])
    ap.add_argument("--voice-file", default="", help="Ruta a MP3/WAV externo (ej. ElevenLabs)")
    args = ap.parse_args()

    app = QApplication(sys.argv[:1])
    if args.voice_file:
        meta = build_meta_from_external_voice(args.lang, Path(args.voice_file))
    else:
        meta = asyncio.run(ensure_tts_and_beat(args.lang))
    aspects = ["9:16", "16:9"] if args.aspect == "both" else [args.aspect]
    for asp in aspects:
        render_aspect(args.lang, asp, meta)


if __name__ == "__main__":
    main()
