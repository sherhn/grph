"""
Графический интерфейс для лабораторной работы №9 «Алгоритмы отсечения отрезков».

Содержит:
- Интерактивный холст с координатной сеткой, масштабированием и панорамированием.
- Визуализацию 9 областей с 4-битными кодами Сазерленда-Коэна.
- Задание параметров отсекающего окна и отрезков (ввод координат и интерактивное рисование мышью).
- Реализацию базовых алгоритмов отсечения: Коэн-Сазерленд, разбиение средней точкой, Лианг-Барски.
- Пресеты: пример из методички (Рис. 1-2, отрезки a..q), звезда, сетка, случайные отрезки.
- Экспорт результатов в PNG.
"""

from __future__ import annotations

import math
import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from typing import List, Optional, Tuple
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import (
    Point, Segment, ClipWindow, ClipResult, OutCode,
    code_to_binary_str, code_to_human_str,
    clip_cohen_sutherland, clip_midpoint_subdivision, clip_liang_barsky,
    preset_textbook, preset_star, preset_grid, preset_random
)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Лабораторная работа №9 — Алгоритмы отсечения отрезков")

        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        win_w = min(1420, max(1150, int(screen_w * 0.75)))
        win_h = min(920, max(720, int(screen_h * 0.78)))
        pos_x = max(0, (screen_w - win_w) // 2)
        pos_y = max(0, (screen_h - win_h) // 2)
        self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.minsize(1000, 640)

        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except Exception:
            pass

        self.style.configure("Status.TLabel", font=("Helvetica", 9))
        self.style.configure("Header.TLabel", font=("Helvetica", 10, "bold"))

        # Состояние окна и отрезков
        self.clip_window = ClipWindow(x_min=-100.0, y_min=-80.0, x_max=100.0, y_max=80.0)
        self.segments: List[Segment] = []
        self.clip_results: List[ClipResult] = []
        self.selected_segment_index: Optional[int] = None

        # Viewport холста
        self.view_scale: float = 2.4
        self.view_offset_x: float = 0.0
        self.view_offset_y: float = 0.0
        self._pan_start: Optional[Tuple[int, int]] = None

        # Мышь
        self.mouse_mode = tk.StringVar(value="draw")  # "draw", "window"
        self._drag_start_pt: Optional[Point] = None
        self._drag_preview_pt: Optional[Point] = None
        self._drag_window_action: Optional[str] = None
        self._drag_window_start_win: Optional[ClipWindow] = None
        self._drag_window_anchor: Optional[Tuple[float, float]] = None

        # Параметры алгоритма
        self.var_algorithm = tk.StringVar(value="cs")  # "cs", "ms", "lb"
        self.var_midpoint_eps = tk.DoubleVar(value=0.01)

        # Переменные окна
        self.var_win_xmin = tk.DoubleVar(value=self.clip_window.x_min)
        self.var_win_xmax = tk.DoubleVar(value=self.clip_window.x_max)
        self.var_win_ymin = tk.DoubleVar(value=self.clip_window.y_min)
        self.var_win_ymax = tk.DoubleVar(value=self.clip_window.y_max)

        # Переменные ввода отрезка (строковые для очистки в пустую строку)
        self.var_seg_x1 = tk.StringVar(value="")
        self.var_seg_y1 = tk.StringVar(value="")
        self.var_seg_x2 = tk.StringVar(value="")
        self.var_seg_y2 = tk.StringVar(value="")
        self.var_seg_count = tk.IntVar(value=14)
        self.var_gen_count = tk.IntVar(value=24)

        self._build_layout()
        self._load_preset_textbook()

    # -----------------------------------------------------------------------
    # Компоновка интерфейса
    # -----------------------------------------------------------------------

    def _build_layout(self):
        main_container = ttk.Frame(self)
        main_container.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        left_frame = ttk.Frame(main_container, width=390)
        left_frame.pack_propagate(False)
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))

        right_frame = ttk.Frame(main_container)
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._build_sidebar(left_frame)
        self._build_canvas_area(right_frame)
        self._build_status_bar()

    def _build_sidebar(self, parent: ttk.Frame):
        canvas = tk.Canvas(parent, highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)

        def _on_sidebar_mousewheel(event):
            try:
                # Если курсор непосредственно над таблицей отрезков, скроллим таблицу
                widget_under = parent.winfo_containing(event.x_root, event.y_root)
                if hasattr(self, "tree_segments") and widget_under == self.tree_segments:
                    if event.num == 4 or (event.delta and event.delta > 0):
                        self.tree_segments.yview_scroll(-2, "units")
                    elif event.num == 5 or (event.delta and event.delta < 0):
                        self.tree_segments.yview_scroll(2, "units")
                    return "break"

                # Проверяем, находится ли курсор мыши в пределах левой панели
                lx = parent.winfo_rootx()
                ly = parent.winfo_rooty()
                lw = parent.winfo_width()
                lh = parent.winfo_height()
                if lx <= event.x_root <= lx + lw and ly <= event.y_root <= ly + lh:
                    if event.num == 4:
                        canvas.yview_scroll(-2, "units")
                    elif event.num == 5:
                        canvas.yview_scroll(2, "units")
                    elif event.delta:
                        canvas.yview_scroll(int(-1 * (event.delta / 120)) * 2, "units")
                    return "break"
            except Exception:
                pass

        def _bind_mousewheel_recursive(widget):
            widget.bind("<Button-4>", _on_sidebar_mousewheel, add="+")
            widget.bind("<Button-5>", _on_sidebar_mousewheel, add="+")
            widget.bind("<MouseWheel>", _on_sidebar_mousewheel, add="+")
            for child in widget.winfo_children():
                _bind_mousewheel_recursive(child)

        def _on_frame_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))
            _bind_mousewheel_recursive(scrollable_frame)

        scrollable_frame.bind("<Configure>", _on_frame_configure)
        canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")

        def _on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)

        canvas.bind("<Configure>", _on_canvas_configure)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Привязка мыши как локально, так и глобально для любых дочерних виджетов панели
        canvas.bind("<Button-4>", _on_sidebar_mousewheel)
        canvas.bind("<Button-5>", _on_sidebar_mousewheel)
        canvas.bind("<MouseWheel>", _on_sidebar_mousewheel)

        self.bind_all("<Button-4>", _on_sidebar_mousewheel, add="+")
        self.bind_all("<Button-5>", _on_sidebar_mousewheel, add="+")
        self.bind_all("<MouseWheel>", _on_sidebar_mousewheel, add="+")

        # 1. Отсекающее окно
        win_lf = ttk.LabelFrame(scrollable_frame, text=" Отсекающее окно ", padding=8)
        win_lf.pack(fill=tk.X, padx=2, pady=(0, 6))

        grid_win = ttk.Frame(win_lf)
        grid_win.pack(fill=tk.X, pady=2)
        grid_win.columnconfigure(1, weight=1)
        grid_win.columnconfigure(3, weight=1)

        ttk.Label(grid_win, text="X min:").grid(row=0, column=0, sticky="w", padx=2, pady=2)
        ttk.Entry(grid_win, textvariable=self.var_win_xmin, width=7).grid(row=0, column=1, sticky="ew", padx=2, pady=2)
        ttk.Label(grid_win, text="X max:").grid(row=0, column=2, sticky="w", padx=2, pady=2)
        ttk.Entry(grid_win, textvariable=self.var_win_xmax, width=7).grid(row=0, column=3, sticky="ew", padx=2, pady=2)

        ttk.Label(grid_win, text="Y min:").grid(row=1, column=0, sticky="w", padx=2, pady=2)
        ttk.Entry(grid_win, textvariable=self.var_win_ymin, width=7).grid(row=1, column=1, sticky="ew", padx=2, pady=2)
        ttk.Label(grid_win, text="Y max:").grid(row=1, column=2, sticky="w", padx=2, pady=2)
        ttk.Entry(grid_win, textvariable=self.var_win_ymax, width=7).grid(row=1, column=3, sticky="ew", padx=2, pady=2)

        row_win_btn = ttk.Frame(win_lf)
        row_win_btn.pack(fill=tk.X, pady=(4, 2))
        ttk.Button(row_win_btn, text="Применить окно", command=self._on_apply_window_coords).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))
        ttk.Button(row_win_btn, text="Центрировать", command=self._on_center_window).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        # 2. Алгоритм отсечения
        alg_lf = ttk.LabelFrame(scrollable_frame, text=" Алгоритм отсечения ", padding=8)
        alg_lf.pack(fill=tk.X, padx=2, pady=(0, 6))

        ttk.Radiobutton(
            alg_lf, text="Сазерленд-Коэн (Cohen-Sutherland)",
            variable=self.var_algorithm, value="cs",
            command=self._on_algorithm_changed
        ).pack(anchor="w", pady=1)

        ttk.Radiobutton(
            alg_lf, text="Разбиение средней точкой (Midpoint)",
            variable=self.var_algorithm, value="ms",
            command=self._on_algorithm_changed
        ).pack(anchor="w", pady=1)

        row_eps = ttk.Frame(alg_lf)
        row_eps.pack(fill=tk.X, padx=(18, 0), pady=1)
        ttk.Label(row_eps, text="Точность ε:").pack(side=tk.LEFT)
        ttk.Entry(row_eps, textvariable=self.var_midpoint_eps, width=8).pack(side=tk.LEFT, padx=4)
        ttk.Button(row_eps, text="OK", width=3, command=self._recalculate_clipping).pack(side=tk.LEFT)

        ttk.Radiobutton(
            alg_lf, text="Лианг-Барски (Liang-Barsky)",
            variable=self.var_algorithm, value="lb",
            command=self._on_algorithm_changed
        ).pack(anchor="w", pady=1)

        # 3. Управление отрезками (единый блок: ввод координат + список)
        self.seg_unified_lf = ttk.LabelFrame(scrollable_frame, text=" Отрезки сцены ", padding=8)
        self.seg_unified_lf.pack(fill=tk.X, padx=2, pady=(0, 6))

        # Сверху: 4 поля ввода координат
        grid_add = ttk.Frame(self.seg_unified_lf)
        grid_add.pack(fill=tk.X, pady=2)
        grid_add.columnconfigure(1, weight=1)
        grid_add.columnconfigure(3, weight=1)

        ttk.Label(grid_add, text="X1:").grid(row=0, column=0, sticky="w", padx=2, pady=1)
        self.entry_x1 = ttk.Entry(grid_add, textvariable=self.var_seg_x1, width=7)
        self.entry_x1.grid(row=0, column=1, sticky="ew", padx=2, pady=1)

        ttk.Label(grid_add, text="Y1:").grid(row=0, column=2, sticky="w", padx=2, pady=1)
        self.entry_y1 = ttk.Entry(grid_add, textvariable=self.var_seg_y1, width=7)
        self.entry_y1.grid(row=0, column=3, sticky="ew", padx=2, pady=1)

        ttk.Label(grid_add, text="X2:").grid(row=1, column=0, sticky="w", padx=2, pady=1)
        self.entry_x2 = ttk.Entry(grid_add, textvariable=self.var_seg_x2, width=7)
        self.entry_x2.grid(row=1, column=1, sticky="ew", padx=2, pady=1)

        ttk.Label(grid_add, text="Y2:").grid(row=1, column=2, sticky="w", padx=2, pady=1)
        self.entry_y2 = ttk.Entry(grid_add, textvariable=self.var_seg_y2, width=7)
        self.entry_y2.grid(row=1, column=3, sticky="ew", padx=2, pady=1)

        # При нажатии Enter в любом поле введенные данные сохраняются
        for entry in (self.entry_x1, self.entry_y1, self.entry_x2, self.entry_y2):
            entry.bind("<Return>", lambda e: self._on_save_segment_clicked())

        # Под этими полями: кнопка сохранения ("Создать" / "Обновить")
        row_btn_save = ttk.Frame(self.seg_unified_lf)
        row_btn_save.pack(fill=tk.X, pady=(4, 6))
        self.btn_save_seg = ttk.Button(row_btn_save, text="Создать", command=self._on_save_segment_clicked)
        self.btn_save_seg.pack(fill=tk.X)

        # Ниже: список отрезков
        tree_frame = ttk.Frame(self.seg_unified_lf)
        tree_frame.pack(fill=tk.X, pady=2)

        tree_scroll = ttk.Scrollbar(tree_frame, orient="vertical")
        self.tree_segments = ttk.Treeview(
            tree_frame,
            columns=("id", "coords", "status"),
            show="headings",
            height=6,
            selectmode="browse",
            yscrollcommand=tree_scroll.set
        )
        tree_scroll.config(command=self.tree_segments.yview)

        self.tree_segments.heading("id", text="ID")
        self.tree_segments.heading("coords", text="Координаты (P1 → P2)")
        self.tree_segments.heading("status", text="Статус")

        self.tree_segments.column("id", width=42, anchor="center")
        self.tree_segments.column("coords", width=180, anchor="w")
        self.tree_segments.column("status", width=85, anchor="center")

        self.tree_segments.tag_configure("new_item", foreground="#4F46E5", font=("Helvetica", 9, "bold"))
        self.tree_segments.tag_configure("vis", foreground="#059669")
        self.tree_segments.tag_configure("clip", foreground="#2563EB")
        self.tree_segments.tag_configure("rej", foreground="#DC2626")

        self.tree_segments.bind("<<TreeviewSelect>>", self._on_tree_segment_selected)

        self.tree_segments.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Ниже: кнопки удаления выбранного отрезка или очистки всех
        row_list_btn = ttk.Frame(self.seg_unified_lf)
        row_list_btn.pack(fill=tk.X, pady=(4, 0))
        self.btn_delete_seg = ttk.Button(row_list_btn, text="Удалить", command=self._on_delete_selected_segment)
        self.btn_delete_seg.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))
        ttk.Button(row_list_btn, text="Очистить все", command=self._clear_all_segments).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        # 4. Пресеты и генерация
        gen_lf = ttk.LabelFrame(scrollable_frame, text=" Пресеты и генерация ", padding=8)
        gen_lf.pack(fill=tk.X, padx=2, pady=(0, 6))

        row_g1 = ttk.Frame(gen_lf)
        row_g1.pack(fill=tk.X, pady=2)
        ttk.Button(row_g1, text="Пример из методички", command=self._load_preset_textbook).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))
        ttk.Button(row_g1, text="Звезда", command=self._load_preset_star).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        row_g2 = ttk.Frame(gen_lf)
        row_g2.pack(fill=tk.X, pady=2)
        ttk.Button(row_g2, text="Сетка", command=self._load_preset_grid).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))
        ttk.Button(row_g2, text="Случайные", command=self._load_preset_random).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        row_g3 = ttk.Frame(gen_lf)
        row_g3.pack(fill=tk.X, pady=(4, 2))
        ttk.Label(row_g3, text="Генерировать N:").pack(side=tk.LEFT)
        ttk.Entry(row_g3, textvariable=self.var_gen_count, width=6).pack(side=tk.LEFT, padx=4)

        # 5. Результаты отсечения
        stat_lf = ttk.LabelFrame(scrollable_frame, text=" Результаты отсечения ", padding=8)
        stat_lf.pack(fill=tk.X, padx=2, pady=(0, 6))

        self.lbl_stat_total = ttk.Label(stat_lf, text="Всего отрезков: 0")
        self.lbl_stat_total.pack(anchor="w")
        self.lbl_stat_visible = ttk.Label(stat_lf, text="Полностью видимых: 0", foreground="#059669")
        self.lbl_stat_visible.pack(anchor="w")
        self.lbl_stat_clipped = ttk.Label(stat_lf, text="Частично отсеченных: 0", foreground="#2563EB")
        self.lbl_stat_clipped.pack(anchor="w")
        self.lbl_stat_rejected = ttk.Label(stat_lf, text="Полностью отброшенных: 0", foreground="#DC2626")
        self.lbl_stat_rejected.pack(anchor="w")

    def _build_canvas_area(self, parent: ttk.Frame):
        toolbar = ttk.Frame(parent)
        toolbar.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(toolbar, text="Режим мыши:").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Radiobutton(toolbar, text="Рисовать отрезки", variable=self.mouse_mode, value="draw").pack(side=tk.LEFT, padx=4)
        ttk.Radiobutton(toolbar, text="Изменять окно", variable=self.mouse_mode, value="window").pack(side=tk.LEFT, padx=4)

        ttk.Separator(toolbar, orient="vertical").pack(side=tk.LEFT, fill=tk.Y, padx=8)

        ttk.Button(toolbar, text="+", width=3, command=self._zoom_in).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="-", width=3, command=self._zoom_out).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Сбросить вид", command=self._reset_view).pack(side=tk.LEFT, padx=2)

        ttk.Button(toolbar, text="Сохранить в PNG", command=self._export_png).pack(side=tk.RIGHT, padx=2)

        self.canvas = tk.Canvas(parent, bg="#FFFFFF", highlightthickness=1, highlightbackground="#CBD5E1")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.canvas.bind("<Configure>", lambda e: self._redraw_canvas())
        self.canvas.bind("<ButtonPress-1>", self._on_canvas_lmb_down)
        self.canvas.bind("<B1-Motion>", self._on_canvas_lmb_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_lmb_up)

        self.canvas.bind("<ButtonPress-3>", self._on_canvas_rmb_down)
        self.canvas.bind("<B3-Motion>", self._on_canvas_rmb_drag)

        self.canvas.bind("<MouseWheel>", self._on_canvas_mousewheel)
        self.canvas.bind("<Button-4>", lambda e: self._zoom(1.15, e.x, e.y))
        self.canvas.bind("<Button-5>", lambda e: self._zoom(1 / 1.15, e.x, e.y))

        self.canvas.bind("<Motion>", self._on_canvas_mouse_move)

    def _build_status_bar(self):
        status_frame = ttk.Frame(self, relief="sunken", padding=(6, 3))
        status_frame.pack(side=tk.BOTTOM, fill=tk.X)

        self.lbl_status_pos = ttk.Label(status_frame, text="Координаты: (0, 0)", width=26, style="Status.TLabel")
        self.lbl_status_pos.pack(side=tk.LEFT)

        self.lbl_status_zone = ttk.Label(status_frame, text="Код зоны: 0000 (Внутри окна)", width=35, style="Status.TLabel")
        self.lbl_status_zone.pack(side=tk.LEFT, padx=6)

        self.lbl_status_hint = ttk.Label(
            status_frame,
            text="ЛКМ: рисовать / изменять окно | ПКМ: панорамирование | Колесико: зум",
            style="Status.TLabel"
        )
        self.lbl_status_hint.pack(side=tk.RIGHT)

    # -----------------------------------------------------------------------
    # Преобразования координат Viewport
    # -----------------------------------------------------------------------

    def _math_to_canvas(self, x: float, y: float) -> Tuple[float, float]:
        cw = self.canvas.winfo_width() or 800
        ch = self.canvas.winfo_height() or 600
        cx = (cw / 2.0) + (x - self.view_offset_x) * self.view_scale
        cy = (ch / 2.0) - (y - self.view_offset_y) * self.view_scale
        return cx, cy

    def _canvas_to_math(self, cx: float, cy: float) -> Point:
        cw = self.canvas.winfo_width() or 800
        ch = self.canvas.winfo_height() or 600
        x = self.view_offset_x + (cx - (cw / 2.0)) / self.view_scale
        y = self.view_offset_y - (cy - (ch / 2.0)) / self.view_scale
        return Point(x, y)

    # -----------------------------------------------------------------------
    # Логика отсечения и синхронизация списка
    # -----------------------------------------------------------------------

    def _recalculate_clipping(self, auto_select_index: Optional[int] = None):
        alg = self.var_algorithm.get()
        eps = max(1e-5, self.var_midpoint_eps.get())

        self.clip_results = []
        for seg in self.segments:
            if alg == "cs":
                res = clip_cohen_sutherland(seg, self.clip_window)
            elif alg == "ms":
                res = clip_midpoint_subdivision(seg, self.clip_window, eps=eps)
            else:
                res = clip_liang_barsky(seg, self.clip_window)
            self.clip_results.append(res)

        self._update_statistics()
        self._sync_segments_list(auto_select_index)
        self._redraw_canvas()

    def _sync_segments_list(self, auto_select_index: Optional[int] = None):
        """Синхронизирует таблицу отрезков в сайдбаре с текущим списком отрезков."""
        if not hasattr(self, "tree_segments"):
            return

        self.tree_segments.delete(*self.tree_segments.get_children())

        # Первым элементом всегда идет "Новый отрезок"
        self.tree_segments.insert(
            "", "end", iid="__new__",
            values=("[+]", "Новый отрезок", "(создать)"),
            tags=("new_item",)
        )

        status_map = {
            "полностью_виден": ("Виден", "vis"),
            "частично_отсечен": ("Отсечен", "clip"),
            "полностью_отброшен": ("Отброшен", "rej"),
        }

        for i, seg in enumerate(self.segments):
            res = self.clip_results[i] if i < len(self.clip_results) else None
            status_text, tag = status_map.get(res.status if res else "", ("—", ""))
            coords_str = f"({seg.p1.x:.0f}, {seg.p1.y:.0f}) → ({seg.p2.x:.0f}, {seg.p2.y:.0f})"
            seg_id = seg.id if seg.id else f"#{i+1}"
            self.tree_segments.insert(
                "", "end", iid=str(i),
                values=(seg_id, coords_str, status_text),
                tags=(tag,)
            )

        total = len(self.segments)
        if hasattr(self, "seg_unified_lf"):
            self.seg_unified_lf.config(text=f" Отрезки сцены (всего: {total}) ")
        self.var_seg_count.set(total)

        if auto_select_index is not None and 0 <= auto_select_index < total:
            self.tree_segments.selection_set(str(auto_select_index))
            self.tree_segments.see(str(auto_select_index))
            self.selected_segment_index = auto_select_index
            self._update_fields_for_selection(auto_select_index)
        elif self.selected_segment_index is not None and self.selected_segment_index < total:
            self.tree_segments.selection_set(str(self.selected_segment_index))
            self.tree_segments.see(str(self.selected_segment_index))
            self._update_fields_for_selection(self.selected_segment_index)
        else:
            self.tree_segments.selection_set("__new__")
            self.tree_segments.see("__new__")
            self.selected_segment_index = None
            self._update_fields_for_selection(None)

    def _update_fields_for_selection(self, idx: Optional[int]):
        """Обновляет поля и состояние кнопки в зависимости от выбранного элемента."""
        if idx is None:
            # Выбран "Новый отрезок" — поля пустые, кнопка "Создать"
            self.var_seg_x1.set("")
            self.var_seg_y1.set("")
            self.var_seg_x2.set("")
            self.var_seg_y2.set("")
            if hasattr(self, "btn_save_seg"):
                self.btn_save_seg.config(text="Создать")
            if hasattr(self, "btn_delete_seg"):
                self.btn_delete_seg.config(state="disabled")
        else:
            # Выбран существующий отрезок — заполняем поля, кнопка "Обновить"
            seg = self.segments[idx]
            self.var_seg_x1.set(str(round(seg.p1.x, 1)))
            self.var_seg_y1.set(str(round(seg.p1.y, 1)))
            self.var_seg_x2.set(str(round(seg.p2.x, 1)))
            self.var_seg_y2.set(str(round(seg.p2.y, 1)))
            if hasattr(self, "btn_save_seg"):
                self.btn_save_seg.config(text="Обновить")
            if hasattr(self, "btn_delete_seg"):
                self.btn_delete_seg.config(state="normal")

    def _on_tree_segment_selected(self, event=None):
        """При выборе элемента в списке отрезков."""
        selected = self.tree_segments.selection()
        if not selected:
            return
        iid = selected[0]
        if iid == "__new__":
            self.selected_segment_index = None
            self._update_fields_for_selection(None)
            self._redraw_canvas()
        else:
            try:
                idx = int(iid)
                if 0 <= idx < len(self.segments):
                    self.selected_segment_index = idx
                    self._update_fields_for_selection(idx)
                    self._redraw_canvas()
            except ValueError:
                pass

    def _on_save_segment_clicked(self):
        """Сохраняет введенные координаты: создает новый отрезок или обновляет выбранный."""
        s_x1 = self.var_seg_x1.get().strip().replace(',', '.')
        s_y1 = self.var_seg_y1.get().strip().replace(',', '.')
        s_x2 = self.var_seg_x2.get().strip().replace(',', '.')
        s_y2 = self.var_seg_y2.get().strip().replace(',', '.')

        if not s_x1 or not s_y1 or not s_x2 or not s_y2:
            messagebox.showerror("Ошибка", "Заполните все 4 поля координат (X1, Y1, X2, Y2)!")
            return

        try:
            p1 = Point(float(s_x1), float(s_y1))
            p2 = Point(float(s_x2), float(s_y2))
        except ValueError:
            messagebox.showerror("Ошибка", "Координаты должны быть числами!")
            return

        if p1.distance_to(p2) < 0.1:
            messagebox.showwarning("Предупреждение", "Координаты концов отрезка почти совпадают!")

        if self.selected_segment_index is None:
            # Создание нового отрезка
            new_id = f"s_{len(self.segments)+1}"
            palette = ["#2563EB", "#7C3AED", "#DB2777", "#EA580C", "#059669", "#0284C7"]
            color = palette[len(self.segments) % len(palette)]
            new_idx = len(self.segments)
            self.segments.append(Segment(p1, p2, id=new_id, color=color))
            self._recalculate_clipping(auto_select_index=new_idx)
        else:
            # Обновление выбранного отрезка
            idx = self.selected_segment_index
            old_seg = self.segments[idx]
            self.segments[idx] = Segment(p1, p2, id=old_seg.id, color=old_seg.color)
            self._recalculate_clipping(auto_select_index=idx)

    def _on_delete_selected_segment(self):
        """Удаляет выбранный в списке отрезок."""
        if self.selected_segment_index is None or not (0 <= self.selected_segment_index < len(self.segments)):
            messagebox.showinfo("Информация", "Выберите отрезок из списка для удаления.")
            return
        del self.segments[self.selected_segment_index]
        self.selected_segment_index = None
        self._recalculate_clipping(auto_select_index=None)

    def _update_statistics(self):
        total = len(self.clip_results)
        vis = sum(1 for r in self.clip_results if r.status == "полностью_виден")
        clip = sum(1 for r in self.clip_results if r.status == "частично_отсечен")
        rej = sum(1 for r in self.clip_results if r.status == "полностью_отброшен")

        self.lbl_stat_total.config(text=f"Всего отрезков: {total}")
        self.lbl_stat_visible.config(text=f"Полностью видимых: {vis}")
        self.lbl_stat_clipped.config(text=f"Частично отсеченных: {clip}")
        self.lbl_stat_rejected.config(text=f"Полностью отброшенных: {rej}")

    # -----------------------------------------------------------------------
    # Отрисовка холста
    # -----------------------------------------------------------------------

    def _redraw_canvas(self):
        self.canvas.delete("all")
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 50 or ch < 50:
            return

        self._draw_grid(cw, ch)
        self._draw_clipping_window_and_zones(cw, ch)
        self._draw_segments()

        if self._drag_start_pt and self._drag_preview_pt:
            c1 = self._math_to_canvas(self._drag_start_pt.x, self._drag_start_pt.y)
            c2 = self._math_to_canvas(self._drag_preview_pt.x, self._drag_preview_pt.y)
            self.canvas.create_line(c1[0], c1[1], c2[0], c2[1], fill="#EC4899", width=2, dash=(4, 3))
            self.canvas.create_oval(c1[0]-3, c1[1]-3, c1[0]+3, c1[1]+3, fill="#EC4899", outline="")
            self.canvas.create_oval(c2[0]-3, c2[1]-3, c2[0]+3, c2[1]+3, fill="#EC4899", outline="")

    def _draw_grid(self, cw: int, ch: int):
        base_step = 50.0
        grid_step = 100.0 if self.view_scale < 1.0 else (20.0 if self.view_scale > 4.0 else base_step)

        p_min = self._canvas_to_math(0, ch)
        p_max = self._canvas_to_math(cw, 0)

        start_x = math.floor(p_min.x / grid_step) * grid_step
        end_x = math.ceil(p_max.x / grid_step) * grid_step

        start_y = math.floor(p_min.y / grid_step) * grid_step
        end_y = math.ceil(p_max.y / grid_step) * grid_step

        curr_x = start_x
        while curr_x <= end_x:
            cx, _ = self._math_to_canvas(curr_x, 0)
            self.canvas.create_line(cx, 0, cx, ch, fill="#F1F5F9", width=1)
            if curr_x != 0:
                self.canvas.create_text(cx, ch - 12, text=f"{curr_x:.0f}", fill="#94A3B8", font=("Helvetica", 8))
            curr_x += grid_step

        curr_y = start_y
        while curr_y <= end_y:
            _, cy = self._math_to_canvas(0, curr_y)
            self.canvas.create_line(0, cy, cw, cy, fill="#F1F5F9", width=1)
            if curr_y != 0:
                self.canvas.create_text(16, cy, text=f"{curr_y:.0f}", fill="#94A3B8", font=("Helvetica", 8))
            curr_y += grid_step

        origin_x, origin_y = self._math_to_canvas(0, 0)
        self.canvas.create_line(0, origin_y, cw, origin_y, fill="#CBD5E1", width=1.5)
        self.canvas.create_line(origin_x, 0, origin_x, ch, fill="#CBD5E1", width=1.5)
        self.canvas.create_text(cw - 15, origin_y - 10, text="X", fill="#64748B", font=("Helvetica", 10, "bold"))
        self.canvas.create_text(origin_x + 10, 15, text="Y", fill="#64748B", font=("Helvetica", 10, "bold"))

    def _draw_clipping_window_and_zones(self, cw: int, ch: int):
        w = self.clip_window
        tl = self._math_to_canvas(w.x_min, w.y_max)
        br = self._math_to_canvas(w.x_max, w.y_min)

        self.canvas.create_rectangle(tl[0], tl[1], br[0], br[1], fill="#F0FDF4", outline="")

        self.canvas.create_line(tl[0], 0, tl[0], ch, fill="#93C5FD", width=1, dash=(5, 3))
        self.canvas.create_line(br[0], 0, br[0], ch, fill="#93C5FD", width=1, dash=(5, 3))
        self.canvas.create_line(0, tl[1], cw, tl[1], fill="#93C5FD", width=1, dash=(5, 3))
        self.canvas.create_line(0, br[1], cw, br[1], fill="#93C5FD", width=1, dash=(5, 3))

        self.canvas.create_rectangle(tl[0], tl[1], br[0], br[1], outline="#2563EB", width=2.5)

        handle_size = 5
        handles = [(tl[0], tl[1]), (br[0], tl[1]), (tl[0], br[1]), (br[0], br[1])]
        for hx, hy in handles:
            self.canvas.create_rectangle(
                hx - handle_size, hy - handle_size, hx + handle_size, hy + handle_size,
                fill="#FFFFFF", outline="#1D4ED8", width=1.5
            )

        zones = [
            (w.x_min - 35, w.y_max + 25, OutCode.LEFT | OutCode.TOP, "0011\n(Л+В)"),
            (w.center.x,   w.y_max + 25, OutCode.TOP,                "0010\n(В)"),
            (w.x_max + 35, w.y_max + 25, OutCode.RIGHT | OutCode.TOP,"1010\n(П+В)"),

            (w.x_min - 35, w.center.y,   OutCode.LEFT,               "0001\n(Л)"),
            (w.center.x,   w.center.y,   OutCode.INSIDE,             "0000\n[ОКНО]"),
            (w.x_max + 35, w.center.y,   OutCode.RIGHT,              "1000\n(П)"),

            (w.x_min - 35, w.y_min - 25, OutCode.LEFT | OutCode.BOTTOM, "0101\n(Л+Н)"),
            (w.center.x,   w.y_min - 25, OutCode.BOTTOM,                "0100\n(Н)"),
            (w.x_max + 35, w.y_min - 25, OutCode.RIGHT | OutCode.BOTTOM,"1100\n(П+Н)"),
        ]
        for zx, zy, code, title in zones:
            c_pos = self._math_to_canvas(zx, zy)
            bx = max(35, min(cw - 35, c_pos[0]))
            by = max(25, min(ch - 25, c_pos[1]))
            is_win = (code == OutCode.INSIDE)
            txt_color = "#15803D" if is_win else "#475569"

            self.canvas.create_text(
                bx, by, text=title, fill=txt_color,
                font=("Helvetica", 8, "bold" if is_win else "normal"),
                justify="center"
            )

    def _draw_segments(self):
        for i, res in enumerate(self.clip_results):
            orig = res.original_segment
            c_p1 = self._math_to_canvas(orig.p1.x, orig.p1.y)
            c_p2 = self._math_to_canvas(orig.p2.x, orig.p2.y)
            is_selected = (self.selected_segment_index == i)

            # Подсветка выбранного в сайдбаре отрезка золотистым ореолом
            if is_selected:
                self.canvas.create_line(
                    c_p1[0], c_p1[1], c_p2[0], c_p2[1],
                    fill="#F59E0B", width=7, capstyle="round"
                )

            # Исходный отрезок (пунктир)
            self.canvas.create_line(
                c_p1[0], c_p1[1], c_p2[0], c_p2[1],
                fill="#94A3B8" if not is_selected else "#D97706",
                width=1.5 if not is_selected else 2.0,
                dash=(4, 3)
            )

            # Точки исходного отрезка
            pt_fill = "#D97706" if is_selected else "#64748B"
            r_pt = 3.5 if is_selected else 2.5
            self.canvas.create_oval(c_p1[0]-r_pt, c_p1[1]-r_pt, c_p1[0]+r_pt, c_p1[1]+r_pt, fill=pt_fill, outline="")
            self.canvas.create_oval(c_p2[0]-r_pt, c_p2[1]-r_pt, c_p2[0]+r_pt, c_p2[1]+r_pt, fill=pt_fill, outline="")

            # Подпись отрезка
            if orig.id:
                mid_x = (c_p1[0] + c_p2[0]) / 2.0
                mid_y = (c_p1[1] + c_p2[1]) / 2.0
                lbl_text = f"{orig.id} [*]" if is_selected else orig.id
                lbl_color = "#B45309" if is_selected else "#1E293B"
                self.canvas.create_text(
                    mid_x + 6, mid_y - 6,
                    text=lbl_text, fill=lbl_color, font=("Helvetica", 9, "bold")
                )

            if res.visible and res.clipped_segment:
                c_clip1 = self._math_to_canvas(res.clipped_segment.p1.x, res.clipped_segment.p1.y)
                c_clip2 = self._math_to_canvas(res.clipped_segment.p2.x, res.clipped_segment.p2.y)

                line_color = orig.color if orig.color else "#10B981"
                self.canvas.create_line(
                    c_clip1[0], c_clip1[1], c_clip2[0], c_clip2[1],
                    fill=line_color, width=3.5, capstyle="round"
                )

                self.canvas.create_oval(
                    c_clip1[0]-3.5, c_clip1[1]-3.5, c_clip1[0]+3.5, c_clip1[1]+3.5,
                    fill=line_color, outline="#FFFFFF", width=1.2
                )
                self.canvas.create_oval(
                    c_clip2[0]-3.5, c_clip2[1]-3.5, c_clip2[0]+3.5, c_clip2[1]+3.5,
                    fill=line_color, outline="#FFFFFF", width=1.2
                )

                # Точки пересечения границ
                if res.status == "частично_отсечен":
                    for pt_math, pt_canvas in [(res.clipped_segment.p1, c_clip1), (res.clipped_segment.p2, c_clip2)]:
                        if (math.isclose(pt_math.x, self.clip_window.x_min, abs_tol=0.2) or
                            math.isclose(pt_math.x, self.clip_window.x_max, abs_tol=0.2) or
                            math.isclose(pt_math.y, self.clip_window.y_min, abs_tol=0.2) or
                            math.isclose(pt_math.y, self.clip_window.y_max, abs_tol=0.2)):
                            self.canvas.create_oval(
                                pt_canvas[0]-4.5, pt_canvas[1]-4.5, pt_canvas[0]+4.5, pt_canvas[1]+4.5,
                                fill="#F59E0B", outline="#FFFFFF", width=1.5
                            )

    # -----------------------------------------------------------------------
    # Обработчики мыши
    # -----------------------------------------------------------------------

    def _on_canvas_lmb_down(self, event):
        math_pt = self._canvas_to_math(event.x, event.y)
        mode = self.mouse_mode.get()

        if mode == "draw":
            self._drag_start_pt = math_pt
            self._drag_preview_pt = math_pt
        elif mode == "window":
            w = self.clip_window
            tl_x, tl_y = self._math_to_canvas(w.x_min, w.y_max)
            br_x, br_y = self._math_to_canvas(w.x_max, w.y_min)

            tol = 10
            if math.hypot(event.x - tl_x, event.y - tl_y) < tol:
                self._drag_window_action = "resize_tl"
            elif math.hypot(event.x - br_x, event.y - br_y) < tol:
                self._drag_window_action = "resize_br"
            elif math.hypot(event.x - br_x, event.y - tl_y) < tol:
                self._drag_window_action = "resize_tr"
            elif math.hypot(event.x - tl_x, event.y - br_y) < tol:
                self._drag_window_action = "resize_bl"
            elif tl_x <= event.x <= br_x and tl_y <= event.y <= br_y:
                self._drag_window_action = "move"
                self._drag_window_anchor = (math_pt.x - w.center.x, math_pt.y - w.center.y)
            else:
                self._drag_window_action = None

            self._drag_window_start_win = ClipWindow(w.x_min, w.y_min, w.x_max, w.y_max)

    def _on_canvas_lmb_drag(self, event):
        math_pt = self._canvas_to_math(event.x, event.y)
        mode = self.mouse_mode.get()

        if mode == "draw" and self._drag_start_pt:
            self._drag_preview_pt = math_pt
            self._redraw_canvas()

        elif mode == "window" and self._drag_window_action and self._drag_window_start_win:
            w = self.clip_window
            act = self._drag_window_action

            if act == "move" and self._drag_window_anchor:
                new_cx = math_pt.x - self._drag_window_anchor[0]
                new_cy = math_pt.y - self._drag_window_anchor[1]
                half_w = self._drag_window_start_win.width / 2.0
                half_h = self._drag_window_start_win.height / 2.0
                self.clip_window = ClipWindow(new_cx - half_w, new_cy - half_h, new_cx + half_w, new_cy + half_h)

            elif act == "resize_br":
                self.clip_window = ClipWindow(w.x_min, math_pt.y, math_pt.x, w.y_max)
            elif act == "resize_tl":
                self.clip_window = ClipWindow(math_pt.x, w.y_min, w.x_max, math_pt.y)
            elif act == "resize_tr":
                self.clip_window = ClipWindow(w.x_min, w.y_min, math_pt.x, math_pt.y)
            elif act == "resize_bl":
                self.clip_window = ClipWindow(math_pt.x, math_pt.y, w.x_max, w.y_max)

            self._sync_window_vars()
            self._recalculate_clipping()

    def _on_canvas_lmb_up(self, event):
        mode = self.mouse_mode.get()

        if mode == "draw" and self._drag_start_pt:
            math_pt = self._canvas_to_math(event.x, event.y)
            if self._drag_start_pt.distance_to(math_pt) > 5.0:
                new_id = f"s_{len(self.segments)+1}"
                palette = ["#2563EB", "#7C3AED", "#DB2777", "#EA580C", "#059669", "#0284C7"]
                color = palette[len(self.segments) % len(palette)]
                new_idx = len(self.segments)
                self.segments.append(Segment(self._drag_start_pt.round(1), math_pt.round(1), id=new_id, color=color))
                self._recalculate_clipping(auto_select_index=new_idx)

            self._drag_start_pt = None
            self._drag_preview_pt = None
            self._redraw_canvas()

        elif mode == "window":
            self._drag_window_action = None
            self._drag_window_start_win = None

    def _on_canvas_rmb_down(self, event):
        self._pan_start = (event.x, event.y)

    def _on_canvas_rmb_drag(self, event):
        if self._pan_start:
            dx = event.x - self._pan_start[0]
            dy = event.y - self._pan_start[1]
            self.view_offset_x -= dx / self.view_scale
            self.view_offset_y += dy / self.view_scale
            self._pan_start = (event.x, event.y)
            self._redraw_canvas()

    def _on_canvas_mousewheel(self, event):
        factor = 1.15 if event.delta > 0 else (1.0 / 1.15)
        self._zoom(factor, event.x, event.y)

    def _zoom(self, factor: float, cx: int, cy: int):
        new_scale = max(0.2, min(20.0, self.view_scale * factor))
        math_before = self._canvas_to_math(cx, cy)
        self.view_scale = new_scale
        math_after = self._canvas_to_math(cx, cy)
        self.view_offset_x += (math_before.x - math_after.x)
        self.view_offset_y += (math_before.y - math_after.y)
        self._redraw_canvas()

    def _zoom_in(self):
        cw = self.canvas.winfo_width() // 2
        ch = self.canvas.winfo_height() // 2
        self._zoom(1.25, cw, ch)

    def _zoom_out(self):
        cw = self.canvas.winfo_width() // 2
        ch = self.canvas.winfo_height() // 2
        self._zoom(1 / 1.25, cw, ch)

    def _reset_view(self):
        self.view_scale = 2.4
        self.view_offset_x = 0.0
        self.view_offset_y = 0.0
        self._redraw_canvas()

    def _on_canvas_mouse_move(self, event):
        math_pt = self._canvas_to_math(event.x, event.y)
        code = self.clip_window.outcode(math_pt)
        bin_str = code_to_binary_str(code)
        human_str = code_to_human_str(code)

        self.lbl_status_pos.config(text=f"X: {math_pt.x:6.1f},  Y: {math_pt.y:6.1f}")
        self.lbl_status_zone.config(text=f"Код зоны: {bin_str} ({human_str})")

    # -----------------------------------------------------------------------
    # Пресеты и управление
    # -----------------------------------------------------------------------

    def _load_preset_textbook(self):
        self.clip_window, self.segments = preset_textbook()
        self.selected_segment_index = None
        self._sync_window_vars()
        self._recalculate_clipping()
        self._reset_view()

    def _load_preset_star(self):
        count = max(4, min(120, self.var_gen_count.get()))
        self.segments = preset_star(self.clip_window, count=count)
        self.selected_segment_index = None
        self._recalculate_clipping()

    def _load_preset_grid(self):
        density = max(3, min(25, int(math.sqrt(self.var_gen_count.get()) * 2)))
        self.segments = preset_grid(self.clip_window, density=density)
        self.selected_segment_index = None
        self._recalculate_clipping()

    def _load_preset_random(self):
        count = max(1, min(200, self.var_gen_count.get()))
        self.segments = preset_random(self.clip_window, count=count)
        self.selected_segment_index = None
        self._recalculate_clipping()

    def _clear_all_segments(self):
        self.segments = []
        self.clip_results = []
        self.selected_segment_index = None
        self._recalculate_clipping()

    def _on_add_segment_manual(self):
        try:
            p1 = Point(self.var_seg_x1.get(), self.var_seg_y1.get())
            p2 = Point(self.var_seg_x2.get(), self.var_seg_y2.get())
        except Exception as e:
            messagebox.showerror("Ошибка", f"Некорректные координаты отрезка: {e}")
            return

        seg_id = f"s_{len(self.segments)+1}"
        palette = ["#2563EB", "#7C3AED", "#DB2777", "#EA580C", "#059669", "#0284C7"]
        color = palette[len(self.segments) % len(palette)]
        new_idx = len(self.segments)
        self.segments.append(Segment(p1, p2, id=seg_id, color=color))
        self._recalculate_clipping(auto_select_index=new_idx)

    def _on_apply_window_coords(self):
        try:
            xmin = self.var_win_xmin.get()
            xmax = self.var_win_xmax.get()
            ymin = self.var_win_ymin.get()
            ymax = self.var_win_ymax.get()
            if xmin == xmax or ymin == ymax:
                raise ValueError("Ширина или высота окна не могут быть равны нулю!")
            self.clip_window = ClipWindow(xmin, ymin, xmax, ymax)
            self._sync_window_vars()
            self._recalculate_clipping()
        except Exception as e:
            messagebox.showerror("Ошибка", f"Некорректные координаты окна: {e}")

    def _on_center_window(self):
        w = self.clip_window.width
        h = self.clip_window.height
        self.clip_window = ClipWindow(-w/2.0, -h/2.0, w/2.0, h/2.0)
        self._sync_window_vars()
        self._recalculate_clipping()

    def _sync_window_vars(self):
        self.var_win_xmin.set(round(self.clip_window.x_min, 1))
        self.var_win_xmax.set(round(self.clip_window.x_max, 1))
        self.var_win_ymin.set(round(self.clip_window.y_min, 1))
        self.var_win_ymax.set(round(self.clip_window.y_max, 1))

    def _on_algorithm_changed(self):
        self._recalculate_clipping()

    # -----------------------------------------------------------------------
    # Экспорт изображения в файл
    # -----------------------------------------------------------------------

    def _export_png(self):
        file_path = filedialog.asksaveasfilename(
            title="Экспорт результата в PNG",
            defaultextension=".png",
            filetypes=[("PNG Image", "*.png"), ("All Files", "*.*")]
        )
        if not file_path:
            return

        img = self.render_to_image(width=1600, height=1000)
        img.save(file_path, "PNG")
        messagebox.showinfo("Успех", f"Изображение сохранено в:\n{file_path}")

    def render_to_image(self, width: int = 1600, height: int = 1000) -> Image.Image:
        """Рендерит сцену в Pillow Image для сохранения скриншота."""
        img = Image.new("RGB", (width, height), "#FFFFFF")
        draw = ImageDraw.Draw(img)

        try:
            from PIL import ImageFont
            font_main = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
            font_bold = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
            font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
        except Exception:
            font_main = font_bold = font_small = None

        w = self.clip_window
        scale_x = (width * 0.70) / max(10.0, w.width * 2.0)
        scale_y = (height * 0.70) / max(10.0, w.height * 2.0)
        scale = min(scale_x, scale_y)

        def to_img(x: float, y: float) -> Tuple[float, float]:
            ix = (width / 2.0) + (x - w.center.x) * scale
            iy = (height / 2.0) - (y - w.center.y) * scale
            return ix, iy

        step = 50.0
        grid_start_x = math.floor((w.center.x - (width / scale) / 2) / step) * step
        grid_end_x = math.ceil((w.center.x + (width / scale) / 2) / step) * step
        grid_start_y = math.floor((w.center.y - (height / scale) / 2) / step) * step
        grid_end_y = math.ceil((w.center.y + (height / scale) / 2) / step) * step

        # Координатная сетка
        gx = grid_start_x
        while gx <= grid_end_x:
            ix, _ = to_img(gx, 0)
            draw.line([(ix, 0), (ix, height)], fill="#F1F5F9", width=1)
            if font_small and gx != 0:
                draw.text((ix + 2, height - 18), f"{gx:.0f}", fill="#94A3B8", font=font_small)
            gx += step

        gy = grid_start_y
        while gy <= grid_end_y:
            _, iy = to_img(0, gy)
            draw.line([(0, iy), (width, iy)], fill="#F1F5F9", width=1)
            if font_small and gy != 0:
                draw.text((12, iy - 14), f"{gy:.0f}", fill="#94A3B8", font=font_small)
            gy += step

        # Оси координат
        ox, oy = to_img(0, 0)
        draw.line([(0, oy), (width, oy)], fill="#CBD5E1", width=2)
        draw.line([(ox, 0), (ox, height)], fill="#CBD5E1", width=2)
        if font_bold:
            draw.text((width - 24, oy - 20), "X", fill="#64748B", font=font_bold)
            draw.text((ox + 8, 8), "Y", fill="#64748B", font=font_bold)

        # Отсекающее окно и направляющие линий 9 зон
        tl = to_img(w.x_min, w.y_max)
        br = to_img(w.x_max, w.y_min)
        draw.rectangle([tl, br], fill="#F0FDF4", outline="#2563EB", width=3)

        draw.line([(tl[0], 0), (tl[0], height)], fill="#BFDBFE", width=1)
        draw.line([(br[0], 0), (br[0], height)], fill="#BFDBFE", width=1)
        draw.line([(0, tl[1]), (width, tl[1])], fill="#BFDBFE", width=1)
        draw.line([(0, br[1]), (width, br[1])], fill="#BFDBFE", width=1)

        # Коды 9 зон Сазерленда-Коэна
        zones = [
            (w.x_min - 35, w.y_max + 25, "0011 (Л+В)", False),
            (w.center.x,   w.y_max + 25, "0010 (В)",     False),
            (w.x_max + 35, w.y_max + 25, "1010 (П+В)", False),

            (w.x_min - 35, w.center.y,   "0001 (Л)",     False),
            (w.center.x,   w.center.y,   "0000 [ОКНО]",  True),
            (w.x_max + 35, w.center.y,   "1000 (П)",     False),

            (w.x_min - 35, w.y_min - 25, "0101 (Л+Н)", False),
            (w.center.x,   w.y_min - 25, "0100 (Н)",     False),
            (w.x_max + 35, w.y_min - 25, "1100 (П+Н)", False),
        ]
        for zx, zy, text_label, is_win in zones:
            cx, cy = to_img(zx, zy)
            cx = max(40, min(width - 80, cx))
            cy = max(25, min(height - 25, cy))
            color_txt = "#15803D" if is_win else "#475569"
            f_use = font_bold if is_win else font_main
            if f_use:
                draw.text((cx - 30, cy - 8), text_label, fill=color_txt, font=f_use)

        # Отрезки сцены
        for res in self.clip_results:
            orig = res.original_segment
            p1 = to_img(orig.p1.x, orig.p1.y)
            p2 = to_img(orig.p2.x, orig.p2.y)

            # Исходный отрезок (пунктир)
            draw.line([p1, p2], fill="#94A3B8", width=2)

            # Концевые точки исходного отрезка
            r_pt = 3.5
            draw.ellipse([p1[0]-r_pt, p1[1]-r_pt, p1[0]+r_pt, p1[1]+r_pt], fill="#64748B", outline=None)
            draw.ellipse([p2[0]-r_pt, p2[1]-r_pt, p2[0]+r_pt, p2[1]+r_pt], fill="#64748B", outline=None)

            # Подпись ID отрезка
            if font_bold and orig.id:
                mx = (p1[0] + p2[0]) / 2.0 + 6
                my = (p1[1] + p2[1]) / 2.0 - 12
                draw.text((mx, my), orig.id, fill="#1E293B", font=font_bold)

            # Видимая часть (отсеченный отрезок)
            if res.visible and res.clipped_segment:
                c1 = to_img(res.clipped_segment.p1.x, res.clipped_segment.p1.y)
                c2 = to_img(res.clipped_segment.p2.x, res.clipped_segment.p2.y)
                color = orig.color if orig.color else "#10B981"
                draw.line([c1, c2], fill=color, width=4)

                r = 4.0
                draw.ellipse([c1[0]-r, c1[1]-r, c1[0]+r, c1[1]+r], fill=color, outline="#FFFFFF", width=2)
                draw.ellipse([c2[0]-r, c2[1]-r, c2[0]+r, c2[1]+r], fill=color, outline="#FFFFFF", width=2)

                # Точки пересечения с границами
                if res.status == "частично_отсечен":
                    for pt_m, pt_c in [(res.clipped_segment.p1, c1), (res.clipped_segment.p2, c2)]:
                        if (math.isclose(pt_m.x, self.clip_window.x_min, abs_tol=0.2) or
                            math.isclose(pt_m.x, self.clip_window.x_max, abs_tol=0.2) or
                            math.isclose(pt_m.y, self.clip_window.y_min, abs_tol=0.2) or
                            math.isclose(pt_m.y, self.clip_window.y_max, abs_tol=0.2)):
                            r_ip = 5.0
                            draw.ellipse(
                                [pt_c[0]-r_ip, pt_c[1]-r_ip, pt_c[0]+r_ip, pt_c[1]+r_ip],
                                fill="#F59E0B", outline="#FFFFFF", width=2
                            )

        return img


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
