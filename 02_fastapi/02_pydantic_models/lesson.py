"""
02 - PYDANTIC MODELS

Pydantic is where FastAPI's validation actually lives. A model is a class
describing the SHAPE of your data; Pydantic enforces it at runtime and
FastAPI turns it into request parsing, response serialisation and
documentation.

IMPORTANT: this is Pydantic **v2** (2.10 is installed here). Most older
tutorials show v1, and the differences will bite you:

    v1                          v2
    @validator                  @field_validator
    @root_validator             @model_validator
    class Config:               model_config = ConfigDict(...)
    .dict()                     .model_dump()
    .json()                     .model_dump_json()
    .parse_obj()                .model_validate()
    regex=                      pattern=

Run me:              python3 lesson.py
See the answers:     python3 lesson.py --solutions
"""

# --- a note on the red squiggles your editor may show ---------------------
#
# This file DELIBERATELY passes "wrong" types - User(id="7"), a missing
# required field, Article(status="published") - because demonstrating what
# Pydantic does with them is the entire point of the lesson.
#
# A static type checker (Pylance/Pyright) only reads the declared types. It
# cannot know that Pydantic converts "7" to 7 at runtime, or accepts a field
# by its alias, so it flags every one of those lines as an error. They are
# false alarms HERE, and the lines below switch them off for this file only.
#
# Your own practice.py keeps full checking, which is what you want.
#
# pyright: reportArgumentType=false
# pyright: reportCallIssue=false
# pyright: reportOptionalMemberAccess=false

import json
import sys
from datetime import date
from enum import Enum
from typing import Dict, List, Optional

from fastapi import FastAPI, status
from fastapi.testclient import TestClient
from pydantic import (BaseModel, ConfigDict, Field, ValidationError,
                      computed_field, field_validator, model_validator)


def heading(title):
    print()
    print("-" * 70)
    print(title)
    print("-" * 70)


def show(response, label=""):
    try:
        body = json.dumps(response.json())
    except Exception:
        body = response.text[:60]
    print(f"  {label:<32}{response.status_code}  {body[:95]}")


# ==========================================================================
# LESSON
# ==========================================================================

heading("1. A model is a class describing a shape")


class User(BaseModel):
    id: int
    name: str
    email: str
    age: int
    is_active: bool = True              # a default makes it optional


user = User(id=1, name="Ada", email="ada@example.com", age=36)
print(f"  {user}")
print(f"  attribute access     {user.name!r}  {user.age}")
print(f"  model_dump()         {user.model_dump()}")
print(f"  model_dump_json()    {user.model_dump_json()}")

# Pydantic COERCES where it is safe and unambiguous:
coerced = User(id="7", name="Bob", email="b@x.com", age="29", is_active="yes")
print(f"  '7' -> {coerced.id!r}, '29' -> {coerced.age!r}, "
      f"'yes' -> {coerced.is_active!r}")

# But refuses where it is not:
try:
    User(id="abc", name="X", email="x@x.com", age=1)
except ValidationError as e:
    error = e.errors()[0]
    print(f"  'abc' as id -> {error['type']}: {error['msg']}")

print("""
  The model is the single definition of what valid data looks like. You
  write it once and get parsing, validation, serialisation and the
  OpenAPI schema from it.""")


heading("2. Required vs optional - the three cases people confuse")


class Config(BaseModel):
    required_field: str                        # must be provided
    optional_with_default: str = "default"     # may be omitted
    nullable: Optional[str] = None             # may be omitted OR null
    required_but_nullable: Optional[str]       # MUST be given, may be null


print(f"  all given      {Config(required_field='a', nullable=None, required_but_nullable=None)}")
try:
    Config(required_field="a")
except ValidationError as e:
    print(f"  omitting required_but_nullable -> "
          f"{[err['loc'][0] for err in e.errors()]} missing")

print("""
  Optional[str] does NOT mean "optional". It means "may be None".
  A field is optional only when it has a DEFAULT.
      Optional[str]          required, may be null
      Optional[str] = None   optional, may be null""")


heading("3. Field() - constraints and metadata")


class Product(BaseModel):
    name: str = Field(min_length=1, max_length=100,
                      description="Display name")
    price: float = Field(gt=0, description="Must be positive")
    quantity: int = Field(default=0, ge=0, le=10_000)
    sku: str = Field(pattern=r"^[A-Z]{3}-\d{4}$", examples=["ABC-1234"])
    discount: float = Field(default=0.0, ge=0, le=100)
    tags: List[str] = Field(default_factory=list, max_length=5)


