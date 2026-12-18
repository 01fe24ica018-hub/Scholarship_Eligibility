// ============================================================================
// SCHOLARSHIP ELIGIBILITY CHECK REGISTER
// ENGINE 2: CLIENT-SIDE LINEAR SEARCH & FILTER (SRS FR13)
// Supports searching students by Name or USN and filtering by Scholarship
// and Eligibility Status ('Eligible', 'Not Eligible', 'Incomplete Information').
// ============================================================================

const sampleRecords = [
    {
        student_id: 1,
        usn: "01FE24ICA001",
        name: "Rahul",
        course: "BCA",
        semester: 5,
        percentage: 85.0,
        cgpa: 8.6,
        category: "OBC",
        annual_income: 150000,
        scholarship_name: "OBC Vidyasiri Scholarship",
        status: "Eligible"
    },
    {
        student_id: 2,
        usn: "01FE24ICA002",
        name: "Priya",
        course: "BTech",
        semester: 5,
        percentage: 90.0,
        cgpa: 9.1,
        category: "SC",
        annual_income: 200000,
        scholarship_name: "Post-Matric SC/ST Scholarship",
        status: "Eligible"
    },
    {
        student_id: 3,
        usn: "01FE24ICA003",
        name: "Amit",
        course: "BCom",
        semester: 3,
        percentage: 65.0,
        cgpa: 6.8,
        category: "General",
        annual_income: 500000,
        scholarship_name: "OBC Vidyasiri Scholarship",
        status: "Not Eligible"
    },
    {
        student_id: 4,
        usn: "01FE24ICA006",
        name: "Kavya",
        course: "BCA",
        semester: 5,
        percentage: 80.0,
        cgpa: null,
        category: "OBC",
        annual_income: null,
        scholarship_name: "OBC Vidyasiri Scholarship",
        status: "Incomplete Information"
    }
];

/**
 * Linear search over student/eligibility records by Name or USN (FR13).
 * Returns an array of all matching records (case-insensitive substring match).
 */
function linearSearchStudents(records, searchQuery) {
    if (!Array.isArray(records)) {
        return [];
    }

    const normalizedQuery = String(searchQuery || "").trim().toLowerCase();
    if (!normalizedQuery) {
        return records.slice();
    }

    const matches = [];
    for (let i = 0; i < records.length; i++) {
        const record = records[i];
        const name = String(record.name || "").toLowerCase();
        const usn = String(record.usn || "").toLowerCase();

        if (name.includes(normalizedQuery) || usn.includes(normalizedQuery)) {
            matches.push(record);
        }
    }
    return matches;
}

/**
 * Linear filter by Name/USN, Scholarship Name, and Eligibility Status (FR13).
 */
function filterEligibilityRecords(records, filters = {}) {
    if (!Array.isArray(records)) {
        return [];
    }

    const searchQuery = String(filters.searchQuery || "").trim().toLowerCase();
    const scholarshipName = String(filters.scholarshipName || "").trim().toLowerCase();
    const status = String(filters.status || "").trim().toLowerCase();

    const results = [];
    for (let i = 0; i < records.length; i++) {
        const record = records[i];
        const name = String(record.name || "").toLowerCase();
        const usn = String(record.usn || "").toLowerCase();
        const recScholarship = String(record.scholarship_name || "").toLowerCase();
        const recStatus = String(record.status || "").toLowerCase();

        const matchesQuery =
            !searchQuery || name.includes(searchQuery) || usn.includes(searchQuery);
        const matchesScholarship =
            !scholarshipName || recScholarship === scholarshipName;
        const matchesStatus =
            !status || recStatus === status;

        if (matchesQuery && matchesScholarship && matchesStatus) {
            results.push(record);
        }
    }
    return results;
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        sampleRecords,
        linearSearchStudents,
        filterEligibilityRecords
    };

    if (require.main === module) {
        console.log("Search by Name ('Rahul'):", linearSearchStudents(sampleRecords, "Rahul"));
        console.log("Search by USN ('01FE24ICA006'):", linearSearchStudents(sampleRecords, "01FE24ICA006"));
        console.log(
            "Filter (Incomplete Information):",
            filterEligibilityRecords(sampleRecords, { status: "Incomplete Information" })
        );
    }
}
