import sqlite3

conn = sqlite3.connect("scholarship.db")
cursor = conn.cursor()

data = (
    "Test Student 2",
    "test2@example.com",
    "9876543211",
    "test123",
    45,
    400000
)

cursor.execute(
    "INSERT INTO students "
    "(name, email, phone, password, percentage, annual_income) "
    "VALUES (?, ?, ?, ?, ?, ?)",
    data
)

conn.commit()
conn.close()

print("Second test student inserted successfully!")