good = Product(name="Widget", price=19.99, sku="WID-0001", tags=["new"])
print(f"  valid: {good.model_dump()}")

for label, kwargs in [
    ("empty name", dict(name="", price=1, sku="ABC-1234")),
    ("negative price", dict(name="X", price=-5, sku="ABC-1234")),
    ("bad sku", dict(name="X", price=1, sku="nope")),
    ("discount 150", dict(name="X", price=1, sku="ABC-1234", discount=150)),
]:
    try:
        Product(**kwargs)
        print(f"  {label:<16} accepted?!")
    except ValidationError as e:
        print(f"  {label:<16} rejected: {e.errors()[0]['msg']}")

print("""
  Note default_factory=list, not default=[]. Same mutable-default trap as
  python_practice file 14 - Pydantic would actually handle a shared list
  safely, but default_factory states the intent and is the habit to keep.

  Constraints:  gt ge lt le  min_length max_length  pattern
                multiple_of  max_digits decimal_places""")


heading("4. Validators - rules a constraint cannot express")


class Registration(BaseModel):
    username: str = Field(min_length=3, max_length=20)
    email: str
    password: str = Field(min_length=8)
    password_confirm: str
    birth_date: date

    @field_validator("username")
    @classmethod
    def username_is_alphanumeric(cls, value: str) -> str:
        """Runs for ONE field. Must return the (possibly changed) value."""
        if not value.replace("_", "").isalnum():
            raise ValueError("username may contain only letters, "
                             "digits and underscores")
        return value.lower()                 # normalising here is common

    @field_validator("email")
    @classmethod
    def email_looks_valid(cls, value: str) -> str:
        # The `email-validator` package gives you EmailStr, which does this
        # properly. It is not installed here, so a simple check stands in.
        if value.count("@") != 1 or "." not in value.split("@")[1]:
            raise ValueError("not a valid email address")
        return value.lower()

    @field_validator("birth_date")
    @classmethod
    def must_be_in_the_past(cls, value: date) -> date:
        if value >= date.today():
            raise ValueError("birth_date must be in the past")
        return value

    @model_validator(mode="after")
    def passwords_match(self):
        """Runs on the WHOLE model, after every field passed. Use it when
        a rule involves more than one field."""
        if self.password != self.password_confirm:
            raise ValueError("passwords do not match")
        return self


ok = Registration(username="Ada_L", email="ADA@Example.COM",
                  password="supersecret", password_confirm="supersecret",
                  birth_date=date(1990, 5, 1))
print(f"  valid, normalised: username={ok.username!r} email={ok.email!r}")

for label, change in [
    ("bad username", {"username": "ada!"}),
    ("bad email", {"email": "not-an-email"}),
    ("mismatched passwords", {"password_confirm": "different"}),
    ("future birth date", {"birth_date": date(2099, 1, 1)}),
]:
    data = dict(username="ada", email="a@b.com", password="supersecret",
                password_confirm="supersecret", birth_date=date(1990, 5, 1))
    data.update(change)
    try:
        Registration(**data)
        print(f"  {label:<22} accepted?!")
    except ValidationError as e:
        print(f"  {label:<22} {e.errors()[0]['msg'].replace('Value error, ', '')}")

print("""
  field_validator(mode="before")  runs on the RAW input, before coercion
  field_validator(mode="after")   runs on the converted value (default)
  model_validator(mode="after")   runs once, with every field available

  Raise ValueError inside a validator. Pydantic catches it and turns it
  into a proper validation error - and FastAPI into a 422 response.""")


heading("5. Nested models")


class Address(BaseModel):
    street: str
    city: str
    postcode: str
    country: str = "India"


class Company(BaseModel):
    name: str
    address: Address


class Employee(BaseModel):
    name: str
    age: int
    home: Address
    employer: Optional[Company] = None
    previous_addresses: List[Address] = Field(default_factory=list)


payload = {
    "name": "Ada",
    "age": 36,
    "home": {"street": "1 Main St", "city": "Pune", "postcode": "411001"},
    "employer": {"name": "Analytical Engines",
                 "address": {"street": "2 Side St", "city": "Mumbai",
                             "postcode": "400001"}},
    "previous_addresses": [
        {"street": "3 Old Rd", "city": "Delhi", "postcode": "110001"}],
}

