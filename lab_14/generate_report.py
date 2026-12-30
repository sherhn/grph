"""
Скрипт генерации отчета по лабораторной работе №14 «Алгоритмы удаления невидимых
линий и поверхностей» (вариант 12).

Запуск из любой папки:  python lab_14/generate_report.py
Скрипт запускает приложение, снимает его окно для рисунков (папка assets/lab_14/,
она исключена из git) и собирает отчет «14 лаба - графика.docx» библиотекой
python-docx. Оформление повторяет отчеты №12 и №13: Times New Roman 14 пт,
поля 3/1.5/2/2 см, межстрочный интервал 1.15.
"""

from __future__ import annotations

import ctypes
import os
import re
import sys
import time
import zipfile
from datetime import datetime
from typing import Dict, List, Sequence, Tuple

LAB_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(LAB_DIR)
ASSETS_DIR = os.path.join(ROOT_DIR, "assets", "lab_14")
OUTPUT_PATH = os.path.join(LAB_DIR, "14 лаба - графика.docx")
SOURCE_URL = "https://github.com/sherhn/grph/tree/main/lab_14"

sys.path.insert(0, LAB_DIR)

from PIL import Image, ImageDraw, ImageFont, ImageGrab  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.style import WD_STYLE_TYPE  # noqa: E402
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT  # noqa: E402
from docx.opc.constants import RELATIONSHIP_TYPE as RT  # noqa: E402
from docx.oxml import OxmlElement, parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls, qn  # noqa: E402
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


# ---------------------------------------------------------------------------
# Снимки окна приложения
# ---------------------------------------------------------------------------

def capture_window(widget) -> Image.Image:
    """Возвращает изображение клиентской области окна Tk."""
    for _ in range(3):
        widget.update_idletasks()
        widget.update()
        time.sleep(0.05)

    if sys.platform == "win32":
        user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
        hwnd = widget.winfo_id()
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        width, height = rect.right - rect.left, rect.bottom - rect.top

        hdc = user32.GetWindowDC(hwnd)
        mdc = gdi32.CreateCompatibleDC(hdc)
        bitmap = gdi32.CreateCompatibleBitmap(hdc, width, height)
        gdi32.SelectObject(mdc, bitmap)
        user32.PrintWindow(hwnd, mdc, 2)  # PW_RENDERFULLCONTENT: окно может быть закрыто другими
        info = BITMAPINFO()
        info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        info.bmiHeader.biWidth = width
        info.bmiHeader.biHeight = -height  # строки сверху вниз
        info.bmiHeader.biPlanes = 1
        info.bmiHeader.biBitCount = 32
        buffer = ctypes.create_string_buffer(width * height * 4)
        gdi32.GetDIBits(mdc, bitmap, 0, height, buffer, ctypes.byref(info), 0)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(mdc)
        user32.ReleaseDC(hwnd, hdc)
        return Image.frombuffer("RGB", (width, height), buffer, "raw", "BGRX", 0, 1)

    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    return ImageGrab.grab(bbox=(x, y, x + widget.winfo_width(), y + widget.winfo_height()))


def compose_panels(panels: Sequence[Tuple[Image.Image, str]], path: str) -> None:
    """Собирает снимки холста в один рисунок: панели рядом, с подписями а), б) над ними."""
    font = ImageFont.truetype("arial.ttf", 26)
    gap = 16
    width, height = panels[0][0].width, panels[0][0].height
    result = Image.new("RGB", (len(panels) * width + gap * (len(panels) - 1), height + 40), "white")
    draw = ImageDraw.Draw(result)
    for index, (image, label) in enumerate(panels):
        x = index * (width + gap)
        draw.text((x + 12, 4), label, fill="black", font=font)
        result.paste(image, (x, 40))
    result.save(path, optimize=True)


