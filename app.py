import os
import sys
import subprocess
import sqlite3
import shutil
import csv
from io import StringIO
from datetime import datetime, date

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    make_response,
    send_file
)

from database import (
    connect,
    init_db,
    migrate_legacy,
    get_student
)


# ============================================================
# PROJECT PATHS
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = os.path.join(BASE_DIR, "data")
TRASH_DIR = os.path.join(BASE_DIR, "trash")
MODEL_DIR = os.path.join(BASE_DIR, "models")

TRAIN_SCRIPT = os.path.join(BASE_DIR, "train.py")
CAPTURE_SCRIPT = os.path.join(BASE_DIR, "capture.py")
RECOGNIZE_SCRIPT = os.path.join(BASE_DIR, "recognize.py")


# ============================================================
# FLASK APP
# ============================================================

app = Flask(__name__)

app.secret_key = "change-this-secret-key"


# ============================================================
# BACKGROUND PROGRAM LAUNCHER
# ============================================================

def run_bg(command):
    """
    Start a Python program separately from Flask.

    This is especially useful on Windows because OpenCV
    needs to create its own camera window.
    """

    try:
        if os.name == "nt":

            # Windows
            creation_flags = (
                subprocess.CREATE_NEW_PROCESS_GROUP
                | subprocess.CREATE_NEW_CONSOLE
            )

            process = subprocess.Popen(
                command,
                cwd=BASE_DIR,
                creationflags=creation_flags
            )

        else:

            # Linux / macOS
            process = subprocess.Popen(
                command,
                cwd=BASE_DIR
            )

        return process

    except Exception as e:
        print("Could not start background process:", e)
        return None


# ============================================================
# IMAGE COUNT
# ============================================================

def image_count(student_code=None, name=None):

    key = student_code or name

    if not key:
        return 0

    folder = os.path.join(DATA_DIR, key)

    if not os.path.isdir(folder):
        return 0

    return len([
        f
        for f in os.listdir(folder)
        if f.lower().endswith(
            (".jpg", ".jpeg", ".png")
        )
    ])


# ============================================================
# STUDENTS WITH PHOTO COUNTS
# ============================================================

def students_with_counts():

    con = connect()

    rows = con.execute(
        "SELECT * FROM students ORDER BY name"
    ).fetchall()

    con.close()

    result = []

    for row in rows:

        student = dict(row)

        student["images"] = image_count(
            student.get("student_code"),
            student.get("name")
        )

        result.append(student)

    return result


# ============================================================
# ATTENDANCE ROWS
# ============================================================

def attendance_rows(
    selected_date=None,
    student_id=None
):

    con = connect()

    query = """
        SELECT
            a.*,
            s.student_code,
            s.name,
            s.class_name
        FROM attendance a
        LEFT JOIN students s
            ON s.id = a.student_id
        WHERE 1=1
    """

    params = []

    if selected_date:

        query += """
            AND substr(a.timestamp, 1, 10) = ?
        """

        params.append(selected_date)

    if student_id:

        query += """
            AND a.student_id = ?
        """

        params.append(student_id)

    query += """
        ORDER BY a.timestamp DESC
    """

    rows = con.execute(
        query,
        params
    ).fetchall()

    con.close()

    return rows


# ============================================================
# DASHBOARD SUMMARY
# ============================================================

def summary(selected_date):

    con = connect()

    total = con.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    present = con.execute(
        """
        SELECT COUNT(DISTINCT student_id)
        FROM attendance
        WHERE student_id IS NOT NULL
        AND substr(timestamp, 1, 10) = ?
        """,
        (selected_date,)
    ).fetchone()[0]

    con.close()

    absent = max(total - present, 0)

    percentage = (
        round((present / total) * 100, 1)
        if total
        else 0
    )

    return total, present, absent, percentage


# ============================================================
# MOVE STUDENT TO TRASH
# ============================================================

def move_to_trash(student_id):

    row = get_student(student_id)

    if not row:
        return False, "Student not found."

    key = row["student_code"] or row["name"]

    source = os.path.join(
        DATA_DIR,
        key
    )

    os.makedirs(
        TRASH_DIR,
        exist_ok=True
    )

    if os.path.isdir(source):

        destination = os.path.join(
            TRASH_DIR,
            key
        )

        counter = 1

        while os.path.exists(destination):

            destination = os.path.join(
                TRASH_DIR,
                f"{key}_{counter}"
            )

            counter += 1

        shutil.move(
            source,
            destination
        )

    con = connect()

    con.execute(
        "DELETE FROM students WHERE id=?",
        (student_id,)
    )

    con.commit()
    con.close()

    return (
        True,
        f"{row['name']} moved to Trash. "
        f"Retrain the model after changes."
    )