employee = Employee(**payload)
print(f"  employee.home.city            {employee.home.city}")
print(f"  employee.employer.address.city {employee.employer.address.city}")
print(f"  previous[0] is an Address:    {isinstance(employee.previous_addresses[0], Address)}")
print(f"  country defaulted:            {employee.home.country!r}")

# Errors from deep inside report the full path:
bad = json.loads(json.dumps(payload))
bad["employer"]["address"]["postcode"] = 400001          # an int, not a str
bad["employer"]["address"]["city"] = None
try:
    Employee(**bad)
except ValidationError as e:
    for err in e.errors():
        print(f"  error at {'.'.join(str(p) for p in err['loc'])}: {err['msg']}")


heading("6. Enums and constrained choices")


class Status(str, Enum):
    """Inheriting from str makes it JSON-serialisable and comparable to
    strings - the usual choice for an API."""
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class Article(BaseModel):
    title: str
    status: Status = Status.DRAFT
    priority: int = Field(default=1, ge=1, le=5)


article = Article(title="Hello", status="published")
print(f"  coerced string -> enum: {article.status!r}")
print(f"  compares to str:        {article.status == 'published'}")
print(f"  serialises as a string: {article.model_dump_json()}")

try:
    Article(title="X", status="deleted")
except ValidationError as e:
    print(f"  invalid choice: {e.errors()[0]['msg'][:70]}")


heading("7. Computed fields and model config")


class Order(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,      # trim every string automatically
        validate_assignment=True,       # re-validate when you assign later
        extra="forbid",                 # reject unknown keys
        frozen=False,
    )

    item: str
    unit_price: float = Field(gt=0)
    quantity: int = Field(gt=0)

    @computed_field
    @property
    def total(self) -> float:
        """Appears in model_dump() and in the OpenAPI schema."""
        return round(self.unit_price * self.quantity, 2)


order = Order(item="  Widget  ", unit_price=19.99, quantity=3)
print(f"  whitespace stripped: {order.item!r}")
print(f"  computed total:      {order.total}")
print(f"  model_dump:          {order.model_dump()}")

try:
    Order(item="X", unit_price=1, quantity=1, colour="red")
except ValidationError as e:
    print(f"  extra='forbid':      {e.errors()[0]['msg']}")

try:
    order.quantity = -5
except ValidationError as e:
    print(f"  validate_assignment: {e.errors()[0]['msg']}")

print("""
  Useful ConfigDict options:
      extra="forbid"            reject unknown fields (catches typos)
      extra="ignore"            silently drop them (the default)
      str_strip_whitespace      trim all strings
      validate_assignment       check on later assignment too
      frozen=True               immutable, and hashable
      populate_by_name          accept both the alias and the field name""")


heading("8. Aliases - when the JSON does not match your Python")


class ApiResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: int = Field(alias="userId")
    first_name: str = Field(alias="firstName")
    is_active: bool = Field(alias="isActive", default=True)


from_js = ApiResponse(userId=1, firstName="Ada")
print(f"  parsed camelCase JSON -> {from_js.user_id}, {from_js.first_name!r}")

from_python = ApiResponse(user_id=2, first_name="Bob")   # populate_by_name
print(f"  also accepts snake_case -> {from_python.user_id}")

print(f"  dump by field name:  {from_js.model_dump()}")
print(f"  dump by alias:       {from_js.model_dump(by_alias=True)}")

print("""
  This is how you speak camelCase to a JavaScript front end while
  keeping snake_case in your Python.""")


heading("9. Using models in FastAPI - the whole point")

app = FastAPI(title="Models API")
client = TestClient(app)

DB: Dict[int, dict] = {}


class ItemCreate(BaseModel):
    """What the CLIENT may send. Note: no id - the server assigns that."""
    name: str = Field(min_length=1, max_length=50)
    price: float = Field(gt=0)
    tags: List[str] = Field(default_factory=list)


class ItemPublic(BaseModel):
    """What the SERVER returns. Note: no secret_code."""
    id: int
    name: str
    price: float
    tags: List[str]


@app.post("/items", response_model=ItemPublic,
          status_code=status.HTTP_201_CREATED)
def create_item(item: ItemCreate):
    """A Pydantic model as a parameter = the REQUEST BODY, parsed and
    validated. response_model = what comes back, filtered and documented."""
    new_id = max(DB) + 1 if DB else 1
    DB[new_id] = {**item.model_dump(), "id": new_id,
                  "secret_code": "do-not-leak"}
    return DB[new_id]           # the secret is stripped by response_model


