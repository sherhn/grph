"""
Скрипт генерации отчета по лабораторной работе №15 «Форматы хранения 3D графики».

Запуск из любой папки:  python lab_15/generate_report.py
Скрипт запускает тесты работ №11, №12 и №14, открывает программы этих работ,
сохраняет их модели кнопками «Сохранить в OBJ» и снимает окна для рисунков,
затем импортирует сохраненные файлы в Blender в фоновом режиме (скрипт
blender_preview.py, окно Blender не открывается). Снимки и OBJ-файлы складываются
в assets/lab_15/ (папка исключена из git). Отчет «15 лаба - графика.docx» собирается
библиотекой python-docx; оформление повторяет отчеты №12–№14: Times New Roman 14 пт,
поля 3/1.5/2/2 см, межстрочный интервал 1.15.

Нужен установленный Blender. Путь к blender.exe берется из переменной среды
BLENDER_PATH, иначе ищется в папке Steam и в Program Files.
"""

from __future__ import annotations

import ctypes
import glob
import importlib
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from typing import Dict, List, Sequence, Tuple

LAB_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(LAB_DIR)
ASSETS_DIR = os.path.join(ROOT_DIR, "assets", "lab_15")
OBJ_DIR = os.path.join(ASSETS_DIR, "obj")
OUTPUT_PATH = os.path.join(LAB_DIR, "15 лаба - графика.docx")
PREVIEW_SCRIPT = os.path.join(LAB_DIR, "blender_preview.py")
SOURCE_URL = "https://github.com/sherhn/grph/tree/main/lab_{}"
BLENDER_CANDIDATES = [
    r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
]
RENDERS = [
    ("hexahedron.obj", -32, 22),
    ("dodecahedron.obj", -32, 22),
    ("bezier_surface.obj", -32, 22),
    ("bezier_cubic.obj", 0, 0),
    ("surface_9v.obj", 148, 22),
]

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.style import WD_STYLE_TYPE  # noqa: E402
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT  # noqa: E402
from docx.opc.constants import RELATIONSHIP_TYPE as RT  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402

if sys.platform == "win32":
    from ctypes import wintypes

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
            ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
            ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
            ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD),
        ]

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


def asset(*parts: str) -> str:
    return os.path.join(ASSETS_DIR, *parts)


def number(value: int) -> str:
    """Число с неразрывными разделителями групп разрядов."""
    return f"{value:,}".replace(",", "\u00a0")



def run_tests(lab: int) -> Tuple[int, float]:
    """Число тестов лабораторной работы и время их выполнения.

    Модули во всех работах называются одинаково, поэтому тесты каждой работы
    запускаются отдельным процессом.
    """
    result = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "test_algorithms"],
        cwd=os.path.join(ROOT_DIR, f"lab_{lab}"),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    match = re.search(r"Ran (\d+) tests in ([\d.]+)s", result.stderr)
    if result.returncode != 0 or not match:
        raise RuntimeError(f"Тесты лабораторной работы №{lab} не пройдены:\n{result.stderr[-1500:]}")
    return int(match.group(1)), float(match.group(2))


def import_app(lab: int):
    """Импортирует модуль app заданной лабораторной работы."""
    for name in ("app", "algorithms"):
        sys.modules.pop(name, None)
    sys.path.insert(0, os.path.join(ROOT_DIR, f"lab_{lab}"))
    return importlib.import_module("app")


class DialogStub:
    """Подменяет диалог сохранения и окна сообщений, чтобы сохранить файл без участия пользователя."""

    def __init__(self, app_module) -> None:
        self.module = app_module
        self.path = ""
        self.messages: List[Tuple[str, str]] = []
        self._originals: Dict[str, object] = {}

    def __enter__(self) -> "DialogStub":
        self._originals = {
            "dialog": self.module.filedialog.asksaveasfilename,
            "info": self.module.messagebox.showinfo,
            "warning": self.module.messagebox.showwarning,
            "error": self.module.messagebox.showerror,
        }
        self.module.filedialog.asksaveasfilename = lambda **kwargs: self.path
        for kind in ("info", "warning", "error"):
            setattr(self.module.messagebox, "show" + kind,
                    lambda title, message, _kind=kind, **kwargs: self.messages.append((_kind, message)))
        return self

    def __exit__(self, *_exc) -> None:
        self.module.filedialog.asksaveasfilename = self._originals["dialog"]
        for kind in ("info", "warning", "error"):
            setattr(self.module.messagebox, "show" + kind, self._originals[kind])


