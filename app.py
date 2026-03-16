from flask import Flask, render_template, request, send_file, redirect, url_for
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import calendar
import os
import json

app = Flask(__name__)

# 保存ファイル名
DATA_FILE = "schedules.json"

# 年月の設定
selected_year = 2026
selected_month = 3

# 予定を保存する場所
schedules = []

# 変更中の予定番号
editing_index = None


def load_schedules():
    global schedules, selected_year, selected_month

    if not os.path.exists(DATA_FILE):
        schedules = []
        return

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    schedules = data.get("schedules", [])
    selected_year = data.get("selected_year", 2026)
    selected_month = data.get("selected_month", 3)


def save_schedules():
    data = {
        "selected_year": selected_year,
        "selected_month": selected_month,
        "schedules": schedules
    }

    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def register_japanese_font():
    font_path = r"C:\Windows\Fonts\msgothic.ttc"

    if not os.path.exists(font_path):
        raise FileNotFoundError(
            "日本語フォントが見つかりませんでした。"
            " C:\\Windows\\Fonts\\msgothic.ttc を確認してください。"
        )

    if "MSGothic" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("MSGothic", font_path))


def create_styles():
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        name="JapaneseTitle",
        parent=styles["Title"],
        fontName="MSGothic",
        fontSize=16,
        leading=20,
        alignment=TA_CENTER,
    )

    normal_style = ParagraphStyle(
        name="JapaneseNormal",
        parent=styles["Normal"],
        fontName="MSGothic",
        fontSize=9,
        leading=12,
        alignment=TA_LEFT,
        wordWrap="CJK",
    )

    cell_style = ParagraphStyle(
        name="JapaneseCell",
        parent=styles["Normal"],
        fontName="MSGothic",
        fontSize=6.5,
        leading=7.5,
        alignment=TA_LEFT,
        wordWrap="CJK",
    )

    return title_style, normal_style, cell_style


@app.route("/", methods=["GET"])
def index():
    global editing_index

    editing_schedule = None
    if editing_index is not None and 0 <= editing_index < len(schedules):
        editing_schedule = schedules[editing_index]

    return render_template(
        "index.html",
        schedules=schedules,
        selected_year=selected_year,
        selected_month=selected_month,
        editing_index=editing_index,
        editing_schedule=editing_schedule
    )


@app.route("/set_month", methods=["POST"])
def set_month():
    global selected_year, selected_month, schedules, editing_index

    year = request.form.get("year", "").strip()
    month = request.form.get("month", "").strip()

    if not year.isdigit() or not month.isdigit():
        return "年と月は数字で入力してください。"

    year = int(year)
    month = int(month)

    if month < 1 or month > 12:
        return "月は1〜12で入力してください。"

    selected_year = year
    selected_month = month

    schedules.clear()
    editing_index = None
    save_schedules()

    return redirect(url_for("index"))


@app.route("/add", methods=["POST"])
def add_schedule():
    global editing_index

    day = request.form.get("day", "").strip()
    name = request.form.get("name", "").strip()
    time_text = request.form.get("time", "").strip()
    content = request.form.get("content", "").strip()

    if day:
        if not day.isdigit():
            return "日付は数字で入力してください。"
        day = int(day)
        if day < 1 or day > 31:
            return "日付は1〜31で入力してください。"
    else:
        day = ""

    schedule = {
        "year": selected_year,
        "month": selected_month,
        "day": day,
        "name": name,
        "time": time_text,
        "content": content,
    }

    schedules.append(schedule)
    editing_index = None
    save_schedules()

    return redirect(url_for("index"))


@app.route("/edit/<int:index>", methods=["POST"])
def edit_schedule(index):
    global editing_index

    if 0 <= index < len(schedules):
        editing_index = index

    return redirect(url_for("index"))


@app.route("/update/<int:index>", methods=["POST"])
def update_schedule(index):
    global editing_index

    if not (0 <= index < len(schedules)):
        return "変更対象の予定が見つかりません。"

    day = request.form.get("day", "").strip()
    name = request.form.get("name", "").strip()
    time_text = request.form.get("time", "").strip()
    content = request.form.get("content", "").strip()

    if day:
        if not day.isdigit():
            return "日付は数字で入力してください。"
        day = int(day)
        if day < 1 or day > 31:
            return "日付は1〜31で入力してください。"
    else:
        day = ""

    schedules[index] = {
        "year": selected_year,
        "month": selected_month,
        "day": day,
        "name": name,
        "time": time_text,
        "content": content,
    }

    editing_index = None
    save_schedules()

    return redirect(url_for("index"))


@app.route("/cancel_edit", methods=["POST"])
def cancel_edit():
    global editing_index
    editing_index = None
    return redirect(url_for("index"))