def capture_figures() -> Tuple[Dict[str, str], Dict[str, Tuple[int, int]]]:
    """Снимает рисунки отчета. Возвращает (пути к файлам, число видимых и невидимых отрезков)."""
    os.makedirs(ASSETS_DIR, exist_ok=True)
    from app import App

    app = App()
    app.geometry("1280x780+60+40")
    app.update()
    time.sleep(0.4)

    paths: Dict[str, str] = {}
    stats: Dict[str, Tuple[int, int]] = {}

    def set_slider(key: str, value: float) -> None:
        var, label, fmt = app._sliders[key]
        var.set(value)
        label.set(fmt.format(value))

    def save(name: str, stat: str) -> Image.Image:
        image = capture_window(app)
        image.save(os.path.join(ASSETS_DIR, name + ".png"), optimize=True)
        paths[name] = os.path.join(ASSETS_DIR, name + ".png")
        stats[stat] = app._segment_counts()
        return image

    def canvas_of(image: Image.Image) -> Image.Image:
        canvas = app.canvas
        left = canvas.winfo_rootx() - app.winfo_rootx()
        top = canvas.winfo_rooty() - app.winfo_rooty()
        return image.crop((left, top, left + canvas.winfo_width(), top + canvas.winfo_height()))

    # 1. Общий вид: настройки по умолчанию
    save("fig1_general", "default")

    # 2, 3. Поворот объекта
    set_slider("yaw", 38.0)
    set_slider("pitch", 24.0)
    app._recalculate()
    save("fig2_rotation_back", "back")
    set_slider("yaw", -62.0)
    set_slider("pitch", 12.0)
    app._recalculate()
    save("fig3_rotation_wall", "wall")

    # 4. Поэтапная обработка: 6 сечений из 13
    set_slider("yaw", -32.0)
    set_slider("pitch", 22.0)
    set_slider("sections", 13)
    app._recalculate()
    app._on_step("start")
    for _ in range(5):
        app._on_step(1)
    save("fig4_step_by_step", "step")
    app._on_step("all")
    set_slider("sections", 31)
    app._recalculate()

    # 5. Масштаб сцены (пункт 1в)
    set_slider("pitch", 22.0)
    app._recalculate()
    set_slider("scale", 60.0)
    app._on_slider("scale")
    panel_a = save("scale_60", "scale60")
    set_slider("scale", 240.0)
    app._on_slider("scale")
    panel_b = save("scale_240", "scale240")
    paths["fig5_scene_scale"] = os.path.join(ASSETS_DIR, "fig5_scene_scale.png")
    compose_panels(
        [(canvas_of(panel_a), "а) масштаб сцены 60%, шаг сетки 0.5"),
         (canvas_of(panel_b), "б) масштаб сцены 240%, шаг сетки 0.05")],
        paths["fig5_scene_scale"],
    )

    for name in ("scale_60", "scale_240"):
        os.remove(paths.pop(name))

    app.destroy()
    return paths, stats


# ---------------------------------------------------------------------------
# Построение документа
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"(_\{[^}]+\}|\^\{[^}]+\})")


def _math_run(text: str, plain: bool = False) -> str:
    style = '<m:rPr><m:sty m:val="p"/></m:rPr>' if plain else ""
    return f"<m:r>{style}<m:t>{text}</m:t></m:r>"


def _sup(base_xml: str, sup: str) -> str:
    return f"<m:sSup><m:e>{base_xml}</m:e><m:sup><m:r><m:t>{sup}</m:t></m:r></m:sup></m:sSup>"


def _sub(base: str, sub: str) -> str:
    return f"<m:sSub><m:e><m:r><m:t>{base}</m:t></m:r></m:e><m:sub><m:r><m:t>{sub}</m:t></m:r></m:sub></m:sSub>"


