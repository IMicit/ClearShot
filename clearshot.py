"""
FizzShot - Capturador de pantalla estilo Lightshot, SIN pérdida de calidad.

- Captura a la resolución física real de la pantalla (respeta escalado HiDPI).
- Guarda en PNG (lossless) y copia al portapapeles sin recomprimir.
- Crea y usa automáticamente una carpeta para las capturas (por defecto Imágenes\\FizzShot).
  Se cambia desde la bandeja, el tutorial inicial o el botón de carpeta de la barra.
- Herramientas: área, lápiz, línea, flecha, rectángulo, elipse, resaltador,
  texto, números de paso y pixelado para ocultar datos.
- Funciones Pro: fijar captura flotante en pantalla (F), extraer texto con OCR
  nativo sin internet (O) y color de marco personalizable (B).
- Atajo global personalizable: Impr Pant por defecto (+ respaldo Ctrl+Alt+S).
  Corre en la bandeja del sistema e incluye tutorial interactivo de primer uso.
"""
import math
import os
import subprocess
import sys
import tempfile
import threading
from datetime import datetime
from functools import lru_cache
from pathlib import Path

# Soporta PySide6 (LGPLv3: uso comercial libre en Microsoft Store) y PyQt6
try:
    from PySide6.QtCore import (QAbstractNativeEventFilter, QBuffer, QDir, QEvent,
                                QIODevice, QLockFile, QMimeData, QObject, QPoint,
                                QPointF, QRect, QRectF, QSettings, QSize,
                                QStandardPaths, Qt, QTimer, QUrl,
                                Signal as pyqtSignal)
    from PySide6.QtGui import (QAction, QColor, QConicalGradient, QCursor,
                               QDesktopServices, QFont, QFontMetrics, QGuiApplication,
                               QIcon, QImage, QKeySequence, QLinearGradient, QPainter,
                               QPainterPath, QPen, QPixmap, QPolygonF, QShortcut)
    from PySide6.QtWidgets import (QAbstractButton, QApplication, QButtonGroup,
                                   QColorDialog, QDialog, QFileDialog, QFrame,
                                   QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                                   QMenu, QPlainTextEdit, QPushButton, QSlider,
                                   QStackedWidget, QSystemTrayIcon, QToolButton,
                                   QVBoxLayout, QWidget)
except ImportError:
    from PyQt6.QtCore import (QAbstractNativeEventFilter, QBuffer, QDir, QEvent,
                              QIODevice, QLockFile, QMimeData, QObject, QPoint,
                              QPointF, QRect, QRectF, QSettings, QSize,
                              QStandardPaths, Qt, QTimer, QUrl, pyqtSignal)
    from PyQt6.QtGui import (QAction, QColor, QConicalGradient, QCursor,
                             QDesktopServices, QFont, QFontMetrics, QGuiApplication,
                             QIcon, QImage, QKeySequence, QLinearGradient, QPainter,
                             QPainterPath, QPen, QPixmap, QPolygonF, QShortcut)
    from PyQt6.QtWidgets import (QAbstractButton, QApplication, QButtonGroup,
                                 QColorDialog, QDialog, QFileDialog, QFrame,
                                 QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                                 QMenu, QPlainTextEdit, QPushButton, QSlider,
                                 QStackedWidget, QSystemTrayIcon, QToolButton,
                                 QVBoxLayout, QWidget)

APP_NAME = "FizzShot"
STORE_PRODUCT_ID = "9NV662LBCG8V"  # Store ID oficial en Partner Center
REVIEW_TRIGGER_COUNT = 15  # Capturas exitosas antes de mostrar el aviso único de reseña
ACCENT = "#7C4DFF"
PALETTE = ["#ff3b30", "#ff9500", "#ffcc00", "#34c759", "#00c2e0",
           "#1e90ff", "#af52de", "#ffffff", "#000000"]
BORDER_PALETTE = [ACCENT] + PALETTE


def next_border_color(current: str | None) -> str | None:
    """Recorre los colores del marco en loop y al final pasa por 'Sin borde' (None)."""
    if not current:
        return BORDER_PALETTE[0]
    low = [c.lower() for c in BORDER_PALETTE]
    cur = QColor(current).name().lower()
    if cur in low:
        idx = low.index(cur) + 1
        return BORDER_PALETTE[idx] if idx < len(BORDER_PALETTE) else None
    return BORDER_PALETTE[0]
BEAUTIFY_THEMES = [
    ("Violeta Cyber", "#7C4DFF", "#00C2E0"),
    ("Atardecer", "#FF512F", "#DD2476"),
    ("Océano", "#2193B0", "#6DD5ED"),
    ("Esmeralda", "#11998E", "#38EF7D"),
    ("Carbón", "#1F2229", "#3A3F4D"),
]
# (clave, nombre, atajo)
TOOLS = [("select", "Área: seleccionar / mover", "V"),
         ("pen", "Lápiz", "P"),
         ("line", "Línea", "L"),
         ("arrow", "Flecha", "A"),
         ("rect", "Rectángulo", "R"),
         ("ellipse", "Elipse", "E"),
         ("marker", "Resaltador", "H"),
         ("text", "Texto", "T"),
         ("step", "Número de paso", "N"),
         ("mosaic", "Pixelar (ocultar datos)", "M")]
TOOL_KEYS = {sc.lower(): key for key, _, sc in TOOLS}

HANDLE_CURSORS = {
    "tl": Qt.CursorShape.SizeFDiagCursor, "br": Qt.CursorShape.SizeFDiagCursor,
    "tr": Qt.CursorShape.SizeBDiagCursor, "bl": Qt.CursorShape.SizeBDiagCursor,
    "t": Qt.CursorShape.SizeVerCursor, "b": Qt.CursorShape.SizeVerCursor,
    "l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor,
}

BAR_QSS = f"""
#bar, #topbar {{ background:#1b1d24; border:1px solid #343845; border-radius:12px; }}
QToolButton {{ color:#e8e8ee; background:transparent; border:none;
               border-radius:8px; padding:4px; }}
QToolButton:hover {{ background:#2c303b; }}
QToolButton:checked {{ background:{ACCENT}; }}
QToolButton:disabled {{ background:transparent; }}
QToolButton#copy {{ background:{ACCENT}; color:white; padding:4px 12px; font-weight:600; }}
QToolButton#copy:hover {{ background:#9170ff; }}
QToolButton#save {{ background:#16a34a; color:white; padding:4px 12px; font-weight:600; }}
QToolButton#save:hover {{ background:#22c55e; }}
QToolButton#close {{ background:#dc2626; color:white; border:1px solid #ef4444; padding:4px 12px; font-weight:600; }}
QToolButton#close:hover {{ background:#ef4444; color:white; border:1px solid #f87171; }}
QToolButton#topcfg {{ background:#262a38; color:#e8e8ee; border:1px solid #3c4257; padding:4px 10px; font-weight:600; }}
QToolButton#topcfg:hover {{ background:#343a4d; border-color:{ACCENT}; color:white; }}
QLabel {{ color:#9aa0b0; font-size:11px; background:transparent; }}
QLabel#tophint {{ color:#e8e8ee; font-size:13px; font-weight:500; padding:0px 6px; }}
QFrame#sep {{ background:#343845; border:none; }}
QSlider::groove:horizontal {{ height:4px; background:#343845; border-radius:2px; }}
QSlider::sub-page:horizontal {{ background:{ACCENT}; border-radius:2px; }}
QSlider::handle:horizontal {{ background:white; width:14px; height:14px;
                              margin:-5px 0; border-radius:7px; }}
QFrame#wstep {{ background:#232630; border:1px solid #343845; border-radius:7px; }}
QToolButton#wminus, QToolButton#wplus {{ border-radius:5px; padding:0px; }}
QToolButton#wminus:hover, QToolButton#wplus:hover {{ background:#323746; }}
QToolButton#wminus:pressed, QToolButton#wplus:pressed {{ background:{ACCENT}; }}
"""


# ============================================================ configuración
_settings: QSettings | None = None

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
VK_SNAPSHOT = 0x2C
DEFAULT_HOTKEY = (0, VK_SNAPSHOT, "Impr Pant")
BACKUP_HOTKEY = (MOD_CONTROL | MOD_ALT, ord("S"), "Ctrl+Alt+S")
HOTKEY_PRESETS = [
    ("Impr Pant", 0, VK_SNAPSHOT),
    ("F9", 0, 0x78),
    ("Ctrl+Shift+A", MOD_CONTROL | MOD_SHIFT, ord("A")),
    ("Alt+Q", MOD_ALT, ord("Q")),
]

# Teclas que se permiten usar solas (sin Ctrl/Alt) como atajo global
_BARE_ALLOWED_VKS = {
    VK_SNAPSHOT,
    0x2D,  # Insert
    0x13,  # Pausa
    0x91,  # Bloq Despl
    *range(0x70, 0x7C),  # F1..F12
}

_MODIFIER_QT_KEYS = {
    Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_AltGr,
    Qt.Key.Key_Meta, Qt.Key.Key_CapsLock, Qt.Key.Key_NumLock,
    Qt.Key.Key_Super_L, Qt.Key.Key_Super_R,
}

_FORBIDDEN_QT_KEYS = {
    Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter,
    Qt.Key.Key_Tab, Qt.Key.Key_Backtab, Qt.Key.Key_Backspace,
}

_SPECIAL_QT_TO_VK: dict[int, tuple[int, str]] = {
    int(Qt.Key.Key_Print): (VK_SNAPSHOT, "Impr Pant"),
    int(Qt.Key.Key_Insert): (0x2D, "Insert"),
    int(Qt.Key.Key_Delete): (0x2E, "Supr"),
    int(Qt.Key.Key_Pause): (0x13, "Pausa"),
    int(Qt.Key.Key_ScrollLock): (0x91, "Bloq Despl"),
    int(Qt.Key.Key_Home): (0x24, "Inicio"),
    int(Qt.Key.Key_End): (0x23, "Fin"),
    int(Qt.Key.Key_PageUp): (0x21, "Re Pág"),
    int(Qt.Key.Key_PageDown): (0x22, "Av Pág"),
    int(Qt.Key.Key_Space): (0x20, "Espacio"),
    int(Qt.Key.Key_Up): (0x26, "↑"),
    int(Qt.Key.Key_Down): (0x28, "↓"),
    int(Qt.Key.Key_Left): (0x25, "←"),
    int(Qt.Key.Key_Right): (0x27, "→"),
}


def format_hotkey(mods: int, key_name: str) -> str:
    parts = []
    if mods & MOD_CONTROL:
        parts.append("Ctrl")
    if mods & MOD_ALT:
        parts.append("Alt")
    if mods & MOD_SHIFT:
        parts.append("Shift")
    parts.append(key_name)
    return "+".join(parts)


def qt_key_event_to_hotkey(e) -> tuple[int, int, str] | tuple[None, None, str]:
    """Convierte un QKeyEvent en (mods, vk, etiqueta) para RegisterHotKey.
    Si la tecla se ignora (solo modificador) devuelve (None, None, '').
    Si no es válida, devuelve (None, None, mensaje_de_error)."""
    key = e.key()
    nvk = int(e.nativeVirtualKey()) if hasattr(e, "nativeVirtualKey") else 0
    if key in _MODIFIER_QT_KEYS and nvk != VK_SNAPSHOT:
        return None, None, ""
    if key in _FORBIDDEN_QT_KEYS:
        return None, None, "Esa tecla está reservada por el sistema. Prueba otra."

    qmods = e.modifiers()
    mods = 0
    if qmods & Qt.KeyboardModifier.ControlModifier:
        mods |= MOD_CONTROL
    if qmods & Qt.KeyboardModifier.AltModifier:
        mods |= MOD_ALT
    if qmods & Qt.KeyboardModifier.ShiftModifier:
        mods |= MOD_SHIFT

    vk, name = None, ""
    if nvk == VK_SNAPSHOT or key == Qt.Key.Key_Print:
        vk, name = VK_SNAPSHOT, "Impr Pant"
    elif int(Qt.Key.Key_F1) <= int(key) <= int(Qt.Key.Key_F12):
        idx = int(key) - int(Qt.Key.Key_F1)
        vk, name = 0x70 + idx, f"F{idx + 1}"
    elif int(Qt.Key.Key_A) <= int(key) <= int(Qt.Key.Key_Z):
        ch = chr(ord("A") + int(key) - int(Qt.Key.Key_A))
        vk, name = ord(ch), ch
    elif int(Qt.Key.Key_0) <= int(key) <= int(Qt.Key.Key_9):
        ch = chr(ord("0") + int(key) - int(Qt.Key.Key_0))
        vk, name = ord(ch), ch
    elif int(key) in _SPECIAL_QT_TO_VK:
        vk, name = _SPECIAL_QT_TO_VK[int(key)]
    elif 0x41 <= nvk <= 0x5A:
        vk, name = nvk, chr(nvk)
    elif 0x30 <= nvk <= 0x39:
        vk, name = nvk, chr(nvk)

    if vk is None:
        return None, None, "Tecla no compatible. Usa Impr Pant, F1–F12 o Ctrl/Alt + letra o número."

    has_ctrl_or_alt = bool(mods & (MOD_CONTROL | MOD_ALT))
    if vk not in _BARE_ALLOWED_VKS and not has_ctrl_or_alt:
        return (None, None,
                f"Para usar '{name}', combínala con Ctrl o Alt (ej. Ctrl+Shift+{name} o Alt+{name}).")

    return mods, vk, format_hotkey(mods, name)


def cfg() -> QSettings:
    """Instancia única de QSettings (antes se creaba una nueva en cada llamada)."""
    global _settings
    if _settings is None:
        _settings = QSettings("ClearShot", "ClearShot")
    return _settings


def default_dir() -> Path:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
    root = Path(base) if base else Path.home() / "Pictures"
    return root / APP_NAME


def get_save_dir() -> Path:
    v = cfg().value("save_dir", "", type=str)
    return Path(v) if v else default_dir()


def ensure_save_dir() -> Path:
    """Crea la carpeta de capturas automáticamente si aún no existe."""
    d = get_save_dir()
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return d


def set_save_dir(p: Path):
    s = cfg()
    s.setValue("save_dir", str(p))
    s.sync()
    try:
        p.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass


def get_capture_hotkey() -> tuple[int, int, str]:
    """Devuelve (mods, vk, etiqueta) del atajo global de captura configurado."""
    s = cfg()
    vk = s.value("hotkey_vk", DEFAULT_HOTKEY[1], type=int)
    mods = s.value("hotkey_mods", DEFAULT_HOTKEY[0], type=int)
    label = s.value("hotkey_label", DEFAULT_HOTKEY[2], type=str)
    if not vk or not label:
        return DEFAULT_HOTKEY
    return int(mods), int(vk), str(label)


def set_capture_hotkey(mods: int, vk: int, label: str):
    s = cfg()
    s.setValue("hotkey_mods", int(mods))
    s.setValue("hotkey_vk", int(vk))
    s.setValue("hotkey_label", str(label))
    s.sync()


def is_windows_snipping_prtsc_enabled() -> bool:
    """Devuelve True si Windows 10/11 tiene activada la opción de abrir Recortes con Impr Pant."""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Keyboard") as k:
            val, _ = winreg.QueryValueEx(k, "PrintScreenKeyForSnippingEnabled")
            return bool(val)
    except OSError:
        return False


def set_windows_snipping_prtsc_enabled(enabled: bool) -> bool:
    """Activa o desactiva la captura de Windows Recortes con la tecla Impr Pant (HKCU, sin admin)."""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            r"Control Panel\Keyboard",
            0,
            winreg.KEY_SET_VALUE,
        ) as k:
            winreg.SetValueEx(
                k,
                "PrintScreenKeyForSnippingEnabled",
                0,
                winreg.REG_DWORD,
                1 if enabled else 0,
            )
        try:
            import ctypes
            from ctypes import wintypes
            HWND_BROADCAST = 0xFFFF
            WM_SETTINGCHANGE = 0x001A
            SMTO_ABORTIFHUNG = 0x0002
            res = wintypes.DWORD()
            ctypes.windll.user32.SendMessageTimeoutW(
                HWND_BROADCAST,
                WM_SETTINGCHANGE,
                0,
                "Control Panel\\Keyboard",
                SMTO_ABORTIFHUNG,
                1000,
                ctypes.byref(res),
            )
        except Exception:
            pass
        return True
    except OSError:
        return False


def open_windows_prtsc_settings():
    """Abre directamente la página de Windows para liberar Impr Pant de Recortes."""
    QDesktopServices.openUrl(QUrl("ms-settings:easeofaccess-keyboard"))


def open_windows_startup_settings():
    """Abre la lista de aplicaciones de inicio de Windows (sin admin)."""
    QDesktopServices.openUrl(QUrl("ms-settings:startupapps"))


COMPETING_CAPTURE_APPS = (
    ("Lightshot.exe", "Lightshot", "Ocupa Impr Pant por defecto mientras está abierto."),
    ("Greenshot.exe", "Greenshot", "Ocupa Impr Pant por defecto mientras está abierto."),
    ("ShareX.exe", "ShareX", "Puede tener la tecla Impr Pant asignada."),
    ("Snagit32.exe", "Snagit", "Puede tener la tecla Impr Pant asignada."),
    ("SnagitCapture.exe", "Snagit Capture", "Puede tener la tecla Impr Pant asignada."),
    ("PicPick.exe", "PicPick", "Puede tener la tecla Impr Pant asignada."),
    ("SnippingTool.exe", "Herramienta Recortes", "Puede interferir con Impr Pant."),
    ("ScreenClippingHost.exe", "Recortes de Windows", "Host de recorte de pantalla activo."),
)


def is_onedrive_prtsc_enabled() -> bool:
    """Devuelve True si OneDrive intercepta Impr Pant para guardar capturas (HKCU)."""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\OneDrive") as k:
            val, _ = winreg.QueryValueEx(k, "SaveScreenshotsOnPrintScreen")
            return bool(val)
    except OSError:
        return False


def set_onedrive_prtsc_enabled(enabled: bool) -> bool:
    """Activa o desactiva la captura de Impr Pant en OneDrive (HKCU, sin admin)."""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\OneDrive",
            0,
            winreg.KEY_SET_VALUE,
        ) as k:
            winreg.SetValueEx(
                k,
                "SaveScreenshotsOnPrintScreen",
                0,
                winreg.REG_DWORD,
                1 if enabled else 0,
            )
        return True
    except OSError:
        return False


def _iter_windows_processes() -> list[tuple[int, str]]:
    """Lista procesos activos (pid, exe) usando Toolhelp32 sin lanzar subprocesos."""
    if sys.platform != "win32":
        return []
    try:
        import ctypes
        from ctypes import wintypes

        TH32CS_SNAPPROCESS = 0x00000002
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        k32 = ctypes.windll.kernel32
        k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        k32.Process32FirstW.restype = wintypes.BOOL
        k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        k32.Process32NextW.restype = wintypes.BOOL
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.CloseHandle.restype = wintypes.BOOL

        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snap or snap == INVALID_HANDLE_VALUE:
            return []
        out: list[tuple[int, str]] = []
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            ok = k32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                out.append((int(entry.th32ProcessID), str(entry.szExeFile)))
                ok = k32.Process32NextW(snap, ctypes.byref(entry))
        finally:
            k32.CloseHandle(snap)
        return out
    except Exception:
        return []


def detect_capture_conflicts() -> list[dict]:
    """Detecta configuraciones y apps de captura activas que pueden bloquear Impr Pant."""
    if sys.platform != "win32":
        return []
    conflicts: list[dict] = []
    if is_windows_snipping_prtsc_enabled():
        conflicts.append({
            "kind": "win_prtsc",
            "exe": "",
            "name": "Recortes de Windows (Impr Pant)",
            "reason": "Windows tiene activado abrir Recortes con la tecla Impr Pant.",
        })
    if is_onedrive_prtsc_enabled():
        conflicts.append({
            "kind": "onedrive_prtsc",
            "exe": "OneDrive.exe",
            "name": "OneDrive (Capturas automáticas)",
            "reason": "OneDrive está configurado para interceptar la tecla Impr Pant.",
        })
    running_lower = {exe.lower() for _, exe in _iter_windows_processes()}
    for exe, name, reason in COMPETING_CAPTURE_APPS:
        if exe.lower() in running_lower:
            conflicts.append({
                "kind": "process",
                "exe": exe,
                "name": name,
                "reason": reason,
            })
    return conflicts


def close_competing_app(exe_name: str) -> bool:
    """Cierra los procesos propios del usuario cuyo ejecutable coincida con exe_name.
    No requiere permisos de administrador; si el proceso es elevado, devuelve False."""
    if sys.platform != "win32" or not exe_name:
        return False
    target = exe_name.lower()
    pids = [pid for pid, exe in _iter_windows_processes() if exe.lower() == target and pid != os.getpid()]
    if not pids:
        return True
    try:
        import ctypes
        from ctypes import wintypes
        PROCESS_TERMINATE = 0x0001
        k32 = ctypes.windll.kernel32
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        k32.TerminateProcess.restype = wintypes.BOOL
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.CloseHandle.restype = wintypes.BOOL
        closed_any = False
        for pid in pids:
            h = k32.OpenProcess(PROCESS_TERMINATE, False, pid)
            if not h:
                continue
            try:
                if k32.TerminateProcess(h, 0):
                    closed_any = True
            finally:
                k32.CloseHandle(h)
        return closed_any
    except Exception:
        return False


def pick_folder(parent=None) -> Path | None:
    """Pide una carpeta y la guarda como destino definitivo."""
    ensure_save_dir()
    d = QFileDialog.getExistingDirectory(
        parent, "Elige la carpeta donde se guardarán las capturas",
        str(get_save_dir()))
    if not d:
        return None
    set_save_dir(Path(d))
    return Path(d)


