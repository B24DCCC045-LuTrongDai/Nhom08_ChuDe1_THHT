import os
from datetime import datetime
from flask import Flask, jsonify, request
from dotenv import load_dotenv
from database import get_connection

load_dotenv()

app = Flask(__name__)


def format_student(row):
    if not row:
        return None
    data = dict(row)
    if isinstance(data.get("updated_at"), datetime):
        data["updated_at"] = data["updated_at"].strftime("%Y-%m-%d %H:%M:%S")
    return data


def is_valid_email(email):
    return isinstance(email, str) and "@" in email and "." in email.split("@")[-1] and len(email.strip()) >= 5


@app.route("/students", methods=["GET"])
def get_students():
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT student_id, full_name, email, phone, class_name, updated_at FROM students ORDER BY student_id")
            rows = cursor.fetchall()
        return jsonify([format_student(r) for r in rows]), 200
    finally:
        conn.close()


@app.route("/students/<student_id>", methods=["GET"])
def get_student(student_id):
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT student_id, full_name, email, phone, class_name, updated_at FROM students WHERE student_id = %s",
                (student_id,),
            )
            row = cursor.fetchone()
        if not row:
            return jsonify({"error": f"Khong tim thay sinh vien {student_id}"}), 404
        return jsonify(format_student(row)), 200
    finally:
        conn.close()


@app.route("/students/<student_id>", methods=["PUT"])
def update_student(student_id):
    payload = request.get_json(silent=True)
    if not payload or not isinstance(payload, dict):
        return jsonify({"error": "Du lieu JSON khong hop le"}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM students WHERE student_id = %s", (student_id,))
            existing = cursor.fetchone()
            if not existing:
                return jsonify({"error": f"Khong tim thay sinh vien {student_id}"}), 404

            full_name = payload.get("full_name", existing["full_name"])
            email = payload.get("email", existing["email"])
            phone = payload.get("phone", existing["phone"])
            class_name = payload.get("class_name", existing["class_name"])

            if not isinstance(full_name, str) or not full_name.strip():
                return jsonify({"error": "full_name khong duoc de trong"}), 400
            if not is_valid_email(email):
                return jsonify({"error": "email khong dung dinh dang"}), 400
            if not isinstance(class_name, str) or not class_name.strip():
                return jsonify({"error": "class_name khong duoc de trong"}), 400

            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute(
                """
                UPDATE students
                SET full_name = %s, email = %s, phone = %s, class_name = %s, updated_at = %s
                WHERE student_id = %s
                """,
                (full_name.strip(), email.strip(), phone, class_name.strip(), now_str, student_id),
            )
        conn.commit()

        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM students WHERE student_id = %s", (student_id,))
            updated = cursor.fetchone()
        return jsonify(format_student(updated)), 200
    finally:
        conn.close()


if __name__ == "__main__":
    port = int(os.getenv("ACADEMIC_PORT", 5001))
    app.run(host="0.0.0.0", port=port, debug=False)