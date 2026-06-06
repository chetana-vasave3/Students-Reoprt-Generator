from flask import Flask, render_template, request, redirect, make_response,url_for
import mysql.connector
import smtplib
from email.message import EmailMessage
import pdfkit
import threading
import time
from datetime import date, datetime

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


# ----------------show students
# ---------------- VIEW STUDENTS ----------------
@app.route("/students")
def view_students():

    cursor.execute("""
        SELECT student_id, student_name, contact_no, email, course, batch_name
        FROM students
    """)
    students = cursor.fetchall()

    return render_template("show_students.html", students=students)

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

        # Safe conversion
        try:
            test_marks = float(request.form.get("test_marks") or 0)
        except:
            test_marks = 0

        try:
            tech_marks = float(request.form.get("Technical_mock_marks") or 0)
        except:
            tech_marks = 0

        try:
            hr_marks = float(request.form.get("HR_mock_marks") or 0)
        except:
            hr_marks = 0

        try:
            attendance = float(request.form.get("attendance_percentage") or 0)
        except:
            attendance = 0

        project_marks = request.form.get("Project_mock_marks") or "NA"

        # Calculate total from Technical + HR
        total_marks = tech_marks + hr_marks

        cursor.execute("""
            INSERT INTO assessments (
                student_id,
                test_module,
                test_date,
                test_marks,
                mock_attendance,
                Technical_mock_marks,
                HR_mock_marks,
                Project_mock_marks,
                total_marks,
                technical_feedback,
                hr_feedback,
                attendance_percentage
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            request.form.get("student_id"),
            request.form.get("test_module"),
            request.form.get("test_date"),
            test_marks,
            request.form.get("mock_attendance"),
            tech_marks,
            hr_marks,
            project_marks,
            total_marks,
            request.form.get("technical_feedback"),
            request.form.get("hr_feedback"),
            attendance
        ))

        db.commit()

        return redirect(
            url_for(
                "report",
                student_id=request.form.get("student_id")
            )
        )

    return render_template(
        "assessment.html",
        today=datetime.now().strftime("%Y-%m-%d")
    )

# ---------------- REPORT ----------------
@app.route("/report/<student_id>")
def report(student_id):

    cursor.execute("""
        SELECT * FROM assessments
        WHERE student_id = %s
    """, (student_id,))
    data = cursor.fetchall()

    cursor.execute("""
        SELECT student_name
        FROM students
        WHERE student_id = %s
    """, (student_id,))
    result = cursor.fetchone()

    student_name = result[0] if result else ""

    # Average Attendance
    attendance_values = []

    for row in data:
        try:
            attendance_values.append(float(row[12] or 0))
        except:
            pass

    avg_attendance = round(
        sum(attendance_values) / len(attendance_values), 2
    ) if attendance_values else 0

    # Overall Marks (Without Project)
    overall_marks = []

    for row in data:

    
        tech_marks = float(row[8] or 0)
        hr_marks = float(row[7] or 0)

        overall_marks.append(
             tech_marks + hr_marks
        )

    avg_marks = round(
        sum(overall_marks) / len(overall_marks), 2
    ) if overall_marks else 0

    return render_template(
        "report.html",
        data=data,
        student_id=student_id,
        student_name=student_name,
        attendance=avg_attendance,
        avg_marks=avg_marks,
        is_pdf=False
    )

@app.route("/view_report", methods=["GET", "POST"])
def view_report():

    # Fetch all students for dropdown
    cursor.execute("SELECT student_id, student_name FROM students")
    students = cursor.fetchall()

    data = None
    student_name = None
    student_id = None

    if request.method == "POST":
        student_id = request.form.get("student_id")

        # Get report data
        cursor.execute("SELECT * FROM assessments WHERE student_id = %s", (student_id,))
        data = cursor.fetchall()

        # Get student name
        cursor.execute("SELECT student_name FROM students WHERE student_id = %s", (student_id,))
        result = cursor.fetchone()
        student_name = result[0] if result else ""

    return render_template(
        "view_report.html",
        students=students,
        data=data,
        student_name=student_name,
        student_id=student_id,
        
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
    attendance = data[-1][12] if data else 0  # latest attendance from assessments
    avg_marks = round(
    sum((row[8] or 0) + (row[7] or 0)
        for row in data) / len(data),
    2
) if data else 0

    html = render_template(
        "report.html",
        data=data,
        student_id=student_id,
        student_name=student_name,
        attendance=attendance,
        is_pdf=True,
         avg_marks=avg_marks,
    )

    pdf = pdfkit.from_string(
        html,
        False,
        configuration=config,
        options={"enable-local-file-access": ""}
    )

    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'{student_name}-{student_id}_report.pdf'

    return response

# ---------------- SEND ALL REPORTS ----------------
# def generate_smart_feedback(data, attendance):

#     final_feedback = ""

#     # ✅ SAFE CONVERSION (very important)
#     try:
#         attendance = int(data[-1][13] or 0)
#     except:
#         attendance = 0
    

#     # for row in data:

#     #     module = row[2] or "Module"
#     #     date = row[3].strftime('%d-%m-%Y') if row[3] else "N/A"

#     #     # ✅ SAFE MARKS HANDLING
#     #     try:
#     #         tech = int(row[8] or 0)
#     #     except:
#     #         tech = 0

#     #     try:
#     #         hr = int(row[9] or 0)
#     #     except:
#     #         hr = 0
        

#         # ---------------- TECH ----------------
#         # if 0< tech < 2:
#         #     tech_feedback = "Your technical performance needs improvement.Focus more on regular practice, concept clarity, and improving problem-solving skills."
#         # elif 2 <= tech <= 5:
#         #     tech_feedback = "Your technical performance is good. You have a fair understanding of concepts and are showing steady progress.Continue practicing consistently to improve further."
#         # elif tech == 0:
#         #     tech_feedback = "No technical interview was attempted."
#         # else:
#         #     tech_feedback = "Your technical performance is very good. You demonstrated strong understanding, confidence, and analytical ability.Keep maintaining the same consistency and dedication."

#         # # ---------------- HR ----------------
#         # if 0<hr < 2:
#         #     hr_feedback =  "Your communication skills need improvement.Focus on improving confidence, spoken English, and interview communication."
#         # elif 2 <= hr <= 5:
#         #     hr_feedback = "Your communication skills are good. You are able to communicate your thoughts clearly and are showing good progress."
#         # elif hr == 0:
#         #     hr_feedback = "No HR interview was attempted."
#         # else:
#         #     hr_feedback = "Your communication skills are very good. You communicated confidently and expressed your ideas clearly and professionally."
#         # # ---------------- Overall ----------------
        
# #         # ---------------- APPEND ----------------
# #         final_feedback += f"""
# # 📅 Date: {date} | Module: {module}

# # Technical: {tech}/25 → {tech_feedback}
# # HR: {hr}/25 → {hr_feedback}

# # -----------------------------------------
# # """
     
#     # ✅ ATTENDANCE SECTION
#     final_feedback += f"\n📊 Attendance: {attendance}%\n"

#     # ✅ WARNING
#     if attendance < 85:
#         final_feedback += """
# ⚠️ Warning:
# Your attendance is below 85%. Please improve your attendance to remain eligible for placements.
# """

#     # ✅ FINAL SUGGESTION
#     final_feedback += """

# Overall Suggestion:
# Focus on consistency. Improve both technical and communication skills to become placement ready.
# """

#     return final_feedback

def generate_smart_feedback(data, attendance):

    final_feedback = ""

    try:
        attendance = int(data[-1][13] or 0)
    except:
        attendance = 0

    for row in data:

        module = row[2] or "Module"
        date = row[3].strftime('%d-%m-%Y') if row[3] else "N/A"
         # ✅ SAFE MARKS HANDLING
        try:
            tech = int(row[8] or 0)
        except:
            tech = 0

        try:
            hr = int(row[9] or 0)
        except:
            hr = 0

        tech_feedback = row[11] or "No technical feedback available."
        hr_feedback = row[12] or "No HR feedback available."

        final_feedback += f"""
📅 Date: {date} | Module: {module}

Technical: {tech}/25 → {tech_feedback}
HR: {hr}/25 → {hr_feedback}

-----------------------------------------
"""

    final_feedback += f"\n📊 Class Attendance: {attendance}%\n"

    if attendance < 85:
        final_feedback += """
⚠️ Warning:
Your class attendance is below 85%. Please improve your attendance to remain eligible for placements.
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

    time.sleep(10)  # delay (10 seconds)

    with app.app_context():

        cursor.execute("""
            SELECT student_id, email, student_name
            FROM students
            WHERE student_id IN (
                SELECT DISTINCT student_id
                FROM assessments
            )
        """)

        students = cursor.fetchall()

        for student_id, email, student_name in students:

            # ✅ Fetch only today's assessment
            cursor.execute("""
                SELECT *
                FROM assessments
                WHERE student_id = %s
                
            """, (student_id,))

            data = cursor.fetchall()

            # ✅ Skip if no assessment today
            if not data:
                continue

            # ✅ Attendance
            attendance = 0

            try:
                attendance = int(data[-1][13] or 0)
            except:
                attendance = 0
            # ✅ GENERATE FEEDBACK WITH ATTENDANCE
            feedback = generate_smart_feedback(data, attendance)

            # PDF
            html = render_template(
                "report.html",
                data=data,
                student_id=student_id,
                student_name=student_name,
                attendance=attendance if data else 0,  # latest attendance
                is_pdf=True
            )
            pdf = pdfkit.from_string(html, False, configuration=config)

            # EMAIL
            msg = EmailMessage()
            msg['Subject'] = f"Your Performance Report - {student_name} ID:{student_id}"
            msg['From'] = "chetana.speedup@gmail.com"
            msg['To'] = email

            msg.set_content(f"""
Hi {student_name},

Here is your performance feedback:

{feedback}

Please find your detailed report attached.

Regards,
Chetana Vasave,
Data Science Mentor,
Speedup Infotech.
            """)

            msg.add_attachment(
                pdf,
                maintype='application',
                subtype='pdf',
                filename=f"{student_id}4_report.pdf"
            )

            with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
                smtp.login("chetana.speedup@gmail.com", "nlfe tqej botr kewa")
                smtp.send_message(msg)



@app.route("/send_single_report", methods=["POST"])
def send_single_report():
    
    student_id = request.form.get("student_id")

    cursor.execute("""
        SELECT student_id, email, student_name
        FROM students
        WHERE student_id = %s
    """, (student_id,))
    student = cursor.fetchone()

    if not student:
        return "❌ Student not found"

    student_id, email, student_name = student

    # Get assessment data
    cursor.execute("""
        SELECT * FROM assessments WHERE student_id = %s
    """, (student_id,))
    data = cursor.fetchall()

    # Attendance
    attendance = 0
    if data:
        try:
            attendance = int(data[-1][13] or 0)
        except:
            attendance = 0

    # Feedback
    feedback = generate_smart_feedback(data, attendance)

    # PDF
    html = render_template(
        "report.html",
        data=data,
        student_id=student_id,
        student_name=student_name,
        attendance=attendance,
        is_pdf=True
    )

    pdf = pdfkit.from_string(html, False, configuration=config)

    # Email
    msg = EmailMessage()
    msg['Subject'] = f"Your Performance Report - {student_id}"
    msg['From'] = "chetana.speedup@gmail.com"
    msg['To'] = email
    cc_emails = [
        "humanresource@speedupinfotech.com",
        "rutvij.speedup@gmail.com"
    ]

    msg['Cc'] = ", ".join(cc_emails)

    msg.set_content(f"""
Hi {student_name},

Here is your performance feedback:

{feedback}

Please find your detailed report attached.

Regards,
Chetana Vasave,
Data Science Mentor,
Speedup Infotech.
    """)

    msg.add_attachment(
        pdf,
        maintype='application',
        subtype='pdf',
        filename=f"{student_id}_report.pdf"
    )

    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
        smtp.login("chetana.speedup@gmail.com", "nlfe tqej botr kewa")
        smtp.send_message(msg)

    return "✅ Email sent successfully!"
# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)
    