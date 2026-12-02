"""Скрипт генерации отчета по лабораторной работе №10 (Вариант 12).

Использует глобальный академический навык lab-report-docx с соблюдением
всех правил оформления ЮЗГУ и ГОСТ.
"""

import os
import re
import sys
import time
import subprocess
from typing import Tuple

project_root = os.path.abspath(".")
if project_root not in sys.path:
    sys.path.insert(0, project_root)

skill_path = os.path.expanduser("~/.gemini/config/skills/lab-report-docx")
if skill_path not in sys.path:
    sys.path.insert(0, skill_path)

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT

from report_builder import LabReportBuilder
from lab_10.app import App
from lab_10.algorithms import Point2D


def add_github_hyperlink(builder: LabReportBuilder, url: str, label: str = "Ссылка на исходный код"):
    """Добавляет кликабельную гиперссылку Word, оформленную как в отчете ЛР №4."""
    p = builder.doc.add_paragraph()
    p.style = "Normal"
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.first_line_indent = Pt(36)

    part = p.part
    r_id = part.relate_to(url, RT.HYPERLINK, is_external=True)

    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)

    new_run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")

    rStyle = OxmlElement("w:rStyle")
    rStyle.set(qn("w:val"), "Hyperlink")
    rPr.append(rStyle)

    rFonts = OxmlElement("w:rFonts")
    rFonts.set(qn("w:ascii"), "Times New Roman")
    rFonts.set(qn("w:hAnsi"), "Times New Roman")
    rPr.append(rFonts)

    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "28")
    rPr.append(sz)

    szCs = OxmlElement("w:szCs")
    szCs.set(qn("w:val"), "28")
    rPr.append(szCs)

    new_run.append(rPr)
    t = OxmlElement("w:t")
    t.text = label
    new_run.append(t)

    hyperlink.append(new_run)
    p._p.append(hyperlink)


_TOKEN_RE = re.compile(r"(_\{[^}]+\}|\^\{[^}]+\})")


def add_rich_paragraph(
    builder: LabReportBuilder,
    text: str,
    keep_with_next: bool = False,
    first_line_indent: Pt = Pt(36),
):
    """Добавляет абзац основного текста (Times New Roman 14 пт) с поддержкой индексов _{...} и степеней ^{...}."""
    p = builder.doc.add_paragraph()
    p.style = "Normal"
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = first_line_indent
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.keep_with_next = keep_with_next

    for part in _TOKEN_RE.split(text):
        if not part:
            continue
        if part.startswith("_{") and part.endswith("}"):
            r = p.add_run(part[2:-1])
            r.font.subscript = True
        elif part.startswith("^{") and part.endswith("}"):
            r = p.add_run(part[2:-1])
            r.font.superscript = True
        else:
            r = p.add_run(part)
        r.font.name = "Times New Roman"
        r.font.size = Pt(14)
    return p


def add_omml_equation(builder: LabReportBuilder, inner_omml: str, keep_with_next: bool = False):
    """Вставляет выключенную (центрированную) формулу Word OMML."""
    p = builder.doc.add_paragraph()
    p.style = "Normal"
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = keep_with_next

    omml_xml = (
        '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<m:oMath>{inner_omml}</m:oMath>'
        '</m:oMathPara>'
    )
    p._p.append(parse_xml(omml_xml))
    return p


def capture_figures() -> Tuple[str, str, str]:
    """Снимает реальные скриншоты оконной формы приложения для каждого режима варианта 12."""
    os.makedirs("assets/lab_10", exist_ok=True)
    app = App()
    app.geometry("1200x780+40+40")
    app.update()
    time.sleep(0.3)
    app.update()
    wid = hex(app.winfo_id())

    # 1. Квадратичная кривая Безье (этап 1 — построение де Кастельжо)
    app.control_points = [Point2D(-160, -90), Point2D(0, 140), Point2D(170, -100)]
    app._sync_points_tree()
    app.var_algorithm.set("bezier_quad")
    app.var_subdivisions.set(1)
    app._on_algorithm_changed()
    app.update()
    time.sleep(0.2)
    app.update()
    f1 = "assets/lab_10/fig1_bezier_quad.png"
    subprocess.run(["import", "-window", wid, f1], check=True)

    # 2. Кубическая кривая Безье (этап 2 — уточненный полигон и дуга)
    app.control_points = [
        Point2D(-180.0, -90.0),
        Point2D(-110.0, 140.0),
        Point2D(90.0, 130.0),
        Point2D(190.0, -100.0),
    ]
    app._sync_points_tree()
    app.var_algorithm.set("bezier_cubic")
    app.var_subdivisions.set(2)
    app._on_algorithm_changed()
    app.update()
    time.sleep(0.2)
    app.update()
    f2 = "assets/lab_10/fig2_bezier_cubic.png"
    subprocess.run(["import", "-window", wid, f2], check=True)

    # 3. Поверхность Безье (сетка 4x4, 3 разбиения)
    app.var_algorithm.set("bezier_surface")
    app.var_subdivisions.set(3)
    app._on_algorithm_changed()
    app.update()
    time.sleep(0.2)
    app.update()
    f3 = "assets/lab_10/fig3_bezier_surface.png"
    subprocess.run(["import", "-window", wid, f3], check=True)

    app.destroy()
    return f1, f2, f3


