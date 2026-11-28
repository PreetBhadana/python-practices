"""
02 - PYDANTIC MODELS : EXTRA PRACTICE QUESTIONS (ANSWERED)

Not the lesson exercises. lesson.py uses books; this file uses a gym, a
shop and a booking system, so the ideas repeat but the code does not.

    Lesson A  (Q1-Q4)    field_validator and model_validator
    Lesson B  (Q5-Q8)    nested models and enums
    Lesson C  (Q9-Q15)   computed_field, ConfigDict, PATCH, bulk validation

Every question is answered. The question is the docstring, the answer is
the code under it.

    1. Run it:  python3 practice_questions.py
    2. Read the output, then read the code that produced it.
    3. Change something and run it again. Break it on purpose.

The 12 exercises in lesson.py are still blank - do those to practise
writing from nothing.

Run me:   python3 practice_questions.py
"""

# pyright: reportArgumentType=false
# pyright: reportCallIssue=false
# pyright: reportAttributeAccessIssue=false

import json
from enum import Enum
from typing import List, Optional

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import (BaseModel, ConfigDict, Field, ValidationError,
                      computed_field, field_validator, model_validator)

app = FastAPI()
client = TestClient(app)


# ==========================================================================
# LESSON A - field_validator and model_validator
# ==========================================================================


def question_1():
    """A coupon code must be UPPERCASE and contain no spaces.
    Write a model `Coupon` with fields code (str) and percent_off (int,
    Field 1..100). Add a field_validator on `code` that raises ValueError
    if the code is not uppercase or contains a space.
    Show: one valid coupon printed, and the error message for "summer 20"."""
    class Coupon(BaseModel):
        code: str
        percent_off: int = Field(ge=1, le=100)

        @field_validator("code")
        @classmethod
        def code_shape(cls, value: str) -> str:
            if value != value.upper():
                raise ValueError("code must be uppercase")
            if " " in value:
                raise ValueError("code must not contain spaces")
            return value

    print(Coupon(code="SUMMER20", percent_off=20).model_dump())

    try:
        Coupon(code="summer 20", percent_off=20)
    except ValidationError as e:
        print(e.errors()[0]["loc"], e.errors()[0]["msg"])


def question_2():
    """A validator can CHANGE the value, not only reject it.
    Write a model `Address` with a `city` field. Add a field_validator that
    strips whitespace and title-cases it, so "  new  delhi " becomes
    "New  Delhi". Print the cleaned value.
    Then say in a print(): why would ConfigDict(str_strip_whitespace=True)
    not have been enough here?"""
    class Address(BaseModel):
        city: str

        @field_validator("city")
        @classmethod
        def clean_city(cls, value: str) -> str:
            return value.strip().title()

    print(repr(Address(city="  new  delhi ").city))
    print("str_strip_whitespace only trims the ends, it cannot change case")


def question_3():
    """Two fields that must agree need a model_validator, not a
    field_validator.
    Write `Booking` with start_hour (int, 0..23) and end_hour (int, 0..23).
    Use @model_validator(mode="after") to reject end_hour <= start_hour.
    Show a good booking and the ValidationError for a bad one."""
    class Booking(BaseModel):
        start_hour: int = Field(ge=0, le=23)
        end_hour: int = Field(ge=0, le=23)

        @model_validator(mode="after")
        def end_after_start(self):
            if self.end_hour <= self.start_hour:
                raise ValueError("end_hour must be after start_hour")
            return self

    print(Booking(start_hour=9, end_hour=11).model_dump())

    try:
        Booking(start_hour=18, end_hour=18)
    except ValidationError as e:
        print(e.errors()[0]["msg"])


def question_4():
    """A field that is required only SOMETIMES.
    Write `Payment` with method (str: "cash" or "card") and card_last4
    (Optional[str] = None). With a model_validator, reject a card payment
    that has no card_last4, and reject a cash payment that HAS one.
    Print exc.errors()[0]["loc"] for the failure and explain, in a print(),
    why that loc is empty."""
    class Payment(BaseModel):
        method: str
        card_last4: Optional[str] = None

        @model_validator(mode="after")
        def card_rules(self):
            if self.method == "card" and self.card_last4 is None:
                raise ValueError("card payments need card_last4")
            if self.method == "cash" and self.card_last4 is not None:
                raise ValueError("cash payments must not have card_last4")
            return self

    print(Payment(method="card", card_last4="4242").model_dump())
    print(Payment(method="cash").model_dump())

    try:
        Payment(method="card")
    except ValidationError as e:
        print("loc =", e.errors()[0]["loc"])

    print("empty loc: the failure is about the combination, not one field")


