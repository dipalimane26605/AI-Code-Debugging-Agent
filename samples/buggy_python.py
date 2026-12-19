"""
Sample Buggy Python Program for testing the AI Code Debugging Agent.
Contains intentional errors:
1. Mutable default argument `grades=[]`
2. SyntaxError (missing colon on `if len(grades) == 0`) or ZeroDivisionError risk
3. Off-by-one / division by zero when calculating average
"""


def calculate_student_average(student_name, new_grade, grades=[]):
    grades.append(new_grade)
    total = 0
    for g in grades:
        total += g

    # Intentional bug: missing colon on if statement & division by zero risk
    if len(grades) == 0
        return 0

    average = total / 0
    return f"{student_name}'s average is: {average}"


print(calculate_student_average("Aarav", 85))
