import tkinter as tk
from tkinter import ttk, colorchooser, filedialog
import pyautogui
from PIL import Image, ImageTk, ImageGrab
import keyboard
import threading
import os
from pathlib import Path
import io
import subprocess
import ctypes
from ctypes import wintypes
import logging
from dataclasses import dataclass
from typing import List, Tuple, Dict, Any, Optional, Set
from tema_estilo import aplicar_tema_moderno

# Ocultar la consola de comandos en Windows por defecto en producción
try:
    hwnd = ctypes.windll.kernel32.GetConsoleWindow()
    if hwnd:
        ctypes.windll.user32.ShowWindow(hwnd, 0)
except Exception:
    pass

# Configuración de logging profesional
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("HerramientaRecortes")

# Asignar AppUserModelID para icono nativo en la barra de tareas de Windows
try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("HerramientaRecortesPro.1.0")
except Exception:
    pass

# Habilitar DPI Awareness en Windows para evitar desalineaciones por escalado de pantalla
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception as e:
    logger.warning(f"No se pudo habilitar DPI Awareness: {e}")

# Estructura para posición del cursor en Windows API
class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

@dataclass
class ConfiguracionDibujo:
    color_actual: str = '#FF0000'
    color_resaltado: str = '#FFFF00'
    grosor_actual: int = 3
    herramienta_actual: str = 'ninguna'

