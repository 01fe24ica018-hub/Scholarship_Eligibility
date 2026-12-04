
import sqlite3


def test_eligibility_results():
    conn = sqlite3.connect("scholarship.db")
    cursor = conn.cursor()

    cursor.execute("""
        SELECT name, percentage, annual_income, eligibility
        FROM students
    """)

    students = cursor.fetchall()

    print("\n===== ELIGIBILITY TEST REPORT =====")

    for student in students:
        name, percentage, income, result = student

        expected = (
            "Eligible"
            if percentage is not None
            and income is not None
            and percentage >= 60
            and income <= 250000
            else "Not Eligible"
        )

        if percentage is None or income is None:
            print(name, "- INCOMPLETE DATA")
        elif result == expected:
            print(name, "- PASS")
        else:
            print(name, "- FAIL")

    conn.close()


if __name__ == "__main__":
    test_eligibility_results()
