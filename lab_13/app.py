"""
Графический интерфейс для лабораторной работы №13 «Отсечение и закрашивание многоугольников».

Обеспечивает:
2. Задание произвольного многоугольника вершинами (клики по холсту, перетаскивание, таблица);
3. Задание вершинами отсекающего окна (выпуклого) с контролем выпуклости;
4. Вывод на растр результата отсечения (Сазерленд-Ходжман, контур Брезенхема);
5. Закрашивание результата заданным цветом:
   - построчное сканирование (scan-line);
   - XOR-заливка по четности;
   с переключателем метода и выбором цвета.

Растр: логический буфер RASTER_W x RASTER_H пикселей отображается на холсте
с увеличением в K раз (ImageTk.PhotoImage, масштаб NEAREST), K задается слайдером.
"""

from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox, colorchooser
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw, ImageTk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import (
    Point2D,
    FillResult,
    clip_polygon_sutherland_hodgman,
    polygon_is_convex,
    rasterize_polygon_outline,
    scanline_fill,
    xor_parity_fill,
    default_polygon,
    default_window,
)

RASTER_W = 300
RASTER_H = 220

COLOR_OUTLINE = "#0F172A"     # контур результата на растре
COLOR_POLYGON = "#94A3B8"     # исходный многоугольник (пунктир)
COLOR_WINDOW_OK = "#2563EB"   # выпуклое окно
COLOR_WINDOW_BAD = "#DC2626"  # невыпуклое окно
DEFAULT_FILL_COLOR = "#22C55E"


