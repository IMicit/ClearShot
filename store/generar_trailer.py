"""Generador de tráiler promocional estilo TikTok (1920x1080 @ 30fps) con:
- Locución neuronal (edge-tts) + timestamps exactos palabra por palabra
- Música de fondo upbeat moderna (sintetizada 48kHz estéreo, 100% libre de copyright) + SFX
- Subtítulos cinéticos estilo TikTok (palabra activa resaltada con animación pop)
- Animaciones vivas (cursor arrastrando selección, zoom punch en cortes, barra de progreso)

Luego se codifica y mezcla con ffmpeg-skill (sequence.py + audio.py --duck).
"""
import asyncio
import json
import math
import struct
import sys
import wave
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from clearshot import (ACCENT, QApplication, QColor, QFont, QImage,  # noqa: E402
                       QLinearGradient, QPainter, QPainterPath, QPen, QPointF,
                       QPolygonF, QRectF, Qt, draw_icon)

STORE_DIR = ROOT / "store"
SHOTS_DIR = STORE_DIR / "screenshots"
TRAILER_DIR = STORE_DIR / "trailer"

W, H = 1920, 1080
FPS = 30

SCRIPTS = {
    "en": {
        "voice": "en-US-EmmaMultilingualNeural",
        "rate": "+20%",
        "pitch": "+6Hz",
        "segments": [
            ("intro", "WAIT! Stop taking boring screenshots on Windows! Meet FizzShot!"),
            ("s1", "Hit Print Screen, highlight any webpage, and blur private info in ONE second!"),
            ("s2", "Make your posts POP for WhatsApp and Instagram in just one click!"),
            ("s3", "Pin bank details or notes right on top — goodbye Alt Tab forever!"),
            ("s4", "Even copy text straight out of YouTube videos and PDFs, totally offline!"),
            ("outro", "Download FizzShot FREE on Microsoft Store right now!"),
        ],
    },
    "es": {
        "voice": "es-MX-DaliaNeural",
        "rate": "+22%",
        "pitch": "+8Hz",
        "segments": [
            ("intro", "¡ESPERA! ¡Deja de sacar capturas aburridas en Windows! ¡Conoce FizzShot!"),
            ("s1", "¡Aprieta Imprimir Pantalla, anota cualquier web y pixela datos privados en UN segundo!"),
            ("s2", "¡Haz que tus capturas brillen en WhatsApp e Instagram con un solo clic!"),
            ("s3", "¡Fija datos bancarios o notas siempre encima y dile adiós al Alt Tab!"),
            ("s4", "¡Y copia texto directo de videos de YouTube o PDFs, cien por ciento sin internet!"),
            ("outro", "¡Descarga FizzShot GRATIS en Microsoft Store ahora mismo!"),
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


async def _gen_tts(lang: str, out_mp3: Path, out_meta: Path):
    cfg = SCRIPTS[lang]
    full_text = " ".join(txt for _, txt in cfg["segments"])
    comm = edge_tts.Communicate(
        full_text,
        voice=cfg["voice"],
        rate=cfg["rate"],
        pitch=cfg.get("pitch", "+0Hz"),
        volume="+15%",
        boundary="WordBoundary",
    )
    words = []
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start_s = chunk["offset"] / 10_000_000.0
                dur_s = chunk["duration"] / 10_000_000.0
                words.append({
                    "word": chunk["text"],
                    "start": start_s,
                    "end": start_s + max(0.08, dur_s),
                })

    # Mapea cada segmento al rango de tiempo real de sus palabras
    seg_word_counts = [len(txt.split()) for _, txt in cfg["segments"]]
    total_target = sum(seg_word_counts)
    total_actual = len(words)
    cuts = []
    idx = 0
    for seg_i, (seg_id, _) in enumerate(cfg["segments"]):
        if seg_i == len(cfg["segments"]) - 1:
            end_idx = total_actual
        else:
            share = round(seg_word_counts[seg_i] * total_actual / max(1, total_target))
            end_idx = min(total_actual, max(idx + 1, idx + share))
        t0 = 0.0 if seg_i == 0 else words[min(idx, total_actual - 1)]["start"]
        t1 = words[min(end_idx - 1, total_actual - 1)]["end"] if words else 3.0
        cuts.append({"id": seg_id, "start": t0, "end": t1})
        idx = end_idx

    # Ajusta límites contiguos y agrega 1.0s de cola en el outro
    for i in range(len(cuts) - 1):
        cuts[i]["end"] = cuts[i + 1]["start"]
    total_dur = (words[-1]["end"] if words else 16.0) + 1.2
    cuts[-1]["end"] = total_dur

    meta = {"duration": total_dur, "cuts": cuts, "words": words}
    out_meta.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"OK TTS ({lang}): {len(words)} palabras, {total_dur:.2f}s -> {out_mp3}")
    return meta


def generate_upbeat_beat(out_wav: Path, duration_s: float, cut_times: list[float]):
    """Sintetiza un beat electrónico upbeat estilo TikTok (124 BPM, 48kHz estéreo)
    con kick, hi-hat, snare, bajo, acordes cálidos y pequeños 'pop/click' en los cortes."""
    sr = 48000
    n_samples = int(sr * (duration_s + 0.5))
    bpm = 124.0
    beat_dur = 60.0 / bpm
    step_dur = beat_dur / 4.0  # semicorcheas

    # Progresión moderna en La menor / Fa / Do / Sol (acordes pop/tech pegajosos)
    chords = [
        (220.0, 261.63, 329.63),  # Am
        (174.61, 220.0, 261.63),  # F
        (261.63, 329.63, 392.00), # C
        (196.00, 246.94, 293.66), # G
    ]
    bass_notes = [110.0, 87.31, 130.81, 98.0]

    # Ruido determinista ligero para hi-hat y snare
    seed = 1234567
    frames = bytearray(n_samples * 4)  # 16-bit stereo

    for i in range(n_samples):
        t = i / sr
        beat_f = t / beat_dur
        beat_in_bar = beat_f % 4.0
        beat_frac = beat_f % 1.0
        bar_idx = int(beat_f // 4.0) % 4
        step_frac = (t / step_dur) % 1.0
        step_idx = int(t / step_dur) % 16

        # LCG pseudo-random [-1, 1]
        seed = (1103515245 * seed + 12345) & 0x7FFFFFFF
        noise = (seed / 0x3FFFFFFF) - 1.0

        # 1. Kick (4 on the floor: cada beat)
        kick = 0.0
        if beat_frac < 0.18:
            env = math.exp(-beat_frac * 24.0)
            freq = 145.0 * math.exp(-beat_frac * 18.0) + 48.0
            kick = 0.52 * env * math.sin(2.0 * math.pi * freq * beat_frac * beat_dur)

        # 2. Snare / Clap en beats 2 y 4
        snare = 0.0
        if (1.0 <= beat_in_bar < 1.15) or (3.0 <= beat_in_bar < 3.15):
            sf = beat_in_bar - (1.0 if beat_in_bar < 2.0 else 3.0)
            snare = 0.22 * math.exp(-sf * 28.0) * noise

        # 3. Crisp Hi-hat en contratiempos (pasos 2, 6, 10, 14)
        hat = 0.0
        if step_idx in (2, 6, 10, 14) and step_frac < 0.35:
            hat = 0.11 * math.exp(-step_frac * 22.0) * noise

        # 4. Bass synth rítmico (octava baja)
        b_freq = bass_notes[bar_idx]
        b_env = 0.75 + 0.25 * math.sin(2.0 * math.pi * beat_frac)
        bass = 0.20 * b_env * (math.sin(2.0 * math.pi * b_freq * t) +
                               0.35 * math.sin(4.0 * math.pi * b_freq * t))

        # 5. Pad/pluck acordes cálidos (sidechain suave al kick)
        sc = min(1.0, beat_frac * 4.5)
        c1, c2, c3 = chords[bar_idx]
        pluck_env = math.exp(-step_frac * 5.0) if step_idx in (0, 3, 6, 10, 12) else 0.25
        chord_l = 0.08 * sc * pluck_env * (
            math.sin(2.0 * math.pi * c1 * t) +
            math.sin(2.0 * math.pi * c2 * t) +
            math.sin(2.0 * math.pi * c3 * t)
        )
        chord_r = 0.08 * sc * pluck_env * (
            math.sin(2.0 * math.pi * c1 * t + 0.3) +
            math.sin(2.0 * math.pi * c2 * t + 0.6) +
            math.sin(2.0 * math.pi * c3 * t + 0.9)
        )

        # 6. SFX Pop/Whoosh suave en cada cambio de escena
        sfx = 0.0
        for ct in cut_times:
            dt = t - ct
            if 0.0 <= dt < 0.12:
                sfx += 0.26 * math.exp(-dt * 35.0) * math.sin(2.0 * math.pi * (520.0 + dt * 2400.0) * dt)

        # Fade in/out general
        fade = 1.0
        if t < 0.25:
            fade = t / 0.25
        elif t > duration_s - 0.8:
            fade = max(0.0, (duration_s - t) / 0.8)

        l = max(-0.95, min(0.95, (kick + snare + hat + bass + chord_l + sfx) * fade))
        r = max(-0.95, min(0.95, (kick + snare + hat + bass + chord_r + sfx) * fade))
        struct.pack_into("<hh", frames, i * 4, int(l * 32767), int(r * 32767))

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(frames)
    print(f"OK Beat ({duration_s:.2f}s) -> {out_wav}")


def draw_studio_bg(p: QPainter, phase: float):
    g = QLinearGradient(0, 0, W, H)
    g.setColorAt(0.0, QColor("#0b0f1c"))
    g.setColorAt(0.5, QColor("#181533"))
    g.setColorAt(1.0, QColor("#0d1526"))
    p.fillRect(0, 0, W, H, g)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(124, 77, 255, 36))
    p.drawEllipse(QPointF(W * (0.25 + 0.08 * math.sin(phase * 2.5)),
                          H * (0.30 + 0.06 * math.cos(phase * 2.0))), 440, 440)
    p.setBrush(QColor(0, 194, 224, 26))
    p.drawEllipse(QPointF(W * (0.76 - 0.07 * math.sin(phase * 2.1)),
                          H * (0.72 + 0.05 * math.cos(phase * 1.7))), 390, 390)


def draw_mouse_cursor(p: QPainter, x: float, y: float):
    """Dibuja un cursor de ratón nítido para dar sensación de demo viva."""
    poly = QPolygonF([
        QPointF(x, y),
        QPointF(x, y + 34),
        QPointF(x + 9, y + 26),
        QPointF(x + 16, y + 40),
        QPointF(x + 22, y + 37),
        QPointF(x + 15, y + 23),
        QPointF(x + 26, y + 23),
    ])
    p.setPen(QPen(QColor("#0f172a"), 2.5))
    p.setBrush(QColor("white"))
    p.drawPolygon(poly)


def draw_tiktok_captions(p: QPainter, words: list[dict], t: float):
    """Dibuja subtítulos cinéticos estilo TikTok (3-4 palabras por grupo,
    palabra activa resaltada en amarillo neón con escala pop)."""
    if not words:
        return
    # Agrupa de a 3 palabras para lectura rápida estilo TikTok
    chunk_size = 3
    active_i = -1
    for i, w in enumerate(words):
        if w["start"] - 0.04 <= t <= w["end"] + 0.12:
            active_i = i
            break
    if active_i < 0:
        return

    g_start = (active_i // chunk_size) * chunk_size
    group = words[g_start:g_start + chunk_size]

    base_font = QFont("Segoe UI", 26)
    base_font.setBold(True)
    p.setFont(base_font)
    fm = p.fontMetrics()

    # Calcula ancho total del grupo (compacto y no invasivo)
    gap = 14
    widths = [fm.horizontalAdvance(w["word"].upper()) for w in group]
    total_w = sum(widths) + gap * (len(group) - 1)
    y_center = H - 68

    # Fondo pill sutil oscuro para buena legibilidad sin tapar la interfaz
    bg_r = QRectF((W - total_w) / 2 - 22, y_center - 26, total_w + 44, 52)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(10, 12, 20, 195))
    p.drawRoundedRect(bg_r, 14, 14)

    cx = (W - total_w) / 2
    for idx_in_g, w in enumerate(group):
        txt = w["word"].upper()
        w_px = widths[idx_in_g]
        is_active = (g_start + idx_in_g == active_i)

        p.save()
        if is_active:
            local_p = min(1.0, max(0.0, (t - w["start"]) / 0.14))
            sc = 1.0 + 0.07 * ease_out_back(local_p)
            p.translate(cx + w_px / 2, y_center)
            p.scale(sc, sc)
            p.translate(-(cx + w_px / 2), -y_center)

        # Trazo negro fino + relleno blanco o amarillo TikTok
        path = QPainterPath()
        path.addText(cx, y_center + 10, base_font, txt)
        p.setPen(QPen(QColor("#000000"), 4, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#facc15") if is_active else QColor("#ffffff"))
        p.drawPath(path)
        p.restore()
        cx += w_px + gap


def render_video_frames(lang: str, meta: dict) -> Path:
    is_en = (lang == "en")
    frames_dir = TRAILER_DIR / f"_frames_{lang}"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("*.jpg"):
        old.unlink()

    shot_dir = (SHOTS_DIR / "en-us") if is_en else SHOTS_DIR
    imgs = {
        "s1": QImage(str(shot_dir / ("01_capture_and_annotate.png" if is_en else "01_captura_y_anotaciones.png"))),
        "s2": QImage(str(shot_dir / ("02_beautifier_mode.png" if is_en else "02_modo_fondo_bonito.png"))),
        "s3": QImage(str(shot_dir / ("03_pin_to_screen.png" if is_en else "03_pin_y_ocr_offline.png"))),
        "s4": QImage(str(shot_dir / ("04_offline_ai_ocr.png" if is_en else "04_ocr_ia_offline.png"))),
    }

    cuts = meta["cuts"]
    words = meta["words"]
    total_dur = meta["duration"]
    total_frames = int(math.ceil(total_dur * FPS))
    frame_img = QImage(W, H, QImage.Format.Format_RGB32)

    for f in range(total_frames):
        t = f / FPS
        seg = cuts[-1]
        for c in cuts:
            if c["start"] <= t < c["end"]:
                seg = c
                break
        seg_id = seg["id"]
        local_t = max(0.0, t - seg["start"])
        seg_dur = max(0.1, seg["end"] - seg["start"])
        prog = min(1.0, local_t / seg_dur)

        p = QPainter(frame_img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing |
                         QPainter.RenderHint.TextAntialiasing |
                         QPainter.RenderHint.SmoothPixmapTransform)

        if seg_id == "intro":
            draw_studio_bg(p, t)
            e = ease_out_back(min(1.0, local_t / 0.55))
            ico_s = int(170 * max(0.2, e))
            p.drawPixmap((W - ico_s) // 2, 180, draw_icon(ico_s))

            ft = QFont("Segoe UI", 68)
            ft.setBold(True)
            p.setFont(ft)
            p.setPen(QColor("white"))
            p.drawText(QRectF(100, 385, W - 200, 100), Qt.AlignmentFlag.AlignCenter,
                       "FizzShot — Screenshot & OCR")

            fs = QFont("Segoe UI", 30)
            p.setFont(fs)
            p.setPen(QColor("#38bdf8"))
            p.drawText(QRectF(100, 500, W - 200, 64), Qt.AlignmentFlag.AlignCenter,
                       "Windows 11 / 10  ·  100% Lossless PNG  ·  Offline AI OCR"
                       if is_en else
                       "Windows 11 / 10  ·  PNG 100% Sin Pérdida  ·  OCR IA Offline")

        elif seg_id in imgs:
            img = imgs[seg_id]
            # Zoom punch rápido al entrar + Ken Burns dinámico estilo TikTok
            punch = 1.07 - 0.07 * ease_out_cubic(min(1.0, local_t / 0.25))
            ken = 1.0 + 0.045 * prog
            sc = punch * ken
            sw, sh = int(W * sc), int(H * sc)
            ox = int((W - sw) / 2)
            oy = int((H - sh) / 2)
            p.drawImage(QRectF(ox, oy, sw, sh), img, QRectF(0, 0, img.width(), img.height()))

            # Animación viva del cursor moviéndose sobre el elemento clave de la escena
            if seg_id == "s1":
                cx = 540 + 400 * ease_out_cubic(min(1.0, prog * 1.4))
                cy = 620 + 40 * math.sin(prog * 4.0)
                draw_mouse_cursor(p, cx, cy)
            elif seg_id == "s2":
                cx = 1150 + 260 * ease_out_cubic(min(1.0, prog * 1.3))
                cy = 480 - 60 * prog
                draw_mouse_cursor(p, cx, cy)
            elif seg_id == "s3":
                cx = 1220 + 180 * ease_out_cubic(min(1.0, prog * 1.3))
                cy = 480 + 80 * prog
                draw_mouse_cursor(p, cx, cy)
            elif seg_id == "s4":
                cx = 1520 + 90 * ease_out_cubic(min(1.0, prog * 1.4))
                cy = 770 + 12 * math.sin(prog * 6.0)
                draw_mouse_cursor(p, cx, cy)

        else:  # outro
            draw_studio_bg(p, t)
            e = ease_out_back(min(1.0, local_t / 0.5))
            p.drawPixmap((W - 150) // 2, 140, draw_icon(150))
            ft = QFont("Segoe UI", 60)
            ft.setBold(True)
            p.setFont(ft)
            p.setPen(QColor("white"))
            p.drawText(QRectF(100, 320, W - 200, 88), Qt.AlignmentFlag.AlignCenter,
                       "FizzShot — Screenshot & OCR")

            fs = QFont("Segoe UI", 30)
            fs.setBold(True)
            p.setFont(fs)
            p.setPen(QColor("#38bdf8"))
            p.drawText(QRectF(100, 425, W - 200, 56), Qt.AlignmentFlag.AlignCenter,
                       "Free Download · No Account Needed · 7-Day Trial ($0.99)"
                       if is_en else
                       "Descarga Gratis · Sin Cuenta · Prueba 7 Días ($0.99 USD)")

            cta = QRectF((W - 560) / 2, 520, 560, 88)
            cg = QLinearGradient(cta.left(), cta.top(), cta.right(), cta.bottom())
            cg.setColorAt(0.0, QColor("#7C4DFF"))
            cg.setColorAt(1.0, QColor("#00C2E0"))
            p.setBrush(cg)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(cta, 44, 44)
            fc = QFont("Segoe UI", 26)
            fc.setBold(True)
            p.setFont(fc)
            p.setPen(QColor("white"))
            p.drawText(cta, Qt.AlignmentFlag.AlignCenter,
                       "Get it on Microsoft Store" if is_en else "Descárgalo en Microsoft Store")

        # Subtítulos cinéticos estilo TikTok sincronizados al audio
        draw_tiktok_captions(p, words, t)

        # Barra de progreso morada inferior
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ACCENT))
        p.drawRect(QRectF(0, H - 6, W * min(1.0, t / total_dur), 6))
        p.end()

        frame_img.save(str(frames_dir / f"frame_{f:04d}.jpg"), "JPG", 92)

    print(f"OK Frames ({lang}): {total_frames} frames ({total_dur:.2f}s) en {frames_dir}")
    return frames_dir


def main():
    TRAILER_DIR.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    langs = sys.argv[1:] if len(sys.argv) > 1 else ["en", "es"]
    for lang in langs:
        mp3 = TRAILER_DIR / f"_voice_{lang}.mp3"
        meta_p = TRAILER_DIR / f"_meta_{lang}.json"
        wav = TRAILER_DIR / f"_beat_{lang}.wav"
        meta = asyncio.run(_gen_tts(lang, mp3, meta_p))
        cut_times = [c["start"] for c in meta["cuts"][1:]]
        generate_upbeat_beat(wav, meta["duration"], cut_times)
        render_video_frames(lang, meta)


if __name__ == "__main__":
    main()