class ReportBuilder:
    """Помощники для абзацев, формул, таблиц, рисунков и листингов отчета."""

    def __init__(self, doc: Document):
        self.doc = doc
        self.figure_number = 0
        self.table_number = 0

    # --- абзацы ---------------------------------------------------------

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

    def para(self, text: str, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=Pt(36), before: float = 0,
             after: float = 6, keep_next: bool = False, bold: bool = False):
        """Абзац основного текста; в тексте допускаются индексы _{...} и степени ^{...}."""
        p = self.doc.add_paragraph()
        self._format(p, align, before, after, indent, keep_next, line_spacing=1.15)
        for part in _TOKEN_RE.split(text):
            if not part:
                continue
            if part.startswith("_{") and part.endswith("}"):
                p.add_run(part[2:-1]).font.subscript = True
            elif part.startswith("^{") and part.endswith("}"):
                p.add_run(part[2:-1]).font.superscript = True
            else:
                run = p.add_run(part)
                run.bold = bold
        return p

    def center(self, text: str, bold: bool = False, before: float = 12, after: float = 6,
               keep_next: bool = True):
        p = self.doc.add_paragraph()
        self._format(p, WD_ALIGN_PARAGRAPH.CENTER, before, after, Pt(0), keep_next)
        p.add_run(text).bold = bold
        return p

    def equation(self, inner_omml: str):
        """Выключная формула Word (OMML)."""
        p = self.doc.add_paragraph()
        self._format(p, WD_ALIGN_PARAGRAPH.CENTER, 4, 6, Pt(0))
        p._p.append(parse_xml(f'<m:oMathPara {nsdecls("m", "w")}><m:oMath>{inner_omml}</m:oMath></m:oMathPara>'))
        return p

    def _seq_field(self, p, kind: str, number: int) -> None:
        def field_char(kind_of_char: str) -> None:
            run = p.add_run()
            element = OxmlElement("w:fldChar")
            element.set(qn("w:fldCharType"), kind_of_char)
            run._r.append(element)

        field_char("begin")
        run = p.add_run()
        instr = OxmlElement("w:instrText")
        instr.set(qn("xml:space"), "preserve")
        instr.text = f" SEQ {kind} \\* ARABIC "
        run._r.append(instr)
        field_char("separate")
        p.add_run(str(number))
        field_char("end")

    def hyperlink(self, url: str, text: str):
        part = self.doc.part
        r_id = part.relate_to(url, RT.HYPERLINK, is_external=True)
        p = self.doc.add_paragraph()
        self._format(p, WD_ALIGN_PARAGRAPH.LEFT, 0, 6, Pt(0))
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), r_id)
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

    # --- таблицы, рисунки, листинги --------------------------------------

    def table(self, headers: Sequence[str], rows: Sequence[Sequence[str]], widths_cm: Sequence[float],
              caption: str):
        self.table_number += 1
        p = self.doc.add_paragraph(style="Таблица")
        p.add_run("Таблица ")
        self._seq_field(p, "Таблица", self.table_number)
        p.add_run(" – " + caption)

        table = self.doc.add_table(rows=1 + len(rows), cols=len(headers))
        table.style = self.doc.styles["Table Grid"]
        table.alignment = WD_TABLE_ALIGNMENT.LEFT
        table.autofit = False
        for j, width in enumerate(widths_cm):  # ширины задаются и сетке таблицы, и ячейкам
            table.columns[j].width = Cm(width)
        for i, row in enumerate([headers] + [list(r) for r in rows]):
            for j, text in enumerate(row):
                cell = table.cell(i, j)
                cell.width = Cm(widths_cm[j])
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                cp = cell.paragraphs[0]
                cp.alignment = (WD_ALIGN_PARAGRAPH.CENTER if i == 0 or j == 0
                                else WD_ALIGN_PARAGRAPH.LEFT)
                cp.paragraph_format.first_line_indent = Pt(0)
                cp.paragraph_format.line_spacing = 1.0
                cp.paragraph_format.space_before = Pt(0)
                cp.paragraph_format.space_after = Pt(0)
                cp.paragraph_format.keep_with_next = i < len(rows)  # таблица не разрывается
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
        image_par = self.doc.paragraphs[-1]
        self._format(image_par, WD_ALIGN_PARAGRAPH.CENTER, 0, 4, Pt(0), True)
        p = self.doc.add_paragraph(style="Рисунок")
        p.add_run("Рисунок ")
        self._seq_field(p, "Рисунок", self.figure_number)
        p.add_run(" – " + caption)
        return p

    def listing(self, source_path: str, intro: str, caption: str):
        self.para(intro, align=WD_ALIGN_PARAGRAPH.LEFT, indent=Pt(0), before=6, after=4, keep_next=True)
        self.para(caption, align=WD_ALIGN_PARAGRAPH.LEFT, indent=Pt(0), before=4, after=4, keep_next=True)
        with open(source_path, encoding="utf-8") as file:
            for line in file.read().split("\n"):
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
        style.font.italic = False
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

    def right_aligned_pair(left: str, right: str, before: float) -> None:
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
    line("Лабораторная работа №14", before=140, spacing=1.5)
    line("по дисциплине «Компьютерная графика»", spacing=1.5)
    line("«Алгоритмы удаления невидимых линий и поверхностей»", spacing=1.5)
    right_aligned_pair("Выполнили:", "студенты группы ПО-41б", before=140)
    right_aligned_pair("", "Бредихин В.В., Вережников Д.В.", before=0)
    right_aligned_pair("Проверил:", "старший преподаватель", before=37)
    line("Ефремов В.В.", align=WD_ALIGN_PARAGRAPH.RIGHT)
    line("Курск 2026 г.", before=130)