# ==========================================================================
# LESSON B - nested models and enums
# ==========================================================================


def question_5():
    """Models inside models.
    Write `Instructor` (name, years_experience: int) and `Equipment`
    (name, quantity: int). Then `GymClass` with title (str),
    instructor (Instructor) and equipment (List[Equipment]).
    Build one from a single nested DICT - do not construct the inner models
    by hand. Then print gym_class.instructor.name and the quantity of the
    second piece of equipment."""
    class Instructor(BaseModel):
        name: str
        years_experience: int

    class Equipment(BaseModel):
        name: str
        quantity: int

    class GymClass(BaseModel):
        title: str
        instructor: Instructor
        equipment: List[Equipment]

    raw = {
        "title": "Morning HIIT",
        "instructor": {"name": "Asha", "years_experience": 6},
        "equipment": [
            {"name": "kettlebell", "quantity": 12},
            {"name": "mat", "quantity": 20},
        ],
    }

    gym_class = GymClass(**raw)

    print(gym_class.instructor.name)
    print(gym_class.equipment[1].quantity)
    print(type(gym_class.instructor).__name__)


def question_6():
    """Nested errors tell you exactly where the problem is.
    Using the models from Q5, build a GymClass where the instructor has
    years_experience = "many" and the FIRST equipment item is missing its
    quantity. Catch the ValidationError and print, for each error, the
    dotted path - e.g. "instructor.years_experience" - with its type.
    How many errors came back?"""
    class Instructor(BaseModel):
        name: str
        years_experience: int

    class Equipment(BaseModel):
        name: str
        quantity: int

    class GymClass(BaseModel):
        title: str
        instructor: Instructor
        equipment: List[Equipment]

    bad = {
        "title": "Morning HIIT",
        "instructor": {"name": "Asha", "years_experience": "many"},
        "equipment": [{"name": "kettlebell"}, {"name": "mat", "quantity": 20}],
    }

    try:
        GymClass(**bad)
    except ValidationError as e:
        print(e.error_count(), "errors")
        for err in e.errors():
            print(".".join(str(p) for p in err["loc"]), "->", err["type"])


def question_7():
    """A fixed set of allowed values.
    Write `Difficulty(str, Enum)` with BEGINNER, INTERMEDIATE and ADVANCED.
    Use it in a model `Workout` (name, level: Difficulty).
    Show three things:
      a) passing the plain string "beginner" and what you get back
      b) that "expert" is rejected, and what the error message lists
      c) type(workout.level) and workout.level.value"""
    class Difficulty(str, Enum):
        BEGINNER = "beginner"
        INTERMEDIATE = "intermediate"
        ADVANCED = "advanced"

    class Workout(BaseModel):
        name: str
        level: Difficulty

    w = Workout(name="Core blast", level="beginner")

    print(w.level)
    print(type(w.level).__name__, w.level.value)
    print(w.model_dump())

    try:
        Workout(name="Core blast", level="expert")
    except ValidationError as e:
        print(e.errors()[0]["msg"])


def question_8():
    """Why (str, Enum) and not just Enum.
    Make `Colour(str, Enum)` with RED and BLUE, and `Shade(Enum)` with
    LIGHT and DARK. Put each in its own small model and build one of each.
    Compare FOUR things side by side:
      a) model_dump_json()  on both
      b) obj.colour == "red"   vs   obj.shade == "light"
      c) obj.colour.upper()    vs   obj.shade.upper()
      d) json.dumps(obj.model_dump())  on both
    Three of those four behave the same; one pair does not, and (d) is the
    one that bites in real code. Print all of them, then write a print()
    saying which enum style to use in an API and why."""
    class Colour(str, Enum):
        RED = "red"
        BLUE = "blue"

    class Shade(Enum):
        LIGHT = "light"
        DARK = "dark"

    class Paint(BaseModel):
        colour: Colour

    class Wall(BaseModel):
        shade: Shade

    paint = Paint(colour="red")
    wall = Wall(shade="light")

    print(f"{'a) json str':<16} {paint.model_dump_json()}")
    print(f"{'a) json plain':<16} {wall.model_dump_json()}")
    print(f"{'b) == str':<16} {paint.colour == 'red'}")
    print(f"{'b) == plain':<16} {wall.shade == 'light'}")
    print(f"{'c) upper str':<16} {paint.colour.upper()}")

    try:
        print(f"{'c) upper plain':<16} {wall.shade.upper()}")
    except AttributeError as e:
        print(f"{'c) upper plain':<16} AttributeError: {e}")

    print(f"{'d) dumps str':<16} {json.dumps(paint.model_dump())}")

    try:
        print(f"{'d) dumps plain':<16} {json.dumps(wall.model_dump())}")
    except TypeError as e:
        print(f"{'d) dumps plain':<16} TypeError: {e}")

    print("use (str, Enum): it IS a str, so anything outside Pydantic works")