def build_report():
    fig1, fig2, fig3 = capture_figures()

    builder = LabReportBuilder()

    # 1. Титульный лист
    builder.set_title(
        lab_num=10,
        subject="Компьютерная графика",
        topic="Алгоритмы построения кривых и поверхностей",
        student_role="Выполнили",
        student_group="студенты группы ПО-41б",
        students="Бредихин В.В., Вережников Д.В.",
        teacher_role="старший преподаватель",
        teacher_name="Ефремов В.В.",
        city="Курск",
        year=2026,
    )

    # 2. Цель работы
    builder.add_goal(
        "Изучение математических и геометрических методов генерации плоских кривых и трехмерных "
        "поверхностей, практическая реализация алгоритмов построения квадратичной и кубической кривых "
        "Безье (метод де Кастельжо) и поверхности Безье по произвольному массиву контрольных вершин "
        "согласно индивидуальному варианту задания."
    )

    # 3. Задание
    builder.add_tasks([
        "Реализовать построение квадратичной кривой Безье с возможностью задания произвольного количества вершин, поэтапным выполнением с расчетом промежуточных вершин и выбором параметра разбиения.",
        "Реализовать построение кубической кривой Безье с возможностью задания произвольного количества вершин, поэтапным выполнением с расчетом промежуточных вершин и выбором параметра разбиения.",
        "Реализовать построение поверхности Безье с возможностью задания произвольного размера массива исходных вершин и выбором параметра разбиения.",
        "Реализовать отображение точек исходного контрольного полигона, вершин уточненного контрольного полигона и выбор количества разбиений.",
        "Ответить на контрольные вопросы по теме лабораторной работы.",
    ])

    # 4. Вариант 12
    builder.add_variant(
        number=12,
        text="Согласно таблице индивидуальных вариантов (стр. 19 методических указаний), для варианта 12 выполняются пункты 1, 2, 4 и обязательный пункт 6:",
        table_headers=["Пункт задания", "Содержание", "Статус"],
        table_rows=[
            ["Пункт 1", "Квадратичная кривая Безье (произвольное число вершин, этапы, параметр t)", "Выполнен"],
            ["Пункт 2", "Кубическая кривая Безье (произвольное число вершин, этапы, параметр t)", "Выполнен"],
            ["Пункт 4", "Поверхность Безье (произвольный массив вершин, параметр разбиения)", "Выполнен"],
            ["Пункт 6", "Отображение исходного и уточненного полигонов, выбор числа разбиений", "Выполнен"],
        ],
    )

    # 5. ХОД РАБОТЫ
    builder.add_work_progress_header()
    add_github_hyperlink(builder, "https://github.com/sherhn/grph/tree/main/lab_10")

    builder.add_paragraph(
        "В ходе выполнения лабораторной работы было разработано минималистичное интерактивное приложение на "
        "языке Python с использованием библиотеки Tkinter. Математическое ядро программы вынесено в отдельный "
        "модуль algorithms.py и реализует геометрический алгоритм де Кастельжо для квадратичной и кубической "
        "кривых Безье (с объединением последовательных сегментов в составной сплайн при произвольном числе "
        "вершин), а также расчет трехмерной поверхности Безье через базисные полиномы Бернштейна."
    )

    builder.add_table(
        headers=["Метод", "Исходные данные", "Принцип построения", "Параметры управления"],
        rows=[
            [
                "Квадратичная кривая Безье",
                "Произвольный список 2D вершин (минимум 3)",
                "Рекурсивное разбиение де Кастельжо тройками точек с расчетом P1^(1), P2^(1), P1^(2)",
                "Число разбиений k (0..6), параметр деления t (0.05..0.95)",
            ],
            [
                "Кубическая кривая Безье",
                "Произвольный список 2D вершин (минимум 4)",
                "Рекурсивное разбиение де Кастельжо четверками точек с расчетом P^(1), P^(2), P^(3)",
                "Число разбиений k (0..6), параметр деления t (0.05..0.95)",
            ],
            [
                "Поверхность Безье",
                "Двумерная сетка 3D точек размера R x C",
                "Тензорное произведение полиномов Бернштейна по параметрам u, v из [0, 1]",
                "Размер сетки R x C, число разбиений k (плотность до 33 x 33)",
            ],
        ],
        caption="Характеристика реализованных алгоритмов построения кривых и поверхностей",
    )

    # Листинг кода
    builder.add_code_listing(
        code_or_path="lab_10/algorithms.py",
        caption="Модуль алгоритмов построения кривых и поверхностей Безье",
        intro_caption="Исходный код математического модуля (algorithms.py):",
    )

    # Рисунки
    builder.add_figure(
        image_path=fig1,
        caption="Интерфейс программы и поэтапное построение квадратичной кривой Безье (этап 1, расчет промежуточных вершин P1^(1), P2^(1), P1^(2))",
        max_width_cm=15.5,
    )

    builder.add_figure(
        image_path=fig2,
        caption="Построение кубической кривой Безье (этап 2, отображение исходного и уточненного контрольных полигонов)",
        max_width_cm=15.5,
    )

    builder.add_figure(
        image_path=fig3,
        caption="Построение поверхности Безье по массиву контрольных точек 4x4 (3 разбиения, сетка поверхности 9x9)",
        max_width_cm=15.5,
    )

    # Контрольные вопросы (с формулами OMML и оформлением степеней/индексов)
    builder.add_section_header("Контрольные вопросы")

    # Вопрос 1
    builder.add_paragraph(
        "1. Выполните геометрическое построение квадратичной кривой Безье.",
        is_bold=True, keep_with_next=True,
    )
    add_rich_paragraph(
        builder,
        "Для заданной ломаной из трех контрольных точек P_{0}, P_{1}, P_{2} выбирается параметр разбиения "
        "t ∈ (0, 1). На отрезках P_{0}P_{1} и P_{1}P_{2} в отношении t находятся промежуточные точки "
        "P_{1}^{(1)} и P_{2}^{(1)}, а на соединяющем их отрезке P_{1}^{(1)}P_{2}^{(1)} в том же отношении t "
        "определяется точка P_{1}^{(2)}, лежащая непосредственно на кривой:",
        keep_with_next=True,
    )
    add_omml_equation(
        builder,
        '<m:sSubSup><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>1</m:t></m:r></m:sub><m:sup><m:r><m:t>(1)</m:t></m:r></m:sup></m:sSubSup>'
        '<m:r><m:t> = (1 − t)</m:t></m:r><m:sSub><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>0</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t> + t</m:t></m:r><m:sSub><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>1</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t>,   </m:t></m:r>'
        '<m:sSubSup><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>2</m:t></m:r></m:sub><m:sup><m:r><m:t>(1)</m:t></m:r></m:sup></m:sSubSup>'
        '<m:r><m:t> = (1 − t)</m:t></m:r><m:sSub><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>1</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t> + t</m:t></m:r><m:sSub><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>2</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t>,   </m:t></m:r>'
        '<m:sSubSup><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>1</m:t></m:r></m:sub><m:sup><m:r><m:t>(2)</m:t></m:r></m:sup></m:sSubSup>'
        '<m:r><m:t> = (1 − t)</m:t></m:r>'
        '<m:sSubSup><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>1</m:t></m:r></m:sub><m:sup><m:r><m:t>(1)</m:t></m:r></m:sup></m:sSubSup>'
        '<m:r><m:t> + t</m:t></m:r>'
        '<m:sSubSup><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>2</m:t></m:r></m:sub><m:sup><m:r><m:t>(1)</m:t></m:r></m:sup></m:sSubSup>',
    )
    add_rich_paragraph(
        builder,
        "Исходный полигон разбивается на два новых подмножества {P_{0}, P_{1}^{(1)}, P_{1}^{(2)}} и "
        "{P_{1}^{(2)}, P_{2}^{(1)}, P_{2}}, к которым процедура рекурсивно применяется повторно до получения "
        "гладкой аппроксимации дуги.",
    )

    # Вопрос 2
    builder.add_paragraph(
        "2. Запишите аналитическое выражение и сформулируйте свойства кривой Безье второй степени.",
        is_bold=True, keep_with_next=True,
    )
    add_rich_paragraph(
        builder,
        "Аналитическое уравнение квадратичной кривой Безье имеет вид:",
        keep_with_next=True,
    )
    add_omml_equation(
        builder,
        '<m:r><m:t>P(t) = </m:t></m:r>'
        '<m:sSup><m:e><m:r><m:t>(1 − t)</m:t></m:r></m:e><m:sup><m:r><m:t>2</m:t></m:r></m:sup></m:sSup>'
        '<m:sSub><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>0</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t> + 2t(1 − t)</m:t></m:r>'
        '<m:sSub><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>1</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t> + </m:t></m:r>'
        '<m:sSup><m:e><m:r><m:t>t</m:t></m:r></m:e><m:sup><m:r><m:t>2</m:t></m:r></m:sup></m:sSup>'
        '<m:sSub><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>2</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t>,   t ∈ [0, 1]</m:t></m:r>',
    )
    add_rich_paragraph(
        builder,
        "Основные свойства: 1) кривая проходит через крайние точки P_{0} и P_{2}; "
        "2) касательными в концах служат отрезки P_{0}P_{1} и P_{1}P_{2}; "
        "3) кривая целиком лежит внутри выпуклой оболочки (треугольника P_{0}P_{1}P_{2}); "
        "4) промежуточная точка P_{1} принадлежит кривой только в случае вырождения в прямую; "
        "5) кривая инвариантна относительно аффинных преобразований контрольных вершин.",
    )

    # Вопрос 3
    builder.add_paragraph(
        "3. Выполните геометрическое построение кубической кривой Безье.",
        is_bold=True, keep_with_next=True,
    )
    add_rich_paragraph(
        builder,
        "По четырем исходным точкам P_{0}, P_{1}, P_{2}, P_{3} с параметром t ∈ (0, 1) строятся три вершины "
        "первого уровня P_{1}^{(1)}, P_{2}^{(1)}, P_{3}^{(1)} на ребрах P_{0}P_{1}, P_{1}P_{2} и P_{2}P_{3} "
        "соответственно. Далее на отрезках P_{1}^{(1)}P_{2}^{(1)} и P_{2}^{(1)}P_{3}^{(1)} вычисляются две точки "
        "второго уровня P_{1}^{(2)} и P_{2}^{(2)}. Наконец, на отрезке P_{1}^{(2)}P_{2}^{(2)} находится точка "
        "третьего уровня P_{1}^{(3)}, принадлежащая кубической кривой. Полигон разделяется на две четверки "
        "{P_{0}, P_{1}^{(1)}, P_{1}^{(2)}, P_{1}^{(3)}} и {P_{1}^{(3)}, P_{2}^{(2)}, P_{3}^{(1)}, P_{3}} для "
        "дальнейшего рекурсивного уточнения.",
    )

    # Вопрос 4
    builder.add_paragraph(
        "4. Запишите аналитическое выражение и сформулируйте свойства кривой Безье n-степени.",
        is_bold=True, keep_with_next=True,
    )
    add_rich_paragraph(
        builder,
        "Кривая Безье n-й степени определяется через базисные полиномы Бернштейна b_{i,n}(t):",
        keep_with_next=True,
    )
    add_omml_equation(
        builder,
        '<m:r><m:t>B(t) = </m:t></m:r>'
        '<m:nary><m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="undOvr"/></m:naryPr>'
        '<m:sub><m:r><m:t>i=0</m:t></m:r></m:sub><m:sup><m:r><m:t>n</m:t></m:r></m:sup>'
        '<m:e><m:sSub><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>i</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t> </m:t></m:r>'
        '<m:sSub><m:e><m:r><m:t>b</m:t></m:r></m:e><m:sub><m:r><m:t>i,n</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t>(t)</m:t></m:r></m:e></m:nary>'
        '<m:r><m:t>,   </m:t></m:r>'
        '<m:sSub><m:e><m:r><m:t>b</m:t></m:r></m:e><m:sub><m:r><m:t>i,n</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t>(t) = </m:t></m:r>'
        '<m:f><m:num><m:r><m:t>n!</m:t></m:r></m:num><m:den><m:r><m:t>i!(n − i)!</m:t></m:r></m:den></m:f>'
        '<m:r><m:t> </m:t></m:r>'
        '<m:sSup><m:e><m:r><m:t>t</m:t></m:r></m:e><m:sup><m:r><m:t>i</m:t></m:r></m:sup></m:sSup>'
        '<m:sSup><m:e><m:r><m:t>(1 − t)</m:t></m:r></m:e><m:sup><m:r><m:t>n−i</m:t></m:r></m:sup></m:sSup>'
        '<m:r><m:t>,   t ∈ [0, 1]</m:t></m:r>',
    )
    add_rich_paragraph(
        builder,
        "Кривая проходит через первую и последнюю контрольные точки P_{0} и P_{n}, касается отрезков "
        "P_{0}P_{1} и P_{n−1}P_{n}, целиком находится внутри выпуклой оболочки своих контрольных точек "
        "и сохраняется при аффинных преобразованиях контрольного полигона.",
    )

    # Вопрос 5
    builder.add_paragraph(
        "5. Запишите выражение для точек на поверхности Безье.",
        is_bold=True, keep_with_next=True,
    )
    add_rich_paragraph(
        builder,
        "Поверхность Безье по массиву контрольных точек {P_{i,j}} размерностью (n + 1) × (m + 1) задается "
        "двупараметрическим уравнением:",
        keep_with_next=True,
    )
    add_omml_equation(
        builder,
        '<m:r><m:t>p(u, v) = </m:t></m:r>'
        '<m:nary><m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="undOvr"/></m:naryPr>'
        '<m:sub><m:r><m:t>i=0</m:t></m:r></m:sub><m:sup><m:r><m:t>n</m:t></m:r></m:sup>'
        '<m:e>'
        '<m:nary><m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="undOvr"/></m:naryPr>'
        '<m:sub><m:r><m:t>j=0</m:t></m:r></m:sub><m:sup><m:r><m:t>m</m:t></m:r></m:sup>'
        '<m:e>'
        '<m:sSub><m:e><m:r><m:t>P</m:t></m:r></m:e><m:sub><m:r><m:t>i,j</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t> </m:t></m:r>'
        '<m:sSub><m:e><m:r><m:t>b</m:t></m:r></m:e><m:sub><m:r><m:t>i,n</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t>(u) </m:t></m:r>'
        '<m:sSub><m:e><m:r><m:t>b</m:t></m:r></m:e><m:sub><m:r><m:t>j,m</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t>(v)</m:t></m:r>'
        '</m:e></m:nary>'
        '</m:e></m:nary>'
        '<m:r><m:t>,   u, v ∈ [0, 1]</m:t></m:r>',
    )
    add_rich_paragraph(
        builder,
        "где b_{i,n}(u) и b_{j,m}(v) — полиномы Бернштейна. Угловые точки P_{0,0}, P_{0,m}, P_{n,0}, P_{n,m} "
        "принадлежат поверхности, а её граничные ребра представляют собой кривые Безье.",
    )

    # Вывод (до 5 предложений, аналогично цели работы)
    builder.add_conclusion(
        "В ходе выполнения лабораторной работы №10 были изучены математические и геометрические алгоритмы "
        "построения кривых и поверхностей, а также полностью реализовано задание индивидуального варианта 12. "
        "Создано минималистичное интерактивное приложение с математическим модулем, обеспечивающее поэтапное "
        "построение квадратичной и кубической кривых Безье методом де Кастельжо для произвольного числа вершин "
        "и генерацию трехмерной поверхности Безье по массиву контрольных точек произвольной размерности. "
        "Обеспечена наглядная визуализация исходного и уточненного контрольных полигонов, промежуточных вершин "
        "и результирующей геометрии в зависимости от выбранного числа разбиений."
    )

    output_path = "lab_10/10 лаба - графика.docx"
    builder.save(output_path)
    print(f"Отчет успешно сохранен в: {output_path}")


if __name__ == "__main__":
    build_report()
