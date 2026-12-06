#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lynds Wallpapers Installer (unificado, multiplataforma)
Copyright (C) 2026 Anxo Torres Álvarez, David Baña Szymaniak

Este programa es software libre: puedes redistribuirlo y/o modificarlo
bajo los términos de la GNU General Public License publicada por la
Free Software Foundation, ya sea la versión 3 de la Licencia, o
(a tu elección) cualquier versión posterior.
"""
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox
import threading
import os
import shutil
import zipfile
import tempfile
import urllib.request
import urllib.error
import json
import io
import uuid
import configparser
from PIL import Image, ImageTk, ImageDraw


# ══════════════════════════════════════════════════════════════════════════════
# DETECCIÓN DEL ENTORNO DE ESCRITORIO
# ══════════════════════════════════════════════════════════════════════════════
def detect_desktop_mode() -> str:
    """Devuelve 'kde' o 'gnome' según el escritorio detectado."""
    if os.environ.get("KDE_FULL_SESSION", "").lower() == "true":
        return "kde"
    desktop = (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower()
    session = (os.environ.get("DESKTOP_SESSION") or "").lower()
    combined = f"{desktop}:{session}"
    if "kde" in combined or "plasma" in combined:
        return "kde"
    return "gnome"


DE_MODE = detect_desktop_mode()

if DE_MODE == "kde":
    # KDE Plasma: carpeta con subcarpeta por pack + subcarpeta Individual
    INSTALL_BASE = os.path.expanduser("~/.local/share/wallpapers")
    FLAT_MODE    = False
    DE_LABEL     = "KDE Plasma"
else:
    # GNOME y compatibles: ficheros planos en backgrounds/
    INSTALL_BASE = os.path.expanduser("~/.local/share/backgrounds")
    FLAT_MODE    = True
    DE_LABEL     = "GNOME / otros"


# ─── Configuración del Sistema Operativo ──────────────────────────────────────
GITHUB_USER = "Monojo-Project"
GITHUB_REPO = "Lynds-Wallpapers"

CACHE_BASE = os.path.expanduser("~/.cache/lynds-wallpapers")

# Configuración persistente: ~/.config/LyndsCorp
CONFIG_DIR     = os.path.expanduser("~/.config/")
CONFIG_FILE    = os.path.join(CONFIG_DIR, "LyndsCorp")
CONFIG_SECTION = "Lynds Wallpapers Installer"
CONFIG_COLOR_KEY = "Color"
DEFAULT_COLOR  = "#22c55e"

API_BRANCHES = f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/branches"
API_CONTENTS = f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/contents?ref={{branch}}"
ZIP_URL      = "https://github.com/{user}/{repo}/archive/refs/heads/{branch}.zip"
RAW_RECOMENDACIONES = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/main/Recomendaciones"
RAW_NOVEDADES       = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/main/Novedades"

CACHE_RECOMENDACIONES = os.path.join(CACHE_BASE, "Recomendaciones")
CACHE_NOVEDADES       = os.path.join(CACHE_BASE, "Novedades")

ICON_CANDIDATES = [
    "/usr/share/icons/hicolor/256x256/apps/lynds-wallpapers.png",
    "/usr/share/icons/hicolor/256x256/apps/lynds-wallpapers-go.png",
    "/usr/share/pixmaps/lynds-wallpapers.png",
]

GPL_CANDIDATES = [
    "/usr/share/common-licenses/GPL-3",
    "/usr/share/licenses/common/GPL3/license.txt",
    "/usr/share/licenses/GPL-3",
    "/usr/share/licenses/gpl-3",
]

IMAGE_EXTS = (".png", ".jpg", ".jpeg")

# Ficheros de metadatos que se ignoran al instalar en modo plano
META_FILES = {"readme", "readme.md", "license", "license.md",
              "license.txt", "copying", "copying.md"}


# ─── Utilidades de color ──────────────────────────────────────────────────────
def normalize_hex(color: str) -> str:
    c = (color or "").strip().strip('"').strip("'").lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        raise ValueError(f"Color inválido: {color!r}")
    int(c, 16)
    return "#" + c.lower()


def hex_to_rgb(hex_color: str):
    c = normalize_hex(hex_color).lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def darken(hex_color: str, factor: float, minimum: int = 0) -> str:
    r, g, b = hex_to_rgb(hex_color)
    return rgb_to_hex((
        max(minimum, int(r * factor)),
        max(minimum, int(g * factor)),
        max(minimum, int(b * factor)),
    ))


# ─── Persistencia (~/.config/LyndsCorp) ───────────────────────────────────────
def load_config() -> configparser.ConfigParser:
    cfg = configparser.ConfigParser()
    if os.path.exists(CONFIG_FILE):
        try:
            cfg.read(CONFIG_FILE, encoding="utf-8")
        except Exception:
            pass
    if not cfg.has_section(CONFIG_SECTION):
        cfg.add_section(CONFIG_SECTION)
    if not cfg.has_option(CONFIG_SECTION, CONFIG_COLOR_KEY):
        cfg.set(CONFIG_SECTION, CONFIG_COLOR_KEY, f'"{DEFAULT_COLOR}"')
        save_config(cfg)
    return cfg


def save_config(cfg: configparser.ConfigParser):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            cfg.write(f, space_around_delimiters=False)
    except Exception as e:
        print(f"[Lynds] No se pudo guardar config: {e}")


def get_color_from_config(cfg: configparser.ConfigParser) -> str:
    raw = cfg.get(CONFIG_SECTION, CONFIG_COLOR_KEY, fallback=f'"{DEFAULT_COLOR}"')
    try:
        return normalize_hex(raw)
    except Exception:
        return DEFAULT_COLOR


# ─── Textos ───────────────────────────────────────────────────────────────────
PHILOSOPHY_TEXT = """LA FILOSOFÍA DE LYNDS WALLPAPERS
====================================

Lynds Wallpapers es un proyecto de fondos de pantalla con una idea simple:
tu PC debe verse épico, pero también ser tuyo. Por eso las licencias
utilizadas en estos fondos de pantalla son muy permisivas (como CC BY-SA
o CC0): para que puedas hacer lo que quieras con estos fondos de pantalla,
cumpliendo con las normas de la licencia, claro.


Las principales filosofías de Lynds Wallpapers son:


  ▸  Sin preocupaciones.
     No deberías preocuparte de si al compartir el fondo de pantalla
     estás incumpliendo sus normas de uso.


  ▸  Acceso libre.
     Cualquiera puede descargarlos sin iniciar sesión o pagando.


  ▸  Cualquiera puede crear.
     Todo el mundo puede contribuir a Lynds Wallpapers contactando por
     correo electrónico e indicando la licencia con la que lo quiere
     subir (debe ser permisiva o más bien CC).


  ▸  Uso de IA permitido.
     Estamos a favor del uso de IA, siempre y cuando dicha generación
     haya sido aprobada por un humano y no contenga errores. Para
     corregir errores, modificamos manualmente la imagen.


Lynds Wallpapers forma parte de Lynds Corp.


Gracias por ver. Te recomendamos ver los wallpapers de Monojo o los de
Spiritü.
"""

AUTHORS_TEXT = """AUTORES
=======

  • Anxo Torres Álvarez
  • David Baña Szymaniak