# ============================================================ iconos
def draw_icon(size: int) -> QPixmap:
    """Logo: cuadrado redondeado con degradado y visor de captura."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 256, size / 256)

    grad = QLinearGradient(0, 0, 256, 256)
    grad.setColorAt(0.0, QColor("#7C4DFF"))
    grad.setColorAt(1.0, QColor("#00C2E0"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(grad)
    p.drawRoundedRect(QRectF(8, 8, 240, 240), 58, 58)

    pen = QPen(QColor("white"), 20)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    a, b, n = 64, 192, 46          # esquinas del visor y largo de cada brazo
    for x, y, dx, dy in ((a, a, 1, 1), (b, a, -1, 1), (a, b, 1, -1), (b, b, -1, -1)):
        path = QPolygonF([QPointF(x + dx * n, y), QPointF(x, y), QPointF(x, y + dy * n)])
        p.drawPolyline(path)

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("white"))
    p.drawEllipse(QPointF(128, 128), 21, 21)
    p.end()
    return pm


def make_icon() -> QIcon:
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(draw_icon(s))
    return icon


@lru_cache(maxsize=None)
def tool_icon(key: str, color: str = "#e8e8ee") -> QIcon:
    """Iconos de la barra, dibujados en vectorial (nítidos en HiDPI).
    Se cachean: así el overlay no los vuelve a dibujar en cada captura."""
    pm = QPixmap(44, 44)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QColor(color)
    pen = QPen(c, 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if key == "select":
        dash = QPen(pen)
        dash.setStyle(Qt.PenStyle.DashLine)
        dash.setWidthF(1.5)
        p.setPen(dash)
        p.drawRect(QRectF(4, 5, 14, 12))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        for x, y in ((4, 5), (18, 5), (4, 17), (18, 17)):
            p.drawEllipse(QPointF(x, y), 1.8, 1.8)
    elif key == "pen":
        path = QPainterPath(QPointF(3, 14))
        path.cubicTo(6, 3, 10, 3, 11, 11)
        path.cubicTo(12, 18, 16, 17, 19, 7)
        p.drawPath(path)
    elif key == "line":
        p.drawLine(QPointF(4, 18), QPointF(18, 4))
    elif key == "arrow":
        p.drawLine(QPointF(4, 18), QPointF(16, 6))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawPolygon(QPolygonF([QPointF(19, 3), QPointF(10.5, 5.5), QPointF(16.5, 11.5)]))
    elif key == "rect":
        p.drawRoundedRect(QRectF(4, 5, 14, 12), 1.5, 1.5)
    elif key == "ellipse":
        p.drawEllipse(QRectF(3.5, 5, 15, 12))
    elif key == "marker":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 214, 10, 210))
        p.drawRoundedRect(QRectF(3, 5, 16, 8), 2, 2)
        p.setPen(pen)
        p.drawLine(QPointF(5, 17), QPointF(17, 17))
    elif key == "text":
        p.drawLine(QPointF(5, 5.5), QPointF(17, 5.5))
        p.drawLine(QPointF(11, 5.5), QPointF(11, 18))
    elif key == "step":
        p.drawEllipse(QRectF(3, 3, 16, 16))
        f = QFont("Segoe UI")
        f.setPixelSize(11)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(3, 3, 16, 16), Qt.AlignmentFlag.AlignCenter, "1")
    elif key == "mosaic":
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(3):
            for j in range(3):
                col = QColor(c)
                col.setAlpha(255 if (i + j) % 2 == 0 else 90)
                p.fillRect(QRectF(3.5 + i * 5, 3.5 + j * 5, 5, 5), col)
    elif key in ("undo", "redo"):
        if key == "redo":
            p.translate(22, 0)
            p.scale(-1, 1)
        body = QPainterPath(QPointF(5, 9))
        body.lineTo(13, 9)
        body.cubicTo(19, 9, 19, 17, 13, 17)
        body.lineTo(8, 17)
        p.drawPath(body)
        p.drawPolyline(QPolygonF([QPointF(9, 5), QPointF(5, 9), QPointF(9, 13)]))
    elif key == "copy":
        p.drawPolyline(QPolygonF([QPointF(8, 7), QPointF(8, 4), QPointF(18, 4),
                                  QPointF(18, 14), QPointF(15, 14)]))
        p.drawRoundedRect(QRectF(4, 8, 10, 10), 1.5, 1.5)
    elif key == "save":
        p.drawLine(QPointF(11, 4), QPointF(11, 14))
        p.drawPolyline(QPolygonF([QPointF(7, 10), QPointF(11, 14), QPointF(15, 10)]))
        p.drawPolyline(QPolygonF([QPointF(4, 14), QPointF(4, 18), QPointF(18, 18),
                                  QPointF(18, 14)]))
    elif key == "folder":
        p.drawPolygon(QPolygonF([QPointF(3, 6), QPointF(8, 6), QPointF(10, 8),
                                 QPointF(19, 8), QPointF(19, 17), QPointF(3, 17)]))
    elif key == "settings":
        # Engranaje vectorial nítido (Ajustes / Tecla)
        cx, cy = 11.0, 11.0
        p.drawEllipse(QPointF(cx, cy), 3.0, 3.0)
        p.drawEllipse(QPointF(cx, cy), 6.2, 6.2)
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            p.drawLine(QPointF(cx + math.cos(rad) * 6.2, cy + math.sin(rad) * 6.2),
                       QPointF(cx + math.cos(rad) * 8.4, cy + math.sin(rad) * 8.4))
    elif key == "close":
        p.drawLine(QPointF(6, 6), QPointF(16, 16))
        p.drawLine(QPointF(16, 6), QPointF(6, 16))
    elif key == "minus":
        p.drawLine(QPointF(6, 11), QPointF(16, 11))
    elif key == "plus":
        p.drawLine(QPointF(6, 11), QPointF(16, 11))
        p.drawLine(QPointF(11, 6), QPointF(11, 16))
    elif key == "pin":
        # Chincheta / Pin
        p.drawLine(QPointF(7, 4), QPointF(15, 4))
        p.drawLine(QPointF(8, 4), QPointF(7, 11))
        p.drawLine(QPointF(14, 4), QPointF(15, 11))
        p.drawLine(QPointF(5, 11), QPointF(17, 11))
        p.drawLine(QPointF(11, 11), QPointF(11, 18.5))
    elif key == "ocr":
        # Visor de reconocimiento de texto [T]
        for x, y, dx, dy in ((4, 4, 1, 1), (18, 4, -1, 1), (4, 18, 1, -1), (18, 18, -1, -1)):
            p.drawPolyline(QPolygonF([QPointF(x + dx * 3.5, y), QPointF(x, y), QPointF(x, y + dy * 3.5)]))
        p.drawLine(QPointF(7.5, 7.5), QPointF(14.5, 7.5))
        p.drawLine(QPointF(11, 7.5), QPointF(11, 15))
    elif key == "qr":
        # Tres cuadrados buscadores de QR + módulos en esquina inferior derecha
        p.drawRect(QRectF(4, 4, 5.5, 5.5))
        p.drawRect(QRectF(12.5, 4, 5.5, 5.5))
        p.drawRect(QRectF(4, 12.5, 5.5, 5.5))
        p.setBrush(c)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(6.0, 6.0, 1.5, 1.5))
        p.drawRect(QRectF(14.5, 6.0, 1.5, 1.5))
        p.drawRect(QRectF(6.0, 14.5, 1.5, 1.5))
        p.drawRect(QRectF(12.5, 12.5, 2.2, 2.2))
        p.drawRect(QRectF(15.8, 12.5, 2.2, 2.2))
        p.drawRect(QRectF(12.5, 15.8, 2.2, 2.2))
        p.drawRect(QRectF(15.8, 15.8, 2.2, 2.2))
    elif key == "beautify":
        # Ruleta de colores con los colores base de la paleta
        r = QRectF(3.5, 3.5, 15, 15)
        g = QConicalGradient(r.center(), 90)
        cols = PALETTE[:7]
        for i, hx in enumerate(cols):
            g.setColorAt(i / len(cols), QColor(hx))
        g.setColorAt(1.0, QColor(cols[0]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        path = QPainterPath()
        path.addEllipse(r)
        inner = QPainterPath()
        inner.addEllipse(QRectF(7.2, 7.2, 7.6, 7.6))
        p.drawPath(path.subtracted(inner))
        p.setBrush(c)
        p.drawEllipse(QPointF(11, 11), 1.8, 1.8)
    p.end()
    return QIcon(pm)


@lru_cache(maxsize=64)
def border_wheel_icon(border_color: str | None) -> QIcon:
    """Ruleta del color del marco: muestra en el centro el color activo del marco."""
    pm = QPixmap(44, 44)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = QRectF(3.5, 3.5, 15, 15)
    g = QConicalGradient(r.center(), 90)
    cols = PALETTE[:7]
    for i, hx in enumerate(cols):
        g.setColorAt(i / len(cols), QColor(hx))
    g.setColorAt(1.0, QColor(cols[0]))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    path = QPainterPath()
    path.addEllipse(r)
    inner = QPainterPath()
    inner.addEllipse(QRectF(7.5, 7.5, 7.0, 7.0))
    p.drawPath(path.subtracted(inner))
    if border_color:
        p.setBrush(QColor(border_color))
        p.setPen(QPen(QColor(255, 255, 255, 150), 0.8))
        p.drawEllipse(QPointF(11, 11), 2.7, 2.7)
    else:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#9aa0b0"), 1.2))
        p.drawEllipse(QPointF(11, 11), 2.4, 2.4)
        p.drawLine(QPointF(9.2, 12.8), QPointF(12.8, 9.2))
    p.end()
    return QIcon(pm)


@lru_cache(maxsize=32)
def color_dot_icon(hexcol: str) -> QIcon:
    """Muestra circular de 14x14 px para menús de selección de color."""
    pm = QPixmap(28, 28)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(255, 255, 255, 110), 1.0))
    p.setBrush(QColor(hexcol))
    p.drawEllipse(QRectF(2, 2, 10, 10))
    p.end()
    return QIcon(pm)


# ============================================================ anotaciones
@lru_cache(maxsize=64)
def _font(size: int, bold: bool = True) -> QFont:
    f = QFont("Segoe UI")
    f.setPixelSize(size)
    f.setBold(bold)
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)
    f.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    return f


@lru_cache(maxsize=64)
def _fm(size: int, bold: bool = True) -> QFontMetrics:
    return QFontMetrics(_font(size, bold))


def _pen(color, width, cap=Qt.PenCapStyle.RoundCap) -> QPen:
    pen = QPen(QColor(color), width)
    pen.setCapStyle(cap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def _draw_mosaic(p: QPainter, a: dict, img: QImage, dpr: float, fast: bool = False):
    r = QRectF(a["p1"], a["p2"]).normalized()
    src = QRect(math.floor(r.x() * dpr), math.floor(r.y() * dpr),
                math.ceil(r.width() * dpr), math.ceil(r.height() * dpr))
    src = src.intersected(QRect(0, 0, img.width(), img.height()))
    if src.width() < 2 or src.height() < 2:
        return
    block = max(6, round(9 * dpr))
    # El pixelado se calcula una sola vez por zona y se reutiliza en cada repintado
    key = (src.x(), src.y(), src.width(), src.height(), block, fast)
    cached = a.get("_mosaic")
    if cached is not None and cached[0] == key:
        big = cached[1]
    else:
        sub = img.copy(src)
        down_mode = (Qt.TransformationMode.FastTransformation if fast
                     else Qt.TransformationMode.SmoothTransformation)
        small = sub.scaled(max(1, src.width() // block), max(1, src.height() // block),
                           Qt.AspectRatioMode.IgnoreAspectRatio,
                           down_mode)
        big = small.scaled(src.width(), src.height(),
                           Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.FastTransformation)
        a["_mosaic"] = (key, big)
    dest = QRectF(src.x() / dpr, src.y() / dpr, src.width() / dpr, src.height() / dpr)
    p.drawImage(dest, big)


def _poly(a: dict) -> QPolygonF:
    """Polígono del trazo, construido de forma incremental (no en cada cuadro)."""
    poly = a.get("_poly")
    pts = a["points"]
    if poly is None or poly.count() > len(pts):
        poly = QPolygonF(pts)
    else:
        for i in range(poly.count(), len(pts)):
            poly.append(pts[i])
    a["_poly"] = poly
    return poly


def draw_annotation(p: QPainter, a: dict, img: QImage, dpr: float, fast: bool = False):
    """Dibuja una anotación. Las coordenadas son lógicas (como el overlay)."""
    t = a["tool"]
    w = a.get("width", 3)
    p.save()
    try:
        if t == "mosaic":
            _draw_mosaic(p, a, img, dpr, fast=fast)
        elif t == "text":
            f = _font(a["size"], bold=True)
            p.setFont(f)
            p.setPen(QColor(a["color"]))
            fm = _fm(a["size"], True)
            p.drawText(QRectF(a["pos"].x() + 3, a["pos"].y() + 3, 4000, fm.height() + 8),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, a["text"])
        elif t == "step":
            col = QColor(a["color"])
            r = 11 + w * 1.2
            p.setPen(QPen(QColor(255, 255, 255, 200), 1.5))
            p.setBrush(col)
            p.drawEllipse(a["pos"], r, r)
            lum = 0.299 * col.red() + 0.587 * col.green() + 0.114 * col.blue()
            f = _font(max(9, int(r * 1.1)), bold=True)
            p.setFont(f)
            p.setPen(QColor("#111111") if lum > 150 else QColor("white"))
            p.drawText(QRectF(a["pos"].x() - r, a["pos"].y() - r, 2 * r, 2 * r),
                       Qt.AlignmentFlag.AlignCenter, str(a["n"]))
        elif t == "marker":
            col = QColor(a["color"])
            col.setAlpha(110)
            p.setPen(_pen(col, max(12, w * 3.5), Qt.PenCapStyle.FlatCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if len(a["points"]) > 1:
                p.drawPolyline(_poly(a))
        else:
            p.setPen(_pen(a["color"], w))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if t == "pen":
                pts = a["points"]
                if len(pts) == 1:
                    p.drawPoint(pts[0])
                else:
                    p.drawPolyline(_poly(a))
            elif t == "rect":
                p.drawRect(QRectF(a["p1"], a["p2"]).normalized())
            elif t == "ellipse":
                p.drawEllipse(QRectF(a["p1"], a["p2"]).normalized())
            elif t == "line":
                p.drawLine(a["p1"], a["p2"])
            elif t == "arrow":
                p1, p2 = a["p1"], a["p2"]
                dx, dy = p2.x() - p1.x(), p2.y() - p1.y()
                length = math.hypot(dx, dy)
                if length < 1:
                    return
                ang = math.atan2(dy, dx)
                size = 12 + w * 3
                base = QPointF(p2.x() - math.cos(ang) * size * 0.8,
                               p2.y() - math.sin(ang) * size * 0.8)
                if length > size * 0.8:
                    p.drawLine(p1, base)
                pts = [p2]
                for d in (math.pi - 0.5, math.pi + 0.5):
                    pts.append(QPointF(p2.x() + size * math.cos(ang + d),
                                       p2.y() + size * math.sin(ang + d)))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(a["color"]))
                p.drawPolygon(QPolygonF(pts))
    finally:
        p.restore()


# ============================================================ widgets
class Panel(QWidget):
    """Contenedor que absorbe el ratón para no iniciar selecciones debajo."""
    def mousePressEvent(self, e): e.accept()
    def mouseMoveEvent(self, e): e.accept()
    def mouseReleaseEvent(self, e): e.accept()
    def mouseDoubleClickEvent(self, e): e.accept()
    def wheelEvent(self, e): e.accept()


class Swatch(QAbstractButton):
    """Botón circular de color. col=None -> selector de color personalizado."""
    def __init__(self, color=None, tip=""):
        super().__init__()
        self.col = QColor(color) if color else None
        self.setCheckable(True)
        self.setFixedSize(26, 26)
        self.setToolTip(tip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_color(self, c):
        self.col = QColor(c)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(4.5, 4.5, -4.5, -4.5)
        if self.col is None:
            g = QConicalGradient(r.center(), 0)
            for i in range(7):
                g.setColorAt(i / 6, QColor.fromHsv(int(i / 6 * 359), 220, 255))
            p.setBrush(g)
        else:
            p.setBrush(self.col)
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.drawEllipse(r)
        if self.isChecked():
            p.setPen(QPen(QColor("white"), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5))
        elif self.underMouse():
            p.setPen(QPen(QColor(255, 255, 255, 90), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(self.rect()).adjusted(2, 2, -2, -2))


class Dot(QWidget):
    """Vista previa del color y grosor activos."""
    def __init__(self):
        super().__init__()
        self.setFixedSize(30, 30)
        self.col = QColor("white")
        self.w = 4

    def set(self, col, w):
        self.col = QColor(col)
        self.w = w
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        d = min(26, self.w + 3)
        p.setPen(QPen(QColor(255, 255, 255, 80), 1))
        p.setBrush(self.col)
        p.drawEllipse(QPointF(15, 15), d / 2, d / 2)


class TextEdit(QLineEdit):
    escaped = pyqtSignal(bool)  # True si estaba vacío (cerrar captura), False si solo canceló texto

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            was_empty = not self.text().strip()
            self.clear()
            e.accept()
            self.escaped.emit(was_empty)
            return
        super().keyPressEvent(e)


def _sep() -> QFrame:
    f = QFrame()
    f.setObjectName("sep")
    f.setFixedSize(1, 22)
    return f


# ============================================================ funciones Pro
def _gradient_pair(base_hex: str) -> tuple[QColor, QColor]:
    """Genera un degradado armónico a partir del color base seleccionado en la paleta."""
    c1 = QColor(base_hex)
    h, s, v, _ = c1.getHsv()
    if s < 35:  # blanco, gris o negro
        if v > 180:
            return QColor("#ffffff"), QColor("#cbd5e1")
        return QColor("#272a34"), QColor("#111318")
    c2 = QColor.fromHsv((h + 38) % 360, max(140, min(255, int(s * 0.92))),
                        max(160, min(255, int(v * 1.05))))
    return c1, c2


def apply_beautifier(img: QImage, dpr: float, base_color: str = ACCENT) -> QImage:
    """Envuelve la captura en un marco delgado y elegante con degradado del color
    seleccionado, esquinas redondeadas y sombra sutil (100% sin pérdida)."""
    if isinstance(base_color, int):
        base_color = PALETTE[base_color % len(PALETTE)]
    c1, c2 = _gradient_pair(base_color)
    w, h = img.width(), img.height()
    # Marco delgado y compacto (8 a 14 px lógicos, sin ser invasivo)
    pad = max(round(8 * dpr), min(round(min(w, h) * 0.07), round(14 * dpr)))
    rad = max(round(5 * dpr), min(round(8 * dpr), min(w, h) // 5))
    out = QImage(w + pad * 2, h + pad * 2, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(out)
    p.setRenderHints(QPainter.RenderHint.Antialiasing |
                     QPainter.RenderHint.SmoothPixmapTransform)

    grad = QLinearGradient(0, 0, out.width(), out.height())
    grad.setColorAt(0.0, c1)
    grad.setColorAt(1.0, c2)
    p.fillRect(out.rect(), grad)

    card = QRectF(pad, pad, w, h)
    # Sombra suave y compacta (sin anillos oscuros gruesos)
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(4, 0, -1):
        spread = i * 1.1 * dpr
        dy = i * 0.45 * dpr
        alpha = int(26 * (5 - i) / 4)
        p.setBrush(QColor(0, 0, 0, alpha))
        p.drawRoundedRect(card.adjusted(-spread, -spread + dy, spread, spread + dy),
                          rad + spread * 0.4, rad + spread * 0.4)

    # Tarjeta con esquinas redondeadas
    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(card, rad, rad)
    p.setClipPath(clip)
    p.drawImage(QPointF(pad, pad), img)
    p.restore()

    # Borde sutil de cristal
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255, 75), max(1.0, 1.0 * dpr)))
    p.drawRoundedRect(card, rad, rad)
    p.end()
    return out


def _prepare_clipboard_payloads(img: QImage) -> tuple[QImage, bytes, bytes]:
    """Prepara en cualquier hilo (sin bloquear la UI) el PNG lossless rápido y el CF_DIB."""
    clean = img.convertToFormat(QImage.Format.Format_RGB32)
    clean.setDevicePixelRatio(1.0)
    if clean.dotsPerMeterX() <= 0:
        clean.setDotsPerMeterX(3780)
        clean.setDotsPerMeterY(3780)

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    # En Qt, PNG quality=80 usa zlib nivel rápido (~4x más rápido que 6, 100% lossless)
    clean.save(buf, "PNG", 80)
    png_bytes = bytes(buf.data())
    buf.close()

    dib_bytes = b""
    if sys.platform == "win32":
        import struct
        w, h = clean.width(), clean.height()
        row_bytes = w * 4
        flipped = (clean.flipped(Qt.Orientation.Vertical)
                   if hasattr(clean, "flipped") else clean.mirrored(False, True))
        fbpl = flipped.bytesPerLine()
        fsrc = memoryview(flipped.constBits())
        if fbpl == row_bytes:
            pixel_bytes = bytes(fsrc[:row_bytes * h])
        else:
            pixel_bytes = b"".join(
                bytes(fsrc[y * fbpl:y * fbpl + row_bytes]) for y in range(h)
            )
        dib_hdr = struct.pack(
            "<IiiHHIIiiII",
            40, w, h, 1, 32, 0, row_bytes * h,
            clean.dotsPerMeterX(), clean.dotsPerMeterY(), 0, 0
        )
        dib_bytes = dib_hdr + pixel_bytes
    return clean, png_bytes, dib_bytes


def _write_clipboard_payloads(clean: QImage, png_bytes: bytes, dib_bytes: bytes) -> bool:
    """Escribe los payloads ya codificados en el portapapeles (hilo UI, < 2 ms)."""
    if sys.platform == "win32" and png_bytes:
        try:
            import ctypes
            import time

            u32 = ctypes.windll.user32
            k32 = ctypes.windll.kernel32
            GMEM_MOVEABLE = 0x0002
            CF_DIB = 8

            u32.RegisterClipboardFormatW.argtypes = [ctypes.c_wchar_p]
            u32.RegisterClipboardFormatW.restype = ctypes.c_uint
            u32.OpenClipboard.argtypes = [ctypes.c_void_p]
            u32.OpenClipboard.restype = ctypes.c_bool
            u32.EmptyClipboard.restype = ctypes.c_bool
            u32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
            u32.SetClipboardData.restype = ctypes.c_void_p
            u32.CloseClipboard.restype = ctypes.c_bool
            k32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
            k32.GlobalAlloc.restype = ctypes.c_void_p
            k32.GlobalLock.argtypes = [ctypes.c_void_p]
            k32.GlobalLock.restype = ctypes.c_void_p
            k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
            k32.GlobalUnlock.restype = ctypes.c_bool
            k32.GlobalFree.argtypes = [ctypes.c_void_p]

            def _put_global(fmt_id: int, payload: bytes) -> bool:
                hmem = k32.GlobalAlloc(GMEM_MOVEABLE, len(payload))
                if not hmem:
                    return False
                ptr = k32.GlobalLock(hmem)
                if not ptr:
                    k32.GlobalFree(hmem)
                    return False
                try:
                    ctypes.memmove(ptr, payload, len(payload))
                finally:
                    k32.GlobalUnlock(hmem)
                if not u32.SetClipboardData(fmt_id, hmem):
                    k32.GlobalFree(hmem)
                    return False
                return True

            cf_png = u32.RegisterClipboardFormatW("PNG")
            opened = False
            for _ in range(4):
                if u32.OpenClipboard(None):
                    opened = True
                    break
                time.sleep(0.02)
            if opened:
                try:
                    u32.EmptyClipboard()
                    ok_png = _put_global(cf_png, png_bytes) if cf_png else False
                    ok_dib = _put_global(CF_DIB, dib_bytes) if dib_bytes else False
                    if ok_png or ok_dib:
                        return True
                finally:
                    u32.CloseClipboard()
        except Exception:
            pass

    # Respaldo Qt (otros sistemas o si el portapapeles Win32 estaba ocupado)
    mime = QMimeData()
    if png_bytes:
        mime.setData("image/png", png_bytes)
    mime.setImageData(clean)
    QApplication.clipboard().setMimeData(mime)
    return True


def copy_image_lossless(img: QImage) -> bool:
    """Copia la imagen al portapapeles en calidad 100% sin pérdida:
    en Windows escribe el formato nativo 'PNG' (usado por WhatsApp, Discord, Chrome,
    Edge, Office y Figma) junto con CF_DIB de 32 bits sin comprimir para apps clásicas."""
    if img.isNull():
        return False
    clean, png_bytes, dib_bytes = _prepare_clipboard_payloads(img)
    return _write_clipboard_payloads(clean, png_bytes, dib_bytes)


_OCR_PS = r"""
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
function Await($op, $t) {
    $m = $asTask.MakeGenericMethod($t)
    $tk = $m.Invoke($null, @($op))
    $tk.Wait(-1) | Out-Null
    return $tk.Result
}
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:CS_OCR_IMG)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$res = Await ($eng.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
$stream.Dispose()
foreach ($line in $res.Lines) { Write-Output $line.Text }
"""


_rapid_ocr = None
_rapid_ocr_lock = threading.Lock()
_rapid_ocr_failed = False
_ocr_prewarm_started = False


def _prewarm_ocr_async():
    """Pre-carga RapidOCR en segundo plano al abrir la primera captura (no al iniciar
    Windows) para mantener baja la RAM en bandeja y acelerar la primera pulsación de O."""
    global _ocr_prewarm_started
    if _ocr_prewarm_started or _rapid_ocr is not None or _rapid_ocr_failed:
        return
    _ocr_prewarm_started = True
    threading.Thread(target=_get_rapid_ocr, daemon=True).start()


def _get_rapid_ocr():
    """Carga perezosa y segura de RapidOCR (PP-OCRv6 ONNX, 100% offline)."""
    global _rapid_ocr, _rapid_ocr_failed
    if _rapid_ocr is not None:
        return _rapid_ocr
    if _rapid_ocr_failed:
        return None
    with _rapid_ocr_lock:
        if _rapid_ocr is not None:
            return _rapid_ocr
        if _rapid_ocr_failed:
            return None
        try:
            import logging
            import rapidocr
            logging.getLogger("RapidOCR").setLevel(logging.ERROR)
            from rapidocr import RapidOCR
            models_dir = Path(rapidocr.__file__).resolve().parent / "models"
            det_model = models_dir / "PP-OCRv6_det_small.onnx"
            rec_model = models_dir / "PP-OCRv6_rec_small.onnx"
            cpu = os.cpu_count() or 4
            threads = max(2, min(6, cpu - 2 if cpu > 4 else cpu))
            params = {
                "Global.use_cls": False,
                "Global.log_level": "error",
                "EngineConfig.onnxruntime.enable_cpu_mem_arena": True,
                "EngineConfig.onnxruntime.intra_op_num_threads": threads,
                "EngineConfig.onnxruntime.inter_op_num_threads": 1,
                "Det.limit_type": "max",
                "Det.limit_side_len": 736,
                "Det.use_dilation": False,
                "Rec.rec_batch_num": 1,
            }
            if det_model.is_file():
                params["Det.model_path"] = str(det_model)
            if rec_model.is_file():
                params["Rec.model_path"] = str(rec_model)
            try:
                engine = RapidOCR(params=params)
            except Exception:
                engine = RapidOCR()
            try:
                engine._load_det_model()
                engine._load_rec_model()
            except AttributeError:
                pass
            _rapid_ocr = engine
            return _rapid_ocr
        except Exception:
            _rapid_ocr_failed = True
            return None


def _reconstruct_ocr_lines(boxes, txts) -> str:
    """Ordena los bloques detectados por RapidOCR en líneas visuales limpias
    (agrupando palabras en la misma fila horizontal de izquierda a derecha)."""
    if not txts:
        return ""
    if boxes is None or len(boxes) != len(txts):
        return "\n".join(str(t).strip() for t in txts if str(t).strip())

    items = []
    for box, txt in zip(boxes, txts):
        t = str(txt).strip()
        if not t:
            continue
        xs = [float(pt[0]) for pt in box]
        ys = [float(pt[1]) for pt in box]
        x1, x2 = min(xs), max(xs)
        y1, y2 = min(ys), max(ys)
        cy = (y1 + y2) * 0.5
        h = max(4.0, y2 - y1)
        items.append((cy, x1, x2, h, t))

    if not items:
        return ""
    items.sort(key=lambda it: (it[0], it[1]))
    lines: list[list[tuple]] = []
    for it in items:
        cy, x1, x2, h, t = it
        placed = False
        for row in reversed(lines):
            ref_cy = sum(r[0] for r in row) / len(row)
            ref_h = sum(r[3] for r in row) / len(row)
            if abs(cy - ref_cy) <= max(h, ref_h) * 0.55:
                row.append(it)
                placed = True
                break
        if not placed:
            lines.append([it])

    out_lines = []
    for row in lines:
        row.sort(key=lambda r: r[1])
        out_lines.append(" ".join(r[4] for r in row))
    return "\n".join(out_lines)


def run_rapid_ocr(img: QImage) -> str | None:
    """Extrae texto con RapidOCR (PP-OCRv6 ONNX, 100% offline).
    Devuelve None si RapidOCR no está disponible para activar el respaldo."""
    if img.isNull() or img.width() < 3 or img.height() < 3:
        return ""
    engine = _get_rapid_ocr()
    if engine is None:
        return None
    try:
        import numpy as np

        work = img
        max_side = max(work.width(), work.height())
        # Solo escalar recortes muy pequeños o reducir capturas enormes (1080p/4K)
        if work.height() < 42 or work.width() < 140:
            scale = min(2.0, 960.0 / max(1, max_side))
            if scale > 1.1:
                work = work.scaled(round(work.width() * scale), round(work.height() * scale),
                                   Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
        elif max_side > 1360:
            scale = 1360.0 / max_side
            work = work.scaled(round(work.width() * scale), round(work.height() * scale),
                               Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
        # Margen limpio en BGR888 directo (evita copia e inversión RGB->BGR en Python)
        pad = 16
        padded = QImage(work.width() + pad * 2, work.height() + pad * 2,
                        QImage.Format.Format_BGR888)
        bg_col = work.pixelColor(0, 0) if not work.isNull() else QColor("white")
        padded.fill(bg_col)
        p = QPainter(padded)
        p.drawImage(pad, pad, work)
        p.end()

        bpl = padded.bytesPerLine()
        w, h = padded.width(), padded.height()
        bgr = np.frombuffer(padded.constBits(), dtype=np.uint8, count=bpl * h).reshape((h, bpl))[:, :w * 3].reshape((h, w, 3))
        if not bgr.flags["C_CONTIGUOUS"]:
            bgr = np.ascontiguousarray(bgr)

        res = engine(bgr)
        if res is None or not getattr(res, "txts", None):
            return ""
        return _reconstruct_ocr_lines(getattr(res, "boxes", None), res.txts)
    except Exception:
        return None


def run_windows_ocr(img: QImage) -> str:
    """Respaldo: extrae texto usando el motor OCR nativo de Windows con preprocesamiento
    (escalado 2.5-3x, inversión automática de modo oscuro y contraste mejorado)."""
    if sys.platform != "win32" or img.isNull():
        return ""
    scale = min(3.0, 2200.0 / max(1, max(img.width(), img.height())))
    scale = max(1.0, scale)
    work = img.scaled(round(img.width() * scale), round(img.height() * scale),
                      Qt.AspectRatioMode.KeepAspectRatio,
                      Qt.TransformationMode.SmoothTransformation) if scale > 1.05 else img
    gray = work.convertToFormat(QImage.Format.Format_Grayscale8)
    bpl = gray.bytesPerLine()
    w, h = gray.width(), gray.height()
    raw = bytes(gray.constBits())
    # Muestreo rápido por histograma + bytes.translate en C (evita bucles Python que bloquean el GIL)
    step = max(1, len(raw) // 8192)
    sample_bytes = raw[::step]
    hist = [sample_bytes.count(i) for i in range(256)]
    total = max(1, len(sample_bytes))
    mean_luma = sum(i * c for i, c in enumerate(hist)) / total
    invert = mean_luma < 128
    lo_target, hi_target = int(total * 0.02), int(total * 0.98)
    acc, lo, hi = 0, 0, 255
    for i, c in enumerate(hist):
        acc += c
        if acc >= lo_target:
            lo = i
            break
    acc = 0
    for i, c in enumerate(hist):
        acc += c
        if acc >= hi_target:
            hi = i
            break
    span = max(1, hi - lo)
    base_lo = (255 - hi) if invert else lo
    lut = bytes(
        max(0, min(255, round((((255 - v) if invert else v) - base_lo) * 255.0 / span)))
        for v in range(256)
    )
    translated = raw.translate(lut)
    out_gray = QImage(translated, w, h, bpl, QImage.Format.Format_Grayscale8).copy()

    pad = 40
    padded = QImage(w + pad * 2, h + pad * 2, QImage.Format.Format_RGB32)
    padded.fill(QColor("white"))
    p = QPainter(padded)
    p.drawImage(pad, pad, out_gray)
    p.end()

    tmp = tempfile.NamedTemporaryFile(suffix=".bmp", delete=False)
    tmp.close()
    try:
        padded.save(tmp.name, "BMP")
        env = os.environ.copy()
        env["CS_OCR_IMG"] = tmp.name
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", _OCR_PS],
            capture_output=True, text=True, encoding="utf-8", env=env,
            creationflags=flags, timeout=15)
        return r.stdout.strip()
    except Exception:
        return ""
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


def run_ocr(img: QImage) -> str:
    """Ejecuta RapidOCR (PP-OCRv6 ONNX) y solo usa Windows OCR si RapidOCR no está disponible."""
    txt = run_rapid_ocr(img)
    if txt is not None:
        return txt
    return run_windows_ocr(img)


def decode_qr(img: QImage) -> str:
    """Decodifica un código QR desde una QImage y devuelve su contenido (o '' si no existe)."""
    if img is None or img.isNull() or img.width() <= 0 or img.height() <= 0:
        return ""
    try:
        import cv2
        import numpy as np

        gray_img = img.convertToFormat(QImage.Format.Format_Grayscale8)
        w, h = gray_img.width(), gray_img.height()
        bpl = gray_img.bytesPerLine()
        gray = np.frombuffer(gray_img.constBits(), dtype=np.uint8, count=bpl * h)
        gray = gray.reshape((h, bpl))[:, :w]
        if not gray.flags["C_CONTIGUOUS"]:
            gray = np.ascontiguousarray(gray)

        max_side = max(w, h)
        if max_side > 1200:
            scale = 1000.0 / max_side
            work = cv2.resize(
                gray,
                (max(1, round(w * scale)), max(1, round(h * scale))),
                interpolation=cv2.INTER_AREA,
            )
        else:
            work = gray

        # Salida rápida en < 1 ms para áreas sólidas / sin contraste
        if float(work[::4, ::4].std()) < 8.0:
            return ""

        detector = cv2.QRCodeDetector()
        txt, _, _ = detector.detectAndDecode(work)
        if txt:
            return txt.strip()

        ok_multi, infos, _, _ = detector.detectAndDecodeMulti(work)
        if ok_multi and infos:
            unique = list(dict.fromkeys(s.strip() for s in infos if s and s.strip()))
            if unique:
                return "\n".join(unique)

        if max_side > 1200:
            txt, _, _ = detector.detectAndDecode(gray)
            if txt:
                return txt.strip()

        if max_side < 520:
            up = cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_LINEAR)
            txt, _, _ = detector.detectAndDecode(up)
            if txt:
                return txt.strip()

        inv = 255 - work
        txt, _, _ = detector.detectAndDecode(inv)
        if txt:
            return txt.strip()
        return ""
    except Exception:
        return ""


class PinnedWindow(QWidget):
    """Captura flotante fijada (Pin to screen) estilo Canva:
    - 3 puntitos (⋯) AFUERA de la captura (arriba/abajo/izq/der según posición en pantalla)
      para no tapar ni un solo píxel del contenido.
    - Tiradores en las esquinas y bordes para agrandarla o achicarla arrastrando como en Canva.
    - Presionar 'X' (mientras la arrastras o encima) o 'Esc' la elimina al instante.
    - Permite dejarla con borde fino (1.5 px) de cualquier color de la paleta o SIN BORDE."""
    closed = pyqtSignal(object)
    saved = pyqtSignal(str)
    copy_requested = pyqtSignal(QImage, bool)
    save_requested = pyqtSignal(QImage, str, bool)
    message = pyqtSignal(str)
    ocr_requested = pyqtSignal(QImage)
    qr_requested = pyqtSignal(QImage)

    PAD = 28  # Margen transparente exterior para los 3 puntitos y tiradores tipo Canva

    def __init__(self, img: QImage, pos: QPoint, dpr: float, border_color: str | None = ACCENT):
        super().__init__()
        self.raw_img = img
        self.dpr = dpr
        self.border_color: str | None = QColor(border_color).name() if border_color else None
        self.base_w = max(32, round(img.width() / dpr))
        self.base_h = max(24, round(img.height() / dpr))
        self.img_w = self.base_w
        self.img_h = self.base_h
        self.opac = 1.0
        self._drag_mode: str | None = None   # "move" o clave de tirador ("tl","br",...)
        self._drag_origin = QPoint()
        self._drag_start_geom = QRect()
        self._hover = False
        self._dots_hover = False
        self._cur_cursor: Qt.CursorShape | None = None
        self._cached_dots_rect: QRectF | None = None
        self._badge = ""
        self._badge_timer = QTimer(self)
        self._badge_timer.setSingleShot(True)
        self._badge_timer.timeout.connect(self._clear_badge)

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint |
                            Qt.WindowType.WindowStaysOnTopHint |
                            Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setGeometry(pos.x() - self.PAD, pos.y() - self.PAD,
                         self.img_w + self.PAD * 2, self.img_h + self.PAD * 2)
        self._refresh_dots_rect()

    def _img_rect(self) -> QRect:
        return QRect(self.PAD, self.PAD, self.img_w, self.img_h)

    def _refresh_dots_rect(self):
        """Recalcula el botón de 3 puntitos (⋯) solo al mover/redimensionar la ventana."""
        ir = self._img_rect()
        bw, bh = 24, 18
        scr = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
        sg = scr.geometry() if scr else QRect(0, 0, 1920, 1080)
        g = self.geometry()
        if g.top() + ir.top() - bh - 6 >= sg.top() + 8:
            self._cached_dots_rect = QRectF(ir.right() - bw + 1, ir.top() - bh - 5, bw, bh)
        elif g.top() + ir.bottom() + bh + 6 <= sg.bottom() - 8:
            self._cached_dots_rect = QRectF(ir.right() - bw + 1, ir.bottom() + 5, bw, bh)
        elif g.left() + ir.right() + bw + 6 <= sg.right() - 8:
            self._cached_dots_rect = QRectF(ir.right() + 5, ir.top(), bw, bh)
        else:
            self._cached_dots_rect = QRectF(ir.left() - bw - 5, ir.top(), bw, bh)

    def _dots_rect(self) -> QRectF:
        if self._cached_dots_rect is None:
            self._refresh_dots_rect()
        return self._cached_dots_rect

    def moveEvent(self, e):
        super().moveEvent(e)
        self._refresh_dots_rect()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._refresh_dots_rect()

    def _handle_points(self) -> dict[str, tuple[float, float]]:
        ir = self._img_rect()
        l, t, r, b = ir.left(), ir.top(), ir.right() + 1, ir.bottom() + 1
        cx, cy = (l + r) / 2, (t + b) / 2
        return {"tl": (l, t), "t": (cx, t), "tr": (r, t), "l": (l, cy),
                "r": (r, cy), "bl": (l, b), "b": (cx, b), "br": (r, b)}

    def _hit_handle(self, pt: QPointF) -> str | None:
        for k, (x, y) in self._handle_points().items():
            if abs(pt.x() - x) <= 7 and abs(pt.y() - y) <= 7:
                return k
        return None

    def cycle_border_color(self):
        """Recorre los colores del marco en loop y al final incluye 'Sin borde'."""
        self.border_color = next_border_color(self.border_color)
        self._flash("Borde: " + self.border_color.upper() if self.border_color else "Sin borde")
        self.update()

    def set_no_border(self):
        self.border_color = None
        self._flash("Sin borde")
        self.update()

    def _flash(self, text: str):
        self._badge = text
        self._badge_timer.start(1000)
        self.update()

    def _clear_badge(self):
        self._badge = ""
        self.update()

    def _set_size(self, nw: int, nh: int, top_left: QPoint | None = None):
        self.img_w = max(32, min(4000, nw))
        self.img_h = max(24, min(4000, nh))
        if top_left is not None:
            self.setGeometry(top_left.x(), top_left.y(),
                             self.img_w + self.PAD * 2, self.img_h + self.PAD * 2)
        else:
            self.resize(self.img_w + self.PAD * 2, self.img_h + self.PAD * 2)
        self.update()

    def _set_opac(self, o: float):
        self.opac = max(0.25, min(1.0, round(o, 2)))
        self.setWindowOpacity(self.opac)
        self._flash(f"{round(self.opac * 100)}%")

    def copy_img(self):
        self._flash("Copiada")
        self.copy_requested.emit(self.raw_img, False)

    def save_img(self):
        folder = get_save_dir()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"captura_{datetime.now():%Y-%m-%d_%H-%M-%S}.png"
            self._flash("Guardada")
            self.save_requested.emit(self.raw_img, str(path), False)
        except OSError:
            self.message.emit("No se pudo acceder a la carpeta de capturas")

    def enterEvent(self, _):
        self._hover = True
        self.update()

    def leaveEvent(self, _):
        self._hover = False
        self._dots_hover = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        is_resizing = bool(self._drag_mode and self._drag_mode != "move")
        is_scaled = (self.img_w != self.base_w) or (self.img_h != self.base_h)
        # Durante redimensionado activo usar escalado rápido; al soltar se suaviza en alta calidad
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, is_scaled and not is_resizing)
        ir = QRectF(self._img_rect())
        p.drawImage(ir, self.raw_img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Borde fino opcional (1.5 px) o totalmente sin borde
        if self.border_color:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(self.border_color), 1.5))
            p.drawRect(ir.adjusted(0.5, 0.5, -0.5, -0.5))

        # Tiradores tipo Canva en las esquinas cuando pasas el cursor
        if self._hover and self._drag_mode != "move":
            p.setPen(QPen(QColor(ACCENT), 1.2))
            p.setBrush(QColor("white"))
            for k in ("tl", "tr", "bl", "br"):
                x, y = self._handle_points()[k]
                p.drawRoundedRect(QRectF(x - 3.5, y - 3.5, 7, 7), 1.5, 1.5)

        # Botón de 3 puntitos (⋯) AFUERA de la captura (nunca tapa contenido)
        dr = self._dots_rect()
        p.setPen(Qt.PenStyle.NoPen)
        if self._dots_hover:
            p.setBrush(QColor(ACCENT))
            dot_col = QColor("white")
        elif self._hover:
            p.setBrush(QColor(24, 26, 34, 230))
            dot_col = QColor("#e8e8ee")
        else:
            p.setBrush(QColor(24, 26, 34, 110))
            dot_col = QColor(255, 255, 255, 160)
        p.drawRoundedRect(dr, 6, 6)
        p.setBrush(dot_col)
        cy = dr.center().y()
        for dx in (-5.5, 0.0, 5.5):
            p.drawEllipse(QPointF(dr.center().x() + dx, cy), 1.6, 1.6)

        # Etiqueta corta AFUERA de la captura al arrastrar o avisar
        msg = "X: eliminar" if self._drag_mode == "move" else self._badge
        if msg:
            f = _font(10, bold=True)
            p.setFont(f)
            bw = _fm(10, True).horizontalAdvance(msg) + 12
            bx = dr.left() - bw - 4 if dr.left() - bw - 4 >= 2 else dr.right() + 4
            br = QRectF(bx, dr.top(), bw, dr.height())
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(20, 22, 28, 225))
            p.drawRoundedRect(br, 5, 5)
            p.setPen(QColor("#fca5a5") if self._drag_mode == "move" else QColor("white"))
            p.drawText(br, Qt.AlignmentFlag.AlignCenter, msg)

    def mousePressEvent(self, e):
        self.activateWindow()
        self.setFocus()
        pos = e.position()
        if e.button() == Qt.MouseButton.LeftButton:
            if self._dots_rect().contains(pos):
                self._show_menu(e.globalPosition().toPoint())
                return
            h = self._hit_handle(pos)
            if h:
                self._drag_mode = h
                self._drag_origin = e.globalPosition().toPoint()
                self._drag_start_geom = QRect(self.x() + self.PAD, self.y() + self.PAD,
                                              self.img_w, self.img_h)
                e.accept()
                return
            if QRectF(self._img_rect()).contains(pos):
                self._drag_mode = "move"
                self._drag_origin = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
                self.update()
                e.accept()
        elif e.button() == Qt.MouseButton.RightButton:
            self._show_menu(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        pos = e.position()
        gpos = e.globalPosition().toPoint()
        if self._drag_mode == "move" and (e.buttons() & Qt.MouseButton.LeftButton):
            self.move(gpos - self._drag_origin)
            e.accept()
            return
        if self._drag_mode and self._drag_mode != "move" and (e.buttons() & Qt.MouseButton.LeftButton):
            # Redimensionar estilo Canva desde cualquier esquina o borde
            o = self._drag_start_geom
            dx = gpos.x() - self._drag_origin.x()
            dy = gpos.y() - self._drag_origin.y()
            l, t, r, b = o.left(), o.top(), o.right() + 1, o.bottom() + 1
            h = self._drag_mode
            if "l" in h:
                l = min(r - 32, l + dx)
            if "r" in h:
                r = max(l + 32, r + dx)
            if "t" in h:
                t = min(b - 24, t + dy)
            if "b" in h:
                b = max(t + 24, b + dy)
            nw, nh = max(32, r - l), max(24, b - t)
            # En las 4 esquinas mantiene proporción como Canva (Shift = libre)
            if len(h) == 2 and not (e.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                ratio = self.base_w / max(1, self.base_h)
                nh = max(24, round(nw / ratio))
                if "t" in h:
                    t = b - nh
            self._set_size(nw, nh, QPoint(l - self.PAD, t - self.PAD))
            e.accept()
            return

        dots_hov = self._dots_rect().contains(pos)
        if dots_hov != self._dots_hover:
            self._dots_hover = dots_hov
            self.update()
        if dots_hov:
            cur = Qt.CursorShape.PointingHandCursor
        else:
            h = self._hit_handle(pos)
            if h:
                cur = HANDLE_CURSORS[h]
            elif QRectF(self._img_rect()).contains(pos):
                cur = Qt.CursorShape.SizeAllCursor
            else:
                cur = Qt.CursorShape.ArrowCursor
        if cur != self._cur_cursor:
            self._cur_cursor = cur
            self.setCursor(cur)

    def mouseReleaseEvent(self, _):
        if self._drag_mode is not None:
            self._drag_mode = None
            self.update()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and QRectF(self._img_rect()).contains(e.position()):
            self.copy_img()

    def wheelEvent(self, e):
        step = 1 if e.angleDelta().y() > 0 else -1
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._set_opac(self.opac + step * 0.1)
        else:
            factor = 1.12 if step > 0 else 1 / 1.12
            self._set_size(round(self.img_w * factor), round(self.img_h * factor))

    def keyPressEvent(self, e):
        k = e.key()
        ctrl = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        t = e.text().lower()
        if k in (Qt.Key.Key_Escape, Qt.Key.Key_Delete, Qt.Key.Key_Backspace) or (not ctrl and t == "x"):
            self.close_pin()
        elif (ctrl and k == Qt.Key.Key_C) or k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.copy_img()
        elif ctrl and k == Qt.Key.Key_S:
            self.save_img()
        elif k == Qt.Key.Key_O:
            self._flash("OCR…")
            self.ocr_requested.emit(self.raw_img)
        elif k == Qt.Key.Key_Q:
            self._flash("QR…")
            self.qr_requested.emit(self.raw_img)
        elif t == "b":
            self.cycle_border_color()
        elif not ctrl and t.isdigit() and 1 <= int(t) <= len(PALETTE):
            self.border_color = PALETTE[int(t) - 1]
            self.update()
        elif k == Qt.Key.Key_0:
            self._set_opac(1.0)
            self._set_size(self.base_w, self.base_h)

    def _show_menu(self, gpos: QPoint):
        m = QMenu(self)
        m.addAction("Eliminar  (X / Esc)", self.close_pin)
        m.addSeparator()
        m.addAction("Sin borde", self.set_no_border)
        m.addAction(color_dot_icon(ACCENT), f"Color original ({ACCENT})",
                    lambda: (setattr(self, "border_color", ACCENT),
                             self._flash("Borde: " + ACCENT), self.update()))
        m.addAction("Cambiar color de borde en loop  (B)", self.cycle_border_color)
        m.addAction("Tamaño original 100%  (0)", lambda: self._set_size(self.base_w, self.base_h))
        m.addSeparator()
        m.addAction("Copiar  (Doble clic / Ctrl+C)", self.copy_img)
        m.addAction("Guardar  (Ctrl+S)", self.save_img)
        m.addAction("Extraer texto OCR  (O)", lambda: (
            self._flash("OCR…"), self.ocr_requested.emit(self.raw_img)))
        m.addAction("Copiar QR  (Q)", lambda: (
            self._flash("QR…"), self.qr_requested.emit(self.raw_img)))
        for pct in (100, 75, 50):
            m.addAction(f"Opacidad {pct}%", lambda p=pct: self._set_opac(p / 100))
        m.exec(gpos)

    def close_pin(self):
        self.hide()
        self.closed.emit(self)
        self.deleteLater()


# ============================================================ overlay
class Overlay(QWidget):
    closed = pyqtSignal()
    message = pyqtSignal(str)
    saved = pyqtSignal(str)   # emitida con la ruta completa al guardar con éxito
    copy_requested = pyqtSignal(QImage, bool)  # (img, notify)
    save_requested = pyqtSignal(QImage, str, bool)  # (img, path, also_copy)
    pinned = pyqtSignal(QImage, QPoint, float, str)
    ocr_requested = pyqtSignal(QImage)
    qr_requested = pyqtSignal(QImage)
    dialog_active = pyqtSignal(bool)
    settings_requested = pyqtSignal(str)

    def __init__(self, pixmap: QPixmap, screen):
        super().__init__()
        self.dpr = pixmap.devicePixelRatio()
        # Una sola copia en píxeles físicos (calidad completa): se usa para pintar,
        # recortar, la lupa y el pixelado. Sin buffer dim duplicado (ahorra 50% RAM).
        self.img = pixmap.toImage()
        self.img.setDevicePixelRatio(1.0)
        self._layer: QImage | None = None      # caché de anotaciones terminadas
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint |
                            Qt.WindowType.WindowStaysOnTopHint |
                            Qt.WindowType.Tool)
        self.setGeometry(screen.geometry())
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        s = cfg()
        self.pen_color = QColor(s.value("color", PALETTE[0], type=str)).name()
        self.pen_w = max(1, min(20, s.value("width", 4, type=int)))
        self.custom_color = s.value("custom_color", "", type=str)
        saved_border = s.value("border_color", ACCENT, type=str)
        self.border_color: str | None = QColor(saved_border).name() if saved_border else None

        self.sel: QRect | None = None
        self.drag: dict | None = None
        self.tool = "select"
        self.annots: list[dict] = []
        self.redo_stack: list[dict] = []
        self.cur: dict | None = None
        self.text_edit: TextEdit | None = None
        self.text_pos = QPointF()
        self.text_size = 16
        self.text_color = "#ffffff"
        self._closing = False
        self._exit_hover = False
        self._cur_cursor: Qt.CursorShape | None = Qt.CursorShape.CrossCursor
        self._top_bar_hidden = False
        self._top_bar_guard = QRect()
        self._move_offset = QPointF(0.0, 0.0)
        self.mouse = QPointF(QCursor.pos() - screen.geometry().topLeft())
        # El overlay pinta todos sus píxeles: Qt no necesita borrar el fondo antes
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)

        self._build_toolbar()
        self._width_dirty = False
        # QShortcut en C++ en vez de installEventFilter en QApplication (evita pasar
        # miles de eventos por segundo por Python).
        self._esc_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self._esc_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._esc_shortcut.activated.connect(self._on_escape_shortcut)

    def _on_escape_shortcut(self):
        if self._closing:
            return
        if self.text_edit is not None and self.text_edit.isVisible():
            was_empty = not self.text_edit.text().strip()
            self.text_edit.clear()
            self._on_text_escaped(was_empty)
        else:
            self.cancel()

    # ---------- UI ----------
    def _tbtn(self, icon_key: str, tip: str, checkable=False) -> QToolButton:
        b = QToolButton()
        b.setIcon(tool_icon(icon_key))
        b.setIconSize(QSize(22, 22))
        b.setFixedSize(34, 34)
        b.setToolTip(tip)
        b.setCheckable(checkable)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        return b

    def _build_toolbar(self):
        self.bar = Panel(self)
        self.bar.setObjectName("bar")
        self.bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.bar.setStyleSheet(BAR_QSS)
        self.bar.setCursor(Qt.CursorShape.ArrowCursor)
        self.bar.setMouseTracking(True)
        root = QVBoxLayout(self.bar)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # ---- fila 1: herramientas + acciones
        row1 = QHBoxLayout()
        row1.setSpacing(2)
        self.tool_group = QButtonGroup(self)
        self.tool_btns = {}
        for key, label, sc in TOOLS:
            b = self._tbtn(key, f"{label}  ({sc})", checkable=True)
            b.setChecked(key == self.tool)
            b.clicked.connect(lambda _, k=key: self._set_tool(k))
            self.tool_group.addButton(b)
            self.tool_btns[key] = b
            row1.addWidget(b)
        row1.addSpacing(6)
        row1.addWidget(_sep())
        row1.addSpacing(6)
        self.undo_btn = self._tbtn("undo", "Deshacer  (Ctrl+Z)")
        self.undo_btn.clicked.connect(self.undo)
        self.redo_btn = self._tbtn("redo", "Rehacer  (Ctrl+Shift+Z)")
        self.redo_btn.clicked.connect(self.redo)
        row1.addWidget(self.undo_btn)
        row1.addWidget(self.redo_btn)
        row1.addSpacing(6)
        row1.addWidget(_sep())
        row1.addSpacing(6)
        self.beautify_btn = self._tbtn("beautify", "", checkable=False)
        self.beautify_btn.clicked.connect(self._step_border_loop)
        self.beautify_btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.beautify_btn.customContextMenuRequested.connect(self._show_border_menu)
        self._refresh_border_btn()
        self.pin_btn = self._tbtn("pin", "Fijar captura flotante en pantalla (solo borde)  (F)")
        self.pin_btn.clicked.connect(self.pin_capture)
        self.ocr_btn = self._tbtn("ocr", "Extraer texto de la imagen al portapapeles (OCR)  (O)")
        self.ocr_btn.clicked.connect(self.ocr_capture)
        self.qr_btn = self._tbtn("qr", "Copiar contenido de código QR al portapapeles  (Q)")
        self.qr_btn.clicked.connect(self.qr_capture)
        row1.addWidget(self.beautify_btn)
        row1.addWidget(self.pin_btn)
        row1.addWidget(self.ocr_btn)
        row1.addWidget(self.qr_btn)
        row1.addSpacing(6)
        row1.addWidget(_sep())
        row1.addSpacing(6)
        self.folder_btn = self._tbtn("folder", "")
        self.folder_btn.clicked.connect(self._change_folder)
        row1.addWidget(self.folder_btn)
        self.settings_btn = self._tbtn("settings", "Ajustes: cambiar tecla, carpeta o ver tutorial")
        self.settings_btn.clicked.connect(self._show_settings_menu)
        row1.addWidget(self.settings_btn)
        row1.addSpacing(4)
        for name, text, icon, fn in (("copy", "Copiar", "copy", self.copy),
                                     ("save", "Guardar", "save", self.save)):
            b = QToolButton()
            b.setObjectName(name)
            b.setText(text)
            b.setIcon(tool_icon(icon, "#ffffff"))
            b.setIconSize(QSize(20, 20))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b.setFixedHeight(34)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(fn)
            row1.addWidget(b)
            setattr(self, name + "_btn", b)
        self.copy_btn.setToolTip("Copiar al portapapeles sin pérdida  (Enter / Ctrl+C)\nGuardar y copiar  (Ctrl+Shift+C)")
        root.addLayout(row1)

        # ---- barra superior permanente con accesos "⚙ Tecla / Carpeta" y "✕ Salir (Esc)"
        self.top_bar = Panel(self)
        self.top_bar.setObjectName("topbar")
        self.top_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.top_bar.setStyleSheet(BAR_QSS)
        self.top_bar.setCursor(Qt.CursorShape.ArrowCursor)
        tb_lay = QHBoxLayout(self.top_bar)
        tb_lay.setContentsMargins(14, 6, 8, 6)
        tb_lay.setSpacing(8)
        lbl_hint = QLabel("Arrastra para seleccionar el área   ·   Clic derecho o Esc para salir")
        lbl_hint.setObjectName("tophint")
        tb_lay.addWidget(lbl_hint)
        self.top_cfg_btn = QToolButton()
        self.top_cfg_btn.setObjectName("topcfg")
        self.top_cfg_btn.setText("Tecla / Carpeta")
        self.top_cfg_btn.setIcon(tool_icon("settings", "#e8e8ee"))
        self.top_cfg_btn.setIconSize(QSize(15, 15))
        self.top_cfg_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.top_cfg_btn.setFixedHeight(30)
        self.top_cfg_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.top_cfg_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.top_cfg_btn.setToolTip("Cambiar tecla de captura, carpeta de guardado o abrir tutorial")
        self.top_cfg_btn.clicked.connect(self._show_top_settings_menu)
        tb_lay.addWidget(self.top_cfg_btn)
        self.top_exit_btn = QToolButton()
        self.top_exit_btn.setObjectName("close")
        self.top_exit_btn.setText("Salir (Esc)")
        self.top_exit_btn.setIcon(tool_icon("close", "#ffffff"))
        self.top_exit_btn.setIconSize(QSize(16, 16))
        self.top_exit_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.top_exit_btn.setFixedHeight(30)
        self.top_exit_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.top_exit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.top_exit_btn.setToolTip("Cerrar captura  (Esc)")
        self.top_exit_btn.clicked.connect(self.cancel)
        tb_lay.addWidget(self.top_exit_btn)
        self.top_bar.adjustSize()
        self._init_top_bar_geom()
        self._place_top_bar()

        # ---- fila 2: colores y grosor (se oculta con la herramienta Área)
        self.row2 = QWidget()
        r2 = QHBoxLayout(self.row2)
        r2.setContentsMargins(2, 0, 2, 0)
        r2.setSpacing(2)
        self.swatch_group = QButtonGroup(self)
        self.swatch_group.setExclusive(True)
        self.swatches = []
        for i, hexcol in enumerate(PALETTE):
            sw = Swatch(hexcol, f"Color de letras y marcas: {hexcol}  ({i + 1})")
            sw.clicked.connect(lambda _, s=sw: self._pick_swatch(s))
            self.swatch_group.addButton(sw)
            self.swatches.append(sw)
            r2.addWidget(sw)
        self.custom_sw = Swatch(None, "Color personalizado para letras y marcas (clic para elegir)")
        if self.custom_color:
            self.custom_sw.set_color(self.custom_color)
        self.custom_sw.clicked.connect(lambda _: self._pick_swatch(self.custom_sw))
        self.swatch_group.addButton(self.custom_sw)
        r2.addWidget(self.custom_sw)
        r2.addSpacing(8)
        r2.addWidget(_sep())
        r2.addSpacing(8)
        r2.addWidget(QLabel("Grosor"))
        self.wslider = QSlider(Qt.Orientation.Horizontal)
        self.wslider.setRange(1, 20)
        self.wslider.setValue(self.pen_w)
        self.wslider.setFixedWidth(110)
        self.wslider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.wslider.setToolTip("Grosor del trazo (también con - / + o la rueda del ratón)")
        self.wslider.valueChanged.connect(self._set_width)
        r2.addWidget(self.wslider)
        r2.addSpacing(4)
        wstep = QFrame()
        wstep.setObjectName("wstep")
        ws_lay = QHBoxLayout(wstep)
        ws_lay.setContentsMargins(2, 2, 2, 2)
        ws_lay.setSpacing(1)
        self.wminus_btn = self._tbtn("minus", "Disminuir grosor  (-)")
        self.wminus_btn.setObjectName("wminus")
        self.wminus_btn.setFixedSize(24, 22)
        self.wminus_btn.setIconSize(QSize(16, 16))
        self.wminus_btn.setAutoRepeat(True)
        self.wminus_btn.setAutoRepeatDelay(300)
        self.wminus_btn.setAutoRepeatInterval(60)
        self.wminus_btn.clicked.connect(lambda: self.wslider.setValue(self.pen_w - 1))
        wsep = _sep()
        wsep.setFixedSize(1, 14)
        self.wplus_btn = self._tbtn("plus", "Aumentar grosor  (+)")
        self.wplus_btn.setObjectName("wplus")
        self.wplus_btn.setFixedSize(24, 22)
        self.wplus_btn.setIconSize(QSize(16, 16))
        self.wplus_btn.setAutoRepeat(True)
        self.wplus_btn.setAutoRepeatDelay(300)
        self.wplus_btn.setAutoRepeatInterval(60)
        self.wplus_btn.clicked.connect(lambda: self.wslider.setValue(self.pen_w + 1))
        ws_lay.addWidget(self.wminus_btn)
        ws_lay.addWidget(wsep)
        ws_lay.addWidget(self.wplus_btn)
        r2.addWidget(wstep)
        r2.addSpacing(4)
        self.wlabel = QLabel()
        self.wlabel.setFixedWidth(34)
        r2.addWidget(self.wlabel)
        self.dot = Dot()
        self.dot.setToolTip("Color y grosor de letras y marcas")
        r2.addWidget(self.dot)
        r2.addStretch()
        root.addWidget(self.row2)

        self._sync_swatches()
        self._set_width(self.pen_w)
        self._refresh_folder_tips()
        self._annots_changed()
        self.row2.setVisible(True)
        self.bar.hide()

    def _refresh_folder_tips(self):
        d = get_save_dir()
        self.folder_btn.setToolTip(f"Carpeta de guardado:\n{d}\n(clic para cambiarla)")
        self.save_btn.setToolTip(
            f"Guardar en {d}\n(Ctrl+S)  ·  Guardar como…  (Ctrl+Shift+S)")

    def _refresh_undo(self):
        self.undo_btn.setEnabled(bool(self.annots))
        self.redo_btn.setEnabled(bool(self.redo_stack))

    def _annots_changed(self, appended: dict | None = None):
        """Llamar cada vez que cambia la lista de anotaciones terminadas.
        Si se pasa `appended` y la capa ya existe, pinta incrementalmente solo esa
        anotación sin recrear la imagen completa de pantalla."""
        if appended is not None and self._layer is not None:
            q = QPainter(self._layer)
            q.setRenderHints(QPainter.RenderHint.Antialiasing |
                             QPainter.RenderHint.TextAntialiasing |
                             QPainter.RenderHint.SmoothPixmapTransform)
            draw_annotation(q, appended, self.img, self.dpr)
            q.end()
        else:
            self._layer = None
        self._refresh_undo()

    # ---------- estado: herramienta / color / grosor ----------
    def _set_tool(self, k):
        self._commit_text()
        self.tool = k
        self.tool_btns[k].setChecked(True)
        if self.sel:
            self._place_bar()
        self.update()

    def _set_width(self, v):
        self.pen_w = max(1, min(20, int(v)))
        self.wlabel.setText(f"{self.pen_w} px")
        self.dot.set(self.pen_color, self.pen_w)
        self.wminus_btn.setEnabled(self.pen_w > 1)
        self.wplus_btn.setEnabled(self.pen_w < 20)
        self._width_dirty = True       # se guarda al cerrar, no en cada paso del slider

    def _set_color(self, c):
        """Cambia SOLO el color de las letras y marcas (sin alterar el marco)."""
        self.pen_color = QColor(c).name()
        cfg().setValue("color", self.pen_color)
        self._sync_swatches()
        self.dot.set(self.pen_color, self.pen_w)
        if self.text_edit is not None:
            self.text_color = self.pen_color
            self.text_edit.setStyleSheet(
                f"QLineEdit{{background:rgba(0,0,0,70);color:{self.text_color};"
                f"border:1px dashed {self.text_color};padding:0px 2px;"
                f"selection-background-color:{ACCENT};}}")
        self.update()

    def _sync_swatches(self):
        target = None
        for sw in self.swatches:
            if sw.col.name() == self.pen_color:
                target = sw
        if target is None:
            self.custom_sw.set_color(self.pen_color)
            target = self.custom_sw
        target.setChecked(True)
        for sw in self.swatches + [self.custom_sw]:
            sw.update()

    def _pick_color_dialog(self, initial: str, title: str) -> QColor:
        """Abre QColorDialog Qt por encima del overlay sin bloquear la captura."""
        self.dialog_active.emit(True)
        try:
            dlg = QColorDialog(QColor(initial), self)
            dlg.setWindowTitle(title)
            dlg.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog, True)
            dlg.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
            ok = dlg.exec()
            c = dlg.selectedColor() if ok else QColor()
        finally:
            self.dialog_active.emit(False)
            force_foreground_window(self)
        return c

    def _pick_swatch(self, sw: Swatch):
        if sw is self.custom_sw:
            c = self._pick_color_dialog(self.pen_color, "Elige color para letras y marcas")
            if c.isValid():
                self.custom_sw.set_color(c)
                cfg().setValue("custom_color", c.name())
                self._set_color(c.name())
            else:
                self._sync_swatches()
        else:
            self._set_color(sw.col.name())

    def _refresh_border_btn(self):
        self.beautify_btn.setIcon(border_wheel_icon(self.border_color))
        estado = self.border_color.upper() if self.border_color else "Sin borde"
        self.beautify_btn.setToolTip(
            f"Color del marco: {estado}  (B)\n"
            "(Solo cambia el marco; la paleta de abajo cambia letras y marcas)\n"
            "· Clic o B: siguiente color del marco en loop\n"
            "· Clic derecho: menú del marco / elegir color\n"
            "· Shift+B: dejar Sin borde")

    def _set_border_color(self, c: str | None):
        """Cambia SOLO el color del marco (o Sin borde), sin alterar letras ni marcas."""
        self.border_color = QColor(c).name() if c else None
        cfg().setValue("border_color", self.border_color or "")
        self._refresh_border_btn()
        self.update()

    def _step_border_loop(self):
        self._set_border_color(next_border_color(self.border_color))

    def _show_border_menu(self, pos: QPoint):
        m = QMenu(self)
        m.addAction("Sin borde  (Shift+B)", lambda: self._set_border_color(None))
        m.addAction(color_dot_icon(ACCENT), f"Original ({ACCENT.upper()})",
                    lambda: self._set_border_color(ACCENT))
        m.addAction("Elegir color para el marco…", self._pick_custom_border_color)
        m.addSeparator()
        for i, hexcol in enumerate(PALETTE):
            m.addAction(color_dot_icon(hexcol), f"Marco {hexcol.upper()}",
                        lambda _, col=hexcol: self._set_border_color(col))
        m.exec(self.beautify_btn.mapToGlobal(pos))

    def _pick_custom_border_color(self):
        c = self._pick_color_dialog(self.border_color or ACCENT, "Elige color para el marco")
        if c.isValid():
            self._set_border_color(c.name())

    def _change_folder(self):
        self.dialog_active.emit(True)
        try:
            d = pick_folder(self)
        finally:
            self.dialog_active.emit(False)
        force_foreground_window(self)
        if d:
            self._refresh_folder_tips()
            self.message.emit(f"Las capturas se guardarán en: {d}")

    def _exec_settings_menu(self, anchor_btn: QToolButton):
        _, _, hk_label = get_capture_hotkey()
        m = QMenu(self)
        m.addAction(f"Cambiar tecla de captura ({hk_label})…",
                    lambda: self._request_app_setting("hotkey"))
        m.addSeparator()
        m.addAction("Cambiar carpeta de capturas…", self._change_folder)
        m.addAction("Crear nueva carpeta de capturas…",
                    lambda: self._request_app_setting("create_folder"))
        m.addAction("Abrir carpeta de capturas",
                    lambda: self._request_app_setting("open_folder"))
        m.addSeparator()
        m.addAction("Tutorial / Configuración inicial…",
                    lambda: self._request_app_setting("tutorial"))
        gpos = anchor_btn.mapToGlobal(QPoint(0, anchor_btn.height() + 4))
        self.dialog_active.emit(True)
        try:
            m.exec(gpos)
        finally:
            self.dialog_active.emit(False)
            if not self._closing:
                force_foreground_window(self)

    def _show_settings_menu(self):
        self._exec_settings_menu(self.settings_btn)

    def _show_top_settings_menu(self):
        self._exec_settings_menu(self.top_cfg_btn)

    def _request_app_setting(self, action: str):
        self.settings_requested.emit(action)
        self.cancel()

    def _init_top_bar_geom(self):
        self.top_bar.adjustSize()
        tw, th = self.top_bar.width(), self.top_bar.height()
        x = (self.width() - tw) // 2
        self.top_bar.move(x, 22)
        self._top_bar_guard = QRect(x - 8, 14, tw + 16, th + 16)
        self._top_bar_hidden = False
        self.top_bar.show()
        self.top_bar.raise_()

    def _place_top_bar(self):
        should_hide = bool(self.sel and self.sel.intersects(self._top_bar_guard))
        if should_hide == self._top_bar_hidden:
            return
        self._top_bar_hidden = should_hide
        if should_hide:
            self.top_bar.hide()
        else:
            self.top_bar.show()
            self.top_bar.raise_()

    def _place_bar(self):
        if not self.sel:
            return
        self.bar.layout().activate()
        self.bar.adjustSize()
        w, h = self.bar.width(), self.bar.height()
        x = self.sel.right() + 1 - w
        x = min(max(x, 6), self.width() - w - 6)
        y = self.sel.bottom() + 10
        if y + h > self.height() - 6:
            y = self.sel.top() - h - 32            # arriba (deja sitio a la etiqueta)
            if y < 6:
                y = self.sel.bottom() - h - 10     # dentro, abajo
        self.bar.move(x, max(y, 6))
        self.bar.show()
        self.bar.raise_()

    # ---------- geometría de la selección ----------
    def _handle_points(self):
        s = self.sel
        l, t, r, b = s.left(), s.top(), s.right() + 1, s.bottom() + 1
        cx, cy = (l + r) / 2, (t + b) / 2
        return {"tl": (l, t), "t": (cx, t), "tr": (r, t), "l": (l, cy),
                "r": (r, cy), "bl": (l, b), "b": (cx, b), "br": (r, b)}

    def _hit_handle(self, ip: QPoint):
        if not self.sel:
            return None
        for k, (x, y) in self._handle_points().items():
            if abs(ip.x() - x) <= 8 and abs(ip.y() - y) <= 8:
                return k
        return None

    def _update_cursor(self, ip: QPoint):
        cur = Qt.CursorShape.CrossCursor
        if self.sel:
            h = self._hit_handle(ip)
            if h:
                cur = HANDLE_CURSORS[h]
            elif self.sel.contains(ip):
                if self.tool == "select":
                    cur = Qt.CursorShape.SizeAllCursor
                elif self.tool == "text":
                    cur = Qt.CursorShape.IBeamCursor
            elif self.tool == "text":
                # fuera del área: cursor de texto para coherencia
                cur = Qt.CursorShape.IBeamCursor
        if cur != self._cur_cursor:
            self._cur_cursor = cur
            self.setCursor(cur)

    # ---------- dibujo ----------
    def _annot_layer(self) -> QImage:
        """Anotaciones terminadas pre-renderizadas en una capa (resolución física).
        Se rehace solo cuando cambia la lista, no en cada movimiento del ratón."""
        if self._layer is None:
            layer = QImage(self.img.size(), QImage.Format.Format_ARGB32_Premultiplied)
            layer.fill(Qt.GlobalColor.transparent)
            layer.setDevicePixelRatio(self.dpr)
            q = QPainter(layer)
            q.setRenderHints(QPainter.RenderHint.Antialiasing |
                             QPainter.RenderHint.TextAntialiasing |
                             QPainter.RenderHint.SmoothPixmapTransform)
            for a in self.annots:
                draw_annotation(q, a, self.img, self.dpr)
            q.end()
            self._layer = layer
        return self._layer

    def _label_geom(self, s: QRect):
        label = f"{round(s.width() * self.dpr)} × {round(s.height() * self.dpr)} px"
        if not self.border_color:
            label += "  ·  Sin borde"
        lw = _fm(12, False).horizontalAdvance(label) + 16
        ly = s.top() - 26 if s.top() > 30 else s.top() + 6
        lx = s.left() if s.top() > 30 else s.left() + 6
        return QRectF(lx, ly, lw, 20), label

    def _mag_visible(self) -> bool:
        d = self.drag
        return self.sel is None or bool(d and d["mode"] in ("new", "resize"))

    def _mag_geom(self, pos: QPointF):
        size, info_h = 120, 40
        ox, oy = pos.x() + 24, pos.y() + 24
        if ox + size + 4 > self.width():
            ox = pos.x() - 24 - size
        if oy + size + info_h + 8 > self.height():
            oy = pos.y() - 24 - size - info_h - 8
        return QRectF(ox, oy, size, size), QRectF(ox, oy + size + 6, size, info_h)

    # Zonas que hay que repintar (en vez de repintar la pantalla completa)
    def _sel_bounds(self) -> QRectF | None:
        if not self.sel:
            return None
        r = QRectF(self.sel).adjusted(-14, -14, 15, 15)
        return r.united(self._label_geom(self.sel)[0].adjusted(-2, -2, 2, 2))

    def _mag_bounds(self) -> QRectF | None:
        if not self._mag_visible():
            return None
        rect, panel = self._mag_geom(self.mouse)
        return rect.united(panel).adjusted(-3, -3, 3, 3)

    @staticmethod
    def _annot_bounds(a: dict, tail: bool = False) -> QRectF:
        m = 16 + a.get("width", 3) * 4          # cubre grosor, puntas de flecha, etc.
        if "points" in a:
            pts = a["points"][-2:] if tail else a["points"]
            r = QPolygonF(pts).boundingRect()
        else:
            r = QRectF(a["p1"], a["p2"]).normalized()
        return r.adjusted(-m, -m, m, m)

    def paintEvent(self, ev):
        # Pinta solo la porción física del área sucia y oscurece por franjas
        # exteriores sin solapamiento (evita duplicar la captura entera en RAM).
        dirty = ev.rect().intersected(self.rect())
        if dirty.isEmpty():
            return
        p = QPainter(self)
        d_src = QRectF(dirty.x() * self.dpr, dirty.y() * self.dpr,
                       dirty.width() * self.dpr, dirty.height() * self.dpr)
        p.drawImage(QRectF(dirty), self.img, d_src)
        dim_col = QColor(0, 0, 0, 120)
        if not self.sel:
            p.fillRect(dirty, dim_col)
        else:
            s = self.sel
            W, H = self.width(), self.height()
            for band in (
                QRect(0, 0, W, s.top()),
                QRect(0, s.bottom() + 1, W, H - s.bottom() - 1),
                QRect(0, s.top(), s.left(), s.height()),
                QRect(s.right() + 1, s.top(), W - s.right() - 1, s.height()),
            ):
                r = band.intersected(dirty)
                if not r.isEmpty():
                    p.fillRect(r, dim_col)
        p.setRenderHints(QPainter.RenderHint.Antialiasing |
                         QPainter.RenderHint.TextAntialiasing)
        if self.sel:
            s = self.sel
            # Sin clip: las anotaciones pueden extenderse fuera del área seleccionada
            if self.annots:
                p.drawImage(self._move_offset, self._annot_layer())
            if self.cur:
                draw_annotation(p, self.cur, self.img, self.dpr, fast=True)

            if not self.border_color:
                dash = QPen(QColor(255, 255, 255, 95), 1.0, Qt.PenStyle.DashLine)
                p.setPen(dash)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(QRectF(s))
            else:
                # Marco fino (1.5 px) con su propio color, separado de las marcas
                p.setPen(QPen(QColor(self.border_color), 1.5))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(QRectF(s))
            if not self.cur:
                p.setBrush(QColor("white"))
                for x, y in self._handle_points().values():
                    p.drawRoundedRect(QRectF(x - 4, y - 4, 8, 8), 2, 2)

            lrect, label = self._label_geom(s)
            p.setFont(_font(12, bold=False))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(20, 22, 28, 220))
            p.drawRoundedRect(lrect, 6, 6)
            p.setPen(QColor("white"))
            p.drawText(lrect, Qt.AlignmentFlag.AlignCenter, label)

        if self._mag_visible():
            self._draw_magnifier(p)

    def _draw_magnifier(self, p: QPainter):
        pos = self.mouse
        size, zoom = 120, 8
        side = size / zoom * self.dpr
        cx, cy = pos.x() * self.dpr, pos.y() * self.dpr
        src = QRectF(cx - side / 2, cy - side / 2, side, side)
        rect, panel = self._mag_geom(pos)

        p.save()
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        p.setClipPath(path)
        p.fillRect(rect, QColor(0, 0, 0))
        p.drawImage(rect, self.img, src)
        cell = size / (size / zoom)
        mid = QRectF(rect.center().x() - cell / 2, rect.center().y() - cell / 2, cell, cell)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 200), 3))
        p.drawRect(mid)
        p.setPen(QPen(QColor("white"), 1))
        p.drawRect(mid)
        p.restore()

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(ACCENT), 2))
        p.drawRoundedRect(rect, 10, 10)

        ix = int(min(max(cx, 0), self.img.width() - 1))
        iy = int(min(max(cy, 0), self.img.height() - 1))
        col = self.img.pixelColor(ix, iy)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(20, 22, 28, 235))
        p.drawRoundedRect(panel, 8, 8)
        f = _font(12, bold=False)
        p.setFont(f)
        p.setPen(QColor("white"))
        p.drawText(QRectF(panel.x(), panel.y() + 3, panel.width(), 18),
                   Qt.AlignmentFlag.AlignCenter, f"X {ix}   Y {iy}")
        p.setPen(QPen(QColor(255, 255, 255, 90), 1))
        p.setBrush(col)
        p.drawRoundedRect(QRectF(panel.x() + 14, panel.y() + 23, 12, 12), 3, 3)
        p.setPen(QColor("#c9cdd8"))
        p.drawText(QRectF(panel.x() + 32, panel.y() + 20, panel.width() - 36, 18),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   col.name().upper())

    # ---------- texto ----------
    def _start_text(self, pos: QPointF):
        self.text_size = int(12 + self.pen_w * 2.2)
        self.text_color = self.pen_color
        self.text_pos = QPointF(pos)
        f = _font(self.text_size, bold=True)
        fm = _fm(self.text_size, True)
        e = TextEdit(self)
        e.setFont(f)
        e.setStyleSheet(
            f"QLineEdit{{background:rgba(0,0,0,70);color:{self.text_color};"
            f"border:1px dashed {self.text_color};padding:0px 2px;"
            f"selection-background-color:{ACCENT};}}")
        e.setFixedHeight(fm.height() + 6)

        def fit():
            e.setFixedWidth(max(70, fm.horizontalAdvance(e.text()) + 16))
        e.textChanged.connect(lambda _: fit())
        fit()
        e.move(pos.toPoint())
        e.editingFinished.connect(self._commit_text)
        e.escaped.connect(self._on_text_escaped)
        self.text_edit = e
        e.show()
        e.setFocus()

    def _on_text_escaped(self, was_empty: bool):
        self._commit_text()
        if was_empty:
            self.cancel()
        else:
            self.activateWindow()
            self.setFocus()

    def _commit_text(self):
        e = self.text_edit
        if e is None:
            return
        self.text_edit = None
        txt = e.text().strip()
        e.hide()
        e.deleteLater()
        if txt:
            a = {"tool": "text", "color": self.text_color,
                 "pos": self.text_pos, "text": txt,
                 "size": self.text_size}
            self.annots.append(a)
            self.redo_stack.clear()
            self._annots_changed(appended=a)
        self.setFocus()
        self.update()

    # ---------- ratón ----------
    def mousePressEvent(self, e):
        self._commit_text()
        pos = e.position()
        ip = pos.toPoint()
        if e.button() == Qt.MouseButton.RightButton:
            if self.sel:                       # clic derecho: descartar selección
                self.sel = None
                self.annots.clear()
                self.redo_stack.clear()
                self.bar.hide()
                self._place_top_bar()
                self._annots_changed()
                self.update()
            else:
                self.cancel()
            return
        if e.button() != Qt.MouseButton.LeftButton:
            return

        if self.sel:
            h = self._hit_handle(ip)
            if h:
                self.bar.hide()
                self.drag = {"mode": "resize", "handle": h, "origin": ip,
                             "rect": QRect(self.sel)}
                self.update()
                return
            if self.tool == "select":
                # Herramienta área: mover solo dentro del área, fuera = nueva selección
                if self.sel.contains(ip):
                    self.bar.hide()
                    self.drag = {"mode": "move", "origin": ip, "rect": QRect(self.sel)}
                    self.update()
                    return
            else:
                # Herramientas de dibujo: funcionan en toda la pantalla (igual que Lightshot)
                if self.tool == "text":
                    self._start_text(pos)
                elif self.tool == "step":
                    n = sum(1 for a in self.annots if a["tool"] == "step") + 1
                    a = {"tool": "step", "color": self.pen_color,
                         "width": self.pen_w, "pos": pos, "n": n}
                    self.annots.append(a)
                    self.redo_stack.clear()
                    self._annots_changed(appended=a)
                elif self.tool in ("pen", "marker"):
                    self.cur = {"tool": self.tool, "color": self.pen_color,
                                "width": self.pen_w, "points": [pos]}
                else:
                    self.cur = {"tool": self.tool, "color": self.pen_color,
                                "width": self.pen_w, "p1": pos, "p2": pos}
                self.update()
                return

        # clic fuera con herramienta área: nueva selección
        self.bar.hide()
        self.annots.clear()
        self.redo_stack.clear()
        self._annots_changed()
        self.sel = None
        self.drag = {"mode": "new", "origin": ip}
        self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        ip = pos.toPoint()
        if self.cur:
            # Dibujando: solo se repinta el último tramo / la figura en curso
            c = self.cur
            before = self._annot_bounds(c, tail=True)
            self.mouse = pos
            if c["tool"] in ("pen", "marker"):
                last = c["points"][-1]
                if abs(pos.x() - last.x()) + abs(pos.y() - last.y()) < 1:
                    return                     # movimiento sub-píxel: nada que dibujar
                c["points"].append(pos)
            else:
                p1, p2 = c["p1"], pos
                shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                if shift and c["tool"] in ("line", "arrow"):
                    if abs(p2.x() - p1.x()) > abs(p2.y() - p1.y()):
                        p2 = QPointF(p2.x(), p1.y())
                    else:
                        p2 = QPointF(p1.x(), p2.y())
                elif shift and c["tool"] in ("rect", "ellipse", "mosaic"):
                    dx, dy = p2.x() - p1.x(), p2.y() - p1.y()
                    m = max(abs(dx), abs(dy))
                    p2 = QPointF(p1.x() + math.copysign(m, dx or 1),
                                 p1.y() + math.copysign(m, dy or 1))
                c["p2"] = p2
            after = self._annot_bounds(c, tail=True)
            self.update(before.united(after).toAlignedRect())
            return

        had_sel = bool(self.sel)
        dirty = [self._mag_bounds()]
        if self.drag:
            dirty.append(self._sel_bounds())
        self.mouse = pos
        if self.drag:
            d = self.drag
            if d["mode"] == "new":
                self.sel = QRect(d["origin"], ip).normalized().intersected(self.rect())
            elif d["mode"] == "move":
                o = d["rect"]
                dx, dy = ip.x() - d["origin"].x(), ip.y() - d["origin"].y()
                nx = min(max(o.left() + dx, 0), self.width() - o.width())
                ny = min(max(o.top() + dy, 0), self.height() - o.height())
                self.sel = QRect(nx, ny, o.width(), o.height())
                # Desplazamiento visual instantáneo sin reconstruir _annot_layer en cada píxel
                if self.annots:
                    self._move_offset = QPointF(nx - o.left(), ny - o.top())
            elif d["mode"] == "resize":
                o, h = d["rect"], d["handle"]
                dx, dy = ip.x() - d["origin"].x(), ip.y() - d["origin"].y()
                l, t, r, b = o.left(), o.top(), o.right() + 1, o.bottom() + 1
                if "l" in h:
                    l += dx
                if "r" in h:
                    r += dx
                if "t" in h:
                    t += dy
                if "b" in h:
                    b += dy
                if l > r:
                    l, r = r, l
                if t > b:
                    t, b = b, t
                l, t = max(l, 0), max(t, 0)
                r, b = min(r, self.width()), min(b, self.height())
                self.sel = QRect(l, t, max(r - l, 1), max(b - t, 1))
            self._place_top_bar()
        else:
            self._update_cursor(ip)

        if bool(self.sel) != had_sel:
            self._place_top_bar()
            self.update()                      # aparece/desaparece la selección
            return
        dirty.append(self._mag_bounds())
        if self.drag:
            dirty.append(self._sel_bounds())
        dirty = [r for r in dirty if r is not None]
        if dirty:                              # con selección y sin arrastre: nada
            u = dirty[0]
            for r in dirty[1:]:
                u = u.united(r)
            self.update(u.toAlignedRect())

    def _shift_annots(self, dx: float, dy: float):
        """Desplaza todas las anotaciones junto con el área seleccionada."""
        delta = QPointF(dx, dy)
        for a in self.annots:
            if "points" in a:
                a["points"] = [pt + delta for pt in a["points"]]
                a.pop("_poly", None)
            elif "p1" in a and "p2" in a:
                a["p1"] = a["p1"] + delta
                a["p2"] = a["p2"] + delta
                a.pop("_mosaic", None)
            elif "pos" in a:
                a["pos"] = a["pos"] + delta
        self._layer = None

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self.cur:
            a, self.cur = self.cur, None
            t = a["tool"]
            if t == "pen":
                keep = True
            elif t == "marker":
                keep = len(a["points"]) > 1
            else:
                keep = (a["p2"] - a["p1"]).manhattanLength() >= 3
            if keep:
                self.annots.append(a)
                self.redo_stack.clear()
                self._annots_changed(appended=a)
        elif self.drag:
            mode = self.drag["mode"]
            self.drag = None
            if mode == "move" and not self._move_offset.isNull():
                self._shift_annots(self._move_offset.x(), self._move_offset.y())
                self._move_offset = QPointF(0.0, 0.0)
            if mode == "new" and not (self.sel and self.sel.width() > 3
                                      and self.sel.height() > 3):
                self.sel = None
            if self.sel:
                self._place_bar()
        self.update()

    def wheelEvent(self, e):
        if self.sel and self.tool != "select":
            step = 1 if e.angleDelta().y() > 0 else -1
            self.wslider.setValue(self.wslider.value() + step)

    def keyPressEvent(self, e):
        k = e.key()
        ctrl = bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if k == Qt.Key.Key_Escape:
            self.cancel()
        elif ctrl and k == Qt.Key.Key_C:
            self.save_and_copy() if shift else self.copy()
        elif ctrl and k == Qt.Key.Key_S:
            self.save_as() if shift else self.save()
        elif ctrl and k == Qt.Key.Key_Z:
            self.redo() if shift else self.undo()
        elif ctrl and k == Qt.Key.Key_Y:
            self.redo()
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.copy()
        elif not ctrl:
            t = e.text().lower()
            if t in TOOL_KEYS:
                self._set_tool(TOOL_KEYS[t])
            elif t == "b":
                if shift:
                    self._set_border_color(None)
                else:
                    self._step_border_loop()
            elif t == "f":
                self.pin_capture()
            elif t == "o":
                self.ocr_capture()
            elif t == "q":
                self.qr_capture()
            elif t.isdigit() and 1 <= int(t) <= len(PALETTE):
                self._set_color(PALETTE[int(t) - 1])
            elif t == "-" or k == Qt.Key.Key_Minus:
                self.wslider.setValue(self.pen_w - 1)
            elif t == "+" or k in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
                self.wslider.setValue(self.pen_w + 1)

    # ---------- acciones ----------
    def undo(self):
        self._commit_text()
        if self.annots:
            self.redo_stack.append(self.annots.pop())
            self._annots_changed()
            self.update()

    def redo(self):
        if self.redo_stack:
            self.annots.append(self.redo_stack.pop())
            self._annots_changed()
            self.update()

    def render_result(self, beautify: bool = False):
        """Recorta a resolución nativa y dibuja las anotaciones encima.
        Guarda estrictamente el área seleccionada limpia y sin bordes añadidos."""
        self._commit_text()
        if not self.sel:
            return None
        s = self.sel
        dev = QRect(round(s.x() * self.dpr), round(s.y() * self.dpr),
                    round(s.width() * self.dpr), round(s.height() * self.dpr))
        dev = dev.intersected(QRect(0, 0, self.img.width(), self.img.height()))
        img = self.img.copy(dev)

        if self.annots:
            p = QPainter(img)
            p.setRenderHints(QPainter.RenderHint.Antialiasing |
                             QPainter.RenderHint.TextAntialiasing |
                             QPainter.RenderHint.SmoothPixmapTransform)
            p.scale(self.dpr, self.dpr)
            p.translate(-s.x(), -s.y())
            for a in self.annots:
                draw_annotation(p, a, self.img, self.dpr)
            p.end()
        if beautify:
            img = apply_beautifier(img, self.dpr, self.border_color or ACCENT)
        return img

    def pin_capture(self):
        """Deja la captura flotando siempre visible en pantalla (con borde fino o sin borde)."""
        img = self.render_result(beautify=False)
        if img is None or not self.sel:
            return
        gpos = self.mapToGlobal(self.sel.topLeft())
        bcol = self.border_color or ""
        self.cancel()
        self.pinned.emit(img, gpos, self.dpr, bcol)

    def ocr_capture(self):
        """Extrae el texto de la captura con OCR nativo y lo copia al portapapeles."""
        img = self.render_result(beautify=False)
        if img is None:
            return
        self.cancel()
        self.ocr_requested.emit(img)

    def qr_capture(self):
        """Decodifica un código QR de la captura y lo copia al portapapeles."""
        img = self.render_result(beautify=False)
        if img is None:
            return
        self.cancel()
        self.qr_requested.emit(img)

    def copy(self):
        img = self.render_result()
        if img is None:
            return
        self.cancel()
        self.copy_requested.emit(img, True)

    def save(self):
        """Guarda SIEMPRE en la carpeta configurada, sin preguntar."""
        img = self.render_result()
        if img is None:
            return
        folder = get_save_dir()
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            self.message.emit("No se pudo usar la carpeta de capturas. Elige otra.")
            d = pick_folder(self)
            self.activateWindow()
            self.setFocus()
            if not d:
                return
            folder = d
            self._refresh_folder_tips()
            try:
                folder.mkdir(parents=True, exist_ok=True)
            except OSError:
                self.message.emit("No se pudo crear la carpeta elegida")
                return
        path = folder / f"captura_{datetime.now():%Y-%m-%d_%H-%M-%S}.png"
        self.cancel()
        self.save_requested.emit(img, str(path), False)

    def save_and_copy(self):
        """Guarda en la carpeta configurada Y copia al portapapeles. (Ctrl+Shift+C)"""
        img = self.render_result()
        if img is None:
            return
        folder = get_save_dir()
        path_str = ""
        try:
            folder.mkdir(parents=True, exist_ok=True)
            path_str = str(folder / f"captura_{datetime.now():%Y-%m-%d_%H-%M-%S}.png")
        except OSError:
            pass
        self.cancel()
        if path_str:
            self.save_requested.emit(img, path_str, True)
        else:
            self.copy_requested.emit(img, False)
            self.message.emit("Copiada al portapapeles (error al acceder a la carpeta)")

    def save_as(self):
        """Extra (Ctrl+Shift+S): elegir nombre/carpeta/formato solo esta vez."""
        img = self.render_result()
        if img is None:
            return
        default = get_save_dir() / f"captura_{datetime.now():%Y-%m-%d_%H-%M-%S}.png"
        self.dialog_active.emit(True)
        try:
            fn, flt = QFileDialog.getSaveFileName(
                self, "Guardar captura como…", str(default),
                "PNG (*.png);;JPEG (*.jpg *.jpeg);;BMP (*.bmp)")
        finally:
            self.dialog_active.emit(False)
        force_foreground_window(self)
        if not fn:
            return
        ext = Path(fn).suffix.lower()
        if ext not in (".png", ".jpg", ".jpeg", ".bmp"):
            ext = ".jpg" if "JPEG" in flt else ".bmp" if "BMP" in flt else ".png"
            fn += ext
        fmt = {".png": "PNG", ".jpg": "JPG", ".jpeg": "JPG", ".bmp": "BMP"}[ext]
        ok = img.save(fn, fmt, 100) if fmt == "JPG" else (
            img.save(fn, fmt, 80) if fmt == "PNG" else img.save(fn, fmt))
        if ok:
            self.saved.emit(str(fn))
            self.cancel()
        else:
            self.message.emit("No se pudo guardar la captura")

    def closeEvent(self, e):
        self.cancel()
        e.accept()

    def cancel(self):
        if self._closing:
            return
        self._closing = True
        if self._width_dirty:
            cfg().setValue("width", self.pen_w)
        self.hide()
        self.closed.emit()
        self.deleteLater()


# ============================================================ atajos globales
class WinHotkeys(QAbstractNativeEventFilter):
    """Atajos globales con RegisterHotKey de Windows + fallback WH_KEYBOARD_LL.

    - En condiciones normales usa RegisterHotKey (costo 0% de CPU en reposo).
    - Si otro programa (ej. Recortes de Windows 11 o OneDrive) bloquea Impr Pant,
      activa automáticamente un hook ligero en C (WH_KEYBOARD_LL) que solo
      intercepta VK_SNAPSHOT (0x2C) para que Impr Pant jamás falle.
    - También detecta cuando el PC vuelve de suspensión (WM_POWERBROADCAST) o
      cuando se reinicia explorer.exe (TaskbarCreated) para re-registrar todo."""
    WM_HOTKEY = 0x0312
    WM_POWERBROADCAST = 0x0218
    WM_DISPLAYCHANGE = 0x007E
    PBT_APMRESUMESUSPEND = 0x0007
    PBT_APMRESUMEAUTOMATIC = 0x0012
    MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT = 0x0001, 0x0002, 0x0004, 0x4000

    def __init__(self, callback, on_resume=None):
        super().__init__()
        import ctypes
        from ctypes import wintypes
        self._ctypes = ctypes
        self._wintypes = wintypes
        self._user32 = ctypes.windll.user32
        self._kernel32 = ctypes.windll.kernel32
        self._user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int,
                                                wintypes.UINT, wintypes.UINT]
        self._user32.RegisterHotKey.restype = wintypes.BOOL
        self._user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        self._user32.UnregisterHotKey.restype = wintypes.BOOL
        self._user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
        self._user32.RegisterWindowMessageW.restype = wintypes.UINT
        self._taskbar_msg = self._user32.RegisterWindowMessageW("TaskbarCreated")
        self._MSG = wintypes.MSG
        self._msg_offset = wintypes.MSG.message.offset
        self._c_uint = ctypes.c_uint
        self._watched_msgs = {self.WM_HOTKEY, self.WM_POWERBROADCAST, self.WM_DISPLAYCHANGE}
        if self._taskbar_msg:
            self._watched_msgs.add(self._taskbar_msg)
        self._default_cb = callback
        self._on_resume = on_resume
        self._callbacks: dict[int, object] = {}
        self._ll_hook = None
        self._ll_proc = None

    def register(self, hid: int, mods: int, vk: int, callback=None) -> bool:
        if hid in self._callbacks:
            return True
        if self._user32.RegisterHotKey(None, hid, mods | self.MOD_NOREPEAT, vk):
            self._callbacks[hid] = callback or self._default_cb
            return True
        return False

    def unregister(self, hid: int):
        if hid in self._callbacks:
            self._user32.UnregisterHotKey(None, hid)
            self._callbacks.pop(hid, None)

    def install_prtsc_hook_fallback(self):
        """Desactivado: no instalar WH_KEYBOARD_LL en Python para evitar bloqueos de eventos."""
        return False

    def unregister_all(self):
        for hid in list(self._callbacks):
            self._user32.UnregisterHotKey(None, hid)
        self._callbacks.clear()
        if self._ll_hook is not None:
            self._user32.UnhookWindowsHookEx(self._ll_hook)
            self._ll_hook = None
            self._ll_proc = None

    def nativeEventFilter(self, event_type, message):
        # En PySide6, message es shiboken6.VoidPtr con Size=0 (bool(message) es False),
        # por lo que debemos verificar int(message) != 0 en vez de bool(message).
        # Camino rápido: leer solo el uint `message` (4 bytes) sin construir MSG completo.
        if message is not None:
            addr = int(message)
            if addr:
                m = self._c_uint.from_address(addr + self._msg_offset).value
                if m in self._watched_msgs:
                    if m == self.WM_HOTKEY:
                        msg = self._MSG.from_address(addr)
                        cb = self._callbacks.get(msg.wParam)
                        if cb is not None:
                            QTimer.singleShot(0, cb)
                            return True, 0
                    elif self._on_resume:
                        if m == self.WM_POWERBROADCAST:
                            msg = self._MSG.from_address(addr)
                            if msg.wParam not in (self.PBT_APMRESUMESUSPEND,
                                                  self.PBT_APMRESUMEAUTOMATIC):
                                return False, 0
                        QTimer.singleShot(800, self._on_resume)
        return False, 0


def force_foreground_window(widget: QWidget):
    """Fuerza a Windows a entregar el foco de teclado al overlay aunque la app
    estuviera en segundo plano o sobre una ventana con privilegios elevados."""
    widget.raise_()
    widget.activateWindow()
    widget.setFocus()
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes
        u32 = ctypes.windll.user32
        k32 = ctypes.windll.kernel32
        u32.GetForegroundWindow.restype = wintypes.HWND
        u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u32.GetWindowThreadProcessId.restype = wintypes.DWORD
        u32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
        u32.AttachThreadInput.restype = wintypes.BOOL
        u32.BringWindowToTop.argtypes = [wintypes.HWND]
        u32.SetForegroundWindow.argtypes = [wintypes.HWND]
        u32.SetFocus.argtypes = [wintypes.HWND]

        hwnd = int(widget.winId())
        fg = u32.GetForegroundWindow()
        cur_tid = k32.GetCurrentThreadId()
        fg_tid = u32.GetWindowThreadProcessId(fg, None) if fg else 0
        attached = False
        if fg_tid and fg_tid != cur_tid:
            attached = bool(u32.AttachThreadInput(fg_tid, cur_tid, True))
        # Desbloquea ForegroundLockTimeout incluso si UIPI impidió AttachThreadInput
        u32.keybd_event(0, 0, 2, 0)
        u32.BringWindowToTop(hwnd)
        u32.SetForegroundWindow(hwnd)
        u32.SetFocus(hwnd)
        if attached:
            u32.AttachThreadInput(fg_tid, cur_tid, False)
    except Exception:
        pass
    widget.activateWindow()
    widget.setFocus()


# ============================================================ diálogos (atajo y tutorial)
DIALOG_QSS = f"""
QDialog {{ background:#14161d; color:#e8e8ee; font-family:'Segoe UI'; }}
QLabel {{ color:#e8e8ee; background:transparent; }}
QLabel#title {{ font-size:19px; font-weight:700; color:#ffffff; }}
QLabel#subtitle {{ font-size:12px; color:#9aa0b0; }}
QLabel#section {{ font-size:14px; font-weight:600; color:#ffffff; }}
QLabel#muted {{ font-size:12px; color:#9aa0b0; }}
QLabel#badge {{
    background:#232736; color:#ffffff; border:1px solid {ACCENT};
    border-radius:8px; padding:6px 14px; font-size:14px; font-weight:700;
}}
QLabel#pathbox {{
    background:#101218; color:#00C2E0; border:1px solid #2b3040;
    border-radius:8px; padding:8px 12px; font-family:'Consolas','Segoe UI'; font-size:12px;
}}
QFrame#card {{
    background:#1b1e28; border:1px solid #2b3040; border-radius:12px;
}}
QFrame#accentcard {{
    background:#1d1b2e; border:1px solid #4c3a8a; border-radius:12px;
}}
QFrame#warncard {{
    background:#261f16; border:1px solid #8a5a2b; border-radius:10px;
}}
QFrame#divider {{ background:#262a38; border:none; max-height:1px; }}
QLineEdit {{
    background:#101218; color:#ffffff; border:1px solid #353b4d;
    border-radius:8px; padding:7px 10px; font-size:13px;
}}
QLineEdit:focus {{ border-color:{ACCENT}; }}
QPlainTextEdit {{
    background:#101218; color:#f1f5f9; border:1px solid #353b4d;
    border-radius:10px; padding:10px 12px; font-family:'Segoe UI','Consolas';
    font-size:13px; selection-background-color:{ACCENT};
}}
QPlainTextEdit:focus {{ border-color:{ACCENT}; }}
QLabel#okpill {{
    background:#132a1e; color:#4ade80; border:1px solid #22543d;
    border-radius:7px; padding:3px 9px; font-size:11px; font-weight:600;
}}
QPushButton {{
    background:#252936; color:#e8e8ee; border:1px solid #353b4d;
    border-radius:8px; padding:7px 14px; font-size:12px; font-weight:600;
}}
QPushButton:hover {{ background:#2f3445; border-color:#485068; }}
QPushButton:pressed {{ background:#202430; }}
QPushButton:disabled {{ color:#62687a; background:#1c1f29; border-color:#262a36; }}
QPushButton#primary {{
    background:{ACCENT}; color:#ffffff; border:1px solid #9170ff;
    padding:8px 18px;
}}
QPushButton#primary:hover {{ background:#8d62ff; }}
QPushButton#primary:pressed {{ background:#6838ee; }}
QPushButton#ghost {{
    background:transparent; color:#9aa0b0; border:none; padding:7px 10px;
}}
QPushButton#ghost:hover {{ color:#ffffff; background:#232734; }}
QPushButton#chip {{
    background:#1f2330; color:#d7dbe8; border:1px solid #32384a;
    border-radius:7px; padding:5px 11px; font-size:12px; font-weight:600;
}}
QPushButton#chip:hover {{ border-color:{ACCENT}; color:#ffffff; background:#272b3b; }}
QPushButton#steppill {{
    background:#1e222e; color:#8f96a8; border:1px solid #2c3142;
    border-radius:8px; padding:5px 12px; font-size:11px; font-weight:600;
}}
QPushButton#steppill:checked {{
    background:{ACCENT}; color:#ffffff; border-color:#9170ff;
}}
QPushButton#recorder {{
    background:#101218; color:#ffffff; border:2px dashed #3d445c;
    border-radius:10px; padding:14px 16px; font-size:15px; font-weight:700;
}}
QPushButton#recorder:hover {{ border-color:#687296; }}
QPushButton#recorder[recording="true"] {{
    background:#1b1730; color:#c4b5fd; border:2px solid {ACCENT};
}}
"""


def _center_on_cursor_screen(win: QWidget):
    scr = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
    if not scr:
        return
    ag = scr.availableGeometry()
    win.adjustSize()
    x = ag.x() + max(0, (ag.width() - win.width()) // 2)
    y = ag.y() + max(0, (ag.height() - win.height()) // 2)
    win.move(x, y)


class HotkeyRecorder(QPushButton):
    """Botón interactivo que captura la siguiente tecla o combinación presionada.
    También escucha keyReleaseEvent porque en Windows Impr Pant suele llegar solo al soltar."""
    captured = pyqtSignal(int, int, str)
    invalid = pyqtSignal(str)
    recording_changed = pyqtSignal(bool)

    def __init__(self, initial_label: str, parent=None):
        super().__init__(parent)
        self.setObjectName("recorder")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._label = initial_label
        self._recording = False
        self._refresh_visual()
        self.clicked.connect(self.start_recording)

    def set_hotkey_label(self, label: str):
        self._label = label
        self._recording = False
        self._refresh_visual()

    def start_recording(self):
        self._recording = True
        self.setFocus()
        self._refresh_visual()
        self.recording_changed.emit(True)

    def stop_recording(self):
        if self._recording:
            self._recording = False
            self._refresh_visual()
            self.recording_changed.emit(False)

    def _refresh_visual(self):
        self.setProperty("recording", "true" if self._recording else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        if self._recording:
            self.setText("Presiona la nueva tecla o combinación…  (Esc cancela)")
        else:
            self.setText(f"{self._label}   ·   Clic para cambiar")

    def focusOutEvent(self, e):
        self.stop_recording()
        super().focusOutEvent(e)

    def _handle_key(self, e):
        if not self._recording:
            return False
        if e.key() == Qt.Key.Key_Escape:
            self.stop_recording()
            e.accept()
            return True
        mods, vk, info = qt_key_event_to_hotkey(e)
        if mods is None:
            if info:
                self.invalid.emit(info)
            e.accept()
            return True
        self._label = info
        self._recording = False
        self._refresh_visual()
        self.recording_changed.emit(False)
        self.captured.emit(mods, vk, info)
        e.accept()
        return True

    def keyPressEvent(self, e):
        if self._handle_key(e):
            return
        super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        # En Windows, Impr Pant (VK_SNAPSHOT = 0x2C) muchas veces solo dispara keyRelease
        nvk = int(e.nativeVirtualKey()) if hasattr(e, "nativeVirtualKey") else 0
        if self._recording and (e.key() == Qt.Key.Key_Print or nvk == VK_SNAPSHOT):
            if self._handle_key(e):
                return
        super().keyReleaseEvent(e)


class HotkeyDialog(QDialog):
    """Ventana para cambiar el atajo global de captura con validación en vivo."""
    hotkey_changed = pyqtSignal(str)

    def __init__(self, app_ctrl, parent=None):
        super().__init__(parent)
        self._app = app_ctrl
        self.setWindowTitle(f"{APP_NAME} — Cambiar tecla de captura")
        self.setWindowIcon(make_icon())
        self.setStyleSheet(DIALOG_QSS)
        self.setFixedWidth(480)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        cur_mods, cur_vk, cur_label = get_capture_hotkey()
        self._cand = (cur_mods, cur_vk, cur_label)
        self._paused = False

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 20)
        root.setSpacing(14)

        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        ico = QLabel()
        ico.setPixmap(draw_icon(34))
        hdr.addWidget(ico)
        tbox = QVBoxLayout()
        tbox.setSpacing(2)
        t1 = QLabel("Cambiar tecla de captura")
        t1.setObjectName("title")
        t2 = QLabel("Elige cualquier tecla o combinación para abrir FizzShot al instante.")
        t2.setObjectName("subtitle")
        t2.setWordWrap(True)
        tbox.addWidget(t1)
        tbox.addWidget(t2)
        hdr.addLayout(tbox, 1)
        root.addLayout(hdr)

        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(10)

        lbl_cap = QLabel("Tecla principal de captura")
        lbl_cap.setObjectName("section")
        cl.addWidget(lbl_cap)

        self.recorder = HotkeyRecorder(cur_label, self)
        self.recorder.captured.connect(self._on_captured)
        self.recorder.invalid.connect(self._on_invalid)
        self.recorder.recording_changed.connect(self._on_rec_changed)
        cl.addWidget(self.recorder)

        self.status_lbl = QLabel(
            "Haz clic arriba y presiona tu tecla (ej. Impr Pant, F9, Alt+Q o Ctrl+Shift+A).")
        self.status_lbl.setObjectName("muted")
        self.status_lbl.setWordWrap(True)
        cl.addWidget(self.status_lbl)

        preset_lbl = QLabel("Atajos rápidos sugeridos:")
        preset_lbl.setObjectName("muted")
        cl.addWidget(preset_lbl)

        prow = QHBoxLayout()
        prow.setSpacing(6)
        for label, mods, vk in HOTKEY_PRESETS:
            b = QPushButton(label)
            b.setObjectName("chip")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _, m=mods, v=vk, l=label: self._select_preset(m, v, l))
            prow.addWidget(b)
        prow.addStretch()
        cl.addLayout(prow)
        root.addWidget(card)

        self.prtsc_box = QFrame()
        self.prtsc_box.setObjectName("warncard" if is_windows_snipping_prtsc_enabled() else "accentcard")
        pl = QHBoxLayout(self.prtsc_box)
        pl.setContentsMargins(14, 10, 14, 10)
        pl.setSpacing(10)
        self.prtsc_note = QLabel()
        self.prtsc_note.setObjectName("muted")
        self.prtsc_note.setWordWrap(True)
        pl.addWidget(self.prtsc_note, 1)
        self.prtsc_btn = QPushButton()
        self.prtsc_btn.setObjectName("chip")
        self.prtsc_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.prtsc_btn.clicked.connect(self._on_prtsc_btn)
        pl.addWidget(self.prtsc_btn)
        self.conflicts_btn = QPushButton("Conflictos…")
        self.conflicts_btn.setObjectName("chip")
        self.conflicts_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.conflicts_btn.setToolTip("Revisar otras apps que compiten por Impr Pant")
        self.conflicts_btn.clicked.connect(self._open_conflicts)
        pl.addWidget(self.conflicts_btn)
        root.addWidget(self.prtsc_box)
        self._refresh_prtsc_box()

        btns = QHBoxLayout()
        btns.setSpacing(8)
        self.reset_btn = QPushButton("Restaurar Impr Pant")
        self.reset_btn.setObjectName("ghost")
        self.reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_btn.clicked.connect(
            lambda: self._select_preset(DEFAULT_HOTKEY[0], DEFAULT_HOTKEY[1], DEFAULT_HOTKEY[2]))
        btns.addWidget(self.reset_btn)
        btns.addStretch()
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        self.save_btn = QPushButton("Guardar atajo")
        self.save_btn.setObjectName("primary")
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._save)
        btns.addWidget(cancel_btn)
        btns.addWidget(self.save_btn)
        root.addLayout(btns)

        self._pause_global()
        _center_on_cursor_screen(self)

    def _pause_global(self):
        if not self._paused and self._app is not None:
            self._app.pause_capture_hotkeys()
            self._paused = True

    def _resume_global(self):
        if self._paused and self._app is not None:
            self._app.apply_capture_hotkeys()
            self._paused = False

    def _set_status(self, text: str, kind: str = "muted"):
        colors = {"muted": "#9aa0b0", "ok": "#4ade80", "err": "#f87171", "info": "#c4b5fd"}
        self.status_lbl.setStyleSheet(f"color:{colors.get(kind, '#9aa0b0')}; font-size:12px;")
        self.status_lbl.setText(text)

    def _on_rec_changed(self, active: bool):
        if active:
            self._set_status(
                "Escuchando teclado… Presiona Impr Pant, F1–F12 o Ctrl/Alt + una tecla.", "info")

    def _on_invalid(self, msg: str):
        self._set_status(msg, "err")

    def _on_captured(self, mods: int, vk: int, label: str):
        self._cand = (mods, vk, label)
        self._set_status(f"Combinación lista: {label}. Pulsa 'Guardar atajo' para aplicarla.", "ok")

    def _refresh_prtsc_box(self):
        busy = is_windows_snipping_prtsc_enabled()
        self.prtsc_box.setObjectName("warncard" if busy else "accentcard")
        self.prtsc_box.style().unpolish(self.prtsc_box)
        self.prtsc_box.style().polish(self.prtsc_box)
        if busy:
            self.prtsc_note.setText(
                "Recortes de Windows está ocupando Impr Pant. Pulsa 'Liberar Impr Pant' "
                f"para desactivarlo automáticamente y usar {APP_NAME}.")
            self.prtsc_btn.setText("Liberar Impr Pant")
            self.prtsc_btn.setToolTip("Desactiva Recortes de Windows en la tecla Impr Pant")
        else:
            self.prtsc_note.setText(
                f"Impr Pant está libre de Recortes de Windows para que {APP_NAME} lo use "
                f"(respaldo: {BACKUP_HOTKEY[2]}).")
            self.prtsc_btn.setText("Ajustes de Windows")
            self.prtsc_btn.setToolTip("Abrir Configuración de Windows → Teclado → Impr Pant")

    def _open_conflicts(self):
        dlg = ClaimPrtscDialog(self._app, parent=self)
        dlg.exec()
        self._refresh_prtsc_box()

    def _on_prtsc_btn(self):
        if is_windows_snipping_prtsc_enabled():
            ok = set_windows_snipping_prtsc_enabled(False)
            self._refresh_prtsc_box()
            if ok and not is_windows_snipping_prtsc_enabled():
                self._set_status(
                    f"Listo: Impr Pant liberado de Recortes de Windows para {APP_NAME}.", "ok")
                return
            self._set_status(
                "No se pudo cambiar automáticamente. Desactívalo en los ajustes de Windows.", "err")
        open_windows_prtsc_settings()

    def _select_preset(self, mods: int, vk: int, label: str):
        self._cand = (mods, vk, label)
        self.recorder.set_hotkey_label(label)
        self._set_status(f"Combinación lista: {label}. Pulsa 'Guardar atajo' para aplicarla.", "ok")

    def _save(self):
        mods, vk, label = self._cand
        if self._app is not None:
            ok, msg = self._app.test_and_set_hotkey(mods, vk, label)
            if not ok:
                self._set_status(msg, "err")
                return
            self._paused = False
        else:
            set_capture_hotkey(mods, vk, label)
        self.hotkey_changed.emit(label)
        self.accept()

    def done(self, result: int):
        self._resume_global()
        super().done(result)


class ClaimPrtscDialog(QDialog):
    """Asistente en un clic para liberar Impr Pant y resolver conflictos con otras apps
    sin requerir permisos de administrador."""

    def __init__(self, app_ctrl=None, parent=None):
        super().__init__(parent)
        self._app = app_ctrl
        self.setWindowTitle(f"{APP_NAME} — Dejar Impr Pant predeterminado")
        self.setWindowIcon(make_icon())
        self.setStyleSheet(DIALOG_QSS)
        self.setFixedWidth(560)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 16)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        ico = QLabel()
        ico.setPixmap(draw_icon(36))
        hdr.addWidget(ico)
        tcol = QVBoxLayout()
        tcol.setSpacing(2)
        t1 = QLabel(f"Dejar {APP_NAME} como capturador principal")
        t1.setObjectName("title")
        t2 = QLabel(
            "Windows no permite quitar otras apps de captura sin tu permiso. "
            "Desde aquí puedes liberar la tecla Impr Pant en un clic (sin administrador).")
        t2.setObjectName("subtitle")
        t2.setWordWrap(True)
        tcol.addWidget(t1)
        tcol.addWidget(t2)
        hdr.addLayout(tcol, 1)
        root.addLayout(hdr)

        self.status_card = QFrame()
        self.status_card.setObjectName("accentcard")
        sl = QHBoxLayout(self.status_card)
        sl.setContentsMargins(14, 11, 14, 11)
        sl.setSpacing(10)
        self.status_lbl = QLabel()
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setStyleSheet("font-size:13px; font-weight:600;")
        sl.addWidget(self.status_lbl, 1)
        self.claim_btn = QPushButton("Liberar Impr Pant")
        self.claim_btn.setObjectName("primary")
        self.claim_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.claim_btn.clicked.connect(self._claim_all)
        sl.addWidget(self.claim_btn)
        root.addWidget(self.status_card)

        list_lbl = QLabel("Conflictos detectados en este equipo")
        list_lbl.setObjectName("section")
        root.addWidget(list_lbl)

        self.conflicts_container = QVBoxLayout()
        self.conflicts_container.setSpacing(8)
        root.addLayout(self.conflicts_container)

        self.feedback_lbl = QLabel("")
        self.feedback_lbl.setObjectName("muted")
        self.feedback_lbl.setWordWrap(True)
        root.addWidget(self.feedback_lbl)

        div = QFrame()
        div.setObjectName("divider")
        root.addWidget(div)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        btn_kbd = QPushButton("Teclado de Windows")
        btn_kbd.setObjectName("chip")
        btn_kbd.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_kbd.clicked.connect(open_windows_prtsc_settings)
        btn_start = QPushButton("Apps de inicio")
        btn_start.setObjectName("chip")
        btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_start.clicked.connect(open_windows_startup_settings)
        foot.addWidget(btn_kbd)
        foot.addWidget(btn_start)
        foot.addStretch()

        btn_recheck = QPushButton("Re-comprobar")
        btn_recheck.setObjectName("ghost")
        btn_recheck.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_recheck.clicked.connect(self._refresh)
        btn_close = QPushButton("Listo")
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.clicked.connect(self.accept)
        foot.addWidget(btn_recheck)
        foot.addWidget(btn_close)
        root.addLayout(foot)

        self._refresh()
        _center_on_cursor_screen(self)

    def _clear_conflicts_ui(self):
        while self.conflicts_container.count():
            item = self.conflicts_container.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _is_prtsc_registered(self) -> bool:
        if self._app is None or self._app._hk is None:
            return not is_windows_snipping_prtsc_enabled()
        mods, vk, _ = get_capture_hotkey()
        if mods == 0 and vk == VK_SNAPSHOT:
            return 1 in self._app._hk._callbacks
        return bool(self._app._hk._callbacks)

    def _refresh(self):
        self._clear_conflicts_ui()
        conflicts = detect_capture_conflicts()
        mods, vk, label = get_capture_hotkey()
        ok_reg = self._is_prtsc_registered()

        if ok_reg and not conflicts:
            self.status_card.setObjectName("accentcard")
            self.status_lbl.setStyleSheet("color:#4ade80; font-size:13px; font-weight:600;")
            self.status_lbl.setText(
                f"Listo: {APP_NAME} tiene el control de {label} y no hay apps compitiendo.")
            self.claim_btn.setVisible(False)
        else:
            self.status_card.setObjectName("warncard")
            self.status_lbl.setStyleSheet("color:#fbbf24; font-size:13px; font-weight:600;")
            if conflicts:
                self.status_lbl.setText(
                    f"Se encontraron {len(conflicts)} ajuste(s) o app(s) que pueden bloquear Impr Pant.")
            else:
                self.status_lbl.setText(
                    f"Otra aplicación tiene reservada {label} en Windows. "
                    "Ciérrala o revisa 'Apps de inicio' para que no vuelva a abrirse.")
            self.claim_btn.setVisible(True)
        self.status_card.style().unpolish(self.status_card)
        self.status_card.style().polish(self.status_card)

        if not conflicts:
            empty_card = QFrame()
            empty_card.setObjectName("card")
            el = QHBoxLayout(empty_card)
            el.setContentsMargins(14, 10, 14, 10)
            em = QLabel(
                "No se detectaron conflictos conocidos en ejecución "
                "(Recortes, OneDrive, Lightshot, Greenshot, ShareX, Snagit o PicPick).")
            em.setObjectName("muted")
            em.setWordWrap(True)
            el.addWidget(em)
            self.conflicts_container.addWidget(empty_card)
        else:
            for c in conflicts:
                row_card = QFrame()
                row_card.setObjectName("card")
                rl = QHBoxLayout(row_card)
                rl.setContentsMargins(14, 10, 14, 10)
                rl.setSpacing(10)
                col = QVBoxLayout()
                col.setSpacing(2)
                nl = QLabel(c["name"])
                nl.setObjectName("section")
                rs = QLabel(c["reason"])
                rs.setObjectName("muted")
                rs.setWordWrap(True)
                col.addWidget(nl)
                col.addWidget(rs)
                rl.addLayout(col, 1)

                kind = c["kind"]
                if kind == "win_prtsc":
                    act = QPushButton("Desactivar")
                    act.setObjectName("chip")
                    act.setCursor(Qt.CursorShape.PointingHandCursor)
                    act.clicked.connect(self._fix_win_prtsc)
                elif kind == "onedrive_prtsc":
                    act = QPushButton("Desactivar")
                    act.setObjectName("chip")
                    act.setCursor(Qt.CursorShape.PointingHandCursor)
                    act.clicked.connect(self._fix_onedrive_prtsc)
                else:
                    exe = c["exe"]
                    act = QPushButton("Cerrar app")
                    act.setObjectName("chip")
                    act.setCursor(Qt.CursorShape.PointingHandCursor)
                    act.clicked.connect(lambda _=False, e=exe, n=c["name"]: self._close_app(e, n))
                rl.addWidget(act)
                self.conflicts_container.addWidget(row_card)

        self.adjustSize()

    def _set_feedback(self, text: str, kind: str = "muted"):
        colors = {"muted": "#9aa0b0", "ok": "#4ade80", "err": "#f87171"}
        self.feedback_lbl.setStyleSheet(f"color:{colors.get(kind, '#9aa0b0')}; font-size:12px;")
        self.feedback_lbl.setText(text)

    def _reapply_hotkeys(self):
        if self._app is not None:
            self._app.apply_capture_hotkeys()

    def _fix_win_prtsc(self):
        ok = set_windows_snipping_prtsc_enabled(False)
        self._reapply_hotkeys()
        if ok and not is_windows_snipping_prtsc_enabled():
            self._set_feedback("Recortes de Windows desactivado en Impr Pant.", "ok")
        else:
            self._set_feedback(
                "No se pudo cambiar automáticamente. Usa 'Teclado de Windows'.", "err")
        self._refresh()

    def _fix_onedrive_prtsc(self):
        ok = set_onedrive_prtsc_enabled(False)
        self._reapply_hotkeys()
        if ok and not is_onedrive_prtsc_enabled():
            self._set_feedback("Captura de Impr Pant desactivada en OneDrive.", "ok")
        else:
            self._set_feedback(
                "No se pudo cambiar la opción de OneDrive automáticamente.", "err")
        self._refresh()

    def _close_app(self, exe: str, name: str):
        ok = close_competing_app(exe)
        if ok:
            self._set_feedback(f"Se cerró {name}. Re-asignando Impr Pant…", "ok")
            QTimer.singleShot(250, self._after_close)
        else:
            self._set_feedback(
                f"No se pudo cerrar {name} (puede estar ejecutándose como administrador).", "err")
            self._refresh()

    def _after_close(self):
        self._reapply_hotkeys()
        self._refresh()

    def _claim_all(self):
        changed = []
        if is_windows_snipping_prtsc_enabled():
            if set_windows_snipping_prtsc_enabled(False):
                changed.append("Recortes de Windows")
        if is_onedrive_prtsc_enabled():
            if set_onedrive_prtsc_enabled(False):
                changed.append("OneDrive")
        self._reapply_hotkeys()
        ok_reg = self._is_prtsc_registered()
        if ok_reg:
            if changed:
                self._set_feedback(
                    f"Listo: se liberó {', '.join(changed)} y {APP_NAME} tomó Impr Pant.", "ok")
            else:
                self._set_feedback(f"{APP_NAME} ya tiene el control de Impr Pant.", "ok")
        elif changed:
            self._set_feedback(
                f"Se desactivó {', '.join(changed)}. Cierra las apps restantes de la lista "
                "para terminar de liberar Impr Pant.", "muted")
        else:
            self._set_feedback(
                "Cierra la app que esté usando Impr Pant en la lista o revisa 'Apps de inicio'.",
                "err")
        self._refresh()


class NewFolderDialog(QDialog):
    """Diálogo rápido para crear una nueva carpeta de capturas y elegir su ubicación."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Crear carpeta de capturas")
        self.setWindowIcon(make_icon())
        self.setStyleSheet(DIALOG_QSS)
        self.setFixedWidth(500)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        base_str = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
        self._base_dir = Path(base_str) if base_str else Path.home() / "Pictures"
        self.created_path: Path | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        t = QLabel("Crear carpeta para tus capturas")
        t.setObjectName("title")
        root.addWidget(t)

        loc_row = QHBoxLayout()
        loc_row.setSpacing(8)
        self.base_lbl = QLabel()
        self.base_lbl.setObjectName("muted")
        self.base_lbl.setWordWrap(True)
        loc_row.addWidget(self.base_lbl, 1)
        pick_base = QPushButton("Cambiar ubicación…")
        pick_base.setObjectName("chip")
        pick_base.setCursor(Qt.CursorShape.PointingHandCursor)
        pick_base.clicked.connect(self._pick_base)
        loc_row.addWidget(pick_base)
        root.addLayout(loc_row)

        lbl_name = QLabel("Nombre de la nueva carpeta:")
        lbl_name.setObjectName("section")
        root.addWidget(lbl_name)

        self.name_edit = QLineEdit(APP_NAME)
        self.name_edit.selectAll()
        self.name_edit.textChanged.connect(self._update_preview)
        root.addWidget(self.name_edit)

        self.preview_lbl = QLabel()
        self.preview_lbl.setObjectName("pathbox")
        self.preview_lbl.setWordWrap(True)
        self.preview_lbl.setMinimumHeight(44)
        root.addWidget(self.preview_lbl)

        self.err_lbl = QLabel("")
        self.err_lbl.setStyleSheet("color:#f87171; font-size:12px;")
        self.err_lbl.hide()
        root.addWidget(self.err_lbl)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch()
        cancel = QPushButton("Cancelar")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        self.ok_btn = QPushButton("Crear y usar carpeta")
        self.ok_btn.setObjectName("primary")
        self.ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ok_btn.clicked.connect(self._create)
        btns.addWidget(cancel)
        btns.addWidget(self.ok_btn)
        root.addLayout(btns)

        self._update_preview()
        _center_on_cursor_screen(self)

    def _pick_base(self):
        d = QFileDialog.getExistingDirectory(
            self, "Elige dónde crear la carpeta", str(self._base_dir))
        if d:
            self._base_dir = Path(d)
            self._update_preview()

    def _clean_name(self) -> str:
        raw = self.name_edit.text().strip()
        return raw.strip(". ")

    def _update_preview(self):
        name = self._clean_name()
        self.base_lbl.setText(f"Ubicación base: {self._base_dir}")
        bad = any(ch in name for ch in '<>:"/\\|?*')
        if not name or bad:
            self.preview_lbl.setText(str(self._base_dir / "..."))
            self.ok_btn.setEnabled(False)
            if bad:
                self.err_lbl.setText("El nombre no puede contener caracteres como \\ / : * ? \" < > |")
                self.err_lbl.show()
            else:
                self.err_lbl.hide()
            return
        self.err_lbl.hide()
        self.ok_btn.setEnabled(True)
        self.preview_lbl.setText(str(self._base_dir / name))
        self.adjustSize()

    def _create(self):
        name = self._clean_name()
        if not name:
            return
        target = self._base_dir / name
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.err_lbl.setText(f"No se pudo crear la carpeta: {exc}")
            self.err_lbl.show()
            return
        set_save_dir(target)
        self.created_path = target
        self.accept()


