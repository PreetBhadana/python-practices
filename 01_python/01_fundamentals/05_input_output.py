"""
05 - INPUT AND OUTPUT

input() reads a line typed by the user. It ALWAYS returns a string, even
when the user types 42 - forgetting that is one of the most common beginner
bugs, so this file hammers it.

A note on this file: real input() would stop and wait for you to type, which
would make the file impossible to run start-to-finish on its own. So the
lesson uses a small fake_input() helper that plays back canned answers.
Everything else behaves exactly like the real thing. The last section shows
you how to run a genuinely interactive version.

Run me:              python3 05_input_output.py
Interactive mode:    python3 05_input_output.py --interactive
See the answers:     python3 05_input_output.py --solutions
"""

import sys


# --- the stand-in for input() ---------------------------------------------
def fake_input(prompt, answer):
    """Stands in for input().

    Real input() waits for a human. This takes what the human would have
    typed as a second argument, prints it as though it were typed, and
    returns it - so the file can run start to finish on its own.

    Everything else is identical to input(), INCLUDING the important part:
    it always returns a string.
    """
    print(prompt + answer + "      <- (pretend you typed this)")
    return answer


# ==========================================================================
# LESSON
# ==========================================================================

# --- THE BASIC SHAPE ------------------------------------------------------
# Real code would be:      name = input("What is your name? ")
name = fake_input("What is your name? ", "Beryl")
print("Hello,", name)


print()


# --- input() ALWAYS GIVES YOU A STRING ------------------------------------
age_text = fake_input("How old are you? ", "27")
print(repr(age_text), type(age_text))    # '27' <class 'str'>  - a STRING

# So this does NOT do arithmetic - it repeats the text:
print(age_text * 2)          # 2727

# You must convert it yourself:
age = int(age_text)
print(age * 2)               # 54
print(f"Next year you will be {age + 1}")

# The usual shorthand is to convert on the spot:
height = float(fake_input("Height in feet? ", "5.6"))
print(f"That is {height * 30.48:.1f} cm")


print()


# --- input() THAT DOES NOT CRASH ------------------------------------------
# int("hello") raises ValueError and kills your program. Guard against it.

def read_int(prompt, attempts):
    """Keep asking until we get a whole number.

    `attempts` is the list of things the user 'types', one per try.
    With real input() you would loop forever instead.
    """
    for raw in attempts:
        raw = fake_input(prompt, raw).strip()
        if raw.lstrip("-").isdigit():
            return int(raw)
        print("  That is not a whole number, try again.")
    return None

value = read_int("Pick a number: ", ["abc", "3.5", "42"])
print("You picked", value)

# The other common pattern uses try/except - file 16 covers it properly:
raw = "not a number"
try:
    n = int(raw)
except ValueError:
    print(f"Could not turn {raw!r} into a number - using 0 instead")
    n = 0
print("n =", n)


print()


# --- YES / NO ANSWERS -----------------------------------------------------
reply = fake_input("Continue? (yes/no) ", " YES ").strip().lower()
if reply in ("y", "yes"):
    print("Carrying on.")
else:
    print("Stopping.")

# .strip().lower() first - users type " Yes ", "YES", "y".


print()


# --- READING SEVERAL VALUES FROM ONE LINE ---------------------------------
line = "10 20 30"
numbers = [int(part) for part in line.split()]
print(numbers, sum(numbers))

# Real version:  numbers = [int(x) for x in input("Numbers: ").split()]


print()


# --- OUTPUT: MAKING IT READABLE -------------------------------------------
# A tidy table using f-string alignment (see file 03 for the full spec list).

rows = [("Apples", 3, 120.0), ("Bananas", 12, 60.5), ("Cherries", 250, 899.99)]

print(f"{'Item':<12}{'Qty':>6}{'Price':>12}")
print("-" * 30)
for item, qty, price in rows:
    print(f"{item:<12}{qty:>6}{price:>12,.2f}")
print("-" * 30)
total = sum(price for _, _, price in rows)
print(f"{'Total':<12}{'':>6}{total:>12,.2f}")


print()


# --- PRINTING TO stderr ---------------------------------------------------
# Normal output goes to stdout. Errors and warnings should go to stderr, so
# they stay visible even when someone pipes your output into a file.
print("this is a warning", file=sys.stderr)


# ==========================================================================
# EXERCISES
#
# Use fake_input(prompt, answer) in place of input(prompt), supplying what
# the user would have typed. Remember it returns a STRING every time.
#
#     name = fake_input("Your name: ", "Ada")
#     age = int(fake_input("Your age: ", "36"))
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """Ask for a name with fake_input and print "Hi <name>, nice to meet you!"
    """
    name = fake_input("Your name: ", "Preet")
    print(f"Hi {name}, nice to meet you!")


