import tkinter as tk
from tkinter import ttk

def aplicar_tema_moderno(root: tk.Tk) -> ttk.Style:
    style = ttk.Style()
    style.theme_use('clam')
    
    bg_color = "#f3f4f6"
    accent_color = "#005a9e"
    text_color = "#1f2937"
    
    root.configure(bg=bg_color)
    
    style.configure(".", background=bg_color, foreground=text_color, font=("Segoe UI", 10))
    style.configure("TLabel", background=bg_color, foreground=text_color)
    
    style.configure("TLabelframe", background=bg_color, borderwidth=1, bordercolor="#e5e7eb")
    style.configure("TLabelframe.Label", font=("Segoe UI", 10, "bold"), foreground=accent_color, background=bg_color)
    
    style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=8, background=accent_color, foreground="white", borderwidth=0)
    style.map("Accent.TButton", background=[("active", "#004578"), ("disabled", "#9ca3af")])
    
    style.configure("Secondary.TButton", font=("Segoe UI", 9), padding=4, background="#ffffff", bordercolor="#d1d5db", borderwidth=1)
    style.map("Secondary.TButton", background=[("active", "#f9fafb")])
    
    style.configure("TEntry", padding=6, fieldbackground="#ffffff", borderwidth=1)
    
    # Estilos de botones para la barra de herramientas del selector
    style.configure("Selector.TButton", font=("Segoe UI", 9, "bold"), padding=5, background="#e5e7eb", foreground=text_color, borderwidth=0)
    style.map("Selector.TButton", background=[("active", "#d1d5db")])
    
    style.configure("SelectedSelector.TButton", font=("Segoe UI", 9, "bold"), padding=5, background=accent_color, foreground="white", borderwidth=0)
    style.map("SelectedSelector.TButton", background=[("active", "#004578")])
    
    # Estilos de botones para el editor
    style.configure("Editor.TButton", font=("Segoe UI", 9), padding=5, background="#e5e7eb", foreground=text_color, borderwidth=0)
    style.map("Editor.TButton", background=[("active", "#d1d5db")])
    
    style.configure("SelectedEditor.TButton", font=("Segoe UI", 9, "bold"), padding=5, background=accent_color, foreground="white", borderwidth=0)
    style.map("SelectedEditor.TButton", background=[("active", "#004578")])
    
    return style
