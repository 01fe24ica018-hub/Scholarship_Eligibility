
import sqlite3


def generate_report():

    conn = sqlite3.connect("scholarship.db")
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            COUNT(*),
            SUM(CASE WHEN eligibility = 'Eligible'
                THEN 1 ELSE 0 END),
            SUM(CASE WHEN eligibility = 'Not Eligible'
                THEN 1 ELSE 0 END)
        FROM students
    """)

    total, eligible, not_eligible = cursor.fetchone()

    total = total or 0
    eligible = eligible or 0
    not_eligible = not_eligible or 0

    # Calculate eligibility percentage
    percentage = (
        (eligible / total * 100) if total > 0 else 0.0
    )

    print("\n===== SCHOLARSHIP REPORT =====")
    print("Total Students:", total)
    print("Eligible Students:", eligible)
    print("Not Eligible Students:", not_eligible)
    print("Eligibility Percentage:", round(percentage, 2), "%")

    conn.close()


if __name__ == "__main__":
    generate_report()
