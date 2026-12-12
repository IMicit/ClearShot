"""Genera los frames animados (1920x1080 @ 30fps, 18s) para el trailer promocional
de FizzShot en Microsoft Store (Inglés EN y Español ES).

Luego los frames se codifican a MP4 (H.264) con ffmpeg-skill/scripts/sequence.py.
"""
import math
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from clearshot import (ACCENT, QApplication, QColor, QFont, QImage,  # noqa: E402
                       QLinearGradient, QPainter, QPen, QPointF, QRectF, Qt,
                       draw_icon)

STORE_DIR = ROOT / "store"
SHOTS_DIR = STORE_DIR / "screenshots"
TRAILER_DIR = STORE_DIR / "trailer"

W, H = 1920, 1080
FPS = 30
TOTAL_SEC = 18.0
TOTAL_FRAMES = int(FPS * TOTAL_SEC)


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def draw_studio_bg(p: QPainter, phase: float):
    g = QLinearGradient(0, 0, W, H)
    g.setColorAt(0.0, QColor("#0b0f1c"))
    g.setColorAt(0.5, QColor("#15192e"))
    g.setColorAt(1.0, QColor("#0d1324"))
    p.fillRect(0, 0, W, H, g)
    # Brillo ambiental suave animado
    cx1 = W * (0.25 + 0.08 * math.sin(phase * 2.0))
    cy1 = H * (0.30 + 0.06 * math.cos(phase * 1.5))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(124, 77, 255, 28))
    p.drawEllipse(QPointF(cx1, cy1), 420, 420)
    cx2 = W * (0.78 - 0.07 * math.sin(phase * 1.7))
    cy2 = H * (0.72 + 0.05 * math.cos(phase * 1.3))
    p.setBrush(QColor(0, 194, 224, 22))
    p.drawEllipse(QPointF(cx2, cy2), 380, 380)


