
import sqlite3


def evaluate_eligibility():

    conn = sqlite3.connect("scholarship.db")
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, name, percentage, annual_income
        FROM students
    """)

    students = cursor.fetchall()

    print("\n===== STUDENT ELIGIBILITY RESULTS =====")

    for student in students:

        student_id, name, percentage, income = student

        # Check missing information
        if percentage is None or income is None:
            result = "Incomplete Information"

        # Check eligibility conditions
        elif percentage >= 60 and income <= 250000:
            result = "Eligible"

        else:
            result = "Not Eligible"

        # Update database
        cursor.execute("""
            UPDATE students
            SET eligibility = ?
            WHERE id = ?
        """, (result, student_id))

        print(name, ":", result)

    conn.commit()
    conn.close()

    print("\nEligibility evaluation completed!")


if __name__ == "__main__":
    evaluate_eligibility()