# ============================================================
# DASHBOARD
# ============================================================

@app.route("/")
def index():

    selected_date = (
        request.args.get("date")
        or date.today().isoformat()
    )

    total, present, absent, pct = summary(
        selected_date
    )

    rows = attendance_rows(
        selected_date
    )

    return render_template(
        "index.html",
        students=students_with_counts(),
        entries=rows,
        selected_date=selected_date,
        total=total,
        present=present,
        absent=absent,
        pct=pct
    )


# ============================================================
# STUDENTS
# ============================================================

@app.route("/students")
def students():

    query = request.args.get(
        "q",
        ""
    ).strip().lower()

    items = students_with_counts()

    if query:

        items = [
            student
            for student in items
            if (
                query in student["name"].lower()
                or query in (
                    student["student_code"] or ""
                ).lower()
                or query in (
                    student["class_name"] or ""
                ).lower()
            )
        ]

    return render_template(
        "students.html",
        students=items,
        q=query
    )


# ============================================================
# REGISTER STUDENT
# ============================================================

@app.route(
    "/register",
    methods=["GET", "POST"]
)
def register():

    if request.method == "POST":

        name = request.form.get(
            "name",
            ""
        ).strip()

        code = request.form.get(
            "student_code",
            ""
        ).strip()

        class_name = request.form.get(
            "class_name",
            ""
        ).strip()

        try:
            count = int(
                request.form.get(
                    "count",
                    "15"
                ) or 15
            )

        except ValueError:
            count = 15

        if not name:

            flash(
                "Student name is required.",
                "error"
            )

            return redirect(
                url_for("register")
            )

        con = connect()

        try:

            if not code:

                next_id = con.execute(
                    """
                    SELECT COALESCE(MAX(id), 0) + 1
                    FROM students
                    """
                ).fetchone()[0]

                code = f"STU{next_id:04d}"

            con.execute(
                """
                INSERT INTO students
                (
                    student_code,
                    name,
                    class_name,
                    created_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    code,
                    name,
                    class_name,
                    datetime.now().strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )
                )
            )

            con.commit()

        except sqlite3.IntegrityError:

            con.close()

            flash(
                "Student ID already exists. "
                "Use a different ID.",
                "error"
            )

            return redirect(
                url_for("register")
            )

        con.close()

        # Create student image folder
        student_folder = os.path.join(
            DATA_DIR,
            code
        )

        os.makedirs(
            student_folder,
            exist_ok=True
        )

        # Limit photo count
        count = max(
            2,
            min(count, 100)
        )

        # Start capture.py
        process = run_bg(
            [
                sys.executable,
                CAPTURE_SCRIPT,
                "--name",
                name,
                "--folder",
                code,
                "--count",
                str(count)
            ]
        )

        if process:

            flash(
                f"Camera started for {name}. "
                f"Press C in the camera window "
                f"to capture photos.",
                "info"
            )

        else:

            flash(
                "Could not start camera capture.",
                "error"
            )

        return redirect(
            url_for("students")
        )

    return render_template(
        "register.html"
    )


# ============================================================
# STUDENT DETAILS
# ============================================================

@app.route(
    "/student/<int:student_id>"
)
def student_detail(student_id):

    student = get_student(
        student_id
    )

    if not student:

        return (
            "Student not found",
            404
        )

    rows = attendance_rows(
        student_id=student_id
    )

    return render_template(
        "student_detail.html",
        student=student,
        images=image_count(
            student["student_code"],
            student["name"]
        ),
        attendance=rows
    )


# ============================================================
# CAPTURE MORE PHOTOS
# ============================================================

@app.route(
    "/student/<int:student_id>/capture",
    methods=["POST"]
)
def capture_more(student_id):

    student = get_student(
        student_id
    )

    if not student:

        return (
            "Student not found",
            404
        )

    try:

        count = int(
            request.form.get(
                "count",
                "10"
            ) or 10
        )

    except ValueError:

        count = 10

    key = (
        student["student_code"]
        or student["name"]
    )

    os.makedirs(
        os.path.join(
            DATA_DIR,
            key
        ),
        exist_ok=True
    )

    count = max(
        1,
        min(count, 100)
    )

    process = run_bg(
        [
            sys.executable,
            CAPTURE_SCRIPT,
            "--name",
            student["name"],
            "--folder",
            key,
            "--count",
            str(count)
        ]
    )

    if process:

        flash(
            "Capture window opened.",
            "info"
        )

    else:

        flash(
            "Could not open capture window.",
            "error"
        )

    return redirect(
        url_for(
            "student_detail",
            student_id=student_id
        )
    )


# ============================================================
# TRAIN MODEL
# ============================================================

@app.route(
    "/train",
    methods=["GET", "POST"]
)
def train():

    if request.method == "POST":

        process = run_bg(
            [
                sys.executable,
                TRAIN_SCRIPT
            ]
        )

        if process:

            flash(
                "Training started. "
                "Watch the training window for progress.",
                "info"
            )

        else:

            flash(
                "Could not start model training.",
                "error"
            )

        return redirect(
            url_for("train")
        )

    model = os.path.join(
        MODEL_DIR,
        "trainer.yml"
    )

    if os.path.exists(model):

        trained = datetime.fromtimestamp(
            os.path.getmtime(model)
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        )

    else:

        trained = "Not trained yet"

    students_list = students_with_counts()

    total_images = sum(
        student["images"]
        for student in students_list
    )

    return render_template(
        "train.html",
        students=len(students_list),
        images=total_images,
        trained=trained
    )


# ============================================================
# ATTENDANCE PAGE
# ============================================================

@app.route("/attendance")
def attendance_page():

    selected_date = (
        request.args.get("date")
        or date.today().isoformat()
    )

    rows = attendance_rows(
        selected_date
    )

    total, present, absent, pct = summary(
        selected_date
    )

    return render_template(
        "attendance.html",
        entries=rows,
        selected_date=selected_date,
        total=total,
        present=present,
        absent=absent,
        pct=pct
    )


# ============================================================
# START FACE RECOGNITION / ATTENDANCE
# ============================================================

@app.route(
    "/start_attendance",
    methods=["POST"]
)
def start_attendance():

    process = run_bg(
        [
            sys.executable,
            RECOGNIZE_SCRIPT
        ]
    )

    if process:

        flash(
            "Attendance camera started. "
            "Look at the camera. "
            "Press Q in the camera window to stop.",
            "info"
        )

    else:

        flash(
            "Could not start attendance camera.",
            "error"
        )

    return redirect(
        url_for("attendance_page")
    )


# ============================================================
# MONTHLY REPORT
# ============================================================

@app.route("/reports")
def reports():

    selected_date = (
        request.args.get("date")
        or date.today().isoformat()
    )

    month = (
        request.args.get("month")
        or selected_date[:7]
    )

    con = connect()

    students = con.execute(
        "SELECT * FROM students ORDER BY name"
    ).fetchall()

    rows = con.execute(
        """
        SELECT
            student_id,
            substr(timestamp, 1, 10) d
        FROM attendance
        WHERE substr(timestamp, 1, 7) = ?
        AND student_id IS NOT NULL
        """,
        (month,)
    ).fetchall()

    con.close()

    present_set = {
        (row["student_id"], row["d"])
        for row in rows
    }

    import calendar

    year, month_number = map(
        int,
        month.split("-")
    )

    days = calendar.monthrange(
        year,
        month_number
    )[1]

    matrix = []

    for student in students:

        student_days = []

        present_count = 0

        for day_number in range(
            1,
            days + 1
        ):

            current_day = (
                f"{month}-{day_number:02d}"
            )

            if (
                student["id"],
                current_day
            ) in present_set:

                student_days.append("P")
                present_count += 1

            else:

                student_days.append("A")

        absent_count = (
            days - present_count
        )

        percentage = (
            round(
                present_count / days * 100,
                1
            )
            if days
            else 0
        )

        matrix.append(
            {
                "student": student,
                "days": student_days,
                "present": present_count,
                "absent": absent_count,
                "pct": percentage
            }
        )

    return render_template(
        "reports.html",
        month=month,
        days=range(1, days + 1),
        matrix=matrix
    )


# ============================================================
# CSV EXPORT
# ============================================================

@app.route("/export")
def export_csv():

    selected_date = request.args.get(
        "date",
        ""
    ).strip()

    rows = attendance_rows(
        selected_date or None
    )

    if not rows:

        return (
            "No attendance data.",
            404
        )

    buffer = StringIO()

    writer = csv.writer(
        buffer
    )

    writer.writerow(
        [
            "Student ID",
            "Student Name",
            "Class",
            "Date",
            "Time",
            "Status",
            "Confidence"
        ]
    )

    for row in rows:

        timestamp = row["timestamp"]

        if " " in timestamp:

            d, t = timestamp.split(
                " ",
                1
            )

        else:

            d = timestamp
            t = ""

        writer.writerow(
            [
                row["student_code"] or "",
                row["name"] or "",
                row["class_name"] or "",
                d,
                t,
                row["status"],
                row["confidence"] or ""
            ]
        )

    response = make_response(
        buffer.getvalue()
    )

    filename = (
        f"attendance_"
        f"{selected_date or 'all'}"
        f".csv"
    )

    response.headers[
        "Content-Disposition"
    ] = f"attachment; filename={filename}"

    response.headers[
        "Content-Type"
    ] = "text/csv"

    return response


# ============================================================
# DAILY EXCEL EXPORT
# ============================================================

@app.route("/export_excel")
def export_excel():

    try:

        from openpyxl import Workbook
        from openpyxl.styles import Font

    except ImportError:

        return (
            "Install openpyxl with: "
            "pip install openpyxl",
            500
        )

    selected_date = (
        request.args.get("date")
        or date.today().isoformat()
    )

    rows = attendance_rows(
        selected_date
    )

    workbook = Workbook()

    worksheet = workbook.active

    worksheet.title = "Daily Attendance"

    headers = [
        "Student ID",
        "Student Name",
        "Class",
        "Date",
        "Time",
        "Status",
        "Confidence"
    ]

    worksheet.append(
        headers
    )

    for cell in worksheet[1]:

        cell.font = Font(
            bold=True
        )

    con = connect()

    students = con.execute(
        "SELECT * FROM students ORDER BY name"
    ).fetchall()

    con.close()

    for student in students:

        attendance = next(
            (
                row
                for row in rows
                if row["student_id"]
                == student["id"]
            ),
            None
        )

        if attendance:

            timestamp = (
                attendance["timestamp"]
            )

            if " " in timestamp:

                d, t = timestamp.split(
                    " ",
                    1
                )

            else:

                d = timestamp
                t = ""

            worksheet.append(
                [
                    student["student_code"],
                    student["name"],
                    student["class_name"],
                    d,
                    t,
                    "Present",
                    attendance["confidence"]
                    or ""
                ]
            )

        else:

            worksheet.append(
                [
                    student["student_code"],
                    student["name"],
                    student["class_name"],
                    selected_date,
                    "",
                    "Absent",
                    ""
                ]
            )

    # Column widths
    for column in worksheet.columns:

        letter = column[0].column_letter

        maximum = max(
            len(
                str(cell.value or "")
            )
            for cell in column
        )

        worksheet.column_dimensions[
            letter
        ].width = min(
            max(maximum + 2, 12),
            28
        )

    import tempfile

    fd, path = tempfile.mkstemp(
        suffix=".xlsx"
    )

    os.close(fd)

    workbook.save(path)

    return send_file(
        path,
        as_attachment=True,
        download_name=(
            f"attendance_"
            f"{selected_date}.xlsx"
        ),
        mimetype=(
            "application/vnd.openxmlformats-"
            "officedocument.spreadsheetml.sheet"
        )
    )


# ============================================================
# MONTHLY EXCEL EXPORT
# ============================================================

@app.route("/export_monthly_excel")
def export_monthly_excel():

    try:

        from openpyxl import Workbook
        from openpyxl.styles import Font

    except ImportError:

        return (
            "Install openpyxl with: "
            "pip install openpyxl",
            500
        )

    import calendar

    month = (
        request.args.get("month")
        or date.today().strftime("%Y-%m")
    )

    year, month_number = map(
        int,
        month.split("-")
    )

    days = calendar.monthrange(
        year,
        month_number
    )[1]

    con = connect()

    students = con.execute(
        "SELECT * FROM students ORDER BY name"
    ).fetchall()

    rows = con.execute(
        """
        SELECT
            student_id,
            substr(timestamp, 1, 10) d
        FROM attendance
        WHERE substr(timestamp, 1, 7) = ?
        AND student_id IS NOT NULL
        """,
        (month,)
    ).fetchall()

    con.close()

    present = {
        (row["student_id"], row["d"])
        for row in rows
    }

    workbook = Workbook()

    worksheet = workbook.active

    worksheet.title = "Monthly Attendance"

    headers = [
        "Student ID",
        "Student Name",
        "Class"
    ]

    headers += [
        str(day)
        for day in range(1, days + 1)
    ]

    headers += [
        "Present",
        "Absent",
        "Attendance %"
    ]

    worksheet.append(headers)

    for cell in worksheet[1]:

        cell.font = Font(
            bold=True
        )

    today = date.today().isoformat()

    for student in students:

        values = []

        present_count = 0
        counted_days = 0

        for day_number in range(
            1,
            days + 1
        ):

            current_day = (
                f"{month}-{day_number:02d}"
            )

            # Future dates
            if current_day > today:

                value = "-"

            else:

                counted_days += 1

                if (
                    student["id"],
                    current_day
                ) in present:

                    value = "P"
                    present_count += 1

                else:

                    value = "A"

            values.append(value)

        absent_count = (
            counted_days - present_count
        )

        percentage = (
            round(
                present_count
                / counted_days
                * 100,
                1
            )
            if counted_days
            else 0
        )

        worksheet.append(
            [
                student["student_code"],
                student["name"],
                student["class_name"]
            ]
            + values
            + [
                present_count,
                absent_count,
                percentage
            ]
        )

    # Column widths
    for column in worksheet.columns:

        letter = column[0].column_letter

        maximum = max(
            len(
                str(cell.value or "")
            )
            for cell in column
        )

        worksheet.column_dimensions[
            letter
        ].width = min(
            max(maximum + 2, 8),
            24
        )

    import tempfile

    fd, path = tempfile.mkstemp(
        suffix=".xlsx"
    )

    os.close(fd)

    workbook.save(path)

    return send_file(
        path,
        as_attachment=True,
        download_name=(
            f"attendance_{month}.xlsx"
        ),
        mimetype=(
            "application/vnd.openxmlformats-"
            "officedocument.spreadsheetml.sheet"
        )
    )


# ============================================================
# TRASH
# ============================================================

@app.route(
    "/move_to_trash",
    methods=["POST"]
)
def move_to_trash_route():

    student_id = int(
        request.form.get(
            "student_id"
        )
    )

    ok, message = move_to_trash(
        student_id
    )

    flash(
        message,
        "info" if ok else "error"
    )

    return redirect(
        url_for("students")
    )


@app.route("/trash")
def trash():

    items = (
        sorted(os.listdir(TRASH_DIR))
        if os.path.isdir(TRASH_DIR)
        else []
    )

    return render_template(
        "trash.html",
        items=items
    )


# ============================================================
# RESTORE FROM TRASH
# ============================================================

@app.route(
    "/trash/restore",
    methods=["POST"]
)
def trash_restore():

    item = request.form.get(
        "item",
        ""
    ).strip()

    source = os.path.join(
        TRASH_DIR,
        item
    )

    destination = os.path.join(
        DATA_DIR,
        item
    )

    if os.path.isdir(source):

        shutil.move(
            source,
            destination
        )

        flash(
            f"Restored {item}. "
            f"Re-register metadata if needed "
            f"and retrain the model.",
            "info"
        )

    return redirect(
        url_for("trash")
    )


# ============================================================
# PERMANENTLY DELETE FROM TRASH
# ============================================================

@app.route(
    "/trash/delete",
    methods=["POST"]
)
def trash_delete():

    item = request.form.get(
        "item",
        ""
    ).strip()

    path = os.path.join(
        TRASH_DIR,
        item
    )

    if os.path.isdir(path):

        shutil.rmtree(path)

        flash(
            f"Permanently deleted {item}.",
            "info"
        )

    return redirect(
        url_for("trash")
    )


# ============================================================
# START APPLICATION
# ============================================================

if __name__ == "__main__":

    os.makedirs(
        DATA_DIR,
        exist_ok=True
    )

    os.makedirs(
        TRASH_DIR,
        exist_ok=True
    )

    os.makedirs(
        MODEL_DIR,
        exist_ok=True
    )

    init_db()

    migrate_legacy()

    app.run(
        debug=True
    )