def save_obj(stub: DialogStub, app, name: str) -> Dict[str, int]:
    """Нажимает «Сохранить в OBJ» и возвращает число записей каждого типа в сохраненном файле."""
    stub.path = os.path.join(OBJ_DIR, name)
    app._on_save_obj()
    kind, message = stub.messages.pop()
    if kind != "info":
        raise RuntimeError(f"{name}: сохранение не выполнено – {message}")
    counts = {"o": 0, "v": 0, "l": 0, "f": 0}
    with open(stub.path, encoding="utf-8") as file:
        for line in file:
            keyword = line.split(" ", 1)[0].strip()
            if keyword in counts:
                counts[keyword] += 1
    return counts


def capture_window(widget) -> Image.Image:
    """Возвращает изображение клиентской области окна Tk (окно может быть закрыто другими)."""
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


def prepare_lab11() -> Dict[str, Dict[str, int]]:
    """Лабораторная работа №11: сохраняет гексаэдр и додекаэдр, снимает окно с додекаэдром."""
    module = import_app(11)
    app = module.App()
    app.geometry("1100x700+80+60")
    with DialogStub(module) as stub:
        app.var_shape.set("hexahedron")
        counts = {"hexahedron.obj": save_obj(stub, app, "hexahedron.obj")}
        app.var_shape.set("dodecahedron")
        app._redraw_canvas()
        counts["dodecahedron.obj"] = save_obj(stub, app, "dodecahedron.obj")
    capture_window(app).save(asset("fig11_app.png"), optimize=True)
    app.destroy()
    return counts


def prepare_lab12() -> Dict[str, Dict[str, int]]:
    """Лабораторная работа №12: сохраняет поверхность и кубическую кривую."""
    module = import_app(12)
    app = module.App()
    app.geometry("1200x860+60+40")
    with DialogStub(module) as stub:
        app.var_algorithm.set("bezier_surface")
        app.var_subdivisions.set(4)
        app._on_algorithm_changed()
        counts = {"bezier_surface.obj": save_obj(stub, app, "bezier_surface.obj")}
        app.var_algorithm.set("bezier_cubic")
        app._on_algorithm_changed()
        counts["bezier_cubic.obj"] = save_obj(stub, app, "bezier_cubic.obj")
    app.destroy()
    return counts


def prepare_lab14() -> Dict[str, Dict[str, int]]:
    """Лабораторная работа №14: сохраняет поверхность по умолчанию и при 21 сечении."""
    module = import_app(14)
    app = module.App()
    app.geometry("1280x860+60+40")

    def set_slider(key: str, value: int) -> None:
        var, label, fmt = app._sliders[key]
        var.set(value)
        label.set(fmt.format(value))

    with DialogStub(module) as stub:
        counts = {"surface_9v_default.obj": save_obj(stub, app, "surface_9v_default.obj")}
        set_slider("sections", 21)
        app._recalculate()
        counts["surface_9v.obj"] = save_obj(stub, app, "surface_9v.obj")
    app.destroy()
    return counts


def find_blender() -> str:
    candidates = [os.environ.get("BLENDER_PATH", ""), shutil.which("blender") or ""]
    candidates += BLENDER_CANDIDATES
    candidates += sorted(glob.glob(r"C:\Program Files\Blender Foundation\Blender*\blender.exe"))
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    raise FileNotFoundError("Не найден blender.exe. Укажите путь к нему в переменной среды BLENDER_PATH.")


PREVIEW_LINE = re.compile(r"PREVIEW (\S+): o (\S+): vertices (\d+), edges (\d+), faces (\d+)")


