import json
import os
from contextlib import contextmanager

import mysql.connector
from dotenv import load_dotenv
from mysql.connector import errorcode

from auth import DUMMY_PASSWORD_HASH, normalize_email, verify_password

load_dotenv()


def _config(include_database=True):
    config = {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
    }
    if include_database:
        config["database"] = os.getenv("MYSQL_DATABASE", "markmax_db")
    return config


@contextmanager
def get_connection():
    connection = mysql.connector.connect(**_config())
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    """Create the database (if the account may) and all tables. Safe to call on every start."""
    name = os.getenv("MYSQL_DATABASE", "markmax_db")
    try:
        root = mysql.connector.connect(**_config(include_database=False))
        cur = root.cursor()
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        root.commit(); cur.close(); root.close()
    except mysql.connector.Error:
        pass   # no permission to create it; schema.sql must have been run already
    statements = [
        """CREATE TABLE IF NOT EXISTS students (
            student_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            student_name VARCHAR(120) NOT NULL,
            email VARCHAR(190) NULL UNIQUE,
            password_hash VARCHAR(255) NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS assignments (
            assignment_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            student_id BIGINT NOT NULL,
            name VARCHAR(255) NOT NULL,
            course VARCHAR(160) NOT NULL,
            deadline DATE NOT NULL,
            weight DECIMAL(8,2) NOT NULL,
            task_type VARCHAR(80) NOT NULL,
            estimated_hours DECIMAL(8,2) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
        )""",
        """CREATE TABLE IF NOT EXISTS task_history (
            history_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            student_id BIGINT NOT NULL,
            course VARCHAR(160) NULL,
            task_type VARCHAR(80) NOT NULL,
            estimated_hours DECIMAL(8,2) NOT NULL,
            actual_hours DECIMAL(8,2) NOT NULL,
            completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
            INDEX idx_history_student_type (student_id, task_type)
        )""",
        """CREATE TABLE IF NOT EXISTS availability (
            availability_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            student_id BIGINT NOT NULL,
            available_date DATE NOT NULL,
            free_hours DECIMAL(6,2) NOT NULL,
            UNIQUE KEY uq_student_day (student_id, available_date),
            FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
        )""",
        """CREATE TABLE IF NOT EXISTS planning_runs (
            run_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            student_id BIGINT NOT NULL,
            status VARCHAR(30) NOT NULL,
            scheduler_rounds INT NOT NULL DEFAULT 0,
            plan_json LONGTEXT NULL,
            critic_notes TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
        )""",
        """CREATE TABLE IF NOT EXISTS plan_items (
            plan_item_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            run_id BIGINT NOT NULL,
            assignment_name VARCHAR(255) NOT NULL,
            scheduled_date DATE NOT NULL,
            allocated_hours DECIMAL(8,2) NOT NULL,
            FOREIGN KEY (run_id) REFERENCES planning_runs(run_id) ON DELETE CASCADE
        )""",
        """CREATE TABLE IF NOT EXISTS critic_reviews (
            review_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            run_id BIGINT NOT NULL,
            round_number INT NOT NULL,
            approved BOOLEAN NOT NULL,
            reasons TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (run_id) REFERENCES planning_runs(run_id) ON DELETE CASCADE
        )""",
    ]
    with get_connection() as conn:
        cur = conn.cursor()
        for statement in statements:
            cur.execute(statement)
        cur.execute("SHOW COLUMNS FROM students LIKE 'password_hash'")
        if not cur.fetchone():
            cur.execute("ALTER TABLE students ADD COLUMN password_hash VARCHAR(255) NULL")
        cur.close()


def get_or_create_student(name="Student", email=None):
    with get_connection() as conn:
        cur = conn.cursor(dictionary=True)
        if email:
            cur.execute("SELECT student_id FROM students WHERE email=%s", (email,))
            row = cur.fetchone()
            if row:
                cur.close()
                return row["student_id"]
            cur.execute(
                "INSERT INTO students(student_name,email) VALUES(%s,%s)",
                (name, email),
            )
        else:
            cur.execute("SELECT student_id FROM students WHERE student_name=%s AND email IS NULL", (name,))
            row = cur.fetchone()
            if row:
                cur.close()
                return row["student_id"]
            cur.execute("INSERT INTO students(student_name) VALUES(%s)", (name,))
        student_id = cur.lastrowid
        cur.close()
        return student_id


def create_student_account(name, email, password_hash):
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO students(student_name,email,password_hash) VALUES(%s,%s,%s)",
                (name.strip(), normalize_email(email), password_hash),
            )
            student_id = cur.lastrowid
            cur.close()
            return student_id
    except mysql.connector.IntegrityError as exc:
        if exc.errno == errorcode.ER_DUP_ENTRY:
            return None
        raise