class App(tk.Tk):
    MIN_PIXEL_SIZE = 2
    MAX_PIXEL_SIZE = 6

    def __init__(self):
        super().__init__()
        self.title("Лабораторная работа №13 — Отсечение и закрашивание многоугольников")

        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        win_w = min(1280, max(1040, int(screen_w * 0.72)))
        win_h = min(840, max(680, int(screen_h * 0.78)))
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
        self.style.configure("ConvexOk.TLabel", foreground="#15803D", font=("Helvetica", 9, "bold"))
        self.style.configure("ConvexBad.TLabel", foreground="#DC2626", font=("Helvetica", 9, "bold"))

        # Вершины в растровых координатах (пиксели буфера, y вниз)
        self.polygon_points: List[Point2D] = default_polygon()
        self.window_points: List[Point2D] = default_window()
        self.var_edit_mode = tk.StringVar(value="polygon")  # polygon | window
        self.selected_index: Optional[int] = None
        self.dragging_index: Optional[int] = None

        # Параметры отображения
        self.var_show_polygon = tk.BooleanVar(value=True)
        self.var_show_window = tk.BooleanVar(value=True)
        self.var_show_result = tk.BooleanVar(value=True)
        self.var_show_fill = tk.BooleanVar(value=True)
        self.var_pixel_size = tk.IntVar(value=3)
        self.var_pixel_size_label = tk.StringVar(value="4")

        # Параметры закрашивания
        self.var_fill_method = tk.StringVar(value="scanline")  # scanline | xor
        self.fill_color = DEFAULT_FILL_COLOR

        # Поля ввода координат вершины
        self.var_pt_x = tk.StringVar(value="")
        self.var_pt_y = tk.StringVar(value="")

        # Результаты конвейера
        self.window_is_convex: bool = True
        self.clipped_polygon: List[Point2D] = []
        self.fill_result: Optional[FillResult] = None
        self.outline_pixels: List[Tuple[int, int]] = []
        self._photo: Optional[ImageTk.PhotoImage] = None
        self._img_ox: float = 0.0
        self._img_oy: float = 0.0

        self._build_layout()
        self._sync_points_tree()
        self._recalculate()

    # -----------------------------------------------------------------------
    # Построение интерфейса
    # -----------------------------------------------------------------------

    def _build_layout(self):
        main_frame = ttk.Frame(self, padding=6)
        main_frame.pack(fill=tk.BOTH, expand=True)

        sidebar_container = ttk.Frame(main_frame, width=320)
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

        # 1. Редактируемый объект (пункты 2 и 3 задания)
        edit_lf = ttk.LabelFrame(sb_inner, text=" Редактирование ", padding=6)
        edit_lf.pack(fill=tk.X, padx=2, pady=(0, 4))

        ttk.Radiobutton(
            edit_lf, text="Многоугольник",
            variable=self.var_edit_mode, value="polygon",
            command=self._on_edit_mode_changed,
        ).pack(anchor="w", pady=1)
        ttk.Radiobutton(
            edit_lf, text="Отсекающее окно (выпуклое)",
            variable=self.var_edit_mode, value="window",
            command=self._on_edit_mode_changed,
        ).pack(anchor="w", pady=1)

        self.lbl_convex = ttk.Label(edit_lf, text="", style="ConvexOk.TLabel")
        self.lbl_convex.pack(anchor="w", pady=(3, 0))

        # 2. Отображение
        disp_lf = ttk.LabelFrame(sb_inner, text=" Отображение ", padding=6)
        disp_lf.pack(fill=tk.X, padx=2, pady=(0, 4))

        ttk.Checkbutton(
            disp_lf, text="Исходный многоугольник",
            variable=self.var_show_polygon, command=self._redraw_canvas,
        ).pack(anchor="w", pady=1)
        ttk.Checkbutton(
            disp_lf, text="Отсекающее окно",
            variable=self.var_show_window, command=self._redraw_canvas,
        ).pack(anchor="w", pady=1)
        ttk.Checkbutton(
            disp_lf, text="Результат отсечения (растр)",
            variable=self.var_show_result, command=self._redraw_canvas,
        ).pack(anchor="w", pady=1)
        ttk.Checkbutton(
            disp_lf, text="Заливка цветом",
            variable=self.var_show_fill, command=self._redraw_canvas,
        ).pack(anchor="w", pady=1)

        # 3. Закрашивание (пункт 5 задания)
        fill_lf = ttk.LabelFrame(sb_inner, text=" Закрашивание ", padding=6)
        fill_lf.pack(fill=tk.X, padx=2, pady=(0, 4))

        ttk.Radiobutton(
            fill_lf, text="Построчное сканирование",
            variable=self.var_fill_method, value="scanline",
            command=self._recalculate,
        ).pack(anchor="w", pady=1)
        ttk.Radiobutton(
            fill_lf, text="XOR по четности",
            variable=self.var_fill_method, value="xor",
            command=self._recalculate,
        ).pack(anchor="w", pady=1)

        color_row = ttk.Frame(fill_lf)
        color_row.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(color_row, text="Цвет заливки…", command=self._on_pick_color).pack(side=tk.LEFT)
        self.swatch = tk.Canvas(color_row, width=46, height=22, highlightthickness=1,
                                highlightbackground="#94A3B8", bg=self.fill_color)
        self.swatch.pack(side=tk.RIGHT)

        # 4. Растр
        raster_lf = ttk.LabelFrame(sb_inner, text=" Растр ", padding=6)
        raster_lf.pack(fill=tk.X, padx=2, pady=(0, 4))

        row_k = ttk.Frame(raster_lf)
        row_k.pack(fill=tk.X, pady=1)
        ttk.Label(row_k, text="Размер пикселя:").pack(side=tk.LEFT)
        self.lbl_pixel = ttk.Label(row_k, textvariable=self.var_pixel_size_label, width=3, anchor="e")
        self.lbl_pixel.pack(side=tk.RIGHT)
        self.scale_k = ttk.Scale(
            raster_lf, from_=self.MIN_PIXEL_SIZE, to=self.MAX_PIXEL_SIZE,
            variable=self.var_pixel_size, command=self._on_pixel_size_changed,
        )
        self.scale_k.pack(fill=tk.X, pady=(0, 4))

        ttk.Button(raster_lf, text="Сбросить сцену", command=self._on_reset_scene).pack(fill=tk.X)

        # 5. Вершины
        pts_lf = ttk.LabelFrame(sb_inner, text=" Вершины ", padding=6)
        pts_lf.pack(fill=tk.X, padx=2, pady=(0, 4))

        self.grid_xy = ttk.Frame(pts_lf)
        self.grid_xy.pack(fill=tk.X, pady=1)
        self.grid_xy.columnconfigure(1, weight=1)
        self.grid_xy.columnconfigure(3, weight=1)

        ttk.Label(self.grid_xy, text="X:").grid(row=0, column=0, sticky="w", padx=2)
        self.entry_x = ttk.Entry(self.grid_xy, textvariable=self.var_pt_x, width=7)
        self.entry_x.grid(row=0, column=1, sticky="ew", padx=2)

        ttk.Label(self.grid_xy, text="Y:").grid(row=0, column=2, sticky="w", padx=(4, 2))
        self.entry_y = ttk.Entry(self.grid_xy, textvariable=self.var_pt_y, width=7)
        self.entry_y.grid(row=0, column=3, sticky="ew", padx=2)

        self.entry_x.bind("<Return>", lambda e: self._on_save_point())
        self.entry_y.bind("<Return>", lambda e: self._on_save_point())

        self.btn_save_pt = ttk.Button(pts_lf, text="Добавить", command=self._on_save_point)
        self.btn_save_pt.pack(fill=tk.X, pady=(3, 4))

        tree_frame = ttk.Frame(pts_lf)
        tree_frame.pack(fill=tk.X, pady=1)
        tree_scroll = ttk.Scrollbar(tree_frame, orient="vertical")
        self.tree_points = ttk.Treeview(
            tree_frame,
            columns=("id", "coords"),
            show="headings",
            height=7,
            selectmode="browse",
            yscrollcommand=tree_scroll.set,
        )
        tree_scroll.config(command=self.tree_points.yview)
        self.tree_points.heading("id", text="Вершина")
        self.tree_points.heading("coords", text="Координаты")
        self.tree_points.column("id", width=75, anchor="center")
        self.tree_points.column("coords", width=180, anchor="w")
        self.tree_points.tag_configure("new_item", foreground="#2563EB", font=("Helvetica", 9, "bold"))
        self.tree_points.bind("<<TreeviewSelect>>", self._on_tree_select)

        self.tree_points.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        row_pt_btns = ttk.Frame(pts_lf)
        row_pt_btns.pack(fill=tk.X, pady=(3, 0))
        self.btn_delete_pt = ttk.Button(row_pt_btns, text="Удалить", command=self._on_delete_point)
        self.btn_delete_pt.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))
        ttk.Button(row_pt_btns, text="Очистить объект", command=self._on_clear_points).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0)
        )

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
        self.lbl_coords = ttk.Label(status_bar, text="Пиксель: (—, —)", width=24, style="Status.TLabel")
        self.lbl_coords.pack(side=tk.LEFT)
        self.lbl_info = ttk.Label(
            status_bar,
            text="ЛКМ по пустому месту: добавить вершину | Перетаскивание вершины: изменить положение",
            style="Status.TLabel",
        )
        self.lbl_info.pack(side=tk.RIGHT)

    # -----------------------------------------------------------------------
    # Преобразование координат (мир <-> растр <-> холст)
    # -----------------------------------------------------------------------

    def _world_to_raster(self, p: Point2D) -> Point2D:
        """Мировые координаты (центр в нуле, y вверх) -> пиксели буфера (y вниз)."""
        return Point2D(RASTER_W / 2.0 + p.x, RASTER_H / 2.0 - p.y)

    def _raster_to_world(self, p: Point2D) -> Point2D:
        return Point2D(p.x - RASTER_W / 2.0, RASTER_H / 2.0 - p.y)

    def _image_offset(self) -> Tuple[float, float]:
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        k = self.var_pixel_size.get()
        return ((cw - RASTER_W * k) / 2.0, (ch - RASTER_H * k) / 2.0)

    def _vertex_to_canvas(self, p: Point2D) -> Tuple[float, float]:
        k = self.var_pixel_size.get()
        rp = self._world_to_raster(p)
        return (self._img_ox + rp.x * k, self._img_oy + rp.y * k)

    def _canvas_to_world(self, cx: float, cy: float) -> Point2D:
        k = max(1, self.var_pixel_size.get())
        rp = Point2D((cx - self._img_ox) / k, (cy - self._img_oy) / k)
        return self._raster_to_world(rp)

    def _active_points(self) -> List[Point2D]:
        if self.var_edit_mode.get() == "window":
            return self.window_points
        return self.polygon_points

    # -----------------------------------------------------------------------
    # Управление списком вершин
    # -----------------------------------------------------------------------

    def _on_edit_mode_changed(self):
        self.selected_index = None
        self._sync_points_tree()
        self._redraw_canvas()

    def _sync_points_tree(self, auto_select: Optional[int] = None):
        points = self._active_points()
        prefix = "W" if self.var_edit_mode.get() == "window" else "P"

        self.tree_points.delete(*self.tree_points.get_children())
        self.tree_points.insert(
            "", "end", iid="__new__",
            values=("[+]", "Новая вершина"),
            tags=("new_item",),
        )
        for idx, pt in enumerate(points):
            self.tree_points.insert(
                "", "end", iid=f"{prefix}{idx}",
                values=(f"{prefix}{idx}", f"({pt.x:.0f}, {pt.y:.0f})"),
            )

        if auto_select is not None and 0 <= auto_select < len(points):
            self.selected_index = auto_select
        if self.selected_index is not None and self.selected_index < len(points):
            iid = f"{prefix}{self.selected_index}"
            self.tree_points.selection_set(iid)
            self.tree_points.see(iid)
            self._update_entry_fields(self.selected_index)
        else:
            self.selected_index = None
            self.tree_points.selection_set("__new__")
            self.tree_points.see("__new__")
            self._update_entry_fields(None)

    def _update_entry_fields(self, idx: Optional[int]):
        points = self._active_points()
        if idx is None or idx < 0 or idx >= len(points):
            self.var_pt_x.set("")
            self.var_pt_y.set("")
            self.btn_save_pt.config(text="Добавить", state="normal")
            self.btn_delete_pt.config(state="disabled")
        else:
            pt = points[idx]
            self.var_pt_x.set(f"{pt.x:.0f}")
            self.var_pt_y.set(f"{pt.y:.0f}")
            self.btn_save_pt.config(text="Обновить", state="normal")
            self.btn_delete_pt.config(state="normal")

    def _on_tree_select(self, _event):
        sel = self.tree_points.selection()
        if not sel:
            return
        iid = sel[0]
        if iid == "__new__":
            self.selected_index = None
            self._update_entry_fields(None)
        else:
            self.selected_index = int(iid[1:])
            self._update_entry_fields(self.selected_index)
        self._redraw_canvas()

    def _on_save_point(self):
        points = self._active_points()
        try:
            x = float(self.var_pt_x.get().strip().replace(",", "."))
            y = float(self.var_pt_y.get().strip().replace(",", "."))
        except ValueError:
            messagebox.showwarning("Ошибка ввода", "Введите корректные числовые координаты X и Y.")
            return

        new_pt = Point2D(x, y)
        if self.selected_index is None:
            points.append(new_pt)
            self._sync_points_tree(auto_select=len(points) - 1)
        else:
            points[self.selected_index] = new_pt
            self._sync_points_tree(auto_select=self.selected_index)
        self._recalculate()

    def _on_delete_point(self):
        points = self._active_points()
        if self.selected_index is None or self.selected_index >= len(points):
            return
        points.pop(self.selected_index)
        self.selected_index = None
        self._sync_points_tree()
        self._recalculate()

    def _on_clear_points(self):
        self._active_points().clear()
        self.selected_index = None
        self._sync_points_tree()
        self._recalculate()

    # -----------------------------------------------------------------------
    # Параметры отображения и закрашивания
    # -----------------------------------------------------------------------

    def _on_pixel_size_changed(self, _val):
        k = int(round(self.var_pixel_size.get()))
        self.var_pixel_size.set(k)
        self.var_pixel_size_label.set(str(k))
        self._redraw_canvas()

    def _on_pick_color(self):
        rgb, hexstr = colorchooser.askcolor(
            color=self.fill_color, parent=self, title="Цвет заливки результата"
        )
        if hexstr:
            self.fill_color = hexstr
            self.swatch.configure(bg=hexstr)
            self._redraw_canvas()

    def _on_reset_scene(self):
        self.polygon_points = default_polygon()
        self.window_points = default_window()
        self.selected_index = None
        self.var_pixel_size.set(3)
        self.var_pixel_size_label.set("3")
        self._sync_points_tree()
        self._recalculate()

    # -----------------------------------------------------------------------
    # Конвейер: отсечение и закрашивание (пункты 4, 5 задания)
    # -----------------------------------------------------------------------

    def _recalculate(self):
        self.window_is_convex = polygon_is_convex(self.window_points)
        if self.window_is_convex:
            self.lbl_convex.configure(text="Окно выпуклое ✓", style="ConvexOk.TLabel")
        else:
            self.lbl_convex.configure(text="Окно НЕ выпуклое — отсечение приостановлено",
                                      style="ConvexBad.TLabel")

        self.clipped_polygon = []
        self.fill_result = None
        self.outline_pixels = []

        if self.window_is_convex and len(self.polygon_points) >= 3:
            # Перевод мировых координат вершин в пиксели буфера растра
            poly_r = [self._world_to_raster(p) for p in self.polygon_points]
            win_r = [self._world_to_raster(p) for p in self.window_points]
            try:
                self.clipped_polygon = clip_polygon_sutherland_hodgman(poly_r, win_r)
            except ValueError as exc:
                messagebox.showwarning("Ошибка отсечения", str(exc))
                self.clipped_polygon = []

            if self.var_show_result.get() and len(self.clipped_polygon) >= 3:
                self.outline_pixels = rasterize_polygon_outline(self.clipped_polygon)
                if self.var_show_fill.get():
                    if self.var_fill_method.get() == "xor":
                        self.fill_result = xor_parity_fill(self.clipped_polygon)
                    else:
                        self.fill_result = scanline_fill(self.clipped_polygon)

        self._update_status()
        self._redraw_canvas()

    def _update_status(self):
        n_poly = len(self.polygon_points)
        n_win = len(self.window_points)
        n_clip = len(self.clipped_polygon)
        n_px = len(self.fill_result.pixels) if self.fill_result else 0
        method = self.fill_result.method if self.fill_result else "—"
        convex = "выпуклое" if self.window_is_convex else "НЕ выпуклое"
        self.lbl_info.config(
            text=(
                f"Полигон: {n_poly} верш. | Окно: {n_win} верш. ({convex}) | "
                f"Результат: {n_clip} верш. | Заливка ({method}): {n_px} пикс."
            )
        )

    # -----------------------------------------------------------------------
    # Отрисовка на холсте
    # -----------------------------------------------------------------------

    def _build_raster_image(self) -> Image.Image:
        img = Image.new("RGB", (RASTER_W, RASTER_H), "#FFFFFF")
        draw = ImageDraw.Draw(img)

        # 1. Заливка результата (пункт 5 задания)
        if self.var_show_result.get() and self.var_show_fill.get() and self.fill_result:
            for y, x_start, x_end in self.fill_result.spans:
                if 0 <= y < RASTER_H:
                    x_a = max(0, x_start)
                    x_b = min(RASTER_W - 1, x_end)
                    if x_a <= x_b:
                        draw.line((x_a, y, x_b, y), fill=self.fill_color)

        # 2. Контур результата на растре (пункт 4 задания)
        if self.var_show_result.get() and self.outline_pixels:
            visible = [(x, y) for x, y in self.outline_pixels if 0 <= x < RASTER_W and 0 <= y < RASTER_H]
            if visible:
                draw.point(visible, fill=COLOR_OUTLINE)

        return img

    def _redraw_canvas(self):
        self.canvas.delete("all")
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 40 or ch < 40:
            return

        k = self.var_pixel_size.get()
        self._img_ox, self._img_oy = self._image_offset()

        # Растр результата (пункты 4, 5 задания)
        img = self._build_raster_image()
        disp = img.resize((RASTER_W * k, RASTER_H * k), Image.NEAREST)
        self._photo = ImageTk.PhotoImage(disp)
        self.canvas.create_image(self._img_ox, self._img_oy, anchor="nw", image=self._photo)

        # Граница и сетка растра
        x0, y0 = self._img_ox, self._img_oy
        x1, y1 = x0 + RASTER_W * k, y0 + RASTER_H * k
        if k >= 4:
            for gx in range(RASTER_W + 1):
                gx_c = x0 + gx * k
                self.canvas.create_line(gx_c, y0, gx_c, y1, fill="#EDF2F7", width=1)
            for gy in range(RASTER_H + 1):
                gy_c = y0 + gy * k
                self.canvas.create_line(x0, gy_c, x1, gy_c, fill="#EDF2F7", width=1)
        self.canvas.create_rectangle(x0, y0, x1, y1, outline="#94A3B8", width=1)

        # 1. Исходный многоугольник (пункт 2 задания)
        if self.var_show_polygon.get() and len(self.polygon_points) >= 2:
            flat = []
            for p in self.polygon_points:
                flat.extend(self._vertex_to_canvas(p))
            self.canvas.create_line(*flat, fill=COLOR_POLYGON, width=1.5, dash=(5, 4))

        # 2. Отсекающее окно (пункт 3 задания)
        if self.var_show_window.get() and len(self.window_points) >= 2:
            win_color = COLOR_WINDOW_OK if self.window_is_convex else COLOR_WINDOW_BAD
            flat = []
            for p in self.window_points:
                flat.extend(self._vertex_to_canvas(p))
            self.canvas.create_line(*flat, fill=win_color, width=2.2)

        # 3. Вершины с подписями
        for points, prefix, base_color in (
            (self.polygon_points, "P", "#475569"),
            (self.window_points, "W", COLOR_WINDOW_OK),
        ):
            if not self.var_show_polygon.get() and prefix == "P":
                continue
            if not self.var_show_window.get() and prefix == "W":
                continue
            for idx, p in enumerate(points):
                cx, cy = self._vertex_to_canvas(p)
                is_sel = (self.var_edit_mode.get() == ("window" if prefix == "W" else "polygon")
                          and self.selected_index == idx)
                if is_sel:
                    self.canvas.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, outline="#F59E0B", width=2.2)
                fill_c = "#D97706" if is_sel else base_color
                self.canvas.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill=fill_c,
                                        outline="#FFFFFF", width=1.3)
                self.canvas.create_text(cx + 10, cy - 11, text=f"{prefix}{idx}",
                                        fill=fill_c, font=("Helvetica", 9, "bold"))

    # -----------------------------------------------------------------------
    # Интерактивная работа мышью на холсте
    # -----------------------------------------------------------------------

    def _find_nearest_vertex(self, cx: float, cy: float, max_dist_px: float = 11.0) -> Optional[int]:
        points = self._active_points()
        best_idx = None
        best_d2 = max_dist_px * max_dist_px
        for idx, pt in enumerate(points):
            px, py = self._vertex_to_canvas(pt)
            d2 = (px - cx) ** 2 + (py - cy) ** 2
            if d2 <= best_d2:
                best_d2 = d2
                best_idx = idx
        return best_idx

    def _on_canvas_press(self, event):
        hit = self._find_nearest_vertex(event.x, event.y)
        if hit is not None:
            self.dragging_index = hit
            self._sync_points_tree(auto_select=hit)
            self._redraw_canvas()
        else:
            new_pt = self._canvas_to_world(event.x, event.y)
            self._active_points().append(new_pt)
            self.dragging_index = len(self._active_points()) - 1
            self._sync_points_tree(auto_select=self.dragging_index)
            self._recalculate()

    def _on_canvas_drag(self, event):
        if self.dragging_index is None:
            return
        points = self._active_points()
        if not (0 <= self.dragging_index < len(points)):
            return
        pt = self._canvas_to_world(event.x, event.y)
        points[self.dragging_index] = pt
        self.var_pt_x.set(f"{pt.x:.0f}")
        self.var_pt_y.set(f"{pt.y:.0f}")
        prefix = "W" if self.var_edit_mode.get() == "window" else "P"
        self.tree_points.item(
            f"{prefix}{self.dragging_index}",
            values=(f"{prefix}{self.dragging_index}", f"({pt.x:.0f}, {pt.y:.0f})"),
        )
        self._recalculate()

    def _on_canvas_release(self, _event):
        self.dragging_index = None

    def _on_canvas_motion(self, event):
        rp = self._canvas_to_world(event.x, event.y)
        rx = RASTER_W / 2.0 + rp.x
        ry = RASTER_H / 2.0 - rp.y
        self.lbl_coords.config(text=f"Пиксель: ({rx:.1f}, {ry:.1f})")


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