show(client.post("/items", json={"name": "Widget", "price": 19.99,
                                 "tags": ["new"]}), "valid POST")
print(f"  stored internally:  {DB[1]}")
print(f"  returned to client: {client.post('/items', json={'name': 'B', 'price': 1}).json()}")
print("  ^ secret_code never leaves the server - response_model filtered it")

show(client.post("/items", json={"name": "", "price": -5}), "invalid POST")
errors = client.post("/items", json={"name": "", "price": -5}).json()["detail"]
for err in errors:
    print(f"    {'.'.join(str(p) for p in err['loc'])}: {err['msg']}")

show(client.post("/items", json={"name": "X"}), "missing price")

print("""
  Separate models for input and output is the pattern worth learning:

      ItemCreate   what a client may send      (no id, no internal fields)
      ItemUpdate   all fields optional         (for PATCH)
      ItemPublic   what you return             (no secrets)
      ItemInDB     what you store              (hashed password, etc)

  It is more classes, and it is the thing that stops you accidentally
  returning a password hash or letting a client set their own id.""")


heading("10. Partial updates with PATCH")


class ItemUpdate(BaseModel):
    """Every field optional - the client sends only what changes."""
    name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    price: Optional[float] = Field(default=None, gt=0)
    tags: Optional[List[str]] = None


@app.patch("/items/{item_id}", response_model=ItemPublic)
def update_item(item_id: int, changes: ItemUpdate):
    stored = DB[item_id]
    # exclude_unset: only the keys the client actually sent. Without it,
    # omitted fields would arrive as None and wipe the stored values.
    updates = changes.model_dump(exclude_unset=True)
    stored.update(updates)
    return stored


print(f"  before: {DB[1]['name']!r} / {DB[1]['price']}")
show(client.patch("/items/1", json={"price": 29.99}), "PATCH price only")
print(f"  after:  {DB[1]['name']!r} / {DB[1]['price']}  <- name untouched")

print("""
  model_dump() options worth knowing:
      exclude_unset=True     only what was explicitly provided
      exclude_none=True      drop None values
      exclude={"password"}   drop named fields
      include={"id","name"}  keep only these
      by_alias=True          use the aliases""")


heading("11. Validating data that is not a request")

# Pydantic is useful well beyond FastAPI - config files, CSV rows, any
# external data you do not trust.

raw_rows = [
    '{"name": "Ada", "price": 10.5, "tags": []}',
    '{"name": "", "price": 10.5}',
    '{"name": "Bob", "price": "free"}',
    '{"name": "Cy", "price": 3}',
]

accepted, rejected = [], []
for row in raw_rows:
    try:
        accepted.append(ItemCreate.model_validate_json(row))
    except ValidationError as e:
        rejected.append((row[:30], e.error_count()))

print(f"  accepted {len(accepted)}, rejected {len(rejected)}")
for row, count in rejected:
    print(f"    {row}... ({count} error(s))")

print("""
  Entry points:
      Model(**data)                  from keyword arguments
      Model.model_validate(dict)     from a dict
      Model.model_validate_json(str) from a JSON string

  Think of a Pydantic model as a gate: untrusted data goes in, and only
  valid, typed objects come out the other side.""")


heading("12. The schema Pydantic generates")

schema = ItemCreate.model_json_schema()
print(f"  {json.dumps(schema, indent=2)[:420]}")
print("  ...")
print("""
  This is what ends up in /openapi.json, which is what renders /docs -
  constraints, descriptions, examples and all. One model definition
  drives validation, serialisation AND documentation.""")


