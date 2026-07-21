# Contexto de Implementación para Agente Antigravity

Este documento define los parámetros arquitectónicos y operativos para el mantenimiento y escalamiento de la Herramienta de Recortes Pro.

## Arquitectura Base

La aplicación está construida sobre `tkinter` y utiliza un patrón de ejecución en segundo plano (`withdraw`/`deiconify`). El hilo principal se mantiene libre de bloqueos prolongados para asegurar la capacidad de respuesta del listener global de teclado (`keyboard`).

## Directrices de Modificación

* **Gestión de Ventanas**: Evita el uso de `destroy()` en las ventanas principales (`root`, `selection_win`, `selection_bar`). Utiliza `withdraw()` para ocultarlas y conservar el estado de la aplicación en memoria.
* **Compatibilidad DPI**: Toda la aplicación respeta la inicialización de `ctypes.windll.shcore.SetProcessDpiAwareness(2)`. Las coordenadas de ventana se calculan dinámicamente usando `winfo_rootx()`, `winfo_rooty()`, `winfo_width()` y `winfo_height()`.
* **Renderizado Vectorial Digital**: Las operaciones de exportación (`guardar_imagen`, `copiar_portapapeles`) y re-recorte utilizan el método `obtener_imagen_renderizada()`. Este procesa digitalmente cada objeto del canvas mediante PIL (`ImageDraw` e `ImageFont`) directamente sobre la imagen base, evitando capturas de pantalla físicas y garantizando precisión 1:1 independiente de la densidad de pantalla.
* **Manejo del Portapapeles**: Las inyecciones de imágenes en el portapapeles de Windows se ejecutan mediante el subprocess de PowerShell establecido en el código (`Clipboard::SetImage`). No introduzcas dependencias externas como `pywin32` para esta tarea.
* **Herramientas e Historial**:
  * Todos los IDs de objetos creados en el canvas deben agregarse a `self.objetos_dibujo` e `self.historial_undo`.
  * Los trazos de resaltador translúcido se registran adicionalmente en `self.resaltadores_set` para que el renderizador digital aplique la capa overlay RGBA transparente.
  * La herramienta `mover` gestiona acciones de la forma `('move', obj_id, coords_orig, coords_final)` en las pilas de `historial_undo` y `historial_redo`.