# ==========================================================================
# LESSON C - computed_field, ConfigDict, PATCH, bulk validation
# ==========================================================================


def question_9():
    """A value you calculate instead of storing.
    Write `CartItem` (name, price: float, qty: int) and `Cart` with
    items: List[CartItem]. Give Cart two @computed_field properties:
    total_items (sum of qty) and grand_total (sum of price * qty, rounded
    to 2 places). Build a cart with three items and print model_dump()."""
    class CartItem(BaseModel):
        name: str
        price: float
        qty: int

    class Cart(BaseModel):
        items: List[CartItem]

        @computed_field
        @property
        def total_items(self) -> int:
            return sum(item.qty for item in self.items)

        @computed_field
        @property
        def grand_total(self) -> float:
            return round(sum(item.price * item.qty for item in self.items), 2)

    cart = Cart(items=[
        {"name": "mat", "price": 24.5, "qty": 2},
        {"name": "bottle", "price": 9.99, "qty": 3},
        {"name": "towel", "price": 5.0, "qty": 1},
    ])

    print(cart.total_items)
    print(cart.grand_total)
    print(cart.model_dump())


def question_10():
    """Prove why @computed_field exists.
    Write the SAME tiny model twice: once with a plain @property called
    `label`, once with @computed_field above the @property.
    Print model_dump() for both, side by side, and point out the
    difference in a print()."""
    class Plain(BaseModel):
        first: str
        last: str

        @property
        def label(self) -> str:
            return self.first + " " + self.last

    class Computed(BaseModel):
        first: str
        last: str

        @computed_field
        @property
        def label(self) -> str:
            return self.first + " " + self.last

    p = Plain(first="Asha", last="Rao")
    c = Computed(first="Asha", last="Rao")

    print(f"{'plain .label':<16} {p.label}")
    print(f"{'plain dump':<16} {p.model_dump()}")
    print(f"{'computed .label':<16} {c.label}")
    print(f"{'computed dump':<16} {c.model_dump()}")
    print("a bare property is not a field, so model_dump() leaves it out")


def question_11():
    """Catch a typo instead of silently losing it.
    Write `Member` with email (str) and full_name (str), using
    model_config = ConfigDict(extra="forbid").
    Build one with "full_nmae" (a typo). Catch the ValidationError and
    print how many errors there are and the "type" and "loc" of each.
    Then build the SAME bad data against a model WITHOUT extra="forbid"
    and print model_dump() to show what happens by default."""
    class Member(BaseModel):
        model_config = ConfigDict(extra="forbid")

        email: str
        full_name: str

    class LooseMember(BaseModel):
        email: str
        full_name: str = "unknown"

    bad = {"email": "a@b.com", "full_nmae": "Asha Rao"}

    try:
        Member(**bad)
    except ValidationError as e:
        print(e.error_count(), "errors")
        for err in e.errors():
            print(err["type"], err["loc"])

    print(LooseMember(**bad).model_dump())


def question_12():
    """Two more whole-model settings.
    Write `ApiConfig` with model_config = ConfigDict(str_strip_whitespace=True,
    frozen=True) and fields base_url (str) and env (str).
    Show: the stripped values with repr(), and the error type you get when
    you try to assign a new base_url afterwards."""
    class ApiConfig(BaseModel):
        model_config = ConfigDict(str_strip_whitespace=True, frozen=True)

        base_url: str
        env: str

    cfg = ApiConfig(base_url="  https://api.example.com  ", env=" prod ")

    print(repr(cfg.base_url))
    print(repr(cfg.env))

    try:
        cfg.base_url = "https://other.example.com"
    except ValidationError as e:
        print(e.errors()[0]["type"])


