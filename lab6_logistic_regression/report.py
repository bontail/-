import json
import subprocess
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Literal, TypedDict, Union

import numpy
import pandas
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm as millimeter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


class BestResult(TypedDict):
    run_id: str
    tn: int
    tp: int
    fn: int
    fp: int


ChartCurve = tuple[str, Iterable[float], Iterable[float], list[float]]
TextAlignment = Literal["left", "center", "right"]

project_directory = Path(__file__).resolve().parent
results_directory = project_directory / "results"
report_path = project_directory / "Мини_отчет_ЛР6_Торбин_Илья.pdf"
if not (results_directory / "results.json").exists():
    subprocess.run([sys.executable, str(project_directory / "lab6.py")], check=True)

passengers = pandas.read_csv(project_directory / "titanic.csv")
feature_statistics = pandas.read_csv(results_directory / "statistics.csv", index_col=0)
experiment_results = pandas.read_csv(results_directory / "hyperparameter_results.csv")
loss_history = pandas.read_csv(results_directory / "loss_history.csv")
threshold_results = pandas.read_csv(results_directory / "thresholds.csv").set_index("threshold")
best_predictions = pandas.read_csv(results_directory / "best_predictions.csv").set_index("PassengerId")
with open(results_directory / "results.json") as summary_file:
    best_experiment: BestResult = json.load(summary_file)["best"]

for font_directory, regular, bold, italic in [
    ("/System/Library/Fonts/Supplemental", "Times New Roman.ttf", "Times New Roman Bold.ttf", "Times New Roman Italic.ttf"),
    ("C:/Windows/Fonts", "times.ttf", "timesbd.ttf", "timesi.ttf"),
    ("/usr/share/fonts/truetype/liberation2", "LiberationSerif-Regular.ttf", "LiberationSerif-Bold.ttf", "LiberationSerif-Italic.ttf"),
    ("/usr/share/fonts/truetype/dejavu", "DejaVuSerif.ttf", "DejaVuSerif-Bold.ttf", "DejaVuSerif-Italic.ttf"),
]:
    fonts = Path(font_directory)
    if (fonts / regular).exists() and (fonts / bold).exists():
        pdfmetrics.registerFont(TTFont("Body", str(fonts / regular)))
        pdfmetrics.registerFont(TTFont("Bold", str(fonts / bold)))
        pdfmetrics.registerFont(TTFont("Italic", str(fonts / (italic if (fonts / italic).exists() else regular))))
        break
else:
    raise RuntimeError("Установите Times New Roman, Liberation Serif или DejaVu Serif.")
pdfmetrics.registerFontFamily("Body", normal="Body", bold="Bold", italic="Italic")
page_width, page_height = A4
left_margin = 18 * millimeter
content_width = page_width - 2 * left_margin
report_canvas = Canvas(str(report_path), pagesize=A4, pageCompression=1)
report_canvas.setTitle("Лабораторная работа № 6. Логистическая регрессия")
report_canvas.setAuthor("Торбин Илья Александрович")
paragraph_style = ParagraphStyle("main", fontName="Body", fontSize=12, leading=14, alignment=TA_JUSTIFY)
current_top: float = 0


def format_number(value: float, decimal_places: int = 4) -> str:
    return f"{value:.{decimal_places}f}".replace(".", ",")


def draw_label(
    horizontal_position: float,
    distance_from_top: float,
    text: object,
    font_size: float = 10,
    alignment: TextAlignment = "center",
    use_bold: bool = False,
) -> None:
    horizontal_position = left_margin + horizontal_position
    vertical_position = page_height - distance_from_top
    report_canvas.setFont("Bold" if use_bold else "Body", font_size)
    if alignment == "left":
        report_canvas.drawString(horizontal_position, vertical_position, str(text))
    elif alignment == "right":
        report_canvas.drawRightString(horizontal_position, vertical_position, str(text))
    else:
        report_canvas.drawCentredString(horizontal_position, vertical_position, str(text))


