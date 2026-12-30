"""Скрипт генерации отчета по лабораторной работе №16 «Форматы хранения 3D графики 2».

Запуск из любой папки:  python lab_16/generate_report.py
Скрипт открывает программу работы и снимает ее окно, затем рендерит ту же модель
в Blender в фоновом режиме (скрипт blender_preview.py, окно Blender не открывается).
Снимки складываются в assets/lab_16/ (папка исключена из git). Отчет
«16 лаба - графика.docx» собирается библиотекой python-docx; оформление повторяет
отчеты №12–№15: Times New Roman 14 пт, поля 3/1.5/2/2 см, межстрочный интервал 1.15.

Нужен установленный Blender. Путь к blender.exe берется из переменной среды
BLENDER_PATH, иначе ищется в папке Steam и в Program Files.
"""

from __future__ import annotations

import ctypes
import glob
import os
import subprocess
import sys
import time
from datetime import datetime
from typing import Sequence

if sys.platform == "win32":
    from ctypes import wintypes

LAB_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(LAB_DIR)
ASSETS_DIR = os.path.join(ROOT_DIR, "assets", "lab_16")
OUTPUT_PATH = os.path.join(LAB_DIR, "16 лаба - графика.docx")
PREVIEW_SCRIPT = os.path.join(LAB_DIR, "blender_preview.py")
SOURCE_URL = "https://github.com/sherhn/grph/tree/main/lab_16"
BLENDER_CANDIDATES = [
    r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
]

from PIL import Image  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.style import WD_STYLE_TYPE  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT  # noqa: E402
from docx.opc.constants import RELATIONSHIP_TYPE as RT  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402


def find_blender() -> str:
    path = os.environ.get("BLENDER_PATH", "")
    if os.path.isfile(path):
        return path
    for candidate in BLENDER_CANDIDATES:
        if os.path.isfile(candidate):
            return candidate
    for pattern in (r"C:\Program Files\Blender Foundation\*\blender.exe",
                    r"C:\Program Files\Blender*\blender.exe"):
        found = glob.glob(pattern)
        if found:
            return found[-1]
    raise RuntimeError("Не найден blender.exe, задайте переменную среды BLENDER_PATH")


if sys.platform == "win32":
    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                    ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


def capture_window(widget) -> Image.Image:
    """Возвращает изображение клиентской области окна Tk."""
    for _ in range(3):
        widget.update_idletasks()
        widget.update()
        time.sleep(0.05)

    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    hwnd = widget.winfo_id()
    rect = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    width, height = rect.right - rect.left, rect.bottom - rect.top

    hdc = user32.GetDC(hwnd)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bitmap = gdi32.CreateCompatibleBitmap(hdc, width, height)
    gdi32.SelectObject(mdc, bitmap)
    try:
        user32.PrintWindow(hwnd, mdc, 2)  # PW_RENDERFULLCONTENT
        info = BITMAPINFO()
        info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        info.bmiHeader.biWidth = width
        info.bmiHeader.biHeight = -height  # строки сверху вниз
        info.bmiHeader.biPlanes = 1
        info.bmiHeader.biBitCount = 32
        buffer = ctypes.create_string_buffer(width * height * 4)
        gdi32.GetDIBits(mdc, bitmap, 0, height, buffer, ctypes.byref(info), 0)
        return Image.frombuffer("RGB", (width, height), buffer, "raw", "BGRX", 0, 1)
    finally:
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(mdc)
        user32.ReleaseDC(hwnd, hdc)


def read_lines(path: str) -> list[str]:
    with open(path, encoding="utf-8") as file:
        return file.read().rstrip("\n").split("\n")


