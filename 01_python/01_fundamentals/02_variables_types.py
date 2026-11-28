"""
02 - VARIABLES AND TYPES

A variable is a name pointing at a value. Python figures out the type for
you - you never declare it. But the type still matters enormously, because
it decides what you are allowed to do with the value.

Run me:              python3 02_variables_types.py
See the answers:     python3 02_variables_types.py --solutions
"""

import sys


# ==========================================================================
# LESSON
# ==========================================================================

# --- MAKING VARIABLES -----------------------------------------------------
# name = value.  No "var", no "let", no type declaration.

name = "Beryl"
age = 27
height = 5.6
is_learning = True

print(name, age, height, is_learning)

# A variable can be reassigned at any time - even to a different type.
x = 10
print("x is", x)
x = "now I am text"
print("x is", x)


print()


# --- THE FOUR TYPES YOU MEET FIRST ----------------------------------------
# type() tells you what something is.

print(type(42))         # <class 'int'>    whole numbers
print(type(3.14))       # <class 'float'>  numbers with a decimal point
print(type("hello"))    # <class 'str'>    text ("string")
print(type(True))       # <class 'bool'>   True or False

# Note the capital letters: True and False. NOT true / false.


print()


# --- None -----------------------------------------------------------------
# None is Python's "nothing here yet". It is a real value, not an error.
result = None
print(result, type(result))

# It is common as a starting value, or as "this function found nothing".
# Always test for it with `is`, never with `==`:
print("result is None ->", result is None)


print()


# --- CONVERTING BETWEEN TYPES (casting) -----------------------------------
# The type names double as conversion functions.

print(int("42") + 8)        # str -> int, then add        = 50
print(float("3.5") * 2)     # str -> float                = 7.0
print(str(99) + " bottles") # int -> str, then join text
print(int(9.99))            # float -> int TRUNCATES, does not round -> 9
print(bool(0), bool(1))     # False True

# This is one of the most common beginner bugs:
print("10" + "5")   # both are TEXT, so this glues them -> 105
print(10 + 5)       # both are NUMBERS, so this adds    -> 15

# And this is a genuine error - you cannot add text to a number:
try:
    print("10" + 5)
except TypeError as e:
    print("TypeError:", e)


print()


# --- MULTIPLE ASSIGNMENT --------------------------------------------------
a, b, c = 1, 2, 3
print(a, b, c)

# Give several names the same value:
p = q = 0
print(p, q)

# Swap two variables in one line - no temporary variable needed:
a, b = b, a
print("after swap:", a, b)


print()


# --- NAMING RULES AND STYLE -----------------------------------------------
# Rules (Python enforces these):
#   - letters, digits and underscores only
#   - cannot START with a digit
#   - case sensitive: age and Age are two different variables
#
# Style (Python programmers enforce these):
#   - lower_case_with_underscores  ->  student_name, total_price
#   - CONSTANTS_IN_CAPS            ->  MAX_RETRIES = 3
#   - names should say what they hold: n vs number_of_students

MAX_SCORE = 100
student_name = "Beryl"
print(f"{student_name} scored 87 out of {MAX_SCORE}")

# Avoid shadowing built-in names. `list = [1,2]` breaks the list() function
# for the rest of your program. Same for str, dict, sum, type, id, input.


print()


# --- CHECKING TYPES THE RIGHT WAY -----------------------------------------
# Prefer isinstance() over comparing type() directly.
value = 7
print(isinstance(value, int))            # True
print(isinstance(value, (int, float)))   # True - "is it either of these?"

# A gotcha worth knowing early: in Python, bool is a kind of int.
print(isinstance(True, int))  # True
print(True + True)            # 2


# ==========================================================================
# EXERCISES
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """Create four variables - a str, an int, a float and a bool - and print
    each one together with its type, like:   Beryl <class 'str'>"""
    a = "Preet"
    b = 5
    c = 5.4
    d = True
    print(a, type(a))
    print(b, type(b))
    print(c, type(c))
    print(d, type(d))

def exercise_2():
    """The string "25" and the number 5 are below. Print their SUM as a number
    (it should print 30, not 255).
        text = "25"
        num = 5"""
    print(int("25") + 5)


def exercise_3():
    """Set first = "Ada" and last = "Lovelace", then swap them in a single
    line and print both."""
    first = "Ada"
    last = "Lovelace"
    first, last = last, first
    print(first, last)


def exercise_4():
    """price = 19.99 and quantity = 3. Print the total, then print the total
    rounded down to a whole number of rupees using int()."""
    price = 19.99
    quantity = 3
    total = price * quantity
    print(f"Total: {total}")
    print(int(total))


def exercise_5():
    """Given value = None, print "empty" if it is None and "has data" if it is
    not. Use `is None`, not `== None`."""
    value = None
    if value is None:
        print("empty")
    else:
        print("has data")


def exercise_6():
    """Predict the output of each line BEFORE running it, then write the lines
    and check whether you were right:
        print("3" * 4)
        print(3 * 4)
        print(float(7))
        print(int(True))"""
    print("3333")
    print("3" * 4)

    print(12)
    print(3 * 4)

    print(7.0)
    print(float(7))

    print(1)
    print(int(True))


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


SOLUTIONS = r'''
--------------------------------------------------------------------------
SOLUTIONS - 02_variables_types.py
--------------------------------------------------------------------------

def exercise_1():
    name = "Beryl"
    age = 27
    height = 5.6
    learning = True
    print(name, type(name))
    print(age, type(age))
    print(height, type(height))
    print(learning, type(learning))


def exercise_2():
    text = "25"
    num = 5
    print(int(text) + num)          # 30


def exercise_3():
    first, last = "Ada", "Lovelace"
    first, last = last, first
    print(first, last)              # Lovelace Ada


def exercise_4():
    price = 19.99
    quantity = 3
    total = price * quantity
    print(total)                    # 59.97
    print(int(total))               # 59  (int() truncates, it does not round)


def exercise_5():
    value = None
    if value is None:
        print("empty")
    else:
        print("has data")


def exercise_6():
    print("3" * 4)      # 3333  - repeating text
    print(3 * 4)        # 12    - multiplying numbers
    print(float(7))     # 7.0
    print(int(True))    # 1     - True is 1, False is 0
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
