"""
07 - CONDITIONALS: if / elif / else

Making the program choose. The syntax is tiny; the skill is in structuring
conditions so they stay readable when there are six of them.

One thing to notice: Python uses INDENTATION to show what belongs inside
the if. No curly braces. Four spaces, consistently. Get this wrong and the
program either breaks or silently does the wrong thing.

Run me:              python3 07_conditionals.py
See the answers:     python3 07_conditionals.py --solutions
"""

import sys


# ==========================================================================
# LESSON
# ==========================================================================

# --- THE BASIC SHAPE ------------------------------------------------------
age = 20

if age >= 18:
    print("You are an adult")        # indented -> inside the if
    print("You may vote")            # also inside
print("This always prints")          # not indented -> outside


print()


# --- if / else ------------------------------------------------------------
temperature = 15

if temperature > 30:
    print("Hot")
else:
    print("Not hot")


print()


# --- if / elif / else -----------------------------------------------------
# elif = "else if". You can have as many as you like.
# Python checks top to bottom and STOPS at the first match.

score = 87

if score >= 90:
    grade = "A"
elif score >= 80:
    grade = "B"
elif score >= 70:
    grade = "C"
elif score >= 60:
    grade = "D"
else:
    grade = "F"

print(f"Score {score} -> grade {grade}")

# Order matters enormously here. If you wrote `if score >= 60` first,
# EVERY passing score would come out as D, because that branch matches
# first and the rest never run. Go from most specific to least.


print()


# --- WHY ORDER MATTERS - a broken example ---------------------------------
def grade_wrong(s):
    if s >= 60:
        return "D"       # this catches everything >= 60
    elif s >= 90:
        return "A"       # unreachable!
    return "F"

def grade_right(s):
    if s >= 90:
        return "A"
    elif s >= 60:
        return "D"
    return "F"

print("95 wrong ->", grade_wrong(95))    # D  (bug)
print("95 right ->", grade_right(95))    # A


print()


# --- NESTING --------------------------------------------------------------
logged_in = True
is_admin = False

if logged_in:
    if is_admin:
        print("Welcome, admin")
    else:
        print("Welcome, user")
else:
    print("Please log in")

# Nesting more than two deep is a smell. Usually you can flatten it:
if not logged_in:
    print("Please log in")
elif is_admin:
    print("Welcome, admin")
else:
    print("Welcome, user")


print()


# --- GUARD CLAUSES - flattening deep nesting ------------------------------
# Instead of wrapping everything in ifs, handle the bad cases first and
# return early. The happy path stays un-indented and easy to read.

def process_deep(order):
    if order is not None:
        if order.get("paid"):
            if order.get("items"):
                return "shipping " + str(len(order["items"])) + " items"
            else:
                return "no items"
        else:
            return "not paid"
    else:
        return "no order"


def process_flat(order):
    if order is None:
        return "no order"
    if not order.get("paid"):
        return "not paid"
    if not order.get("items"):
        return "no items"
    return "shipping " + str(len(order["items"])) + " items"


sample = {"paid": True, "items": ["a", "b"]}
print(process_deep(sample))
print(process_flat(sample))     # same answer, far easier to read


print()


# --- THE TERNARY (conditional expression) ---------------------------------
# For picking between two VALUES, there is a one-line form:
#     value_if_true if condition else value_if_false

n = 7
label = "even" if n % 2 == 0 else "odd"
print(label)

# It is an expression, so it can go anywhere a value can:
print(f"{n} is {'even' if n % 2 == 0 else 'odd'}")

items = []
print(f"You have {len(items) if items else 'no'} items")

# Use it for short, simple choices. If it needs brackets to parse, use a
# full if/else instead.


print()


# --- TESTING AGAINST SEVERAL VALUES ---------------------------------------
day = "Sat"

# Verbose:
if day == "Sat" or day == "Sun":
    print("weekend")

# Better:
if day in ("Sat", "Sun"):
    print("weekend")

# A dictionary often replaces a long elif chain entirely:
ROMAN = {1: "I", 5: "V", 10: "X", 50: "L"}
number = 10
print(ROMAN.get(number, "?"))     # X  - and no if statement at all


print()


# --- pass -----------------------------------------------------------------
# Python needs SOMETHING indented under an if. `pass` means "do nothing",
# and is a placeholder while you are still writing.
flag = True
if flag:
    pass        # TODO: handle this later
else:
    print("flag is off")

print("still running")


print()


# --- A NOTE ON PYTHON 3.8 -------------------------------------------------
# Newer Python (3.10+) has a `match` statement, like switch/case in other
# languages. This machine runs 3.8, so `match` is NOT available here.
# Use if/elif or a dictionary lookup instead.
print("Python version:", sys.version.split()[0])


# ==========================================================================
# EXERCISES
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """number = -5. Print "positive", "negative" or "zero" as appropriate."""
    number = -5
    if number > 0:
        print("positive")
    elif number < 0:
        print("negative")
    else:
        print("zero")