def draw_line(
    start_x: float,
    start_y: float,
    end_x: float,
    end_y: float,
    line_width: float = 0.45,
    stroke_gray: float = 0,
) -> None:
    report_canvas.setStrokeGray(stroke_gray)
    report_canvas.setLineWidth(line_width)
    report_canvas.line(
        left_margin + start_x, page_height - start_y, left_margin + end_x, page_height - end_y
    )
    report_canvas.setStrokeGray(0)


def draw_rectangle(
    rectangle_left: float,
    rectangle_top: float,
    rectangle_width: float,
    rectangle_height: float,
    fill_gray: float,
    draw_border: int = 0,
) -> None:
    report_canvas.setFillGray(fill_gray)
    report_canvas.setLineWidth(0.35)
    report_canvas.rect(
        left_margin + rectangle_left,
        page_height - rectangle_top - rectangle_height,
        rectangle_width,
        rectangle_height,
        stroke=draw_border,
        fill=1,
    )
    report_canvas.setFillGray(0)


def start_page(page_number: int, page_title: str) -> None:
    global current_top
    current_top = 18 * millimeter
    report_canvas.bookmarkPage(str(page_number))
    report_canvas.addOutlineEntry(page_title, str(page_number))
    draw_label(content_width / 2, page_height - 9 * millimeter, page_number, 12)


def format_math(text: str) -> str:
    return text.replace("<sub>", "<sub rise='2.5' size='8.5'>").replace("~", "&nbsp;" * 4)


def write_paragraph(text: str, bottom_spacing: float = 5) -> None:
    global current_top
    paragraph_block = Paragraph(format_math(text), paragraph_style)
    _, paragraph_height = paragraph_block.wrap(content_width, page_height)
    paragraph_block.drawOn(report_canvas, left_margin, page_height - current_top - paragraph_height)
    current_top += paragraph_height + bottom_spacing


def write_heading(text: str) -> None:
    global current_top
    draw_label(0, current_top + 14, text, 12, "left", True)
    current_top += 20


def write_centered_text(text: str, font_size: float = 11, bottom_spacing: float = 8) -> None:
    global current_top
    draw_label(content_width / 2, current_top + font_size, text, font_size)
    current_top += font_size + bottom_spacing


FormulaPart = Union[str, tuple[str, str], tuple[str, str, str]]


def write_formula(*parts: FormulaPart, height: float = 36) -> None:
    global current_top
    labels: list[tuple[Paragraph, float, float]] = []
    fraction_lines: list[tuple[float, float]] = []
    width = 0.0

    def add_label(text: str, size: float, baseline: float) -> float:
        style = ParagraphStyle("formula", fontName="Body", fontSize=size, leading=size)
        label = Paragraph(format_math(text), style)
        label.wrap(2 * content_width, size)
        label_width = label.getActualLineWidths0()[0]
        labels.append((label, label_width, baseline))
        return label_width

    for part in parts:
        start = len(labels)
        if isinstance(part, str):
            part_width = add_label(part, 12, 3)
        elif len(part) == 2:
            numerator = add_label(part[0], 11.5, -4)
            denominator = add_label(part[1], 11.5, 11)
            part_width = max(numerator, denominator) + 6
            fraction_lines.append((width, width + part_width))
        else:
            symbol = add_label(part[0], 18, 5)
            lower = add_label(part[1], 8, 17)
            upper = add_label(part[2], 8, -12)
            part_width = max(symbol, lower, upper)
        for index in range(start, len(labels)):
            label, label_width, baseline = labels[index]
            labels[index] = (label, width + (part_width - label_width) / 2, baseline)
        width += part_width + 3

    left = (content_width - width + 3) / 2
    middle = current_top + height / 2 - 2
    for label, offset, baseline in labels:
        label.drawOn(report_canvas, left_margin + left + offset, page_height - middle - baseline)
    for start_x, end_x in fraction_lines:
        draw_line(left + start_x, middle, left + end_x, middle, 0.6)
    current_top += height