# ==========================================================================
# EXERCISES
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """Write a BaseModel `Book` with title (str), author (str), year (int)
    and in_stock (bool, default True). Create one, print it, and print
    model_dump() and model_dump_json()."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from pydantic import BaseModel

    class Book(BaseModel):
        title: str
        author: str
        year: int
        in_stock: bool = True

    book = Book(title="Harry Potter", author="Ada", year=2000)
    print(f"  {book}")
    print(f"  attribute access     {book.title!r}  {book.author}")
    print(f"  model_dump()         {book.model_dump()}")
    print(f"  model_dump_json()    {book.model_dump_json()}")


def exercise_2():
    """Try creating that Book with year="not a year" and catch the
    ValidationError, printing the error type and message."""
    from pydantic import BaseModel, ValidationError

    class Book(BaseModel):
        title: str
        author: str
        year: int
        in_stock: bool = True


    try:
        Book(title="Harry Potter", author="Ada", year="not a year")
    except ValidationError as e:
        error = e.errors()[0]
        print(f"  error type -> {error['type']}")
        print(f"  error message -> {error['msg']}")
    

def exercise_3():
    """Add Field constraints to Book: title 1-200 characters, year between
    1400 and 2100. Test a valid book, an empty title and year 999."""
    from pydantic import BaseModel, Field, ValidationError
    class Book(BaseModel):
        title: str = Field(min_length=1, max_length=200)
        author: str
        year: int = Field(ge=1400, le=2100)
        in_stock: bool = True

    book = Book(title="Harry Potter", author="Ada", year=2000)
    print("---------------- Valid Book -----------------")
    print(f"  {book}")
    print(f"  attribute access     {book.title!r}  {book.author}")
    print(f"  model_dump()         {book.model_dump()}")
    print(f"  model_dump_json()    {book.model_dump_json()}")

    print("---------------- Empty Title -----------------")
    try:
        Book(title="", author="Ada", year=2000)
    except ValidationError as e:
        error = e.errors()[0]
        print(f"  error type -> {error['type']}")
        print(f"  error message -> {error['msg']}")

    print("---------------- Year 999 -----------------")
    try:
        Book(title="Harry Potter", author="Ada", year=999)
    except ValidationError as e:
        error = e.errors()[0]
        print(f"  error type -> {error['type']}")
        print(f"  error message -> {error['msg']}")

    print(" --------------------- Using Loop ---------------- ")
    for bad in [{"title": "", "author": "Ada", "year": 1965}, {"title": "X", "author": "Ada", "year": 999}]:
        try:
            Book(**bad)
        except ValidationError as e:
            print("rejected:", e.errors()[0]["msg"])

def exercise_4():
    """Write a model `Account` with username and email. Add a
    field_validator that lowercases the username and rejects any username
    containing a space. Test both."""
    from pydantic import BaseModel, field_validator, Field

    class Account(BaseModel):
        username: str = Field(min_length=3)
        email: str

        @field_validator("username")
        @classmethod
        def no_spaces(cls, value):
            if " " in value:
                raise ValueError("username cannot contain spaces")
            return value.lower()

    print(Account(username="AdaLovelace", email="a@b.com").username)   # ada...
    print(" --------------------- Using Loop ---------------- ")
    try:
        Account(username="ada lovelace", email="a@b.com")
    except ValidationError as e:
        print("rejected:", e.errors()[0]["msg"])

def exercise_5():
    """Write a model `DateRange` with start and end dates, and a
    model_validator(mode="after") that rejects end before start. Test a
    valid range and an invalid one."""
    from datetime import date
    from pydantic import BaseModel, ValidationError, model_validator

    class DateRange(BaseModel):
        start: date
        end: date

        @model_validator(mode="after")
        def end_after_start(self):
            if self.end < self.start:
                raise ValueError("end must not be before start")
            return self

    print(DateRange(start=date(2026, 1, 1), end=date(2026, 12, 31)))
    try:
        DateRange(start=date(2026, 12, 31), end=date(2026, 1, 1))
    except ValidationError as e:
        print("rejected:", e.errors()[0]["msg"])


def exercise_6():
    """Write nested models: `Author` (name, country) and `Book` with an
    `author: Author` field and `co_authors: List[Author]`. Build one from
    a nested dict and print author.country."""
    from typing import List
    from pydantic import BaseModel, ValidationError

    class Author(BaseModel):
        name: str
        country: str

    class Book(BaseModel):
        title: str
        author: Author
        co_authors: List[Author] = []

    raw = {
        "title": "Good Omens",
        "author": {"name": "Terry Pratchett", "country": "UK"},
        "co_authors": [{"name": "Neil Gaiman", "country": "UK"}],
    }

    book = Book(**raw)
    print(f"  author.country       {book.author.country}")
    print(f"  co_author name       {book.co_authors[0].name}")
    print(f"  inner type           {type(book.author).__name__}")
    print(f"  model_dump()         {book.model_dump()}")

    print("---------------- Bad nested data -----------------")
    bad = {
        "title": "Good Omens",
        "author": {"name": "Terry Pratchett"},
        "co_authors": [{"name": "Neil Gaiman", "country": "UK"}],
    }
    try:
        Book(**bad)
    except ValidationError as e:
        error = e.errors()[0]
        print("rejected:", ".".join(str(p) for p in error["loc"]),
              "->", error["msg"])


def exercise_7():
    """Create a str Enum `Genre` with FICTION, HISTORY and SCIENCE, use it
    in a model, and show that an invalid genre is rejected while a valid
    string is coerced into the enum."""
    from enum import Enum
    from pydantic import BaseModel, ValidationError

    class Genre(str, Enum):
        FICTION = "fiction"
        HISTORY = "history"
        SCIENCE = "science"

    class Book(BaseModel):
        title: str
        genre: Genre

    book = Book(title="Dune", genre="fiction")
    print(f"  passed a plain str   {book.genre}")
    print(f"  type                 {type(book.genre).__name__}")
    print(f"  .value               {book.genre.value}")
    print(f"  == 'fiction'         {book.genre == 'fiction'}")
    print(f"  model_dump_json()    {book.model_dump_json()}")

    print("---------------- Invalid genre -----------------")
    try:
        Book(title="Dune", genre="poetry")
    except ValidationError as e:
        print("rejected:", e.errors()[0]["msg"])


def exercise_8():
    """Add a @computed_field property `age_years` to a Book that returns
    2026 minus the year. Show that it appears in model_dump()."""
    from pydantic import BaseModel, computed_field

    class Book(BaseModel):
        title: str
        year: int

        @computed_field
        @property
        def age_years(self) -> int:
            return 2026 - self.year

    book = Book(title="Neuromancer", year=1984)
    print(f"  book.age_years       {book.age_years}")
    print(f"  model_dump()         {book.model_dump()}")
    print(f"  model_dump_json()    {book.model_dump_json()}")

    print("---------------- Without the decorator -----------------")

    class PlainBook(BaseModel):
        title: str
        year: int

        @property
        def age_years(self) -> int:
            return 2026 - self.year

    plain = PlainBook(title="Neuromancer", year=1984)
    print(f"  plain.age_years      {plain.age_years}")
    print(f"  model_dump()         {plain.model_dump()}   <- missing")


def exercise_9():
    """Create a model with ConfigDict(extra="forbid") and
    str_strip_whitespace=True. Show that a stray extra field is rejected
    and that whitespace is trimmed."""
    from pydantic import BaseModel, ConfigDict, ValidationError

    class Book(BaseModel):
        model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

        title: str
        author: str

    book = Book(title="  Neuromancer  ", author=" Gibson ")
    print(f"  title                {book.title!r}")
    print(f"  author               {book.author!r}")

    print("---------------- Extra field -----------------")
    try:
        Book(title="Neuromancer", author="Gibson", publisher="Ace")
    except ValidationError as e:
        error = e.errors()[0]
        print(f"  error type -> {error['type']}")
        print(f"  error loc  -> {error['loc']}")

    print("---------------- Without extra='forbid' -----------------")

    class LooseBook(BaseModel):
        title: str
        author: str

    loose = LooseBook(title="Neuromancer", author="Gibson", publisher="Ace")
    print(f"  model_dump()         {loose.model_dump()}   <- publisher gone")


def exercise_10():
    """Build a FastAPI app with BookCreate (no id) and BookPublic (with
    id, no internal `notes` field). POST an book, and show that `notes`
    is stored internally but never returned."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from pydantic import BaseModel

    app = FastAPI()
    client = TestClient(app)

    DB = []

    class BookCreate(BaseModel):
        title: str
        author: str

    class BookPublic(BaseModel):
        id: int
        title: str
        author: str

    @app.post("/books", response_model=BookPublic, status_code=201)
    def create_book(book: BookCreate):
        stored = {
            "id": len(DB) + 1,
            "title": book.title,
            "author": book.author,
            "notes": "bought cheap at a car boot sale",
        }
        DB.append(stored)
        return stored

    r = client.post("/books", json={"title": "Neuromancer", "author": "Gibson"})

    print(f"  status code          {r.status_code}")
    print(f"  stored internally    {DB[0]}")
    print(f"  returned to client   {r.json()}")
    print("  response_model filtered 'notes' out - it never left the server")