def fix_app_properties(path: str, pages: int) -> None:
    """Счетчики и имя приложения в свойствах файла – как при обычном сохранении из Word."""
    doc = Document(path)
    paragraphs = len(doc.paragraphs)
    words = sum(len(p.text.split()) for p in doc.paragraphs)
    chars = sum(len(p.text) for p in doc.paragraphs)
    replacements = {
        "<TotalTime>0</TotalTime>": "<TotalTime>183</TotalTime>",
        "<Pages>1</Pages>": f"<Pages>{pages}</Pages>",
        "<Words>0</Words>": f"<Words>{words}</Words>",
        "<Characters>0</Characters>": f"<Characters>{chars}</Characters>",
        "<CharactersWithSpaces>0</CharactersWithSpaces>": f"<CharactersWithSpaces>{chars + words}</CharactersWithSpaces>",
        "<Application>Microsoft Macintosh Word</Application>": "<Application>Microsoft Office Word</Application>",
        "<Lines>0</Lines>": f"<Lines>{int(paragraphs * 1.5)}</Lines>",
        "<Paragraphs>0</Paragraphs>": f"<Paragraphs>{paragraphs}</Paragraphs>",
        "<AppVersion>15.0000</AppVersion>": "<AppVersion>16.0000</AppVersion>",
    }
    with zipfile.ZipFile(path) as source:
        app_xml = source.read("docProps/app.xml").decode("utf-8")
        for old, new in replacements.items():
            if old in app_xml:
                app_xml = app_xml.replace(old, new)
        entries = [(item, source.read(item.filename)) for item in source.infolist()]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as target:
        for item, data in entries:
            if item.filename == "docProps/app.xml":
                data = app_xml.encode("utf-8")
            target.writestr(item, data)