COPYRIGHT
=========

  © 2026 Anxo Torres Álvarez, David Baña Szymaniak


LICENCIA
========

  Este programa es software libre: puedes redistribuirlo y/o modificarlo
  bajo los términos de la GNU General Public License publicada por la
  Free Software Foundation, ya sea la versión 3 de la Licencia, o
  (a tu elección) cualquier versión posterior.

  Este programa se distribuye con la esperanza de que sea útil, pero
  SIN NINGUNA GARANTÍA; sin siquiera la garantía implícita de
  COMERCIABILIDAD o IDONEIDAD PARA UN PROPÓSITO PARTICULAR.
  Consulta la GNU General Public License para más detalles.

  Pulsa el botón "GPL v3" de la ventana principal para leer el texto
  completo de la licencia.


PROYECTO
========

  Repositorio: https://github.com/Monojo-Project/Lynds-Wallpapers
  Web:         https://lyndscorp.com
"""


class LyndsExecutive(tk.Tk):
    def __init__(self):
        super().__init__(className="lynds_wallpapers_main")
        self.title("Lynds Wallpapers Installer")
        self.geometry("1120x820")
        self.configure(bg="#0a0c0a")

        self.user_config = load_config()
        self.c_neon     = get_color_from_config(self.user_config)
        self.c_neon_dim = darken(self.c_neon, 0.50, 10)
        self.c_btn      = darken(self.c_neon, 0.20, 15)

        self.c_bg       = "#0a0c0a"
        self.c_side     = "#0f110f"
        self.c_text     = "#e2e8f0"
        self.c_alert    = "#ef4444"
        self.c_alert_bg = "#271414"

        for icon_path in ICON_CANDIDATES:
            try:
                icon_img = tk.PhotoImage(file=icon_path)
                self.iconphoto(False, icon_img)
                break
            except Exception:
                continue

        self.offline_mode = False
        try:
            urllib.request.urlopen("https://api.github.com", timeout=2)
        except Exception:
            self.offline_mode = True

        self.selected_branch = None
        self.selected_files  = set()
        self.preview_img     = None
        self.current_session_id = None
        self.all_branches    = []
        self.thumb_btns      = {}
        self.is_downloading  = False
        self.image_order     = []
        self.last_selected   = None
        self.session_raw     = {}
        self.session_thumbs  = {}

        self._build_ui()
        self.refresh_data()

    # ══════════════════════════════════════════════════════════════════════════
    # CONSTRUCCIÓN DE LA INTERFAZ
    # ══════════════════════════════════════════════════════════════════════════
    def _build_ui(self):
        # ── SIDEBAR ──────────────────────────────────────────────────────────
        self.sidebar = tk.Frame(self, bg=self.c_side, width=300,
                                highlightbackground=self.c_neon_dim, highlightthickness=1)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        if self.offline_mode:
            tk.Label(self.sidebar, text="⚠ MODO OFFLINE ⚠\nCaché y Archivos Locales",
                     bg=self.c_alert_bg, fg=self.c_alert,
                     font=("Courier", 10, "bold")).pack(pady=(15, 0), fill="x", padx=15)

        tk.Label(self.sidebar, text="⚡ PAQUETES DISPONIBLES ⚡", bg=self.c_side, fg=self.c_neon,
                 font=("Courier", 11, "bold")).pack(pady=(18 if not self.offline_mode else 10, 6),
                                                    fill="x", padx=15)

        self.search_var = tk.StringVar()
        search_frame = tk.Frame(self.sidebar, bg="#050705",
                                highlightbackground=self.c_neon_dim, highlightthickness=1)
        search_frame.pack(fill="x", padx=15, pady=(0, 12))
        tk.Label(search_frame, text=" 🔍 ", bg="#050705", fg=self.c_neon,
                 font=("Courier", 10)).pack(side="left")
        self.search_entry = tk.Entry(search_frame, textvariable=self.search_var,
                                     bg="#050705", fg=self.c_text, insertbackground=self.c_neon,
                                     font=("Courier", 11), relief="flat", bd=0)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=4, pady=4)
        self.search_entry.insert(0, "Buscar paquete...")
        self.search_entry.bind("<FocusIn>",
            lambda e: self.search_entry.delete(0, tk.END)
            if self.search_var.get() == "Buscar paquete..." else None)

        self.package_outer_frame = tk.Frame(self.sidebar, bg=self.c_side)
        self.package_outer_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.package_canvas = tk.Canvas(self.package_outer_frame, bg=self.c_side,
                                        bd=0, highlightthickness=0)
        self.v_scrollbar = tk.Scrollbar(self.package_outer_frame, orient="vertical",
                                        command=self.package_canvas.yview,
                                        bg=self.c_side, troughcolor="#050705",
                                        activebackground=self.c_neon)
        self.scroll_frame = tk.Frame(self.package_canvas, bg=self.c_side)
        self.package_canvas_window = self.package_canvas.create_window(
            (0, 0), window=self.scroll_frame, anchor="nw")
        self.package_canvas.configure(yscrollcommand=self.v_scrollbar.set)
        self.package_canvas.bind("<Configure>",
            lambda e: self.package_canvas.itemconfig(self.package_canvas_window, width=e.width))
        self.package_canvas.pack(side="left", fill="both", expand=True)
        self.v_scrollbar.pack(side="right", fill="y")
        self.package_canvas.bind("<MouseWheel>", self._on_vertical_mousewheel)
        self.package_canvas.bind("<Button-4>", self._on_vertical_mousewheel)
        self.package_canvas.bind("<Button-5>", self._on_vertical_mousewheel)
        self.search_var.trace_add("write", self.filter_branches)

        self.rec_frame = tk.Frame(self.sidebar, bg=self.c_side)
        self.rec_frame.pack(fill="x", side="bottom", padx=10, pady=(0, 15))
        tk.Label(self.rec_frame, text="🔥 RECOMENDADOS", bg=self.c_side, fg=self.c_neon,
                 font=("Courier", 10, "bold"), anchor="w").pack(fill="x", padx=5, pady=(0, 4))
        self.rec_list_frame = tk.Frame(self.rec_frame, bg=self.c_side)
        self.rec_list_frame.pack(fill="x")

        self.news_frame = tk.Frame(self.sidebar, bg=self.c_side)
        self.news_frame.pack(fill="x", side="bottom", padx=10, pady=(5, 5))
        tk.Label(self.news_frame, text="📢 NOVEDADES", bg=self.c_side, fg=self.c_neon,
                 font=("Courier", 10, "bold"), anchor="w").pack(fill="x", padx=5, pady=(0, 4))
        self.lbl_news_box = tk.Label(self.news_frame, text="Iniciando...",
                                     bg="#050705", fg="#a1a1aa", font=("Courier", 9),
                                     justify="left", anchor="w", padx=10, pady=6,
                                     highlightbackground="#1e293b", highlightthickness=1)
        self.lbl_news_box.pack(fill="x")

        # ── ÁREA PRINCIPAL ───────────────────────────────────────────────────
        self.main_area = tk.Frame(self, bg=self.c_bg)
        self.main_area.pack(side="right", expand=True, fill="both", padx=20, pady=16)

        self.top_frame = tk.Frame(self.main_area, bg=self.c_bg)
        self.top_frame.pack(fill="x", pady=(0, 8))

        # Indicador sutil de modo (sin rutas)
        self.lbl_title_top = tk.Label(
            self.top_frame,
            text=f"Fondos de pantalla libres  ·  modo {DE_LABEL}",
            fg=self.c_neon_dim, bg=self.c_bg,
            font=("Courier", 9, "bold"))
        self.lbl_title_top.pack(anchor="nw", side="left", expand=True)

        def _mini_btn(parent, text, cmd, bg=None, fg=None):
            return tk.Button(parent, text=text, command=cmd,
                             bg=bg or self.c_btn, fg=fg or self.c_neon,
                             activebackground=self.c_neon, activeforeground=self.c_bg,
                             font=("Courier", 8, "bold"), relief="flat", padx=8, pady=4)

        self.btn_gpl = _mini_btn(self.top_frame, "⚖️ GPL v3", self.show_gpl)
        self.btn_gpl.pack(side="right", padx=(4, 0))

        self.btn_authors = _mini_btn(self.top_frame, "👥 AUTORES", self.show_authors)
        self.btn_authors.pack(side="right", padx=(4, 0))

        self.btn_philosophy = _mini_btn(self.top_frame, "📖 FILOSOFÍA", self.show_philosophy)
        self.btn_philosophy.pack(side="right", padx=(4, 0))

        self.btn_color = _mini_btn(self.top_frame, "🎨 COLOR", self.change_color)
        self.btn_color.pack(side="right", padx=(4, 0))

        self.btn_clear_cache = tk.Button(self.top_frame, text="🗑️ LIMPIAR CACHÉ",
                                         bg=self.c_alert_bg, fg=self.c_alert,
                                         font=("Courier", 8, "bold"),
                                         activebackground=self.c_alert, activeforeground="white",
                                         command=self.clear_cache, relief="flat", padx=10, pady=4)
        self.btn_clear_cache.pack(side="right", padx=(4, 4))

        self.title_label = tk.Label(self.main_area, text="SELECCIONA UN PAQUETE",
                                    fg=self.c_neon, bg=self.c_bg, font=("Courier", 13, "bold"))
        self.title_label.pack(pady=(2, 8))

        self.preview_neon_border = tk.Frame(self.main_area, bg=self.c_bg,
                                            highlightbackground=self.c_neon_dim, highlightthickness=2)
        self.preview_neon_border.pack(fill="none", anchor="center")
        self.preview_frame = tk.Frame(self.preview_neon_border, bg="#050705",
                                      width=640, height=360)
        self.preview_frame.pack_propagate(False)
        self.preview_frame.pack()
        self.preview_label = tk.Label(self.preview_frame,
                                      text="[ SELECCIONA UN PAQUETE PARA PREVISUALIZAR ]",
                                      fg=self.c_neon, bg="#050705", font=("Courier", 11))
        self.preview_label.pack(expand=True, fill="both")

        tk.Label(self.main_area, text="▼ IMÁGENES DEL PAQUETE ▼",
                 fg=self.c_neon, bg=self.c_bg,
                 font=("Courier", 9, "bold")).pack(pady=(12, 2))

        self.thumbs_outer_frame = tk.Frame(self.main_area, bg=self.c_side, height=135,
                                           highlightbackground="#1e293b", highlightthickness=1)
        self.thumbs_outer_frame.pack(fill="x", padx=0, pady=2)
        self.thumbs_outer_frame.pack_propagate(False)

        self.thumb_canvas = tk.Canvas(self.thumbs_outer_frame, bg=self.c_side,
                                      bd=0, highlightthickness=0, height=105)
        self.h_scrollbar = tk.Scrollbar(self.thumbs_outer_frame, orient="horizontal",
                                        command=self.thumb_canvas.xview,
                                        bg=self.c_side, troughcolor="#050705",
                                        activebackground=self.c_neon)
        self.thumbs_frame = tk.Frame(self.thumb_canvas, bg=self.c_side)
        self.thumbs_frame.bind("<Configure>",
            lambda e: self.thumb_canvas.configure(scrollregion=self.thumb_canvas.bbox("all")))
        self.thumb_canvas_window = self.thumb_canvas.create_window((0, 0),
                                                                    window=self.thumbs_frame,
                                                                    anchor="nw")
        self.thumb_canvas.configure(xscrollcommand=self.h_scrollbar.set)
        self.thumb_canvas.pack(side="top", fill="x", expand=True)
        self.h_scrollbar.pack(side="bottom", fill="x")

        for w in (self.thumb_canvas, self.thumbs_outer_frame):
            w.bind("<MouseWheel>", self._on_horizontal_mousewheel)
            w.bind("<Button-4>", self._on_horizontal_mousewheel)
            w.bind("<Button-5>", self._on_horizontal_mousewheel)

        self.control_frame = tk.Frame(self.main_area, bg=self.c_bg)
        self.control_frame.pack(pady=12, fill="x")
        for col in range(4):
            self.control_frame.grid_columnconfigure(col, weight=1)

        def _ctrl_btn(col, text, cmd, alert=False):
            bg = self.c_alert_bg if alert else self.c_btn
            fg = self.c_alert if alert else self.c_neon
            b = tk.Button(self.control_frame, text=text, command=cmd,
                          bg=bg, fg=fg, activebackground=fg,
                          activeforeground="white" if alert else self.c_bg,
                          font=("Courier", 10, "bold"), height=2,
                          state="disabled", relief="flat")
            b.grid(row=0, column=col, padx=4, sticky="ew")
            return b

        self.btn_install            = _ctrl_btn(0, "⚡ INSTALAR PACK COMPLETO", self.install_package)
        self.btn_install_selected   = _ctrl_btn(1, "🖼️ GUARDAR SELECCIÓN",    self.install_selected_images)
        self.btn_uninstall_selected = _ctrl_btn(2, "🗑️ ELIMINAR SELECCIÓN",   self.uninstall_selected_images, alert=True)
        self.btn_uninstall          = _ctrl_btn(3, "❌ ELIMINAR PACK",         self.uninstall_package, alert=True)

        self.progress_frame = tk.Frame(self.main_area, bg=self.c_bg)
        self.progress_label = tk.Label(self.progress_frame, text="",
                                       fg=self.c_neon, bg=self.c_bg,
                                       font=("Courier", 9, "bold"))
        self.progress_label.pack(anchor="w", padx=2)
        self.progress_bar = ttk.Progressbar(self.progress_frame, mode="determinate",
                                            length=400, style="Custom.Horizontal.TProgressbar")
        self.progress_bar.pack(fill="x", padx=2, pady=(4, 0))
        self._update_ttk_style()

        self.status_label = tk.Label(self.main_area,
                                     text=f"Lynds Wallpapers Installer  —  modo {DE_LABEL}",
                                     fg=self.c_neon, bg=self.c_bg,
                                     font=("Courier", 10, "bold"))
        self.status_label.pack(side="bottom", fill="x", pady=4)

    def _update_ttk_style(self):
        style = ttk.Style()
        try:
            style.configure("Custom.Horizontal.TProgressbar",
                            background=self.c_neon,
                            troughcolor="#050705",
                            bordercolor=self.c_neon_dim)
        except Exception:
            pass

    # ══════════════════════════════════════════════════════════════════════════
    # SCROLL
    # ══════════════════════════════════════════════════════════════════════════
    def _on_vertical_mousewheel(self, event):
        if event.num == 4:
            self.package_canvas.yview_scroll(-1, "units")
        elif event.num == 5:
            self.package_canvas.yview_scroll(1, "units")
        else:
            self.package_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_horizontal_mousewheel(self, event):
        if event.num == 4:
            delta = -1
        elif event.num == 5:
            delta = 1
        else:
            delta = -1 * (event.delta / 120) if event.delta else 0
        self.thumb_canvas.xview_scroll(int(delta), "units")

    # ══════════════════════════════════════════════════════════════════════════
    # GITHUB — manejo de errores
    # ══════════════════════════════════════════════════════════════════════════
    def _github_get(self, url: str):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Lynds-Exec"})
            with urllib.request.urlopen(req) as res:
                return res.read().decode("utf-8"), None
        except urllib.error.HTTPError as e:
            headers = e.headers or {}
            remaining = headers.get("X-RateLimit-Remaining")
            reset     = headers.get("X-RateLimit-Reset")
            if e.code in (403, 429) and remaining == "0":
                wait_txt = ""
                if reset:
                    try:
                        import time
                        secs = max(0, int(reset) - int(time.time()))
                        wait_txt = f" Se renueva en ~{max(1, secs // 60)} min."
                    except Exception:
                        pass
                return None, f"⚠ Límite de peticiones de GitHub alcanzado.{wait_txt}"
            if e.code == 404:
                return None, (f"⚠ Repositorio no accesible (404).\n"
                              f"Verifica que {GITHUB_USER}/{GITHUB_REPO} existe y es público.")
            return None, f"⚠ Error HTTP {e.code} al contactar con GitHub."
        except urllib.error.URLError as e:
            return None, f"⚠ Sin conexión con GitHub: {e.reason}"
        except Exception as e:
            return None, f"⚠ Error de red: {e}"

    def _discover_local_branches(self):
        local = set()
        # En modo no plano (KDE), las ramas instaladas se detectan por subcarpeta.
        if not FLAT_MODE and os.path.exists(INSTALL_BASE):
            local.update(d for d in os.listdir(INSTALL_BASE)
                         if os.path.isdir(os.path.join(INSTALL_BASE, d))
                         and d != "Individual")
        # En ambos modos, la caché guarda subcarpetas por rama.
        if os.path.exists(CACHE_BASE):
            local.update(d for d in os.listdir(CACHE_BASE)
                         if os.path.isdir(os.path.join(CACHE_BASE, d)))
        return sorted(local)

    def _render_github_error(self, message: str):
        for w in self.scroll_frame.winfo_children():
            w.destroy()
        lbl = tk.Label(self.scroll_frame, text=message, fg=self.c_alert, bg=self.c_side,
                       font=("Courier", 9), wraplength=260, justify="left",
                       padx=10, pady=10)
        lbl.pack(fill="x", pady=(10, 6))
        retry = tk.Button(self.scroll_frame, text="↻ REINTENTAR",
                          command=self.refresh_data,
                          bg=self.c_btn, fg=self.c_neon,
                          activebackground=self.c_neon, activeforeground=self.c_bg,
                          font=("Courier", 9, "bold"), relief="flat")
        retry.pack(fill="x", padx=10, pady=(0, 10))
        self._update_scroll_region()

    # ══════════════════════════════════════════════════════════════════════════
    # REFRESH / RECOMENDADOS / NOVEDADES
    # ══════════════════════════════════════════════════════════════════════════
    def refresh_data(self):
        if self.offline_mode:
            self.lbl_news_box.config(text="• Modo Offline\n• Funciones limitadas", fg=self.c_alert)
            for w in self.rec_list_frame.winfo_children():
                w.destroy()
            tk.Label(self.rec_list_frame, text="No disponible offline",
                     fg=self.c_alert, bg=self.c_side,
                     font=("Courier", 9, "italic")).pack(fill="x", padx=5)
            self._offline_load_metadata()
        else:
            threading.Thread(target=self._fetch_recommendations_thread, daemon=True).start()
            threading.Thread(target=self._fetch_news_thread, daemon=True).start()
        threading.Thread(target=self._fetch_branches_thread, daemon=True).start()

    def _offline_load_metadata(self):
        try:
            if os.path.exists(CACHE_NOVEDADES):
                with open(CACHE_NOVEDADES, "r", encoding="utf-8") as f:
                    text = f.read()
                self.lbl_news_box.config(text=text, fg="#a1a1aa")
        except Exception:
            pass
        try:
            if os.path.exists(CACHE_RECOMENDACIONES):
                with open(CACHE_RECOMENDACIONES, "r", encoding="utf-8") as f:
                    lines = [l.strip() for l in f.read().split("\n") if l.strip()]
                self._render_recommendations(lines)
        except Exception:
            pass

    def _fetch_news_thread(self):
        text, err = self._github_get(RAW_NOVEDADES)
        if err:
            try:
                if os.path.exists(CACHE_NOVEDADES):
                    with open(CACHE_NOVEDADES, "r", encoding="utf-8") as f:
                        text = f.read()
                    self.after(0, lambda: self.lbl_news_box.config(text=text, fg="#a1a1aa"))
            except Exception:
                pass
            return
        try:
            os.makedirs(os.path.dirname(CACHE_NOVEDADES), exist_ok=True)
            with open(CACHE_NOVEDADES, "w", encoding="utf-8") as f:
                f.write(text)
        except Exception:
            pass
        self.after(0, lambda: self.lbl_news_box.config(text=text, fg=self.c_neon))

    def _fetch_recommendations_thread(self):
        text, err = self._github_get(RAW_RECOMENDACIONES)
        if err:
            try:
                if os.path.exists(CACHE_RECOMENDACIONES):
                    with open(CACHE_RECOMENDACIONES, "r", encoding="utf-8") as f:
                        lines = [l.strip() for l in f.read().split("\n") if l.strip()]
                    self.after(0, lambda: self._render_recommendations(lines))
                else:
                    self.after(0, lambda: self._render_recommendations(["Sin-Vida", "Cosmos-Legendario"]))
            except Exception:
                self.after(0, lambda: self._render_recommendations(["Sin-Vida", "Cosmos-Legendario"]))
            return
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        try:
            os.makedirs(os.path.dirname(CACHE_RECOMENDACIONES), exist_ok=True)
            with open(CACHE_RECOMENDACIONES, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
        except Exception:
            pass
        self.after(0, lambda: self._render_recommendations(lines))

    def _render_recommendations(self, lines):
        for w in self.rec_list_frame.winfo_children():
            w.destroy()
        for item in lines:
            clean = item.replace("-", " ")
            tk.Button(self.rec_list_frame, text=f"🔥 {clean.upper()}",
                      bg="#050705", fg=self.c_neon,
                      font=("Courier", 10, "bold"), anchor="w", padx=12, pady=4,
                      activebackground=self.c_neon, activeforeground=self.c_bg,
                      relief="flat",
                      command=lambda name=item: self.select_branch(name)).pack(
                          fill="x", padx=5, pady=2)

    # ══════════════════════════════════════════════════════════════════════════
    # RAMAS
    # ══════════════════════════════════════════════════════════════════════════
    def _fetch_branches_thread(self):
        if self.offline_mode:
            self.all_branches = self._discover_local_branches()
            self.after(0, lambda: self._render_list(self.all_branches))
            return
        text, err = self._github_get(API_BRANCHES)
        if err:
            local = self._discover_local_branches()
            if local:
                self.all_branches = local
                self.after(0, lambda: self._render_list(self.all_branches))
                self.after(0, lambda: self.status_label.config(
                    text=f"{err.splitlines()[0]} Usando caché local."))
            else:
                self.after(0, lambda: self._render_github_error(err))
            return
        try:
            data = json.loads(text)
            self.all_branches = [b["name"] for b in data
                                 if b["name"] not in ("main", "master")]
            self.after(0, lambda: self._render_list(self.all_branches))
        except Exception as e:
            self.after(0, lambda: self._render_github_error(f"⚠ Respuesta inválida: {e}"))

    def filter_branches(self, *args):
        q = self.search_var.get().lower().strip()
        if not q or q == "buscar paquete...":
            filtered = self.all_branches
        else:
            filtered = [b for b in self.all_branches
                        if q in b.lower() or q in b.replace("-", " ").lower()]
        self._render_list(filtered)

    def _render_list(self, branches):
        for w in self.scroll_frame.winfo_children():
            w.destroy()
        if not branches:
            tk.Label(self.scroll_frame,
                     text="Sin resultados" if not self.offline_mode else "Ningún paquete local",
                     fg=self.c_alert, bg=self.c_side,
                     font=("Courier", 10, "italic")).pack(pady=10)
            self._update_scroll_region()
            return
        for b in sorted(branches):
            clean = b.replace("-", " ")
            btn = tk.Button(self.scroll_frame, text=f"• {clean}",
                            bg=self.c_btn, fg=self.c_text,
                            font=("Courier", 11, "bold"), anchor="w", padx=15, pady=6,
                            activebackground=self.c_neon, activeforeground=self.c_bg,
                            relief="flat",
                            command=lambda name=b: self.select_branch(name))
            btn.pack(fill="x", padx=8, pady=3)
            btn.bind("<MouseWheel>", self._on_vertical_mousewheel)
            btn.bind("<Button-4>", self._on_vertical_mousewheel)
            btn.bind("<Button-5>", self._on_vertical_mousewheel)
        self.after(10, self._update_scroll_region)

    def _update_scroll_region(self):
        self.package_canvas.update_idletasks()
        self.package_canvas.itemconfig(self.package_canvas_window,
                                       height=self.scroll_frame.winfo_reqheight())
        self.package_canvas.configure(scrollregion=self.package_canvas.bbox("all"))
        self.package_canvas.yview_moveto(0)

    # ══════════════════════════════════════════════════════════════════════════
    # GALERÍA DE UN PACK
    # ══════════════════════════════════════════════════════════════════════════
    def select_branch(self, branch):
        self.current_session_id = str(uuid.uuid4())
        self.selected_branch = branch
        clean = branch.replace("-", " ")
        self.title_label.config(text=f"PACK: {clean.upper()}")

        if self.offline_mode:
            self.btn_install.config(state="disabled", text="❌ SIN CONEXIÓN")
        else:
            self.btn_install.config(state="normal", text="⚡ INSTALAR PACK COMPLETO")

        self.btn_install_selected.config(state="disabled", text="🖼️ GUARDAR SELECCIÓN")
        self.btn_uninstall_selected.config(state="disabled", text="🗑️ ELIMINAR SELECCIÓN")
        self._update_uninstall_button_status(branch)

        for w in self.thumbs_frame.winfo_children():
            w.destroy()
        self.thumb_canvas.xview_moveto(0)

        self.selected_files.clear()
        self.image_order.clear()
        self.last_selected = None
        self.preview_img = None
        self.thumb_btns.clear()

        self.preview_label.config(image="", text="⚙️ Procesando imágenes...")
        threading.Thread(target=self._load_branch_gallery_thread,
                         args=(branch, self.current_session_id), daemon=True).start()

    def _update_uninstall_button_status(self, branch):
        """Activa/desactiva el botón de eliminar pack según el modo y lo instalado."""
        if FLAT_MODE:
            # En modo plano no hay subcarpeta por pack: comprobamos si alguno
            # de los ficheros de la rama está ya en INSTALL_BASE.
            if self.offline_mode or branch not in self.session_raw:
                self.btn_uninstall.config(state="disabled", text="NO INSTALADO",
                                          bg=self.c_alert_bg)
                return
            installed = any(
                os.path.exists(os.path.join(INSTALL_BASE, fname))
                for fname in self.session_raw[branch]
            )
            if installed:
                self.btn_uninstall.config(state="normal", text="❌ ELIMINAR PACK",
                                          bg="#451a1a")
            else:
                self.btn_uninstall.config(state="disabled", text="NO INSTALADO",
                                          bg=self.c_alert_bg)
        else:
            dest = os.path.join(INSTALL_BASE, branch)
            if os.path.exists(dest):
                self.btn_uninstall.config(state="normal", text="❌ ELIMINAR PACK",
                                          bg="#451a1a")
            else:
                self.btn_uninstall.config(state="disabled", text="NO INSTALADO",
                                          bg=self.c_alert_bg)

    def _invalidate_branch_cache(self, branch):
        self.session_thumbs.pop(branch, None)
        self.session_raw.pop(branch, None)

    # ── Helper: comprobar si un fichero concreto está ya instalado ──────────
    def _is_file_installed(self, branch: str, file_name: str) -> bool:
        if FLAT_MODE:
            return os.path.exists(os.path.join(INSTALL_BASE, file_name))
        return (os.path.exists(os.path.join(INSTALL_BASE, branch, file_name))
                or os.path.exists(os.path.join(INSTALL_BASE, "Individual", file_name)))

    def _load_branch_gallery_thread(self, branch, session_id):
        branch_cache_dir = os.path.join(CACHE_BASE, branch)
        os.makedirs(branch_cache_dir, exist_ok=True)
        image_files = []

        if self.offline_mode:
            found = set()
            if os.path.exists(branch_cache_dir):
                for f in os.listdir(branch_cache_dir):
                    if f.lower().endswith(IMAGE_EXTS):
                        found.add(f)
            # En modo no plano también escaneamos la subcarpeta instalada del pack
            if not FLAT_MODE:
                installed_dir = os.path.join(INSTALL_BASE, branch)
                if os.path.exists(installed_dir):
                    for f in os.listdir(installed_dir):
                        if f.lower().endswith(IMAGE_EXTS):
                            found.add(f)
            for f in found:
                image_files.append({"name": f})
            if not image_files:
                self.after(0, lambda: self.preview_label.config(
                    text="[ NO HAY DATOS EN CACHÉ PARA ESTE PACK ]")
                    if self.current_session_id == session_id else None)
                return
        else:
            url = API_CONTENTS.format(branch=branch)
            text, err = self._github_get(url)
            if err:
                if self.current_session_id == session_id:
                    self.after(0, lambda: self.preview_label.config(
                        text=f"[ ERROR AL CARGAR LA GALERÍA ]\n{err}"))
                return
            try:
                files_list = json.loads(text)
                image_files = [f for f in files_list
                               if f.get("type") == "file"
                               and f.get("name", "").lower().endswith(IMAGE_EXTS)]
            except Exception as e:
                if self.current_session_id == session_id:
                    self.after(0, lambda: self.preview_label.config(
                        text=f"[ RESPUESTA INVÁLIDA ]: {e}"))
                return

        for img_meta in image_files:
            if self.current_session_id != session_id:
                return
            file_name = img_meta.get("name")
            cache_file = os.path.join(branch_cache_dir, file_name)

            if branch in self.session_thumbs and file_name in self.session_thumbs[branch]:
                self.after(0, lambda f=file_name, s=session_id, b=branch:
                           self._render_single_from_ram(f, s, b))
                continue

            raw_bytes = None
            from_cache = False

            if self.offline_mode:
                installed_file = (
                    os.path.join(INSTALL_BASE, file_name) if FLAT_MODE
                    else os.path.join(INSTALL_BASE, branch, file_name)
                )
                if os.path.exists(installed_file):
                    with open(installed_file, "rb") as f:
                        raw_bytes = f.read()
                elif os.path.exists(cache_file):
                    with open(cache_file, "rb") as f:
                        raw_bytes = f.read()
                    from_cache = True
            else:
                download_url = img_meta.get("download_url")
                try:
                    req_img = urllib.request.Request(download_url,
                                                     headers={"User-Agent": "Lynds-Exec"})
                    with urllib.request.urlopen(req_img) as response:
                        raw_bytes = response.read()
                    if not os.path.exists(cache_file):
                        pil_img = Image.open(io.BytesIO(raw_bytes))
                        pil_img.thumbnail((640, 360), Image.Resampling.LANCZOS)
                        buf = io.BytesIO()
                        pil_img.convert("RGB").save(buf, format="JPEG", quality=85)
                        with open(cache_file, "wb") as f:
                            f.write(buf.getvalue())
                except Exception as e:
                    print(f"Error descargando {file_name}: {e}")

            if raw_bytes and self.current_session_id == session_id:
                self.after(0, lambda f=file_name, r=raw_bytes, s=session_id,
                           c=from_cache, b=branch:
                           self._add_thumbnail_to_ui(f, r, s, c, b))

    def _render_single_from_ram(self, file_name, session_id, branch):
        if self.current_session_id != session_id:
            return
        thumb_img = self.session_thumbs[branch][file_name]
        self._create_thumb_button(branch, file_name, thumb_img)
        if self.preview_img is None:
            self.handle_thumb_click(file_name, "single")
        if self.preview_label.cget("text") == "⚙️ Procesando imágenes...":
            self.preview_label.config(text="")

    def _add_thumbnail_to_ui(self, file_name, raw_bytes, session_id, from_cache, branch):
        if self.current_session_id != session_id:
            return
        try:
            self.session_raw.setdefault(branch, {})[file_name] = raw_bytes
            self.session_thumbs.setdefault(branch, {})

            pil_img = Image.open(io.BytesIO(raw_bytes))
            pil_img.thumbnail((110, 65), Image.Resampling.LANCZOS)

            if self._is_file_installed(branch, file_name):
                draw = ImageDraw.Draw(pil_img)
                w, h = pil_img.size
                draw.ellipse((w - 18, h - 18, w - 4, h - 4),
                             fill=self.c_neon, outline="#050705")
                draw.line([(w - 14, h - 11), (w - 12, h - 8), (w - 7, h - 14)],
                          fill="#0a0c0a", width=2)

            thumb_img = ImageTk.PhotoImage(pil_img)
            self.session_thumbs[branch][file_name] = thumb_img
            self._create_thumb_button(branch, file_name, thumb_img)

            if self.preview_img is None:
                self.handle_thumb_click(file_name, "single")
        except Exception as e:
            print(f"Error en miniatura {file_name}: {e}")

    def _create_thumb_button(self, branch, file_name, thumb_img):
        btn = tk.Button(self.thumbs_frame, image=thumb_img,
                        bg=self.c_side, activebackground=self.c_neon,
                        relief="flat", bd=0,
                        highlightbackground=self.c_neon_dim, highlightthickness=1)
        btn.bind("<Button-1>", lambda e, f=file_name: self.handle_thumb_click(f, "single"))
        btn.bind("<Shift-Button-1>", lambda e, f=file_name: self.handle_thumb_click(f, "range"))
        btn.bind("<Control-Button-1>", lambda e, f=file_name: self.handle_thumb_click(f, "toggle"))
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            btn.bind(ev, self._on_horizontal_mousewheel)
        btn.pack(side="left", padx=5, pady=3)
        self.thumb_btns[file_name] = btn
        if file_name not in self.image_order:
            self.image_order.append(file_name)
        self.thumb_canvas.configure(scrollregion=self.thumb_canvas.bbox("all"))
        if self.preview_label.cget("text") == "⚙️ Procesando imágenes...":
            self.preview_label.config(text="")

    # ── Selección de miniaturas ──────────────────────────────────────────────
    def handle_thumb_click(self, file_name, mode):
        if mode == "single":
            self.selected_files = {file_name}
            self.last_selected = file_name
        elif mode == "toggle":
            if file_name in self.selected_files:
                self.selected_files.remove(file_name)
            else:
                self.selected_files.add(file_name)
            self.last_selected = file_name
        elif mode == "range":
            if self.last_selected is None:
                self.selected_files = {file_name}
            else:
                try:
                    i1 = self.image_order.index(self.last_selected)
                    i2 = self.image_order.index(file_name)
                    start, end = min(i1, i2), max(i1, i2)
                    self.selected_files = set(self.image_order[start:end + 1])
                except ValueError:
                    self.selected_files = {file_name}
            self.last_selected = file_name

        self.update_selection_ui()
        if self.selected_files:
            self.display_full_preview(file_name)
        else:
            self.preview_label.config(image="", text="[ SELECCIÓN VACÍA ]")

    def update_selection_ui(self):
        for fname, btn in self.thumb_btns.items():
            if fname in self.selected_files:
                btn.config(bg=self.c_neon, highlightbackground=self.c_neon)
            else:
                btn.config(bg=self.c_side, highlightbackground=self.c_neon_dim)

        count = len(self.selected_files)
        if count > 0:
            if self.offline_mode:
                self.btn_install_selected.config(state="disabled",
                                                 text=f"❌ OFFLINE ({count})")
            else:
                self.btn_install_selected.config(state="normal",
                                                 text=f"🖼️ GUARDAR SELECCIÓN ({count})")
            self.btn_uninstall_selected.config(state="normal",
                                               text=f"🗑️ ELIMINAR SELECCIÓN ({count})")
        else:
            self.btn_install_selected.config(state="disabled", text="🖼️ GUARDAR SELECCIÓN")
            self.btn_uninstall_selected.config(state="disabled", text="🗑️ ELIMINAR SELECCIÓN")

    def display_full_preview(self, file_name):
        try:
            branch = self.selected_branch
            raw_bytes = self.session_raw.get(branch, {}).get(file_name)
            if not raw_bytes:
                return
            pil_img = Image.open(io.BytesIO(raw_bytes))
            w, h = pil_img.size
            ratio = min(640 / w, 360 / h)
            pil_img = pil_img.resize((int(w * ratio), int(h * ratio)),
                                     Image.Resampling.LANCZOS)
            self.preview_img = ImageTk.PhotoImage(pil_img)
            self.preview_label.config(image=self.preview_img, text="")
            self.preview_neon_border.config(highlightbackground=self.c_neon)
            name_no_ext = os.path.splitext(file_name)[0]
            self.status_label.config(text=f"Viendo: {name_no_ext} ({w}x{h} px)")
        except Exception as e:
            self.preview_label.config(text=f"[ ERROR AL CARGAR IMAGEN ]: {e}")

    # ══════════════════════════════════════════════════════════════════════════
    # INSTALAR / DESINSTALAR — comportamiento según FLAT_MODE
    # ══════════════════════════════════════════════════════════════════════════
    def install_selected_images(self):
        branch = self.selected_branch
        if not branch or not self.selected_files or self.offline_mode:
            return
        try:
            if FLAT_MODE:
                dest_dir = INSTALL_BASE
            else:
                dest_dir = os.path.join(INSTALL_BASE, "Individual")
            os.makedirs(dest_dir, exist_ok=True)

            count = 0
            for file_name in self.selected_files:
                raw_bytes = self.session_raw.get(branch, {}).get(file_name)
                if raw_bytes:
                    with open(os.path.join(dest_dir, file_name), "wb") as f:
                        f.write(raw_bytes)
                    count += 1
            self.status_label.config(text=f"ÉXITO: {count} imagen(es) guardada(s).")
            self._invalidate_branch_cache(branch)
            self.select_branch(branch)
        except Exception as e:
            self.status_label.config(text=f"ERROR AL GUARDAR IMÁGENES: {e}")

    def uninstall_selected_images(self):
        branch = self.selected_branch
        if not branch or not self.selected_files:
            return
        count = 0
        for file_name in self.selected_files:
            if FLAT_MODE:
                paths = [os.path.join(INSTALL_BASE, file_name)]
            else:
                paths = [os.path.join(INSTALL_BASE, branch, file_name),
                         os.path.join(INSTALL_BASE, "Individual", file_name)]
            for path in paths:
                if os.path.exists(path):
                    try:
                        os.remove(path)
                        count += 1
                    except Exception:
                        pass

        if not FLAT_MODE:
            branch_dir = os.path.join(INSTALL_BASE, branch)
            if os.path.exists(branch_dir) and not os.listdir(branch_dir):
                shutil.rmtree(branch_dir, ignore_errors=True)

        self.status_label.config(text=f"ELIMINADAS: {count} imagen(es) del disco.")
        self._update_uninstall_button_status(branch)
        self._invalidate_branch_cache(branch)
        self.select_branch(branch)

    def install_package(self):
        branch = self.selected_branch
        if not branch or self.offline_mode:
            return
        clean = branch.replace("-", " ")
        self.status_label.config(text=f"Descargando pack: {clean.upper()}...")
        self.is_downloading = True
        self.show_progress_bar()
        threading.Thread(target=self._download_task, args=(branch,), daemon=True).start()

    def show_progress_bar(self):
        self.progress_frame.pack(fill="x", pady=8)
        self.progress_bar["value"] = 0
        self.progress_label.config(text="Descargando... 0%")

    def hide_progress_bar(self):
        self.progress_frame.pack_forget()

    def update_progress(self, value, max_value):
        if max_value > 0:
            pct = int((value / max_value) * 100)
            self.progress_bar["value"] = pct
            self.progress_label.config(text=f"Descargando... {pct}%")

    def _download_task(self, branch):
        url = ZIP_URL.format(user=GITHUB_USER, repo=GITHUB_REPO, branch=branch)
        dest = os.path.join(INSTALL_BASE, branch)
        try:
            os.makedirs(INSTALL_BASE, exist_ok=True)
            with tempfile.TemporaryDirectory() as tmp:
                zip_path = os.path.join(tmp, "pack.zip")
                req = urllib.request.Request(url, headers={"User-Agent": "Lynds-Exec"})
                with urllib.request.urlopen(req) as response:
                    total = int(response.headers.get("Content-Length", 0) or 0)
                    got = 0
                    with open(zip_path, "wb") as out:
                        while True:
                            chunk = response.read(8192)
                            if not chunk:
                                break
                            out.write(chunk)
                            got += len(chunk)
                            if total > 0:
                                self.after(0, lambda d=got, t=total:
                                           self.update_progress(d, t))
                self.after(0, lambda: self.progress_label.config(text="Extrayendo... 100%"))

                with zipfile.ZipFile(zip_path) as zf:
                    zf.extractall(tmp)
                    extracted = os.path.join(tmp, f"{GITHUB_REPO}-{branch}")
                    if not os.path.exists(extracted):
                        dirs = [d for d in os.listdir(tmp)
                                if os.path.isdir(os.path.join(tmp, d))]
                        if dirs:
                            extracted = os.path.join(tmp, dirs[0])

                    if os.path.exists(extracted):
                        if FLAT_MODE:
                            # GNOME: aplanar todos los ficheros en INSTALL_BASE
                            for fname in os.listdir(extracted):
                                if fname.lower() in META_FILES:
                                    continue
                                src = os.path.join(extracted, fname)
                                if os.path.isfile(src):
                                    shutil.copy2(src, os.path.join(INSTALL_BASE, fname))
                        else:
                            # KDE: subcarpeta por pack
                            if os.path.exists(dest):
                                shutil.rmtree(dest)
                            shutil.move(extracted, dest)

            self.after(0, lambda: self._on_install_complete(branch))
        except urllib.error.HTTPError as e:
            self.after(0, lambda: self.status_label.config(
                text=f"ERROR {e.code} AL DESCARGAR EL PACK."))
            self.after(0, self.hide_progress_bar)
        except Exception as e:
            self.after(0, lambda: self.status_label.config(text=f"ERROR EN DESCARGA: {e}"))
            self.after(0, self.hide_progress_bar)
        finally:
            self.is_downloading = False

    def _on_install_complete(self, branch):
        clean = branch.replace("-", " ")
        self.hide_progress_bar()
        self.status_label.config(text=f"ÉXITO: Pack '{clean.upper()}' instalado.")
        if self.selected_branch == branch:
            self._update_uninstall_button_status(branch)
            self._invalidate_branch_cache(branch)
            self.select_branch(branch)

    def uninstall_package(self):
        branch = self.selected_branch
        if not branch:
            return
        clean = branch.replace("-", " ")

        if FLAT_MODE:
            # GNOME: no hay subcarpeta del pack; usamos los nombres del pack cargado
            if branch not in self.session_raw:
                self.status_label.config(
                    text="Carga el pack primero en pantalla para poder eliminarlo.")
                return
            count = 0
            for file_name in list(self.session_raw[branch].keys()):
                path = os.path.join(INSTALL_BASE, file_name)
                if os.path.exists(path):
                    try:
                        os.remove(path)
                        count += 1
                    except Exception:
                        pass
            self.status_label.config(
                text=f"ELIMINADO: {count} archivo(s) del pack '{clean.upper()}'.")
            self._update_uninstall_button_status(branch)
            self._invalidate_branch_cache(branch)
            self.select_branch(branch)
        else:
            dest = os.path.join(INSTALL_BASE, branch)
            if os.path.exists(dest):
                try:
                    shutil.rmtree(dest)
                    self.status_label.config(
                        text=f"ELIMINADO: Pack '{clean.upper()}' borrado del disco.")
                    self._update_uninstall_button_status(branch)
                    self._invalidate_branch_cache(branch)
                    self.select_branch(branch)
                except Exception as e:
                    self.status_label.config(text=f"ERROR AL ELIMINAR: {e}")
            else:
                self.status_label.config(text="El pack no está instalado.")

    # ══════════════════════════════════════════════════════════════════════════
    # CACHÉ
    # ══════════════════════════════════════════════════════════════════════════
    def clear_cache(self):
        try:
            if os.path.exists(CACHE_BASE):
                shutil.rmtree(CACHE_BASE)
                os.makedirs(CACHE_BASE, exist_ok=True)
            self.session_raw.clear()
            self.session_thumbs.clear()
            self.status_label.config(text="✅ CACHÉ LIMPIADO CORRECTAMENTE")
        except Exception as e:
            self.status_label.config(text=f"❌ ERROR AL LIMPIAR CACHÉ: {e}")

    # ══════════════════════════════════════════════════════════════════════════
    # FILOSOFÍA / AUTORES / GPL
    # ══════════════════════════════════════════════════════════════════════════
    def _show_text_window(self, title: str, content: str):
        win = tk.Toplevel(self)
        win.title(title)
        win.configure(bg=self.c_bg)
        win.geometry("720x620")
        win.transient(self)

        header = tk.Frame(win, bg=self.c_bg)
        header.pack(fill="x", padx=20, pady=15)
        tk.Label(header, text=title, bg=self.c_bg, fg=self.c_neon,
                 font=("Courier", 14, "bold")).pack(side="left")
        tk.Button(header, text="✕", command=win.destroy,
                  bg=self.c_alert_bg, fg=self.c_alert,
                  font=("Courier", 10, "bold"), relief="flat",
                  activebackground=self.c_alert, activeforeground="white",
                  padx=10, pady=4).pack(side="right")

        box = tk.Frame(win, bg=self.c_bg,
                       highlightbackground=self.c_neon_dim, highlightthickness=1)
        box.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        txt = tk.Text(box, bg="#050705", fg=self.c_text,
                      font=("Courier", 10), wrap="word", relief="flat",
                      padx=15, pady=15, insertbackground=self.c_neon, bd=0)
        txt.pack(side="left", fill="both", expand=True)
        sb = tk.Scrollbar(box, command=txt.yview,
                          bg=self.c_side, troughcolor="#050705")
        sb.pack(side="right", fill="y")
        txt.config(yscrollcommand=sb.set)
        txt.insert("1.0", content)
        txt.config(state="disabled")

    def show_philosophy(self):
        self._show_text_window("📖 Filosofía — Lynds Wallpapers", PHILOSOPHY_TEXT)

    def show_authors(self):
        self._show_text_window("👥 Autores y licencia — Lynds Wallpapers", AUTHORS_TEXT)

    def show_gpl(self):
        for path in GPL_CANDIDATES:
            if os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8", errors="replace") as f:
                        text = f.read()
                    self._show_text_window("⚖️ GNU General Public License v3", text)
                    return
                except Exception:
                    continue
        messagebox.showinfo(
            "GPL v3 no encontrada",
            "No se encontró el archivo de la GPL v3 en las rutas habituales "
            "del sistema.\n\nPuedes consultarla online en:\n"
            "https://www.gnu.org/licenses/gpl-3.0.html",
            parent=self,
        )

    # ══════════════════════════════════════════════════════════════════════════
    # TEMA — cambio de color en vivo
    # ══════════════════════════════════════════════════════════════════════════
    def _walk_widgets(self, widget):
        yield widget
        try:
            children = widget.winfo_children()
        except Exception:
            children = []
        for child in children:
            yield from self._walk_widgets(child)

    def _apply_theme(self, color_map: dict):
        COLOR_PROPS = (
            "bg", "fg",
            "activebackground", "activeforeground",
            "highlightbackground", "highlightcolor",
            "insertbackground", "selectbackground", "selectforeground",
            "troughcolor",
            "disabledbackground", "disabledforeground",
            "readonlybackground",
        )
        for widget in self._walk_widgets(self):
            for prop in COLOR_PROPS:
                try:
                    current = str(widget.cget(prop))
                    if current in color_map and color_map[current] != current:
                        widget.configure(**{prop: color_map[current]})
                except Exception:
                    pass
        self._update_ttk_style()

    def _refresh_thumbnails_theme(self):
        branch = self.selected_branch
        if not branch or branch not in self.session_raw:
            return
        for w in self.thumbs_frame.winfo_children():
            w.destroy()
        self.thumb_btns.clear()
        for file_name in list(self.image_order):
            raw = self.session_raw[branch].get(file_name)
            if raw is None:
                continue
            try:
                pil_img = Image.open(io.BytesIO(raw))
                pil_img.thumbnail((110, 65), Image.Resampling.LANCZOS)
                if self._is_file_installed(branch, file_name):
                    draw = ImageDraw.Draw(pil_img)
                    w_, h_ = pil_img.size
                    draw.ellipse((w_ - 18, h_ - 18, w_ - 4, h_ - 4),
                                 fill=self.c_neon, outline="#050705")
                    draw.line([(w_ - 14, h_ - 11), (w_ - 12, h_ - 8), (w_ - 7, h_ - 14)],
                              fill="#0a0c0a", width=2)
                thumb_img = ImageTk.PhotoImage(pil_img)
                self.session_thumbs.setdefault(branch, {})[file_name] = thumb_img
                self._create_thumb_button(branch, file_name, thumb_img)
            except Exception:
                continue
        self.update_selection_ui()

    def change_color(self):
        picked = colorchooser.askcolor(initialcolor=self.c_neon,
                                        title="Color de acento")[1]
        if not picked:
            return
        try:
            new_color = normalize_hex(picked)
        except Exception as e:
            messagebox.showerror("Color inválido", str(e), parent=self)
            return

        old_neon     = self.c_neon
        old_neon_dim = self.c_neon_dim
        old_btn      = self.c_btn

        self.c_neon     = new_color
        self.c_neon_dim = darken(self.c_neon, 0.50, 10)
        self.c_btn      = darken(self.c_neon, 0.20, 15)

        color_map = {}
        if old_neon != self.c_neon:
            color_map[old_neon] = self.c_neon
        if old_neon_dim != self.c_neon_dim:
            color_map[old_neon_dim] = self.c_neon_dim
        if old_btn != self.c_btn:
            color_map[old_btn] = self.c_btn

        if color_map:
            self._apply_theme(color_map)
            self._refresh_thumbnails_theme()

        try:
            if self.preview_img is not None:
                self.preview_neon_border.config(highlightbackground=self.c_neon)
        except Exception:
            pass

        self.user_config.set(CONFIG_SECTION, CONFIG_COLOR_KEY, f'"{self.c_neon}"')
        save_config(self.user_config)

        self.status_label.config(text=f"Color de acento: {self.c_neon}")


if __name__ == "__main__":
    app = LyndsExecutive()
    app.mainloop()
