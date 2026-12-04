-- ============================================================================
-- SCHOLARSHIP ELIGIBILITY CHECK REGISTER
-- ENGINE 1: CONSTRAINT & DATA INTEGRITY TESTS (MySQL)
-- Run statements individually (or with mysql --force) because negative tests
-- are designed to trigger constraint errors and verify data protection.
-- ============================================================================

USE scholarship_db;

-- Test 1: Duplicate USN Constraint (Expected ERROR 1062: Duplicate entry)
INSERT INTO students
(usn, name, email, phone, course, semester, marks, percentage, cgpa, category, annual_income)
VALUES
('01FE24ICA001', 'Duplicate USN', 'dupusn@gmail.com', '9999999901', 'BCA', 5, 450, 75, 7.5, 'OBC', 100000);

-- Test 2: Duplicate Email Constraint (Expected ERROR 1062: Duplicate entry)
INSERT INTO students
(usn, name, email, phone, course, semester, marks, percentage, cgpa, category, annual_income)
VALUES
('01FE24ICA901', 'Duplicate Email', 'rahul@gmail.com', '9999999902', 'BCA', 5, 480, 80, 8.0, 'OBC', 100000);

-- Test 3: Percentage Above 100 (Expected ERROR 3819: Check constraint 'chk_student_percentage' violated)
INSERT INTO students
(usn, name, email, phone, course, semester, marks, percentage, cgpa, category, annual_income)
VALUES
('01FE24ICA902', 'Invalid Percentage', 'invalidpct@gmail.com', '9999999903', 'BCA', 5, 650, 120, 8.0, 'OBC', 100000);

-- Test 4: Negative Annual Income (Expected ERROR 3819: Check constraint 'chk_student_income' violated)
INSERT INTO students
(usn, name, email, phone, course, semester, marks, percentage, cgpa, category, annual_income)
VALUES
('01FE24ICA903', 'Negative Income', 'negincome@gmail.com', '9999999904', 'BCA', 5, 420, 70, 7.0, 'General', -1000);

-- Test 5: Invalid CGPA Above 10 (Expected ERROR 3819: Check constraint 'chk_student_cgpa' violated)
INSERT INTO students
(usn, name, email, phone, course, semester, marks, percentage, cgpa, category, annual_income)
VALUES
('01FE24ICA904', 'Invalid CGPA', 'invalidcgpa@gmail.com', '9999999905', 'BCA', 5, 420, 70, 11.5, 'General', 100000);

-- Test 6: Invalid Semester Out of Range (Expected ERROR 3819: Check constraint 'chk_student_semester' violated)
INSERT INTO students
(usn, name, email, phone, course, semester, marks, percentage, cgpa, category, annual_income)
VALUES
('01FE24ICA905', 'Invalid Semester', 'invalidsem@gmail.com', '9999999906', 'BCA', 15, 420, 70, 7.0, 'General', 100000);

-- Test 7: Invalid Scholarship Criteria - Negative Income Limit (Expected ERROR 3819)
INSERT INTO scholarships
(scholarship_name, min_percentage, max_annual_income)
VALUES
('Invalid Scholarship', 60.00, -50000.00);

-- Test 8: Invalid Eligibility Status (Expected ERROR 3819: Check constraint 'chk_eligibility_status' violated)
INSERT INTO eligibility_checks
(student_id, scholarship_id, status)
VALUES
(1, 1, 'Approved');

-- Test 9: Foreign Key Violation in eligibility_checks (Expected ERROR 1452)
INSERT INTO eligibility_checks
(student_id, scholarship_id, status)
VALUES
(99999, 1, 'Eligible');

-- Test 10: Valid Incomplete Student Record Allowed (Expected SUCCESS for FR8 & FR14)
START TRANSACTION;
INSERT INTO students
(usn, name, email, course, semester, marks, percentage, cgpa, category, annual_income)
VALUES
('01FE24ICA999', 'Incomplete Test', NULL, 'BCA', 5, NULL, 78.00, NULL, 'OBC', NULL);
SELECT * FROM students WHERE usn = '01FE24ICA999';
ROLLBACK;

-- Verify valid records remain intact
SELECT student_id, usn, name, percentage, cgpa, annual_income FROM students;
