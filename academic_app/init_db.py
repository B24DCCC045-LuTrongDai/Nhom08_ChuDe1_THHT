import csv
import os
from pathlib import Path
from dotenv import load_dotenv
from database import get_server_connection, get_connection

load_dotenv()

DB_NAME = os.getenv("ACADEMIC_DB", "academic_db")
CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "academic_seed.csv"

def init_academic_db():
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
                CREATE TABLE IF NOT EXISTS students (
                    student_id VARCHAR(20) PRIMARY KEY,
                    full_name VARCHAR(100) NOT NULL,
                    email VARCHAR(100) NOT NULL,
                    phone VARCHAR(20),
                    class_name VARCHAR(50) NOT NULL,
                    updated_at DATETIME NOT NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            cursor.execute("TRUNCATE TABLE students")
            with open(CSV_PATH, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                sql = """
                    INSERT INTO students (student_id, full_name, email, phone, class_name, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """
                rows = [
                    (
                        row["student_id"],
                        row["full_name"],
                        row["email"],
                        row["phone"],
                        row["class_name"],
                        row["updated_at"],
                    )
                    for row in reader
                ]
                cursor.executemany(sql, rows)
        conn.commit()
        print(f"Khoi tao thanh cong {DB_NAME}.students voi {len(rows)} sinh vien.")
    finally:
        conn.close()

if __name__ == "__main__":
    init_academic_db()