-- ============================================================================
-- SCHOLARSHIP ELIGIBILITY CHECK REGISTER
-- ENGINE 1: DATA AND INTEGRITY (DBMS - MySQL)
-- Aligned with SRS Sections 1.6, 2.1 (FR1-FR18), 2.3 (Business Rules)
-- ============================================================================

-- 1. Create and select database
CREATE DATABASE IF NOT EXISTS scholarship_db;
USE scholarship_db;

-- ----------------------------------------------------------------------------
-- 2. Users Table (FR1: User Login, FR17: Access Control, NFR2/NFR9: Security)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    user_id INT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(50) UNIQUE NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'staff',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_user_role
        CHECK (role IN ('admin', 'staff'))
);

-- ----------------------------------------------------------------------------
-- 3. Students Table (FR2, FR3, FR4, FR14, Business Rules 1, 2, 3, 7)
-- Note: Assessable fields (email, phone, course, semester, marks, percentage,
-- cgpa, category, annual_income) allow NULL so incomplete student records
-- can be stored and accurately flagged as 'Incomplete Information' (FR8/FR14).
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS students (
    student_id INT PRIMARY KEY AUTO_INCREMENT,
    usn VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NULL,
    phone VARCHAR(20) NULL,
    course VARCHAR(50) NULL,
    semester INT NULL,
    marks DECIMAL(6,2) NULL,
    percentage DECIMAL(5,2) NULL,
    cgpa DECIMAL(4,2) NULL,
    category VARCHAR(30) NULL,
    annual_income DECIMAL(12,2) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT chk_student_semester
        CHECK (semester IS NULL OR (semester BETWEEN 1 AND 12)),

    CONSTRAINT chk_student_marks
        CHECK (marks IS NULL OR marks >= 0),

    CONSTRAINT chk_student_percentage
        CHECK (percentage IS NULL OR (percentage BETWEEN 0 AND 100)),

    CONSTRAINT chk_student_cgpa
        CHECK (cgpa IS NULL OR (cgpa BETWEEN 0 AND 10)),

    CONSTRAINT chk_student_income
        CHECK (annual_income IS NULL OR annual_income >= 0)
);

-- ----------------------------------------------------------------------------
-- 4. Scholarships Table (FR5, FR6, Business Rules 4, 5, 8)
-- Stores scholarship details and configurable eligibility criteria.
-- NULL in a criterion column means that condition is not restricted.
-- eligible_categories / eligible_courses accept 'ALL' or comma-separated
-- values (e.g., 'SC,ST,OBC' or 'BCA,BTech').
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS scholarships (
    scholarship_id INT PRIMARY KEY AUTO_INCREMENT,
    scholarship_name VARCHAR(150) UNIQUE NOT NULL,
    description TEXT NULL,
    min_marks DECIMAL(6,2) NULL,
    min_percentage DECIMAL(5,2) NULL,
    min_cgpa DECIMAL(4,2) NULL,
    max_annual_income DECIMAL(12,2) NULL,
    eligible_categories VARCHAR(200) NULL DEFAULT 'ALL',
    eligible_courses VARCHAR(200) NULL DEFAULT 'ALL',
    min_semester INT NULL,
    max_semester INT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT chk_sch_min_marks
        CHECK (min_marks IS NULL OR min_marks >= 0),

    CONSTRAINT chk_sch_min_percentage
        CHECK (min_percentage IS NULL OR (min_percentage BETWEEN 0 AND 100)),

    CONSTRAINT chk_sch_min_cgpa
        CHECK (min_cgpa IS NULL OR (min_cgpa BETWEEN 0 AND 10)),

    CONSTRAINT chk_sch_max_income
        CHECK (max_annual_income IS NULL OR max_annual_income >= 0),

    CONSTRAINT chk_sch_min_semester
        CHECK (min_semester IS NULL OR (min_semester BETWEEN 1 AND 12)),

    CONSTRAINT chk_sch_max_semester
        CHECK (max_semester IS NULL OR (max_semester BETWEEN 1 AND 12)),

    CONSTRAINT chk_sch_semester_range
        CHECK (min_semester IS NULL OR max_semester IS NULL OR min_semester <= max_semester)
);

