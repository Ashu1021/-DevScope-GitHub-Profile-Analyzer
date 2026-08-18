import os
import sys
import io
import threading
import urllib.request
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Any, List, Optional
from PIL import Image, ImageTk

import pandas as pd
from github_api import GitHubAPI
from data_manager import DataManager, format_number, calculate_account_age

# DevScope Design Tokens (from DESIGN.md)
COLOR_BG = "#0e1323"
COLOR_SURFACE_LOW = "#161b2b"
COLOR_SURFACE_CONTAINER = "#1a1f30"
COLOR_SURFACE_HIGH = "#25293a"
COLOR_SURFACE_HIGHEST = "#2f3446"
COLOR_PRIMARY = "#adc6ff"
COLOR_PRIMARY_CONTAINER = "#4d8eff"
COLOR_SECONDARY = "#d0bcff"
COLOR_SECONDARY_CONTAINER = "#571bc1"
COLOR_TERTIARY = "#4cd7f6"
COLOR_ON_SURFACE = "#dee1f9"
COLOR_ON_SURFACE_VARIANT = "#c2c6d6"
COLOR_OUTLINE = "#424754"
COLOR_BORDER_GLASS = "#ffffff"

FONT_INTER_TITLE = ("Segoe UI", 24, "bold")
FONT_INTER_SUBTITLE = ("Segoe UI", 14, "bold")
FONT_INTER_BODY = ("Segoe UI", 11)
FONT_INTER_SMALL = ("Segoe UI", 9)
FONT_GEIST_LABEL = ("Segoe UI", 10, "bold")
FONT_MONO_CODE = ("Consolas", 10)

class DevScopeUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("DevScope – GitHub Developer Profile Analyzer")
        self.root.geometry("1380x920")
        self.root.minsize(1100, 750)
        self.root.configure(bg=COLOR_BG)

        self.api = GitHubAPI()
        self.current_user_data: Optional[Dict[str, Any]] = None
        self.current_repos_data: Optional[List[Dict[str, Any]]] = None
        self.current_events_data: Optional[List[Dict[str, Any]]] = None
        self.avatar_image_tk = None

        # Animation state trackers
        self.is_loading = False
        self.loading_angle = 0
        self.badge_pulse_step = 0
        self.chart_anim_job = None
        self.active_count_anim_jobs = []

        self._setup_styles()
        self._build_layout()
        
        # Start hero badge pulse animation
        self._animate_hero_badge()

        # Load default demo state (octocat) on launch
        self.root.after(300, lambda: self.analyze_user("octocat"))

    def _setup_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            try:
                style.theme_use("default")
            except Exception:
                pass
        style.configure(".", background=COLOR_BG, foreground=COLOR_ON_SURFACE)
        style.configure("TFrame", background=COLOR_BG)
        style.configure("Glass.TFrame", background=COLOR_SURFACE_CONTAINER, relief="flat")
        style.configure("GlassHigh.TFrame", background=COLOR_SURFACE_HIGH, relief="flat")

    def _bind_hover_animation(self, widget: tk.Widget, normal_bg: str, hover_bg: str, normal_fg: str = None, hover_fg: str = None):
        """Binds smooth hover enter/leave animations for interactive controls."""
        def on_enter(e):
            widget.config(bg=hover_bg)
            if normal_fg and hover_fg:
                widget.config(fg=hover_fg)
        def on_leave(e):
            widget.config(bg=normal_bg)
            if normal_fg and hover_fg:
                widget.config(fg=normal_fg)
        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)

    def _animate_count_up(self, label: tk.Label, target_val: int, is_formatted: bool = True, prefix: str = "", suffix: str = "", steps: int = 15, delay_ms: int = 25):
        """Animates numbers counting up smoothly from 0 to target_val."""
        def update_step(current_step: int):
            if not label.winfo_exists():
                return
            progress = current_step / float(steps)
            # Smooth ease-out quad curve
            eased_progress = progress * (2 - progress)
            current_val = int(target_val * eased_progress)

            disp_text = format_number(current_val) if is_formatted else str(current_val)
            label.config(text=f"{prefix}{disp_text}{suffix}")

            if current_step < steps:
                job = self.root.after(delay_ms, lambda: update_step(current_step + 1))
                self.active_count_anim_jobs.append(job)
            else:
                final_disp = format_number(target_val) if is_formatted else str(target_val)
                label.config(text=f"{prefix}{final_disp}{suffix}")

        update_step(1)

    def _animate_hero_badge(self):
        """Infinite subtle color pulse animation on the hero badge."""
        if hasattr(self, 'badge_lbl') and self.badge_lbl.winfo_exists():
            colors = [COLOR_PRIMARY, COLOR_TERTIARY, "#d8e2ff", COLOR_TERTIARY]
            color = colors[self.badge_pulse_step % len(colors)]
            self.badge_lbl.config(fg=color)
            self.badge_pulse_step += 1
        self.root.after(800, self._animate_hero_badge)

    def _build_layout(self):
        # Master Canvas for scrollability
        self.main_canvas = tk.Canvas(self.root, bg=COLOR_BG, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=self.main_canvas.yview)
        self.scroll_content = tk.Frame(self.main_canvas, bg=COLOR_BG)

        self.scroll_content.bind(
            "<Configure>",
            lambda e: self.main_canvas.configure(scrollregion=self.main_canvas.bbox("all"))
        )
        self.canvas_window = self.main_canvas.create_window((0, 0), window=self.scroll_content, anchor="nw")
        
        self.main_canvas.bind("<Configure>", self._on_canvas_configure)
        self.main_canvas.configure(yscrollcommand=self.scrollbar.set)

        # Mouse wheel binding
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)

        self._build_header()
        
        # Pack Header sticky at top
        self.header_frame.pack(side="top", fill="x")
        self.header_frame.lift()
        
        self.scrollbar.pack(side="right", fill="y")
        self.main_canvas.pack(side="left", fill="both", expand=True)

        # Build Main Body Content inside scrollable frame
        self._build_hero_banner()
        self._build_dashboard_grid()
        self._build_footer()

        # Dual-Arc Loading Overlay Frame
        self.loading_overlay = tk.Frame(self.root, bg="#080d1d")
        self.loading_canvas = tk.Canvas(self.loading_overlay, width=130, height=130, bg="#080d1d", highlightthickness=0)
        self.loading_canvas.pack(expand=True)
        self.loading_lbl = tk.Label(self.loading_overlay, text="Analyzing Developer Metrics...", font=FONT_INTER_SUBTITLE, fg=COLOR_PRIMARY, bg="#080d1d")
        self.loading_lbl.pack(pady=10)

    def _on_canvas_configure(self, event):
        self.main_canvas.itemconfig(self.canvas_window, width=event.width)

    def _on_mousewheel(self, event):
        if not self.is_loading:
            self.main_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    # =========================================================================
    # HEADER COMPONENT
    # =========================================================================
    def _build_header(self):
        self.header_frame = tk.Frame(self.root, bg=COLOR_SURFACE_LOW, height=64, highlightbackground=COLOR_OUTLINE, highlightthickness=1)
        
        header_container = tk.Frame(self.header_frame, bg=COLOR_SURFACE_LOW)
        header_container.pack(fill="both", expand=True, padx=24, pady=10)

        # 1. Logo & Brand Title
        brand_frame = tk.Frame(header_container, bg=COLOR_SURFACE_LOW)
        brand_frame.pack(side="left", padx=(0, 20))

        logo_canvas = tk.Canvas(brand_frame, width=28, height=28, bg=COLOR_SURFACE_LOW, highlightthickness=0)
        logo_canvas.pack(side="left", padx=(0, 8))
        logo_canvas.create_polygon(14, 2, 26, 8, 26, 20, 14, 26, 2, 20, 2, 8, fill=COLOR_PRIMARY_CONTAINER, outline=COLOR_PRIMARY, width=2)
        logo_canvas.create_text(14, 14, text="</>", fill="#ffffff", font=("Consolas", 8, "bold"))

        title_lbl = tk.Label(brand_frame, text="DevScope", font=("Segoe UI", 16, "bold"), fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_LOW)
        title_lbl.pack(side="left")

        # 2. Search Container (Center)
        search_box_frame = tk.Frame(header_container, bg="#1a2035", highlightbackground=COLOR_OUTLINE, highlightthickness=1)
        search_box_frame.pack(side="left", fill="x", expand=True, padx=40)

        code_icon = tk.Label(search_box_frame, text="< >", font=("Consolas", 11, "bold"), fg=COLOR_TERTIARY, bg="#1a2035")
        code_icon.pack(side="left", padx=(12, 6))

        self.username_entry = tk.Entry(
            search_box_frame,
            font=FONT_INTER_BODY,
            fg=COLOR_ON_SURFACE,
            bg="#1a2035",
            insertbackground=COLOR_PRIMARY,
            bd=0,
            relief="flat"
        )
        self.username_entry.insert(0, "octocat")
        self.username_entry.pack(side="left", fill="x", expand=True, pady=6)
        self.username_entry.bind("<Return>", lambda e: self.on_analyze_click())

        self.analyze_btn = tk.Button(
            search_box_frame,
            text="Analyze",
            font=FONT_GEIST_LABEL,
            fg="#00285d",
            bg=COLOR_PRIMARY,
            activebackground=COLOR_PRIMARY_CONTAINER,
            activeforeground="#ffffff",
            bd=0,
            cursor="hand2",
            padx=18,
            pady=4,
            command=self.on_analyze_click
        )
        self.analyze_btn.pack(side="right", padx=4, pady=3)
        self._bind_hover_animation(self.analyze_btn, COLOR_PRIMARY, COLOR_PRIMARY_CONTAINER, "#00285d", "#ffffff")

        # 3. Nav Right (Explore, History, Theme, Export)
        nav_right = tk.Frame(header_container, bg=COLOR_SURFACE_LOW)
        nav_right.pack(side="right")

        history_btn = tk.Button(
            nav_right, text="History", font=FONT_GEIST_LABEL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_LOW,
            activebackground=COLOR_SURFACE_HIGH, activeforeground=COLOR_PRIMARY, bd=0, cursor="hand2", command=self.show_search_history_dialog
        )
        history_btn.pack(side="left", padx=8)
        self._bind_hover_animation(history_btn, COLOR_SURFACE_LOW, COLOR_SURFACE_HIGH, COLOR_ON_SURFACE_VARIANT, COLOR_PRIMARY)

        export_btn = tk.Button(
            nav_right, text="Export CSV", font=FONT_GEIST_LABEL, fg=COLOR_TERTIARY, bg=COLOR_SURFACE_LOW,
            activebackground=COLOR_SURFACE_HIGH, activeforeground="#ffffff", bd=0, cursor="hand2", command=self.export_csv_action
        )
        export_btn.pack(side="left", padx=8)
        self._bind_hover_animation(export_btn, COLOR_SURFACE_LOW, COLOR_SURFACE_HIGH, COLOR_TERTIARY, "#ffffff")

        theme_icon = tk.Label(nav_right, text="🌙", font=("Segoe UI", 12), fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_LOW)
        theme_icon.pack(side="left", padx=(8, 12))

    # =========================================================================
    # HERO BANNER COMPONENT
    # =========================================================================
    def _build_hero_banner(self):
        hero_frame = tk.Frame(self.scroll_content, bg=COLOR_BG)
        hero_frame.pack(fill="x", padx=48, pady=(40, 20))

        # Badge pill
        badge_frame = tk.Frame(hero_frame, bg=COLOR_SURFACE_CONTAINER, highlightbackground=COLOR_OUTLINE, highlightthickness=1)
        badge_frame.pack(anchor="center", pady=(0, 16))

        self.badge_lbl = tk.Label(
            badge_frame, text="✨ v2.0 Analytics Engine Live", font=FONT_GEIST_LABEL,
            fg=COLOR_PRIMARY, bg=COLOR_SURFACE_CONTAINER, padx=14, pady=4
        )
        self.badge_lbl.pack()

        # Headline
        headline_1 = tk.Label(hero_frame, text="Analyze Any GitHub", font=("Segoe UI", 32, "bold"), fg=COLOR_ON_SURFACE, bg=COLOR_BG)
        headline_1.pack(anchor="center")

        headline_2 = tk.Label(hero_frame, text="Developer Instantly", font=("Segoe UI", 32, "bold"), fg=COLOR_TERTIARY, bg=COLOR_BG)
        headline_2.pack(anchor="center", pady=(0, 12))

        # Subtitle
        sub_txt = tk.Label(
            hero_frame,
            text="Deep-dive into contributor metrics, repository growth, and technical impact with our AI-powered analytics engine.",
            font=FONT_INTER_BODY, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_BG, wr=700, justify="center"
        )
        sub_txt.pack(anchor="center", pady=(0, 20))

        # Hero Buttons
        btn_box = tk.Frame(hero_frame, bg=COLOR_BG)
        btn_box.pack(anchor="center")

        self.hero_analyze_btn = tk.Button(
            btn_box, text="Analyze Profile", font=FONT_GEIST_LABEL, fg="#ffffff", bg=COLOR_PRIMARY_CONTAINER,
            activebackground=COLOR_SECONDARY_CONTAINER, bd=0, cursor="hand2", padx=20, pady=8, command=self.on_analyze_click
        )
        self.hero_analyze_btn.pack(side="left", padx=8)
        self._bind_hover_animation(self.hero_analyze_btn, COLOR_PRIMARY_CONTAINER, COLOR_SECONDARY_CONTAINER)

        demo_btn = tk.Button(
            btn_box, text="▶ View Demo (octocat)", font=FONT_GEIST_LABEL, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_HIGH,
            activebackground=COLOR_SURFACE_HIGHEST, bd=1, relief="solid", cursor="hand2", padx=16, pady=8,
            command=lambda: self.analyze_user("octocat")
        )
        demo_btn.pack(side="left", padx=8)
        self._bind_hover_animation(demo_btn, COLOR_SURFACE_HIGH, COLOR_SURFACE_HIGHEST, COLOR_ON_SURFACE, COLOR_PRIMARY)

    # =========================================================================
    # DASHBOARD GRID LAYOUT (Left Sidebar 4 Cols + Right Main 8 Cols)
    # =========================================================================
    def _build_dashboard_grid(self):
        self.grid_container = tk.Frame(self.scroll_content, bg=COLOR_BG)
        self.grid_container.pack(fill="both", expand=True, padx=48, pady=20)

        self.grid_container.columnconfigure(0, weight=1, minsize=340)
        self.grid_container.columnconfigure(1, weight=3, minsize=700)

        # ---------------------------------------------------------------------
        # LEFT COLUMN (Sidebar)
        # ---------------------------------------------------------------------
        self.left_col = tk.Frame(self.grid_container, bg=COLOR_BG)
        self.left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 16))

        # 1. Profile Card
        self.profile_card = tk.Frame(self.left_col, bg=COLOR_SURFACE_CONTAINER, highlightbackground=COLOR_OUTLINE, highlightthickness=1)
        self.profile_card.pack(fill="x", pady=(0, 20), ipady=16, ipadx=16)

        profile_top = tk.Frame(self.profile_card, bg=COLOR_SURFACE_CONTAINER)
        profile_top.pack(fill="x", padx=16, pady=(16, 12))

        self.avatar_canvas = tk.Canvas(profile_top, width=80, height=80, bg=COLOR_SURFACE_HIGH, highlightthickness=1, highlightbackground=COLOR_PRIMARY)
        self.avatar_canvas.pack(side="left", padx=(0, 16))
        self.avatar_canvas.create_text(40, 40, text="Dev", fill=COLOR_PRIMARY, font=FONT_INTER_SUBTITLE)

        profile_meta = tk.Frame(profile_top, bg=COLOR_SURFACE_CONTAINER)
        profile_meta.pack(side="left", fill="both", expand=True)

        self.name_lbl = tk.Label(profile_meta, text="Developer Name", font=FONT_INTER_TITLE, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_CONTAINER, anchor="w")
        self.name_lbl.pack(fill="x")

        self.handle_lbl = tk.Label(profile_meta, text="@username", font=FONT_INTER_BODY, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_CONTAINER, anchor="w")
        self.handle_lbl.pack(fill="x")

        self.bio_lbl = tk.Label(profile_meta, text="Developer bio appears here...", font=FONT_INTER_SMALL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_CONTAINER, anchor="w", wr=220, justify="left")
        self.bio_lbl.pack(fill="x", pady=(4, 0))

        # 2x2 Quick Stats Grid
        stats_grid = tk.Frame(self.profile_card, bg=COLOR_SURFACE_CONTAINER)
        stats_grid.pack(fill="x", padx=16, pady=8)
        stats_grid.columnconfigure(0, weight=1)
        stats_grid.columnconfigure(1, weight=1)

        # Followers
        f1 = tk.Frame(stats_grid, bg=COLOR_SURFACE_HIGHEST, padx=12, pady=10)
        f1.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        tk.Label(f1, text="Followers", font=FONT_GEIST_LABEL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_HIGHEST).pack(anchor="w")
        self.followers_val = tk.Label(f1, text="0", font=FONT_INTER_TITLE, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_HIGHEST)
        self.followers_val.pack(anchor="w")

        # Following
        f2 = tk.Frame(stats_grid, bg=COLOR_SURFACE_HIGHEST, padx=12, pady=10)
        f2.grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        tk.Label(f2, text="Following", font=FONT_GEIST_LABEL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_HIGHEST).pack(anchor="w")
        self.following_val = tk.Label(f2, text="0", font=FONT_INTER_TITLE, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_HIGHEST)
        self.following_val.pack(anchor="w")

        # Stars
        f3 = tk.Frame(stats_grid, bg=COLOR_SURFACE_HIGHEST, padx=12, pady=10)
        f3.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        tk.Label(f3, text="Stars", font=FONT_GEIST_LABEL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_HIGHEST).pack(anchor="w")
        self.stars_val = tk.Label(f3, text="0", font=FONT_INTER_TITLE, fg=COLOR_TERTIARY, bg=COLOR_SURFACE_HIGHEST)
        self.stars_val.pack(anchor="w")

        # Repos
        f4 = tk.Frame(stats_grid, bg=COLOR_SURFACE_HIGHEST, padx=12, pady=10)
        f4.grid(row=1, column=1, sticky="nsew", padx=4, pady=4)
        tk.Label(f4, text="Repos", font=FONT_GEIST_LABEL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_HIGHEST).pack(anchor="w")
        self.repos_val = tk.Label(f4, text="0", font=FONT_INTER_TITLE, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_HIGHEST)
        self.repos_val.pack(anchor="w")

        # Profile Link Button
        self.profile_link_btn = tk.Button(
            self.profile_card, text="Open GitHub Profile ↗", font=FONT_GEIST_LABEL, fg=COLOR_PRIMARY, bg=COLOR_SURFACE_HIGH,
            activebackground=COLOR_SURFACE_HIGHEST, activeforeground="#ffffff", bd=0, cursor="hand2", padx=12, pady=6,
            command=self.open_github_profile_url
        )
        self.profile_link_btn.pack(fill="x", padx=16, pady=(10, 0))
        self._bind_hover_animation(self.profile_link_btn, COLOR_SURFACE_HIGH, COLOR_SURFACE_HIGHEST, COLOR_PRIMARY, "#ffffff")

        # 2. AI Insights Card
        self.ai_card = tk.Frame(self.left_col, bg=COLOR_SURFACE_CONTAINER, highlightbackground=COLOR_TERTIARY, highlightthickness=1)
        self.ai_card.pack(fill="x", pady=(0, 20), ipady=12, ipadx=16)

        ai_hdr = tk.Label(self.ai_card, text="✨ AI Insights", font=FONT_INTER_SUBTITLE, fg=COLOR_TERTIARY, bg=COLOR_SURFACE_CONTAINER)
        ai_hdr.pack(anchor="w", padx=16, pady=(12, 8))

        self.insights_box = tk.Frame(self.ai_card, bg=COLOR_SURFACE_CONTAINER)
        self.insights_box.pack(fill="x", padx=16)

        # 3. Tech Stack Card
        self.tech_card = tk.Frame(self.left_col, bg=COLOR_SURFACE_CONTAINER, highlightbackground=COLOR_OUTLINE, highlightthickness=1)
        self.tech_card.pack(fill="x", ipady=12, ipadx=16)

        tech_hdr = tk.Label(self.tech_card, text="Tech Stack", font=FONT_INTER_SUBTITLE, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_CONTAINER)
        tech_hdr.pack(anchor="w", padx=16, pady=(12, 8))

        self.tech_tags_box = tk.Frame(self.tech_card, bg=COLOR_SURFACE_CONTAINER)
        self.tech_tags_box.pack(fill="x", padx=16, pady=(0, 8))

        # ---------------------------------------------------------------------
        # RIGHT COLUMN (Main Content)
        # ---------------------------------------------------------------------
        self.right_col = tk.Frame(self.grid_container, bg=COLOR_BG)
        self.right_col.grid(row=0, column=1, sticky="nsew", padx=(16, 0))

        # 1. 4 Metric Cards Grid (Row 0)
        metrics_grid = tk.Frame(self.right_col, bg=COLOR_BG)
        metrics_grid.pack(fill="x", pady=(0, 20))
        for c in range(4):
            metrics_grid.columnconfigure(c, weight=1)

        # Card 1: Public Repos
        m1 = tk.Frame(metrics_grid, bg=COLOR_SURFACE_CONTAINER, highlightbackground=COLOR_OUTLINE, highlightthickness=1, padx=16, pady=14)
        m1.grid(row=0, column=0, sticky="nsew", padx=4)
        tk.Label(m1, text="Public Repos", font=FONT_GEIST_LABEL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_CONTAINER).pack(anchor="w")
        self.m1_val = tk.Label(m1, text="0", font=FONT_INTER_TITLE, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_CONTAINER)
        self.m1_val.pack(anchor="w", pady=(4, 0))

        # Card 2: Account Age
        m2 = tk.Frame(metrics_grid, bg=COLOR_SURFACE_CONTAINER, highlightbackground=COLOR_OUTLINE, highlightthickness=1, padx=16, pady=14)
        m2.grid(row=0, column=1, sticky="nsew", padx=4)
        tk.Label(m2, text="Account Age", font=FONT_GEIST_LABEL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_CONTAINER).pack(anchor="w")
        self.m2_val = tk.Label(m2, text="N/A", font=FONT_INTER_TITLE, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_CONTAINER)
        self.m2_val.pack(anchor="w", pady=(4, 0))

        # Card 3: Total Stars
        m3 = tk.Frame(metrics_grid, bg=COLOR_SURFACE_CONTAINER, highlightbackground=COLOR_OUTLINE, highlightthickness=1, padx=16, pady=14)
        m3.grid(row=0, column=2, sticky="nsew", padx=4)
        tk.Label(m3, text="Total Stars", font=FONT_GEIST_LABEL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_CONTAINER).pack(anchor="w")
        self.m3_val = tk.Label(m3, text="0", font=FONT_INTER_TITLE, fg=COLOR_TERTIARY, bg=COLOR_SURFACE_CONTAINER)
        self.m3_val.pack(anchor="w", pady=(4, 0))

        # Card 4: Total Forks
        m4 = tk.Frame(metrics_grid, bg=COLOR_SURFACE_CONTAINER, highlightbackground=COLOR_OUTLINE, highlightthickness=1, padx=16, pady=14)
        m4.grid(row=0, column=3, sticky="nsew", padx=4)
        tk.Label(m4, text="Total Forks", font=FONT_GEIST_LABEL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_CONTAINER).pack(anchor="w")
        self.m4_val = tk.Label(m4, text="0", font=FONT_INTER_TITLE, fg=COLOR_SECONDARY, bg=COLOR_SURFACE_CONTAINER)
        self.m4_val.pack(anchor="w", pady=(4, 0))

        # 2. Middle Row (Language Distribution + Recent Activity)
        mid_grid = tk.Frame(self.right_col, bg=COLOR_BG)
        mid_grid.pack(fill="x", pady=(0, 20))
        mid_grid.columnconfigure(0, weight=1)
        mid_grid.columnconfigure(1, weight=1)

        # Language Distribution Card
        lang_card = tk.Frame(mid_grid, bg=COLOR_SURFACE_CONTAINER, highlightbackground=COLOR_OUTLINE, highlightthickness=1, padx=20, pady=16)
        lang_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        tk.Label(lang_card, text="Language Distribution", font=FONT_INTER_SUBTITLE, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_CONTAINER).pack(anchor="w", pady=(0, 12))

        chart_frame = tk.Frame(lang_card, bg=COLOR_SURFACE_CONTAINER)
        chart_frame.pack(fill="both", expand=True)

        self.lang_canvas = tk.Canvas(chart_frame, width=170, height=170, bg=COLOR_SURFACE_CONTAINER, highlightthickness=0)
        self.lang_canvas.pack(side="left", padx=(0, 16))

        self.lang_legend_box = tk.Frame(chart_frame, bg=COLOR_SURFACE_CONTAINER)
        self.lang_legend_box.pack(side="left", fill="both", expand=True)

        # Recent Activity Card
        act_card = tk.Frame(mid_grid, bg=COLOR_SURFACE_CONTAINER, highlightbackground=COLOR_OUTLINE, highlightthickness=1, padx=20, pady=16)
        act_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        tk.Label(act_card, text="Recent Public Activity", font=FONT_INTER_SUBTITLE, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_CONTAINER).pack(anchor="w", pady=(0, 12))

        self.activity_scroll = tk.Frame(act_card, bg=COLOR_SURFACE_CONTAINER)
        self.activity_scroll.pack(fill="both", expand=True)

        # 3. Top Repositories Card
        repos_card = tk.Frame(self.right_col, bg=COLOR_SURFACE_CONTAINER, highlightbackground=COLOR_OUTLINE, highlightthickness=1, padx=20, pady=16)
        repos_card.pack(fill="x")

        repos_hdr = tk.Frame(repos_card, bg=COLOR_SURFACE_CONTAINER)
        repos_hdr.pack(fill="x", pady=(0, 12))

        tk.Label(repos_hdr, text="Top Repositories", font=FONT_INTER_SUBTITLE, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_CONTAINER).pack(side="left")

        export_link = tk.Button(
            repos_hdr, text="Export CSV ↗", font=FONT_GEIST_LABEL, fg=COLOR_PRIMARY, bg=COLOR_SURFACE_CONTAINER,
            activebackground=COLOR_SURFACE_HIGH, bd=0, cursor="hand2", command=self.export_csv_action
        )
        export_link.pack(side="right")
        self._bind_hover_animation(export_link, COLOR_SURFACE_CONTAINER, COLOR_SURFACE_HIGH, COLOR_PRIMARY, "#ffffff")

        self.repos_list_box = tk.Frame(repos_card, bg=COLOR_SURFACE_CONTAINER)
        self.repos_list_box.pack(fill="x")

    # =========================================================================
    # FOOTER COMPONENT
    # =========================================================================
    def _build_footer(self):
        footer_frame = tk.Frame(self.scroll_content, bg=COLOR_SURFACE_LOW, highlightbackground=COLOR_OUTLINE, highlightthickness=1)
        footer_frame.pack(fill="x", pady=(40, 0))

        container = tk.Frame(footer_frame, bg=COLOR_SURFACE_LOW, padx=48, pady=20)
        container.pack(fill="x")

        tk.Label(container, text="Built with DevScope © 2026 | Powered by GitHub REST API & Pandas", font=FONT_INTER_SMALL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_LOW).pack(side="left")

        hist_btn = tk.Button(
            container, text="View Search History", font=FONT_GEIST_LABEL, fg=COLOR_TERTIARY, bg=COLOR_SURFACE_LOW,
            activebackground=COLOR_SURFACE_HIGH, bd=0, cursor="hand2", command=self.show_search_history_dialog
        )
        hist_btn.pack(side="right")
        self._bind_hover_animation(hist_btn, COLOR_SURFACE_LOW, COLOR_SURFACE_HIGH, COLOR_TERTIARY, "#ffffff")

    # =========================================================================
    # CONTROLLER & API INTEGRATION (ASYNC THREADED)
    # =========================================================================
    def on_analyze_click(self):
        username = self.username_entry.get().strip()
        self.analyze_user(username)

    def analyze_user(self, username: str):
        if not username:
            messagebox.showwarning("Input Required", "Please enter a GitHub username.")
            return

        self.show_loading(True)

        def fetch_worker():
            profile_data, prof_err = self.api.fetch_user_data(username)
            if prof_err:
                self.root.after(0, lambda: self._handle_error(prof_err))
                return

            repos_data, repo_err = self.api.fetch_user_repos(username)
            events_data, _ = self.api.fetch_user_events(username)

            self.root.after(0, lambda: self._update_ui_data(profile_data, repos_data or [], events_data or []))

        threading.Thread(target=fetch_worker, daemon=True).start()

    def show_loading(self, show: bool):
        self.is_loading = show
        if show:
            self.loading_overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.analyze_btn.config(state="disabled", text="Analyzing...")
            self.hero_analyze_btn.config(state="disabled", text="Analyzing...")
            self._animate_loading()
        else:
            self.loading_overlay.place_forget()
            self.analyze_btn.config(state="normal", text="Analyze")
            self.hero_analyze_btn.config(state="normal", text="Analyze Profile")

    def _animate_loading(self):
        """Dual-Arc Counter-Rotating Loading Spinner Animation."""
        if not self.is_loading:
            return
        self.loading_canvas.delete("all")
        self.loading_angle = (self.loading_angle + 12) % 360

        # Outer Primary Cyan Arc (Clockwise)
        self.loading_canvas.create_arc(
            10, 10, 120, 120, start=self.loading_angle, extent=220,
            outline=COLOR_PRIMARY, width=6, style="arc"
        )
        # Inner Secondary Purple Arc (Counter-Clockwise)
        self.loading_canvas.create_arc(
            25, 25, 105, 105, start=-self.loading_angle * 1.5, extent=160,
            outline=COLOR_TERTIARY, width=4, style="arc"
        )
        # Center Glow Dot
        self.loading_canvas.create_oval(60, 60, 70, 70, fill=COLOR_PRIMARY, outline=COLOR_TERTIARY)

        self.root.after(35, self._animate_loading)

    def _handle_error(self, err_msg: str):
        self.show_loading(False)
        messagebox.showerror("GitHub API Error", err_msg)

    def _update_ui_data(self, profile: Dict[str, Any], repos: List[Dict[str, Any]], events: List[Dict[str, Any]]):
        self.current_user_data = profile
        self.current_repos_data = repos
        self.current_events_data = events

        username = profile.get("login", "")
        processed = DataManager.process_repositories(username, repos)
        DataManager.save_search_history(profile)

        # 1. Profile Sidebar Updates
        self.name_lbl.config(text=profile.get("name") or username)
        self.handle_lbl.config(text=f"@{username}")
        self.bio_lbl.config(text=profile.get("bio") or "No bio provided.")

        # Animated Count-Up for Numbers
        self._animate_count_up(self.followers_val, profile.get("followers", 0))
        self._animate_count_up(self.following_val, profile.get("following", 0))
        self._animate_count_up(self.stars_val, processed["total_stars"])
        self._animate_count_up(self.repos_val, processed["total_repos"], is_formatted=False)

        # Async fetch avatar image
        avatar_url = profile.get("avatar_url")
        if avatar_url:
            threading.Thread(target=self._load_avatar, args=(avatar_url,), daemon=True).start()

        # 2. AI Insights Box
        for widget in self.insights_box.winfo_children():
            widget.destroy()

        for insight in processed["ai_insights"]:
            row = tk.Frame(self.insights_box, bg=COLOR_SURFACE_CONTAINER)
            row.pack(fill="x", pady=3)
            tk.Label(row, text="✓", font=("Segoe UI", 11, "bold"), fg=COLOR_PRIMARY, bg=COLOR_SURFACE_CONTAINER).pack(side="left", padx=(0, 6))
            tk.Label(row, text=insight, font=FONT_INTER_BODY, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_CONTAINER, wr=260, justify="left").pack(side="left")

        # 3. Tech Stack Tags
        for widget in self.tech_tags_box.winfo_children():
            widget.destroy()

        tag_container = tk.Frame(self.tech_tags_box, bg=COLOR_SURFACE_CONTAINER)
        tag_container.pack(fill="x")
        for lang in processed["top_languages"]:
            tag = tk.Label(
                tag_container, text=lang, font=FONT_GEIST_LABEL, fg=COLOR_PRIMARY, bg=COLOR_SURFACE_HIGHEST,
                padx=10, pady=4
            )
            tag.pack(side="left", padx=3, pady=3)

        # 4. Metric Cards (Right Column) Animated Count-Ups
        self._animate_count_up(self.m1_val, profile.get("public_repos", 0), is_formatted=False)
        self.m2_val.config(text=calculate_account_age(profile.get("created_at", "")))
        self._animate_count_up(self.m3_val, processed["total_stars"])
        self._animate_count_up(self.m4_val, processed["total_forks"])

        # 5. Render Progress Ring Sweep Animation for Language Distribution
        self._render_language_chart_animated(processed["language_distribution"])

        # 6. Render Recent Public Activity
        self._render_activity_feed(events)

        # 7. Render Top Repositories List
        self._render_top_repos(processed["top_repos"])

        self.show_loading(False)

    def _load_avatar(self, avatar_url: str):
        try:
            req = urllib.request.Request(avatar_url, headers={"User-Agent": "DevScope-GitHub-Analyzer"})
            with urllib.request.urlopen(req) as resp:
                data = resp.read()
            img = Image.open(io.BytesIO(data)).resize((80, 80), Image.Resampling.LANCZOS)
            self.avatar_image_tk = ImageTk.PhotoImage(img)

            def update():
                self.avatar_canvas.delete("all")
                self.avatar_canvas.create_image(40, 40, image=self.avatar_image_tk)

            self.root.after(0, update)
        except Exception:
            pass

    def _render_language_chart_animated(self, lang_dist: Dict[str, float]):
        """Animates the doughnut ring chart sweeping clockwise from 0 to target percentages."""
        if self.chart_anim_job:
            self.root.after_cancel(self.chart_anim_job)

        colors = [COLOR_PRIMARY, COLOR_TERTIARY, COLOR_SECONDARY, COLOR_PRIMARY_CONTAINER, COLOR_SECONDARY_CONTAINER]
        
        # Build Legend List
        for w in self.lang_legend_box.winfo_children():
            w.destroy()

        if not lang_dist:
            self.lang_canvas.delete("all")
            self.lang_canvas.create_text(85, 85, text="No Data", fill=COLOR_ON_SURFACE_VARIANT, font=FONT_INTER_BODY)
            return

        i = 0
        for lang, pct in lang_dist.items():
            color = colors[i % len(colors)]
            lrow = tk.Frame(self.lang_legend_box, bg=COLOR_SURFACE_CONTAINER)
            lrow.pack(fill="x", pady=2)
            cbox = tk.Label(lrow, text="  ", bg=color, font=("Consolas", 6))
            cbox.pack(side="left", padx=(0, 6))
            tk.Label(lrow, text=f"{lang} ({pct}%)", font=FONT_INTER_BODY, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_CONTAINER).pack(side="left")
            i += 1

        top_lang = list(lang_dist.keys())[0] if lang_dist else "N/A"
        top_pct = list(lang_dist.values())[0] if lang_dist else 0

        total_frames = 16

        def draw_frame(frame: int):
            if not self.lang_canvas.winfo_exists():
                return
            self.lang_canvas.delete("all")
            progress = frame / float(total_frames)
            # Smooth ease-out quad curve
            eased_progress = progress * (2 - progress)

            start_angle = 90
            idx = 0
            for lang, pct in lang_dist.items():
                extent = (pct / 100.0) * 360 * eased_progress
                color = colors[idx % len(colors)]
                if extent > 0:
                    self.lang_canvas.create_arc(
                        15, 15, 155, 155, start=start_angle, extent=-extent,
                        fill=color, outline=COLOR_SURFACE_CONTAINER, width=2
                    )
                start_angle -= (pct / 100.0) * 360 * eased_progress
                idx += 1

            # Center Hole for Doughnut Ring
            self.lang_canvas.create_oval(45, 45, 125, 125, fill=COLOR_SURFACE_CONTAINER, outline=COLOR_SURFACE_CONTAINER)
            curr_pct_display = int(top_pct * eased_progress)
            self.lang_canvas.create_text(85, 75, text=f"{curr_pct_display}%", fill=COLOR_ON_SURFACE, font=FONT_INTER_TITLE)
            self.lang_canvas.create_text(85, 100, text=top_lang[:6], fill=COLOR_ON_SURFACE_VARIANT, font=FONT_GEIST_LABEL)

            if frame < total_frames:
                self.chart_anim_job = self.root.after(20, lambda: draw_frame(frame + 1))

        draw_frame(1)

    def _render_activity_feed(self, events: List[Dict[str, Any]]):
        for w in self.activity_scroll.winfo_children():
            w.destroy()

        if not events:
            tk.Label(self.activity_scroll, text="No recent public activity found.", font=FONT_INTER_BODY, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_CONTAINER).pack(pady=20)
            return

        for event in events[:5]:
            etype = event.get("type", "Event")
            repo_name = event.get("repo", {}).get("name", "repository")
            
            if etype == "PushEvent":
                icon, action = ">>", f"Pushed commits to {repo_name}"
            elif etype == "WatchEvent":
                icon, action = "*", f"Starred {repo_name}"
            elif etype == "CreateEvent":
                icon, action = "+", f"Created {repo_name}"
            elif etype == "ForkEvent":
                icon, action = "F", f"Forked {repo_name}"
            elif etype == "IssuesEvent":
                icon, action = "#", f"Issue activity on {repo_name}"
            elif etype == "PullRequestEvent":
                icon, action = "PR", f"PR activity on {repo_name}"
            else:
                icon, action = ">", f"Activity on {repo_name}"

            item = tk.Frame(self.activity_scroll, bg=COLOR_SURFACE_HIGHEST, padx=10, pady=6)
            item.pack(fill="x", pady=3)
            self._bind_hover_animation(item, COLOR_SURFACE_HIGHEST, COLOR_SURFACE_HIGH)

            tk.Label(item, text=icon, font=("Segoe UI", 10), bg=COLOR_SURFACE_HIGHEST, fg=COLOR_PRIMARY).pack(side="left", padx=(0, 6))
            tk.Label(item, text=action, font=FONT_INTER_BODY, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_HIGHEST, anchor="w", wr=300).pack(side="left")

    def _render_top_repos(self, top_repos: List[Dict[str, Any]]):
        for w in self.repos_list_box.winfo_children():
            w.destroy()

        if not top_repos:
            tk.Label(self.repos_list_box, text="No public repositories found.", font=FONT_INTER_BODY, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_CONTAINER).pack(pady=10)
            return

        for repo in top_repos:
            r_name = repo.get("name", "repo")
            r_desc = repo.get("description") or "No description provided."
            r_lang = repo.get("language") or "Code"
            r_stars = format_number(repo.get("stargazers_count", 0))
            r_url = repo.get("html_url", "#")

            item = tk.Frame(self.repos_list_box, bg=COLOR_SURFACE_HIGHEST, padx=14, pady=10)
            item.pack(fill="x", pady=4)
            self._bind_hover_animation(item, COLOR_SURFACE_HIGHEST, COLOR_SURFACE_HIGH)

            left_info = tk.Frame(item, bg=COLOR_SURFACE_HIGHEST)
            left_info.pack(side="left", fill="both", expand=True)

            title_btn = tk.Label(
                left_info, text=r_name, font=FONT_INTER_SUBTITLE, fg=COLOR_PRIMARY, bg=COLOR_SURFACE_HIGHEST,
                cursor="hand2", anchor="w"
            )
            title_btn.pack(fill="x")
            title_btn.bind("<Button-1>", lambda e, url=r_url: webbrowser.open(url))

            desc_lbl = tk.Label(left_info, text=r_desc, font=FONT_INTER_SMALL, fg=COLOR_ON_SURFACE_VARIANT, bg=COLOR_SURFACE_HIGHEST, anchor="w", wr=450, justify="left")
            desc_lbl.pack(fill="x")

            right_meta = tk.Frame(item, bg=COLOR_SURFACE_HIGHEST)
            right_meta.pack(side="right", padx=(10, 0))

            lang_badge = tk.Label(right_meta, text=r_lang, font=FONT_MONO_CODE, fg=COLOR_TERTIARY, bg=COLOR_SURFACE_CONTAINER, padx=6, pady=2)
            lang_badge.pack(side="left", padx=4)

            star_lbl = tk.Label(right_meta, text=f"★ {r_stars}", font=FONT_INTER_BODY, fg=COLOR_ON_SURFACE, bg=COLOR_SURFACE_HIGHEST)
            star_lbl.pack(side="left", padx=4)

    def open_github_profile_url(self):
        if self.current_user_data and self.current_user_data.get("html_url"):
            webbrowser.open(self.current_user_data["html_url"])

    def export_csv_action(self):
        if not self.current_user_data:
            messagebox.showinfo("DevScope", "Please analyze a user profile first.")
            return

        username = self.current_user_data.get("login", "user")
        if self.current_repos_data is not None:
            df = pd.DataFrame(self.current_repos_data)
            filename = DataManager.export_repositories(username, df)
            messagebox.showinfo("Export Successful", f"Repositories exported successfully to:\n{os.path.abspath(filename)}")

    def show_search_history_dialog(self):
        df_hist = DataManager.load_search_history()
        
        win = tk.Toplevel(self.root)
        win.title("DevScope Search History")
        win.geometry("700x450")
        win.configure(bg=COLOR_BG)

        tk.Label(win, text="Persistent Search History", font=FONT_INTER_TITLE, fg=COLOR_ON_SURFACE, bg=COLOR_BG).pack(pady=12)

        tree_frame = tk.Frame(win, bg=COLOR_BG)
        tree_frame.pack(fill="both", expand=True, padx=16, pady=8)

        cols = list(df_hist.columns)
        tree = ttk.Treeview(tree_frame, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=90, anchor="center")

        for _, row in df_hist.iterrows():
            tree.insert("", "end", values=list(row))

        tree.pack(fill="both", expand=True)

        close_btn = tk.Button(win, text="Close", font=FONT_GEIST_LABEL, fg="#ffffff", bg=COLOR_PRIMARY_CONTAINER, bd=0, command=win.destroy, padx=16, pady=4)
        close_btn.pack(pady=10)
        self._bind_hover_animation(close_btn, COLOR_PRIMARY_CONTAINER, COLOR_SECONDARY_CONTAINER)


# ============================================================================
# APPLICATION ENTRY POINT
# ============================================================================
if __name__ == "__main__":
    root = tk.Tk()
    app = DevScopeUI(root)
    root.mainloop()