def exercise_11():
    """Add a PATCH endpoint using a BookUpdate model where every field is
    Optional. Use model_dump(exclude_unset=True) so that sending only the
    year leaves the title unchanged. Prove it."""
    from typing import Optional
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from pydantic import BaseModel

    app = FastAPI()
    client = TestClient(app)

    BOOKS = {1: {"id": 1, "title": "Neuromancer", "author": "Gibson",
                 "year": 1984}}

    class BookUpdate(BaseModel):
        title: Optional[str] = None
        author: Optional[str] = None
        year: Optional[int] = None

    @app.patch("/books/{book_id}")
    def patch_book(book_id: int, update: BookUpdate):
        stored = BOOKS[book_id]
        stored.update(update.model_dump(exclude_unset=True))
        return stored

    print(f"  before               {BOOKS[1]}")
    r = client.patch("/books/1", json={"year": 1986})
    print(f"  sent only the year   {r.json()}")
    print("  title and author survived")

    print("---------------- Why exclude_unset -----------------")
    update = BookUpdate(year=1986)
    print(f"  model_dump()                   {update.model_dump()}")
    print(f"  model_dump(exclude_unset=True) {update.model_dump(exclude_unset=True)}")
    print("  a plain model_dump() would have wiped title and author to None")


def exercise_12():
    """Given a list of JSON strings (some valid, some not), use
    Model.model_validate_json in a loop to split them into accepted
    objects and rejected rows with their error counts. Print both."""
    from pydantic import BaseModel, Field, ValidationError

    class Book(BaseModel):
        title: str = Field(min_length=1)
        year: int = Field(ge=1400, le=2100)

    rows = [
        '{"title": "Neuromancer", "year": 1984}',
        '{"title": "Count Zero", "year": 3000}',
        '{"title": "", "year": "soon"}',
        '{"year": 1990}',
        'this is not json',
        '{"title": "Mona Lisa Overdrive", "year": 1988}',
    ]

    accepted = []
    rejected = []

    for row_number, row in enumerate(rows, start=1):
        try:
            accepted.append(Book.model_validate_json(row))
        except ValidationError as e:
            rejected.append({
                "row": row_number,
                "errors": e.error_count(),
                "fields": [".".join(str(p) for p in err["loc"])
                           for err in e.errors()],
            })

    print("---------------- Accepted -----------------")
    for book in accepted:
        print(f"  {book.model_dump()}")

    print("---------------- Rejected -----------------")
    for bad in rejected:
        print(f"  {bad}")

    print("  one bad row did not stop the good ones being read")