def create_new_folder(parent=None) -> Path | None:
    dlg = NewFolderDialog(parent)
    return dlg.created_path if dlg.exec() == QDialog.DialogCode.Accepted else None


class TutorialDialog(QDialog):
    """Configuración inicial y guía rápida de FizzShot (2 pasos claros)."""
    capture_requested = pyqtSignal()

    def __init__(self, app_ctrl, parent=None):
        super().__init__(parent)
        self._app = app_ctrl
        self._want_capture = False
        self.setWindowTitle(f"Bienvenido a {APP_NAME}")
        self.setWindowIcon(make_icon())
        self.setStyleSheet(DIALOG_QSS)
        self.setFixedWidth(630)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(14)

        # ---- cabecera
        hdr = QHBoxLayout()
        hdr.setSpacing(14)
        ico = QLabel()
        ico.setPixmap(draw_icon(44))
        hdr.addWidget(ico)
        tcol = QVBoxLayout()
        tcol.setSpacing(2)
        t1 = QLabel(f"Bienvenido a {APP_NAME}")
        t1.setObjectName("title")
        t2 = QLabel("Configura tu carpeta y tu tecla de captura en 10 segundos (puedes cambiarlas luego).")
        t2.setObjectName("subtitle")
        t2.setWordWrap(True)
        tcol.addWidget(t1)
        tcol.addWidget(t2)
        hdr.addLayout(tcol, 1)
        root.addLayout(hdr)

        # ---- indicador de pasos clickeable
        pills_row = QHBoxLayout()
        pills_row.setSpacing(8)
        self._pill_group = QButtonGroup(self)
        self._pill_group.setExclusive(True)
        self._pills: list[QPushButton] = []
        for idx, text in enumerate(("1. Carpeta y tecla", "2. Herramientas Pro")):
            b = QPushButton(text)
            b.setObjectName("steppill")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _, i=idx: self._go(i))
            self._pill_group.addButton(b)
            self._pills.append(b)
            pills_row.addWidget(b)
        pills_row.addStretch()
        root.addLayout(pills_row)

        # ---- páginas
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_page_setup())
        self.stack.addWidget(self._build_page_tools())
        root.addWidget(self.stack, 1)

        div = QFrame()
        div.setObjectName("divider")
        root.addWidget(div)

        # ---- pie de botones
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.left_btn = QPushButton("Omitir")
        self.left_btn.setObjectName("ghost")
        self.left_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.left_btn.clicked.connect(self._on_left)
        foot.addWidget(self.left_btn)
        foot.addStretch()

        self.tray_btn = QPushButton("Ir a la bandeja")
        self.tray_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.tray_btn.clicked.connect(self.accept)
        foot.addWidget(self.tray_btn)

        self.next_btn = QPushButton("Siguiente →")
        self.next_btn.setObjectName("primary")
        self.next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_btn.clicked.connect(self._on_next)
        foot.addWidget(self.next_btn)
        root.addLayout(foot)

        self._refresh_dynamic()
        self._go(0)
        _center_on_cursor_screen(self)

    def _build_page_setup(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(12)

        # ---- Bloque 1: Carpeta de capturas (elegir o crear)
        fcard = QFrame()
        fcard.setObjectName("card")
        fl = QVBoxLayout(fcard)
        fl.setContentsMargins(16, 13, 16, 13)
        fl.setSpacing(8)

        ft = QLabel("Carpeta donde se guardan tus capturas")
        ft.setObjectName("section")
        fd = QLabel(
            f"Elige una carpeta existente o crea una nueva para tus PNG sin pérdida (Ctrl+S). "
            "Luego puedes cambiarla desde la bandeja o desde la barra de captura.")
        fd.setObjectName("muted")
        fd.setWordWrap(True)
        fl.addWidget(ft)
        fl.addWidget(fd)

        self.folder_lbl = QLabel()
        self.folder_lbl.setObjectName("pathbox")
        self.folder_lbl.setWordWrap(True)
        fl.addWidget(self.folder_lbl)

        fbrow = QHBoxLayout()
        fbrow.setSpacing(8)
        btn_pick = QPushButton("Elegir carpeta…")
        btn_pick.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_pick.clicked.connect(self._change_folder)
        btn_create = QPushButton("Crear carpeta nueva…")
        btn_create.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_create.clicked.connect(self._create_folder)
        btn_open = QPushButton("Abrir")
        btn_open.setObjectName("ghost")
        btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_open.clicked.connect(self._open_folder)
        fbrow.addWidget(btn_pick)
        fbrow.addWidget(btn_create)
        fbrow.addWidget(btn_open)
        fbrow.addStretch()
        fl.addLayout(fbrow)
        lay.addWidget(fcard)

        # ---- Bloque 2: Tecla de captura (reemplazar Impr Pant o elegir la que prefieran)
        hk_card = QFrame()
        hk_card.setObjectName("accentcard")
        hl = QVBoxLayout(hk_card)
        hl.setContentsMargins(16, 13, 16, 13)
        hl.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)
        lbl = QLabel("Tecla de captura:")
        lbl.setObjectName("section")
        self.hk_badge = QLabel()
        self.hk_badge.setObjectName("badge")
        top.addWidget(lbl)
        top.addWidget(self.hk_badge)
        top.addStretch()
        change_hk = QPushButton("Cambiar tecla…")
        change_hk.setCursor(Qt.CursorShape.PointingHandCursor)
        change_hk.clicked.connect(self._change_hotkey)
        top.addWidget(change_hk)
        hl.addLayout(top)

        self.hk_sub = QLabel()
        self.hk_sub.setObjectName("muted")
        self.hk_sub.setWordWrap(True)
        hl.addWidget(self.hk_sub)

        wrow = QHBoxLayout()
        wrow.setSpacing(8)
        self.win_prtsc_btn = QPushButton("Ajustes de Windows →")
        self.win_prtsc_btn.setObjectName("chip")
        self.win_prtsc_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.win_prtsc_btn.setToolTip(
            "Libera la tecla Impr Pant de Recortes de Windows o abre sus ajustes")
        self.win_prtsc_btn.clicked.connect(self._on_win_prtsc_clicked)
        wrow.addWidget(self.win_prtsc_btn)

        self.claim_btn = QPushButton("Dejar predeterminada…")
        self.claim_btn.setObjectName("chip")
        self.claim_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.claim_btn.setToolTip(
            "Detecta apps que compiten por Impr Pant y te permite liberarlas en un clic")
        self.claim_btn.clicked.connect(self._open_claim_dialog)
        wrow.addWidget(self.claim_btn)
        wrow.addStretch()
        hl.addLayout(wrow)
        lay.addWidget(hk_card)
        lay.addStretch()
        return page

    def _build_page_tools(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 2, 0, 2)
        outer.setSpacing(10)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)

        items = [
            ("arrow", "Anotaciones rápidas",
             "Arrastra un área y anota con Flecha (A), Texto (T), Pasos (N), "
             "Resaltador (H) o Pixelar datos privados (M). Colores con 1–9 y grosor con +/-."),
            ("pin", "Fijar en pantalla (F)",
             "Deja cualquier recorte flotando encima estilo Canva. Redimensiónalo "
             "desde las esquinas, usa el menú (⋯) o pulsa X / Esc para quitarlo."),
            ("ocr", "Extraer texto OCR (O)",
             "Reconoce y copia el texto de cualquier imagen al portapapeles usando el "
             "motor nativo de Windows, 100% offline y privado."),
            ("copy", "Copiar, guardar y marco",
             "Enter o Ctrl+C copia sin pérdida · Ctrl+S guarda directo en PNG · "
             "Ctrl+Shift+C guarda y copia · B cambia el color del marco (Shift+B sin borde)."),
        ]
        for idx, (icon_key, title, desc) in enumerate(items):
            card = QFrame()
            card.setObjectName("card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 12, 14, 12)
            cl.setSpacing(6)
            row = QHBoxLayout()
            row.setSpacing(8)
            ic = QLabel()
            ic.setPixmap(tool_icon(icon_key, "#00C2E0").pixmap(20, 20))
            t = QLabel(title)
            t.setObjectName("section")
            row.addWidget(ic)
            row.addWidget(t)
            row.addStretch()
            cl.addLayout(row)
            dl = QLabel(desc)
            dl.setObjectName("muted")
            dl.setWordWrap(True)
            cl.addWidget(dl)
            cl.addStretch()
            grid.addWidget(card, idx // 2, idx % 2)
        outer.addLayout(grid)

        tip = QFrame()
        tip.setObjectName("accentcard")
        tl = QVBoxLayout(tip)
        tl.setContentsMargins(14, 10, 14, 10)
        tip_lbl = QLabel(
            f"{APP_NAME} vive en la bandeja del sistema (junto al reloj). Haz clic derecho "
            "en su icono cuando quieras cambiar la tecla, cambiar la carpeta o reabrir esta guía.")
        tip_lbl.setObjectName("muted")
        tip_lbl.setWordWrap(True)
        tl.addWidget(tip_lbl)
        outer.addWidget(tip)
        return page

    def _on_win_prtsc_clicked(self):
        if is_windows_snipping_prtsc_enabled():
            if set_windows_snipping_prtsc_enabled(False) and not is_windows_snipping_prtsc_enabled():
                if self._app is not None:
                    self._app.apply_capture_hotkeys()
                self._refresh_dynamic()
                return
        open_windows_prtsc_settings()

    def _open_claim_dialog(self):
        if self._app is not None:
            self._app.open_claim_dialog(parent=self)
        else:
            dlg = ClaimPrtscDialog(None, parent=self)
            dlg.exec()
        self._refresh_dynamic()

    def _refresh_dynamic(self):
        mods, vk, label = get_capture_hotkey()
        self.hk_badge.setText(label)
        conflicts = detect_capture_conflicts() if (mods == 0 and vk == VK_SNAPSHOT) else []
        if mods == 0 and vk == VK_SNAPSHOT:
            if is_windows_snipping_prtsc_enabled():
                self.hk_sub.setText(
                    "Windows tiene Recortes activado en Impr Pant. Pulsa el botón de abajo para "
                    f"liberarlo automáticamente para {APP_NAME}, o cambia la tecla arriba "
                    f"(respaldo: {BACKUP_HOTKEY[2]}).")
                self.win_prtsc_btn.setText("Liberar Impr Pant ahora →")
            elif conflicts:
                names = ", ".join(c["name"] for c in conflicts[:3])
                self.hk_sub.setText(
                    f"Detectamos otras apps que pueden ocupar Impr Pant ({names}). "
                    "Pulsa 'Dejar predeterminada…' para revisarlas en un solo lugar.")
                self.win_prtsc_btn.setText("Ajustes de Windows →")
            else:
                self.hk_sub.setText(
                    f"{APP_NAME} usa Impr Pant para reemplazar la captura de Windows "
                    f"(respaldo: {BACKUP_HOTKEY[2]}). Recortes de Windows está desactivado.")
                self.win_prtsc_btn.setText("Ajustes de Windows →")
        else:
            self.hk_sub.setText(
                f"Tu tecla elegida reemplaza la captura rápida por {label} "
                f"(respaldo: {BACKUP_HOTKEY[2]}). Puedes cambiarla de nuevo cuando quieras.")
            self.win_prtsc_btn.setText("Ajustes de Windows →")
        self.folder_lbl.setText(str(ensure_save_dir()))

    def _go(self, idx: int):
        idx = max(0, min(self.stack.count() - 1, idx))
        self.stack.setCurrentIndex(idx)
        self._pills[idx].setChecked(True)
        is_last = idx == self.stack.count() - 1
        self.left_btn.setText("Omitir" if idx == 0 else "← Anterior")
        self.tray_btn.setVisible(is_last)
        self.next_btn.setText("¡Probar captura ahora!" if is_last else "Siguiente →")

    def _on_left(self):
        idx = self.stack.currentIndex()
        if idx == 0:
            self.reject()
        else:
            self._go(idx - 1)

    def _on_next(self):
        idx = self.stack.currentIndex()
        if idx < self.stack.count() - 1:
            self._go(idx + 1)
        else:
            self._want_capture = True
            self.accept()

    def _change_hotkey(self):
        if self._app is not None:
            self._app.open_hotkey_dialog(parent=self)
        else:
            dlg = HotkeyDialog(None, parent=self)
            dlg.exec()
        self._refresh_dynamic()

    def _change_folder(self):
        d = pick_folder(self)
        if d:
            self._refresh_dynamic()
            if self._app is not None:
                self._app._refresh_menu()

    def _create_folder(self):
        d = create_new_folder(self)
        if d:
            self._refresh_dynamic()
            if self._app is not None:
                self._app._refresh_menu()

    def _open_folder(self):
        d = ensure_save_dir()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    def done(self, result: int):
        s = cfg()
        s.setValue("tutorial_seen", True)
        s.setValue("welcomed", True)
        s.sync()
        super().done(result)
        if self._want_capture:
            self.capture_requested.emit()


class OcrResultDialog(QDialog):
    """Ventana emergente editable para revisar, corregir y copiar el texto extraído por OCR."""

    def __init__(self, text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Texto extraído (OCR)")
        self.setWindowIcon(make_icon())
        self.setStyleSheet(DIALOG_QSS)
        self.setMinimumSize(520, 320)
        self.resize(560, 360)
        self.setWindowFlags(
            (self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
            | Qt.WindowType.WindowStaysOnTopHint)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        ico = QLabel()
        ico.setPixmap(tool_icon("ocr", "#00C2E0").pixmap(26, 26))
        hdr.addWidget(ico)
        t = QLabel("Texto extraído (OCR)")
        t.setObjectName("title")
        hdr.addWidget(t)
        hdr.addStretch()
        self.pill = QLabel("✓ Copiado al portapapeles")
        self.pill.setObjectName("okpill")
        hdr.addWidget(self.pill)
        root.addLayout(hdr)

        self.editor = QPlainTextEdit()
        self.editor.setPlainText(text)
        self.editor.textChanged.connect(self._on_text_changed)
        root.addWidget(self.editor, 1)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.meta_lbl = QLabel()
        self.meta_lbl.setObjectName("muted")
        foot.addWidget(self.meta_lbl)
        foot.addStretch()

        self.copy_btn = QPushButton("Copiar texto")
        self.copy_btn.setObjectName("primary")
        self.copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_btn.clicked.connect(self._copy_text)
        foot.addWidget(self.copy_btn)

        close_btn = QPushButton("Cerrar (Esc)")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        foot.addWidget(close_btn)
        root.addLayout(foot)

        self._update_meta()
        _center_on_cursor_screen(self)

    def _update_meta(self):
        txt = self.editor.toPlainText()
        lines = len(txt.splitlines()) if txt else 0
        self.meta_lbl.setText(f"{lines} línea{'s' if lines != 1 else ''} · {len(txt)} caracteres  ·  Editable")

    def _on_text_changed(self):
        self._update_meta()
        self.pill.setText("Editado (pulsa Copiar)")
        self.pill.setStyleSheet(
            "background:#27223d; color:#c4b5fd; border:1px solid #5b47a8;"
            "border-radius:7px; padding:3px 9px; font-size:11px; font-weight:600;")

    def _copy_text(self):
        QApplication.clipboard().setText(self.editor.toPlainText())
        self.pill.setText("✓ Copiado al portapapeles")
        self.pill.setStyleSheet("")
        self.accept()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and (
                e.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self._copy_text()
            return
        super().keyPressEvent(e)


class FloatingToast(QWidget):
    """Pantallita flotante discreta que muestra un aviso breve y desaparece sola."""

    def __init__(self, text: str, bg_color: str = "#e53935", duration_ms: int = 900, parent=None):
        super().__init__(parent)
        self._text = text
        self._bg_color = QColor(bg_color)
        self._opacity = 1.0
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        fm = _fm(11, bold=True)
        pad_x, pad_y = 14, 6
        w = max(84, fm.horizontalAdvance(text) + pad_x * 2)
        h = fm.height() + pad_y * 2
        self.setFixedSize(w, h)

        pos = QCursor.pos()
        screen = QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
        geo = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        x = max(geo.left() + 12, min(pos.x() - w // 2, geo.right() - w - 12))
        y = max(geo.top() + 12, min(pos.y() - h - 16, geo.bottom() - h - 12))
        self.move(x, y)

        self._fade_timer = QTimer(self)
        self._fade_timer.setInterval(20)
        self._fade_timer.timeout.connect(self._step_fade)
        QTimer.singleShot(max(100, duration_ms), self._fade_timer.start)

    def _step_fade(self):
        self._opacity = max(0.0, self._opacity - 0.12)
        self.setWindowOpacity(self._opacity)
        if self._opacity <= 0.0:
            self._fade_timer.stop()
            self.close()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setBrush(self._bg_color)
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setFont(_font(11, bold=True))
        p.setPen(QColor("#ffffff"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self._text)


# ============================================================ aplicación
class ReviewDialog(QDialog):
    """Aviso discreto y único (se muestra solo una vez tras N capturas exitosas)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Tu opinión")
        self.setWindowIcon(make_icon())
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedWidth(440)
        self.setStyleSheet(
            f"QDialog {{ background:#161820; color:#e8e8ee; font-family:'Segoe UI'; }}"
            f"QLabel {{ color:#e8e8ee; }}"
            f"QPushButton {{ background:#262a38; color:#e8e8ee; border:1px solid #3c4257; "
            f"border-radius:8px; padding:8px 14px; font-weight:600; }}"
            f"QPushButton:hover {{ background:#343a4d; }}"
            f"QPushButton#yes {{ background:{ACCENT}; border:none; color:white; }}"
            f"QPushButton#yes:hover {{ background:#9170ff; }}"
            f"QPushButton#never {{ background:transparent; border:none; color:#94a3b8; font-weight:400; }}"
            f"QPushButton#never:hover {{ color:#e2e8f0; text-decoration:underline; }}"
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 18)
        root.setSpacing(14)

        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        ico = QLabel()
        ico.setPixmap(draw_icon(40))
        ico.setFixedSize(40, 40)
        hdr.addWidget(ico)
        t = QLabel(f"¿Te está sirviendo {APP_NAME}?")
        ft = QFont("Segoe UI", 13)
        ft.setBold(True)
        t.setFont(ft)
        hdr.addWidget(t, 1)
        root.addLayout(hdr)

        msg = QLabel(
            f"Si {APP_NAME} te ahorra tiempo en tu día a día, dejarnos una calificación "
            f"en la Microsoft Store ayuda muchísimo a que más personas lo descubran.\n\n"
            f"Este aviso solo aparece una vez."
        )
        msg.setWordWrap(True)
        msg.setStyleSheet("color:#cbd5e1; font-size:12px; line-height:1.4;")
        root.addWidget(msg)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        b_yes = QPushButton("★  Sí, calificar")
        b_yes.setObjectName("yes")
        b_yes.setCursor(Qt.CursorShape.PointingHandCursor)
        b_yes.clicked.connect(self._open_store_review)

        b_no = QPushButton("No, gracias")
        b_no.setCursor(Qt.CursorShape.PointingHandCursor)
        b_no.clicked.connect(self.reject)

        b_never = QPushButton("No volver a mostrar")
        b_never.setObjectName("never")
        b_never.setCursor(Qt.CursorShape.PointingHandCursor)
        b_never.clicked.connect(self.reject)

        btns.addWidget(b_yes)
        btns.addWidget(b_no)
        btns.addStretch(1)
        btns.addWidget(b_never)
        root.addLayout(btns)

    def _open_store_review(self):
        url = (f"ms-windows-store://review/?ProductId={STORE_PRODUCT_ID}"
               if STORE_PRODUCT_ID else
               f"ms-windows-store://search/?query={APP_NAME}")
        QDesktopServices.openUrl(QUrl(url))
        self.accept()


class App(QObject):
    hotkey = pyqtSignal()
    ocr_done = pyqtSignal(str)
    qr_done = pyqtSignal(str)
    _clip_ready = pyqtSignal(object, bytes, bytes, bool)
    _save_done = pyqtSignal(str, bool, bool)

    def __init__(self, is_startup: bool = False):
        super().__init__()
        self.overlay = None
        self.pins: list[PinnedWindow] = []
        self._last_path: str | None = None   # última captura guardada (para abrir al clic)
        self._hotkeys_paused = False
        self._tutorial_dlg: TutorialDialog | None = None
        self._hotkey_dlg: HotkeyDialog | None = None
        self._claim_dlg: ClaimPrtscDialog | None = None
        self._tray_msg_kind: str = "saved"
        self._ocr_dlg: OcrResultDialog | None = None
        self._review_dlg: ReviewDialog | None = None
        self._toast: FloatingToast | None = None
        self.ocr_done.connect(self._on_ocr_done)
        self.qr_done.connect(self._on_qr_done)
        self._clip_ready.connect(self._on_clip_ready)
        self._save_done.connect(self._on_save_done)

        # Crea automáticamente la carpeta de capturas (Imágenes\FizzShot) si no existe
        ensure_save_dir()

        self.tray = QSystemTrayIcon(make_icon())
        menu = QMenu()
        self.a_dir = QAction("", menu)
        self.a_dir.setEnabled(False)
        self.a_cap = QAction("", menu)
        self.a_cap.triggered.connect(self.capture)
        a2 = QAction("Abrir carpeta de capturas", menu)
        a2.triggered.connect(self.open_folder)
        a3 = QAction("Cambiar carpeta de capturas…", menu)
        a3.triggered.connect(self.change_folder)
        a3_new = QAction("Crear nueva carpeta de capturas…", menu)
        a3_new.triggered.connect(self.create_folder)
        self.a_hk = QAction("", menu)
        self.a_hk.triggered.connect(lambda: self.open_hotkey_dialog(None))
        self.a_claim = QAction("Dejar Impr Pant predeterminado…", menu)
        self.a_claim.triggered.connect(lambda: self.open_claim_dialog(None))
        a_tut = QAction("Tutorial / Configuración inicial…", menu)
        a_tut.triggered.connect(self.show_tutorial)
        a4 = QAction("Salir", menu)
        a4.triggered.connect(QApplication.quit)
        menu.addAction(self.a_cap)
        menu.addSeparator()
        menu.addAction(self.a_dir)
        menu.addAction(a2)
        menu.addAction(a3)
        menu.addAction(a3_new)
        menu.addSeparator()
        menu.addAction(self.a_hk)
        menu.addAction(self.a_claim)
        menu.addAction(a_tut)
        menu.addSeparator()
        menu.addAction(a4)
        menu.aboutToShow.connect(self._refresh_menu)
        self.menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda r: self.capture() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        self._refresh_menu()
        self.tray.show()
        self.hotkey.connect(self.capture)
        self.tray.messageClicked.connect(self._on_tray_message_clicked)
        self._hk: WinHotkeys | None = None
        self._start_hotkeys()
        # Al arrancar Windows, explorer.exe puede tardar unos segundos en mostrar la bandeja;
        # re-verificamos y pre-calentamos iconos/fuentes para que la 1ª captura sea instantánea.
        # Tras el arranque no usamos polling periódico: WinHotkeys escucha WM_POWERBROADCAST
        # (al volver de suspensión), WM_DISPLAYCHANGE y TaskbarCreated para 0 wakeups en reposo.
        QTimer.singleShot(400, self._prewarm_caches)
        QTimer.singleShot(2500, self._ensure_tray_and_hotkeys)
        QTimer.singleShot(6000, self._ensure_tray_and_hotkeys)

        s = cfg()
        if is_startup and not s.value("welcomed", False, type=bool):
            s.setValue("welcomed", True)
            _, _, hk_label = get_capture_hotkey()
            self.tray.showMessage(
                f"{APP_NAME} listo",
                f"Pulsa {hk_label} para capturar.\nSe guarda en: {get_save_dir()}")

    def needs_tutorial(self) -> bool:
        return not cfg().value("tutorial_seen", False, type=bool)

    def show_tutorial(self):
        if self._tutorial_dlg is not None:
            self._tutorial_dlg.show()
            force_foreground_window(self._tutorial_dlg)
            return
        dlg = TutorialDialog(self)
        dlg.capture_requested.connect(lambda: QTimer.singleShot(280, self.capture))
        dlg.finished.connect(self._on_tutorial_closed)
        self._tutorial_dlg = dlg
        dlg.show()
        force_foreground_window(dlg)

    def _on_tutorial_closed(self):
        if self._tutorial_dlg is not None:
            self._tutorial_dlg.deleteLater()
            self._tutorial_dlg = None
        self._refresh_menu()

    def open_hotkey_dialog(self, parent=None):
        if self._hotkey_dlg is not None:
            self._hotkey_dlg.show()
            force_foreground_window(self._hotkey_dlg)
            return
        dlg = HotkeyDialog(self, parent=parent)
        self._hotkey_dlg = dlg
        dlg.hotkey_changed.connect(self._on_hotkey_changed)
        try:
            dlg.exec()
        finally:
            self._hotkey_dlg = None
            dlg.deleteLater()
            self._refresh_menu()

    def open_claim_dialog(self, parent=None):
        if self._claim_dlg is not None:
            self._claim_dlg.show()
            force_foreground_window(self._claim_dlg)
            return
        dlg = ClaimPrtscDialog(self, parent=parent)
        self._claim_dlg = dlg
        try:
            dlg.exec()
        finally:
            self._claim_dlg = None
            dlg.deleteLater()
            self._refresh_menu()

    def _on_tray_message_clicked(self):
        if self._tray_msg_kind == "conflict":
            self._tray_msg_kind = "saved"
            self.open_claim_dialog(None)
            return
        self._open_last_saved()

    def _on_hotkey_changed(self, label: str):
        self._refresh_menu()
        self.tray.showMessage(
            f"{APP_NAME} — Tecla actualizada",
            f"Ahora puedes capturar con {label} (respaldo: {BACKUP_HOTKEY[2]}).")

    def _prewarm_caches(self):
        """Pre-renderiza iconos vectoriales y fuentes en segundo plano tras iniciar."""
        for key, _, _ in TOOLS:
            tool_icon(key)
        for key in ("undo", "redo", "beautify", "pin", "ocr", "qr", "folder", "settings",
                    "copy", "save", "close", "minus", "plus"):
            tool_icon(key)
        tool_icon("copy", "#ffffff")
        tool_icon("save", "#ffffff")
        tool_icon("close", "#fecaca")
        border_wheel_icon(ACCENT)
        border_wheel_icon(None)
        for sz in (11, 12, 13, 14, 16):
            _fm(sz, False)
            _fm(sz, True)

    def pause_capture_hotkeys(self):
        """Desregistra temporalmente los atajos de captura (ej. mientras el usuario elige una tecla)."""
        self._hotkeys_paused = True
        if self._hk is not None:
            for hid in (1, 11, 12, 2):
                self._hk.unregister(hid)

    def apply_capture_hotkeys(self) -> tuple[bool, bool]:
        """Registra el atajo principal configurado y el respaldo Ctrl+Alt+S."""
        self._hotkeys_paused = False
        if self._hk is None:
            return True, True
        for hid in (1, 11, 12, 2):
            self._hk.unregister(hid)
        mods, vk, _ = get_capture_hotkey()
        if mods == 0 and vk == VK_SNAPSHOT and is_windows_snipping_prtsc_enabled():
            set_windows_snipping_prtsc_enabled(False)
        ok_main = self._hk.register(1, mods, vk)
        if mods == 0 and vk == VK_SNAPSHOT:
            self._hk.register(11, WinHotkeys.MOD_CONTROL, VK_SNAPSHOT)
            self._hk.register(12, WinHotkeys.MOD_SHIFT, VK_SNAPSHOT)
        bk_mods, bk_vk, _ = BACKUP_HOTKEY
        if mods == bk_mods and vk == bk_vk:
            ok_alt = ok_main
        else:
            ok_alt = self._hk.register(2, bk_mods, bk_vk)
        if not ok_main and mods == 0 and vk == VK_SNAPSHOT:
            self._hk.install_prtsc_hook_fallback()
        return ok_main, ok_alt

    def test_and_set_hotkey(self, mods: int, vk: int, label: str) -> tuple[bool, str]:
        """Prueba en tiempo real si Windows permite registrar el atajo antes de guardarlo."""
        if sys.platform != "win32" or self._hk is None:
            set_capture_hotkey(mods, vk, label)
            self._refresh_menu()
            return True, "Atajo actualizado."
        self.pause_capture_hotkeys()
        if mods == 0 and vk == VK_SNAPSHOT and is_windows_snipping_prtsc_enabled():
            set_windows_snipping_prtsc_enabled(False)
        if not self._hk.register(1, mods, vk):
            # Otro programa ya reservó esa combinación: restaurar el atajo previo
            self.apply_capture_hotkeys()
            return (False,
                    f"'{label}' está en uso por otra aplicación o Windows. "
                    "Prueba con otra tecla (por ejemplo F9, Alt+Q o Ctrl+Shift+A).")
        self._hk.unregister(1)
        set_capture_hotkey(mods, vk, label)
        self.apply_capture_hotkeys()
        self._refresh_menu()
        return True, "Atajo guardado correctamente."

    def _ensure_tray_and_hotkeys(self):
        """Reintenta mostrar el icono de bandeja y registrar atajos si Windows aún
        estaba terminando de cargar el escritorio o al volver de suspensión."""
        if not self.tray.isVisible():
            self.tray.show()
        if self._hk is not None and not self._hotkeys_paused:
            mods, vk, _ = get_capture_hotkey()
            ok_main = self._hk.register(1, mods, vk)
            if mods == 0 and vk == VK_SNAPSHOT:
                self._hk.register(11, WinHotkeys.MOD_CONTROL, VK_SNAPSHOT)
                self._hk.register(12, WinHotkeys.MOD_SHIFT, VK_SNAPSHOT)
            bk_mods, bk_vk, _ = BACKUP_HOTKEY
            if not (mods == bk_mods and vk == bk_vk):
                self._hk.register(2, bk_mods, bk_vk)
            if not ok_main and mods == 0 and vk == VK_SNAPSHOT:
                self._hk.install_prtsc_hook_fallback()

    def _refresh_menu(self):
        d = get_save_dir()
        _, _, hk_label = get_capture_hotkey()
        text = str(d)
        if len(text) > 48:
            text = "…" + text[-47:]
        self.a_cap.setText(f"Capturar  ({hk_label})")
        self.a_dir.setText(f"Carpeta: {text}")
        self.a_hk.setText(f"Cambiar tecla de captura ({hk_label})…")
        self.tray.setToolTip(f"{APP_NAME} ({hk_label})\nGuardando en: {d}")

    def _start_hotkeys(self):
        emit = self.hotkey.emit
        if sys.platform == "win32":
            self._hk = WinHotkeys(emit, on_resume=self._ensure_tray_and_hotkeys)
            QApplication.instance().installNativeEventFilter(self._hk)
            QApplication.instance().aboutToQuit.connect(self._hk.unregister_all)
            ok_main, ok_alt = self.apply_capture_hotkeys()
            if not ok_main or not ok_alt:
                QTimer.singleShot(3000, self._check_hotkeys_after_boot)
            return

        # Otros sistemas: atajos con pynput
        try:
            from pynput import keyboard
        except ImportError:
            self.tray.showMessage(APP_NAME, "Instala pynput para usar atajos globales.")
            return
        try:
            self.listener = keyboard.GlobalHotKeys(
                {"<print_screen>": emit, "<ctrl>+<alt>+s": emit})
            self.listener.start()
        except Exception:
            pass

    def _check_hotkeys_after_boot(self):
        if self._hk is None or self._hotkeys_paused:
            return
        mods, vk, label = get_capture_hotkey()
        ok_main = self._hk.register(1, mods, vk)
        if mods == 0 and vk == VK_SNAPSHOT:
            self._hk.register(11, WinHotkeys.MOD_CONTROL, VK_SNAPSHOT)
            self._hk.register(12, WinHotkeys.MOD_SHIFT, VK_SNAPSHOT)
        bk_mods, bk_vk, bk_label = BACKUP_HOTKEY
        ok_alt = ok_main if (mods == bk_mods and vk == bk_vk) else self._hk.register(2, bk_mods, bk_vk)
        if not ok_main and mods == 0 and vk == VK_SNAPSHOT:
            ok_main = self._hk.install_prtsc_hook_fallback()
        if not ok_main and not ok_alt:
            self._tray_msg_kind = "conflict"
            self.tray.showMessage(
                APP_NAME,
                f"Otro programa está usando {label}. Haz clic aquí para "
                "liberar Impr Pant en un clic o cambiar tu tecla.")
        elif not ok_main:
            self._tray_msg_kind = "conflict"
            self.tray.showMessage(
                APP_NAME,
                f"No se pudo reservar {label} (otra app lo usa). Haz clic aquí "
                f"para liberarlo o usa {bk_label}.")

    def _register_esc_hotkeys(self):
        if self._hk is not None:
            self._hk.register(3, 0, 0x1B, self._on_escape_hotkey)
            self._hk.register(4, WinHotkeys.MOD_SHIFT, 0x1B, self._on_escape_hotkey)

    def _unregister_esc_hotkeys(self):
        if self._hk is not None:
            self._hk.unregister(3)
            self._hk.unregister(4)

    def _on_dialog_active(self, active: bool):
        if active:
            self._unregister_esc_hotkeys()
        elif self.overlay is not None:
            self._register_esc_hotkeys()

    def _on_escape_hotkey(self):
        """Garantiza que la tecla Esc cierre la captura el 100% de las veces,
        incluso si Windows no había entregado el foco de teclado al overlay."""
        if self.overlay is not None:
            e = self.overlay.text_edit
            if e is not None and e.text().strip():
                e.clear()
                self.overlay._commit_text()
                force_foreground_window(self.overlay)
            else:
                self.overlay.cancel()
        else:
            self._unregister_esc_hotkeys()

    def capture(self):
        if self.overlay is not None:
            force_foreground_window(self.overlay)
            return
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        pm = screen.grabWindow(0)  # resolución física completa
        self.overlay = Overlay(pm, screen)
        self.overlay.closed.connect(self._overlay_closed)
        self.overlay.message.connect(lambda m: self.tray.showMessage(APP_NAME, m))
        self.overlay.saved.connect(self._on_saved)
        self.overlay.copy_requested.connect(self._start_copy)
        self.overlay.save_requested.connect(self._start_save)
        self.overlay.pinned.connect(self._on_pinned)
        self.overlay.ocr_requested.connect(self._start_ocr)
        self.overlay.qr_requested.connect(self._start_qr)
        self.overlay.dialog_active.connect(self._on_dialog_active)
        self.overlay.settings_requested.connect(self._on_overlay_settings)
        self._register_esc_hotkeys()
        self.overlay.show()
        force_foreground_window(self.overlay)
        QTimer.singleShot(30, lambda: force_foreground_window(self.overlay) if self.overlay else None)
        QTimer.singleShot(60, _prewarm_ocr_async)

    def _on_overlay_settings(self, action: str):
        """Abre ajustes, tecla, carpeta o tutorial al salir del overlay sin bloquearlo."""
        actions = {
            "hotkey": lambda: self.open_hotkey_dialog(None),
            "create_folder": self.create_folder,
            "open_folder": self.open_folder,
            "tutorial": self.show_tutorial,
        }
        fn = actions.get(action)
        if fn:
            QTimer.singleShot(80, fn)

    def _overlay_closed(self):
        self._unregister_esc_hotkeys()
        self.overlay = None
        self._refresh_menu()

    def _on_pinned(self, img: QImage, gpos: QPoint, dpr: float, border_color: str = ACCENT):
        pin = PinnedWindow(img, gpos, dpr, border_color)
        pin.closed.connect(lambda w: self.pins.remove(w) if w in self.pins else None)
        pin.saved.connect(self._on_saved)
        pin.copy_requested.connect(self._start_copy)
        pin.save_requested.connect(self._start_save)
        pin.message.connect(lambda m: self.tray.showMessage(APP_NAME, m))
        pin.ocr_requested.connect(self._start_ocr)
        pin.qr_requested.connect(self._start_qr)
        self.pins.append(pin)
        pin.show()
        force_foreground_window(pin)
        self._record_successful_use()

    def _start_copy(self, img: QImage, notify: bool = True):
        """Codifica PNG lossless y CF_DIB en un hilo en segundo plano para 0 ms de bloqueo UI."""
        def worker():
            clean, png_bytes, dib_bytes = _prepare_clipboard_payloads(img)
            self._clip_ready.emit(clean, png_bytes, dib_bytes, notify)
        threading.Thread(target=worker, daemon=True).start()

    def _on_clip_ready(self, clean: QImage, png_bytes: bytes, dib_bytes: bytes, notify: bool):
        _write_clipboard_payloads(clean, png_bytes, dib_bytes)
        if notify:
            self.tray.showMessage(APP_NAME, "Captura copiada al portapapeles (sin pérdida)")
            self._record_successful_use()

    def _start_save(self, img: QImage, path: str, also_copy: bool = False):
        """Guarda el PNG lossless (y opcionalmente prepara el portapapeles) en segundo plano."""
        def worker():
            if also_copy:
                clean, png_bytes, dib_bytes = _prepare_clipboard_payloads(img)
                self._clip_ready.emit(clean, png_bytes, dib_bytes, False)
                ok = False
                try:
                    with open(path, "wb") as f:
                        f.write(png_bytes)
                    ok = True
                except OSError:
                    ok = False
            else:
                ok = img.save(path, "PNG", 80)
            self._save_done.emit(path, ok, also_copy)
        threading.Thread(target=worker, daemon=True).start()

    def _on_save_done(self, path: str, ok: bool, also_copy: bool):
        if ok:
            self._on_saved(path)
        elif also_copy:
            self.tray.showMessage(APP_NAME, "Copiada al portapapeles (no se pudo guardar)")
        else:
            self.tray.showMessage(APP_NAME, "No se pudo guardar la captura")

    def _start_ocr(self, img: QImage):
        self.tray.showMessage(f"{APP_NAME} — OCR", "Analizando texto…",
                              QSystemTrayIcon.MessageIcon.Information, 1500)
        def worker():
            txt = run_ocr(img)
            self.ocr_done.emit(txt)
        threading.Thread(target=worker, daemon=True).start()

    def _on_ocr_done(self, txt: str):
        if txt:
            QApplication.clipboard().setText(txt)
            if self._ocr_dlg is not None:
                self._ocr_dlg.close()
            dlg = OcrResultDialog(txt)
            dlg.finished.connect(self._on_ocr_dlg_closed)
            self._ocr_dlg = dlg
            dlg.show()
            force_foreground_window(dlg)
            self._record_successful_use()
        else:
            self.tray.showMessage(f"{APP_NAME} — OCR",
                                  "No se detectó texto reconocible en el área seleccionada.")

    def _on_ocr_dlg_closed(self):
        if self._ocr_dlg is not None:
            self._ocr_dlg.deleteLater()
            self._ocr_dlg = None

    def _show_toast(self, text: str, bg_color: str = "#e53935", duration_ms: int = 900):
        if self._toast is not None:
            try:
                self._toast.close()
            except RuntimeError:
                pass
            self._toast = None
        toast = FloatingToast(text, bg_color=bg_color, duration_ms=duration_ms)
        toast.destroyed.connect(lambda: setattr(self, "_toast", None) if self._toast is toast else None)
        self._toast = toast
        toast.show()

    def _start_qr(self, img: QImage):
        def worker():
            txt = decode_qr(img)
            self.qr_done.emit(txt)
        threading.Thread(target=worker, daemon=True).start()

    def _on_qr_done(self, txt: str):
        if txt:
            QApplication.clipboard().setText(txt)
            preview = txt if len(txt) <= 120 else txt[:117] + "…"
            self.tray.showMessage(f"{APP_NAME} — QR copiado", preview)
            self._record_successful_use()
        else:
            self._show_toast("No existe", bg_color="#e53935", duration_ms=900)

    def _on_saved(self, path: str):
        """Muestra notificación clickeable al guardar una captura."""
        self._tray_msg_kind = "saved"
        self._last_path = path
        name = Path(path).name
        self.tray.showMessage(
            f"{APP_NAME} — Guardada",
            f"{name}\nClic para abrir",
            QSystemTrayIcon.MessageIcon.Information,
            4000)
        self._record_successful_use()

    def _record_successful_use(self):
        """Cuenta usos exitosos y muestra el aviso de calificación una única vez."""
        s = cfg()
        if s.value("review_prompt_done", False, type=bool):
            return
        count = int(s.value("use_count", 0, type=int)) + 1
        s.setValue("use_count", count)
        if count >= REVIEW_TRIGGER_COUNT and self._review_dlg is None:
            s.setValue("review_prompt_done", True)
            s.sync()
            QTimer.singleShot(900, self._show_review_prompt)

    def _show_review_prompt(self):
        if self._review_dlg is not None:
            return
        dlg = ReviewDialog()
        dlg.finished.connect(self._on_review_dlg_closed)
        self._review_dlg = dlg
        dlg.show()
        force_foreground_window(dlg)

    def _on_review_dlg_closed(self):
        if self._review_dlg is not None:
            self._review_dlg.deleteLater()
            self._review_dlg = None

    def _open_last_saved(self):
        """Abre la última captura guardada al hacer clic en la notificación."""
        if self._last_path and Path(self._last_path).exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._last_path))

    def open_folder(self):
        d = ensure_save_dir()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    def change_folder(self):
        d = pick_folder(None)
        if d:
            self._refresh_menu()
            self.tray.showMessage(APP_NAME, f"Las capturas se guardarán en:\n{d}")

    def create_folder(self):
        d = create_new_folder(None)
        if d:
            self._refresh_menu()
            self.tray.showMessage(APP_NAME, f"Carpeta creada y activada:\n{d}")


def _is_windows_session_startup() -> bool:
    """Detecta si FizzShot arrancó junto con el inicio de sesión de Windows
    (incluyendo MSIX desktop:StartupTask, donde Windows no siempre pasa --startup)."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        u32 = ctypes.windll.user32
        k32.GetTickCount64.restype = ctypes.c_uint64
        if k32.GetTickCount64() < 120_000:
            return True
        shell_hwnd = u32.GetShellWindow()
        if not shell_hwnd:
            # Si el shell de escritorio aún no existe, estamos en pleno arranque de sesión
            return True
        pid = wintypes.DWORD(0)
        u32.GetWindowThreadProcessId(shell_hwnd, ctypes.byref(pid))
        if pid.value:
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
            if h:
                try:
                    ct = wintypes.FILETIME()
                    et = wintypes.FILETIME()
                    kt = wintypes.FILETIME()
                    ut = wintypes.FILETIME()
                    now = wintypes.FILETIME()
                    if k32.GetProcessTimes(h, ctypes.byref(ct), ctypes.byref(et),
                                           ctypes.byref(kt), ctypes.byref(ut)):
                        k32.GetSystemTimeAsFileTime(ctypes.byref(now))
                        t_ct = (ct.dwHighDateTime << 32) | ct.dwLowDateTime
                        t_now = (now.dwHighDateTime << 32) | now.dwLowDateTime
                        age_sec = (t_now - t_ct) / 10_000_000.0
                        if 0.0 <= age_sec < 120.0:
                            return True
                finally:
                    k32.CloseHandle(h)
    except Exception:
        pass
    return False


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            # Registrar identificador único de aplicación para Windows (Start Menu, barra de tareas y notificaciones)
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("IMicit.ClearShot.App.1")
            user32 = ctypes.windll.user32
            user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
            user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # Per-Monitor V2
        except Exception:
            try:
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-Monitor
            except Exception:
                pass

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    if "--make-icon" in sys.argv:  # usado por instalar.bat para el .exe
        out = sys.argv[sys.argv.index("--make-icon") + 1]
        draw_icon(256).save(out)
        return
    # Evita abrir dos copias a la vez: en Windows usamos un Mutex del kernel en RAM
    # y un Event para que al abrir FizzShot desde el menú Inicio / Aplicaciones
    # se dispare inmediatamente una captura de pantalla.
    _win_mutex = None
    _cap_event = None
    lock = None
    force_tutorial = "--tutorial" in sys.argv
    is_dev = "--dev" in sys.argv
    is_startup = ("--startup" in sys.argv) or (not force_tutorial and _is_windows_session_startup())
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        k32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
        k32.CreateEventW.restype = wintypes.HANDLE
        k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        k32.CreateMutexW.restype = wintypes.HANDLE
        k32.SetEvent.argtypes = [wintypes.HANDLE]
        k32.SetEvent.restype = wintypes.BOOL
        k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k32.WaitForSingleObject.restype = wintypes.DWORD
        try:
            old_lock = Path(QDir.temp().filePath("clearshot.lock"))
            if old_lock.exists():
                old_lock.unlink()
        except OSError:
            pass
        suffix = "_Dev" if is_dev else ""
        _cap_event = k32.CreateEventW(None, False, False, f"Local\\ClearShot_Capture_Event{suffix}")
        _win_mutex = k32.CreateMutexW(
            None, False, f"Local\\ClearShot_SingleInstance_Mutex{suffix}")
        if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS: ya está corriendo en la bandeja
            if not is_startup and _cap_event:
                k32.SetEvent(_cap_event)       # avisar a la instancia activa que abra captura
            sys.exit(0)
    else:
        lock_name = "clearshot_dev.lock" if is_dev else "clearshot.lock"
        lock = QLockFile(QDir.temp().filePath(lock_name))
        lock.setStaleLockTime(0)
        if not lock.tryLock(100):
            sys.exit(0)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(make_icon())
    app.aboutToQuit.connect(lambda: cfg().sync())
    clearshot = App(is_startup=is_startup)  # noqa: F841 (mantener referencia)
    if sys.platform == "win32" and _cap_event:
        def _watch_capture_event():
            while ctypes.windll.kernel32.WaitForSingleObject(_cap_event, 0xFFFFFFFF) == 0:
                clearshot.hotkey.emit()
        threading.Thread(target=_watch_capture_event, daemon=True).start()
    if force_tutorial or clearshot.needs_tutorial():
        # Primera vez (incluso al instalar desde Microsoft Store con --startup):
        # mostrar el asistente inicial con configuración de carpeta, tecla y conflictos.
        delay = 2000 if (is_startup and not force_tutorial) else 150
        QTimer.singleShot(delay, clearshot.show_tutorial)
    elif not is_startup:
        # Siguientes veces al abrir FizzShot desde Aplicaciones / Menú Inicio:
        # abrir captura de inmediato además de dejarlo en la bandeja.
        QTimer.singleShot(150, clearshot.capture)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
