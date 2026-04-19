from flask import Flask, render_template, request, redirect, make_response
import mysql.connector
import smtplib
from email.message import EmailMessage
import pdfkit
import threading
import time

app = Flask(__name__)

# ✅ DB CONNECTION
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="chetana",
    database="sales_db"
)
cursor = db.cursor()

# ✅ PDF CONFIG
config = pdfkit.configuration(
    wkhtmltopdf=r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe"
)

# ---------------- HOME ----------------
@app.route("/")
def home():
    return render_template("academics.html")

# ---------------- BATCH ----------------
@app.route("/batch", methods=["GET", "POST"])
def batch():
    if request.method == "POST":
        cursor.execute("""
            INSERT INTO batches (batch_name, batch_timing, mentor_name, start_date)
            VALUES (%s,%s,%s,%s)
        """, (
            request.form.get("batch_name"),
            request.form.get("batch_timing"),
            request.form.get("mentor_name"),
            request.form.get("batch_start_date")
        ))
        db.commit()
        return "✅ Batch Saved Successfully"
    return render_template("batch.html")

# ---------------- STUDENT ----------------
@app.route("/student", methods=["GET", "POST"])
def student():
    if request.method == "POST":
        cursor.execute("""
            INSERT INTO students
            (student_id, student_name, contact_no, email, course, batch_name)
            VALUES (%s,%s,%s,%s,%s,%s)
        """, (
            request.form.get("student_id"),
            request.form.get("student_name"),
            request.form.get("contact_no"),
            request.form.get("email"),
            request.form.get("course"),
            request.form.get("batch_name")
        ))
        db.commit()
        return "✅ Student Saved Successfully"
    return render_template("student.html")

# ---------------- ASSESSMENT ----------------
@app.route("/assessment", methods=["GET", "POST"])
def assessment():
    if request.method == "POST":

        tech = request.form.get("Technical_mock_marks", 0)
        hr = request.form.get("HR_mock_marks", 0)
        project = request.form.get("Project_mock_marks", 0)
        total = int(tech or 0) + int(hr or 0)

        cursor.execute("""
            INSERT INTO assessments
            (student_id, test_module, test_date,
             test_attendance, test_marks,
             mock_attendance, Technical_mock_marks, HR_mock_marks,
             Project_mock_marks, total_marks,
             technical_feedback, hr_feedback)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            request.form.get("student_id"),
            request.form.get("test_module"),
            request.form.get("test_date"),
            request.form.get("test_attendance"),
            request.form.get("test_marks"),
            request.form.get("mock_attendance"),
            tech,
            hr,
            project,
            total,
            request.form.get("technical_feedback"),
            request.form.get("hr_feedback")
        ))

        db.commit()
        return redirect(f"/report/{request.form.get('student_id')}")

    return render_template("assessment.html")

# ---------------- REPORT ----------------
@app.route("/report/<student_id>")
def report(student_id):

    cursor.execute("""
        SELECT * FROM assessments WHERE student_id = %s
    """, (student_id,))
    data = cursor.fetchall()

    cursor.execute("""
        SELECT student_name FROM students WHERE student_id = %s
    """, (student_id,))
    result = cursor.fetchone()
    student_name = result[0] if result else ""

    return render_template(
        "report.html",
        data=data,
        student_id=student_id,
        student_name=student_name,
        is_pdf=False
    )

# ---------------- DOWNLOAD PDF ----------------
@app.route("/download_pdf/<student_id>")
def download_pdf(student_id):

    cursor.execute("""
        SELECT * FROM assessments WHERE student_id = %s
    """, (student_id,))
    data = cursor.fetchall()

    cursor.execute("""
        SELECT student_name FROM students WHERE student_id = %s
    """, (student_id,))
    result = cursor.fetchone()
    student_name = result[0] if result else ""

    html = render_template(
        "report.html",
        data=data,
        student_id=student_id,
        student_name=student_name,
        is_pdf=True
    )

    pdf = pdfkit.from_string(
        html,
        False,
        configuration=config,
        options={"enable-local-file-access": ""}
    )

    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'{student_id}_report.pdf'

    return response

# ---------------- SEND ALL REPORTS ----------------
def generate_smart_feedback(data):

    final_feedback = ""

    for row in data:

        module = row[2] or "Module"
        date = row[3].strftime('%d-%m-%Y') if row[3] else "N/A"
        tech = row[9] or 0
        hr = row[8] or 0

        # TECH
    if tech < 5:
            tech_feedback = "Very poor technical performance. Immediate improvement required."
    elif 5 <= tech <= 10:
            tech_feedback = "Average technical performance. Practice more to improve."
    else:
            tech_feedback = "Good technical performance. Keep improving to reach excellence."

        # HR
    if hr < 5:
            hr_feedback = "English communication is weak. Work on speaking and confidence."
    elif 5 <= hr <= 7:
            hr_feedback = "English communication is good. Can improve further."
    else:
            hr_feedback = "English communication is very good. Confident and clear."

    final_feedback += f"""
📅 Date: {date} | Module: {module}

Technical: {tech}/25 → {tech_feedback}
HR: {hr}/25 → {hr_feedback}

-----------------------------------------
"""

    final_feedback += """

Overall Suggestion:
Focus on consistency. Improve both technical and communication skills to become placement ready.
"""

    return final_feedback

@app.route("/send_all_reports")
def send_all_reports():
    thread = threading.Thread(target=send_reports_after_delay)
    thread.start()
    return "⏳ Emails will be sent after 10 minutes..."


def send_reports_after_delay():

    time.sleep(150)  # delay

    with app.app_context():

        cursor.execute("""
            SELECT DISTINCT a.student_id, s.email, s.student_name
            FROM assessments a
            JOIN students s ON a.student_id = s.student_id
        """)
        students = cursor.fetchall()

        for student_id, email, student_name in students:

            cursor.execute("""
                SELECT * FROM assessments WHERE student_id = %s
            """, (student_id,))
            data = cursor.fetchall()

            # 🔥 GENERATE SMART FEEDBACK
            feedback = generate_smart_feedback(data)

            # PDF
            html = render_template(
                "report.html",
                data=data,
                student_id=student_id,
                student_name=student_name,
                is_pdf=True
            )

            pdf = pdfkit.from_string(html, False, configuration=config)

            # EMAIL
            msg = EmailMessage()
            msg['Subject'] = f"Your Performance Report - {student_id}"
            msg['From'] = "chetanavasave34@gmail.com"
            msg['To'] = email

            msg.set_content(f"""
Hi {student_name},

Here is your performance feedback:

{feedback}

Please find your detailed report attached.

Regards,
Training Team
            """)

            msg.add_attachment(
                pdf,
                maintype='application',
                subtype='pdf',
                filename=f"{student_id}_report.pdf"
            )

            with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
                smtp.login("chetanavasave34@gmail.com", "wbtl sblk itkc gohr")
                smtp.send_message(msg)

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)