# ==========================================================================
# RUNNER
# ==========================================================================

EXERCISES = [exercise_1, exercise_2, exercise_3, exercise_4, exercise_5,
             exercise_6, exercise_7, exercise_8, exercise_9, exercise_10,
             exercise_11, exercise_12]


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
SOLUTIONS - 02_pydantic_models.py
--------------------------------------------------------------------------

def exercise_1():
    from pydantic import BaseModel

    class Book(BaseModel):
        title: str
        author: str
        year: int
        in_stock: bool = True

    book = Book(title="Dune", author="Herbert", year=1965)
    print(book)
    print(book.model_dump())
    print(book.model_dump_json())


def exercise_2():
    from pydantic import BaseModel, ValidationError

    class Book(BaseModel):
        title: str
        year: int

    try:
        Book(title="Dune", year="not a year")
    except ValidationError as e:
        error = e.errors()[0]
        print(error["type"])      # int_parsing
        print(error["msg"])


def exercise_3():
    from pydantic import BaseModel, Field, ValidationError

    class Book(BaseModel):
        title: str = Field(min_length=1, max_length=200)
        year: int = Field(ge=1400, le=2100)

    print(Book(title="Dune", year=1965))
    for bad in [{"title": "", "year": 1965}, {"title": "X", "year": 999}]:
        try:
            Book(**bad)
        except ValidationError as e:
            print("rejected:", e.errors()[0]["msg"])


def exercise_4():
    from pydantic import BaseModel, ValidationError, field_validator

    class Account(BaseModel):
        username: str
        email: str

        @field_validator("username")
        @classmethod
        def no_spaces(cls, value):
            if " " in value:
                raise ValueError("username cannot contain spaces")
            return value.lower()

    print(Account(username="AdaLovelace", email="a@b.com").username)   # ada...
    try:
        Account(username="ada lovelace", email="a@b.com")
    except ValidationError as e:
        print("rejected:", e.errors()[0]["msg"])


def exercise_5():
    from datetime import date
    from pydantic import BaseModel, ValidationError, model_validator

    class DateRange(BaseModel):
        start: date
        end: date

        @model_validator(mode="after")
        def end_after_start(self):
            if self.end < self.start:
                raise ValueError("end must not be before start")
            return self

    print(DateRange(start=date(2026, 1, 1), end=date(2026, 12, 31)))
    try:
        DateRange(start=date(2026, 12, 31), end=date(2026, 1, 1))
    except ValidationError as e:
        print("rejected:", e.errors()[0]["msg"])


