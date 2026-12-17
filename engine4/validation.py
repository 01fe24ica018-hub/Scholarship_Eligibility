
def validate_student(percentage, annual_income):

    errors = []

    if percentage is None:
        errors.append("Percentage is missing")
    else:
        try:
            percentage = float(percentage)
            if percentage < 0 or percentage > 100:
                errors.append("Percentage must be between 0 and 100")
        except (ValueError, TypeError):
            errors.append("Percentage must be a number")

    if annual_income is None:
        errors.append("Annual income is missing")
    else:
        try:
            annual_income = float(annual_income)
            if annual_income < 0:
                errors.append("Annual income cannot be negative")
        except (ValueError, TypeError):
            errors.append("Annual income must be a number")

    if errors:
        return errors

    return "Valid student data"


if __name__ == "__main__":
    print(validate_student(85, 150000))
    print(validate_student(120, 150000))
    print(validate_student(75, -1000))
    print(validate_student("eighty", 150000))
    print(validate_student(85, "unknown"))