def draw_table(
    table_rows: Sequence[Sequence[object]],
    column_widths: Sequence[float],
    row_height: float = 17,
    font_size: float = 10,
    highlighted_row: int = -1,
) -> None:
    global current_top
    column_widths = [width_share * content_width / sum(column_widths) for width_share in column_widths]
    for row_index, table_row in enumerate(table_rows):
        if row_index == 0:
            draw_rectangle(0, current_top, content_width, row_height, 0.91)
        elif row_index == highlighted_row:
            draw_rectangle(0, current_top, content_width, row_height, 0.95)

        draw_line(0, current_top, content_width, current_top)
        cell_left = 0
        text_top = current_top + row_height / 2 + font_size * 0.33
        use_bold = row_index == 0 or row_index == highlighted_row
        for column_index, cell_value in enumerate(table_row):
            draw_line(cell_left, current_top, cell_left, current_top + row_height)
            if column_index == 0:
                draw_label(cell_left + 5, text_top, cell_value, font_size, "left", use_bold)
            else:
                draw_label(
                    cell_left + column_widths[column_index] / 2,
                    text_top,
                    cell_value,
                    font_size,
                    "center",
                    use_bold,
                )
            cell_left += column_widths[column_index]
        draw_line(content_width, current_top, content_width, current_top + row_height)
        current_top += row_height
    draw_line(0, current_top, content_width, current_top)
    current_top += 7