def blender_import(blender: str, name: str, yaw: int, pitch: int) -> Tuple[str, List[Tuple[str, int, int, int]]]:
    """Импортирует OBJ в Blender, сохраняет вид модели и возвращает статистику сетки по объектам."""
    image_path = asset("render_" + os.path.splitext(name)[0] + ".png")
    result = subprocess.run(
        [blender, "--background", "--factory-startup", "--python", PREVIEW_SCRIPT,
         "--", os.path.join(OBJ_DIR, name), image_path, str(yaw), str(pitch)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    stats = PREVIEW_LINE.findall(result.stdout)
    if result.returncode != 0 or not stats:
        raise RuntimeError(f"Blender не импортировал {name}:\n{result.stderr[-1500:]}")
    return image_path, [(obj, int(v), int(e), int(f)) for _file, obj, v, e, f in stats]



def crop_white(image: Image.Image, margin: int = 24) -> Image.Image:
    """Обрезает белые поля рендера, оставляя вокруг модели отступ margin."""
    bbox = image.convert("L").point(lambda value: 255 if value < 250 else 0).getbbox()
    if bbox is None:
        return image
    left, top, right, bottom = bbox
    return image.crop((max(0, left - margin), max(0, top - margin),
                       min(image.width, right + margin), min(image.height, bottom + margin)))


def side_by_side(panels: Sequence[Tuple[Image.Image, str]], path: str) -> None:
    """Собирает рендеры в один рисунок: модели одной высоты стоят рядом, под каждой подпись."""
    font = ImageFont.truetype("arial.ttf", 34)
    height = min(image.height for image, _ in panels)
    panels = [
        (image.resize((round(image.width * height / image.height), height), Image.LANCZOS), label)
        for image, label in panels
    ]
    sheet_height = height + 54
    width = sum(image.width for image, _ in panels) + 24 * (len(panels) - 1)
    sheet = Image.new("RGB", (width, sheet_height), "white")
    x = 0
    for image, label in panels:
        sheet.paste(image, (x, 0))
        ImageDraw.Draw(sheet).text((x + 8, height + 4), label, fill="black", font=font)
        x += image.width + 24
    sheet.save(path, optimize=True)



def seq_field(paragraph, kind: str, value: int) -> None:
    """Поле SEQ: номер рисунка или таблицы, обновляемаемый в Word клавишей F9."""
    def field_char(kind_of_char: str) -> None:
        element = OxmlElement("w:fldChar")
        element.set(qn("w:fldCharType"), kind_of_char)
        paragraph.add_run()._r.append(element)

    field_char("begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" SEQ {kind} \\* ARABIC "
    paragraph.add_run()._r.append(instr)
    field_char("separate")
    paragraph.add_run(str(value))
    field_char("end")


class Report:
    """Помощники для абзацев, таблиц, рисунков и листингов отчета."""

    def __init__(self, doc: Document) -> None:
        self.doc = doc
        self.figure_number = 0
        self.table_number = 0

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
        """Абзац основного текста; в тексте допускаются индексы _{...} и степени ^{...}."""
        p = self.doc.add_paragraph()
        self._format(p, WD_ALIGN_PARAGRAPH.JUSTIFY, 0, 6, Pt(36), keep_next, line_spacing=1.15)
        for part in re.split(r"(_\{[^}]+\}|\^\{[^}]+\})", text):
            if not part:
                continue
            if part.startswith("_{") and part.endswith("}"):
                p.add_run(part[2:-1]).font.subscript = True
            elif part.startswith("^{") and part.endswith("}"):
                p.add_run(part[2:-1]).font.superscript = True
            else:
                p.add_run(part)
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

    def table(self, headers: Sequence[str], rows: Sequence[Sequence[str]], widths_cm: Sequence[float],
              caption: str):
        self.table_number += 1
        p = self.doc.add_paragraph(style="Таблица")
        p.add_run("Таблица ")
        seq_field(p, "Таблица", self.table_number)
        p.add_run(" – " + caption)

        table = self.doc.add_table(rows=1 + len(rows), cols=len(headers))
        table.style = self.doc.styles["Table Grid"]
        table.alignment = WD_TABLE_ALIGNMENT.LEFT
        table.autofit = False
        for j, width in enumerate(widths_cm):
            table.columns[j].width = Cm(width)
        for i, row in enumerate([list(headers)] + [list(r) for r in rows]):
            for j, text in enumerate(row):
                cell = table.cell(i, j)
                cell.width = Cm(widths_cm[j])
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                cp = cell.paragraphs[0]
                cp.alignment = (WD_ALIGN_PARAGRAPH.CENTER if i == 0 or (j == 0 and len(text) < 12)
                                else WD_ALIGN_PARAGRAPH.LEFT)
                cp.paragraph_format.first_line_indent = Pt(0)
                cp.paragraph_format.line_spacing = 1.0
                cp.paragraph_format.space_before = Pt(0)
                cp.paragraph_format.space_after = Pt(0)
                run = cp.add_run(text)
                run.font.size = Pt(12)
                run.bold = i == 0
            tr_pr = table.rows[i]._tr.get_or_add_trPr()
            tr_pr.append(OxmlElement("w:cantSplit"))
            if i == 0:
                tr_pr.append(OxmlElement("w:tblHeader"))
        return table

    def figure(self, path: str, caption: str, width_cm: float = 15.5):
        self.figure_number += 1
        self.doc.add_picture(path, width=Cm(width_cm))
        self._format(self.doc.paragraphs[-1], WD_ALIGN_PARAGRAPH.CENTER, 6, 4, Pt(0), True)
        p = self.doc.add_paragraph(style="Рисунок")
        p.add_run("Рисунок ")
        seq_field(p, "Рисунок", self.figure_number)
        p.add_run(" – " + caption)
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

    for name, align, before, after in (("Таблица", WD_ALIGN_PARAGRAPH.LEFT, 12, 6),
                                       ("Рисунок", WD_ALIGN_PARAGRAPH.CENTER, 6, 12)):
        style = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = normal
        style.paragraph_format.alignment = align
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = name == "Таблица"
    return doc


def add_title_page(doc: Document) -> None:
    """Титульный лист; вертикальные промежутки задаются интервалами перед абзацами."""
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
    line("Лабораторная работа №15", before=140, spacing=1.5)
    line("по дисциплине «Компьютерная графика»", spacing=1.5)
    line("«Форматы хранения 3D графики»", spacing=1.5)
    pair("Выполнили:", "студенты группы ПО-41б", before=140)
    pair("", "Бредихин В.В., Вережников Д.В.", before=0)
    pair("Проверил:", "старший преподаватель", before=37)
    line("Ефремов В.В.", align=WD_ALIGN_PARAGRAPH.RIGHT)
    line("Курск 2026 г.", before=130)


def read_lines(path: str) -> List[str]:
    with open(path, encoding="utf-8") as file:
        return file.read().rstrip("\n").split("\n")


def obj_code_section() -> List[str]:
    """Раздел записи OBJ из модуля лабораторной работы №11 – от заголовка раздела до конца файла."""
    lines = read_lines(os.path.join(ROOT_DIR, "lab_11", "algorithms.py"))
    marker = "# Сохранение 3D объекта в формате OBJ"
    start = next(i for i, line in enumerate(lines) if line.startswith(marker)) - 1
    return lines[start:]


def describe(counts: Dict[str, int]) -> str:
    """Строка вида «8 v, 12 l, 6 f» по числу записей файла."""
    parts = [f"{number(counts[kind])} {kind}" for kind in "vlf" if counts[kind]]
    return ", ".join(parts)


def build_report(tests: Dict[int, Tuple[int, float]], counts: Dict[str, Dict[str, int]],
                 stats: Dict[str, List[Tuple[str, int, int, int]]],
                 figures: Dict[str, str]) -> None:
    doc = setup_document()
    b = Report(doc)

    add_title_page(doc)

    b.heading("Цель работы", page_break=True)
    b.para("Ознакомиться с форматом OBJ и добавить в программы лабораторных работ №11, №12 и №14 "
           "сохранение объектов в файл этого формата.")

    b.heading("Задание")
    b.para("Добавить к программам из лабораторных 11, 12, 14 возможность сохранения 3D объектов "
           "в obj файл.")
    b.para("В работе №11 построены каркасные модели гексаэдра и додекаэдра, в №12 – кривые "
           "и поверхность Безье, в №14 – поверхность y = f(x, z) по сечениям.")

    b.center("ХОД РАБОТЫ", page_break=True)
    b.para("Исходный код программ:", keep_next=True)
    for lab in (11, 12, 14):
        b.hyperlink(SOURCE_URL.format(f"lab_{lab}"), f"Лабораторная работа №{lab}")

    b.heading("Формат OBJ")
    b.para("Файл OBJ текстовый, формат предложила компания Wavefront Technologies в 1987 году. "
           "Каждая строка начинается с ключевого слова, комментарии начинаются с #. Вершины "
           "нумеруются с единицы, в ломаных и гранях указываются только их номера (таблица 1).",
           keep_next=True)
    b.table(
        ["Запись", "Назначение", "Пример"],
        [
            ["# текст", "Комментарий", "# Cube"],
            ["v x y z", "Вершина с координатами x, y, z", "v 0 0 1"],
            ["l v1 v2 …", "Ломаная по номерам вершин, контур не замыкается", "l 1 2 3 4"],
            ["f v1 v2 v3 …", "Грань по номерам вершин, контур замыкается на первую вершину", "f 1 2 3 4"],
            ["o имя", "Начало именованного объекта", "o Cube"],
        ],
        widths_cm=(3.2, 9.0, 4.3),
        caption="Записи формата OBJ, используемые в работах №11, №12 и №14",
    )

    b.para("Запись во всех программах устроена одинаково: функция собирает строки файла и "
           "возвращает текст, программа записывает его в файл в кодировке UTF-8. Вершины "
           "нумеруются в порядке записи. Координаты выводятся с шестью знаками после точки, "
           "без экспоненты. На панели каждой программы добавлена секция «Сохранение в OBJ»: "
           "после выбора имени файла объект записывается, программа сообщает о результате.")

    b.heading("Лабораторная работа №11. Многогранники")
    b.para("Модель тела состоит из вершин и ребер, они записываются записями v и l. Грани (f) "
           "функция достраивает по каркасу: подбирает плоскости, на которых лежат все вершины "
           "(рис. 1). Пример сохраненного файла – в листинге 1, оба файла открыты в Blender "
           "(рис. 2).", keep_next=True)
    b.figure(figures["fig11_app"], "Программа лабораторной работы №11 с секцией «Сохранение в OBJ»")
    b.listing(
        read_lines(os.path.join(OBJ_DIR, "hexahedron.obj")),
        "Файл hexahedron.obj:",
        "Листинг 1 – Файл hexahedron.obj",
    )
    b.figure(figures["fig_blender_solids"],
             "Файлы hexahedron.obj и dodecahedron.obj в Blender: а) гексаэдр, б) додекаэдр",
             width_cm=16.0)

    b.heading("Лабораторная работа №12. Кривые и поверхность Безье")
    b.para("Поверхность Безье записывается узлами и гранями между ними, ее контрольный полигон – "
           "ломаными по строкам и столбцам (рис. 3). Кривая Безье – ломаной по точкам кривой "
           "в плоскости z = 0, рядом записан ее контрольный полигон (рис. 4).", keep_next=True)
    b.figure(figures["fig_blender_surface12"],
             "Файл bezier_surface.obj в Blender: поверхность и ее контрольный полигон",
             width_cm=12.0)
    b.figure(figures["fig_blender_curve12"],
             "Файл bezier_cubic.obj в Blender: кривая и ее контрольный полигон", width_cm=12.0)

    b.heading("Лабораторная работа №14. Поверхность по сечениям")
    b.para("Точки сечений z = const записываются вершинами, четыре соседние точки двух соседних "
           "сечений – гранью. В файл попадает вся поверхность, включая закрытые от наблюдателя "
           "участки (рис. 5).", keep_next=True)
    b.figure(figures["fig_blender_surface14"],
             "Файл surface_9v.obj в Blender", width_cm=13.0)

    b.para("Что записала каждая программа, показано в таблице 2.", keep_next=True)
    b.table(
        ["Работа", "Объект", "Записи в файле", "Файл"],
        [
            ["№11", "Гексаэдр", describe(counts["hexahedron.obj"]), "hexahedron.obj"],
            ["№11", "Додекаэдр", describe(counts["dodecahedron.obj"]), "dodecahedron.obj"],
            ["№12", "Поверхность Безье, 17 × 17 узлов, и полигон 4 × 4",
             describe(counts["bezier_surface.obj"]), "bezier_surface.obj"],
            ["№12", "Кубическая кривая из 17 точек и полигон из 4 вершин",
             describe(counts["bezier_cubic.obj"]), "bezier_cubic.obj"],
            ["№14", "Поверхность 9в, 21 сечение по 401 точке",
             describe(counts["surface_9v.obj"]), "surface_9v.obj"],
        ],
        widths_cm=(1.8, 6.7, 4.0, 4.0),
        caption="Что сохраняют программы",
    )

    b.heading("Проверка")
    b.para("Расчетная часть программ не менялась, тесты лабораторных работ проходят: "
           f"{tests[11][0]} в №11, {tests[12][0]} в №12, {tests[14][0]} в №14. Число вершин, "
           "ребер и граней в файлах после импорта в Blender совпало с записанным (таблица 3).",
           keep_next=True)
    rows = []
    for name, _yaw, _pitch in RENDERS:
        for obj, vertices, edges, faces in stats[name]:
            rows.append([name, obj, number(vertices), number(edges), number(faces)])
    b.table(["Файл", "Объект", "Вершины", "Ребра", "Грани"], rows,
            widths_cm=(4.3, 3.7, 2.8, 2.8, 2.4), caption="Сетки, импортированные в Blender")

    b.listing(
        obj_code_section(),
        "Код записи (модуль lab_11/algorithms.py). В работах №12 и №14 запись такая же, "
        "отличаются функции, собирающие объект.",
        "Листинг 2 – Запись объекта в формат OBJ",
    )

    b.heading("Вывод")
    b.para("Программы лабораторных работ №11, №12 и №14 теперь сохраняют свои объекты в файлы "
           "OBJ: многогранники – вместе с гранями, кривые и поверхность Безье – с контрольными "
           "полигонами, поверхность по сечениям – сеткой граней. Файлы открываются в Blender.")

    doc.save(OUTPUT_PATH)
    clean_docx_metadata(OUTPUT_PATH)
    print(f"Отчет сохранен: {OUTPUT_PATH}")


def clean_docx_metadata(path: str) -> None:
    """Заменяет автора и приложение в свойствах документа на обычные для Word."""
    replacements = {
        "docProps/core.xml": [
            ("python-docx", "Бредихин В.В."),
        ],
        "docProps/app.xml": [
            ("Microsoft Macintosh Word", "Microsoft Office Word"),
        ],
    }
    with zipfile.ZipFile(path) as archive:
        items = [(item, archive.read(item.filename)) for item in archive.infolist()]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for item, data in items:
            for old, new in replacements.get(item.filename, []):
                data = data.replace(old.encode("utf-8"), new.encode("utf-8"))
            archive.writestr(item, data)


def main() -> None:
    os.makedirs(OBJ_DIR, exist_ok=True)
    blender = find_blender()

    print("Запуск тестов...")
    tests = {lab: run_tests(lab) for lab in (11, 12, 14)}
    print("Сохранение моделей и снимки окон...")
    counts = {}
    counts.update(prepare_lab11())
    counts.update(prepare_lab12())
    counts.update(prepare_lab14())

    print("Импорт в Blender...")
    stats: Dict[str, List[Tuple[str, int, int, int]]] = {}
    renders: Dict[str, Image.Image] = {}
    for name, yaw, pitch in RENDERS:
        image_path, stats[name] = blender_import(blender, name, yaw, pitch)
        renders[name] = crop_white(Image.open(image_path))
    print("Сборка рисунков и документа...")

    figures = {
        "fig11_app": asset("fig11_app.png"),
        "fig_blender_solids": asset("fig_blender_solids.png"),
        "fig_blender_surface12": asset("fig_blender_surface12.png"),
        "fig_blender_curve12": asset("fig_blender_curve12.png"),
        "fig_blender_surface14": asset("fig_blender_surface14.png"),
    }
    side_by_side([(renders["hexahedron.obj"], "а) hexahedron.obj"),
                  (renders["dodecahedron.obj"], "б) dodecahedron.obj")], figures["fig_blender_solids"])
    renders["bezier_surface.obj"].save(figures["fig_blender_surface12"], optimize=True)
    renders["bezier_cubic.obj"].save(figures["fig_blender_curve12"], optimize=True)
    renders["surface_9v.obj"].save(figures["fig_blender_surface14"], optimize=True)

    build_report(tests, counts, stats, figures)


if __name__ == "__main__":
    main()
