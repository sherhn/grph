"""
Графический интерфейс для лабораторной работы №12 «Алгоритмы построения кривых и поверхностей».

Вариант 12 (пункты 1, 2, 4 и обязательный 6 задания). Обеспечивает:
1. Построение квадратичной кривой Безье: произвольное число вершин,
   поэтапное выполнение с расчетом промежуточных вершин, выбор параметра t;
2. Построение кубической кривой Безье: те же возможности;
4. Построение поверхности Безье: произвольный массив исходных вершин (сетка R x C),
   выбор параметра разбиения (плотность сетки 2^k), 3D-визуализация с вращением;
6. Отображение точек исходного контрольного полигона, вершин уточненного
   контрольного полигона и выбор количества разбиений.
"""

from __future__ import annotations

import math
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import (
    Point2D,
    Point3D,
    CurveBuildResult,
    SurfaceBuildResult,
    bezier_curve_to_obj,
    bezier_surface_to_obj,
    build_bezier_quadratic,
    build_bezier_cubic,
    build_bezier_surface,
    default_surface_grid,
)


class App(tk.Tk):
    MIN_SUBDIVISIONS = 0
    MAX_SUBDIVISIONS = 6

    def __init__(self):
        super().__init__()
        self.title("Лабораторная работа №12 — Построение кривых и поверхностей (Вариант 12)")

        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        win_w = min(1320, max(1020, int(screen_w * 0.72)))
        win_h = min(860, max(680, int(screen_h * 0.75)))
        pos_x = max(0, (screen_w - win_w) // 2)
        pos_y = max(0, (screen_h - win_h) // 2)
        self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.minsize(960, 620)

        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except Exception:
            pass

        self.style.configure("Status.TLabel", font=("Helvetica", 9))

        # Исходные контрольные вершины (наглядный стартовый полигон из 4 вершин)
        self.control_points: List[Point2D] = [
            Point2D(-180.0, -90.0),
            Point2D(-110.0, 140.0),
            Point2D(90.0, 130.0),
            Point2D(190.0, -100.0),
        ]
        self.selected_index: Optional[int] = None
        self.dragging_index: Optional[int] = None

        # Состояние поверхности Безье (3D сетка контрольных точек)
        self.surface_grid: List[List[Point3D]] = default_surface_grid(4, 4)
        self.selected_cell: Optional[Tuple[int, int]] = None
        self.surf_yaw: float = 35.0
        self.surf_pitch: float = 25.0
        self._rot_last: Optional[Tuple[int, int]] = None

        # Параметры алгоритмов (пункты 1в, 2в, 4б и 6в задания)
        self.var_algorithm = tk.StringVar(value="bezier_cubic")  # bezier_quad, bezier_cubic, bezier_surface
        self.var_subdivisions = tk.IntVar(value=2)
        self.var_t = tk.DoubleVar(value=0.5)
        self.var_t_label = tk.StringVar(value="0.50")

        # Размер сетки для поверхности Безье (пункт 4а)
        self.var_surf_rows = tk.StringVar(value="4")
        self.var_surf_cols = tk.StringVar(value="4")

        # Параметры отображения (пункт 6а, 6б задания)
        self.var_show_original = tk.BooleanVar(value=True)
        self.var_show_refined = tk.BooleanVar(value=True)

        # Поля ввода координат вершины
        self.var_pt_x = tk.StringVar(value="")
        self.var_pt_y = tk.StringVar(value="")
        self.var_pt_z = tk.StringVar(value="")

        self.current_result: Optional[CurveBuildResult] = None
        self.current_surface_result: Optional[SurfaceBuildResult] = None

        self._build_layout()
        self._sync_points_tree()
        self._recalculate()

    # -----------------------------------------------------------------------
    # Построение интерфейса
    # -----------------------------------------------------------------------

    def _build_layout(self):
        main_frame = ttk.Frame(self, padding=6)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Левая панель управления с прокруткой на малых экранах
        sidebar_container = ttk.Frame(main_frame, width=340)
        sidebar_container.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))
        sidebar_container.pack_propagate(False)

        self._sb_canvas = tk.Canvas(sidebar_container, highlightthickness=0, bd=0)
        sb_scroll = ttk.Scrollbar(sidebar_container, orient="vertical", command=self._sb_canvas.yview)
        sb_inner = ttk.Frame(self._sb_canvas)

        sb_win_id = self._sb_canvas.create_window((0, 0), window=sb_inner, anchor="nw")
        sb_inner.bind(
            "<Configure>",
            lambda e: self._sb_canvas.configure(scrollregion=self._sb_canvas.bbox("all")),
        )
        self._sb_canvas.bind(
            "<Configure>",
            lambda e: self._sb_canvas.itemconfig(sb_win_id, width=e.width),
        )
        self._sb_canvas.configure(yscrollcommand=sb_scroll.set)

        self._sb_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        def _on_sb_wheel(event):
            x, y = self.winfo_pointerxy()
            w = self.winfo_containing(x, y)
            curr = w
            inside = False
            while curr is not None:
                if curr == sidebar_container or curr == self._sb_canvas:
                    inside = True
                    break
                curr = curr.master
            if not inside or isinstance(w, ttk.Treeview) or isinstance(w, tk.Text):
                return
            if event.num == 4 or (hasattr(event, "delta") and event.delta > 0):
                self._sb_canvas.yview_scroll(-2, "units")
            elif event.num == 5 or (hasattr(event, "delta") and event.delta < 0):
                self._sb_canvas.yview_scroll(2, "units")

        self.bind_all("<Button-4>", _on_sb_wheel, add="+")
        self.bind_all("<Button-5>", _on_sb_wheel, add="+")
        self.bind_all("<MouseWheel>", _on_sb_wheel, add="+")

        # 1. Алгоритм построения (пункты 1, 2, 4 задания)
        alg_lf = ttk.LabelFrame(sb_inner, text=" Алгоритм построения ", padding=6)
        alg_lf.pack(fill=tk.X, padx=2, pady=(0, 4))

        ttk.Radiobutton(
            alg_lf, text="Квадратичная кривая Безье",
            variable=self.var_algorithm, value="bezier_quad",
            command=self._on_algorithm_changed,
        ).pack(anchor="w", pady=1)

        ttk.Radiobutton(
            alg_lf, text="Кубическая кривая Безье",
            variable=self.var_algorithm, value="bezier_cubic",
            command=self._on_algorithm_changed,
        ).pack(anchor="w", pady=1)

        ttk.Radiobutton(
            alg_lf, text="Поверхность Безье",
            variable=self.var_algorithm, value="bezier_surface",
            command=self._on_algorithm_changed,
        ).pack(anchor="w", pady=1)

        # 2. Параметры разбиения (пункты 1в, 2в, 4б и 6в задания)
        param_lf = ttk.LabelFrame(sb_inner, text=" Параметры разбиения ", padding=6)
        param_lf.pack(fill=tk.X, padx=2, pady=(0, 4))

        row_k = ttk.Frame(param_lf)
        row_k.pack(fill=tk.X, pady=1)
        ttk.Label(row_k, text="Количество разбиений:").pack(side=tk.LEFT)
        ttk.Button(row_k, text="+", width=3, command=self._inc_subdiv).pack(side=tk.RIGHT, padx=(2, 0))
        self.lbl_subdiv = ttk.Label(row_k, textvariable=self.var_subdivisions, width=3, anchor="center")
        self.lbl_subdiv.pack(side=tk.RIGHT, padx=2)
        ttk.Button(row_k, text="-", width=3, command=self._dec_subdiv).pack(side=tk.RIGHT, padx=(0, 2))

        row_t = ttk.Frame(param_lf)
        row_t.pack(fill=tk.X, pady=(3, 0))
        ttk.Label(row_t, text="Параметр t:").pack(side=tk.LEFT)
        self.lbl_t_val = ttk.Label(row_t, textvariable=self.var_t_label, width=5, anchor="e")
        self.lbl_t_val.pack(side=tk.RIGHT)
        self.scale_t = ttk.Scale(
            row_t, from_=0.05, to=0.95, variable=self.var_t,
            command=self._on_t_changed,
        )
        self.scale_t.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=6)

        # 3. Отображение (пункты 6а, 6б задания)
        disp_lf = ttk.LabelFrame(sb_inner, text=" Отображение ", padding=6)
        disp_lf.pack(fill=tk.X, padx=2, pady=(0, 4))

        ttk.Checkbutton(
            disp_lf, text="Исходный контрольный полигон",
            variable=self.var_show_original, command=self._redraw_canvas,
        ).pack(anchor="w", pady=1)
        ttk.Checkbutton(
            disp_lf, text="Уточненный полигон и вершины",
            variable=self.var_show_refined, command=self._redraw_canvas,
        ).pack(anchor="w", pady=1)

        # 4. Контрольные вершины (пункты 1а, 2а, 4а задания)
        pts_lf = ttk.LabelFrame(sb_inner, text=" Контрольные вершины ", padding=6)
        pts_lf.pack(fill=tk.X, padx=2, pady=(0, 4))

        # Размер сетки (отображается только в режиме поверхности Безье)
        self.surf_size_frame = ttk.Frame(pts_lf)
        ttk.Label(self.surf_size_frame, text="Сетка:").pack(side=tk.LEFT)
        ttk.Entry(self.surf_size_frame, textvariable=self.var_surf_rows, width=3).pack(side=tk.LEFT, padx=2)
        ttk.Label(self.surf_size_frame, text="x").pack(side=tk.LEFT)
        ttk.Entry(self.surf_size_frame, textvariable=self.var_surf_cols, width=3).pack(side=tk.LEFT, padx=2)
        ttk.Button(self.surf_size_frame, text="Создать сетку", command=self._on_rebuild_surface_grid).pack(
            side=tk.RIGHT, fill=tk.X, expand=True, padx=(4, 0)
        )

        self.grid_xy = ttk.Frame(pts_lf)
        self.grid_xy.pack(fill=tk.X, pady=1)
        self.grid_xy.columnconfigure(1, weight=1)
        self.grid_xy.columnconfigure(3, weight=1)
        self.grid_xy.columnconfigure(5, weight=1)

        ttk.Label(self.grid_xy, text="X:").grid(row=0, column=0, sticky="w", padx=2)
        self.entry_x = ttk.Entry(self.grid_xy, textvariable=self.var_pt_x, width=6)
        self.entry_x.grid(row=0, column=1, sticky="ew", padx=2)

        ttk.Label(self.grid_xy, text="Y:").grid(row=0, column=2, sticky="w", padx=(4, 2))
        self.entry_y = ttk.Entry(self.grid_xy, textvariable=self.var_pt_y, width=6)
        self.entry_y.grid(row=0, column=3, sticky="ew", padx=2)

        self.lbl_z = ttk.Label(self.grid_xy, text="Z:")
        self.entry_z = ttk.Entry(self.grid_xy, textvariable=self.var_pt_z, width=6)

        self.entry_x.bind("<Return>", lambda e: self._on_save_point())
        self.entry_y.bind("<Return>", lambda e: self._on_save_point())
        self.entry_z.bind("<Return>", lambda e: self._on_save_point())

        self.btn_save_pt = ttk.Button(pts_lf, text="Добавить", command=self._on_save_point)
        self.btn_save_pt.pack(fill=tk.X, pady=(3, 4))

        tree_frame = ttk.Frame(pts_lf)
        tree_frame.pack(fill=tk.X, pady=1)
        tree_scroll = ttk.Scrollbar(tree_frame, orient="vertical")
        self.tree_points = ttk.Treeview(
            tree_frame,
            columns=("id", "coords"),
            show="headings",
            height=4,
            selectmode="browse",
            yscrollcommand=tree_scroll.set,
        )
        tree_scroll.config(command=self.tree_points.yview)
        self.tree_points.heading("id", text="Точка")
        self.tree_points.heading("coords", text="Координаты")
        self.tree_points.column("id", width=75, anchor="center")
        self.tree_points.column("coords", width=180, anchor="w")
        self.tree_points.tag_configure("new_item", foreground="#2563EB", font=("Helvetica", 9, "bold"))
        self.tree_points.bind("<<TreeviewSelect>>", self._on_tree_select)

        self.tree_points.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.row_pt_btns = ttk.Frame(pts_lf)
        self.row_pt_btns.pack(fill=tk.X, pady=(3, 0))
        self.btn_delete_pt = ttk.Button(self.row_pt_btns, text="Удалить", command=self._on_delete_point)
        self.btn_delete_pt.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))
        ttk.Button(self.row_pt_btns, text="Очистить", command=self._on_clear_points).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0)
        )

        # 5. Промежуточные вершины текущего этапа (пункты 1б, 2б задания)
        interm_lf = ttk.LabelFrame(sb_inner, text=" Промежуточные вершины этапа ", padding=6)
        interm_lf.pack(fill=tk.X, padx=2, pady=(0, 4))

        interm_wrap = ttk.Frame(interm_lf)
        interm_wrap.pack(fill=tk.X)
        interm_scroll = ttk.Scrollbar(interm_wrap, orient="vertical")
        self.txt_interm = tk.Text(
            interm_wrap, height=5, width=32, wrap="none",
            font=("Courier New", 9), state="disabled",
            yscrollcommand=interm_scroll.set,
            bg="#F8FAFC", relief="flat", borderwidth=1,
        )
        interm_scroll.config(command=self.txt_interm.yview)
        self.txt_interm.pack(side=tk.LEFT, fill=tk.X, expand=True)
        interm_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        obj_lf = ttk.LabelFrame(sb_inner, text=" Сохранение в OBJ ", padding=6)
        obj_lf.pack(fill=tk.X, padx=2, pady=(0, 4))

        ttk.Button(obj_lf, text="Сохранить объект в OBJ...", command=self._on_save_obj).pack(fill=tk.X)

        # Правая область: холст + строка состояния
        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            right_frame, bg="#FFFFFF",
            highlightthickness=1, highlightbackground="#CBD5E1",
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.canvas.bind("<Configure>", lambda e: self._redraw_canvas())
        self.canvas.bind("<ButtonPress-1>", self._on_canvas_press)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
        self.canvas.bind("<Motion>", self._on_canvas_motion)

        status_bar = ttk.Frame(self, relief="sunken", padding=(6, 3))
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        self.lbl_coords = ttk.Label(status_bar, text="Координаты: (0, 0)", width=26, style="Status.TLabel")
        self.lbl_coords.pack(side=tk.LEFT)
        self.lbl_info = ttk.Label(
            status_bar,
            text="ЛКМ по пустому месту: добавить вершину | Перетаскивание вершины: изменить положение",
            style="Status.TLabel",
        )
        self.lbl_info.pack(side=tk.RIGHT)

    # -----------------------------------------------------------------------
    # Преобразование координат (математические <-> экранные)
    # -----------------------------------------------------------------------

    def _math_to_canvas(self, x: float, y: float) -> Tuple[float, float]:
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        return (cw / 2.0 + x, ch / 2.0 - y)

    def _canvas_to_math(self, cx: float, cy: float) -> Point2D:
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        return Point2D(round(cx - cw / 2.0), round(ch / 2.0 - cy))

    # -----------------------------------------------------------------------
    # Управление параметрами и списком вершин
    # -----------------------------------------------------------------------

    def _is_surface_mode(self) -> bool:
        return self.var_algorithm.get() == "bezier_surface"

    def _on_algorithm_changed(self):
        alg = self.var_algorithm.get()
        # Параметр t используется только кривыми Безье (пункты 1в, 2в)
        is_bezier_curve = alg in ("bezier_quad", "bezier_cubic")
        self.scale_t.configure(state="normal" if is_bezier_curve else "disabled")

        if alg == "bezier_surface":
            self.surf_size_frame.pack(before=self.grid_xy, fill=tk.X, pady=(0, 4))
            self.lbl_z.grid(row=0, column=4, sticky="w", padx=(4, 2))
            self.entry_z.grid(row=0, column=5, sticky="ew", padx=2)
            self.row_pt_btns.pack_forget()
            self.lbl_info.config(
                text="Перетаскивание ЛКМ: вращение 3D-вида | Клик по вершине: выбор точки сетки"
            )
        else:
            self.surf_size_frame.pack_forget()
            self.lbl_z.grid_forget()
            self.entry_z.grid_forget()
            self.row_pt_btns.pack(fill=tk.X, pady=(3, 0))
            self.lbl_info.config(
                text="ЛКМ по пустому месту: добавить вершину | Перетаскивание вершины: изменить положение"
            )

        self._sync_points_tree()
        self._recalculate()

    def _on_rebuild_surface_grid(self):
        try:
            rows = int(self.var_surf_rows.get().strip())
            cols = int(self.var_surf_cols.get().strip())
        except ValueError:
            messagebox.showwarning("Ошибка ввода", "Введите целые размеры сетки (от 2 до 8).")
            return
        if rows < 2 or cols < 2 or rows > 8 or cols > 8:
            messagebox.showwarning("Ошибка размера", "Размер сетки должен быть от 2 до 8 по каждой оси.")
            return
        self.surface_grid = default_surface_grid(rows, cols)
        self.selected_cell = None
        self._sync_points_tree()
        self._recalculate()

    def _inc_subdiv(self):
        cur = self.var_subdivisions.get()
        if cur < self.MAX_SUBDIVISIONS:
            self.var_subdivisions.set(cur + 1)
            self._recalculate()

    def _dec_subdiv(self):
        cur = self.var_subdivisions.get()
        if cur > self.MIN_SUBDIVISIONS:
            self.var_subdivisions.set(cur - 1)
            self._recalculate()

    def _on_t_changed(self, _val):
        t_val = round(self.var_t.get(), 2)
        self.var_t.set(t_val)
        self.var_t_label.set(f"{t_val:.2f}")
        self._recalculate()

    def _sync_points_tree(self, auto_select: Optional[int] = None):
        self.tree_points.delete(*self.tree_points.get_children())

        if self._is_surface_mode():
            for i, row in enumerate(self.surface_grid):
                for j, pt in enumerate(row):
                    iid = f"{i},{j}"
                    self.tree_points.insert(
                        "", "end", iid=iid,
                        values=(f"P[{i},{j}]", f"({pt.x:.0f}, {pt.y:.0f}, {pt.z:.0f})"),
                    )
            if self.selected_cell is not None:
                si, sj = self.selected_cell
                if 0 <= si < len(self.surface_grid) and 0 <= sj < len(self.surface_grid[0]):
                    iid = f"{si},{sj}"
                    self.tree_points.selection_set(iid)
                    self.tree_points.see(iid)
                    self._update_entry_fields(None)
                    return
            self.selected_cell = (0, 0)
            self.tree_points.selection_set("0,0")
            self._update_entry_fields(None)
            return

        self.tree_points.insert(
            "", "end", iid="__new__",
            values=("[+]", "Новая вершина"),
            tags=("new_item",),
        )
        for idx, pt in enumerate(self.control_points):
            self.tree_points.insert(
                "", "end", iid=str(idx),
                values=(f"P{idx}", f"({pt.x:.0f}, {pt.y:.0f})"),
            )

        if auto_select is not None and 0 <= auto_select < len(self.control_points):
            self.selected_index = auto_select
            self.tree_points.selection_set(str(auto_select))
            self.tree_points.see(str(auto_select))
            self._update_entry_fields(auto_select)
        elif self.selected_index is not None and self.selected_index < len(self.control_points):
            self.tree_points.selection_set(str(self.selected_index))
            self.tree_points.see(str(self.selected_index))
            self._update_entry_fields(self.selected_index)
        else:
            self.selected_index = None
            self.tree_points.selection_set("__new__")
            self.tree_points.see("__new__")
            self._update_entry_fields(None)

    def _update_entry_fields(self, idx: Optional[int]):
        if self._is_surface_mode():
            if self.selected_cell is not None:
                si, sj = self.selected_cell
                pt = self.surface_grid[si][sj]
                self.var_pt_x.set(f"{pt.x:.0f}")
                self.var_pt_y.set(f"{pt.y:.0f}")
                self.var_pt_z.set(f"{pt.z:.0f}")
                self.btn_save_pt.config(text="Обновить вершину", state="normal")
            else:
                self.var_pt_x.set("")
                self.var_pt_y.set("")
                self.var_pt_z.set("")
                self.btn_save_pt.config(text="Обновить вершину", state="disabled")
            return

        if idx is None or idx < 0 or idx >= len(self.control_points):
            self.var_pt_x.set("")
            self.var_pt_y.set("")
            self.btn_save_pt.config(text="Добавить", state="normal")
            self.btn_delete_pt.config(state="disabled")
        else:
            pt = self.control_points[idx]
            self.var_pt_x.set(f"{pt.x:.0f}")
            self.var_pt_y.set(f"{pt.y:.0f}")
            self.btn_save_pt.config(text="Обновить", state="normal")
            self.btn_delete_pt.config(state="normal")

    def _on_tree_select(self, _event):
        sel = self.tree_points.selection()
        if not sel:
            return
        iid = sel[0]
        if self._is_surface_mode():
            parts = iid.split(",")
            self.selected_cell = (int(parts[0]), int(parts[1]))
            self._update_entry_fields(None)
            self._redraw_canvas()
            return

        if iid == "__new__":
            self.selected_index = None
            self._update_entry_fields(None)
        else:
            idx = int(iid)
            self.selected_index = idx
            self._update_entry_fields(idx)
        self._redraw_canvas()

    def _on_save_point(self):
        if self._is_surface_mode():
            if self.selected_cell is None:
                return
            try:
                x = float(self.var_pt_x.get().strip().replace(",", "."))
                y = float(self.var_pt_y.get().strip().replace(",", "."))
                z = float(self.var_pt_z.get().strip().replace(",", "."))
            except ValueError:
                messagebox.showwarning("Ошибка ввода", "Введите корректные числовые координаты X, Y и Z.")
                return
            si, sj = self.selected_cell
            self.surface_grid[si][sj] = Point3D(x, y, z)
            self._sync_points_tree()
            self._recalculate()
            return

        try:
            x = float(self.var_pt_x.get().strip().replace(",", "."))
            y = float(self.var_pt_y.get().strip().replace(",", "."))
        except ValueError:
            messagebox.showwarning("Ошибка ввода", "Введите корректные числовые координаты X и Y.")
            return

        new_pt = Point2D(x, y)
        if self.selected_index is None:
            self.control_points.append(new_pt)
            new_idx = len(self.control_points) - 1
            self._sync_points_tree(auto_select=new_idx)
        else:
            self.control_points[self.selected_index] = new_pt
            self._sync_points_tree(auto_select=self.selected_index)

        self._recalculate()

    def _on_delete_point(self):
        if self.selected_index is None or self.selected_index >= len(self.control_points):
            return
        self.control_points.pop(self.selected_index)
        self.selected_index = None
        self._sync_points_tree()
        self._recalculate()

    def _on_clear_points(self):
        self.control_points.clear()
        self.selected_index = None
        self._sync_points_tree()
        self._recalculate()

    # -----------------------------------------------------------------------
    # Пересчет кривой, поверхности и промежуточных вершин
    # -----------------------------------------------------------------------

    def _recalculate(self):
        alg = self.var_algorithm.get()
        k = self.var_subdivisions.get()
        t = self.var_t.get()

        if alg == "bezier_surface":
            self.current_surface_result = build_bezier_surface(self.surface_grid, subdivisions=k)
            self.current_result = None
        elif alg == "bezier_quad":
            self.current_result = build_bezier_quadratic(self.control_points, subdivisions=k, t=t)
            self.current_surface_result = None
        else:
            self.current_result = build_bezier_cubic(self.control_points, subdivisions=k, t=t)
            self.current_surface_result = None

        self._update_intermediate_panel()
        self._redraw_canvas()

    def _update_intermediate_panel(self):
        self.txt_interm.configure(state="normal")
        self.txt_interm.delete("1.0", tk.END)

        k = self.var_subdivisions.get()
        if self._is_surface_mode():
            r = len(self.surface_grid)
            c = len(self.surface_grid[0]) if r > 0 else 0
            if k == 0:
                self.txt_interm.insert(
                    tk.END, f"Сетка: {r} x {c}\nЭтап 0: исходная сетка.\nУвеличьте разбиение (+)."
                )
            elif self.current_surface_result and self.current_surface_result.surface_grid:
                sg = self.current_surface_result.surface_grid
                sr, sc = len(sg), len(sg[0])
                lines = [f"Сетка полигона: {r} x {c}", f"Узлов поверхности: {sr} x {sc}"]
                mid_i, mid_j = sr // 2, sc // 2
                pc = sg[mid_i][mid_j]
                lines.append(f"p(0.5,0.5)=({pc.x:.1f},{pc.y:.1f},{pc.z:.1f})")
                p00 = sg[0][0]
                lines.append(f"p(0.0,0.0)=({p00.x:.1f},{p00.y:.1f},{p00.z:.1f})")
                p11 = sg[-1][-1]
                lines.append(f"p(1.0,1.0)=({p11.x:.1f},{p11.y:.1f},{p11.z:.1f})")
                self.txt_interm.insert(tk.END, "\n".join(lines))
            self.txt_interm.configure(state="disabled")
            return

        if not self.control_points:
            self.txt_interm.insert(tk.END, "Нет контрольных вершин.")
        elif len(self.control_points) < 2:
            self.txt_interm.insert(tk.END, "Добавьте минимум 2 вершины.")
        elif k == 0:
            self.txt_interm.insert(tk.END, "Этап 0: исходный полигон.\nУвеличьте разбиение (+).")
        elif self.current_result and self.current_result.intermediate_vertices:
            lines = []
            for v in self.current_result.intermediate_vertices:
                lines.append(f"{v.label:<10} = ({v.point.x:6.1f}, {v.point.y:6.1f})")
            self.txt_interm.insert(tk.END, "\n".join(lines))
        else:
            self.txt_interm.insert(tk.END, "Промежуточных вершин нет.")

        self.txt_interm.configure(state="disabled")

    # -----------------------------------------------------------------------
    # Отрисовка на холсте
    # -----------------------------------------------------------------------

    def _project_3d(self, p: Point3D, cw: int, ch: int) -> Tuple[float, float]:
        """Ортогональная 3D->2D проекция с учетом углов поворота камеры."""
        yaw = math.radians(self.surf_yaw)
        pitch = math.radians(self.surf_pitch)
        # Поворот вокруг оси Y (yaw)
        x1 = p.x * math.cos(yaw) + p.z * math.sin(yaw)
        z1 = -p.x * math.sin(yaw) + p.z * math.cos(yaw)
        # Поворот вокруг оси X (pitch)
        y2 = p.y * math.cos(pitch) - z1 * math.sin(pitch)
        return (cw / 2.0 + x1, ch / 2.0 - y2)

    def _redraw_surface(self, cw: int, ch: int):
        res = self.current_surface_result
        if not res:
            return

        # 1. Уточненная поверхность Безье: каркасная сетка и узлы (пункт 6б)
        sg = res.surface_grid
        if sg:
            sr = len(sg)
            sc = len(sg[0])
            proj_s = [[self._project_3d(sg[i][j], cw, ch) for j in range(sc)] for i in range(sr)]

            # Изолинии по параметру u
            for i in range(sr):
                for j in range(sc - 1):
                    p1, p2 = proj_s[i][j], proj_s[i][j + 1]
                    self.canvas.create_line(p1[0], p1[1], p2[0], p2[1], fill="#059669", width=1.6)
            # Изолинии по параметру v
            for j in range(sc):
                for i in range(sr - 1):
                    p1, p2 = proj_s[i][j], proj_s[i + 1][j]
                    self.canvas.create_line(p1[0], p1[1], p2[0], p2[1], fill="#0D9488", width=1.6)

            # Узлы поверхности (пункт 6б)
            if self.var_show_refined.get() and sr * sc <= 300:
                for i in range(sr):
                    for j in range(sc):
                        cx, cy = proj_s[i][j]
                        self.canvas.create_oval(
                            cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5,
                            fill="#2563EB", outline="#FFFFFF", width=0.8,
                        )

        # 2. Исходный контрольный полигон (пункт 6а)
        cg = res.control_grid
        if self.var_show_original.get() and cg:
            cr = len(cg)
            cc = len(cg[0])
            proj_c = [[self._project_3d(cg[i][j], cw, ch) for j in range(cc)] for i in range(cr)]

            for i in range(cr):
                for j in range(cc - 1):
                    p1, p2 = proj_c[i][j], proj_c[i][j + 1]
                    self.canvas.create_line(p1[0], p1[1], p2[0], p2[1], fill="#94A3B8", width=1.4, dash=(4, 3))
            for j in range(cc):
                for i in range(cr - 1):
                    p1, p2 = proj_c[i][j], proj_c[i + 1][j]
                    self.canvas.create_line(p1[0], p1[1], p2[0], p2[1], fill="#94A3B8", width=1.4, dash=(4, 3))

            for i in range(cr):
                for j in range(cc):
                    cx, cy = proj_c[i][j]
                    is_sel = (self.selected_cell == (i, j))
                    if is_sel:
                        self.canvas.create_oval(cx - 7, cy - 7, cx + 7, cy + 7, outline="#F59E0B", width=2.2)
                    fill_c = "#D97706" if is_sel else "#1E293B"
                    self.canvas.create_oval(
                        cx - 4, cy - 4, cx + 4, cy + 4,
                        fill=fill_c, outline="#FFFFFF", width=1.2,
                    )
                    if cr * cc <= 25 or is_sel:
                        self.canvas.create_text(
                            cx + 14, cy - 10, text=f"P[{i},{j}]",
                            fill=fill_c, font=("Helvetica", 8, "bold"),
                        )

    def _redraw_canvas(self):
        self.canvas.delete("all")
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 40 or ch < 40:
            return

        self._draw_grid(cw, ch)
        if self._is_surface_mode():
            self._redraw_surface(cw, ch)
            return

        res = self.current_result
        if not res:
            return

        # 1. Исходный контрольный полигон (пункт 6а)
        if self.var_show_original.get() and res.original_points:
            if len(res.original_points) >= 2:
                flat_orig = []
                for p in res.original_points:
                    flat_orig.extend(self._math_to_canvas(p.x, p.y))
                self.canvas.create_line(*flat_orig, fill="#94A3B8", width=1.5, dash=(5, 4))

            for idx, p in enumerate(res.original_points):
                cx, cy = self._math_to_canvas(p.x, p.y)
                is_sel = (self.selected_index == idx)
                if is_sel:
                    self.canvas.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, outline="#F59E0B", width=2.5)
                fill_c = "#D97706" if is_sel else "#1E293B"
                self.canvas.create_oval(cx - 4.5, cy - 4.5, cx + 4.5, cy + 4.5, fill=fill_c, outline="#FFFFFF", width=1.5)
                self.canvas.create_text(cx + 12, cy - 12, text=f"P{idx}", fill=fill_c, font=("Helvetica", 9, "bold"))

        k = self.var_subdivisions.get()

        # 2. Уточненный полигон и промежуточные вершины этапа (пункты 1б, 2б, 6б)
        if self.var_show_refined.get() and k > 0:
            # Вспомогательные хорды построения де Кастельжо на этапе k
            for p_a, p_b in res.construction_segments:
                ca = self._math_to_canvas(p_a.x, p_a.y)
                cb = self._math_to_canvas(p_b.x, p_b.y)
                self.canvas.create_line(ca[0], ca[1], cb[0], cb[1], fill="#F59E0B", width=1.2)

            # Уточненный контрольный полигон
            if len(res.refined_polygon) >= 2:
                flat_ref = []
                for p in res.refined_polygon:
                    flat_ref.extend(self._math_to_canvas(p.x, p.y))
                self.canvas.create_line(*flat_ref, fill="#3B82F6", width=1.5)

            for p in res.refined_polygon:
                cx, cy = self._math_to_canvas(p.x, p.y)
                self.canvas.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill="#2563EB", outline="#FFFFFF", width=1)

            # Промежуточные вершины построения и их подписи (при малом числе точек)
            if len(res.intermediate_vertices) <= 32:
                show_iv_labels = len(res.intermediate_vertices) <= 8
                for iv in res.intermediate_vertices:
                    cx, cy = self._math_to_canvas(iv.point.x, iv.point.y)
                    self.canvas.create_oval(cx - 3.5, cy - 3.5, cx + 3.5, cy + 3.5, fill="#EA580C", outline="#FFFFFF", width=1)
                    if show_iv_labels:
                        self.canvas.create_text(cx + 10, cy + 12, text=iv.label, fill="#C2410C", font=("Helvetica", 8))

        # 3. Результирующая кривая (для k > 0)
        if k > 0 and len(res.curve_points) >= 2:
            flat_curve = []
            for p in res.curve_points:
                flat_curve.extend(self._math_to_canvas(p.x, p.y))
            self.canvas.create_line(*flat_curve, fill="#059669", width=2.8, capstyle="round", joinstyle="round")

    def _draw_grid(self, cw: int, ch: int):
        step = 50
        ox, oy = self._math_to_canvas(0.0, 0.0)

        x = ox % step
        while x < cw:
            self.canvas.create_line(x, 0, x, ch, fill="#F1F5F9", width=1)
            x += step

        y = oy % step
        while y < ch:
            self.canvas.create_line(0, y, cw, y, fill="#F1F5F9", width=1)
            y += step

        # Координатные оси
        self.canvas.create_line(0, oy, cw, oy, fill="#CBD5E1", width=1.5)
        self.canvas.create_line(ox, 0, ox, ch, fill="#CBD5E1", width=1.5)
        self.canvas.create_text(cw - 14, oy - 12, text="X", fill="#64748B", font=("Helvetica", 9, "bold"))
        self.canvas.create_text(ox + 12, 14, text="Y", fill="#64748B", font=("Helvetica", 9, "bold"))

    def _on_save_obj(self):
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Сохранение объекта в OBJ",
            defaultextension=".obj",
            initialfile=f"{self.var_algorithm.get()}.obj",
            filetypes=[("Файлы OBJ", "*.obj"), ("Все файлы", "*.*")],
        )
        if not path:
            return
        if self._is_surface_mode():
            text = bezier_surface_to_obj(self.current_surface_result)
        else:
            text = bezier_curve_to_obj(self.current_result)
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as file:
                file.write(text)
        except OSError as error:
            messagebox.showerror(
                "Ошибка сохранения", f"Не удалось сохранить файл:\n{error}", parent=self
            )
            return
        messagebox.showinfo("Сохранение в OBJ", f"Объект сохранён в файл:\n{path}", parent=self)

    # -----------------------------------------------------------------------
    # Интерактивная работа мышью на холсте
    # -----------------------------------------------------------------------

    def _find_nearest_point(self, cx: float, cy: float, max_dist_px: float = 12.0) -> Optional[int]:
        best_idx = None
        best_d2 = max_dist_px * max_dist_px
        for idx, pt in enumerate(self.control_points):
            px, py = self._math_to_canvas(pt.x, pt.y)
            d2 = (px - cx) ** 2 + (py - cy) ** 2
            if d2 <= best_d2:
                best_d2 = d2
                best_idx = idx
        return best_idx

    def _find_nearest_surface_cell(self, cx: float, cy: float, max_dist_px: float = 12.0) -> Optional[Tuple[int, int]]:
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        best_cell = None
        best_d2 = max_dist_px * max_dist_px
        for i, row in enumerate(self.surface_grid):
            for j, pt in enumerate(row):
                px, py = self._project_3d(pt, cw, ch)
                d2 = (px - cx) ** 2 + (py - cy) ** 2
                if d2 <= best_d2:
                    best_d2 = d2
                    best_cell = (i, j)
        return best_cell

    def _on_canvas_press(self, event):
        if self._is_surface_mode():
            hit_cell = self._find_nearest_surface_cell(event.x, event.y)
            if hit_cell is not None:
                self.selected_cell = hit_cell
                self._sync_points_tree()
                self._redraw_canvas()
            self._rot_last = (event.x, event.y)
            return

        hit = self._find_nearest_point(event.x, event.y)
        if hit is not None:
            self.dragging_index = hit
            self._sync_points_tree(auto_select=hit)
            self._redraw_canvas()
        else:
            new_pt = self._canvas_to_math(event.x, event.y)
            self.control_points.append(new_pt)
            new_idx = len(self.control_points) - 1
            self.dragging_index = new_idx
            self._sync_points_tree(auto_select=new_idx)
            self._recalculate()

    def _on_canvas_drag(self, event):
        if self._is_surface_mode():
            if self._rot_last is None:
                return
            dx = event.x - self._rot_last[0]
            dy = event.y - self._rot_last[1]
            self._rot_last = (event.x, event.y)
            self.surf_yaw = (self.surf_yaw + dx * 0.6) % 360.0
            self.surf_pitch = max(-85.0, min(85.0, self.surf_pitch + dy * 0.6))
            self._redraw_canvas()
            return

        if self.dragging_index is None:
            return
        pt = self._canvas_to_math(event.x, event.y)
        self.control_points[self.dragging_index] = pt
        self._update_entry_fields(self.dragging_index)
        self.tree_points.item(
            str(self.dragging_index),
            values=(f"P{self.dragging_index}", f"({pt.x:.0f}, {pt.y:.0f})"),
        )
        self.lbl_coords.config(text=f"Координаты: ({pt.x:.0f}, {pt.y:.0f})")
        self._recalculate()

    def _on_canvas_release(self, _event):
        self.dragging_index = None
        self._rot_last = None

    def _on_canvas_motion(self, event):
        pt = self._canvas_to_math(event.x, event.y)
        self.lbl_coords.config(text=f"Координаты: ({pt.x:.0f}, {pt.y:.0f})")


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
