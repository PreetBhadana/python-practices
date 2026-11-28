"""
01 - HELLO, PRINT AND COMMENTS

The very first thing: getting Python to say something back to you.
print() is how your program talks. You will use it constantly - to show
results, and (just as often) to peek inside a program that is misbehaving.

Run me:              python3 01_hello_print.py
See the answers:     python3 01_hello_print.py --solutions
"""

import sys


# ==========================================================================
# LESSON
# ==========================================================================

# A comment starts with #. Python ignores it completely.
# Comments are notes for humans - write them for the version of you
# that comes back to this file in three weeks.

print("Hello, Python!")

# print() can take several values at once. It separates them with a space.
print("My name is", "Beryl", "and I am learning Python")

# Numbers do not need quotes. Text does.
print("The answer is", 42)


print()  # an empty print() just prints a blank line


# --- QUOTES ---------------------------------------------------------------
# Single and double quotes do exactly the same thing. Pick one, be consistent.
print('single quotes work')
print("double quotes work")

# Having both is genuinely useful when your text contains a quote:
print("She said 'hello' to me")
print('It is a cat\'s toy')   # or escape it with a backslash

# Triple quotes span multiple lines:
print("""This line is first,
this line is second,
and this one is third.""")


print()


# --- ESCAPE CHARACTERS ----------------------------------------------------
# A backslash gives the next character a special meaning.
print("Line one\nLine two")      # \n = newline
print("Name:\tBeryl")            # \t = tab
print("A literal backslash: \\") # \\ = one real backslash

# Prefix with r for a "raw" string - backslashes stay literal.
# Very handy for file paths.
print(r"C:\new\table\folder")


print()


# --- sep AND end ----------------------------------------------------------
# print() has two knobs worth knowing.

# sep changes what goes BETWEEN the values (default is a space):
print("2026", "09", "19", sep="-")
print("a", "b", "c", sep="")

# end changes what goes AFTER everything (default is a newline "\n"):
print("no newline here...", end="")
print(" <- same line!")

# A common use: printing a progress line piece by piece.
for i in range(5):
    print(i, end=" ")
print()  # finish the line


print()


# --- f-STRINGS (a first taste) --------------------------------------------
# Putting an f before the quotes lets you drop variables straight into text.
# You will see this everywhere. File 03 goes deeper.

name = "Beryl"
year = 2026
print(f"Hello {name}, welcome to {year}.")

# You can even put real expressions inside the braces:
print(f"2 + 2 is {2 + 2}")


print()


# --- A COMMON BEGINNER MISTAKE --------------------------------------------
# print(name)  and  print("name")  are NOT the same thing.
print(name)     # the VALUE stored in the variable -> Beryl
print("name")   # the literal four letters        -> name


# ==========================================================================
# EXERCISES
#
# Replace the todo() line in each function with your own code.
# Then run the file again and check the output.
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """Print your own name on one line, and your favourite food on the next."""
    print(f"{name}\nRoti")


def exercise_2():
    """Print exactly this, quote marks included:   He said "Python is fun"  """
    print("quote marks included: \tHe said \"Python is fun\"")


def exercise_3():
    """Use print() with sep= to print the numbers 1 2 3 4 5 joined by commas,
    like this:   1,2,3,4,5"""
    print("1", "2", "3", "4","5", sep=",")


def exercise_4():
    """Make a variable called city holding your city, then use an f-string
    to print:   I live in <city>"""
    city = "Faridabab"
    print(f"I live in {city}")


def exercise_5():
    """Print a small box exactly like this, using a single print() call:

    +------+
    | Hi!  |
    +------+
    """
    print("""
    +------+
    | Hi!  |
    +------+
""")


# ==========================================================================
# RUNNER - you do not need to change anything below this line
# ==========================================================================

EXERCISES = [exercise_1, exercise_2, exercise_3, exercise_4, exercise_5]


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
SOLUTIONS - 01_hello_print.py
--------------------------------------------------------------------------

def exercise_1():
    print("Beryl")
    print("Biryani")


def exercise_2():
    print('He said "Python is fun"')
    # or: print("He said \"Python is fun\"")


def exercise_3():
    print(1, 2, 3, 4, 5, sep=",")


def exercise_4():
    city = "Ahmedabad"
    print(f"I live in {city}")


def exercise_5():
    print("+------+\n| Hi!  |\n+------+")
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
