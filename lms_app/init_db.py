import csv
import os
from pathlib import Path
from dotenv import load_dotenv
from database import get_server_connection, get_connection

load_dotenv()

DB_NAME = os.getenv("LMS_DB", "lms_db")
CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "lms_seed.csv"

def init_lms_db():
    server_conn = get_server_connection()
    try:
        with server_conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        server_conn.commit()
    finally:
        server_conn.close()

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS lms_users (
                    student_id VARCHAR(20) PRIMARY KEY,
                    full_name VARCHAR(100) NOT NULL,
                    email VARCHAR(100) NOT NULL,
                    class_name VARCHAR(50) NOT NULL,
                    last_login DATETIME NULL,
                    course_count INT NOT NULL DEFAULT 0
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            cursor.execute("TRUNCATE TABLE lms_users")
            with open(CSV_PATH, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                sql = """
                    INSERT INTO lms_users (student_id, full_name, email, class_name, last_login, course_count)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """
                rows = [
                    (
                        row["student_id"],
                        row["full_name"],
                        row["email"],
                        row["class_name"],
                        row["last_login"] if row["last_login"] else None,
                        int(row["course_count"]),
                    )
                    for row in reader
                ]
                cursor.executemany(sql, rows)
        conn.commit()
        print(f"Khoi tao thanh cong {DB_NAME}.lms_users voi {len(rows)} sinh vien.")
    finally:
        conn.close()

if __name__ == "__main__":
    init_lms_db()