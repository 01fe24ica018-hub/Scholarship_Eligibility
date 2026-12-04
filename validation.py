
def validate_student(percentage, annual_income):

    errors = []

    if percentage is None:
        errors.append("Percentage is missing")
    elif percentage < 0 or percentage > 100:
        errors.append("Percentage must be between 0 and 100")

    if annual_income is None:
        errors.append("Annual income is missing")
    elif annual_income < 0:
        errors.append("Annual income cannot be negative")

    if errors:
        return errors

    return "Valid student data"


if __name__ == "__main__":

    print(validate_student(85, 150000))
    print(validate_student(120, 150000))
    print(validate_student(75, -1000))