-- ----------------------------------------------------------------------------
-- 5. Eligibility Checks Table (FR7, FR8, FR11, FR12, FR14, FR15, NFR7)
-- Persists the latest eligibility evaluation per (student, scholarship) pair.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS eligibility_checks (
    check_id INT PRIMARY KEY AUTO_INCREMENT,
    student_id INT NOT NULL,
    scholarship_id INT NOT NULL,
    status VARCHAR(30) NOT NULL,
    satisfied_criteria TEXT NULL,
    unmet_criteria TEXT NULL,
    missing_fields TEXT NULL,
    checked_by INT NULL,
    checked_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_student_scholarship
        UNIQUE (student_id, scholarship_id),

    CONSTRAINT chk_eligibility_status
        CHECK (status IN ('Eligible', 'Not Eligible', 'Incomplete Information')),

    CONSTRAINT fk_check_student
        FOREIGN KEY (student_id) REFERENCES students(student_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_check_scholarship
        FOREIGN KEY (scholarship_id) REFERENCES scholarships(scholarship_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_check_user
        FOREIGN KEY (checked_by) REFERENCES users(user_id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
);

-- ----------------------------------------------------------------------------
-- 6. Sample Seed Data
-- Note: Sample user passwords use PBKDF2-SHA256 hashes generated by Engine 2
-- (admin: 'Admin@123', staff: 'Staff@123').
-- ----------------------------------------------------------------------------
INSERT IGNORE INTO users (username, full_name, email, password_hash, role) VALUES
('admin', 'System Administrator', 'admin@kle.edu', 'pbkdf2_sha256$100000$scholarship_salt$191bf3c7de6893b98c5328ead60a2cae4e971b07bcde4425fb2244731fb09264', 'admin'),
('staff1', 'College Staff', 'staff@kle.edu', 'pbkdf2_sha256$100000$scholarship_salt$ffbe7636381dc7933c1b7a6780d24a5abb174221b6c46476dfa37c078121c05e', 'staff');

INSERT IGNORE INTO students
(usn, name, email, phone, course, semester, marks, percentage, cgpa, category, annual_income)
VALUES
('01FE24ICA001', 'Rahul', 'rahul@gmail.com', '9876543210', 'BCA', 5, 510.00, 85.00, 8.60, 'OBC', 150000.00),
('01FE24ICA002', 'Priya', 'priya@gmail.com', '9876543211', 'BTech', 5, 540.00, 90.00, 9.10, 'SC', 200000.00),
('01FE24ICA003', 'Amit', 'amit@gmail.com', '9876543212', 'BCom', 3, 390.00, 65.00, 6.80, 'General', 500000.00),
('01FE24ICA004', 'Sneha', 'sneha@gmail.com', '9876543213', 'BCA', 5, 450.00, 75.00, 7.80, 'SC', 100000.00),
('01FE24ICA005', 'Arun', 'arun@gmail.com', '9876543214', 'BCom', 3, 330.00, 55.00, 5.90, 'General', 400000.00),
('01FE24ICA006', 'Kavya', 'kavya@gmail.com', NULL, 'BCA', 5, 480.00, 80.00, NULL, 'OBC', NULL);

INSERT IGNORE INTO scholarships
(scholarship_name, description, min_marks, min_percentage, min_cgpa, max_annual_income, eligible_categories, eligible_courses, min_semester, max_semester)
VALUES
('Post-Matric SC/ST Scholarship', 'State support for SC and ST students with family income within limit.', 300.00, 50.00, 5.50, 250000.00, 'SC,ST', 'ALL', 1, 8),
('OBC Vidyasiri Scholarship', 'Financial assistance for eligible OBC students pursuing degree courses.', 360.00, 60.00, 6.00, 200000.00, 'OBC', 'BCA,BTech,BCom', 1, 8),
('Tech Merit Excellence Award', 'Merit scholarship for high-performing BCA and BTech students.', 480.00, 80.00, 8.00, 300000.00, 'ALL', 'BCA,BTech', 3, 6);

-- ----------------------------------------------------------------------------
-- 7. Verification & Summary Queries (FR9, FR12)
-- ----------------------------------------------------------------------------
SELECT COUNT(*) AS total_students FROM students;
SELECT COUNT(*) AS total_scholarships FROM scholarships;
SELECT student_id, usn, name, course, semester, percentage, cgpa, category, annual_income FROM students;
SELECT scholarship_id, scholarship_name, min_percentage, min_cgpa, max_annual_income, eligible_categories, eligible_courses FROM scholarships;


DROP DATABASE IF EXISTS scholarship_db;