@app.route("/delete/<int:index>", methods=["POST"])
def delete_schedule(index):
    global editing_index

    if 0 <= index < len(schedules):
        schedules.pop(index)

    if editing_index is not None:
        if index == editing_index:
            editing_index = None
        elif index < editing_index:
            editing_index -= 1

    save_schedules()
    return redirect(url_for("index"))


@app.route("/clear", methods=["POST"])
def clear_schedules():
    global editing_index
    schedules.clear()
    editing_index = None
    save_schedules()
    return redirect(url_for("index"))


@app.route("/export", methods=["POST"])
def export_pdf():
    if not schedules:
        return "予定がありません。先に予定を追加してください。"

    table_type = request.form.get("table_type", "一覧表").strip()
    pdf_path = "schedule_output.pdf"

    try:
        register_japanese_font()

        if table_type == "カレンダー":
            create_calendar_pdf(pdf_path, selected_year, selected_month, schedules)
        else:
            create_list_pdf(pdf_path, selected_year, selected_month, schedules)

        return send_file(pdf_path, as_attachment=True)

    except Exception as e:
        return f"エラーが発生しました: {e}"


def create_list_pdf(pdf_path, year, month, schedules_data):
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        rightMargin=20,
        leftMargin=20,
        topMargin=20,
        bottomMargin=20
    )

    title_style, normal_style, _ = create_styles()
    elements = []

    title = Paragraph(f"{year}年 {month}月 予定表（一覧表）", title_style)
    elements.append(title)
    elements.append(Spacer(1, 12))

    table_data = [["日付", "名前", "時間", "内容"]]

    def sort_key(item):
        if item["day"] == "":
            return 999
        return item["day"]

    sorted_schedules = sorted(schedules_data, key=sort_key)

    for schedule in sorted_schedules:
        day_text = str(schedule["day"]) if schedule["day"] != "" else "未入力"

        table_data.append([
            day_text,
            Paragraph(schedule["name"] or "", normal_style),
            Paragraph(schedule["time"] or "", normal_style),
            Paragraph(schedule["content"] or "", normal_style),
        ])

    table = Table(table_data, colWidths=[55, 95, 110, 250])

    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "MSGothic"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))

    elements.append(table)
    doc.build(elements)


def create_calendar_pdf(pdf_path, year, month, schedules_data):
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=landscape(A4),
        rightMargin=10,
        leftMargin=10,
        topMargin=10,
        bottomMargin=10
    )

    title_style, _, cell_style = create_styles()
    elements = []

    title = Paragraph(f"{year}年 {month}月 予定表（カレンダー）", title_style)
    elements.append(title)
    elements.append(Spacer(1, 6))

    day_schedule_map = {}
    no_day_schedules = []

    for schedule in schedules_data:
        text_parts = []

        if schedule["time"]:
            text_parts.append(schedule["time"])
        if schedule["name"]:
            text_parts.append(f"【{schedule['name']}】")
        if schedule["content"]:
            text_parts.append(schedule["content"])

        if not text_parts:
            text_parts.append("予定")

        text = " ".join(text_parts)

        if schedule["day"] == "":
            no_day_schedules.append(text)
        else:
            if schedule["day"] not in day_schedule_map:
                day_schedule_map[schedule["day"]] = []
            day_schedule_map[schedule["day"]].append(text)

    cal = calendar.Calendar(firstweekday=6)
    month_days = cal.monthdayscalendar(year, month)

    table_data = []
    week_header = ["日", "月", "火", "水", "木", "金", "土"]
    table_data.append(week_header)

    for week in month_days:
        row = []
        for week_day in week:
            if week_day == 0:
                row.append("")
            else:
                cell_parts = [f"<b>{week_day}</b>"]

                schedules_for_day = day_schedule_map.get(week_day, [])
                for item in schedules_for_day[:3]:
                    safe_item = item.replace("\n", "<br/>")
                    cell_parts.append(safe_item)

                cell_text = "<br/>".join(cell_parts)
                row.append(Paragraph(cell_text, cell_style))
        table_data.append(row)

    week_count = len(month_days)

    if week_count == 6:
        body_row_height = 62
    else:
        body_row_height = 75

    table = Table(
        table_data,
        colWidths=[115] * 7,
        rowHeights=[22] + [body_row_height] * week_count
    )

    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "MSGothic"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.8, colors.black),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))

    elements.append(table)

    if no_day_schedules:
        elements.append(Spacer(1, 10))
        sub_title = Paragraph("日付未入力の予定", title_style)
        elements.append(sub_title)
        elements.append(Spacer(1, 6))

        extra_data = [["No.", "内容"]]
        for i, item in enumerate(no_day_schedules, start=1):
            extra_data.append([str(i), Paragraph(item, cell_style)])

        extra_table = Table(extra_data, colWidths=[35, 730])
        extra_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), "MSGothic"),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ("GRID", (0, 0), (-1, -1), 0.8, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(extra_table)

    doc.build(elements)


# アプリ起動時に保存ファイルを読む
load_schedules()

if __name__ == "__main__":
    app.run(debug=True)