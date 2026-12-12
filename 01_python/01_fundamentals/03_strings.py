"""
03 - STRINGS

Text. You will handle more of it than you expect: names, file paths, user
input, CSV rows, error messages. Strings have a big toolbox of methods, and
one crucial property - they are IMMUTABLE. You never change a string; you
always build a new one.

Run me:              python3 03_strings.py
See the answers:     python3 03_strings.py --solutions
"""

import sys


# ==========================================================================
# LESSON
# ==========================================================================

s = "Python Programming"

# --- LENGTH AND INDEXING --------------------------------------------------
print(len(s))        # 18 characters

# Indexing starts at ZERO.
print(s[0])          # P  - first character
print(s[1])          # y
print(s[-1])         # g  - negative counts from the END
print(s[-2])         # n

#  P  y  t  h  o  n     P  r  o  g ...
#  0  1  2  3  4  5  6  7  8  9 10 ...
# -18 ...                        -1


print()


# --- SLICING  s[start:stop:step] ------------------------------------------
# start is INCLUDED, stop is EXCLUDED. This trips everyone up once.

print(s[0:6])     # Python
print(s[:6])      # Python      - leaving out start means "from the beginning"
print(s[7:])      # Programming - leaving out stop means "to the end"
print(s[-11:])    # Programming
print(s[::2])     # PtoPormig   - every 2nd character
print(s[::-1])    # reversed - a classic Python trick

# Slicing never raises an error for out-of-range values:
print(repr(s[5:100]))   # just gives you what exists


print()


# --- IMMUTABILITY ---------------------------------------------------------
# You cannot change a character in place:
try:
    s[0] = "J"
except TypeError as e:
    print("TypeError:", e)

# Instead, build a new string:
new_s = "J" + s[1:]
print(new_s)   # Jython Programming
print(s)       # the original is untouched


print()


# --- THE METHODS YOU WILL ACTUALLY USE ------------------------------------
text = "  Hello, World!  "

print(repr(text.strip()))        # 'Hello, World!'  - trims both ends
print(repr(text.lstrip()))       # trims the left only
print(repr(text.rstrip()))       # trims the right only
print(text.strip().upper())      # HELLO, WORLD!
print(text.strip().lower())      # hello, world!
print("beryl kumar".title())     # Beryl Kumar
print("beryl".capitalize())      # Beryl

# Every one of these RETURNS a new string. None of them modify `text`.
print(repr(text))                # still has its spaces


print()


# --- SEARCHING AND REPLACING ----------------------------------------------
phrase = "the quick brown fox jumps over the lazy dog"

print(phrase.count("the"))            # 2
print(phrase.find("brown"))           # 10  - index where it starts
print(phrase.find("zebra"))           # -1  - not found (find never errors)
print("fox" in phrase)                # True - the simple way to ask
print(phrase.startswith("the"))       # True
print(phrase.endswith("dog"))         # True
print(phrase.replace("the", "THE"))   # replaces every occurrence
print(phrase.replace("the", "THE", 1))# just the first one


print()


# --- SPLIT AND JOIN -------------------------------------------------------
# split() turns a string into a list. join() turns a list into a string.
# This pair does an enormous amount of real-world work.

csv_row = "Beryl,27,Ahmedabad"
parts = csv_row.split(",")
print(parts)                     # ['Beryl', '27', 'Ahmedabad']

print(" | ".join(parts))         # Beryl | 27 | Ahmedabad
print("-".join("abc"))           # a-b-c

# split() with no argument splits on any run of whitespace - very forgiving:
print("  lots   of    space  ".split())   # ['lots', 'of', 'space']

# splitlines() for multi-line text:
print("a\nb\nc".splitlines())    # ['a', 'b', 'c']


print()


# --- f-STRINGS PROPERLY ---------------------------------------------------
name = "Beryl"
score = 87.4567
items = 3

print(f"{name} scored {score}")

