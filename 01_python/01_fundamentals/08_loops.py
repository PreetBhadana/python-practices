"""
08 - LOOPS

Doing something repeatedly. Two kinds:
    for   - "do this once for each item" (you know the collection)
    while - "keep doing this until something changes" (you don't know how many)

For beginners coming from other languages: Python's `for` is a for-EACH.
There is no `for (i = 0; i < n; i++)`. If you need the index, use enumerate.

Run me:              python3 08_loops.py
See the answers:     python3 08_loops.py --solutions
"""

import sys


# ==========================================================================
# LESSON
# ==========================================================================

# --- for OVER A COLLECTION ------------------------------------------------
for fruit in ["apple", "banana", "cherry"]:
    print("I like", fruit)

# Strings are collections of characters:
for letter in "cat":
    print(letter)


print()


# --- range() --------------------------------------------------------------
# range(stop)             0 up to stop-1
# range(start, stop)      start up to stop-1
# range(start, stop, step)

for i in range(5):
    print(i, end=" ")       # 0 1 2 3 4
print()

for i in range(2, 6):
    print(i, end=" ")       # 2 3 4 5
print()

for i in range(0, 10, 2):
    print(i, end=" ")       # 0 2 4 6 8
print()

for i in range(5, 0, -1):
    print(i, end=" ")       # 5 4 3 2 1  - counting down
print()

# The stop value is EXCLUDED, same rule as slicing. range(5) gives you five
# numbers starting at 0, and 5 is not one of them.
print(list(range(5)))


print()


# --- enumerate() - when you need the index too ----------------------------
colours = ["red", "green", "blue"]

# The clumsy way people write first:
for i in range(len(colours)):
    print(i, colours[i])

print("--")

# The Python way:
for i, colour in enumerate(colours):
    print(i, colour)

# Start counting at 1 instead of 0:
for i, colour in enumerate(colours, start=1):
    print(f"{i}. {colour}")


print()


# --- zip() - walking two collections together -----------------------------
names = ["Ada", "Grace", "Alan"]
ages = [36, 45, 41]

for name, age in zip(names, ages):
    print(f"{name} is {age}")

# zip stops at the SHORTEST one - no error, it just stops:
for a, b in zip([1, 2, 3], ["x", "y"]):
    print(a, b)      # only two rows


print()


# --- while ----------------------------------------------------------------
# Runs as long as the condition is true. YOU are responsible for making the
# condition eventually become false, or the program hangs forever.

count = 3
while count > 0:
    print("countdown:", count)
    count -= 1          # <- without this line, infinite loop
print("liftoff!")


# while is the right choice when you don't know the number of iterations:
balance = 100
years = 0
while balance < 150:
    balance *= 1.10     # 10% interest
    years += 1
print(f"Took {years} years to reach {balance:.2f}")


print()


# --- break AND continue ---------------------------------------------------
# break    - leave the loop entirely, right now
# continue - skip the rest of THIS iteration, go to the next one

for n in range(10):
    if n == 5:
        break
    print(n, end=" ")     # 0 1 2 3 4
print()

for n in range(10):
    if n % 2 == 0:
        continue          # skip evens
    print(n, end=" ")     # 1 3 5 7 9
print()

# break is how you search and stop early:
numbers = [4, 8, 15, 16, 23, 42]
for n in numbers:
    if n > 10:
        print("first number over 10:", n)
        break


print()


# --- for ... else - unusual but useful ------------------------------------
# The else block runs ONLY if the loop finished without hitting a break.
# Read it as "for ... if no break".

target = 99
for n in numbers:
    if n == target:
        print("found it")
        break
else:
    print(f"{target} is not in the list")     # this runs


print()


# --- NESTED LOOPS ---------------------------------------------------------
for row in range(1, 4):
    for col in range(1, 4):
        print(f"{row * col:3}", end="")
    print()          # newline at the end of each row

# Careful: a nested loop over two lists of 1000 does a million iterations.
# `break` only breaks the INNERMOST loop.


print()


# --- THE ACCUMULATOR PATTERN ----------------------------------------------
# Start with an empty total/list, add to it inside the loop. You will write
# this shape constantly.

total = 0
for n in [10, 20, 30]:
    total += n
print("total:", total)

squares = []
for n in range(1, 6):
    squares.append(n ** 2)
print("squares:", squares)

longest = ""
for word in ["hi", "hello", "hey"]:
    if len(word) > len(longest):
        longest = word
print("longest:", longest)

# Python has built-ins for many of these - prefer them when they fit:
print(sum([10, 20, 30]))
print(max(["hi", "hello", "hey"], key=len))


print()


# --- LOOPING OVER A DICTIONARY --------------------------------------------
person = {"name": "Beryl", "age": 27, "city": "Ahmedabad"}

for key in person:                    # iterating a dict gives you the KEYS
    print(key, "->", person[key])

for key, value in person.items():     # the usual way - both at once
    print(f"{key}: {value}")


print()


# --- A TRAP: MODIFYING A LIST WHILE LOOPING OVER IT -----------------------
# Do not do this - items get skipped because the indexes shift underneath you.
bad = [1, 2, 3, 4, 5, 6]
for n in bad[:]:          # the [:] makes a COPY to iterate over - safe
    if n % 2 == 0:
        bad.remove(n)
print("after removing evens:", bad)