def exercise_6():
    from typing import List
    from pydantic import BaseModel, Field

    class Author(BaseModel):
        name: str
        country: str

    class Book(BaseModel):
        title: str
        author: Author
        co_authors: List[Author] = Field(default_factory=list)

    book = Book(**{
        "title": "The Book",
        "author": {"name": "Ada", "country": "UK"},
        "co_authors": [{"name": "Bob", "country": "IN"}],
    })
    print(book.author.country)                 # UK
    print(book.co_authors[0].name)             # Bob
    print(type(book.author).__name__)          # Author - a real object


def exercise_7():
    from enum import Enum
    from pydantic import BaseModel, ValidationError

    class Genre(str, Enum):
        FICTION = "fiction"
        HISTORY = "history"
        SCIENCE = "science"

    class Book(BaseModel):
        title: str
        genre: Genre

    book = Book(title="Dune", genre="fiction")
    print(repr(book.genre))                    # <Genre.FICTION: 'fiction'>
    print(book.genre == "fiction")             # True - because it is a str
    try:
        Book(title="X", genre="poetry")
    except ValidationError as e:
        print("rejected:", e.errors()[0]["msg"][:60])


def exercise_8():
    from pydantic import BaseModel, computed_field

    class Book(BaseModel):
        title: str
        year: int

        @computed_field
        @property
        def age_years(self) -> int:
            return 2026 - self.year

    book = Book(title="Dune", year=1965)
    print(book.age_years)              # 61
    print(book.model_dump())           # includes age_years


def exercise_9():
    from pydantic import BaseModel, ConfigDict, ValidationError

    class Strict(BaseModel):
        model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
        name: str

    print(repr(Strict(name="  Ada  ").name))     # 'Ada'
    try:
        Strict(name="Ada", nickname="Addy")
    except ValidationError as e:
        print("rejected:", e.errors()[0]["msg"])   # Extra inputs are not permitted


def exercise_10():
    from fastapi import FastAPI, status
    from fastapi.testclient import TestClient
    from pydantic import BaseModel

    app = FastAPI()
    DB = {}

    class BookCreate(BaseModel):
        title: str
        author: str

    class BookPublic(BaseModel):
        id: int
        title: str
        author: str

    @app.post("/books", response_model=BookPublic,
              status_code=status.HTTP_201_CREATED)
    def create(book: BookCreate):
        new_id = len(DB) + 1
        DB[new_id] = {**book.model_dump(), "id": new_id,
                      "notes": "internal only"}
        return DB[new_id]

    client = TestClient(app)
    r = client.post("/books", json={"title": "Dune", "author": "Herbert"})
    print(r.status_code, r.json())      # no "notes" key
    print("stored:", DB[1])             # notes IS there internally


def exercise_11():
    from typing import Optional
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from pydantic import BaseModel

    app = FastAPI()
    DB = {1: {"id": 1, "title": "Dune", "year": 1965}}

    class BookUpdate(BaseModel):
        title: Optional[str] = None
        year: Optional[int] = None

    @app.patch("/books/{book_id}")
    def update(book_id: int, changes: BookUpdate):
        DB[book_id].update(changes.model_dump(exclude_unset=True))
        return DB[book_id]

    client = TestClient(app)
    print("before:", DB[1])
    print("after: ", client.patch("/books/1", json={"year": 1966}).json())
    # title is still "Dune" - exclude_unset meant we never wrote None over it


def exercise_12():
    from pydantic import BaseModel, Field, ValidationError

    class Item(BaseModel):
        name: str = Field(min_length=1)
        price: float = Field(gt=0)

    rows = [
        '{"name": "Ada", "price": 10.5}',
        '{"name": "", "price": 10.5}',
        '{"name": "Bob", "price": "free"}',
        '{"name": "Cy", "price": -1}',
        'not even json',
    ]

    accepted, rejected = [], []
    for row in rows:
        try:
            accepted.append(Item.model_validate_json(row))
        except ValidationError as e:
            rejected.append((row[:28], e.error_count()))

    print("accepted:", [i.name for i in accepted])
    for row, count in rejected:
        print(f"  rejected {row!r}: {count} error(s)")
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