def draw_feature_histograms() -> None:
    global current_top
    chart_width = content_width / 3 - 40
    chart_height = 58
    for chart_index, feature_name in enumerate(feature_titles):
        chart_left = (chart_index % 3) * content_width / 3 + 30
        chart_bottom = current_top + (chart_index // 3) * 99 + 78
        feature_values = passengers[feature_name].dropna()

        if feature_name == "Age":
            bin_boundaries = numpy.arange(0, 81, 5)
        elif feature_name == "Fare":
            bin_boundaries = numpy.arange(0, 526, 25)
        else:
            bin_boundaries = numpy.arange(feature_values.min(), feature_values.max() + 2)

        passenger_counts, bin_edges = numpy.histogram(feature_values, bin_boundaries)
        axis_maximum = int(numpy.ceil(max(passenger_counts) / 20) * 20)
        bin_width = chart_width / len(passenger_counts)
        draw_label(
            chart_left + chart_width / 2,
            chart_bottom - 65,
            feature_titles[feature_name],
            9.5,
            use_bold=True,
        )
        for tick_value in [0, axis_maximum // 2, axis_maximum]:
            tick_top = chart_bottom - tick_value * chart_height / axis_maximum
            draw_label(chart_left - 4, tick_top + 3, tick_value, 8.5, "right")
            draw_line(chart_left, tick_top, chart_left + chart_width, tick_top, 0.32, 0.72)

        for bin_index, passenger_count in enumerate(passenger_counts):
            bar_padding = 0.25 if feature_name in ["Age", "Fare"] else bin_width * 0.13
            bar_height = passenger_count * chart_height / axis_maximum
            if passenger_count > 0:
                draw_rectangle(
                    chart_left + bin_index * bin_width + bar_padding,
                    chart_bottom - bar_height,
                    bin_width - 2 * bar_padding,
                    bar_height,
                    0.73,
                    1,
                )
        draw_line(chart_left, chart_bottom, chart_left + chart_width, chart_bottom)
        draw_line(chart_left, chart_bottom, chart_left, chart_bottom - chart_height)
        if feature_name in ["Age", "Fare"]:
            for tick_value in bin_edges[::4]:
                draw_label(
                    chart_left + chart_width * tick_value / bin_edges[-1],
                    chart_bottom + 11,
                    tick_value,
                    8.5,
                )
        else:
            for bin_index, tick_value in enumerate(bin_edges[:-1]):
                draw_label(
                    chart_left + (bin_index + 0.5) * bin_width, chart_bottom + 11, int(tick_value), 8.5
                )
    current_top += 196


def draw_line_chart(
    chart_left: float,
    chart_top: float,
    chart_width: float,
    chart_height: float,
    chart_title: str,
    curves: Sequence[ChartCurve],
    horizontal_ticks: Sequence[float],
    vertical_ticks: Sequence[float],
    horizontal_axis_label: str,
    legend_outside: bool = False,
) -> None:
    plot_left = chart_left + 30
    plot_right = chart_left + chart_width - 11
    plot_top = chart_top + 21
    plot_bottom = chart_top + chart_height - 31
    horizontal_scale = (plot_right - plot_left) / (horizontal_ticks[-1] - horizontal_ticks[0])
    vertical_scale = (plot_bottom - plot_top) / (vertical_ticks[-1] - vertical_ticks[0])

    draw_label((plot_left + plot_right) / 2, chart_top + 10, chart_title, 10.5, use_bold=True)
    for tick_value in vertical_ticks:
        tick_top = plot_bottom - (tick_value - vertical_ticks[0]) * vertical_scale
        draw_line(plot_left, tick_top, plot_right, tick_top, 0.35, 0.76)
        draw_label(plot_left - 4, tick_top + 3, format_number(tick_value, 2), 8.5, "right")
    for tick_value in horizontal_ticks:
        tick_left = plot_left + (tick_value - horizontal_ticks[0]) * horizontal_scale
        draw_label(tick_left, plot_bottom + 11, str(tick_value).replace(".", ","), 8.5)
        draw_line(tick_left, plot_bottom, tick_left, plot_bottom + 2)
    draw_line(plot_left, plot_top, plot_left, plot_bottom)
    draw_line(plot_left, plot_bottom, plot_right, plot_bottom)
    draw_label((plot_left + plot_right) / 2, plot_bottom + 25, horizontal_axis_label, 9.5)

    for curve_index, (curve_label, horizontal_values, vertical_values, dash_pattern) in enumerate(curves):
        report_canvas.setLineWidth(1.15)
        report_canvas.setDash(dash_pattern)
        curve_path = report_canvas.beginPath()
        for point_index, (horizontal_value, vertical_value) in enumerate(
            zip(horizontal_values, vertical_values)
        ):
            point_x = (
                left_margin + plot_left + (horizontal_value - horizontal_ticks[0]) * horizontal_scale
            )
            point_y = page_height - plot_bottom + (vertical_value - vertical_ticks[0]) * vertical_scale
            if point_index == 0:
                curve_path.moveTo(point_x, point_y)
            else:
                curve_path.lineTo(point_x, point_y)
        report_canvas.drawPath(curve_path)

        if legend_outside:
            legend_left, legend_top = plot_right + 22, plot_top + 9 + curve_index * 13
        elif len(curves) == 4:
            legend_left, legend_top = (
                plot_right - 106 + (curve_index % 2) * 56,
                plot_top + 6 + (curve_index // 2) * 11,
            )
        else:
            legend_left, legend_top = plot_right - 64, plot_top + 6 + curve_index * 11
        draw_line(legend_left, legend_top, legend_left + 18, legend_top, 1.15)
        draw_label(legend_left + 23, legend_top + 3, curve_label, 9.5, "left")
        report_canvas.setDash([])


def get_loss_curve(experiment_id: str, curve_label: str, dash_pattern: list[float]) -> ChartCurve:
    experiment_history = loss_history[loss_history.run_id == experiment_id]
    return curve_label, experiment_history.iteration, experiment_history.loss, dash_pattern


feature_titles = {
    "Survived": "Выживание",
    "Pclass": "Класс билета",
    "Age": "Возраст, лет",
    "SibSp": "Братья, сёстры, супруги",
    "Parch": "Родители и дети",
    "Fare": "Цена билета",
}
start_page(1, "Данные и подготовка признаков")
draw_label(content_width / 2, current_top + 12, "Лабораторная работа № 6", 12, use_bold=True)
draw_label(content_width / 2, current_top + 28, "Логистическая регрессия", 12)
draw_label(content_width, current_top + 52, "Торбин Илья Александрович", 12, "right")
current_top += 63
write_heading("1. Цель работы и исходные данные")
write_paragraph(
    "Цель работы — реализовать логистическую регрессию на NumPy и Pandas и выяснить, как метод оптимизации, шаг и число итераций влияют на прогноз выживания. Из 891 пассажира «Титаника» 342 выжили (Survived = 1), 549 погибли (Survived = 0)."
)
table_rows = [["Показатель", "Число", "Среднее", "Ст. откл.", "Мин.", "25 %", "Медиана", "75 %", "Макс."]]
for feature_name, feature_title in feature_titles.items():
    result_row = feature_statistics.loc[feature_name]
    formatted_values = [
        format_number(result_row[column_name], 2)
        for column_name in ("mean", "std", "min", "25%", "50%", "75%", "max")
    ]
    table_rows.append([feature_title, str(int(result_row["count"]))] + formatted_values)
draw_table(table_rows, [112, 42, 49, 46, 41, 43, 59, 43, 50], 17, 9.3)
draw_feature_histograms()
write_centered_text(
    "Рис. 1. Распределения до заполнения пропусков. По вертикали указано число пассажиров.", 10
)
write_paragraph(
    "Возраст известен у 714 пассажиров. У половины из них он не превышает 28 лет. Медиана цены билета равна 14,45, а среднее достигает 32,20 из-за небольшого числа дорогих билетов."
)
write_heading("2. Подготовка данных")
write_paragraph(
    "После случайного перемешивания строк с фиксированным начальным значением генератора 42 в обучающую выборку вошли 713 пассажиров, в тестовую — 178. В первой группе выжили 263 человека, во второй — 79."
)
write_paragraph(
    "В 177 анкетах отсутствовал возраст. Пропуски заполнили медианой обучающей выборки (28 лет). В двух анкетах без порта посадки указали самый частый порт — Саутгемптон. В 687 строках не было номера каюты, поэтому ввели признак наличия записи о каюте."
)
write_paragraph(
    "Девять признаков включают класс билета, пол, возраст, два счётчика родственников, цену билета, наличие записи о каюте и два индикатора порта посадки. Класс задан одним числом от 1 до 3. При такой кодировке переходы между соседними классами одинаково меняют линейную оценку."
)
write_paragraph(
    "Из всех девяти признаков вычли их средние и разделили на выборочные стандартные отклонения. Для обеих выборок использовали параметры, рассчитанные только по обучающим данным. Для смещения добавили столбец единиц."
)
report_canvas.showPage()

start_page(2, "Обучение и сравнение 18 вариантов")
write_heading("3. Модель и обновление весов")
write_paragraph(
    "Для пассажира <i>i</i> модель вычисляет линейную оценку <i>z</i><sub>i</sub> по девяти признакам. Сигмоида переводит её в вероятность выживания <i>p</i><sub>i</sub>. При <i>p</i><sub>i</sub> ≥ 0,5 модель выбирает класс 1.", 2
)
write_formula(
    "<i>z</i><sub>i</sub> = <i>b</i> +", ("∑", "<i>j</i> = 1", "9"),
    "<i>w</i><sub>j</sub><i>x</i><sub>ij</sub>,~~~<i>p</i><sub>i</sub> =",
    ("1", "1 + exp(−<i>z</i><sub>i</sub>)"), height=44
)
write_paragraph(
    "Здесь <i>x</i><sub>ij</sub> — значение признака <i>j</i> у пассажира <i>i</i>, <i>w</i><sub>j</sub> — вес признака, <i>b</i> — смещение. По известным исходам <i>y</i><sub>i</sub> для <i>n</i> обучающих анкет вычисляем среднюю логарифмическую потерю.", 2
)
write_formula(
    "<i>L</i> = −", ("1", "<i>n</i>"), ("∑", "<i>i</i> = 1", "<i>n</i>"),
    "[<i>y</i><sub>i</sub> ln <i>p</i><sub>i</sub> + (1 − <i>y</i><sub>i</sub>) ln (1 − <i>p</i><sub>i</sub>)]", height=44
)
write_paragraph(
    "При нулевых весах и смещении все вероятности равны 0,5. При градиентном спуске из каждого веса вычитаем среднее значение (<i>p</i><sub>i</sub> − <i>y</i><sub>i</sub>)<i>x</i><sub>ij</sub>, умноженное на шаг α. Все веса обновляем одновременно. Для смещения при α = 0,001 на первом шаге получаем", 3
)
write_formula(
    "<i>g</i><sub>b</sub> =", ("713 × 0,5 − 263", "713"),
    "≈ 0,13114,~~<i>b</i><sub>1</sub> = 0 − 0,001 × <i>g</i><sub>b</sub> ≈ −0,000131"
)
write_paragraph(
    "Для признака пола градиент равен −0,26104. После первого шага вес равен 0,000261."
)
write_paragraph(
    "В методе Ньютона решаем <i>Hd</i> = <i>g</i>, где <i>g</i> — градиент, <i>H</i> — матрица вторых производных с добавкой 10<super>−8</super> к диагонали. Из весов вычитаем α<i>d</i>. При α = 1 шаг полный."
)
write_heading("4. Влияние гиперпараметров")
write_paragraph(
    "Во всех 18 опытах потери <i>L</i> рассчитаны на обучении, метрики — на тесте при пороге 0,5."
)
table_rows = [["Метод", "Шаг α", "Итерации", "L", "Accuracy", "Precision", "Recall", "F1"]]
for result_row in experiment_results.to_dict("records"):
    method_name = "Град. спуск" if result_row["method"] == "gd" else "Ньютон"
    formatted_learning_rate = f"{result_row['lr']:g}".replace(".", ",")
    formatted_values = [
        format_number(result_row[column_name])
        for column_name in ("train_loss", "accuracy", "precision", "recall", "f1")
    ]
    table_rows.append([method_name, formatted_learning_rate, str(result_row["iters"])] + formatted_values)
draw_table(
    table_rows,
    [81, 47, 59, 54, 63, 64, 55, 49],
    13.2,
    9.7,
    1 + list(experiment_results.run_id).index(best_experiment["run_id"]),
)
draw_line_chart(
    0,
    current_top,
    239,
    124,
    "Градиентный спуск",
    [
        get_loss_curve("gd_lr0.001_n2000", "0,001", []),
        get_loss_curve("gd_lr0.01_n2000", "0,01", [5, 2]),
        get_loss_curve("gd_lr0.1_n2000", "0,1", [5, 2, 1, 2]),
        get_loss_curve("gd_lr1_n2000", "1", [1, 1]),
    ],
    [0, 500, 1000, 1500, 2000],
    [0.4, 0.5, 0.6, 0.7],
    "Итерация",
)
draw_line_chart(
    250,
    current_top,
    content_width - 250,
    124,
    "Метод Ньютона",
    [get_loss_curve("newton_lr0.5_n20", "0,5", [5, 2]), get_loss_curve("newton_lr1_n20", "1", [])],
    [0, 5, 10, 15, 20],
    [0.4, 0.5, 0.6, 0.7],
    "Итерация",
)
current_top += 125
write_centered_text("Рис. 2. Средние потери L на обучающей выборке. В легенде указан размер шага α.", 10)
report_canvas.showPage()

start_page(3, "Результаты и выводы")
write_heading("5. Сравнение методов")
write_paragraph(
    "При шаге 0,001 F1 градиентного спуска выросла с 0,7368 за 100 итераций до 0,7925 за 2000. При шаге 1 за 100 итераций потери снизились до 0,4422. Далее метрики не менялись."
)
write_paragraph(
    "Метод Ньютона с полным шагом достиг тех же потерь с точностью до четырёх знаков за 5 итераций. Во всех шести опытах с методом Ньютона F1 составила 0,7703. Сравнение числа шагов не учитывает затраты на решение системы линейных уравнений."
)
write_heading("6. Качество прогноза при пороге 0,5")
write_paragraph(
    "Максимальную F1 на этом разбиении показал <b>градиентный спуск с шагом 0,001 за 2000 итераций</b>. Матрица ошибок показывает, как распределились прогнозы для 178 пассажиров."
)
draw_table(
    [
        ["Фактический исход", "Прогноз «погиб»", "Прогноз «выжил»", "Всего"],
        [
            "Погиб",
            best_experiment["tn"],
            best_experiment["fp"],
            best_experiment["tn"] + best_experiment["fp"],
        ],
        [
            "Выжил",
            best_experiment["fn"],
            best_experiment["tp"],
            best_experiment["fn"] + best_experiment["tp"],
        ],
        [
            "Всего",
            best_experiment["tn"] + best_experiment["fn"],
            best_experiment["fp"] + best_experiment["tp"],
            len(best_predictions),
        ],
    ],
    [151, 131, 131, 80],
    18,
    10.5,
)
write_paragraph(
    "Модель верно определила исход для 145 из 178 пассажиров. Из 80 прогнозов «выжил» подтвердились 63. Всего в тестовой выборке выжили 79 человек.", 5
)
write_formula(
    "Accuracy =", ("82 + 63", "178"), "≈ 81,46 %,~~Precision =", ("63", "80"),
    "= 78,75 %,~~Recall =", ("63", "79"), "≈ 79,75 %", height=33
)
write_formula(
    "F1 =", ("2 × Precision × Recall", "Precision + Recall"), "=",
    ("126", "126 + 17 + 16"), "≈ 0,7925"
)
write_paragraph(
    f"Например, для четырёхлетней пассажирки второго класса № 619 модель оценила вероятность выживания в {format_number(best_predictions.loc[619, 'score'] * 100, 2)} %. Прогноз совпал с фактическим исходом. При пороге 0,7 модель ошибочно отнесла бы её к погибшим."
)
write_heading("7. Влияние порога классификации")
draw_line_chart(
    17,
    current_top,
    content_width - 124,
    144,
    "Метрики на тестовой выборке",
    [
        ("Precision", threshold_results.index, threshold_results.precision, [5, 2]),
        ("Recall", threshold_results.index, threshold_results.recall, [1, 2]),
        ("F1", threshold_results.index, threshold_results.f1, []),
    ],
    [0, 0.2, 0.4, 0.6, 0.8, 1],
    [0, 0.25, 0.5, 0.75, 1],
    "Порог",
    True,
)
current_top += 144
write_centered_text(
    "Рис. 3. Изменение метрик при фиксированных весах модели и порогах от 0,05 до 0,95.", 10
)
write_paragraph(
    "При снижении порога с 0,5 до 0,3 модель нашла 78 выживших вместо 63, но число ложных прогнозов «выжил» возросло с 17 до 84. При пороге 0,7 все 18 положительных прогнозов оказались верными, однако модель пропустила 61 выжившего."
)
write_paragraph(
    "При порогах 0,90 и 0,95 модель ни разу не выбрала класс «выжил». В этих точках знаменатель Precision равен нулю, и программа по соглашению возвращает 0."
)
write_heading("8. Вывод")
write_paragraph(
    "При пороге 0,5 градиентный спуск с шагом 0,001 за 2000 итераций нашёл на шесть выживших больше, чем метод Ньютона, ценой пяти дополнительных ложных срабатываний. Минимум потерь на обучении и максимум F1 на тесте достигнуты при разных настройках."
)
report_canvas.showPage()
report_canvas.save()
print(report_path)
