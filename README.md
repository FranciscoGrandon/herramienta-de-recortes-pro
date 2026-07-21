# Herramienta de Recortes Pro

Aplicación profesional residente en segundo plano para captura, edición, anotación y exportación de recortes de pantalla, optimizada para entornos multimonitor y configuraciones con escalado de alta densidad DPI en Windows.

---

## 🎨 Características Principales

* **Diseño Unificado Moderno (Light Mode)**: Interfaz integrada de alto impacto visual con barra superior estructurada en 3 filas y área de trabajo en gris claro (`#e0e0e0`).
* **Captura Multimonitor Avanzada**: Detección dinámica de pantalla virtual completa (`ImageGrab.grab(all_screens=True)`) con previsualización atenuada (*dimming*) y barra HUD flotante con tres modos de captura:
  * ⏹️ **Región**: Selección libre mediante recuadro interactivo.
  * 🗔 **Ventana**: Detección inteligente de ventanas bajo el cursor mediante Windows API.
  * 🖥️ **Pantalla**: Captura instantánea de todo el escritorio virtual.
* **Motor de Renderizado Vectorial Digital 1:1**: Las acciones de exportación (Copiar al portapapeles y Guardar) así como la herramienta de re-recorte generan la imagen digitalmente en memoria mediante PIL (`ImageDraw` e `ImageFont`). Garantiza **precisión de píxel exacta**, inmune al escalado DPI de Windows y limpia de ventanas superpuestas.
* **Puntero de Dibujo Rojo Interactivo**: Al usar el pincel, un puntero circular rojo previsualiza la posición y el grosor del trazo en tiempo real sobre el lienzo.
* **Set Completo de Herramientas**:
  * 🖐️ **Mover**: Reposicionamiento drag-and-drop de cualquier forma o texto sobre el canvas.
  * ✏️ **Dibujar**: Pincel suave de trazo continuo.
  * 🖍️ **Resaltador**: Pincel translúcido RGBA que no oculta el texto inferior.
  * ⬜ **Rectángulo** y ⭕ **Círculo**: Dibujo vectorial de formas geométricas.
  * 📝 **Texto**: Inserción de texto tipográfico profesional (`Segoe UI Bold`).
  * ✂️ **Re-recortar**: Recorte sobre la propia imagen anotada manteniendo el lienzo centrado.
* **Historial Completo de Edición**: Pila ilimitada de **Deshacer (`Ctrl+Z`)** y **Rehacer (`Ctrl+Y`)** para trazos, formas, textos y desplazamientos de objetos.

---

## 💻 Requisitos e Instalación

* **Sistema Operativo**: Windows 10 / 11.
* **Python**: versión 3.8 o superior.

Instala las dependencias requeridas ejecutando:

```bash
pip install -r requirements.txt
```

---

## 🚀 Uso

Ejecuta el script principal para iniciar la aplicación:

```bash
python recortes_pro.py
```

Al iniciar, la ventana principal se presentará directamente con su panel instructivo de bienvenida. Puedes minimizar la aplicación o presionar `Esc` para mantenerla residente en segundo plano.

---

## ⌨️ Atajos de Teclado Globales y Locales

* **`Ctrl + Shift + S`**: Dispara una nueva captura de pantalla en cualquier momento de forma global.
* **`Esc`**: Oculta la ventana y la envía al área de trabajo sin cerrar el proceso.
* **`Ctrl + Z`**: Deshace la última acción o movimiento realizado sobre el lienzo.
* **`Ctrl + Y`**: Rehace la última acción revertida.
