"""
06 - OPERATORS AND TRUTHINESS

Comparison and logic. This is the machinery every `if` runs on, so it pays
to know the edge cases: what counts as True, why `is` is not `==`, and what
`and` and `or` actually return (hint: not always True or False).

Run me:              python3 06_operators.py
See the answers:     python3 06_operators.py --solutions
"""

import sys


# ==========================================================================
# LESSON
# ==========================================================================

# --- COMPARISON -----------------------------------------------------------
print(5 == 5)      # True   equal to      (TWO equals signs!)
print(5 != 3)      # True   not equal to
print(5 > 3)       # True
print(5 < 3)       # False
print(5 >= 5)      # True
print(5 <= 4)      # False

# One = assigns a value. Two == compares. Mixing them up is a classic.

# Comparison works on strings too - alphabetical, by character code:
print("apple" < "banana")     # True
print("Zebra" < "apple")      # True - capitals sort before lowercase!
print("apple".lower() < "Banana".lower())   # compare fairly: lowercase both


print()


# --- CHAINED COMPARISON - a genuinely nice Python feature -----------------
age = 25
print(18 <= age < 65)          # True - reads like maths

# Other languages force you to write:  age >= 18 and age < 65


print()


# --- LOGICAL OPERATORS ----------------------------------------------------
# Python spells them out as words: and, or, not. No &&, ||, !.

print(True and True)     # True  - and: BOTH must be true
print(True and False)    # False
print(True or False)     # True  - or: AT LEAST ONE must be true
print(False or False)    # False
print(not True)          # False - not: flips it

logged_in = True
is_admin = False
print(logged_in and is_admin)        # False
print(logged_in and not is_admin)    # True


print()


# --- TRUTHINESS - what counts as True in an if ----------------------------
# Every value in Python is either "truthy" or "falsy".
#
# FALSY (these are all the falsy things - everything else is truthy):
#     False   None   0   0.0   ""   []   {}   ()   set()

print(bool(0), bool(0.0), bool(""), bool([]), bool({}), bool(None))  # all False
print(bool(1), bool(-1), bool("0"), bool([0]), bool(" "))            # all True

# Note bool("0") is True - it is a non-empty string! And bool([0]) is True -
# it is a list with one item in it. Emptiness is what matters, not content.

# This is why you write:
items = []
if not items:
    print("the list is empty")

# rather than  if len(items) == 0:   - both work, the first is idiomatic.


print()


# --- and / or RETURN A VALUE, NOT True/False ------------------------------
# This surprises people, and it is useful once you get it.
#
#   a and b  ->  if a is falsy, give back a; otherwise give back b
#   a or  b  ->  if a is truthy, give back a; otherwise give back b

print(0 or "default")          # 'default'
print("Beryl" or "default")    # 'Beryl'
print(1 and 2)                 # 2
print(0 and 2)                 # 0

# The everyday use - a fallback value:
user_name = ""
display = user_name or "Anonymous"
print(display)                 # Anonymous


print()


# --- SHORT-CIRCUITING -----------------------------------------------------
# Python stops evaluating as soon as the answer is certain. This lets you
# put a safety check first:

data = None
if data is not None and len(data) > 0:      # len(None) would crash...
    print("has data")
else:
    print("no data")                         # ...but it never runs

# Swap the order and you would get a TypeError. Order matters.


print()


# --- MEMBERSHIP: in / not in ----------------------------------------------
print("y" in "python")                  # True
print("z" not in "python")              # True
print(3 in [1, 2, 3])                   # True
print("name" in {"name": "Beryl"})      # True - checks the KEYS

# `in` on a list gets slower as the list grows; on a set or dict it stays
# fast no matter the size. File 12 explains why.


print()


# --- IDENTITY: is / is not ------------------------------------------------
# ==  asks "do these have the same VALUE?"
# is  asks "are these the very same OBJECT in memory?"

a = [1, 2, 3]
b = [1, 2, 3]
c = a

print(a == b)    # True  - same contents
print(a is b)    # False - two separate lists
print(a is c)    # True  - c is just another name for the same list

# Use `is` for exactly three things: None, True, False.
x = None
print(x is None)        # correct
print(x == None)        # works, but not idiomatic - do not write this

# Why it matters: small ints and short strings are cached and reused by
# Python, so `is` sometimes seems to work on them by accident.
small_1 = 100
small_2 = int("100")           # built at runtime, and STILL the same object
print(small_1 is small_2)      # True  - Python keeps one copy of -5 to 256

big_1 = 1000
big_2 = int("1000")            # above the cache, so this really is new
print(big_1 is big_2)          # False - same value, two different objects
print(big_1 == big_2)          # True  - == is what you actually wanted