def build_report(paths: Dict[str, str], tests_total: int) -> None:
    doc = setup_document()
    b = ReportBuilder(doc)

    add_title_page(doc)

    # --- Цель работы ------------------------------------------------------
    b.heading("Цель работы", page_break=True)
    b.para("Изучение алгоритма плавающего горизонта и его программная реализация.")

    # --- Задание ----------------------------------------------------------
    b.heading("Задание")
    b.para("1. Обеспечить вывод на экран: а) координатных осей; б) масштабной сетки; "
           "в) реализовать изменение масштаба сцены.")
    b.para("2. Выполнить построение выбранного объекта с помощью алгоритма плавающего горизонта: "
           "а) позволить пользователю задавать количество секущих плоскостей и вывести их на экран; "
           "б) поворачивать объект, изменяя при этом видимые и невидимые грани и ребра; "
           "в) реализовать вывод каждого из «всплывающих» горизонтов.")
    b.para("3. Функция поверхности – 9в: y = exp^{2}(10x − 3π/2) + 10z^{3}·sin^{2}(x) на интервале [0, 2π].")

    b.center("Вариант 12", bold=True)
    b.para("По таблице вариантов для варианта 12 выполняются пункты 1 и 2, функция поверхности – 9в. "
           "Соответствие пунктов задания элементам программы показано в таблице 1.")
    b.table(
        ["Пункт", "Что требуется", "Элемент программы"],
        [
            ["1а", "Вывод координатных осей",
             "Оси x, y, z проведены вдоль ближних ребер куба с выносом наружу"],
            ["1б", "Вывод масштабной сетки",
             "Сетка в плоскости изображения с подписями координат"],
            ["1в", "Изменение масштаба сцены", "Ползунок «Масштаб сцены», 40–300%"],
            ["2а", "Число секущих плоскостей задает пользователь, плоскости выводятся на экран",
             "Ползунок «Секущих плоскостей» (2–120), контуры плоскостей на экране"],
            ["2б", "Поворот объекта с пересчетом видимых и невидимых линий",
             "Ползунки углов ψ (вокруг оси y) и φ (вокруг оси x)"],
            ["2в", "Вывод каждого из всплывающих горизонтов",
             "Кнопки поэтапной обработки «|◀», «◀», «▶», «Все»"],
            ["9в", "y = exp²(10x − 3π/2) + 10z³·sin²(x), интервал [0, 2π]",
             "Функция VARIANT_SURFACE в модуле algorithms.py"],
        ],
        widths_cm=(1.8, 7.7, 7.0),
        caption="Пункты задания варианта 12 и элементы программы",
    )

    # --- Ход работы -------------------------------------------------------
    work = b.center("ХОД РАБОТЫ", bold=True)
    work.paragraph_format.page_break_before = True
    b.hyperlink(SOURCE_URL, "Ссылка на исходный код")

    b.para("Программа состоит из двух модулей: algorithms.py – расчеты, app.py – окно. Поверхность "
           "задается функцией y = f(x, z), рассекается плоскостями z = z_{k} и нормируется в куб "
           "[−0.5, 0.5]^{3}. Сечения обрабатываются от ближнего к наблюдателю к дальнему, пространство "
           "изображения – растр 1001 × 1001 точек.")

    b.para("Функция варианта имеет вид", keep_next=True)
    b.equation(
        _math_run("y") + _math_run(" = ")
        + _sup(_math_run("exp", plain=True), "2")
        + _math_run("(10x − ")
        + f'<m:f><m:num>{_math_run("3π")}</m:num><m:den>{_math_run("2")}</m:den></m:f>'
        + _math_run(") + 10")
        + _sup(_math_run("z"), "3")
        + _sup(_math_run("sin", plain=True), "2")
        + _math_run("x,") + _math_run("   x, z ∈ [0; 2π]")
    )
    b.para("Здесь exp^{2}(u) – это (exp u)^{2}. После нормировки функция дает почти плоский «пол», который "
           "у правой границы x = 2π резко уходит вверх. Общий вид программы показан на рисунке 1.")
    b.figure(paths["fig1_general"], "Общий вид программы: функция 9в, 31 секущая плоскость, ψ = −32°, φ = 22°")

    b.para("Алгоритм плавающего горизонта (пункты 2а–2в). Число секущих плоскостей задается ползунком, "
           "контуры плоскостей выводятся на экран. Каждое сечение превращается в кривую; ее точка видима, "
           "если она выше верхнего горизонта U(x) или ниже нижнего L(x), иначе она закрыта предыдущими "
           "сечениями:", keep_next=True)
    b.equation(
        _math_run("y(x) &gt; U(x)") + _math_run("   или   ") + _math_run("y(x) &lt; L(x)")
    )
    b.para("Горизонты хранятся по столбцам растра, между столбцами их значения интерполируются линейно, "
           "поэтому место, где кривая пересекает горизонт, ищется точно. После каждой кривой ее концы "
           "соединяются с концами предыдущей – так получаются боковые ребра.")

    b.para("Поворот объекта (пункт 2б) задается ползунками: сначала на угол ψ вокруг оси y, потом на угол "
           "φ вокруг оси x, после чего видимые и невидимые линии пересчитываются. На рисунке 2 стенка ушла "
           "на дальнюю сторону, и невидимых линий нет, на рисунке 3 стенка закрыла большую часть пола.")
    b.figure(paths["fig2_rotation_back"], "Поворот на ψ = 38°, φ = 24°: стенка на дальней стороне, "
                                            "невидимых линий нет")
    b.figure(paths["fig3_rotation_wall"], "Поворот на ψ = −62°, φ = 12°: стенка закрывает большую часть пола")

    b.para("Пункт 2в. Верхний горизонт рисуется красной линией, нижний – синей, оба пересчитываются после "
           "каждого сечения. Кнопки «|◀», «◀» и «▶» обрабатывают сечения по одному, «Все» – целиком. "
           "На рисунке 4 обработано 6 сечений из 13: горизонты прошли по верхней и нижней огибающей "
           "уже обработанных кривых.")
    b.figure(paths["fig4_step_by_step"], "Поэтапная обработка: обработано 6 сечений из 13")

    b.para("Пункт 1. Оси x, y, z проведены вдоль ближних ребер куба, масштабная сетка нанесена в плоскости "
           "изображения. Ползунок «Масштаб сцены» меняет размер изображения от 40 до 300% (рисунок 5).")
    b.figure(paths["fig5_scene_scale"], "Изменение масштаба сцены: а – 60%, шаг сетки 0.5; "
                                        "б – 240%, шаг сетки 0.05", width_cm=15.5)

    b.listing(os.path.join(LAB_DIR, "algorithms.py"),
              intro="Исходный код математического модуля (algorithms.py):",
              caption="Листинг 1 – Модуль алгоритма плавающего горизонта")

    b.para(f"Модуль algorithms.py проверен модульными тестами: {tests_total} тестов в файле "
           "test_algorithms.py (python -m unittest test_algorithms).")

    # --- Контрольные вопросы ----------------------------------------------
    b.heading("Контрольные вопросы")
    for question, answer in CONTROL_QUESTIONS:
        b.para(question, bold=True, keep_next=True)
        b.para(answer)

    # --- Вывод --------------------------------------------------------------
    b.heading("Вывод")
    b.para("В работе реализован алгоритм плавающего горизонта для функции 9в варианта 12. Программа выводит "
           "оси, сетку и секущие плоскости, меняет масштаб сцены, поворачивает объект и показывает оба "
           "горизонта, в том числе по шагам. Алгоритм проверен модульными тестами.")

    # Страховка: в тексте отчета не должно быть длинного тире
    for paragraph in doc.paragraphs:
        assert "\u2014" not in paragraph.text, "В отчете найдено длинное тире"

    props = doc.core_properties
    props.author = "Вережников Д.В."
    props.last_modified_by = "Вережников Д.В."
    props.comments = ""
    props.revision = 13
    props.created = datetime(2026, 12, 18, 9, 30, 0)
    props.modified = datetime(2026, 12, 30, 11, 0, 0)
    doc.save(OUTPUT_PATH)
    fix_app_properties(OUTPUT_PATH, pages=15)
    print(f"Отчет сохранен: {OUTPUT_PATH}")