def question_13():
    """Constraints are checked at creation only - unless you say otherwise.
    Write `Thermostat` with target_c: int = Field(ge=5, le=30).
    Part 1: no special config. Create one, then set t.target_c = 500 and
            print it - no error.
    Part 2: the same model with ConfigDict(validate_assignment=True).
            Do the same and catch the ValidationError.
    Print both results so the difference is visible."""
    class Thermostat(BaseModel):
        target_c: int = Field(ge=5, le=30)

    class StrictThermostat(BaseModel):
        model_config = ConfigDict(validate_assignment=True)

        target_c: int = Field(ge=5, le=30)

    t = Thermostat(target_c=21)
    t.target_c = 500
    print("part 1", t.target_c, "- no error")

    s = StrictThermostat(target_c=21)
    try:
        s.target_c = 500
    except ValidationError as e:
        print("part 2", e.errors()[0]["type"])


def question_14():
    """A real PATCH endpoint.
    MEMBERS = {1: {"id": 1, "name": "Asha", "city": "Pune", "plan": "gold"}}
    Build a FastAPI app with PATCH /members/{member_id} taking a
    `MemberUpdate` model where name, city and plan are all Optional.
    Apply only the sent fields using model_dump(exclude_unset=True).
    Prove three things:
      a) PATCH {"city": "Mumbai"} changes the city and leaves name and plan
      b) PATCH {} changes nothing
      c) model_dump(exclude_unset=True) and model_dump(exclude_none=True)
         give DIFFERENT answers when the client sends {"plan": null}
         - print both and say which one a PATCH should use."""
    MEMBERS = {1: {"id": 1, "name": "Asha", "city": "Pune", "plan": "gold"}}

    class MemberUpdate(BaseModel):
        name: Optional[str] = None
        city: Optional[str] = None
        plan: Optional[str] = None

    @app.patch("/question_14/members/{member_id}")
    def patch_member(member_id: int, update: MemberUpdate):
        stored = MEMBERS[member_id]
        stored.update(update.model_dump(exclude_unset=True))
        return stored

    print("before", MEMBERS[1])
    print(client.patch("/question_14/members/1", json={"city": "Mumbai"}).json())
    print(client.patch("/question_14/members/1", json={}).json())

    sent_null = MemberUpdate(plan=None)
    print("exclude_unset", sent_null.model_dump(exclude_unset=True))
    print("exclude_none ", sent_null.model_dump(exclude_none=True))
    print("PATCH uses exclude_unset: plan=null was sent on purpose")


def question_15():
    """Validate many rows without one bad row stopping the rest.
    Write `Attendance` with member_id (int) and minutes (int, Field ge=0,
    le=600). Given this list of JSON STRINGS:

        '{"member_id": 1, "minutes": 45}'
        '{"member_id": 2, "minutes": 9999}'
        '{"member_id": "x", "minutes": "y"}'
        '{"minutes": 30}'
        'broken{'
        '{"member_id": 6, "minutes": 0}'

    use Attendance.model_validate_json in a loop. Collect accepted objects
    and, for each rejected row, its row number (starting at 1), its
    error_count() and the list of failing field paths.
    Print both lists. Which row produced an EMPTY field path, and why?"""
    class Attendance(BaseModel):
        member_id: int
        minutes: int = Field(ge=0, le=600)

    RAW = [
        '{"member_id": 1, "minutes": 45}',
        '{"member_id": 2, "minutes": 9999}',
        '{"member_id": "x", "minutes": "y"}',
        '{"minutes": 30}',
        "broken{",
        '{"member_id": 6, "minutes": 0}',
    ]

    accepted = []
    rejected = []

    for row, raw in enumerate(RAW, start=1):
        try:
            accepted.append(Attendance.model_validate_json(raw))
        except ValidationError as e:
            rejected.append({
                "row": row,
                "errors": e.error_count(),
                "fields": [".".join(str(p) for p in err["loc"])
                           for err in e.errors()],
            })

    for item in accepted:
        print("ok  ", item.model_dump())

    for bad in rejected:
        print("bad ", bad)

    print("row 5 has an empty path: 'broken{' never parsed as JSON at all")


# ==========================================================================
# RUNNER
# ==========================================================================

QUESTIONS = [question_1, question_2, question_3, question_4, question_5,
             question_6, question_7, question_8, question_9, question_10,
             question_11, question_12, question_13, question_14, question_15]


def run_questions():
    print()
    print("=" * 74)
    print("02 PYDANTIC MODELS - EXTRA PRACTICE QUESTIONS (ANSWERED)")
    print("=" * 74)
    for fn in QUESTIONS:
        print()
        print(">> " + fn.__name__)
        for line in (fn.__doc__ or "").strip("\n").rstrip().splitlines():
            print("   " + (line[4:] if line.startswith("    ") else line.strip()))
        print("   " + "-" * 68)
        fn()


if __name__ == "__main__":
    run_questions()