def exercise_2():
    """Ask for a number with fake_input, convert it to an int, and print its
    square. Remember: fake_input returns a STRING."""
    raw = fake_input("A number: ", "12")
    print(repr(raw), type(raw))
    n = int(raw)
    print(n ** 2)


def exercise_3():
    """Ask for two numbers and print their sum, difference, product and
    quotient, each on its own line, formatted to 2 decimal places."""
    a = float(fake_input("First number: ", "10"))
    b = float(fake_input("Second number: ", "4"))
    print(f"{a + b:.2f}")
    print(f"{a - b:.2f}")
    print(f"{a * b:.2f}")
    print(f"{a / b:.2f}")


def exercise_4():
    """Ask for a temperature in Celsius and print it in Fahrenheit.
    Formula: F = C * 9/5 + 32"""
    celsius = float(fake_input("Celsius: ", "37"))
    fahrenheit = celsius * 9 / 5 + 32
    print(f"{celsius}C = {fahrenheit:.1f}F")


def exercise_5():
    """Take the line "Ada,36,London" and split it into name, age and city.
    Print:   Ada is 36 years old and lives in London
    The age must be printed as a number you added 0 to, proving you converted
    it."""
    line = "Ada,36,London"
    name, age_text, city = line.split(",")
    age = int(age_text)
    print(f"{name} is {age + 0} years old and lives in {city}")


def exercise_6():
    """Print a receipt table for these three items using f-string alignment,
    with a total row at the bottom:
        ("Tea", 2, 45.0), ("Coffee", 1, 120.0), ("Biscuits", 3, 30.5)"""
    items = [("Tea", 2, 45.0), ("Coffee", 1, 120.0), ("Biscuits", 3, 30.5)]

    print(f"{'Item':<12}{'Qty':>5}{'Price':>10}")
    print("-" * 27)
    for name, qty, price in items:
        print(f"{name:<12}{qty:>5}{price:>10.2f}")
    print("-" * 27)
    total = sum(price for name, qty, price in items)
    print(f"{'Total':<12}{'':>5}{total:>10.2f}")


# ==========================================================================
# RUNNER
# ==========================================================================

EXERCISES = [exercise_1, exercise_2, exercise_3,
             exercise_4, exercise_5, exercise_6]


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


def interactive_demo():
    """The real thing - run with --interactive to actually type answers."""
    print("=" * 74)
    print("INTERACTIVE MODE - this one really waits for you")
    print("=" * 74)
    name = input("Your name: ").strip()

    age = None
    for _ in range(3):
        raw = input("Your age: ").strip()
        if raw.isdigit():
            age = int(raw)
            break
        print("  That is not a whole number, try again.")

    if age is None:
        print("Giving up on the age.")
        return
    print(f"Hello {name}! In 10 years you will be {age + 10}.")


SOLUTIONS = r'''
--------------------------------------------------------------------------
SOLUTIONS - 05_input_output.py
--------------------------------------------------------------------------

def exercise_1():
    name = fake_input("Name: ", "Ada")
    print(f"Hi {name}, nice to meet you!")


def exercise_2():
    n = int(fake_input("A number: ", "12"))      # int() - it arrives as text
    print(n ** 2)                                 # 144


def exercise_3():
    a = float(fake_input("First number: ", "10"))
    b = float(fake_input("Second number: ", "4"))
    print(f"{a + b:.2f}")      # 14.00
    print(f"{a - b:.2f}")      # 6.00
    print(f"{a * b:.2f}")      # 40.00
    print(f"{a / b:.2f}")      # 2.50   - careful: b must not be 0


def exercise_4():
    c = float(fake_input("Celsius: ", "37"))
    print(f"{c}C = {c * 9 / 5 + 32:.1f}F")       # 98.6F


def exercise_5():
    line = "Ada,36,London"
    name, age_text, city = line.split(",")
    age = int(age_text)
    print(f"{name} is {age + 0} years old and lives in {city}")


def exercise_6():
    items = [("Tea", 2, 45.0), ("Coffee", 1, 120.0), ("Biscuits", 3, 30.5)]
    print(f"{'Item':<12}{'Qty':>5}{'Price':>10}")
    print("-" * 27)
    for name, qty, price in items:
        print(f"{name:<12}{qty:>5}{price:>10.2f}")
    print("-" * 27)
    print(f"{'Total':<12}{'':>5}{sum(p for _, _, p in items):>10.2f}")
'''


if __name__ == "__main__":
    if "--interactive" in sys.argv:
        interactive_demo()
    else:
        run_exercises()
        if "--solutions" in sys.argv:
            print(SOLUTIONS)