# Format specs go after a colon.
print(f"{score:.2f}")        # 87.46     - 2 decimal places
print(f"{score:10.2f}")      # right-aligned in 10 columns
print(f"{name:>10}|")        # right align
print(f"{name:<10}|")        # left align
print(f"{name:^10}|")        # centre
print(f"{name:*^10}|")       # centre, padded with *
print(f"{1234567:,}")        # 1,234,567 - thousands separators
print(f"{0.856:.1%}")        # 85.6%     - as a percentage

# The = spec prints the expression AND its value. Superb for debugging:
print(f"{items=}")           # items=3
print(f"{score * 2 = :.1f}")


print()


# --- USEFUL CHECKS --------------------------------------------------------
print("12345".isdigit())     # True  - useful before int()
print("abc".isalpha())       # True
print("abc123".isalnum())    # True
print("   ".isspace())       # True
print("Hello".islower())     # False

# A safe way to convert user text to a number:
raw = "42"
if raw.isdigit():
    print(int(raw) * 2)
else:
    print("not a number")


# ==========================================================================
# EXERCISES
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """word = "programming". Print its first character, its last character,
    its length, and the word reversed."""
    word = "programming"
    print(word[0])
    print(word[-1])
    print(len(word))
    print(word[::-1])


def exercise_2():
    """email = "  Beryl@NetGym.COM  ". Clean it up: strip the spaces and
    lowercase it, then print the part before the @ and the part after."""
    email = "  Beryl@NetGym.COM  "
    clean = email.strip().lower()
    user, domain = clean.split("@")
    print(user)
    print(domain)


def exercise_3():
    """sentence = "python is easy and python is powerful"
    Print how many times "python" appears, then print the sentence with
    every "python" replaced by "Python"."""
    sentence = "python is easy and python is powerful"
    print(sentence.count("python"))
    print(sentence.replace("python", "Python"))


def exercise_4():
    """names = "ada,grace,alan,katherine"
    Split it into a list, print the list, then print the names joined by
    " and " with each name capitalised. Expected:
        Ada and Grace and Alan and Katherine"""
    names = "ada,grace,alan,katherine"
    parts = names.split(",")
    print(parts)
    print(" and ".join(name.capitalize() for name in parts))


def exercise_5():
    """price = 1234.5678 - print it three ways using f-strings:
        with 2 decimal places
        with thousands separators and 2 decimals
        right-aligned in a 15-character column"""
    price = 1234.5678
    print(f"{price:.2f}")
    print(f"{price:,.2f}")
    print(f"{price:>15}|")


def exercise_6():
    """Write code that checks whether the string "racecar" is a palindrome
    (reads the same forwards and backwards) and prints True or False.
    Then check "python" the same way."""
    word = "racecar"
    print(word == word[::-1])

    word = "python"
    print(word == word[::-1])


def exercise_7():
    """title = "the lord of the rings"
    Print it in Title Case. Then print only the first letter of each word
    joined together (should give: tlotr)."""
    title = "the lord of the rings"
    print(title.title())
    print("".join(word[0] for word in title.split()))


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
SOLUTIONS - 03_strings.py
--------------------------------------------------------------------------

def exercise_1():
    word = "programming"
    print(word[0])          # p
    print(word[-1])         # g
    print(len(word))        # 11
    print(word[::-1])       # gnimmargorp


def exercise_2():
    email = "  Beryl@NetGym.COM  "
    clean = email.strip().lower()
    user, domain = clean.split("@")
    print(user)             # beryl
    print(domain)           # netgym.com


def exercise_3():
    sentence = "python is easy and python is powerful"
    print(sentence.count("python"))              # 2
    print(sentence.replace("python", "Python"))


def exercise_4():
    names = "ada,grace,alan,katherine"
    parts = names.split(",")
    print(parts)
    print(" and ".join(n.capitalize() for n in parts))


def exercise_5():
    price = 1234.5678
    print(f"{price:.2f}")       # 1234.57
    print(f"{price:,.2f}")      # 1,234.57
    print(f"{price:>15}")


def exercise_6():
    word = "racecar"
    print(word == word[::-1])   # True
    word = "python"
    print(word == word[::-1])   # False


def exercise_7():
    title = "the lord of the rings"
    print(title.title())
    print("".join(w[0] for w in title.split()))   # tlotr
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