def draw_intro(p: QPainter, local_t: float, is_en: bool):
    draw_studio_bg(p, local_t)
    e = ease_out_cubic(local_t / 0.85)
    e2 = ease_out_cubic((local_t - 0.35) / 0.75)
    e3 = ease_out_cubic((local_t - 0.70) / 0.75)

    # Icono FizzShot con entrada elástica suave
    ico_size = int(160 * (0.75 + 0.25 * e))
    p.setOpacity(e)
    p.drawPixmap((W - ico_size) // 2, int(250 - 25 * (1.0 - e)), draw_icon(ico_size))

    # Título principal
    p.setOpacity(e2)
    ft = QFont("Segoe UI", 64)
    ft.setBold(True)
    p.setFont(ft)
    p.setPen(QColor("white"))
    p.drawText(QRectF(120, 445 + 24 * (1.0 - e2), W - 240, 100),
               Qt.AlignmentFlag.AlignCenter, "FizzShot — Screenshot & OCR")

    # Subtítulo
    p.setOpacity(e3)
    fs = QFont("Segoe UI", 28)
    p.setFont(fs)
    p.setPen(QColor("#38bdf8"))
    sub = ("Fast, 100% Lossless Screenshots · Annotate · Pin · Offline AI OCR"
           if is_en else
           "Capturas 100% Sin Pérdida · Anota · Fija en Pantalla · OCR IA Offline")
    p.drawText(QRectF(120, 565 + 20 * (1.0 - e3), W - 240, 64),
               Qt.AlignmentFlag.AlignCenter, sub)

    # Pills de propuesta de valor
    chips = (["Windows 11 / 10", "0% Idle CPU", "100% Private & Offline"]
             if is_en else
             ["Windows 11 / 10", "0% CPU en Reposo", "100% Privado y Local"])
    cw, gap = 290, 26
    total_w = len(chips) * cw + (len(chips) - 1) * gap
    sx = (W - total_w) / 2
    fc = QFont("Segoe UI", 16)
    fc.setBold(True)
    p.setFont(fc)
    for i, label in enumerate(chips):
        r = QRectF(sx + i * (cw + gap), 680 + 18 * (1.0 - e3), cw, 54)
        p.setBrush(QColor(255, 255, 255, 18))
        p.setPen(QPen(QColor(124, 77, 255, 140), 1.5))
        p.drawRoundedRect(r, 27, 27)
        p.setPen(QColor("#e2e8f0"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, label)
    p.setOpacity(1.0)


def draw_scene(p: QPainter, img: QImage, progress: float, caption: str, step_num: int):
    """Dibuja una escena real-world con zoom Ken Burns suave y barra de progreso inferior."""
    scale = 1.0 + 0.038 * ease_in_out(progress)
    sw = int(W * scale)
    sh = int(H * scale)
    ox = (W - sw) // 2
    oy = (H - sh) // 2
    p.drawImage(QRectF(ox, oy, sw, sh), img, QRectF(0, 0, img.width(), img.height()))

    # Pill discreto abajo con el número de escena y mensaje
    pill_e = ease_out_cubic(progress / 0.18)
    pill_w = 880
    pill = QRectF((W - pill_w) / 2, H - 102 + 24 * (1.0 - pill_e), pill_w, 52)
    p.setOpacity(0.95 * pill_e)
    p.setPen(QPen(QColor(124, 77, 255, 170), 2))
    p.setBrush(QColor(14, 17, 26, 232))
    p.drawRoundedRect(pill, 26, 26)
    fp = QFont("Segoe UI", 16)
    fp.setBold(True)
    p.setFont(fp)
    p.setPen(QColor("white"))
    p.drawText(pill, Qt.AlignmentFlag.AlignCenter, f"{step_num} / 4   ·   {caption}")
    p.setOpacity(1.0)


def draw_outro(p: QPainter, local_t: float, is_en: bool):
    draw_studio_bg(p, local_t + 3.0)
    e = ease_out_cubic(local_t / 0.70)
    e2 = ease_out_cubic((local_t - 0.25) / 0.70)

    p.setOpacity(e)
    p.drawPixmap((W - 140) // 2, 190, draw_icon(140))

    ft = QFont("Segoe UI", 58)
    ft.setBold(True)
    p.setFont(ft)
    p.setPen(QColor("white"))
    p.drawText(QRectF(120, 360, W - 240, 90), Qt.AlignmentFlag.AlignCenter,
               "FizzShot — Screenshot & OCR")

    p.setOpacity(e2)
    fs = QFont("Segoe UI", 28)
    fs.setBold(True)
    p.setFont(fs)
    p.setPen(QColor("#38bdf8"))
    offer = ("7-Day Free Trial  ·  Then Only $0.99 One-Time"
             if is_en else
             "Prueba Gratis 7 Días  ·  Luego Solo $0.99 USD Pago Único")
    p.drawText(QRectF(120, 470, W - 240, 60), Qt.AlignmentFlag.AlignCenter, offer)

    # Botón CTA Microsoft Store
    cta = QRectF((W - 520) / 2, 575, 520, 86)
    cg = QLinearGradient(cta.left(), cta.top(), cta.right(), cta.bottom())
    cg.setColorAt(0.0, QColor("#7C4DFF"))
    cg.setColorAt(1.0, QColor("#00C2E0"))
    p.setBrush(cg)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(cta, 43, 43)
    fc = QFont("Segoe UI", 24)
    fc.setBold(True)
    p.setFont(fc)
    p.setPen(QColor("white"))
    p.drawText(cta, Qt.AlignmentFlag.AlignCenter,
               "Get it on Microsoft Store" if is_en else "Descárgalo en Microsoft Store")

    fn = QFont("Segoe UI", 18)
    p.setFont(fn)
    p.setPen(QColor("#94a3b8"))
    p.drawText(QRectF(120, 700, W - 240, 46), Qt.AlignmentFlag.AlignCenter,
               "No ads · No subscriptions · 100% Private & Offline"
               if is_en else
               "Sin anuncios · Sin suscripciones · 100% Privado y Sin Internet")
    p.setOpacity(1.0)


def render_frames(lang: str) -> Path:
    is_en = (lang == "en")
    frames_dir = TRAILER_DIR / f"_frames_{lang}"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)

    shot_dir = (SHOTS_DIR / "en-us") if is_en else SHOTS_DIR
    files = ([
        ("01_capture_and_annotate.png", "Annotate Webpages & Blur Private Info Instantly"),
        ("02_beautifier_mode.png", "1-Click Beautifier Ready for WhatsApp & Instagram"),
        ("03_pin_to_screen.png", "Pin WhatsApp Messages Always on Top — No Alt+Tab"),
        ("04_offline_ai_ocr.png", "Copy Text From YouTube, Instagram & PDFs Offline"),
    ] if is_en else [
        ("01_captura_y_anotaciones.png", "Anota Páginas Web y Pixela Datos Privados"),
        ("02_modo_fondo_bonito.png", "Modo Fondo Bonito Listo para WhatsApp e Instagram"),
        ("03_pin_y_ocr_offline.png", "Fija Mensajes de WhatsApp Encima — Sin Alt+Tab"),
        ("04_ocr_ia_offline.png", "Copia Texto de YouTube, Instagram y PDFs Offline"),
    ])
    scenes = [(QImage(str(shot_dir / fn)), cap) for fn, cap in files]

    # Timeline (18.0s total):
    # [0.0..2.5] Intro
    # [2.5..5.8] Scene 1 (3.3s)
    # [5.8..9.1] Scene 2 (3.3s)
    # [9.1..12.4] Scene 3 (3.3s)
    # [12.4..15.6] Scene 4 (3.2s)
    # [15.6..18.0] Outro (2.4s)
    cuts = [0.0, 2.5, 5.8, 9.1, 12.4, 15.6, 18.0]
    xfade = 0.40  # crossfade suave de 0.4s entre bloques

    def draw_block(p: QPainter, block_idx: int, t: float):
        t0, t1 = cuts[block_idx], cuts[block_idx + 1]
        dur = max(0.01, t1 - t0)
        local_t = max(0.0, t - t0)
        prog = max(0.0, min(1.0, local_t / dur))
        if block_idx == 0:
            draw_intro(p, local_t, is_en)
        elif 1 <= block_idx <= 4:
            img, cap = scenes[block_idx - 1]
            draw_scene(p, img, prog, cap, block_idx)
        else:
            draw_outro(p, local_t, is_en)

    frame_img = QImage(W, H, QImage.Format.Format_RGB32)
    next_img = QImage(W, H, QImage.Format.Format_RGB32)

    for f in range(TOTAL_FRAMES):
        t = f / FPS
        # Encuentra bloque actual
        bi = 0
        for i in range(len(cuts) - 1):
            if cuts[i] <= t < cuts[i + 1]:
                bi = i
                break

        p = QPainter(frame_img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing |
                         QPainter.RenderHint.TextAntialiasing |
                         QPainter.RenderHint.SmoothPixmapTransform)
        draw_block(p, bi, t)

        # Crossfade suave hacia el siguiente bloque al final de cada segmento
        rem = cuts[bi + 1] - t
        if bi < len(cuts) - 2 and rem < xfade:
            alpha = ease_in_out(1.0 - rem / xfade)
            p2 = QPainter(next_img)
            p2.setRenderHints(QPainter.RenderHint.Antialiasing |
                              QPainter.RenderHint.TextAntialiasing |
                              QPainter.RenderHint.SmoothPixmapTransform)
            draw_block(p2, bi + 1, cuts[bi + 1] + (xfade - rem) * 0.25)
            p2.end()
            p.setOpacity(alpha)
            p.drawImage(0, 0, next_img)
            p.setOpacity(1.0)

        # Barra de progreso superior ultra fina (estilo trailer moderno)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ACCENT))
        p.drawRect(QRectF(0, H - 5, W * (t / TOTAL_SEC), 5))
        p.end()

        frame_img.save(str(frames_dir / f"frame_{f:04d}.jpg"), "JPG", 92)

    print(f"OK: {TOTAL_FRAMES} frames ({lang}) en {frames_dir}")
    return frames_dir


def main():
    app = QApplication(sys.argv)
    langs = sys.argv[1:] if len(sys.argv) > 1 else ["en", "es"]
    for lang in langs:
        render_frames(lang)


if __name__ == "__main__":
    main()