class Report:
    def __init__(self, doc: Document) -> None:
        self.doc = doc
        self.figure_number = 0

    def _format(self, p, align, before: float, after: float, indent, keep_next: bool = False,
                line_spacing=None, page_break: bool = False):
        p.alignment = align
        pf = p.paragraph_format
        pf.first_line_indent = indent
        pf.space_before = Pt(before)
        pf.space_after = Pt(after)
        pf.keep_with_next = keep_next
        if line_spacing is not None:
            pf.line_spacing = line_spacing
        if page_break:
            pf.page_break_before = True
        return p

    def heading(self, text: str, page_break: bool = False):
        p = self.doc.add_paragraph()
        self._format(p, WD_ALIGN_PARAGRAPH.LEFT, 12, 6, Pt(35.4), True, page_break=page_break)
        p.add_run(text).bold = True
        return p

    def para(self, text: str, keep_next: bool = False):
        p = self.doc.add_paragraph()
        self._format(p, WD_ALIGN_PARAGRAPH.JUSTIFY, 0, 6, Pt(36), keep_next, line_spacing=1.15)
        p.add_run(text)
        return p

    def center(self, text: str, page_break: bool = False):
        p = self.doc.add_paragraph()
        self._format(p, WD_ALIGN_PARAGRAPH.CENTER, 12, 6, Pt(0), True, page_break=page_break)
        p.add_run(text).bold = True
        return p

    def hyperlink(self, url: str, text: str):
        p = self.doc.add_paragraph()
        self._format(p, WD_ALIGN_PARAGRAPH.LEFT, 0, 6, Pt(0))
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), self.doc.part.relate_to(url, RT.HYPERLINK, is_external=True))
        run = OxmlElement("w:r")
        props = OxmlElement("w:rPr")
        style = OxmlElement("w:rStyle")
        style.set(qn("w:val"), "Hyperlink")
        props.append(style)
        size = OxmlElement("w:sz")
        size.set(qn("w:val"), "28")
        props.append(size)
        run.append(props)
        node = OxmlElement("w:t")
        node.text = text
        run.append(node)
        link.append(run)
        p._p.append(link)
        return p

    def figure(self, path: str, caption: str, width_cm: float = 15.5):
        self.figure_number += 1
        self.doc.add_picture(path, width=Cm(width_cm))
        self._format(self.doc.paragraphs[-1], WD_ALIGN_PARAGRAPH.CENTER, 6, 4, Pt(0), True)
        p = self.doc.add_paragraph(style="Рисунок")
        p.add_run(f"Рисунок {self.figure_number} – " + caption)
        return p

    def listing(self, lines: Sequence[str], intro: str, caption: str):
        self.para(intro, keep_next=True)
        p = self.doc.add_paragraph()
        self._format(p, WD_ALIGN_PARAGRAPH.LEFT, 4, 4, Pt(0), True)
        p.add_run(caption)
        for line in lines:
            self.doc.add_paragraph(style="Код").add_run(line.rstrip() or " ")


def setup_document() -> Document:
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21.0), Cm(29.7)
    section.left_margin, section.right_margin = Cm(3.0), Cm(1.5)
    section.top_margin, section.bottom_margin = Cm(2.0), Cm(2.0)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(14)
    rpr = normal.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(attr), "Times New Roman")
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(0)

    code = doc.styles.add_style("Код", WD_STYLE_TYPE.PARAGRAPH)
    code.base_style = normal
    code.font.name = "Courier New"
    code.font.size = Pt(10)
    code.paragraph_format.line_spacing = 1.0
    code.paragraph_format.space_before = Pt(0)
    code.paragraph_format.space_after = Pt(0)

    style = doc.styles.add_style("Рисунок", WD_STYLE_TYPE.PARAGRAPH)
    style.base_style = normal
    style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style.paragraph_format.space_before = Pt(6)
    style.paragraph_format.space_after = Pt(12)
    return doc


def add_title_page(doc: Document) -> None:
    text_width = Cm(16.5)

    def line(text: str, bold: bool = False, align=WD_ALIGN_PARAGRAPH.CENTER, before: float = 0,
             spacing=None) -> None:
        p = doc.add_paragraph()
        p.alignment = align
        pf = p.paragraph_format
        pf.first_line_indent = Pt(0)
        pf.space_before = Pt(before)
        pf.space_after = Pt(0)
        if spacing is not None:
            pf.line_spacing = spacing
        p.add_run(text).bold = bold

    def pair(left: str, right: str, before: float) -> None:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = p.paragraph_format
        pf.first_line_indent = Pt(0)
        pf.space_before = Pt(before)
        pf.space_after = Pt(0)
        pf.tab_stops.add_tab_stop(text_width, WD_TAB_ALIGNMENT.RIGHT)
        p.add_run(f"{left}\t{right}")

    line("МИНОБРНАУКИ РОССИИ", bold=True, spacing=1.5)
    line("ФГБОУ ВО «Юго-Западный государственный университет»", bold=True, spacing=1.5)
    line("Кафедра программной инженерии", bold=True, spacing=1.5)
    line("Лабораторная работа №16", before=140, spacing=1.5)
    line("по дисциплине «Компьютерная графика»", spacing=1.5)
    line("«Форматы хранения 3D графики 2»", spacing=1.5)
    pair("Выполнили:", "студенты группы ПО-41б", before=140)
    pair("", "Бредихин В.В., Вережников Д.В.", before=0)
    pair("Проверил:", "старший преподаватель", before=37)
    line("Ефремов В.В.", align=WD_ALIGN_PARAGRAPH.RIGHT)
    line("Курск 2026 г.", before=130)


