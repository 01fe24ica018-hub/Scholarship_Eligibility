"""
SCHOLARSHIP ELIGIBILITY CHECK REGISTER
ENGINE 2: DATABASE CONNECTION MODULE

Supports both SQLite (default, built-in Python sqlite3) and MySQL
(via mysql-connector-python or pymysql when DB_BACKEND=mysql),
matching SRS Section 3.2 ("Database: SQLite or MySQL").
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

DEFAULT_SQLITE_PATH = Path(__file__).resolve().parent.parent / "scholarship.db"


class DatabaseConfig:
    """Configuration values loaded from environment variables or defaults."""

    def __init__(
        self,
        backend: str | None = None,
        sqlite_path: str | Path | None = None,
        mysql_host: str | None = None,
        mysql_port: int | None = None,
        mysql_user: str | None = None,
        mysql_password: str | None = None,
        mysql_database: str | None = None,
    ) -> None:
        self.backend = (backend or os.getenv("DB_BACKEND", "sqlite")).strip().lower()
        self.sqlite_path = Path(
            sqlite_path or os.getenv("SQLITE_DB_PATH", str(DEFAULT_SQLITE_PATH))
        )
        self.mysql_host = mysql_host or os.getenv("MYSQL_HOST", "localhost")
        self.mysql_port = int(mysql_port or os.getenv("MYSQL_PORT", "3306"))
        self.mysql_user = mysql_user or os.getenv("MYSQL_USER", "root")
        self.mysql_password = (
            mysql_password if mysql_password is not None else os.getenv("MYSQL_PASSWORD", "")
        )
        self.mysql_database = mysql_database or os.getenv("MYSQL_DATABASE", "scholarship_db")


def _is_sqlite(conn: Any) -> bool:
    return isinstance(conn, sqlite3.Connection)


def _adapt_sql(conn: Any, sql: str) -> str:
    """Convert '?' placeholders to '%s' when executing against a MySQL connection."""
    if _is_sqlite(conn):
        return sql
    return sql.replace("?", "%s")


def get_connection(config: DatabaseConfig | None = None, auto_init_sqlite: bool = True) -> Any:
    """Create and return a database connection for the configured backend."""
    cfg = config or DatabaseConfig()

    if cfg.backend == "sqlite":
        cfg.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(cfg.sqlite_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        if auto_init_sqlite:
            init_sqlite_db(conn, seed=True)
        return conn

    if cfg.backend == "mysql":
        try:
            import mysql.connector  # type: ignore

            return mysql.connector.connect(
                host=cfg.mysql_host,
                port=cfg.mysql_port,
                user=cfg.mysql_user,
                password=cfg.mysql_password,
                database=cfg.mysql_database,
            )
        except ImportError:
            try:
                import pymysql  # type: ignore
                import pymysql.cursors  # type: ignore

                return pymysql.connect(
                    host=cfg.mysql_host,
                    port=cfg.mysql_port,
                    user=cfg.mysql_user,
                    password=cfg.mysql_password,
                    database=cfg.mysql_database,
                    cursorclass=pymysql.cursors.DictCursor,
                )
            except ImportError as exc:
                raise ImportError(
                    "MySQL backend requested, but neither 'mysql-connector-python' "
                    "nor 'pymysql' is installed. Install one or use DB_BACKEND=sqlite."
                ) from exc

    raise ValueError(f"Unsupported DB_BACKEND '{cfg.backend}'. Use 'sqlite' or 'mysql'.")


@contextmanager
def db_session(config: DatabaseConfig | None = None) -> Iterator[Any]:
    """Context manager that opens, commits/rolls back, and closes a DB connection."""
    conn = get_connection(config=config)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _row_to_dict(cursor: Any, row: Any) -> dict[str, Any]:
    if row is None:
        return {}
    if isinstance(row, dict):
        return dict(row)
    if isinstance(row, sqlite3.Row):
        return {key: row[key] for key in row.keys()}
    columns = [col[0] for col in cursor.description]
    return dict(zip(columns, row))


def query_all(conn: Any, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    """Execute a SELECT query and return all rows as a list of dicts."""
    adapted = _adapt_sql(conn, sql)
    if _is_sqlite(conn):
        cur = conn.execute(adapted, params)
        rows = cur.fetchall()
        return [_row_to_dict(cur, r) for r in rows]

    cur = _get_mysql_cursor(conn)
    try:
        cur.execute(adapted, params)
        rows = cur.fetchall()
        return [_row_to_dict(cur, r) for r in rows]
    finally:
        cur.close()


def query_one(conn: Any, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    """Execute a SELECT query and return a single row dict or None."""
    adapted = _adapt_sql(conn, sql)
    if _is_sqlite(conn):
        cur = conn.execute(adapted, params)
        row = cur.fetchone()
        return _row_to_dict(cur, row) if row is not None else None

    cur = _get_mysql_cursor(conn)
    try:
        cur.execute(adapted, params)
        row = cur.fetchone()
        return _row_to_dict(cur, row) if row is not None else None
    finally:
        cur.close()


def execute_write(
    conn: Any, sql: str, params: tuple[Any, ...] = (), commit: bool = True
) -> int:
    """Execute an INSERT, UPDATE, or DELETE statement and return lastrowid or rowcount."""
    adapted = _adapt_sql(conn, sql)
    if _is_sqlite(conn):
        cur = conn.execute(adapted, params)
        if commit:
            conn.commit()
        return cur.lastrowid if sql.lstrip().upper().startswith("INSERT") else cur.rowcount

    cur = conn.cursor()
    try:
        cur.execute(adapted, params)
        if commit:
            conn.commit()
        return cur.lastrowid if sql.lstrip().upper().startswith("INSERT") else cur.rowcount
    finally:
        cur.close()


def _get_mysql_cursor(conn: Any) -> Any:
    """Return a dict-capable cursor across mysql-connector-python and pymysql."""
    try:
        return conn.cursor(dictionary=True)
    except TypeError:
        return conn.cursor()


def init_sqlite_db(conn: sqlite3.Connection, seed: bool = True) -> None:
    """Initialize SQLite tables matching Engine1_DBMS/schema.sql and seed sample data."""
    conn.execute("PRAGMA foreign_keys = ON;")

    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'staff',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT chk_user_role CHECK (role IN ('admin', 'staff'))
        );

        CREATE TABLE IF NOT EXISTS students (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            usn TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            email TEXT UNIQUE NULL,
            phone TEXT NULL,
            course TEXT NULL,
            semester INTEGER NULL,
            marks REAL NULL,
            percentage REAL NULL,
            cgpa REAL NULL,
            category TEXT NULL,
            annual_income REAL NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT chk_student_semester CHECK (semester IS NULL OR (semester BETWEEN 1 AND 12)),
            CONSTRAINT chk_student_marks CHECK (marks IS NULL OR marks >= 0),
            CONSTRAINT chk_student_percentage CHECK (percentage IS NULL OR (percentage BETWEEN 0 AND 100)),
            CONSTRAINT chk_student_cgpa CHECK (cgpa IS NULL OR (cgpa BETWEEN 0 AND 10)),
            CONSTRAINT chk_student_income CHECK (annual_income IS NULL OR annual_income >= 0)
        );

        CREATE TABLE IF NOT EXISTS scholarships (
            scholarship_id INTEGER PRIMARY KEY AUTOINCREMENT,
            scholarship_name TEXT UNIQUE NOT NULL,
            description TEXT NULL,
            min_marks REAL NULL,
            min_percentage REAL NULL,
            min_cgpa REAL NULL,
            max_annual_income REAL NULL,
            eligible_categories TEXT NULL DEFAULT 'ALL',
            eligible_courses TEXT NULL DEFAULT 'ALL',
            min_semester INTEGER NULL,
            max_semester INTEGER NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT chk_sch_min_marks CHECK (min_marks IS NULL OR min_marks >= 0),
            CONSTRAINT chk_sch_min_percentage CHECK (min_percentage IS NULL OR (min_percentage BETWEEN 0 AND 100)),
            CONSTRAINT chk_sch_min_cgpa CHECK (min_cgpa IS NULL OR (min_cgpa BETWEEN 0 AND 10)),
            CONSTRAINT chk_sch_max_income CHECK (max_annual_income IS NULL OR max_annual_income >= 0),
            CONSTRAINT chk_sch_min_semester CHECK (min_semester IS NULL OR (min_semester BETWEEN 1 AND 12)),
            CONSTRAINT chk_sch_max_semester CHECK (max_semester IS NULL OR (max_semester BETWEEN 1 AND 12)),
            CONSTRAINT chk_sch_semester_range CHECK (min_semester IS NULL OR max_semester IS NULL OR min_semester <= max_semester)
        );

        CREATE TABLE IF NOT EXISTS eligibility_checks (
            check_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            scholarship_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            satisfied_criteria TEXT NULL,
            unmet_criteria TEXT NULL,
            missing_fields TEXT NULL,
            checked_by INTEGER NULL,
            checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT uq_student_scholarship UNIQUE (student_id, scholarship_id),
            CONSTRAINT chk_eligibility_status CHECK (status IN ('Eligible', 'Not Eligible', 'Incomplete Information')),
            CONSTRAINT fk_check_student FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE ON UPDATE CASCADE,
            CONSTRAINT fk_check_scholarship FOREIGN KEY (scholarship_id) REFERENCES scholarships(scholarship_id) ON DELETE CASCADE ON UPDATE CASCADE,
            CONSTRAINT fk_check_user FOREIGN KEY (checked_by) REFERENCES users(user_id) ON DELETE SET NULL ON UPDATE CASCADE
        );
        """
    )

    if seed:
        _seed_sqlite_data(conn)
    conn.commit()