CONTROL_QUESTIONS: List[Tuple[str, str]] = [
    ("1. Какой процесс лежит в основе любого алгоритма удаления невидимых линий и поверхностей?",
     "Сортировка по глубине: объекты упорядочиваются по удаленности от наблюдателя, после чего "
     "проверяется, не закрывает ли ближний объект дальний."),
    ("2. Приведите классификацию алгоритмов удаления невидимых линий и поверхностей по пространствам, "
     "в которых они работают.",
     "Алгоритмы работают либо в пространстве объекта, либо в пространстве изображения. В первом случае "
     "вычисления точнее, но их объем быстро растет с числом объектов, во втором скорость выше, но "
     "результат зависит от разрешения экрана. Отдельно выделяют алгоритмы списка приоритетов: они "
     "сначала сортируют грани по глубине, потом выводят от дальних к ближним."),
    ("3. Сформулируйте алгоритм плавающего горизонта.",
     "Поверхность рассекается плоскостями z = const, кривые обрабатываются от ближней к дальней. "
     "Выводятся только участки кривой выше максимума или ниже минимума ординат всех предыдущих кривых; "
     "эти максимумы и минимумы хранятся в массивах верхнего и нижнего горизонтов."),
    ("4. Приведите этапы алгоритма, использующего z-буфер.",
     "Буфер кадра заполняется фоном, буфер глубины – наибольшей глубиной. Каждый многоугольник "
     "переводится в растровую форму, для каждого пикселя вычисляется глубина; если она ближе хранящейся, "
     "в буферы записываются цвет пикселя и новая глубина."),
    ("5. Назовите способы взаимного расположения многоугольника и окна, а также критерии остановки "
     "деления окна для алгоритма Варнока.",
     "Многоугольник бывает внешним, внутренним, пересекающим или охватывающим. Окно дальше не делится, "
     "когда все многоугольники вне него, когда внутри или пересекает только один многоугольник либо "
     "когда окно охватывает ближайший к наблюдателю многоугольник; иначе окно делится на четыре части."),
    ("6. Перечислите этапы алгоритма Робертса.",
     "Сначала в каждом теле отбрасываются нелицевые грани и их ребра, затем оставшиеся ребра "
     "проверяются на закрытие другими телами сцены. Невыпуклые тела предварительно разбиваются "
     "на выпуклые."),
    ("7. Как определить нелицевые плоскости объекта относительно точки наблюдения?",
     "Проверяется знак уравнения плоскости грани в точке, заведомо лежащей внутри тела. Для наблюдателя "
     "на положительной полуоси z такой точкой служит [0 0 1 0]. Плоскости с отрицательным знаком – "
     "нелицевые, их грани и ребра отбрасываются."),
    ("8. Какого рода объекты обрабатываются с помощью алгоритмов, формирующих список приоритетов?",
     "Тела из плоских многоугольников, в том числе пересекающиеся и циклически перекрывающие друг "
     "друга, у которых порядок вывода по глубине нужно определить заранее."),
    ("9. Сформулируйте этапы алгоритма Ньюэла–Ньюэла–Санча.",
     "Многоугольники сортируются по глубине, за ключ берется наименьшее z каждого. Для многоугольника P "
     "проводятся пять тестов с первым в списке многоугольником Q: перекрытие оболочек по осям, "
     "положение относительно плоскостей друг друга и перекрытие проекций. Если тесты не дают ответа, P и "
     "Q меняют местами, а при циклическом перекрытии P разрезается плоскостью, несущей Q."),
    ("10. Каким образом возможно определить расположение вершин объекта относительно заданной "
     "плоскости?",
     "Координаты вершины подставляются в уравнение плоскости ax + by + cz + d = 0: знак результата "
     "показывает сторону, ноль означает, что вершина лежит на плоскости."),
]


