from flask import Flask, render_template, request, redirect
import mysql.connector

app = Flask(__name__)

# MySQL Connection
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="chetana",
    database="sales_db"
)
cursor = db.cursor()

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/save_sales", methods=["POST"])
def save_sales():
    sql = """
    INSERT INTO sales_telecaller
    (call_date, candidate_name, contact_no, source,
     tele_counsellor, counsellor, course, prospect_level, remark)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """
    values = (
        request.form["call_date"],
        request.form["candidate_name"],
        request.form["contact_no"],
        request.form["source"],
        request.form["tele_counsellor"],
        request.form["counsellor"],
        request.form["course"],
        request.form["prospect_level"],
        request.form["remark"]
    )

    cursor.execute(sql, values)
    db.commit()
    return "Sales Data Saved Successfully"

@app.route("/summary")
def summary():
    return render_template("summary.html")

@app.route("/save_summary", methods=["POST"])
def save_summary():
    sql = """
    INSERT INTO daily_summary
    (summary_date, emp_name, total_calls, telegram_rec, call_time, inquiries)
    VALUES (%s,%s,%s,%s,%s,%s)
    """
    values = (
        request.form["summary_date"],
        request.form["emp_name"],
        request.form["total_calls"],
        request.form["telegram_rec"],
        request.form["call_time"],
        request.form["inquiries"]
    )

    cursor.execute(sql, values)
    db.commit()
    return "Daily Summary Saved Successfully"

if __name__ == "__main__":
    app.run(debug=True)