def _seed_sqlite_data(conn: sqlite3.Connection) -> None:
    """Insert initial sample records only if the tables are empty."""
    user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count == 0:
        conn.executemany(
            "INSERT OR IGNORE INTO users (username, full_name, email, password_hash, role) VALUES (?, ?, ?, ?, ?)",
            [
                (
                    "admin",
                    "System Administrator",
                    "admin@kle.edu",
                    "pbkdf2_sha256$100000$scholarship_salt$191bf3c7de6893b98c5328ead60a2cae4e971b07bcde4425fb2244731fb09264",
                    "admin",
                ),
                (
                    "staff1",
                    "College Staff",
                    "staff@kle.edu",
                    "pbkdf2_sha256$100000$scholarship_salt$ffbe7636381dc7933c1b7a6780d24a5abb174221b6c46476dfa37c078121c05e",
                    "staff",
                ),
            ],
        )

    student_count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    if student_count == 0:
        conn.executemany(
            """
            INSERT OR IGNORE INTO students
            (usn, name, email, phone, course, semester, marks, percentage, cgpa, category, annual_income)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("01FE24ICA001", "Rahul", "rahul@gmail.com", "9876543210", "BCA", 5, 510.0, 85.0, 8.6, "OBC", 150000.0),
                ("01FE24ICA002", "Priya", "priya@gmail.com", "9876543211", "BTech", 5, 540.0, 90.0, 9.1, "SC", 200000.0),
                ("01FE24ICA003", "Amit", "amit@gmail.com", "9876543212", "BCom", 3, 390.0, 65.0, 6.8, "General", 500000.0),
                ("01FE24ICA004", "Sneha", "sneha@gmail.com", "9876543213", "BCA", 5, 450.0, 75.0, 7.8, "SC", 100000.0),
                ("01FE24ICA005", "Arun", "arun@gmail.com", "9876543214", "BCom", 3, 330.0, 55.0, 5.9, "General", 400000.0),
                ("01FE24ICA006", "Kavya", "kavya@gmail.com", None, "BCA", 5, 480.0, 80.0, None, "OBC", None),
            ],
        )

    scholarship_count = conn.execute("SELECT COUNT(*) FROM scholarships").fetchone()[0]
    if scholarship_count == 0:
        conn.executemany(
            """
            INSERT OR IGNORE INTO scholarships
            (scholarship_name, description, min_marks, min_percentage, min_cgpa, max_annual_income, eligible_categories, eligible_courses, min_semester, max_semester)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    "Post-Matric SC/ST Scholarship",
                    "State support for SC and ST students with family income within limit.",
                    300.0,
                    50.0,
                    5.5,
                    250000.0,
                    "SC,ST",
                    "ALL",
                    1,
                    8,
                ),
                (
                    "OBC Vidyasiri Scholarship",
                    "Financial assistance for eligible OBC students pursuing degree courses.",
                    360.0,
                    60.0,
                    6.0,
                    200000.0,
                    "OBC",
                    "BCA,BTech,BCom",
                    1,
                    8,
                ),
                (
                    "Tech Merit Excellence Award",
                    "Merit scholarship for high-performing BCA and BTech students.",
                    480.0,
                    80.0,
                    8.0,
                    300000.0,
                    "ALL",
                    "BCA,BTech",
                    3,
                    6,
                ),
            ],
        )