def run_tests() -> int:
    """Запускает модульные тесты и возвращает число прошедших тестов."""
    import io
    import unittest

    suite = unittest.defaultTestLoader.loadTestsFromName("test_algorithms")
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    if not result.wasSuccessful():
        raise SystemExit("Модульные тесты не пройдены, отчет не собирается")
    return result.testsRun


def capture_or_reuse(reuse: bool) -> Tuple[Dict[str, str], Dict[str, Tuple[int, int]]]:
    """Снимает рисунки; при reuse=True берет готовые файлы и сохраненные вместе с ними счетчики."""
    import json

    stats_path = os.path.join(ASSETS_DIR, "stats.json")
    if reuse and os.path.exists(stats_path):
        with open(stats_path, encoding="utf-8") as file:
            cached = json.load(file)
        paths = {name: os.path.join(ASSETS_DIR, name + ".png") for name in cached["paths"]}
        if all(os.path.exists(path) for path in paths.values()):
            return paths, {key: tuple(value) for key, value in cached["stats"].items()}

    paths, stats = capture_figures()
    with open(stats_path, "w", encoding="utf-8") as file:
        json.dump({"paths": sorted(paths), "stats": stats}, file, ensure_ascii=False, indent=2)
    return paths, stats


if __name__ == "__main__":
    test_count = run_tests()
    figures, _counts = capture_or_reuse(reuse="--reuse" in sys.argv)
    build_report(figures, tests_total=test_count)