def authenticate_student(email, password):
    with get_connection() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            "SELECT student_id,student_name,password_hash FROM students WHERE email=%s",
            (normalize_email(email),),
        )
        student = cur.fetchone()
        cur.close()

    if student is None:
        verify_password(password, DUMMY_PASSWORD_HASH)
        return None
    stored_hash = student["password_hash"] or DUMMY_PASSWORD_HASH
    if not verify_password(password, stored_hash) or not student["password_hash"]:
        return None
    return {"student_id": student["student_id"], "student_name": student["student_name"]}


def add_assignment(student_id, task):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO assignments
            (student_id,name,course,deadline,weight,task_type,estimated_hours)
            VALUES(%s,%s,%s,%s,%s,%s,%s)""",
            (
                student_id, task["name"], task.get("course", "General"),
                task["deadline"], task["weight"], task.get("task_type", "Other"),
                task["estimated_hours"],
            ),
        )
        new_id = cur.lastrowid
        cur.close()
        return new_id


def list_assignments(student_id):
    with get_connection() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """SELECT assignment_id, name, course, deadline, weight, task_type,
                      estimated_hours
               FROM assignments WHERE student_id=%s ORDER BY deadline""",
            (student_id,),
        )
        rows = cur.fetchall()
        cur.close()
        for row in rows:
            row["deadline"] = row["deadline"].isoformat()
            row["weight"] = float(row["weight"])
            row["estimated_hours"] = float(row["estimated_hours"])
        return rows


def delete_assignment(student_id, assignment_id):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM assignments WHERE student_id=%s AND assignment_id=%s",
            (student_id, assignment_id),
        )
        deleted = cur.rowcount
        cur.close()
        return deleted


def history_ratio(student_id, task_type):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """SELECT COALESCE(SUM(actual_hours),0),
                      COALESCE(SUM(estimated_hours),0), COUNT(*)
               FROM task_history
               WHERE student_id=%s AND LOWER(task_type)=LOWER(%s)""",
            (student_id, task_type),
        )
        actual, estimated, count = cur.fetchone()
        cur.close()
    if not count or not estimated:
        return 1.0
    return round(float(actual) / float(estimated), 4)


def add_history(student_id, course, task_type, estimated_hours, actual_hours):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO task_history
            (student_id,course,task_type,estimated_hours,actual_hours)
            VALUES(%s,%s,%s,%s,%s)""",
            (student_id, course, task_type, estimated_hours, actual_hours),
        )
        cur.close()


def save_availability(student_id, day, free_hours):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO availability(student_id,available_date,free_hours)
               VALUES(%s,%s,%s)
               ON DUPLICATE KEY UPDATE free_hours=VALUES(free_hours)""",
            (student_id, day, free_hours),
        )
        cur.close()


def get_availability(student_id, start_date=None, end_date=None):
    query = "SELECT available_date, free_hours FROM availability WHERE student_id=%s"
    params = [student_id]
    if start_date:
        query += " AND available_date >= %s"
        params.append(start_date)
    if end_date:
        query += " AND available_date <= %s"
        params.append(end_date)
    query += " ORDER BY available_date"
    with get_connection() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(query, tuple(params))
        rows = cur.fetchall()
        cur.close()
    return {row["available_date"].isoformat(): float(row["free_hours"]) for row in rows}


def save_planning_run(student_id, status, rounds, plan, notes):
    plan_json = json.dumps(plan, default=str)
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO planning_runs
            (student_id,status,scheduler_rounds,plan_json,critic_notes)
            VALUES(%s,%s,%s,%s,%s)""",
            (student_id, status, rounds, plan_json, notes),
        )
        run_id = cur.lastrowid
        for item in plan:
            cur.execute(
                """INSERT INTO plan_items
                (run_id,assignment_name,scheduled_date,allocated_hours)
                VALUES(%s,%s,%s,%s)""",
                (run_id, item["assignment_name"], item["date"], item["hours"]),
            )
        cur.close()
        return run_id


def save_reviews(run_id, reviews):
    for review in reviews:
        save_critic_review(run_id, review["round"], review["approved"], review["reasons"])


def save_critic_review(run_id, round_number, approved, reasons):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO critic_reviews(run_id,round_number,approved,reasons)
               VALUES(%s,%s,%s,%s)""",
            (run_id, round_number, approved, "\n".join(reasons)),
        )
        cur.close()


def recent_runs(student_id, limit=10):
    with get_connection() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """SELECT run_id,status,scheduler_rounds,critic_notes,created_at
               FROM planning_runs WHERE student_id=%s
               ORDER BY created_at DESC LIMIT %s""",
            (student_id, limit),
        )
        rows = cur.fetchall()
        cur.close()
    return rows
