"""Скрипт генерации отчета по лабораторной работе №11 («Проективные преобразования»).

Использует глобальный академический навык lab-report-docx с соблюдением
всех правил оформления ЮЗГУ и ГОСТ. Скриншоты сохраняются в assets/lab_11/.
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
from lab_11.app import App


def add_github_hyperlink(builder: LabReportBuilder, url: str, label: str = "Ссылка на исходный код"):
    """Добавляет кликабельную гиперссылку Word на репозиторий."""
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
    """Добавляет абзац основного текста (Times New Roman 14 пт) с индексами _{...} и степенями ^{...}."""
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
    """Снимает реальные скриншоты оконной формы приложения для отчета."""
    os.makedirs("assets/lab_11", exist_ok=True)
    app = App()
    app.geometry("1080x700+40+40")
    app.update()
    time.sleep(0.3)
    app.update()
    wid = hex(app.winfo_id())

    # 1. Гексаэдр (центральная проекция)
    app.var_shape.set("hexahedron")
    app.var_projection.set("central")
    app._on_projection_changed()
    app.update()
    time.sleep(0.2)
    app.update()
    f1 = "assets/lab_11/fig1_hexahedron_central.png"
    subprocess.run(["import", "-window", wid, f1], check=True)

    # 2. Додекаэдр (центральная проекция)
    app.var_shape.set("dodecahedron")
    app.var_projection.set("central")
    app._on_projection_changed()
    app.update()
    time.sleep(0.2)
    app.update()
    f2 = "assets/lab_11/fig2_dodecahedron_central.png"
    subprocess.run(["import", "-window", wid, f2], check=True)

    # 3. Додекаэдр (ортогональная проекция)
    app.var_projection.set("ortho")
    app._on_projection_changed()
    app.update()
    time.sleep(0.2)
    app.update()
    f3 = "assets/lab_11/fig3_dodecahedron_ortho.png"
    subprocess.run(["import", "-window", wid, f3], check=True)

    app.destroy()
    return f1, f2, f3


def build_report():
    fig1, fig2, fig3 = capture_figures()

    builder = LabReportBuilder()

    # 1. Титульный лист
    builder.set_title(
        lab_num=11,
        subject="Компьютерная графика",
        topic="Проективные преобразования",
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
        "Изучение математических основ проективных и видовых преобразований в трехмерной компьютерной "
        "графике, а также разработка интерактивного программного средства для построения и визуализации "
        "каркасных моделей платоновых тел (гексаэдра и додекаэдра) в центральной и ортогональной проекциях."
    )

    # 3. Задание
    builder.add_tasks([
        "Реализовать математические модели правильных многогранников варианта 2 (по циклу для варианта 12): гексаэдра и додекаэдра.",
        "Реализовать матричные преобразования в однородных координатах (повороты, перенос, центральная и ортогональная проекции).",
        "Разработать графический интерфейс для переключения фигур, типов проекции, настройки фокусного расстояния d и удаления Z, а также вращения моделей мышью.",
        "Ответить на контрольные вопросы по тематике проективных преобразований.",
    ])

    # 4. Вариант 2 (12 по циклу)
    builder.add_variant(
        number=2,
        text="Поскольку в таблице 1 (стр. 11 методических указаний) приведены 10 вариантов, для варианта 12 по циклическому отсчету соответствует вариант 2: гексаэдр и додекаэдр.",
    )

    # 5. ХОД РАБОТЫ
    builder.add_work_progress_header()
    add_github_hyperlink(builder, "https://github.com/sherhn/grph/tree/main/lab_11")

    builder.add_paragraph(
        "Программа разработана на языке Python с использованием библиотеки Tkinter. Математическое ядро "
        "вынесено в модуль algorithms.py и выполняет преобразования вершин многогранников через матрицы 4x4 "
        "в однородных координатах [x, y, z, 1] * M с последующим делением на однородную координату W."
    )

    # Компактная таблица
    builder.add_table(
        headers=["Тип проекции", "Положение центра", "Перспективное искажение", "Применение"],
        rows=[
            ["Центральная", "На конечном расстоянии d", "Есть (деление на z/d)", "Реалистичное отображение сцены"],
            ["Ортогональная", "В бесконечности", "Нет (W = 1)", "Чертежи, инженерные схемы"],
        ],
        caption="Сравнение центральной и ортогональной проекций",
    )

    # Листинг кода
    builder.add_code_listing(
        code_or_path="lab_11/algorithms.py",
        caption="Модуль генерации платоновых тел и матриц проективных преобразований",
        intro_caption="Исходный код математического модуля (algorithms.py):",
    )

    # Рисунки
    builder.add_figure(
        image_path=fig1,
        caption="Интерфейс программы: каркасная модель гексаэдра в центральной проекции",
        max_width_cm=15.0,
    )

    builder.add_figure(
        image_path=fig2,
        caption="Каркасная модель додекаэдра в центральной проекции (d = 420, Z = 400)",
        max_width_cm=15.0,
    )

    builder.add_figure(
        image_path=fig3,
        caption="Каркасная модель додекаэдра в ортогональной проекции",
        max_width_cm=15.0,
    )

    # Контрольные вопросы (с формулами OMML и индексами)
    builder.add_section_header("Контрольные вопросы")

    # Вопрос 1
    builder.add_paragraph(
        "1. Что такое проекция?",
        is_bold=True, keep_with_next=True,
    )
    add_rich_paragraph(
        builder,
        "Проекция в компьютерной графике — это преобразование точек трехмерного пространства (размерности n) "
        "в точки двумерной проекционной плоскости (размерности n − 1). Проекция трехмерного объекта строится "
        "при помощи прямых проецирующих лучей (проекторов), выходящих из центра проекции, проходящих через "
        "каждую точку объекта и пересекающих плоскость проекции.",
    )

    # Вопрос 2
    builder.add_paragraph(
        "2. С помощью каких формул задаётся центральная проекция?",
        is_bold=True, keep_with_next=True,
    )
    add_rich_paragraph(
        builder,
        "При расположении проекционной плоскости на расстоянии d от начала левосторонней системы координат "
        "наблюдателя перпендикулярно оси z, координаты проекции (x_{p}, y_{p}) точки (x, y, z) определяются "
        "из подобия треугольников:",
        keep_with_next=True,
    )
    add_omml_equation(
        builder,
        '<m:sSub><m:e><m:r><m:t>x</m:t></m:r></m:e><m:sub><m:r><m:t>p</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t> = </m:t></m:r>'
        '<m:f><m:num><m:r><m:t>d · x</m:t></m:r></m:num><m:den><m:r><m:t>z</m:t></m:r></m:den></m:f>'
        '<m:r><m:t>,   </m:t></m:r>'
        '<m:sSub><m:e><m:r><m:t>y</m:t></m:r></m:e><m:sub><m:r><m:t>p</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t> = </m:t></m:r>'
        '<m:f><m:num><m:r><m:t>d · y</m:t></m:r></m:num><m:den><m:r><m:t>z</m:t></m:r></m:den></m:f>'
        '<m:r><m:t>,   z ≠ 0</m:t></m:r>',
    )
    add_rich_paragraph(
        builder,
        "В однородных координатах [X Y Z W] = [x y z 1] · M_{центр} центральная проекция задается матрицей 4×4 "
        "с последующим делением на однородную координату W = z / d:",
        keep_with_next=True,
    )
    add_omml_equation(
        builder,
        '<m:sSub><m:e><m:r><m:t>M</m:t></m:r></m:e><m:sub><m:r><m:t>центр</m:t></m:r></m:sub></m:sSub>'
        '<m:r><m:t> = </m:t></m:r>'
        '<m:d><m:dPr><m:begChr m:val="["/><m:endChr m:val="]"/></m:dPr><m:e>'
        '<m:m>'
        '<m:mr><m:e><m:r><m:t>1</m:t></m:r></m:e><m:e><m:r><m:t>0</m:t></m:r></m:e><m:e><m:r><m:t>0</m:t></m:r></m:e><m:e><m:r><m:t>0</m:t></m:r></m:e></m:mr>'
        '<m:mr><m:e><m:r><m:t>0</m:t></m:r></m:e><m:e><m:r><m:t>1</m:t></m:r></m:e><m:e><m:r><m:t>0</m:t></m:r></m:e><m:e><m:r><m:t>0</m:t></m:r></m:e></m:mr>'
        '<m:mr><m:e><m:r><m:t>0</m:t></m:r></m:e><m:e><m:r><m:t>0</m:t></m:r></m:e><m:e><m:r><m:t>1</m:t></m:r></m:e><m:e><m:f><m:num><m:r><m:t>1</m:t></m:r></m:num><m:den><m:r><m:t>d</m:t></m:r></m:den></m:f></m:e></m:mr>'
        '<m:mr><m:e><m:r><m:t>0</m:t></m:r></m:e><m:e><m:r><m:t>0</m:t></m:r></m:e><m:e><m:r><m:t>0</m:t></m:r></m:e><m:e><m:r><m:t>0</m:t></m:r></m:e></m:mr>'
        '</m:m>'
        '</m:e></m:d>',
    )

    # Вопрос 3
    builder.add_paragraph(
        "3. Какие ещё существуют проекции?",
        is_bold=True, keep_with_next=True,
    )
    add_rich_paragraph(
        builder,
        "Плоские геометрические проекции делятся на два основных класса: центральные (одноточечные и двуточечные) "
        "и параллельные (центр проекции удален в бесконечность). К параллельным проекциям относятся: "
        "1) ортографические проекции (проекционная плоскость совпадает или параллельна одной из координатных "
        "плоскостей); 2) аксонометрические проекции (триметрия, диметрия, изометрия — получаются комбинацией "
        "поворотов и параллельного проецирования); 3) косоугольные проекции (свободная и кабинетная, в которых "
        "проекторы не перпендикулярны плоскости проекции).",
    )

    # Вывод (до 5 предложений, аналогично цели работы)
    builder.add_conclusion(
        "В ходе выполнения лабораторной работы №11 были изучены математические основы проективных и видовых "
        "преобразований в однородных координатах и практически реализовано приложение для визуализации каркасных "
        "моделей платоновых тел варианта 2 (гексаэдра и додекаэдра). Разработанный программный модуль выполняет "
        "матричное проецирование вершин в центральной и ортогональной проекциях с интерактивным вращением модели "
        "и настройкой параметров d и Z. На практике подтверждено перспективное уменьшение удаленных граней при "
        "центральном проецировании и сохранение параллельности ребер при ортогональном."
    )

    output_path = "lab_11/11 лаба - графика.docx"
    builder.save(output_path)
    print(f"Отчет успешно сохранен в: {output_path}")


if __name__ == "__main__":
    build_report()