def capture_app(path: str) -> None:
    for name in ("app",):
        sys.modules.pop(name, None)
    sys.path.insert(0, LAB_DIR)
    import app
    root, canvas = app.create_window()
    try:
        capture_window(canvas).save(path)
    finally:
        root.destroy()


def blender_render(blender: str, path: str) -> None:
    result = subprocess.run(
        [blender, "--background", "--factory-startup", "--python", PREVIEW_SCRIPT,
         "--", os.path.join(LAB_DIR, "model.obj"), path, "-32", "22"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=LAB_DIR,
    )
    print(result.stdout[result.stdout.find("PREVIEW"):] if "PREVIEW" in result.stdout else result.stdout)
    if result.returncode != 0 or not os.path.isfile(path):
        raise RuntimeError(f"Blender завершился с ошибкой:\n{result.stderr}")


def build_report(app_image: str, blender_image: str) -> None:
    doc = setup_document()
    b = Report(doc)
    add_title_page(doc)

    b.heading("Цель работы", page_break=True)
    b.para("Знакомство с библиотекой материалов MTL и прорисовкой OBJ-модели с учетом "
           "материалов из этой библиотеки.")

    b.heading("Задание")
    b.para("Создать mtl файл, описать в нем не менее двух материалов.")
    b.para("Взять готовый obj файл из предыдущей работы, подключить к нему этот mtl, задать "
           "для разных граней разные материалы.")
    b.para("Разработать программу, которая считывает файл obj, подгружает mtl и прорисовывает "
           "3D изображение из файла с учетом материалов. В отчет включаются скриншоты "
           "прорисовки этой программы и другой программы (Blender) на тех же файлах.")

    b.center("ХОД РАБОТЫ", page_break=True)
    b.para("Исходный код находится в папке репозитория:", keep_next=True)
    b.hyperlink(SOURCE_URL, "Лабораторная работа №16")

    b.heading("Файлы модели")
    b.para("Модель – гексаэдр из работы №11 (model.obj). Библиотека model.mtl описывает два "
           "материала, Red и Green, отличающиеся только цветом диффузного отражения Kd. "
           "В model.obj первой инструкцией mtllib подключена библиотека, перед гранями "
           "инструкцией usemtl задан материал: грани в отрицательных направлениях осей "
           "получили материал Red, в положительных – Green.")
    b.listing(read_lines(os.path.join(LAB_DIR, "model.mtl")), "", "Листинг 1 – Файл model.mtl")
    b.listing(read_lines(os.path.join(LAB_DIR, "model.obj")), "", "Листинг 2 – Файл model.obj")

    b.heading("Программа")
    b.para("Программа считывает оба файла, поворачивает модель и проецирует грани на канву "
           "ортографически. Грани сортируются по глубине и рисуются алгоритмом художника: "
           "каждая грань заливается цветом Kd своего материала, контур – черный. Модели "
           "освещения не используются, задание это допускает.", keep_next=True)
    b.figure(app_image, "Прорисовка model.obj программой работы")

    b.heading("Проверка в Blender")
    b.para("Те же файлы открыты в Blender: при импорте obj библиотека mtl подключается "
           "автоматически.", keep_next=True)
    b.figure(blender_image, "Модель model.obj с библиотекой model.mtl после импорта в Blender")

    b.heading("Вывод")
    b.para("Создана библиотека материалов MTL с двумя материалами, она подключена к obj-файлу "
           "предыдущей работы, разные грани модели получили разные материалы. Программа "
           "считывает оба файла и прорисовывает модель с учетом материалов; Blender показывает "
           "те же цвета граней, что заданы в библиотеке.")

    props = doc.core_properties
    props.author = "Un-named"
    props.last_modified_by = "Un-named"
    props.comments = ""
    props.revision = 2
    props.created = props.modified = datetime.now()
    doc.save(OUTPUT_PATH)


def main() -> None:
    os.makedirs(ASSETS_DIR, exist_ok=True)
    app_image = os.path.join(ASSETS_DIR, "app.png")
    blender_image = os.path.join(ASSETS_DIR, "blender.png")
    capture_app(app_image)
    print(f"Снимок программы: {app_image}")
    blender_render(find_blender(), blender_image)
    print(f"Рендер Blender: {blender_image}")
    build_report(app_image, blender_image)
    print(f"Отчет собран: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
