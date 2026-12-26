# Guía ASO y Publicación en Microsoft Store — FizzShot (v1.4.2)

Esta guía contiene todo el material **optimizado para ASO (App Store Optimization)** listo para copiar y pegar en **[Microsoft Partner Center](https://partner.microsoft.com/dashboard)** y multiplicar las impresiones y descargas de **FizzShot**.

> **Claves de crecimiento aplicadas en esta actualización:**
> 1. **Ficha en Inglés (`en-US`) + Español (`es`):** Agregar el idioma *English (United States)* en Partner Center abre el mercado global (EE. UU., Reino Unido, Canadá, India, etc.) y permite usar **7 palabras clave independientes por idioma**.
> 2. **Cero marcas de terceros en keywords:** Se eliminó cualquier nombre comercial de competidores (como *Lightshot*) para evitar rechazos por la política 10.1.2 de Microsoft Store.
> 3. **Reglas estrictas de Partner Center cumplidas:** Cada idioma usa exactamente **7 Search Terms** de ≤ 40 caracteres y **≤ 21 palabras totales** en conjunto, más un gancho de *Short Description* de **≤ 270 caracteres** (el fragmento visible antes de hacer clic en "Ver más").
> 4. **4 capturas promocionales Full HD (`1920×1080`) localizadas por idioma** con la marca actualizada **FizzShot** (incluyendo captura dedicada para **OCR IA Offline**).

---

## 1. Configuración General en Partner Center

### Product name (Nombre SEO recomendado)
- En Partner Center → **Product management → Product names**, reserva el nombre **`FizzShot - Screenshot & OCR`** (y mantén también reservado **`FizzShot`** para que coincida con el `DisplayName` de `AppxManifest.xml`).
- En cada *Store listing*, selecciona **`FizzShot - Screenshot & OCR`** como nombre visible en la tienda: el título es el campo con mayor peso en el buscador de Microsoft Store.

### Pricing and availability (Precio y disponibilidad — Sin inicio de sesión obligatorio)
- **Markets:** Todos los mercados (*All markets*).
- **Base price en Microsoft Store:** **`Free ($0.00)`**
  - **¿Por qué `Free` en la ficha de la Store?** Porque en la Microsoft Store, cualquier app de pago (incluso con prueba gratis nativa) **obliga al usuario a iniciar sesión con cuenta Microsoft antes de descargar**, lo que hace caer las descargas. Publicándola como **Gratis**, los usuarios de Windows pueden descargarla sin fricción de cuenta.
- **Monetización dentro de la app (Política 10.8 de Microsoft Store — 0% comisión):**
  - La política 10.8 de Microsoft Store **permite explícitamente** que apps de escritorio PC (Win32/MSIX que no sean juegos) usen **comercio de terceros como PayPal** para cobrar dentro de la app.
  - Modelo recomendado: **7 días de uso libre sin cuenta → desbloqueo único de `$0.99 USD` directo a tu PayPal**.
  - En Partner Center → **Properties**, marca la casilla de declaración de que la app incluye compras / comercio externo dentro de la aplicación (*In-app purchases / third-party commerce*).

### Properties (Propiedades)
- **Category:** `Utilities & tools` *(Utilidades y herramientas)*
- **Privacy policy URL:**
  ```text
  https://github.com/IMicit/ClearShot/blob/main/PRIVACY.md
  ```
- **System requirements:** Windows 10 versión 1809 (build 17763) o superior, x64.

### Store Product ID (para el aviso único de reseña en la app)
- En Partner Center → **Product management → Product identity**, copia el valor **Store ID** (12 caracteres, ej. `9NXXXXXXXXXX`) y pégalo en `STORE_PRODUCT_ID` dentro de `clearshot.py` antes de compilar el `.msix`.
- Tras **15 capturas exitosas**, FizzShot mostrará **una sola vez** un aviso discreto (`Sí, calificar` / `No, gracias` / `No volver a mostrar`) que abre directamente la ventana de reseñas de la Microsoft Store.

---

## 2. Store Listing — English (`en-US`) *(Prioritario para tráfico global)*

En Partner Center → **Store listings → Manage languages**, agrega **English (United States)** y completa estos campos exactos:

### Short description *(215 caracteres — 100% visible sin cortar)*
```text
Fast, lightweight, 100% lossless PNG screenshot & snipping tool for Windows 11/10. Annotate, blur sensitive data, extract text with offline AI OCR, pin captures on top, and beautify screenshots in 1 click.
```

### Description *(Optimizada para SEO de Microsoft Store y conversión)*
```text
Take crisp, 100% lossless screenshots of any webpage, WhatsApp chat, Instagram post, YouTube video, or PDF — then annotate, blur private info, extract text offline, or pin it on top in seconds.

FizzShot is a fast, lightweight screenshot and snipping tool for Windows 11 and Windows 10 built for everyday productivity and razor-sharp 4K / HiDPI displays, with 0% idle CPU usage and zero cloud uploads.

EVERYDAY SUPERPOWERS YOU'LL USE DAILY:

• Capture, Annotate & Hide Private Info Before Sharing
Grab any part of a webpage or document, add arrows, highlights, or numbered steps (1, 2, 3…), and permanently pixelate emails, cards, or phone numbers (Key M) before pasting straight into WhatsApp, Slack, Teams, or email.

• Copy Text From YouTube, Instagram & Locked PDFs — Offline AI OCR (Key O)
Can't select text in a video, image, receipt, or social post? Drag over it and press O. FizzShot's built-in offline AI OCR (RapidOCR + Windows OCR fallback) extracts clean, editable text in under a second — 100% private on your PC.

• Pin WhatsApp Messages, Bank Details & Notes Always on Top (Key F)
Stop switching windows with Alt+Tab. Pin any snip floating over your browser, Excel, or design app. Drag freely, zoom with the scroll wheel, adjust opacity with Ctrl + Scroll, and close in one click.

• 1-Click Beautifier for Instagram, WhatsApp, Docs & Presentations (Key B)
Turn raw screenshots into studio-grade visuals with 5 modern gradient backgrounds, rounded corners, and soft layered shadows — ready to paste crystal-clear anywhere.

• 100% Lossless PNG & 8x HEX Color Picker
Captures at native 1:1 physical resolution (Per-Monitor V2) without JPEG blur — even when copying directly to the clipboard (Enter / Ctrl+C). Includes an 8x magnifier with live pixel coordinates and HEX color codes.

• Fast, Clean & 100% Private
- 0% idle CPU usage via native Windows global hotkeys (replace Print Screen or set your own key).
- 1-click auto-save to Pictures\FizzShot (Ctrl+S) or Save & Copy together (Ctrl+Shift+C).
- No ads, no accounts, no telemetry, and works completely offline.
```

### Product features *(10 bullets — agrega uno por línea, máx. 200 caracteres cada uno)*
- `100% lossless PNG screenshots & clipboard copy at native 4K / HiDPI resolution (Per-Monitor V2)`
- `Offline AI OCR (Key O): extract and edit text from any image or screen region with zero cloud uploads`
- `Pin to Screen (Key F): keep floating screenshots always on top with scroll zoom and Ctrl+scroll opacity`
- `1-Click Beautifier (Key B): 5 studio gradient backgrounds, rounded corners, and soft layered shadows`
- `Fast annotations: arrows, shapes, highlighter, text, auto step numbers (1, 2, 3...), and freehand pen`
- `True pixelation / mosaic redaction (Key M) to permanently hide passwords and private information`
- `8x precision magnifier with live pixel coordinates and instant HEX color picker`
- `0% idle CPU usage with native Windows global hotkeys — replace Print Screen or set a custom shortcut`
- `1-click auto-save to Pictures\FizzShot, Save & Copy (Ctrl+Shift+C), and clickable Windows notifications`
- `100% private and local: no ads, no accounts, no tracking, works completely offline`

### Search terms *(7 términos — 21 palabras totales, cada uno ≤ 40 caracteres)*
1. `screenshot snipping tool`
2. `screen capture`
3. `ocr text extractor`
4. `image to text`
5. `pin to screen`
6. `screenshot editor annotate`
7. `print screen color picker`

### What's new in this version (`v1.4.2`)
```text
• Lossless PNG clipboard copy for crystal-clear pasting in any app.
• Full Per-Monitor V2 HiDPI support for ultra-sharp 4K and multi-scaling displays.
• Built-in Offline AI OCR (RapidOCR) with an interactive text editor window and Windows OCR fallback.
• Customizable global hotkey settings right from the toolbar, guided onboarding tutorial, and automatic Pictures\FizzShot save folder.
```

### Screenshots (`en-US` — 1920×1080)
Sube los 4 archivos de **`store\screenshots\en-us\`** en este orden:
1. `01_capture_and_annotate.png`
2. `02_offline_ai_ocr.png`
3. `03_pin_to_screen.png`
4. `04_qr_reader_and_lightweight.png`

### Store trailer (`en-US` — 1920×1080, 18s MP4)
Sube **`store\trailer\FizzShot_Trailer_EN.mp4`** en la sección **Trailers** (como miniatura puedes usar `01_capture_and_annotate.png`).

### Store logo (`300×300`)
Sube **`store\assets\StoreListing_300x300.png`**.

---

## 3. Store Listing — Español (`es` / `es-CL` / `es-ES`)

### Short description *(218 caracteres — 100% visible sin cortar)*
```text
Capturador de pantalla rápido y 100% sin pérdida (PNG) para Windows 11/10. Anota, pixela datos privados, extrae texto con OCR IA offline, fija capturas flotantes en pantalla y embellece recortes en 1 clic.
```

### Description *(Optimizada para SEO en Español y conversión)*
```text
Captura cualquier página web, chat de WhatsApp, post de Instagram, video de YouTube o PDF en calidad 100% sin pérdida — anota, pixela datos privados, extrae texto sin internet o fija el recorte encima de tus ventanas en segundos.

FizzShot es un capturador de pantalla rápido y liviano para Windows 11 y Windows 10, diseñado para el uso diario y pantallas 4K / HiDPI con 0% de consumo de CPU en reposo y privacidad total.

FUNCIONES QUE USARÁS TODOS LOS DÍAS:

• Captura, Anota y Oculta Datos Privados Antes de Enviar
Recorta cualquier parte de una página o documento, agrega flechas, resaltador o pasos numerados (1, 2, 3...) y pixela de forma segura correos, tarjetas o teléfonos (Tecla M) antes de pegar directo en WhatsApp, Slack, Teams o correo.

• Copia Texto de YouTube, Instagram y PDFs — OCR IA Offline (Tecla O)
¿No puedes seleccionar el texto de un video, imagen, boleta o publicación? Selecciónalo y pulsa O. El motor OCR IA local de FizzShot (RapidOCR + respaldo Windows OCR) extrae texto limpio y editable en menos de 1 segundo, 100% offline.

• Fija Mensajes de WhatsApp, Datos Bancarios o Notas Encima (Tecla F)
Olvídate de cambiar de ventana con Alt+Tab. Deja cualquier captura flotando siempre visible sobre tu navegador, Excel o editor. Arrástrala, haz zoom con la rueda, ajusta su opacidad con Ctrl + Rueda y ciérrala en un clic.

• Modo Fondo Bonito en 1 Clic para Instagram, WhatsApp y Docs (Tecla B)
Convierte capturas comunes en imágenes con acabado de estudio usando 5 degradados profesionales, esquinas redondeadas y sombra suave multicapa listas para compartir sin borrosidad.

• Calidad 100% PNG Sin Pérdida y Lupa 8x con Color HEX
Captura a la resolución física real 1:1 (Per-Monitor V2) sin compresión borrosa, incluso al copiar al portapapeles (Enter / Ctrl+C). Incluye lupa 8x con coordenadas exactas y código de color HEX.

• Rápido, Limpio y 100% Privado
- 0% consumo de CPU en reposo con atajo global personalizable (Impr Pant o tu propia tecla).
- Guardado automático en 1 clic en Imágenes\FizzShot (Ctrl+S) o Guardar y Copiar (Ctrl+Shift+C).
- Sin anuncios, sin cuentas, sin telemetría y funciona completamente sin internet.
```

### Product features *(10 bullets — agrega uno por línea)*
- `Capturas 100% sin pérdida (Lossless PNG) y copia al portapapeles en nitidez real 4K / HiDPI`
- `Extractor de texto OCR con IA 100% offline (Tecla O) con ventana de edición instantánea`
- `Fijar capturas flotantes siempre visibles (Tecla F) con zoom por rueda y control de opacidad`
- `Modo Fondo Bonito (Tecla B): 5 degradados profesionales, esquinas redondeadas y sombra suave`
- `Anotaciones rápidas: flechas, formas, resaltador, texto, lápiz y números de paso (1, 2, 3...)`
- `Pixelado seguro destructivo (Tecla M) para ocultar datos sensibles antes de compartir`
- `Lupa 8x de precisión con coordenadas exactas y código de color HEX en vivo`
- `0% consumo de CPU en reposo y atajo global personalizable (Impr Pant o tecla propia)`
- `Guardado automático en Imágenes\FizzShot, Guardar y Copiar (Ctrl+Shift+C) y tutorial inicial`
- `100% privado y local: sin anuncios, sin nube, sin telemetría y sin conexión a internet`

### Search terms *(7 términos — 20 palabras totales, cada uno ≤ 40 caracteres)*
1. `captura de pantalla`
2. `capturador recortes`
3. `extraer texto imagen`
4. `ocr sin internet`
5. `fijar en pantalla`
6. `editor capturas anotaciones`
7. `pixelar color hex`

### What's new in this version (`v1.4.2`)
```text
• Copia al portapapeles en formato PNG 100% sin pérdida de calidad.
• Soporte completo Per-Monitor V2 HiDPI para pantallas 4K y escalado mixto.
• Nuevo motor OCR IA offline (RapidOCR) con editor de texto integrado y respaldo Windows OCR.
• Botón de Ajustes en la barra, tecla global personalizable, tutorial inicial y carpeta automática Imágenes\FizzShot.
```

### Screenshots (`es` — 1920×1080)
Sube los 4 archivos de **`store\screenshots\`** en este orden:
1. `01_captura_y_anotaciones.png`
2. `02_ocr_ia_offline.png`
3. `03_pin_en_pantalla.png`
4. `04_lector_qr_y_rendimiento.png`

### Store trailer (`es` — 1920×1080, 18s MP4)
Sube **`store\trailer\FizzShot_Trailer_ES.mp4`** en la sección **Trailers** (como miniatura puedes usar `01_captura_y_anotaciones.png`).

---

## 4. Notes for certification (Notas para el revisor de Microsoft)

Copia esto en *Notes for certification* para acelerar la aprobación:
```text
FizzShot runs in the Windows system tray (notification area next to the clock) and shows a brief onboarding tutorial on first launch.
To test the app:
1. Click the FizzShot icon in the system tray, launch FizzShot from the Start menu, or press PrintScreen / Ctrl+Alt+S.
2. Drag to select any region of the screen.
3. Use the floating toolbar to annotate (arrows, step numbers, pixelate), toggle Beautifier background (B), extract text via offline AI OCR (O), pin the capture always-on-top (F), copy lossless PNG to clipboard (Enter / Ctrl+C), or save to Pictures\FizzShot (Ctrl+S).
```

---

## 5. Palancas adicionales para aumentar descargas después de publicar

1. **Regenerar capturas o paquete `.msix`:**
   - Regenerar iconos y capturas (Español + Inglés): `python store\preparar_store.py`
   - Generar paquete `.msix`: doble clic en `empaquetar_store.bat`
2. **Insignia oficial de Microsoft Store en tu GitHub (`README.md`):** Agregar el botón *"Get it from Microsoft"* en el README genera tráfico externo de alta intención que mejora el ranking en la Store.
3. **Pedir reseñas en el momento justo:** Las valoraciones de 5 estrellas son uno de los factores más fuertes del algoritmo de búsqueda de Microsoft Store (puedes añadir en una futura versión un aviso discreto y no invasivo tras 15–20 capturas exitosas).
4. **Actualizar `What's New` en cada release:** Microsoft Store premia las apps activamente mantenidas; cada actualización con notas claras re-indexa tu ficha y mejora la visibilidad.
