"""Интерфейс лабораторной работы №14 (вариант 12): оси, масштабная сетка, масштаб сцены, секущие плоскости, поворот и плавающий горизонт."""

from __future__ import annotations

import math
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import (
    OBJECT_HALF,
    OBJECT_SCALE,
    RASTER_SIZE,
    VARIANT_SURFACE,
    Point2D,
    Point3D,
    axes_corner,
    build_surface_sections,
    floating_horizon,
    project_point,
    project_sections,
    section_plane_corners,
    surface_to_obj,
)

COLOR_VISIBLE = "#1E293B"
COLOR_PENDING = "#E2E8F0"
COLOR_CURRENT = "#7C3AED"
COLOR_UPPER = "#DC2626"
COLOR_LOWER = "#2563EB"
COLOR_RIB = "#16A34A"
COLOR_PLANE = "#CBD5E1"
COLOR_PLANE_FILL = "#F5F3FF"
COLOR_AXIS = "#0F172A"
COLOR_GRID = "#F1F5F9"
COLOR_GRID_ZERO = "#E2E8F0"
COLOR_LABEL = "#64748B"

DEFAULT_YAW = -32.0
DEFAULT_PITCH = 22.0
SAMPLES = 401


class App(tk.Tk):
    MIN_SECTIONS = 2
    MAX_SECTIONS = 120
    GRID_STEPS = (0.5, 0.25, 0.2, 0.1, 0.05, 0.025, 0.02, 0.01, 0.005, 0.0025, 0.001)

    def __init__(self):
        super().__init__()
        self.title("Лабораторная работа №14 – Алгоритмы удаления невидимых линий и поверхностей (Вариант 12)")

        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        win_w = min(1280, max(1040, int(screen_w * 0.72)))
        win_h = min(860, max(680, int(screen_h * 0.80)))
        self.geometry(f"{win_w}x{win_h}+{max(0, (screen_w - win_w) // 2)}+{max(0, (screen_h - win_h) // 2)}")
        self.minsize(1000, 640)

        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except Exception:
            pass
        self.style.configure("Status.TLabel", font=("Helvetica", 9))
        self.style.configure("Formula.TLabel", foreground="#334155", font=("Helvetica", 9))
        self.style.configure("Step.TLabel", font=("Helvetica", 9, "bold"))

        self.var_sections = tk.IntVar(value=31)
        self.sections = []
        self._last_sections = None

        self.var_yaw = tk.DoubleVar(value=DEFAULT_YAW)
        self.var_pitch = tk.DoubleVar(value=DEFAULT_PITCH)
        self.var_scale = tk.DoubleVar(value=120.0)

        self.step = -1
        self.curves = []
        self.order = []
        self.result = None

        self._sliders = {}
        self._k = 1.0
        self._ox = 0.0
        self._oy = 0.0

        self._build_layout()
        self._recalculate()

    def _build_layout(self):
        main_frame = ttk.Frame(self, padding=6)
        main_frame.pack(fill=tk.BOTH, expand=True)

        sidebar = ttk.Frame(main_frame, width=300)
        sidebar.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))
        sidebar.pack_propagate(False)

        surf_lf = ttk.LabelFrame(sidebar, text=" Поверхность (пункт 9в, вариант 12) ", padding=6)
        surf_lf.pack(fill=tk.X, padx=2, pady=(0, 4))
        ttk.Label(surf_lf, text=f"{VARIANT_SURFACE.formula}\nинтервал для x и z: {VARIANT_SURFACE.domain}",
                  style="Formula.TLabel", wraplength=260, justify="left").pack(anchor="w")

        sect_lf = ttk.LabelFrame(sidebar, text=" Сечения (пункт 2а) ", padding=6)
        sect_lf.pack(fill=tk.X, padx=2, pady=(0, 4))
        self._add_slider(sect_lf, "sections", "Секущих плоскостей:", self.var_sections,
                         self.MIN_SECTIONS, self.MAX_SECTIONS, "{:.0f}")

        rot_lf = ttk.LabelFrame(sidebar, text=" Поворот объекта (пункт 2б) ", padding=6)
        rot_lf.pack(fill=tk.X, padx=2, pady=(0, 4))
        self._add_slider(rot_lf, "yaw", "Вокруг оси Y:  ψ =", self.var_yaw, -180.0, 180.0, "{:.0f}°")
        self._add_slider(rot_lf, "pitch", "Вокруг оси X:  φ =", self.var_pitch, -180.0, 180.0, "{:.0f}°")

        hor_lf = ttk.LabelFrame(sidebar, text=" Плавающий горизонт (пункт 2в) ", padding=6)
        hor_lf.pack(fill=tk.X, padx=2, pady=(0, 4))
        self.var_step_info = tk.StringVar()
        ttk.Label(hor_lf, textvariable=self.var_step_info, style="Step.TLabel").pack(anchor="w", pady=(0, 4))
        row = ttk.Frame(hor_lf)
        row.pack(fill=tk.X)
        for text, delta in (("|◀", "start"), ("◀", -1), ("▶", 1), ("Все", "all")):
            ttk.Button(row, text=text, width=6, command=lambda d=delta: self._on_step(d)).pack(
                side=tk.LEFT, fill=tk.X, expand=True, padx=1
            )

        scene_lf = ttk.LabelFrame(sidebar, text=" Сцена (пункт 1) ", padding=6)
        scene_lf.pack(fill=tk.X, padx=2, pady=(0, 4))
        self._add_slider(scene_lf, "scale", "Масштаб сцены:", self.var_scale, 40.0, 300.0, "{:.0f}%")

        obj_lf = ttk.LabelFrame(sidebar, text=" Сохранение в OBJ ", padding=6)
        obj_lf.pack(fill=tk.X, padx=2, pady=(0, 4))
        ttk.Button(obj_lf, text="Сохранить поверхность в OBJ...", command=self._on_save_obj).pack(fill=tk.X)

        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            right_frame, bg="#FFFFFF",
            highlightthickness=1, highlightbackground="#CBD5E1",
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda e: self._redraw_canvas())

        status_bar = ttk.Frame(self, relief="sunken", padding=(6, 3))
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        self.lbl_info = ttk.Label(status_bar, text="", style="Status.TLabel")
        self.lbl_info.pack(side=tk.RIGHT)

    def _add_slider(self, parent, key: str, title: str, var, from_: float, to: float, fmt: str) -> None:
        row = ttk.Frame(parent)
        row.pack(fill=tk.X, pady=(0, 1))
        ttk.Label(row, text=title).pack(side=tk.LEFT)
        value = tk.StringVar(value=fmt.format(float(var.get())))
        ttk.Label(row, textvariable=value, width=8, anchor="e").pack(side=tk.RIGHT)
        self._sliders[key] = (var, value, fmt)
        ttk.Scale(parent, from_=from_, to=to, variable=var,
                  command=lambda _v, k=key: self._on_slider(k)).pack(fill=tk.X, pady=(0, 6))

    def _on_slider(self, key: str):
        var, label, fmt = self._sliders[key]
        value = round(float(var.get()))
        var.set(value)
        label.set(fmt.format(value))
        if key == "scale":
            self._update_status()
            self._redraw_canvas()
        else:
            self._recalculate()

    def _on_step(self, action):
        total = len(self.curves)
        current = total if self.step < 0 else self.step
        if action == "start":
            current = 1
        elif action == "all":
            current = total
        else:
            current = min(total, max(1, current + action))
        self.step = -1 if current >= total else current
        self._recalculate()

    def _on_save_obj(self):
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Сохранение поверхности в OBJ",
            defaultextension=".obj",
            initialfile="surface.obj",
            filetypes=[("Файлы OBJ", "*.obj"), ("Все файлы", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as file:
                file.write(surface_to_obj(self.sections))
        except OSError as error:
            messagebox.showerror(
                "Ошибка сохранения", f"Не удалось сохранить файл:\n{error}", parent=self
            )
            return
        messagebox.showinfo("Сохранение в OBJ", f"Поверхность сохранена в файл:\n{path}", parent=self)

    def _recalculate(self):
        sections_count = int(self.var_sections.get())
        if sections_count != self._last_sections:
            self.sections = build_surface_sections(VARIANT_SURFACE, sections_count, SAMPLES)
            self._last_sections = sections_count
            self.step = -1

        self.curves, self.order = project_sections(self.sections, self.var_yaw.get(), self.var_pitch.get())
        count = len(self.curves) if self.step < 0 else min(self.step, len(self.curves))
        self.result = floating_horizon(self.curves[:count])
        self._update_status()
        self._redraw_canvas()

    def _segment_counts(self):
        return (
            sum(len(line) - 1 for c in self.result.curves for line in c.visible),
            sum(len(line) - 1 for c in self.result.curves for line in c.hidden),
        )

    def _update_status(self):
        total = len(self.curves)
        done = len(self.result.curves)
        visible, hidden = self._segment_counts()
        self.var_step_info.set(f"Обработано сечений: {done} из {total}")
        self.lbl_info.config(
            text=(
                f"Видимых отрезков: {visible} | Невидимых: {hidden} | "
                f"ψ = {self.var_yaw.get():.0f}°, φ = {self.var_pitch.get():.0f}° | "
                f"Масштаб: {self.var_scale.get():.0f}%"
            )
        )

    def _update_transform(self):
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        self._k = min(cw, ch) / RASTER_SIZE * self.var_scale.get() / 100.0
        self._ox = (cw - RASTER_SIZE * self._k) / 2.0
        self._oy = (ch - RASTER_SIZE * self._k) / 2.0

    def _to_canvas(self, p: Point2D):
        return (self._ox + p.x * self._k, self._oy + (RASTER_SIZE - p.y) * self._k)

    def _draw_polylines(self, lines, color: str, width: float = 1.0) -> None:
        for line in lines:
            flat = []
            for p in line:
                flat.extend(self._to_canvas(p))
            self.canvas.create_line(*flat, fill=color, width=width,
                                    capstyle=tk.ROUND, joinstyle=tk.ROUND)

    def _redraw_canvas(self):
        self.canvas.delete("all")
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 40 or ch < 40 or self.result is None:
            return
        self._update_transform()

        self._draw_scale_grid()
        self._draw_section_planes()
        self._draw_surface()
        self._draw_axes()

    def _draw_scale_grid(self):
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        step = self.GRID_STEPS[-1]
        for candidate in self.GRID_STEPS:
            if candidate * OBJECT_SCALE * self._k >= 64.0:
                step = candidate
                break
        step_px = step * OBJECT_SCALE * self._k
        half = RASTER_SIZE / 2.0

        n_min = math.ceil(((-self._ox / self._k - half) / OBJECT_SCALE) / step)
        n_max = math.floor((((cw - self._ox) / self._k - half) / OBJECT_SCALE) / step)
        for n in range(n_min, n_max + 1):
            x = self._ox + (half + n * step_px) * self._k
            color = COLOR_GRID_ZERO if n == 0 else COLOR_GRID
            self.canvas.create_line(x, 0, x, ch, fill=color, width=1)
            self.canvas.create_text(x + 2, ch - 4, text=f"{n * step:g}", anchor="sw",
                                    fill=COLOR_LABEL, font=("Helvetica", 8))

        n_min = math.ceil(((half - (ch - self._oy) / self._k) / OBJECT_SCALE) / step)
        n_max = math.floor(((half + self._oy / self._k) / OBJECT_SCALE) / step)
        for n in range(n_min, n_max + 1):
            y = self._oy + (half - n * step_px) * self._k
            color = COLOR_GRID_ZERO if n == 0 else COLOR_GRID
            self.canvas.create_line(0, y, cw, y, fill=color, width=1)
            self.canvas.create_text(4, y - 2, text=f"{n * step:g}", anchor="sw",
                                    fill=COLOR_LABEL, font=("Helvetica", 8))

    def _draw_section_planes(self):
        yaw = self.var_yaw.get()
        pitch = self.var_pitch.get()
        step_mode = 0 <= self.step < len(self.curves)
        current = self.order[self.step - 1] if step_mode else None

        contours = []
        for section in self.sections:
            corners = section_plane_corners(section[0].z)
            flat = []
            for corner in corners:
                flat.extend(self._to_canvas(project_point(corner, yaw, pitch)))
            contours.append(tuple(flat))

        if current is not None:
            self.canvas.create_polygon(contours[current], fill=COLOR_PLANE_FILL, outline="")
        for k, contour in enumerate(contours):
            is_current = k == current
            self.canvas.create_polygon(contour, fill="", outline=COLOR_CURRENT if is_current else COLOR_PLANE,
                                      width=2 if is_current else 1)

    def _draw_surface(self):
        result = self.result
        step_mode = 0 <= self.step < len(self.curves)

        if step_mode:
            self._draw_polylines(self.curves[self.step:], COLOR_PENDING, width=1.0)
        for i, c in enumerate(result.curves):
            is_current = step_mode and i == self.step - 1
            self._draw_polylines(c.visible, COLOR_CURRENT if is_current else COLOR_VISIBLE,
                                 width=2.2 if is_current else 1.4)

        self._draw_polylines([result.upper_line], COLOR_UPPER, width=1.8)
        self._draw_polylines([result.lower_line], COLOR_LOWER, width=1.8)
        for p, q in result.ribs:
            self.canvas.create_line(*self._to_canvas(p), *self._to_canvas(q), fill=COLOR_RIB, width=1.8)

    AXES_MARGIN = 0.09

    def _draw_axes(self):
        yaw = self.var_yaw.get()
        pitch = self.var_pitch.get()
        origin = axes_corner(yaw, pitch)
        sx = -math.copysign(1.0, origin.x)
        sy = -math.copysign(1.0, origin.y)
        sz = -math.copysign(1.0, origin.z)
        m = self.AXES_MARGIN
        axes = (
            ("x", Point3D(sx, 0.0, 0.0), Point3D(0.0, -sy * m, -sz * m)),
            ("y", Point3D(0.0, sy, 0.0), Point3D(-sx * m, 0.0, -sz * m)),
            ("z", Point3D(0.0, 0.0, sz), Point3D(-sx * m, -sy * m, 0.0)),
        )
        reach = 2.0 * OBJECT_HALF + 0.12
        for name, direction, shift in axes:
            base = Point3D(origin.x + shift.x, origin.y + shift.y, origin.z + shift.z)
            tip = Point3D(base.x + direction.x * reach, base.y + direction.y * reach,
                          base.z + direction.z * reach)
            x0, y0 = self._to_canvas(project_point(base, yaw, pitch))
            x1, y1 = self._to_canvas(project_point(tip, yaw, pitch))
            self.canvas.create_line(x0, y0, x1, y1, fill=COLOR_AXIS, width=1.6, arrow=tk.LAST,
                                    arrowshape=(11, 13, 4))
            length = math.hypot(x1 - x0, y1 - y0) or 1.0
            self.canvas.create_text(x1 + 10 * (x1 - x0) / length, y1 + 10 * (y1 - y0) / length,
                                    text=name, fill=COLOR_AXIS, font=("Helvetica", 10, "bold"))


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