# Better still, build a new list instead of mutating (see file 15):
original = [1, 2, 3, 4, 5, 6]
odds = [n for n in original if n % 2 != 0]
print("odds:", odds)


# ==========================================================================
# EXERCISES
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """Print the numbers 1 to 10, each on its own line."""
    for i in range(1, 11):
        print(i)


def exercise_2():
    """Print the 7 times table from 7x1 to 7x10, formatted like:
        7 x 1 = 7"""
    for i in range(1, 11):
        print(f"7 x {i} = {7 * i}")


def exercise_3():
    """Given nums = [3, 7, 2, 9, 4], find the largest number WITHOUT using
    max(). Print it. (Use the accumulator pattern.)"""
    nums = [3, 7, 2, 9, 4]

    # Start at the first item, not at 0. Starting at 0 looks fine here but
    # returns 0 for a list of all-negative numbers, which is in neither list.
    largest = nums[0]
    for n in nums:
        if n > largest:
            largest = n
    print(largest)

    negatives = [-3, -7, -2]
    largest = negatives[0]
    for n in negatives:
        if n > largest:
            largest = n
    print(largest)


def exercise_4():
    """Given words = ["apple", "fig", "banana", "kiwi"], use enumerate to
    print:   1. apple (5 letters)"""
    words = ["apple", "fig", "banana", "kiwi"]
    for i, word in enumerate(words, start=1):
        print(f"{i}. {word} ({len(word)} letters)")


def exercise_5():
    """Use zip to print a price list from these two lists:
        items  = ["tea", "coffee", "juice"]
        prices = [45, 120, 80]
    Expected:   tea costs 45"""
    items = ["tea", "coffee", "juice"]
    prices = [45, 120, 80]
    for item, price in zip(items, prices):
        print(f"{item} costs {price}")

    # If the lists ever drift out of step, zip just stops at the shorter
    # one and says nothing - juice would silently disappear from the menu.
    for item, price in zip(items, [45, 120]):
        print(f"{item} costs {price}")


def exercise_6():
    """Use a while loop to keep halving the number 1000 (integer division)
    until it reaches 0, printing each value. How many steps did it take?"""
    n = 1000
    steps = 0
    while n > 0:
        print(n)
        n = n // 2
        steps += 1
    print("steps:", steps)


def exercise_7():
    """FizzBuzz, the classic. For numbers 1 to 20, print:
        "Fizz" if divisible by 3
        "Buzz" if divisible by 5
        "FizzBuzz" if divisible by BOTH
        otherwise the number itself"""
    # Divisible by both means divisible by 15, and it MUST be tested first.
    # Put the %3 branch on top and 15 prints "Fizz" - the elif chain stops
    # at the first match, so the most specific case goes first.
    for n in range(1, 21):
        if n % 15 == 0:
            print("FizzBuzz")
        elif n % 3 == 0:
            print("Fizz")
        elif n % 5 == 0:
            print("Buzz")
        else:
            print(n)


def exercise_8():
    """Given nums = [4, 8, 15, 16, 23, 42], use a for/else to search for the
    number 15 and print "found" or "not found". Then search for 99."""
    nums = [4, 8, 15, 16, 23, 42]
    for target in (15, 99):
        for n in nums:
            if n == target:
                print(target, "found")
                break
        else:
            print(target, "not found")


def exercise_9():
    """Print this triangle using nested loops:
        *
        **
        ***
        ****
        *****"""
    for row in range(1, 6):
        for _ in range(row):
            print("*", end="")
        print()

    for row in range(1, 6):
        print("*" * row)


# ==========================================================================
# RUNNER
# ==========================================================================

EXERCISES = [exercise_1, exercise_2, exercise_3, exercise_4, exercise_5,
             exercise_6, exercise_7, exercise_8, exercise_9]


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
SOLUTIONS - 08_loops.py
--------------------------------------------------------------------------

def exercise_1():
    for i in range(1, 11):
        print(i)


def exercise_2():
    for i in range(1, 11):
        print(f"7 x {i} = {7 * i}")


def exercise_3():
    nums = [3, 7, 2, 9, 4]
    largest = nums[0]
    for n in nums:
        if n > largest:
            largest = n
    print(largest)          # 9


def exercise_4():
    words = ["apple", "fig", "banana", "kiwi"]
    for i, w in enumerate(words, start=1):
        print(f"{i}. {w} ({len(w)} letters)")


def exercise_5():
    items = ["tea", "coffee", "juice"]
    prices = [45, 120, 80]
    for item, price in zip(items, prices):
        print(f"{item} costs {price}")


def exercise_6():
    n = 1000
    steps = 0
    while n > 0:
        print(n)
        n = n // 2
        steps += 1
    print("steps:", steps)      # 10


def exercise_7():
    for n in range(1, 21):
        if n % 15 == 0:            # check BOTH first - order matters
            print("FizzBuzz")
        elif n % 3 == 0:
            print("Fizz")
        elif n % 5 == 0:
            print("Buzz")
        else:
            print(n)


def exercise_8():
    nums = [4, 8, 15, 16, 23, 42]
    for target in (15, 99):
        for n in nums:
            if n == target:
                print(target, "found")
                break
        else:
            print(target, "not found")


def exercise_9():
    for row in range(1, 6):
        for _ in range(row):
            print("*", end="")
        print()
    # or simply:  print("*" * row)
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