def exercise_2():
    """year = 2024. Print whether it is a leap year.
    Rule: divisible by 4, EXCEPT years divisible by 100, UNLESS also
    divisible by 400. (2024 yes, 1900 no, 2000 yes.) Test all three."""
    # Most specific test first: 400 before 100 before 4. Reverse the order
    # and 2000 comes out False, because the %100 branch would match first.
    for year in (2024, 1900, 2000):
        if year % 400 == 0:
            leap = True
        elif year % 100 == 0:
            leap = False
        elif year % 4 == 0:
            leap = True
        else:
            leap = False
        print(year, leap)

    for year in (2024, 1900, 2000):
        print(year, year % 4 == 0 and (year % 100 != 0 or year % 400 == 0))


def exercise_3():
    """marks = 73. Print the grade using elif:
        >=90 A, >=80 B, >=70 C, >=60 D, otherwise F"""
    marks = 73
    if marks >= 90:
        grade = "A"
    elif marks >= 80:
        grade = "B"
    elif marks >= 70:
        grade = "C"
    elif marks >= 60:
        grade = "D"
    else:
        grade = "F"
    print(grade)


def exercise_4():
    """A cinema ticket costs 200. Under 12s and over 65s pay half price.
    Given age = 70, print the price they pay."""
    age = 70
    price = 200
    if age < 12 or age > 65:
        price = price / 2
    print(price)

    # "Under 12" and "over 65" exclude 12 and 65 themselves, so those two
    # ages pay full price. Worth checking the edges rather than assuming.
    for age in (11, 12, 65, 66):
        print(age, 200 / 2 if age < 12 or age > 65 else 200)


def exercise_5():
    """Use a ternary to print whether the string "" is "empty" or "filled".
    Then do the same for "hello"."""
    text = ""
    print("empty" if not text else "filled")

    text = "hello"
    print("empty" if not text else "filled")


def exercise_6():
    """Rewrite this nested mess as flat guard clauses that return early:

        def check(user):
            if user is not None:
                if user.get("active"):
                    if user.get("email"):
                        return "ok"
                    else:
                        return "no email"
                else:
                    return "inactive"
            else:
                return "no user"

    Then call it with {"active": True, "email": "a@b.com"} and print it."""
    def check(user):
        if user is None:
            return "no user"
        if not user.get("active"):
            return "inactive"
        if not user.get("email"):
            return "no email"
        return "ok"

    print(check({"active": True, "email": "a@b.com"}))

    # Every guard still has to work, not just the happy path.
    print(check({"active": True}))
    print(check({"active": False, "email": "a@b.com"}))
    print(check(None))


def exercise_7():
    """A month number (1-12) is given as month = 4. Print its season using a
    dictionary lookup instead of an if/elif chain.
    Dec/Jan/Feb winter, Mar/Apr/May spring, Jun/Jul/Aug summer,
    Sep/Oct/Nov autumn."""
    month = 4
    seasons = {12: "winter", 1: "winter", 2: "winter",
               3: "spring", 4: "spring", 5: "spring",
               6: "summer", 7: "summer", 8: "summer",
               9: "autumn", 10: "autumn", 11: "autumn"}
    print(seasons.get(month, "unknown"))

    # .get with a default is what replaces the `else` branch - a plain
    # seasons[13] would raise KeyError instead.
    print(seasons.get(13, "unknown"))


# ==========================================================================
# RUNNER
# ==========================================================================

EXERCISES = [exercise_1, exercise_2, exercise_3, exercise_4,
             exercise_5, exercise_6, exercise_7]


def run_exercises():
    print()
    print("=" * 74)
    print("EXERCISES")
    print("=" * 74)
    for fn in EXERCISES:
        print()
        print(">> " + fn.__name__)
        for line in (fn.__doc__ or "").strip("\n").rstrip().splitlines():
            print("   " + (line[4:] if line.startswith("    ") else line.strip()))
        fn()


SOLUTIONS = r'''
--------------------------------------------------------------------------
SOLUTIONS - 07_conditionals.py
--------------------------------------------------------------------------

def exercise_1():
    number = -5
    if number > 0:
        print("positive")
    elif number < 0:
        print("negative")
    else:
        print("zero")


def exercise_2():
    for year in (2024, 1900, 2000):
        if year % 400 == 0:
            leap = True
        elif year % 100 == 0:
            leap = False
        elif year % 4 == 0:
            leap = True
        else:
            leap = False
        print(year, leap)
    # One-liner version:
    # leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def exercise_3():
    marks = 73
    if marks >= 90:
        grade = "A"
    elif marks >= 80:
        grade = "B"
    elif marks >= 70:
        grade = "C"
    elif marks >= 60:
        grade = "D"
    else:
        grade = "F"
    print(grade)            # C


def exercise_4():
    age = 70
    price = 200
    if age < 12 or age > 65:
        price = price / 2
    print(price)            # 100.0


def exercise_5():
    print("empty" if not "" else "filled")          # empty
    print("empty" if not "hello" else "filled")     # filled


def exercise_6():
    def check(user):
        if user is None:
            return "no user"
        if not user.get("active"):
            return "inactive"
        if not user.get("email"):
            return "no email"
        return "ok"

    print(check({"active": True, "email": "a@b.com"}))   # ok


def exercise_7():
    month = 4
    seasons = {12: "winter", 1: "winter", 2: "winter",
               3: "spring", 4: "spring", 5: "spring",
               6: "summer", 7: "summer", 8: "summer",
               9: "autumn", 10: "autumn", 11: "autumn"}
    print(seasons.get(month, "unknown"))      # spring
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
