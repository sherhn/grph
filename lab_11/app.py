"""
Графический интерфейс для лабораторной работы №11 «Проективные преобразования».

Вариант 2 (12 по циклу): гексаэдр и додекаэдр.
Обеспечивает:
- Выбор платонова тела (гексаэдр, додекаэдр);
- Выбор типа проекции (центральная / ортогональная);
- Настройку расстояния до плоскости проекции (d) и удаления камеры (Z);
- Интерактивное вращение каркасной модели мышью на холсте.
"""

from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import (
    Polyhedron,
    create_hexahedron,
    create_dodecahedron,
    polyhedron_to_obj,
    project_polyhedron,
)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Лабораторная работа №11 — Проективные преобразования (Вариант 2)")

        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        win_w = min(1180, max(920, int(screen_w * 0.65)))
        win_h = min(780, max(620, int(screen_h * 0.70)))
        pos_x = max(0, (screen_w - win_w) // 2)
        pos_y = max(0, (screen_h - win_h) // 2)
        self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.minsize(820, 540)

        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except Exception:
            pass

        self.style.configure("Status.TLabel", font=("Helvetica", 9))
        self.style.configure("Disabled.TLabel", foreground="#94A3B8")
        self.style.configure(
            "Disabled.Horizontal.TScale",
            background="#E2E8F0",
            troughcolor="#E5E7EB",
            bordercolor="#CBD5E1",
            lightcolor="#E2E8F0",
            darkcolor="#CBD5E1",
        )

        self.polyhedra = {
            "hexahedron": create_hexahedron(radius=140.0),
            "dodecahedron": create_dodecahedron(radius=140.0),
        }

        self.var_shape = tk.StringVar(value="hexahedron")
        self.var_projection = tk.StringVar(value="central")

        self.var_d = tk.DoubleVar(value=420.0)
        self.var_d_label = tk.StringVar(value="420")

        self.var_cam_z = tk.DoubleVar(value=400.0)
        self.var_cam_z_label = tk.StringVar(value="400")

        self.rx_deg: float = 22.0
        self.ry_deg: float = 32.0
        self.rz_deg: float = 0.0
        self._drag_last: Optional[Tuple[int, int]] = None

        self._build_layout()
        self._redraw_canvas()

    def _build_layout(self):
        main_frame = ttk.Frame(self, padding=8)
        main_frame.pack(fill=tk.BOTH, expand=True)

        sidebar = ttk.Frame(main_frame, width=280)
        sidebar.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        sidebar.pack_propagate(False)

        # 1. Платоново тело
        shape_lf = ttk.LabelFrame(sidebar, text=" Платоново тело ", padding=8)
        shape_lf.pack(fill=tk.X, pady=(0, 8))

        ttk.Radiobutton(
            shape_lf, text="Гексаэдр (куб)",
            variable=self.var_shape, value="hexahedron",
            command=self._redraw_canvas,
        ).pack(anchor="w", pady=2)

        ttk.Radiobutton(
            shape_lf, text="Додекаэдр",
            variable=self.var_shape, value="dodecahedron",
            command=self._redraw_canvas,
        ).pack(anchor="w", pady=2)

        # 2. Тип проекции
        proj_lf = ttk.LabelFrame(sidebar, text=" Тип проекции ", padding=8)
        proj_lf.pack(fill=tk.X, pady=(0, 8))

        ttk.Radiobutton(
            proj_lf, text="Центральная (перспективная)",
            variable=self.var_projection, value="central",
            command=self._on_projection_changed,
        ).pack(anchor="w", pady=2)

        ttk.Radiobutton(
            proj_lf, text="Ортогональная (параллельная)",
            variable=self.var_projection, value="ortho",
            command=self._on_projection_changed,
        ).pack(anchor="w", pady=2)

        # 3. Параметры проекции и ракурса
        param_lf = ttk.LabelFrame(sidebar, text=" Параметры проекции ", padding=8)
        param_lf.pack(fill=tk.X, pady=(0, 8))

        row_d = ttk.Frame(param_lf)
        row_d.pack(fill=tk.X, pady=2)
        self.lbl_d_title = ttk.Label(row_d, text="Расстояние d:")
        self.lbl_d_title.pack(side=tk.LEFT)
        self.lbl_d_val = ttk.Label(row_d, textvariable=self.var_d_label, width=5, anchor="e")
        self.lbl_d_val.pack(side=tk.RIGHT)
        self.scale_d = ttk.Scale(
            param_lf, from_=150.0, to=800.0,
            variable=self.var_d, command=self._on_d_changed,
        )
        self.scale_d.pack(fill=tk.X, pady=(0, 6))

        row_z = ttk.Frame(param_lf)
        row_z.pack(fill=tk.X, pady=2)
        self.lbl_z_title = ttk.Label(row_z, text="Удаление Z:")
        self.lbl_z_title.pack(side=tk.LEFT)
        self.lbl_z_val = ttk.Label(row_z, textvariable=self.var_cam_z_label, width=5, anchor="e")
        self.lbl_z_val.pack(side=tk.RIGHT)
        self.scale_z = ttk.Scale(
            param_lf, from_=240.0, to=800.0,
            variable=self.var_cam_z, command=self._on_cam_z_changed,
        )
        self.scale_z.pack(fill=tk.X, pady=(0, 8))

        self.btn_reset = ttk.Button(param_lf, text="Сбросить ракурс", command=self._reset_view)
        self.btn_reset.pack(fill=tk.X)

        obj_lf = ttk.LabelFrame(sidebar, text=" Сохранение в OBJ ", padding=8)
        obj_lf.pack(fill=tk.X, pady=(0, 8))

        ttk.Button(obj_lf, text="Сохранить объект в OBJ...", command=self._on_save_obj).pack(fill=tk.X)

        # Правый холст
        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            right_frame, bg="#FFFFFF",
            highlightthickness=1, highlightbackground="#CBD5E1",
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.canvas.bind("<Configure>", lambda e: self._redraw_canvas())
        self.canvas.bind("<ButtonPress-1>", self._on_mouse_press)
        self.canvas.bind("<B1-Motion>", self._on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_mouse_release)

        # Строка состояния
        status_bar = ttk.Frame(self, relief="sunken", padding=(6, 3))
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        self.lbl_status = ttk.Label(status_bar, text="", style="Status.TLabel")
        self.lbl_status.pack(side=tk.LEFT)
        ttk.Label(
            status_bar, text="Перетаскивание ЛКМ: вращение модели",
            style="Status.TLabel",
        ).pack(side=tk.RIGHT)

    def _on_projection_changed(self):
        is_central = self.var_projection.get() == "central"
        state = "normal" if is_central else "disabled"
        lbl_style = "TLabel" if is_central else "Disabled.TLabel"
        scale_style = "Horizontal.TScale" if is_central else "Disabled.Horizontal.TScale"

        self.scale_d.configure(state=state, style=scale_style)
        self.scale_z.configure(state=state, style=scale_style)
        self.lbl_d_title.configure(style=lbl_style)
        self.lbl_d_val.configure(style=lbl_style)
        self.lbl_z_title.configure(style=lbl_style)
        self.lbl_z_val.configure(style=lbl_style)
        self._redraw_canvas()

    def _on_d_changed(self, _val):
        val = round(self.var_d.get())
        self.var_d.set(val)
        self.var_d_label.set(str(val))
        self._redraw_canvas()

    def _on_cam_z_changed(self, _val):
        val = round(self.var_cam_z.get())
        self.var_cam_z.set(val)
        self.var_cam_z_label.set(str(val))
        self._redraw_canvas()

    def _reset_view(self):
        self.rx_deg = 22.0
        self.ry_deg = 32.0
        self.rz_deg = 0.0
        self.var_d.set(420.0)
        self.var_d_label.set("420")
        self.var_cam_z.set(400.0)
        self.var_cam_z_label.set("400")
        self._redraw_canvas()

    def _on_save_obj(self):
        shape = self.var_shape.get()
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Сохранение 3D объекта в OBJ",
            defaultextension=".obj",
            initialfile=f"{shape}.obj",
            filetypes=[("Файлы OBJ", "*.obj"), ("Все файлы", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as file:
                file.write(polyhedron_to_obj(self.polyhedra[shape], shape))
        except OSError as error:
            messagebox.showerror(
                "Ошибка сохранения", f"Не удалось сохранить файл:\n{error}", parent=self
            )
            return
        messagebox.showinfo("Сохранение в OBJ", f"Объект сохранён в файл:\n{path}", parent=self)

    def _on_mouse_press(self, event):
        self._drag_last = (event.x, event.y)

    def _on_mouse_drag(self, event):
        if self._drag_last is None:
            return
        dx = event.x - self._drag_last[0]
        dy = event.y - self._drag_last[1]
        self._drag_last = (event.x, event.y)
        self.ry_deg = (self.ry_deg + dx * 0.6) % 360.0
        self.rx_deg = (self.rx_deg + dy * 0.6) % 360.0
        self._redraw_canvas()

    def _on_mouse_release(self, _event):
        self._drag_last = None

    def _redraw_canvas(self):
        self.canvas.delete("all")
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 40 or ch < 40:
            return

        cx, cy = cw / 2.0, ch / 2.0
        self.canvas.create_line(0, cy, cw, cy, fill="#E2E8F0", width=1)
        self.canvas.create_line(cx, 0, cx, ch, fill="#E2E8F0", width=1)
        self.canvas.create_text(cw - 14, cy - 12, text="X", fill="#94A3B8", font=("Helvetica", 9, "bold"))
        self.canvas.create_text(cx + 12, 14, text="Y", fill="#94A3B8", font=("Helvetica", 9, "bold"))

        poly: Polyhedron = self.polyhedra[self.var_shape.get()]
        proj_type = self.var_projection.get()
        d = self.var_d.get()
        cam_z = self.var_cam_z.get()

        pts_2d = project_polyhedron(
            poly,
            rx_deg=self.rx_deg,
            ry_deg=self.ry_deg,
            rz_deg=self.rz_deg,
            projection_type=proj_type,
            d=d,
            camera_z=cam_z,
        )

        # Отрисовка ребер каркаса
        for i, j in poly.edges:
            x1, y1 = cx + pts_2d[i][0], cy - pts_2d[i][1]
            x2, y2 = cx + pts_2d[j][0], cy - pts_2d[j][1]
            self.canvas.create_line(x1, y1, x2, y2, fill="#1E293B", width=2.0, capstyle="round")

        # Отрисовка вершин
        for px, py in pts_2d:
            sx, sy = cx + px, cy - py
            self.canvas.create_oval(
                sx - 3.5, sy - 3.5, sx + 3.5, sy + 3.5,
                fill="#2563EB", outline="#FFFFFF", width=1.0,
            )

        proj_name = "Центральная" if proj_type == "central" else "Ортогональная"
        self.lbl_status.config(
            text=(
                f"{poly.name} (вершин: {len(poly.vertices)}, ребер: {len(poly.edges)}) | "
                f"Проекция: {proj_name} | Поворот: X={self.rx_deg:.0f}°, Y={self.ry_deg:.0f}°"
            )
        )


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