class HerramientaRecortes:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Herramienta de Recortes Pro")
        self.root.configure(bg='#f3f4f6')
        self.root.resizable(True, True)
        
        # Cargar icono de la aplicación
        ico_path = Path(__file__).parent / "app_icon.ico"
        if ico_path.exists():
            try:
                self.root.iconbitmap(str(ico_path))
            except Exception:
                pass
                
        # Aplicar el tema moderno mediante tema_estilo.py
        self.style = aplicar_tema_moderno(self.root)
        
        # Detectar la pantalla virtual para soporte multi-monitor
        self.vs_x = 0
        self.vs_y = 0
        self.vs_w = 800
        self.vs_h = 600
        self.obtener_coordenadas_pantalla_virtual()
        
        # Centrar la ventana del editor unificado al inicio
        win_w, win_h = 950, 700
        x_pos = self.vs_x + (self.vs_w - win_w) // 2
        y_pos = self.vs_y + (self.vs_h - win_h) // 2
        self.root.geometry(f"{win_w}x{win_h}+{x_pos}+{y_pos}")
        self.root.minsize(950, 600)
        
        # Variables de estado de imágenes
        self.imagen_original: Optional[Image.Image] = None
        self.imagen_capturada: Optional[ImageTk.PhotoImage] = None
        self.imagen_dimmed: Optional[ImageTk.PhotoImage] = None
        self.imagen_recortada: Optional[Image.Image] = None
        self.imagen_recortada_tk: Optional[ImageTk.PhotoImage] = None
        
        self.fase: str = 'edicion'  # 'seleccion' o 'edicion'
        self.modo_seleccion: str = 'rectangulo'
        
        # Configuración de dibujo (Dataclass)
        self.config_dibujo = ConfiguracionDibujo()
        self.botones_herramientas: Dict[str, ttk.Button] = {}
        self.botones_selector: Dict[str, ttk.Button] = {}
        
        # Historial de Deshacer/Rehacer (Undo/Redo)
        self.historial_undo: List[List[int]] = []
        self.historial_redo: List[List[int]] = []
        self.accion_actual: List[int] = []
        self.objetos_dibujo: List[int] = []
        self.resaltadores_set: Set[int] = set()
        
        # Variables de control
        self.start_x: Optional[int] = None
        self.start_y: Optional[int] = None
        self.sel_start_x: Optional[int] = None
        self.sel_start_y: Optional[int] = None
        self.crop_start_x: Optional[int] = None
        self.crop_start_y: Optional[int] = None
        self.crop_drag: bool = False
        self.seleccionando: bool = False
        self.dibujando: bool = False
        self.ultimo_punto: Optional[Tuple[int, int]] = None
        self.forma_inicio: Optional[int] = None
        self.texto_ventana: Optional[tk.Toplevel] = None
        self.texto_entry: Optional[tk.Entry] = None
        self.prev_win_box: Optional[Tuple[int, int, int, int]] = None
        
        # Variables específicas para mover elementos
        self.objeto_mover: Optional[int] = None
        self.mover_coords_original: Optional[List[float]] = None
        self.mover_start_x: Optional[int] = None
        self.mover_start_y: Optional[int] = None
        
        # ----------------------------------------------------
        # CREACIÓN DE COMPONENTES DEL EDITOR UNIFICADO
        # ----------------------------------------------------
        self.crear_barra_herramientas_unificada()
        
        # Contenedor del área de trabajo (Gris poco más oscuro que herramientas #e0e0e0)
        self.workspace_frame = tk.Frame(self.root, bg='#e0e0e0')
        self.workspace_frame.pack(fill=tk.BOTH, expand=True)
        
        # Canvas de dibujo/visualización
        self.canvas = tk.Canvas(self.workspace_frame, bg='#ffffff', highlightthickness=1, highlightbackground='#cccccc')
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        # Bindings locales del editor
        self.canvas.bind("<ButtonPress-1>", self.on_drawing_down)
        self.canvas.bind("<B1-Motion>", self.on_drawing_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_drawing_up)
        self.canvas.bind("<Motion>", self.actualizar_puntero_rojo)
        self.canvas.bind("<Leave>", lambda e: self.canvas.delete("pointer"))
        self.root.bind("<Escape>", self.minimizar_editor)
        self.canvas.bind("<Escape>", self.minimizar_editor)
        
        # ----------------------------------------------------
        # CREACIÓN DE COMPONENTES DE SELECCIÓN (PANTALLA COMPLETA)
        # ----------------------------------------------------
        self.selection_win = tk.Toplevel(self.root)
        self.selection_win.overrideredirect(True)
        self.selection_win.attributes('-topmost', True)
        self.selection_win.withdraw()
        
        self.selection_canvas = tk.Canvas(self.selection_win, bg='black', highlightthickness=0, cursor="crosshair")
        self.selection_canvas.pack(fill=tk.BOTH, expand=True)
        
        self.selection_canvas.bind("<ButtonPress-1>", self.on_selection_down)
        self.selection_canvas.bind("<B1-Motion>", self.on_selection_drag)
        self.selection_canvas.bind("<ButtonRelease-1>", self.on_selection_up)
        self.selection_canvas.bind("<Motion>", self.on_selection_motion)
        self.selection_win.bind("<Escape>", self.cancelar_captura)
        
        # HUD de Selección Flotante (Horizontal)
        self.selection_bar = tk.Toplevel(self.selection_win)
        self.selection_bar.overrideredirect(True)
        self.selection_bar.attributes('-topmost', True)
        self.selection_bar.withdraw()
        self.crear_barra_seleccion_hud()
        
        # Configurar atajos globales de teclado
        self.configurar_atajos()
        
        # Mostrar panel de guía inicial en el lienzo
        self.mostrar_guia_inicial()
        
    def obtener_coordenadas_pantalla_virtual(self) -> None:
        try:
            user32 = ctypes.windll.user32
            x = user32.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
            y = user32.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
            w = user32.GetSystemMetrics(78)  # SM_CXVIRTUALSCREEN
            h = user32.GetSystemMetrics(79)  # SM_CYVIRTUALSCREEN
            
            if w == 0 or h == 0:
                self.vs_x = 0
                self.vs_y = 0
                self.vs_w = user32.GetSystemMetrics(0)  # SM_CXSCREEN
                self.vs_h = user32.GetSystemMetrics(1)  # SM_CYSCREEN
            else:
                self.vs_x = x
                self.vs_y = y
                self.vs_w = w
                self.vs_h = h
            logger.info(f"Pantalla virtual: {self.vs_w}x{self.vs_h} en ({self.vs_x}, {self.vs_y})")
        except Exception as e:
            logger.error(f"Error detectando coordenadas virtuales: {e}")
            self.vs_x = 0
            self.vs_y = 0
            try:
                self.vs_w, self.vs_h = pyautogui.size()
            except Exception:
                self.vs_w = 1920
                self.vs_h = 1080

    def crear_barra_herramientas_unificada(self) -> None:
        """Crea la barra superior integrada directamente en el diseño principal en 3 filas y alineada a la derecha."""
        self.top_bar = tk.Frame(self.root, bg=self.root.cget('bg'), padx=10, pady=4)
        self.top_bar.pack(fill=tk.X, side=tk.TOP)
        
        # --- FILA 1: CAPTURA Y HERRAMIENTAS ---
        row1 = tk.Frame(self.top_bar, bg=self.root.cget('bg'))
        row1.pack(fill=tk.X, pady=2)
        
        cap_frame = tk.Frame(row1, bg=self.root.cget('bg'))
        cap_frame.pack(side=tk.LEFT, padx=5)
        btn_nuevo = ttk.Button(cap_frame, text="✂️ Nuevo Recorte", command=self.capturar_pantalla, style="Accent.TButton")
        btn_nuevo.pack(side=tk.LEFT, padx=2)
        
        tools_frame = tk.Frame(row1, bg=self.root.cget('bg'))
        tools_frame.pack(side=tk.RIGHT, padx=5)
        
        herramientas = [
            ('mover', "🖐️ Mover"),
            ('dibujo', "✏️ Dibujar"),
            ('resaltado', "🖍️ Resaltador"),
            ('rectangulo', "⬜ Rectángulo"),
            ('circulo', "⭕ Círculo"),
            ('texto', "📝 Texto"),
            ('recortar', "✂️ Re-recortar")
        ]
        for nombre, texto in herramientas:
            btn = ttk.Button(tools_frame, text=texto, command=lambda n=nombre: self.set_herramienta(n), style='Editor.TButton')
            btn.pack(side=tk.LEFT, padx=2)
            self.botones_herramientas[nombre] = btn
            
        # --- FILA 2: PROPIEDADES ---
        row2 = tk.Frame(self.top_bar, bg=self.root.cget('bg'))
        row2.pack(fill=tk.X, pady=4)
        
        prop_frame = tk.Frame(row2, bg=self.root.cget('bg'))
        prop_frame.pack(side=tk.RIGHT, padx=5)
        
        ttk.Button(prop_frame, text="🎨 Color", command=self.cambiar_color, style='Secondary.TButton').pack(side=tk.LEFT, padx=2)
        ttk.Button(prop_frame, text="🟡 Resaltado", command=self.cambiar_color_resaltado, style='Secondary.TButton').pack(side=tk.LEFT, padx=2)
        
        tk.Label(prop_frame, text="Grosor:", bg=self.root.cget('bg'), fg='#1f2937').pack(side=tk.LEFT, padx=(10, 2))
        self.grosor_scale = ttk.Scale(prop_frame, from_=1, to=20, orient=tk.HORIZONTAL, command=self.cambiar_grosor, length=120)
        self.grosor_scale.set(self.config_dibujo.grosor_actual)
        self.grosor_scale.pack(side=tk.LEFT, padx=2)
        
        # --- FILA 3: HISTORIAL Y EXPORTACIÓN ---
        row3 = tk.Frame(self.top_bar, bg=self.root.cget('bg'))
        row3.pack(fill=tk.X, pady=2)
        
        export_frame = tk.Frame(row3, bg=self.root.cget('bg'))
        export_frame.pack(side=tk.RIGHT, padx=5)
        
        ttk.Button(export_frame, text="📋 Copiar", command=self.copiar_portapapeles, style='Accent.TButton').pack(side=tk.LEFT, padx=2)
        ttk.Button(export_frame, text="💾 Guardar", command=self.guardar_imagen, style='Accent.TButton').pack(side=tk.LEFT, padx=2)
        
        history_frame = tk.Frame(row3, bg=self.root.cget('bg'))
        history_frame.pack(side=tk.RIGHT, padx=15)
        
        ttk.Button(history_frame, text="↩️ Deshacer", command=self.deshacer, style='Secondary.TButton').pack(side=tk.LEFT, padx=2)
        ttk.Button(history_frame, text="↪️ Rehacer", command=self.rehacer, style='Secondary.TButton').pack(side=tk.LEFT, padx=2)
        ttk.Button(history_frame, text="🔄 Limpiar", command=self.reiniciar_dibujo, style='Secondary.TButton').pack(side=tk.LEFT, padx=2)

    def crear_barra_seleccion_hud(self) -> None:
        """Crea el HUD de selección flotante que aparece arriba durante la captura."""
        frame_selector = tk.Frame(self.selection_bar, bg='#2b2b2b', highlightbackground='#444444', highlightthickness=1)
        frame_selector.pack(fill=tk.BOTH, expand=True)
        
        selector_btns = [
            ('rectangulo', "⏹️ Región", lambda: self.set_modo_seleccion('rectangulo')),
            ('ventana', "🗔 Ventana", lambda: self.set_modo_seleccion('ventana')),
            ('pantalla', "🖥️ Pantalla", lambda: self.confirmar_recorte_pantalla()),
            ('cancelar', "❌ Cancelar", lambda: self.cancelar_captura())
        ]
        
        for nombre, texto, comando in selector_btns:
            style_name = "Secondary.TButton" if nombre == 'cancelar' else "Selector.TButton"
            btn = ttk.Button(frame_selector, text=texto, command=comando, style=style_name)
            btn.pack(side=tk.LEFT, padx=6, pady=10, expand=True, fill=tk.X)
            if nombre != 'cancelar':
                self.botones_selector[nombre] = btn

    def mostrar_guia_inicial(self) -> None:
        """Muestra un panel instructivo en el lienzo cuando no hay capturas cargadas."""
        self.canvas.delete("all")
        self.canvas.config(bg='#ffffff', highlightthickness=1, highlightbackground='#cccccc')
        self.canvas.place(relx=0.5, rely=0.5, anchor=tk.CENTER, width=800, height=450)
        
        # Dibujar un recuadro estético punteado
        self.canvas.create_rectangle(20, 20, 780, 430, outline='#d1d5db', width=2, dash=(5, 5))
        
        # Logotipo y título
        self.canvas.create_text(
            400, 160,
            text="✂️ Herramienta de Recortes Pro",
            fill='#1f2937', font=('Segoe UI', 22, 'bold'), anchor=tk.CENTER
        )
        
        # Subtítulo descriptivo
        self.canvas.create_text(
            400, 220,
            text="Haz clic en 'Nuevo Recorte' o presiona Ctrl+Shift+S para iniciar una captura",
            fill='#4b5563', font=('Segoe UI', 13), anchor=tk.CENTER
        )
        
        # Atajos
        self.canvas.create_text(
            400, 280,
            text="Atajos rápidos en el Editor:\n• Ctrl+Z : Deshacer  • Ctrl+Y : Rehacer  • Esc : Minimizar",
            fill='#6b7280', font=('Segoe UI', 10, 'italic'), justify=tk.CENTER, anchor=tk.CENTER
        )
        
        # Desactivar estilos de botones ya que iniciamos sin herramientas
        self.set_herramienta('ninguna')

    def set_modo_seleccion(self, modo: str) -> None:
        self.modo_seleccion = modo
        self.selection_canvas.delete("preview")
        self.prev_win_box = None
        
        # Configurar cursores sobre el canvas de selección
        cursores = {'rectangulo': 'crosshair', 'ventana': 'hand2', 'pantalla': 'arrow'}
        self.selection_canvas.config(cursor=cursores.get(modo, 'crosshair'))
        
        # Estilos visuales de botones del HUD de selección
        for k, btn in self.botones_selector.items():
            try:
                if k == modo:
                    btn.configure(style='SelectedSelector.TButton')
                else:
                    btn.configure(style='Selector.TButton')
            except Exception:
                pass
        logger.info(f"Modo de selección HUD cambiado a: {modo}")

    # ----------------------------------------------------
    # CONTROLADORES DE EVENTOS: FASE SELECCIÓN (PANTALLA)
    # ----------------------------------------------------
    def on_selection_down(self, event: tk.Event) -> None:
        if self.modo_seleccion == 'rectangulo':
            self.sel_start_x, self.sel_start_y = event.x, event.y
            self.seleccionando = True
            self.accion_actual = []
        elif self.modo_seleccion == 'ventana':
            self.confirmar_recorte_ventana()
        elif self.modo_seleccion == 'pantalla':
            self.confirmar_recorte_pantalla()

    def on_selection_drag(self, event: tk.Event) -> None:
        if self.modo_seleccion == 'rectangulo' and self.seleccionando:
            self.selection_canvas.delete("preview")
            
            x1 = min(self.sel_start_x, event.x)
            y1 = min(self.sel_start_y, event.y)
            x2 = max(self.sel_start_x, event.x)
            y2 = max(self.sel_start_y, event.y)
            
            w = x2 - x1
            h = y2 - y1
            
            if w > 0 and h > 0:
                try:
                    # Revelar la sección recortada brillante
                    bright_sub = self.imagen_original.crop((x1, y1, x2, y2))
                    self.sub_img_tk = ImageTk.PhotoImage(bright_sub)
                    self.selection_canvas.create_image(x1, y1, anchor=tk.NW, image=self.sub_img_tk, tags="preview")
                except Exception:
                    pass
                
                # Borde azul e indicador de tamaño
                self.selection_canvas.create_rectangle(x1, y1, x2, y2, outline='#0078d7', width=2, tags="preview")
                txt = f"{w} x {h} px"
                self.selection_canvas.create_text(x2, y2 + 15, text=txt, fill='white', font=('Segoe UI', 10, 'bold'), anchor=tk.NE, tags="preview")

    def on_selection_up(self, event: tk.Event) -> None:
        if self.modo_seleccion == 'rectangulo' and self.seleccionando:
            self.seleccionando = False
            self.selection_canvas.delete("preview")
            
            x1 = min(self.sel_start_x, event.x)
            y1 = min(self.sel_start_y, event.y)
            x2 = max(self.sel_start_x, event.x)
            y2 = max(self.sel_start_y, event.y)
            
            w = x2 - x1
            h = y2 - y1
            
            if w > 5 and h > 5:
                try:
                    img_crop = self.imagen_original.crop((x1, y1, x2, y2))
                    self.iniciar_fase_edicion(img_crop)
                except Exception as e:
                    logger.error(f"Error al procesar recorte de región: {e}")
            else:
                logger.info("Región muy pequeña. Omitiendo.")

    def on_selection_motion(self, event: tk.Event) -> None:
        if self.modo_seleccion == 'ventana':
            if not self.selection_win.winfo_viewable():
                return
            try:
                user32 = ctypes.windll.user32
                pt = POINT()
                user32.GetCursorPos(ctypes.byref(pt))
                
                hwnd = user32.WindowFromPoint(pt)
                if hwnd:
                    hwnd_root = user32.GetAncestor(hwnd, 2)  # GA_ROOT = 2
                    
                    rect = wintypes.RECT()
                    user32.GetWindowRect(hwnd_root, ctypes.byref(rect))
                    
                    # Convertir a relativas del canvas de selección
                    win_x = rect.left - self.vs_x
                    win_y = rect.top - self.vs_y
                    win_w = rect.right - rect.left
                    win_h = rect.bottom - rect.top
                    
                    # Mantener coordenadas dentro de la pantalla virtual
                    x1 = max(0, win_x)
                    y1 = max(0, win_y)
                    x2 = min(self.vs_w, win_x + win_w)
                    y2 = min(self.vs_h, win_y + win_h)
                    
                    if getattr(self, 'prev_win_box', None) != (x1, y1, x2, y2):
                        self.prev_win_box = (x1, y1, x2, y2)
                        self.selection_canvas.delete("preview")
                        
                        if x2 - x1 > 0 and y2 - y1 > 0:
                            bright_sub = self.imagen_original.crop((x1, y1, x2, y2))
                            self.sub_img_tk = ImageTk.PhotoImage(bright_sub)
                            self.selection_canvas.create_image(x1, y1, anchor=tk.NW, image=self.sub_img_tk, tags="preview")
                            self.selection_canvas.create_rectangle(x1, y1, x2, y2, outline='#0078d7', width=3, tags="preview")
                            
                            txt = f"Capturar Ventana ({x2-x1} x {y2-y1} px)"
                            self.selection_canvas.create_text(x2, y1 - 15, text=txt, fill='white', font=('Segoe UI', 10, 'bold'), anchor=tk.SE, tags="preview")
            except Exception as e:
                logger.error(f"Error detectando ventana bajo cursor: {e}")

    def confirmar_recorte_ventana(self) -> None:
        box = getattr(self, 'prev_win_box', None)
        if box and (box[2] - box[0] > 5) and (box[3] - box[1] > 5):
            try:
                img_crop = self.imagen_original.crop(box)
                self.iniciar_fase_edicion(img_crop)
            except Exception as e:
                logger.error(f"Error recortando ventana seleccionada: {e}")

    def confirmar_recorte_pantalla(self) -> None:
        try:
            self.iniciar_fase_edicion(self.imagen_original)
        except Exception as e:
            logger.error(f"Error al capturar pantalla virtual completa: {e}")

    def cancelar_captura(self, event: Optional[tk.Event] = None) -> None:
        self.selection_win.withdraw()
        self.selection_bar.withdraw()
        self.root.deiconify()
        logger.info("Fase de captura cancelada. Regresando al editor.")

    # ----------------------------------------------------
    # FASE DE EDICIÓN Y ANOTACIÓN
    # ----------------------------------------------------
    def iniciar_fase_edicion(self, img_crop: Image.Image) -> None:
        self.imagen_recortada = img_crop
        self.crop_w, self.crop_h = img_crop.size
        logger.info(f"Fase de edición iniciada. Tamaño recorte: {self.crop_w}x{self.crop_h}")
        
        self.selection_win.withdraw()
        self.selection_bar.withdraw()
        
        # Limpiar canvas
        self.canvas.delete("all")
        self.canvas.delete("preview")
        
        # Configurar fondo gris claro del área del editor (un poco más oscuro que herramientas)
        self.canvas.config(bg='#e0e0e0', highlightbackground='#b3b3b3', highlightthickness=1)
        self.canvas.config(width=self.crop_w, height=self.crop_h)
        
        self.imagen_recortada_tk = ImageTk.PhotoImage(self.imagen_recortada)
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.imagen_recortada_tk, tags="background")
        
        # Ubicar y centrar dinámicamente en el workspace
        self.canvas.place(relx=0.5, rely=0.5, anchor=tk.CENTER, width=self.crop_w, height=self.crop_h)
        
        self.fase = 'edicion'
        
        # Resetear herramienta a "ninguna" (neutro por defecto)
        self.set_herramienta('ninguna')
        
        # Limpiar pilas de historiales
        self.objetos_dibujo.clear()
        self.historial_undo.clear()
        self.historial_redo.clear()
        self.accion_actual.clear()
        
        # Dimensionar y centrar dinámicamente la ventana del editor para acoplar el recorte
        margen_w, margen_h = 60, 140
        win_w = max(950, self.crop_w + margen_w)
        win_h = max(700, self.crop_h + margen_h)
        
        # Limitar al tamaño máximo de la pantalla virtual menos un offset
        win_w = min(win_w, self.vs_w - 80)
        win_h = min(win_h, self.vs_h - 80)
        
        x_pos = self.vs_x + (self.vs_w - win_w) // 2
        y_pos = self.vs_y + (self.vs_h - win_h) // 2
        
        self.root.geometry(f"{win_w}x{win_h}+{x_pos}+{y_pos}")
        self.root.deiconify()
        self.root.focus_force()

    # ----------------------------------------------------
    # DIBUJO Y ANOTACIÓN EN EL CANVAS
    # ----------------------------------------------------
    def on_drawing_down(self, event: tk.Event) -> None:
        self.accion_actual = []
        if self.config_dibujo.herramienta_actual == 'ninguna':
            return
            
        if self.config_dibujo.herramienta_actual == 'mover':
            # Buscar si hay un objeto de dibujo bajo el click (margen de 5px)
            overlapping = self.canvas.find_overlapping(event.x - 5, event.y - 5, event.x + 5, event.y + 5)
            valid_items = [item for item in overlapping if item in self.objetos_dibujo]
            if valid_items:
                self.objeto_mover = valid_items[-1]
                self.mover_coords_original = self.canvas.coords(self.objeto_mover)
                self.mover_start_x, self.mover_start_y = event.x, event.y
            else:
                self.objeto_mover = None
            return
            
        if self.config_dibujo.herramienta_actual == 'recortar':
            self.crop_start_x, self.crop_start_y = event.x, event.y
            self.crop_drag = True
            return
            
        if self.config_dibujo.herramienta_actual == 'texto':
            self.crear_cuadro_texto(event.x, event.y)
            return
            
        self.start_x, self.start_y = event.x, event.y
        
        if self.config_dibujo.herramienta_actual in ['rectangulo', 'circulo']:
            kwargs = {
                'outline': self.config_dibujo.color_actual,
                'width': self.config_dibujo.grosor_actual,
                'fill': ''
            }
            if self.config_dibujo.herramienta_actual == 'rectangulo':
                self.forma_inicio = self.canvas.create_rectangle(event.x, event.y, event.x, event.y, **kwargs)
            else:
                self.forma_inicio = self.canvas.create_oval(event.x, event.y, event.x, event.y, **kwargs)
            self.objetos_dibujo.append(self.forma_inicio)
            self.accion_actual.append(self.forma_inicio)
        else:
            self.dibujando = True
            self.ultimo_punto = (event.x, event.y)

    def on_drawing_drag(self, event: tk.Event) -> None:
        if self.config_dibujo.herramienta_actual == 'ninguna':
            return
            
        if self.config_dibujo.herramienta_actual == 'mover':
            if getattr(self, 'objeto_mover', None) is not None:
                dx = event.x - self.mover_start_x
                dy = event.y - self.mover_start_y
                self.canvas.move(self.objeto_mover, dx, dy)
                self.mover_start_x, self.mover_start_y = event.x, event.y
            return
            
        if self.config_dibujo.herramienta_actual == 'recortar' and getattr(self, 'crop_drag', False):
            self.canvas.delete("crop_preview")
            self.canvas.create_rectangle(
                self.crop_start_x, self.crop_start_y, event.x, event.y,
                outline='#0078d7', width=2, dash=(4, 4), tags="crop_preview"
            )
            return
            
        if self.config_dibujo.herramienta_actual == 'dibujo' and self.dibujando:
            line = self.canvas.create_line(
                self.ultimo_punto[0], self.ultimo_punto[1], event.x, event.y,
                fill=self.config_dibujo.color_actual, width=self.config_dibujo.grosor_actual,
                capstyle=tk.ROUND, smooth=True
            )
            self.objetos_dibujo.append(line)
            self.accion_actual.append(line)
            self.ultimo_punto = (event.x, event.y)
            self.actualizar_puntero_rojo(event)
            
        elif self.config_dibujo.herramienta_actual == 'resaltado' and self.dibujando:
            grosor = self.config_dibujo.grosor_actual * 3
            highlight = self.canvas.create_line(
                self.ultimo_punto[0], self.ultimo_punto[1], event.x, event.y,
                fill=self.config_dibujo.color_resaltado, width=grosor,
                capstyle=tk.PROJECTING, stipple='gray25'
            )
            self.objetos_dibujo.append(highlight)
            self.accion_actual.append(highlight)
            self.resaltadores_set.add(highlight)
            self.ultimo_punto = (event.x, event.y)
            
        elif self.config_dibujo.herramienta_actual in ['rectangulo', 'circulo'] and self.forma_inicio:
            self.canvas.coords(self.forma_inicio, self.start_x, self.start_y, event.x, event.y)

    def on_drawing_up(self, event: tk.Event) -> None:
        if self.config_dibujo.herramienta_actual == 'mover':
            if getattr(self, 'objeto_mover', None) is not None:
                final_coords = self.canvas.coords(self.objeto_mover)
                if final_coords != self.mover_coords_original:
                    self.historial_undo.append(('move', self.objeto_mover, self.mover_coords_original, final_coords))
                    self.historial_redo.clear()
                self.objeto_mover = None
                self.mover_coords_original = None
            return
            
        if self.config_dibujo.herramienta_actual == 'recortar' and getattr(self, 'crop_drag', False):
            self.crop_drag = False
            self.canvas.delete("crop_preview")
            
            x1 = min(self.crop_start_x, event.x)
            y1 = min(self.crop_start_y, event.y)
            x2 = max(self.crop_start_x, event.x)
            y2 = max(self.crop_start_y, event.y)
            
            w = x2 - x1
            h = y2 - y1
            
            if w > 10 and h > 10:
                try:
                    img = self.obtener_imagen_renderizada()
                    img_crop = img.crop((x1, y1, x2, y2))
                    self.iniciar_fase_edicion(img_crop)
                except Exception as e:
                    logger.error(f"Error al re-recortar la imagen: {e}")
            return
            
        self.dibujando = False
        self.ultimo_punto = None
        self.forma_inicio = None
        if self.accion_actual:
            self.historial_undo.append(self.accion_actual)
            self.historial_redo.clear()
            self.accion_actual = []

    def set_herramienta(self, nombre: str) -> None:
        self.config_dibujo.herramienta_actual = nombre
        self.canvas.delete("pointer")  # Eliminar puntero previo si existía
        
        if nombre == 'ninguna':
            self.canvas.config(cursor="arrow")
        elif nombre == 'mover':
            self.canvas.config(cursor="fleur")
        elif nombre == 'recortar':
            self.canvas.config(cursor="sizing")
        else:
            cursores = {'texto': 'xterm', 'dibujo': 'pencil', 'resaltado': 'pencil', 'rectangulo': 'crosshair', 'circulo': 'crosshair'}
            self.canvas.config(cursor=cursores.get(nombre, 'crosshair'))
            
        # Resaltar herramienta activa y reiniciar los demás botones en el menú superior
        if hasattr(self, 'botones_herramientas'):
            for k, btn in self.botones_herramientas.items():
                try:
                    if k == nombre:
                        btn.configure(style='SelectedEditor.TButton')
                    else:
                        btn.configure(style='Editor.TButton')
                except Exception:
                    pass

    def actualizar_puntero_rojo(self, event: tk.Event) -> None:
        self.canvas.delete("pointer")
        if self.fase == 'edicion' and self.config_dibujo.herramienta_actual == 'dibujo':
            r = max(2, self.config_dibujo.grosor_actual // 2)
            self.canvas.create_oval(
                event.x - r, event.y - r, event.x + r, event.y + r,
                fill='red', outline='', tags="pointer"
            )

    def cambiar_color(self) -> None:
        color = colorchooser.askcolor(color=self.config_dibujo.color_actual, title="Elegir color")
        if color[1]:
            self.config_dibujo.color_actual = color[1]
            logger.info(f"Color primario de dibujo configurado a: {color[1]}")
            
    def cambiar_color_resaltado(self) -> None:
        color = colorchooser.askcolor(color=self.config_dibujo.color_resaltado, title="Elegir color de resaltado")
        if color[1]:
            self.config_dibujo.color_resaltado = color[1]
            logger.info(f"Color de resaltado configurado a: {color[1]}")
            
    def cambiar_grosor(self, valor: str) -> None:
        self.config_dibujo.grosor_actual = int(float(valor))

    def crear_cuadro_texto(self, x: int, y: int) -> None:
        if getattr(self, 'texto_ventana', None) and self.texto_ventana.winfo_exists():
            self.texto_ventana.destroy()
            
        self.texto_ventana = tk.Toplevel(self.root)
        self.texto_ventana.geometry(f"300x80+{x}+{y}")
        self.texto_ventana.overrideredirect(True)
        self.texto_ventana.attributes('-topmost', True)
        self.texto_ventana.configure(bg=self.root.cget('bg'))
        
        frame = tk.Frame(self.texto_ventana, bg=self.root.cget('bg'), bd=1, relief=tk.SOLID)
        frame.pack(fill=tk.BOTH, expand=True)
        
        self.texto_entry = tk.Entry(frame, font=('Segoe UI', max(12, self.config_dibujo.grosor_actual * 3)), bg='white', fg='black')
        self.texto_entry.pack(fill=tk.X, padx=5, pady=5)
        self.texto_entry.focus()
        
        self.texto_entry.bind('<Return>', lambda e: self.insertar_texto(x, y))
        self.texto_entry.bind('<Escape>', lambda e: self.texto_ventana.destroy())
        
        btn_frame = tk.Frame(frame, bg=self.root.cget('bg'))
        btn_frame.pack(fill=tk.X, pady=2)
        ttk.Button(btn_frame, text="✓", width=3, command=lambda: self.insertar_texto(x, y), style='Accent.TButton').pack(side=tk.RIGHT, padx=5)

    def insertar_texto(self, x: int, y: int) -> None:
        texto = self.texto_entry.get().strip()
        if texto:
            texto_obj = self.canvas.create_text(
                x, y, text=texto, fill=self.config_dibujo.color_actual,
                font=('Segoe UI', max(12, self.config_dibujo.grosor_actual * 3), 'bold'), anchor=tk.NW
            )
            self.objetos_dibujo.append(texto_obj)
            self.historial_undo.append([texto_obj])
            self.historial_redo.clear()
        self.texto_ventana.destroy()

    def obtener_imagen_renderizada(self) -> Image.Image:
        """Genera la imagen final dibujando vectorialmente sobre la imagen base en PIL."""
        if self.imagen_recortada is None:
            return Image.new("RGBA", (100, 100))
            
        base_img = self.imagen_recortada.copy().convert("RGBA")
        
        from PIL import ImageDraw, ImageFont
        
        # Obtener todos los elementos del canvas
        todos_elementos = self.canvas.find_all()
        
        for obj_id in todos_elementos:
            # Ignorar el fondo y elementos de preview o puntero
            tags = self.canvas.gettags(obj_id)
            if "background" in tags or "crop_preview" in tags or "pointer" in tags:
                continue
                
            # Verificar si está visible
            state = self.canvas.itemcget(obj_id, 'state')
            if state == 'hidden':
                continue
                
            tipo = self.canvas.type(obj_id)
            coords = self.canvas.coords(obj_id)
            if not coords:
                continue
                
            if tipo == 'line':
                # Convertir coordenadas a tuplas [(x1, y1), (x2, y2), ...]
                pts = [(coords[i], coords[i+1]) for i in range(0, len(coords), 2)]
                color = self.canvas.itemcget(obj_id, 'fill')
                width = int(float(self.canvas.itemcget(obj_id, 'width')))
                
                # Verificar si es resaltador (si su ID está en self.resaltadores_set)
                es_resaltador = obj_id in getattr(self, 'resaltadores_set', set())
                
                if es_resaltador:
                    # Dibujar con transparencia en una capa overlay
                    overlay = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
                    draw_overlay = ImageDraw.Draw(overlay)
                    
                    # Convertir hex color a RGB
                    r = int(color[1:3], 16)
                    g = int(color[3:5], 16)
                    b = int(color[5:7], 16)
                    
                    draw_overlay.line(pts, fill=(r, g, b, 80), width=width, joint="round")
                    base_img = Image.alpha_composite(base_img, overlay)
                else:
                    draw = ImageDraw.Draw(base_img)
                    draw.line(pts, fill=color, width=width, joint="round")
                    
            elif tipo == 'rectangle':
                draw = ImageDraw.Draw(base_img)
                color = self.canvas.itemcget(obj_id, 'outline')
                width = int(float(self.canvas.itemcget(obj_id, 'width')))
                draw.rectangle(coords, outline=color, width=width)
                
            elif tipo == 'oval':
                draw = ImageDraw.Draw(base_img)
                color = self.canvas.itemcget(obj_id, 'outline')
                width = int(float(self.canvas.itemcget(obj_id, 'width')))
                draw.ellipse(coords, outline=color, width=width)
                
            elif tipo == 'text':
                draw = ImageDraw.Draw(base_img)
                texto = self.canvas.itemcget(obj_id, 'text')
                color = self.canvas.itemcget(obj_id, 'fill')
                font_desc = self.canvas.itemcget(obj_id, 'font')
                
                # Obtener tamaño de fuente
                font_size = 12
                try:
                    if isinstance(font_desc, str):
                        parts = font_desc.split()
                        for p in parts:
                            if p.isdigit():
                                font_size = int(p)
                                break
                    elif isinstance(font_desc, tuple) or isinstance(font_desc, list):
                        font_size = int(font_desc[1])
                except Exception:
                    pass
                    
                # Cargar fuente truetype
                try:
                    font = ImageFont.truetype("segoeuib.ttf", font_size)
                except Exception:
                    try:
                        font = ImageFont.truetype("arial.ttf", font_size)
                    except Exception:
                        font = ImageFont.load_default()
                        
                # Dibujar texto
                draw.text((coords[0], coords[1]), texto, fill=color, font=font)
                
        return base_img.convert("RGB")

    def guardar_imagen(self) -> None:
        if self.imagen_recortada is None:
            return
        archivo = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG files", "*.png"), ("JPEG files", "*.jpg")],
            title="Guardar recorte"
        )
        if archivo:
            try:
                img = self.obtener_imagen_renderizada()
                save_path = Path(archivo)
                img.save(save_path)
                logger.info(f"Imagen guardada: {save_path.as_posix()}")
            except Exception as e:
                logger.error(f"Error al guardar imagen: {e}")

    def copiar_portapapeles(self) -> None:
        if self.imagen_recortada is None:
            return
        try:
            img = self.obtener_imagen_renderizada()
            temp_dir = Path(os.environ.get('TEMP', ''))
            filepath = temp_dir / 'temp_snip_pro.png'
            img.save(filepath, 'PNG')
            
            comando = (
                f"Add-Type -AssemblyName System.Windows.Forms; "
                f"[System.Windows.Forms.Clipboard]::SetImage([System.Drawing.Image]::FromFile('{filepath.as_posix()}'))"
            )
            subprocess.run(['powershell', '-command', comando], creationflags=subprocess.CREATE_NO_WINDOW)
            logger.info("Imagen copiada en el portapapeles de Windows.")
        except Exception as e:
            logger.error(f"Error al inyectar imagen en portapapeles: {e}")

    def reiniciar_dibujo(self) -> None:
        self.canvas.delete("all")
        if self.imagen_recortada_tk:
            self.canvas.create_image(0, 0, anchor=tk.NW, image=self.imagen_recortada_tk, tags="background")
        self.objetos_dibujo.clear()
        self.historial_undo.clear()
        self.historial_redo.clear()
        logger.info("Lienzo de dibujo reiniciado.")

    def deshacer(self, event: Optional[tk.Event] = None) -> None:
        if self.historial_undo:
            accion = self.historial_undo.pop()
            if isinstance(accion, tuple) and accion[0] == 'move':
                _, obj_id, coords_orig, _ = accion
                self.canvas.coords(obj_id, *coords_orig)
                self.historial_redo.append(accion)
            else:
                for obj_id in accion:
                    self.canvas.itemconfigure(obj_id, state='hidden')
                self.historial_redo.append(accion)
            logger.info("Acción revertida.")
            
    def rehacer(self, event: Optional[tk.Event] = None) -> None:
        if self.historial_redo:
            accion = self.historial_redo.pop()
            if isinstance(accion, tuple) and accion[0] == 'move':
                _, obj_id, _, coords_final = accion
                self.canvas.coords(obj_id, *coords_final)
                self.historial_undo.append(accion)
            else:
                for obj_id in accion:
                    self.canvas.itemconfigure(obj_id, state='normal')
                self.historial_undo.append(accion)
            logger.info("Acción restaurada.")

    # ----------------------------------------------------
    # PROCESO DE CAPTURA DE PANTALLA
    # ----------------------------------------------------
    def capturar_pantalla(self) -> None:
        self.root.withdraw()
        self.selection_win.withdraw()
        self.selection_bar.withdraw()
        
        # Actualizar las coordenadas de los monitores antes de disparar captura
        self.obtener_coordenadas_pantalla_virtual()
        self.selection_win.geometry(f"{self.vs_w}x{self.vs_h}+{self.vs_x}+{self.vs_y}")
        
        # Tiempo para ocultar ventana
        self.root.after(250, self._realizar_captura)
        
    def _realizar_captura(self) -> None:
        try:
            # Grabar toda la pantalla virtual
            screenshot = ImageGrab.grab(bbox=(self.vs_x, self.vs_y, self.vs_x + self.vs_w, self.vs_y + self.vs_h), all_screens=True)
            self.imagen_original = screenshot.copy()
            
            # Capa de oscurecimiento (dimming)
            dim_img = Image.new('RGBA', (self.vs_w, self.vs_h), (0, 0, 0, 130))
            combined = Image.alpha_composite(self.imagen_original.convert('RGBA'), dim_img)
            self.imagen_dimmed = ImageTk.PhotoImage(combined)
            
            # Cargar al canvas de pantalla completa
            self.selection_canvas.delete("all")
            self.selection_canvas.delete("preview")
            self.selection_canvas.create_image(0, 0, anchor=tk.NW, image=self.imagen_dimmed)
            
            self.fase = 'seleccion'
            self.prev_win_box = None
            self.set_modo_seleccion('rectangulo')
            
            self.selection_win.deiconify()
            self.selection_win.focus_force()
            
            # Desplegar HUD de selección flotante arriba al centro de la pantalla virtual
            self.selection_bar.deiconify()
            
            tb_w = 420
            tb_h = 60
            x_pos = self.vs_x + (self.vs_w // 2) - (tb_w // 2)
            y_pos = self.vs_y + 40
            self.selection_bar.geometry(f"{tb_w}x{tb_h}+{x_pos}+{y_pos}")
            
        except Exception as e:
            logger.error(f"Error realizando captura de fondo: {e}")

    def minimizar_editor(self, event: Optional[tk.Event] = None) -> None:
        self.root.withdraw()
        if getattr(self, 'texto_ventana', None) and self.texto_ventana.winfo_exists():
            self.texto_ventana.destroy()
        logger.info("Ventana del editor minimizada en segundo plano.")
        
    def cerrar_aplicacion(self) -> None:
        logger.info("Saliendo de Herramienta de Recortes Pro.")
        self.root.quit()

    def configurar_atajos(self) -> None:
        def trigger_captura() -> None:
            if not self.selection_win.winfo_viewable():
                self.root.after(0, self.capturar_pantalla)
                
        keyboard.add_hotkey('ctrl+shift+s', trigger_captura)

    def run(self) -> None:
        self.root.mainloop()

if __name__ == "__main__":
    app = HerramientaRecortes()
    app.run()