# Same value, different answer, purely because of an implementation detail.
# That is exactly why you use == for values and `is` only for None/True/False.
#
# Watch out: writing `big_2 = 1000` instead would print True, not False.
# Two identical literals in ONE code block get stored once and shared, which
# is a second, separate trick on top of the -5..256 cache. That is why both
# lines above build the number at runtime - it is the only way to be sure
# you are looking at two genuinely different objects.


print()


# --- PRECEDENCE -----------------------------------------------------------
# Rough order, highest first:
#     **
#     -x (negation)
#     *  /  //  %
#     +  -
#     comparisons:  <  <=  >  >=  ==  !=  in  is
#     not
#     and
#     or

print(2 + 3 * 4)             # 14, not 20 - * binds tighter
print((2 + 3) * 4)           # 20
print(True or False and False)   # True  - `and` binds tighter than `or`
print((True or False) and False) # False

# When in doubt, add brackets. Nobody has ever been confused by too many.


# ==========================================================================
# EXERCISES
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """age = 20 and has_ticket = True. Print True only if the person is 18 or
    older AND has a ticket."""
    age = 20
    has_ticket = True
    print(age >= 18 and has_ticket)


def exercise_2():
    """score = 75. Using a single chained comparison, print True if the score
    is between 60 and 80 inclusive."""
    score = 75
    print(60 <= score <= 80)


def exercise_3():
    """Print the truthiness (True/False) of each of these using bool():
        0, "", "0", [], [0], None, " ", -1"""
    for value in (0, "", "0", [], [0], None, " ", -1):
        print(repr(value), bool(value))


def exercise_4():
    """nickname = "" and real_name = "Katherine". Using `or`, print the
    nickname if there is one, otherwise the real name."""
    nickname = ""
    real_name = "Katherine"
    print(nickname or real_name)

    nickname = "Kat"
    print(nickname or real_name)


def exercise_5():
    """Given values = None, safely print the number of items without
    crashing - print 0 if values is None. Use short-circuiting with `and`."""
    values = None
    count = values and len(values)
    print(count or 0)

    values = [10, 20, 30]
    count = values and len(values)
    print(count or 0)


def exercise_6():
    """list_a = [1,2,3] and list_b = [1,2,3]. Print the result of == and the
    result of `is`, and add a comment explaining why they differ."""
    list_a = [1, 2, 3]
    list_b = [1, 2, 3]
    list_c = list_a

    # == compares CONTENTS, so two lists holding the same items are equal.
    # `is` compares IDENTITY - whether they are one object or two. list_a and
    # list_b were built separately, so they are two objects that happen to
    # match. list_c is not a copy; it is a second name for the same list,
    # which is why appending through one name is visible through the other.
    print(list_a == list_b)
    print(list_a is list_b)
    print(list_a is list_c)

    list_c.append(4)
    print(list_a)


def exercise_7():
    """A user can post if they are logged in, not banned, and either an admin
    or the post's author. Set up four variables and print whether they can
    post. Use brackets to make the logic unambiguous."""
    logged_in = True
    banned = False
    is_admin = False
    is_author = True

    print(logged_in and not banned and (is_admin or is_author))

    banned = True
    print(logged_in and not banned and (is_admin or is_author))

    # Without the brackets Python reads it as
    #     (logged_in and not banned and is_admin) or is_author
    # because `and` binds tighter than `or` - so a banned stranger who
    # happens to be the author gets through.
    print(logged_in and not banned and is_admin or is_author)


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
SOLUTIONS - 06_operators.py
--------------------------------------------------------------------------

def exercise_1():
    age = 20
    has_ticket = True
    print(age >= 18 and has_ticket)         # True


def exercise_2():
    score = 75
    print(60 <= score <= 80)                # True


def exercise_3():
    for v in (0, "", "0", [], [0], None, " ", -1):
        print(repr(v), "->", bool(v))
    # False for 0, "", [], None
    # True  for "0", [0], " ", -1


def exercise_4():
    nickname = ""
    real_name = "Katherine"
    print(nickname or real_name)            # Katherine


def exercise_5():
    values = None
    count = values and len(values)
    print(count or 0)                       # 0, and no crash


def exercise_6():
    list_a = [1, 2, 3]
    list_b = [1, 2, 3]
    print(list_a == list_b)   # True  - same contents
    print(list_a is list_b)   # False - two separate objects in memory


def exercise_7():
    logged_in = True
    banned = False
    is_admin = False
    is_author = True
    can_post = logged_in and not banned and (is_admin or is_author)
    print(can_post)                         # True
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
