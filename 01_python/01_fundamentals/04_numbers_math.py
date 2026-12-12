"""
04 - NUMBERS AND MATH

Two numeric types you will use daily: int (whole) and float (decimal).
The operators are mostly obvious, except for three that are not: // and %
and **. Those three show up in real code constantly, so learn them properly.

Run me:              python3 04_numbers_math.py
See the answers:     python3 04_numbers_math.py --solutions
"""

import math
import sys


# ==========================================================================
# LESSON
# ==========================================================================

# --- THE BASIC OPERATORS --------------------------------------------------
a = 17
b = 5

print(a + b)    # 22
print(a - b)    # 12
print(a * b)    # 85
print(a / b)    # 3.4   <- NOTE: / always gives a float, even for 10/2


print()


# --- THE THREE THAT NEED EXPLAINING ---------------------------------------

# //  FLOOR DIVISION - divide and throw away the remainder
print(a // b)       # 3    (17 divided by 5 is 3 whole times)
print(10 // 2)      # 5
print(-7 // 2)      # -4   floors DOWNWARD, so negatives surprise people

# %  MODULO - the remainder left over
print(a % b)        # 2    (17 = 5*3 + 2)
print(10 % 2)       # 0    <- remainder 0 means "divides evenly"

# Modulo's two everyday uses:
n = 14
print(n % 2 == 0)         # True -> n is even. This is THE even/odd test.
print(f"{125} seconds = {125 // 60}m {125 % 60}s")   # splitting units

# **  POWER
print(2 ** 10)      # 1024
print(9 ** 0.5)     # 3.0   - a power of 0.5 is a square root


print()


# --- AUGMENTED ASSIGNMENT -------------------------------------------------
# Shorthand for "change this variable using its own value".
count = 10
count += 5      # same as: count = count + 5
print(count)    # 15
count -= 3
print(count)    # 12
count *= 2
print(count)    # 24
count //= 5
print(count)    # 4

# Note: Python has NO ++ or -- operators. Use += 1.


print()


# --- ROUNDING AND FRIENDS -------------------------------------------------
print(round(3.7))          # 4
print(round(3.14159, 2))   # 3.14   - round(value, decimal_places)
print(abs(-8))             # 8      - distance from zero
print(min(4, 9, 2))        # 2
print(max([4, 9, 2]))      # 9      - works on a list too
print(sum([1, 2, 3, 4]))   # 10

# A surprise worth knowing: Python uses "banker's rounding" on .5
print(round(2.5), round(3.5))   # 2 4  - it rounds to the nearest EVEN number

# int() truncates toward zero. It is NOT the same as round().
print(int(3.9), round(3.9))     # 3 4
print(int(-3.9), round(-3.9))   # -3 -4


print()


# --- FLOAT PRECISION - the classic gotcha ---------------------------------
print(0.1 + 0.2)                  # 0.30000000000000004  (!)
print(0.1 + 0.2 == 0.3)           # False

# This is not a Python bug - it is how binary floating point works
# everywhere. Two ways to deal with it:
print(round(0.1 + 0.2, 10) == 0.3)          # round before comparing
print(math.isclose(0.1 + 0.2, 0.3))         # or use math.isclose

# For money, never use float. Use integers of the smallest unit (paise,
# cents) or the decimal module.


print()


# --- THE math MODULE ------------------------------------------------------
print(math.sqrt(64))       # 8.0
print(math.floor(3.9))     # 3   - always down
print(math.ceil(3.1))      # 4   - always up
print(math.pi)             # 3.141592653589793
print(math.e)
print(math.pow(2, 8))      # 256.0  (returns a float; 2**8 gives an int)
print(math.factorial(5))   # 120
print(math.gcd(12, 18))    # 6
print(math.inf > 10**100)  # True - infinity


print()


# --- BIG NUMBERS AND READABILITY ------------------------------------------
# Python integers have no size limit. This just works:
print(2 ** 100)

# Underscores make long literals readable (they are ignored by Python):
population = 1_428_000_000
print(population)

# Other bases:
print(0b1010)    # 10  binary
print(0o17)      # 15  octal
print(0xff)      # 255 hex
print(bin(10), oct(15), hex(255))


print()


# --- DIVMOD ---------------------------------------------------------------
# divmod(a, b) gives you // and % at the same time.
quotient, remainder = divmod(3725, 60)
print(quotient, remainder)    # 62 5

total_seconds = 3725
h, rest = divmod(total_seconds, 3600)
m, s = divmod(rest, 60)
print(f"{h:02d}:{m:02d}:{s:02d}")    # 01:02:05


# ==========================================================================
# EXERCISES
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """Given n = 47, print whether it is even or odd using % (print the word
    "even" or "odd", not True/False)."""
    n = 47
    if n % 2 == 0:
        print("even")
    else:
        print("odd")


def exercise_2():
    """A rectangle is 7.5 by 3.2. Print its area rounded to 1 decimal place,
    and its perimeter."""
    width = 7.5
    height = 3.2
    area = width * height
    perimeter = 2 * (width + height)
    print(round(area, 1))
    print(perimeter)


def exercise_3():
    """You have 1000 rupees and items cost 37 rupees each. Print how many
    whole items you can buy, and how much money is left over. Use // and %."""
    money = 1000
    cost = 37
    print(money // cost)
    print(money % cost)


def exercise_4():
    """Convert 250 minutes into hours and minutes and print it as "4h 10m".
    Use divmod."""
    hours, minutes = divmod(250, 60)
    print(f"{hours}h {minutes}m")


def exercise_5():
    """Print the square root of 144 two different ways: with math.sqrt and
    with the ** operator."""
    print(math.sqrt(144))
    print(144 ** 0.5)


def exercise_6():
    """A shirt costs 2499 and is 35% off. Print the discount amount and the
    final price, both to 2 decimal places, with thousands separators."""
    price = 2499
    discount = price * 0.35
    final = price - discount
    print(f"{discount:,.2f}")
    print(f"{final:,.2f}")


def exercise_7():
    """Explain-then-check: predict each result, then print it.
        17 // 5
        17 % 5
        -17 // 5
        -17 % 5
        2 ** 3 ** 2      (careful - which happens first?)"""
    print(3)
    print(17 // 5)

    print(2)
    print(17 % 5)

    print(-4)
    print(-17 // 5)

    print(3)
    print(-17 % 5)

    print(512)
    print(2 ** 3 ** 2)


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
SOLUTIONS - 04_numbers_math.py
--------------------------------------------------------------------------

def exercise_1():
    n = 47
    if n % 2 == 0:
        print("even")
    else:
        print("odd")


def exercise_2():
    w, h = 7.5, 3.2
    print(round(w * h, 1))          # 24.0
    print(2 * (w + h))              # 21.4


def exercise_3():
    money, cost = 1000, 37
    print(money // cost)            # 27 items
    print(money % cost)             # 1 rupee left


def exercise_4():
    hours, mins = divmod(250, 60)
    print(f"{hours}h {mins}m")      # 4h 10m


def exercise_5():
    import math
    print(math.sqrt(144))           # 12.0
    print(144 ** 0.5)               # 12.0


def exercise_6():
    price = 2499
    discount = price * 0.35
    final = price - discount
    print(f"{discount:,.2f}")       # 874.65
    print(f"{final:,.2f}")          # 1,624.35


def exercise_7():
    print(17 // 5)      # 3
    print(17 % 5)       # 2
    print(-17 // 5)     # -4   floors downward, not toward zero
    print(-17 % 5)      # 3    the sign follows the RIGHT operand
    print(2 ** 3 ** 2)  # 512  ** is right-associative: 2 ** (3 ** 2) = 2 ** 9
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
