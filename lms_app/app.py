import os
import time
from datetime import datetime
from flask import Flask, jsonify, request
from dotenv import load_dotenv
from database import get_connection

load_dotenv()

app = Flask(__name__)


def format_lms_user(row):
    if not row:
        return None
    data = dict(row)
    if isinstance(data.get("last_login"), datetime):
        data["last_login"] = data["last_login"].strftime("%Y-%m-%d %H:%M:%S")
    return data


def is_valid_email(email):
    return isinstance(email, str) and "@" in email and "." in email.split("@")[-1] and len(email.strip()) >= 5


@app.before_request
def simulate_faults():
    delay = float(os.getenv("LMS_DELAY_SECONDS", 0))
    if delay > 0:
        time.sleep(delay)
    if os.getenv("LMS_SIMULATE_500", "false").lower() == "true":
        return jsonify({"error": "LMS Internal Server Error (Simulated)"}), 500


@app.route("/students/<student_id>", methods=["GET"])
def get_student(student_id):
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT student_id, full_name, email, class_name, last_login, course_count FROM lms_users WHERE student_id = %s",
                (student_id,),
            )
            row = cursor.fetchone()
        if not row:
            return jsonify({"error": f"Khong tim thay sinh vien {student_id} tren LMS"}), 404
        return jsonify(format_lms_user(row)), 200
    finally:
        conn.close()


@app.route("/students", methods=["POST"])
def create_student():
    payload = request.get_json(silent=True)
    if not payload or not isinstance(payload, dict):
        return jsonify({"error": "Du lieu JSON khong hop le"}), 400

    student_id = payload.get("student_id")
    full_name = payload.get("full_name")
    email = payload.get("email")
    class_name = payload.get("class_name")

    if not isinstance(student_id, str) or not student_id.strip():
        return jsonify({"error": "Thieu student_id"}), 400
    if not isinstance(full_name, str) or not full_name.strip():
        return jsonify({"error": "Thieu full_name"}), 400
    if not is_valid_email(email):
        return jsonify({"error": "email khong hop le"}), 400
    if not isinstance(class_name, str) or not class_name.strip():
        return jsonify({"error": "Thieu class_name"}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT student_id FROM lms_users WHERE student_id = %s", (student_id.strip(),))
            if cursor.fetchone():
                return jsonify({"error": f"Sinh vien {student_id} da ton tai tren LMS"}), 400

            cursor.execute(
                """
                INSERT INTO lms_users (student_id, full_name, email, class_name, last_login, course_count)
                VALUES (%s, %s, %s, %s, NULL, 0)
                """,
                (student_id.strip(), full_name.strip(), email.strip(), class_name.strip()),
            )
        conn.commit()

        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM lms_users WHERE student_id = %s", (student_id.strip(),))
            created = cursor.fetchone()
        return jsonify(format_lms_user(created)), 201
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
            cursor.execute("SELECT * FROM lms_users WHERE student_id = %s", (student_id,))
            existing = cursor.fetchone()
            if not existing:
                return jsonify({"error": f"Khong tim thay sinh vien {student_id} tren LMS"}), 404

            full_name = payload.get("full_name", existing["full_name"])
            email = payload.get("email", existing["email"])
            class_name = payload.get("class_name", existing["class_name"])

            if not isinstance(full_name, str) or not full_name.strip():
                return jsonify({"error": "full_name khong duoc de trong"}), 400
            if not is_valid_email(email):
                return jsonify({"error": "email khong dung dinh dang"}), 400
            if not isinstance(class_name, str) or not class_name.strip():
                return jsonify({"error": "class_name khong duoc de trong"}), 400

            cursor.execute(
                """
                UPDATE lms_users
                SET full_name = %s, email = %s, class_name = %s
                WHERE student_id = %s
                """,
                (full_name.strip(), email.strip(), class_name.strip(), student_id),
            )
        conn.commit()

        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM lms_users WHERE student_id = %s", (student_id,))
            updated = cursor.fetchone()
        return jsonify(format_lms_user(updated)), 200
    finally:
        conn.close()


if __name__ == "__main__":
    port = int(os.getenv("LMS_PORT", 5002))
    app.run(host="0.0.0.0", port=port, debug=False)