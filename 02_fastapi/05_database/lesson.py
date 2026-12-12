"""
05 - DATABASES WITH SQLALCHEMY

Putting a real database behind a FastAPI app. SQLAlchemy 2.0 is installed
here, and this file uses the MODERN 2.0 style - most tutorials still show
1.x, and the differences are large:

    1.x                             2.0
    declarative_base()              class Base(DeclarativeBase)
    Column(Integer)                 Mapped[int] = mapped_column()
    session.query(User).all()       session.scalars(select(User)).all()
    query.filter(...).first()       session.scalar(select(...))

Everything runs against an in-memory SQLite database, so nothing is
written to disk and each run starts clean.

Builds directly on python_practice file 34 (SQL) and file 04 here
(the `yield` dependency pattern).

Run me:              python3 lesson.py
See the answers:     python3 lesson.py --solutions
"""

# --- a note on the red squiggles your editor may show ---------------------
#
# Lesson files DELIBERATELY pass "wrong" values in places, because showing
# what the library does with them is the point. A static type checker only
# reads the declared types and cannot know that Pydantic converts "7" to 7
# at runtime, so it flags those lines as errors. They are false alarms here.
#
# Your own practice.py keeps full checking, which is what you want.
#
# pyright: reportArgumentType=false
# pyright: reportCallIssue=false
# pyright: reportOptionalMemberAccess=false


import json
import sys
from datetime import datetime
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (ForeignKey, String, create_engine, func, select)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import (DeclarativeBase, Mapped, Session, mapped_column,
                            relationship, sessionmaker)
from sqlalchemy.pool import StaticPool
from typing_extensions import Annotated


def heading(title):
    print()
    print("-" * 70)
    print(title)
    print("-" * 70)


def show(response, label=""):
    try:
        body = json.dumps(response.json())
    except Exception:
        body = response.text[:70]
    print(f"  {label:<32}{response.status_code}  {body[:94]}")


# ==========================================================================
# LESSON
# ==========================================================================

heading("1. The engine and the session factory")

# An ENGINE manages the connection pool. Create ONE per application.
engine = create_engine(
    "sqlite://",                        # in-memory
    echo=False,                         # True prints every SQL statement
    connect_args={"check_same_thread": False},   # needed for SQLite + FastAPI
    poolclass=StaticPool,               # keep ONE connection, so the
                                        # in-memory database survives
)

# A SESSION is a unit of work: a transaction plus an identity map.
# One per REQUEST, never shared between them.
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

print(f"  engine: {engine.url}")
print("""
  check_same_thread=False is specific to SQLite: FastAPI runs sync
  endpoints in a thread pool, and SQLite objects to being used from a
  thread other than the one that created them. With PostgreSQL you do
  not need it.

  expire_on_commit=False means objects stay usable after commit().
  Without it, reading obj.id after a commit triggers another query -
  and raises if the session is already closed.""")


heading("2. Declaring models - SQLAlchemy 2.0 style")


class Base(DeclarativeBase):
    """The 2.0 way. 1.x used Base = declarative_base()."""


class Author(Base):
    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), index=True)
    country: Mapped[Optional[str]] = mapped_column(String(50), default=None)

    # One author has many books. back_populates links both sides.
    books: Mapped[List["Book"]] = relationship(
        back_populates="author", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"Author(id={self.id}, name={self.name!r})"


class Book(Base):
    __tablename__ = "books"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), index=True)
    year: Mapped[int]
    isbn: Mapped[Optional[str]] = mapped_column(String(20), unique=True,
                                                default=None)
    in_stock: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"))
    author: Mapped["Author"] = relationship(back_populates="books")

    def __repr__(self) -> str:
        return f"Book(id={self.id}, title={self.title!r}, year={self.year})"


Base.metadata.create_all(engine)       # CREATE TABLE for every model

print(f"  tables created: {sorted(Base.metadata.tables)}")
print("""
  Mapped[int]            NOT NULL
  Mapped[Optional[str]]  NULL allowed
  mapped_column(...)     the column options: primary_key, index, unique,
                         default, ForeignKey, String(n)

  The type hint IS the column type. Same idea as FastAPI reading your
  hints - you write Python, the library derives the schema.""")


heading("3. The session dependency - the pattern that matters")


def get_db():
    """One session per request, always closed.

    This is the `yield` dependency from file 04, applied to the thing it
    was designed for."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]      # a reusable alias

print("""
      def get_db():
          db = SessionLocal()
          try:
              yield db
          finally:
              db.close()

      DbSession = Annotated[Session, Depends(get_db)]

      @app.get("/books")
      def list_books(db: DbSession):
          ...

  The alias keeps every endpoint signature short. You will see this in
  most real FastAPI projects.""")


heading("4. Pydantic schemas vs SQLAlchemy models")

# Two different kinds of class with similar names. Keep them straight:
#   SQLAlchemy model  -> a database TABLE
#   Pydantic schema   -> the API's request/response SHAPE
# They are deliberately separate so your API is not forced to mirror
# your schema, and so you cannot leak internal columns by accident.


class AuthorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    country: Optional[str] = None


class AuthorPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # read from objects,
                                                      # not just dicts
    id: int
    name: str
    country: Optional[str]


class BookCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    year: int = Field(ge=1400, le=2100)
    author_id: int
    isbn: Optional[str] = None


class BookUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1)
    year: Optional[int] = Field(default=None, ge=1400, le=2100)
    in_stock: Optional[bool] = None


class BookPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    year: int
    in_stock: bool
    author: AuthorPublic                 # the nested object comes along


print("""
  model_config = ConfigDict(from_attributes=True)

  Without it, Pydantic can only read dicts. With it, it reads ATTRIBUTES
  - so you can return a SQLAlchemy object directly and FastAPI converts
  it. (In Pydantic v1 this was orm_mode = True.)""")


heading("5. A complete CRUD API")

app = FastAPI(title="Library API")
client = TestClient(app)


@app.post("/authors", response_model=AuthorPublic,
          status_code=status.HTTP_201_CREATED, tags=["authors"])
def create_author(payload: AuthorCreate, db: DbSession):
    author = Author(**payload.model_dump())
    db.add(author)
    db.commit()
    db.refresh(author)          # reload, so author.id is populated
    return author               # returned as an object; response_model converts


@app.get("/authors", response_model=List[AuthorPublic], tags=["authors"])
def list_authors(db: DbSession):
    return db.scalars(select(Author).order_by(Author.name)).all()


@app.get("/authors/{author_id}", response_model=AuthorPublic, tags=["authors"])
def get_author(author_id: int, db: DbSession):
    author = db.get(Author, author_id)          # fetch by primary key
    if author is None:
        raise HTTPException(404, f"No author with id {author_id}")
    return author


@app.post("/books", response_model=BookPublic,
          status_code=status.HTTP_201_CREATED, tags=["books"])
def create_book(payload: BookCreate, db: DbSession):
    if db.get(Author, payload.author_id) is None:
        raise HTTPException(422, f"No author with id {payload.author_id}")
    book = Book(**payload.model_dump())
    db.add(book)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()                           # ALWAYS roll back on failure
        raise HTTPException(409, f"ISBN {payload.isbn!r} already exists")
    db.refresh(book)
    return book


@app.get("/books", response_model=List[BookPublic], tags=["books"])
def list_books(
    db: DbSession,
    skip: int = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    year_from: Optional[int] = None,
    search: Optional[str] = None,
):
    """Filters are built up conditionally - this is the usual shape."""
    statement = select(Book)
    if year_from is not None:
        statement = statement.where(Book.year >= year_from)
    if search:
        statement = statement.where(Book.title.ilike(f"%{search}%"))
    statement = statement.order_by(Book.year).offset(skip).limit(limit)
    return db.scalars(statement).all()


@app.get("/books/{book_id}", response_model=BookPublic, tags=["books"])
def get_book(book_id: int, db: DbSession):
    book = db.get(Book, book_id)
    if book is None:
        raise HTTPException(404, f"No book with id {book_id}")
    return book


@app.patch("/books/{book_id}", response_model=BookPublic, tags=["books"])
def update_book(book_id: int, changes: BookUpdate, db: DbSession):
    book = db.get(Book, book_id)
    if book is None:
        raise HTTPException(404, "Not found")
    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(book, field, value)             # just assign - no UPDATE sql
    db.commit()
    db.refresh(book)
    return book


@app.delete("/books/{book_id}", status_code=status.HTTP_204_NO_CONTENT,
            tags=["books"])
def delete_book(book_id: int, db: DbSession):
    book = db.get(Book, book_id)
    if book is None:
        raise HTTPException(404, "Not found")
    db.delete(book)
    db.commit()


# --- exercise it ----------------------------------------------------------
show(client.post("/authors", json={"name": "Ursula Le Guin",
                                   "country": "US"}), "create author")
show(client.post("/authors", json={"name": "William Gibson",
                                   "country": "US"}), "create author")
show(client.post("/books", json={"title": "The Dispossessed", "year": 1974,
                                 "author_id": 1, "isbn": "111"}), "create book")
show(client.post("/books", json={"title": "A Wizard of Earthsea",
                                 "year": 1968, "author_id": 1}), "create book")
show(client.post("/books", json={"title": "Neuromancer", "year": 1984,
                                 "author_id": 2, "isbn": "222"}), "create book")

show(client.post("/books", json={"title": "Ghost", "year": 1990,
                                 "author_id": 99}), "unknown author")
show(client.post("/books", json={"title": "Dupe", "year": 1990,
                                 "author_id": 1, "isbn": "111"}), "duplicate isbn")

show(client.get("/books?limit=2"), "list, limit 2")
show(client.get("/books?search=earthsea"), "search")
show(client.get("/books?year_from=1980"), "year_from")
show(client.get("/books/1"), "get one")
show(client.get("/books/99"), "get missing")
show(client.patch("/books/1", json={"in_stock": False}), "patch")
show(client.delete("/books/2"), "delete")
show(client.get("/books/2"), "get deleted")

print("""
  Note that /books/1 returned its nested author object. BookPublic has
  `author: AuthorPublic`, and from_attributes let Pydantic walk the
  relationship for you.""")


heading("6. Querying - the 2.0 vocabulary")

with SessionLocal() as db:
    print(f"  get by pk:        {db.get(Book, 1)}")
    print(f"  one or None:      {db.scalar(select(Book).where(Book.year == 1984))}")
    print(f"  all:              {len(db.scalars(select(Book)).all())} books")
    print(f"  count:            {db.scalar(select(func.count()).select_from(Book))}")
    print(f"  ordered:          {[b.year for b in db.scalars(select(Book).order_by(Book.year.desc())).all()]}")
    print(f"  filtered:         {db.scalars(select(Book).where(Book.year > 1970)).all()}")
    print(f"  multiple filters: {db.scalars(select(Book).where(Book.year > 1900, Book.in_stock == False)).all()}")
    print(f"  LIKE:             {db.scalars(select(Book).where(Book.title.ilike('%neuro%'))).all()}")
    print(f"  IN:               {db.scalars(select(Book).where(Book.year.in_([1974, 1984]))).all()}")

    # A JOIN with an aggregate
    rows = db.execute(
        select(Author.name, func.count(Book.id).label("books"))
        .join(Book, Book.author_id == Author.id)
        .group_by(Author.id)
        .order_by(func.count(Book.id).desc())
    ).all()
    print(f"  join + group_by:  {[(r.name, r.books) for r in rows]}")

print("""
  scalars(...)  -> the model objects
  execute(...)  -> rows (tuples) when you select columns, not whole models
  scalar(...)   -> the first value, or None
  db.get(M, pk) -> by primary key, and checks the identity map first""")


heading("7. Transactions and rollback")

with SessionLocal() as db:
    before = db.scalar(select(func.count()).select_from(Author))

    try:
        db.add(Author(name="Temporary One"))
        db.add(Author(name="Temporary Two"))
        db.flush()                       # sends the INSERTs, no commit yet
        print(f"  after flush, inside the transaction: "
              f"{db.scalar(select(func.count()).select_from(Author))}")
        raise ValueError("something went wrong")
    except ValueError as e:
        db.rollback()
        print(f"  rolled back after: {e}")

    after = db.scalar(select(func.count()).select_from(Author))
    print(f"  authors before={before} after={after}  <- unchanged")

# db.begin() is the context-manager form: commit on success, roll back
# on any exception.
with SessionLocal() as db:
    try:
        with db.begin():
            db.add(Author(name="Will Not Survive"))
            raise RuntimeError("failing after the insert")
    except RuntimeError:
        pass
    print(f"  with db.begin() + exception -> "
          f"{db.scalar(select(func.count()).select_from(Author))} authors still")

print("""
  Rule: on ANY exception during a write, call db.rollback(). A session
  left in a failed state raises PendingRollbackError on its next use,
  which is a confusing error to meet second-hand.""")


heading("8. The N+1 query problem")

from sqlalchemy.orm import selectinload

with SessionLocal() as db:
    # Lazy loading: 1 query for the authors, then 1 MORE per author when
    # you touch .books. With 100 authors that is 101 queries.
    authors = db.scalars(select(Author)).all()
    counts = [len(a.books) for a in authors]     # each access = a query
    print(f"  lazy:        {len(authors)} authors -> "
          f"{1 + len(authors)} queries for {counts}")

    # Eager loading: ONE extra query loads every author's books at once.
    authors = db.scalars(
        select(Author).options(selectinload(Author.books))).all()
    counts = [len(a.books) for a in authors]
    print(f"  selectinload: same data -> 2 queries for {counts}")

print("""
  This is the most common performance bug in any ORM. It never shows up
  with three rows in development and is crippling with ten thousand.

      selectinload(Author.books)   a second SELECT ... WHERE id IN (...)
      joinedload(Author.books)     one SELECT with a LEFT JOIN

  selectinload is usually the better default for collections.
  Set echo=True on the engine to watch the queries and see it yourself.""")


heading("9. Testing against a throwaway database")

# The dependency override from file 04, applied properly. The app never
# learns it is being tested.

test_engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                            poolclass=StaticPool)
TestSessionLocal = sessionmaker(bind=test_engine, expire_on_commit=False)
Base.metadata.create_all(test_engine)


def override_get_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
test_client = TestClient(app)

show(test_client.get("/authors"), "test db: empty")
show(test_client.post("/authors", json={"name": "Test Author"}), "test db: create")
show(test_client.get("/authors"), "test db: one author")

app.dependency_overrides.clear()
show(client.get("/authors"), "real db: untouched")

print("""
  Two databases, one application, zero changes to the endpoints. In
  pytest you would wrap this in a fixture that creates the tables, yields
  a client, and drops them again - see file 07.""")


heading("10. Production notes")

print("""
  SQLite -> PostgreSQL: change the URL and drop check_same_thread.
      postgresql+psycopg://user:password@localhost/dbname

  MIGRATIONS. Base.metadata.create_all() is fine for a demo and wrong
  for anything real - it cannot ALTER an existing table. Use Alembic:

      pip install alembic
      alembic init migrations
      alembic revision --autogenerate -m "add books table"
      alembic upgrade head
      alembic downgrade -1

  Never edit a migration that has already run anywhere else.

  CONNECTION POOLING for a real database:
      create_engine(url, pool_size=5, max_overflow=10,
                    pool_pre_ping=True, pool_recycle=3600)
      pool_pre_ping checks a connection is alive before handing it out -
      it is what stops "server closed the connection unexpectedly"
      after an idle period.

  ASYNC. There is an async SQLAlchemy (AsyncSession + asyncpg). Use it
  only if your endpoints are genuinely `async def` throughout. A sync
  session inside an `async def` endpoint blocks the event loop - see
  python_practice file 32.

  SECURITY. SQLAlchemy parameterises everything you pass as a value, so
  the injection in python_practice file 34 cannot happen here. It can
  still happen if you build raw SQL with text() and an f-string - do not.""")


# ==========================================================================
# EXERCISES
#
# Use fresh_db() to get an (engine, SessionLocal) pair with the tables
# already created, so each exercise starts clean.
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def fresh_db():
    """A brand new in-memory database with Author and Book tables."""
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False},
                        poolclass=StaticPool)
    Base.metadata.create_all(eng)
    return eng, sessionmaker(bind=eng, expire_on_commit=False)


def exercise_1():
    """Use fresh_db() to open a session, add two Authors, commit, then
    query them all back and print their names and ids."""
    from sqlalchemy import select

    engine, SessionMaker = fresh_db()

    with SessionMaker() as db:
        db.add_all([Author(name="Ursula Le Guin", country="US"),
                    Author(name="William Gibson", country="US")])
        db.commit()

        for author in db.scalars(select(Author).order_by(Author.name)).all():
            print(f"   id={author.id}  {author.name:<16}{author.country}")


def exercise_2():
    """Add three Books belonging to one author. Print each book's title
    and its author's name via the relationship (book.author.name)."""
    from sqlalchemy import select

    engine, SessionMaker = fresh_db()

    with SessionMaker() as db:
        author = Author(name="Ursula Le Guin", country="US")
        db.add(author)
        db.commit()
        db.refresh(author)

        db.add_all([
            Book(title="A Wizard of Earthsea", year=1968, author_id=author.id),
            Book(title="The Left Hand of Darkness", year=1969,
                 author_id=author.id),
            Book(title="The Dispossessed", year=1974, author_id=author.id),
        ])
        db.commit()

        for book in db.scalars(select(Book).order_by(Book.year)).all():
            print(f"   {book.year}  {book.title:<28}{book.author.name}")

        print(f"   from the other side: {len(author.books)} books on author.books")


def exercise_3():
    """Write queries printing: the book with id 1, all books after 1970,
    the total count, and all books ordered by year descending."""
    from sqlalchemy import func, select

    engine, SessionMaker = fresh_db()

    with SessionMaker() as db:
        db.add(Author(name="Mixed Shelf"))
        db.commit()
        db.add_all([Book(title="Old One", year=1950, author_id=1),
                    Book(title="Middle One", year=1974, author_id=1),
                    Book(title="New One", year=1990, author_id=1)])
        db.commit()

        print(f"   by primary key   {db.get(Book, 1)}")
        print(f"   after 1970       "
              f"{db.scalars(select(Book).where(Book.year > 1970)).all()}")
        print(f"   count            "
              f"{db.scalar(select(func.count()).select_from(Book))}")
        print(f"   newest first     "
              f"{[b.year for b in db.scalars(select(Book).order_by(Book.year.desc())).all()]}")


def exercise_4():
    """Use ilike to find books whose title contains "the", and in_() to
    find books published in 1974 or 1984."""
    from sqlalchemy import select

    engine, SessionMaker = fresh_db()

    with SessionMaker() as db:
        db.add(Author(name="Mixed Shelf"))
        db.commit()
        db.add_all([Book(title="The Dispossessed", year=1974, author_id=1),
                    Book(title="Neuromancer", year=1984, author_id=1),
                    Book(title="The Shining", year=1977, author_id=1),
                    Book(title="Mother Night", year=1962, author_id=1)])
        db.commit()

        like = db.scalars(select(Book).where(Book.title.ilike("%the%"))).all()
        years = db.scalars(select(Book).where(Book.year.in_([1974, 1984]))).all()

        print(f"   ilike '%the%'    {[b.title for b in like]}")
        print(f"   in_ 1974, 1984   {[b.title for b in years]}")
        print("   'Mother Night' matched - %the% is a substring, not a word,")
        print("   and ilike ignores case while like does not")


def exercise_5():
    """Update a book's year by fetching it, assigning the attribute and
    committing. Print the value before and after."""
    engine, SessionMaker = fresh_db()

    with SessionMaker() as db:
        db.add(Author(name="Frank Herbert"))
        db.commit()
        db.add(Book(title="Dune", year=1900, author_id=1))
        db.commit()

        book = db.get(Book, 1)
        print(f"   before           {book.year}")

        book.year = 1965
        db.commit()
        db.refresh(book)

        print(f"   after            {book.year}")
        print("   no UPDATE statement anywhere - assigning is enough")


def exercise_6():
    """Delete a book and show the row count before and after. Then try to
    fetch it and show you get None."""
    from sqlalchemy import func, select

    engine, SessionMaker = fresh_db()

    with SessionMaker() as db:
        db.add(Author(name="Two Books"))
        db.commit()
        db.add_all([Book(title="Keep Me", year=2000, author_id=1),
                    Book(title="Delete Me", year=2001, author_id=1)])
        db.commit()

        print(f"   rows before      "
              f"{db.scalar(select(func.count()).select_from(Book))}")

        db.delete(db.get(Book, 2))
        db.commit()

        print(f"   rows after       "
              f"{db.scalar(select(func.count()).select_from(Book))}")
        print(f"   fetch deleted    {db.get(Book, 2)}")


def exercise_7():
    """Start a transaction, insert two authors, flush, then raise an
    exception and roll back. Print the count before and after to prove
    nothing was saved."""
    from sqlalchemy import func, select

    engine, SessionMaker = fresh_db()

    with SessionMaker() as db:
        before = db.scalar(select(func.count()).select_from(Author))

        try:
            db.add_all([Author(name="Temporary One"),
                        Author(name="Temporary Two")])
            db.flush()
            print(f"   after flush      "
                  f"{db.scalar(select(func.count()).select_from(Author))}"
                  f"   (inside the transaction)")
            raise ValueError("something went wrong")
        except ValueError as e:
            db.rollback()
            print(f"   rolled back      {e}")

        after = db.scalar(select(func.count()).select_from(Author))
        print(f"   before={before} after={after}      nothing was saved")


def exercise_8():
    """Write a join with group_by that prints each author's name and how
    many books they have, ordered by the count descending."""
    from sqlalchemy import func, select

    engine, SessionMaker = fresh_db()

    with SessionMaker() as db:
        db.add_all([Author(name="Ursula Le Guin"), Author(name="William Gibson"),
                    Author(name="Nobody")])
        db.commit()
        db.add_all([Book(title="Earthsea", year=1968, author_id=1),
                    Book(title="The Dispossessed", year=1974, author_id=1),
                    Book(title="The Left Hand", year=1969, author_id=1),
                    Book(title="Neuromancer", year=1984, author_id=2)])
        db.commit()

        rows = db.execute(
            select(Author.name, func.count(Book.id).label("books"))
            .join(Book, Book.author_id == Author.id)
            .group_by(Author.id)
            .order_by(func.count(Book.id).desc())
        ).all()

        for row in rows:
            print(f"   {row.name:<18}{row.books}")

        print("   an inner join drops 'Nobody' - use outerjoin to keep them")


def exercise_9():
    """Build a FastAPI app with a get_db dependency over fresh_db(), and
    a POST /authors endpoint using AuthorCreate and AuthorPublic. Create
    one and print the response."""
    from fastapi import Depends, FastAPI, status
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    engine, SessionMaker = fresh_db()
    app = FastAPI()
    client = TestClient(app)

    def get_db():
        db = SessionMaker()
        try:
            yield db
        finally:
            db.close()

    Db = Annotated[Session, Depends(get_db)]

    @app.post("/authors", response_model=AuthorPublic,
              status_code=status.HTTP_201_CREATED)
    def create_author(payload: AuthorCreate, db: Db):
        author = Author(**payload.model_dump())
        db.add(author)
        db.commit()
        db.refresh(author)
        return author

    created = client.post("/authors", json={"name": "Ursula Le Guin",
                                            "country": "US"})
    blank = client.post("/authors", json={"name": ""})

    print(f"   created          {created.status_code}  {created.json()}")
    print(f"   empty name       {blank.status_code}  "
          f"{blank.json()['detail'][0]['msg']}")
    print("   the id came from the database, via db.refresh")


def exercise_10():
    """Add GET /authors/{id} returning 404 when absent, and GET /authors
    with skip and limit query parameters. Test all three paths."""
    from typing import List

    from fastapi import Depends, FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from sqlalchemy import select
    from typing_extensions import Annotated

    engine, SessionMaker = fresh_db()

    with SessionMaker() as db:
        db.add_all([Author(name=f"Author {n}") for n in range(1, 6)])
        db.commit()

    app = FastAPI()
    client = TestClient(app)

    def get_db():
        db = SessionMaker()
        try:
            yield db
        finally:
            db.close()

    Db = Annotated[Session, Depends(get_db)]

    @app.get("/authors", response_model=List[AuthorPublic])
    def list_authors(db: Db, skip: int = 0, limit: int = 10):
        return db.scalars(
            select(Author).order_by(Author.id).offset(skip).limit(limit)).all()

    @app.get("/authors/{author_id}", response_model=AuthorPublic)
    def get_author(author_id: int, db: Db):
        author = db.get(Author, author_id)
        if author is None:
            raise HTTPException(404, f"No author with id {author_id}")
        return author

    everyone = client.get("/authors")
    page = client.get("/authors?skip=2&limit=2")
    one = client.get("/authors/1")
    missing = client.get("/authors/99")

    print(f"   all              {len(everyone.json())} authors")
    print(f"   skip=2&limit=2   {[a['name'] for a in page.json()]}")
    print(f"   one              {one.status_code}  {one.json()}")
    print(f"   missing          {missing.status_code}  {missing.json()}")


def exercise_11():
    """Add PATCH /authors/{id} using a model where every field is
    Optional and model_dump(exclude_unset=True), so sending only
    `country` leaves `name` alone. Prove it."""
    from typing import Optional

    from fastapi import Depends, FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from pydantic import BaseModel
    from typing_extensions import Annotated

    engine, SessionMaker = fresh_db()

    with SessionMaker() as db:
        db.add(Author(name="Original Name", country="UK"))
        db.commit()

    app = FastAPI()
    client = TestClient(app)

    def get_db():
        db = SessionMaker()
        try:
            yield db
        finally:
            db.close()

    class AuthorUpdate(BaseModel):
        name: Optional[str] = None
        country: Optional[str] = None

    @app.patch("/authors/{author_id}", response_model=AuthorPublic)
    def patch_author(author_id: int, changes: AuthorUpdate,
                     db: Annotated[Session, Depends(get_db)]):
        author = db.get(Author, author_id)
        if author is None:
            raise HTTPException(404, f"No author with id {author_id}")
        sent = changes.model_dump(exclude_unset=True)
        for field, value in sent.items():
            setattr(author, field, value)
        db.commit()
        db.refresh(author)
        return author

    body = {"country": "US"}
    changes = AuthorUpdate(**body)

    print(f"   sent             {body}")
    print(f"   model_dump()                   {changes.model_dump()}")
    print(f"   model_dump(exclude_unset=True) {changes.model_dump(exclude_unset=True)}")

    patched = client.patch("/authors/1", json=body)
    print(f"   result           {patched.json()}")
    print("   without exclude_unset, name would have been set to None")


def exercise_12():
    """Demonstrate the N+1 problem: create 4 authors with 2 books each,
    then load them lazily and again with selectinload. Print how many
    queries each approach implies and explain the difference."""
    from sqlalchemy import event, select
    from sqlalchemy.orm import selectinload

    engine, SessionMaker = fresh_db()

    with SessionMaker() as db:
        for n in range(1, 5):
            db.add(Author(name=f"Author {n}"))
        db.commit()
        for author_id in range(1, 5):
            db.add_all([Book(title=f"Book {author_id}a", year=2000,
                             author_id=author_id),
                        Book(title=f"Book {author_id}b", year=2001,
                             author_id=author_id)])
        db.commit()

    queries = {"n": 0}

    @event.listens_for(engine, "before_cursor_execute")
    def count_queries(conn, cursor, statement, params, context, executemany):
        queries["n"] += 1

    with SessionMaker() as db:
        queries["n"] = 0
        authors = db.scalars(select(Author)).all()
        counts = [len(a.books) for a in authors]
        print(f"   lazy             {queries['n']} queries  {counts}")

    with SessionMaker() as db:
        queries["n"] = 0
        authors = db.scalars(
            select(Author).options(selectinload(Author.books))).all()
        counts = [len(a.books) for a in authors]
        print(f"   selectinload     {queries['n']} queries  {counts}")

    print("   lazy = 1 for the authors + 1 per author when .books is touched.")
    print("   selectinload adds ONE query with WHERE author_id IN (...), so it")
    print("   stays at 2 whether there are 4 authors or 40,000.")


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
SOLUTIONS - 05_database.py

fresh_db(), Author, Book and the Pydantic schemas are all available.
--------------------------------------------------------------------------

def exercise_1():
    from sqlalchemy import select

    engine, SessionMaker = fresh_db()
    with SessionMaker() as db:
        db.add_all([Author(name="Le Guin", country="US"),
                    Author(name="Gibson", country="US")])
        db.commit()

        for author in db.scalars(select(Author).order_by(Author.name)).all():
            print(author.id, author.name)


def exercise_2():
    from sqlalchemy import select

    engine, SessionMaker = fresh_db()
    with SessionMaker() as db:
        author = Author(name="Le Guin")
        db.add(author)
        db.commit()
        db.refresh(author)

        db.add_all([
            Book(title="The Dispossessed", year=1974, author_id=author.id),
            Book(title="A Wizard of Earthsea", year=1968, author_id=author.id),
            Book(title="The Left Hand of Darkness", year=1969,
                 author_id=author.id),
        ])
        db.commit()

        for book in db.scalars(select(Book)).all():
            print(f"{book.title} - {book.author.name}")


def exercise_3():
    from sqlalchemy import func, select

    engine, SessionMaker = fresh_db()
    with SessionMaker() as db:
        db.add(Author(name="A"))
        db.commit()
        db.add_all([Book(title="Old", year=1950, author_id=1),
                    Book(title="Mid", year=1974, author_id=1),
                    Book(title="New", year=1990, author_id=1)])
        db.commit()

        print(db.get(Book, 1))
        print(db.scalars(select(Book).where(Book.year > 1970)).all())
        print(db.scalar(select(func.count()).select_from(Book)))
        print([b.year for b in
               db.scalars(select(Book).order_by(Book.year.desc())).all()])


def exercise_4():
    from sqlalchemy import select

    engine, SessionMaker = fresh_db()
    with SessionMaker() as db:
        db.add(Author(name="A")); db.commit()
        db.add_all([Book(title="The Dispossessed", year=1974, author_id=1),
                    Book(title="Neuromancer", year=1984, author_id=1),
                    Book(title="The Shining", year=1977, author_id=1)])
        db.commit()

        print(db.scalars(select(Book).where(Book.title.ilike("%the%"))).all())
        print(db.scalars(select(Book).where(Book.year.in_([1974, 1984]))).all())


def exercise_5():
    engine, SessionMaker = fresh_db()
    with SessionMaker() as db:
        db.add(Author(name="A")); db.commit()
        db.add(Book(title="Dune", year=1900, author_id=1)); db.commit()

        book = db.get(Book, 1)
        print("before:", book.year)
        book.year = 1965                  # just assign
        db.commit()                       # SQLAlchemy emits the UPDATE
        db.refresh(book)
        print("after: ", book.year)


def exercise_6():
    from sqlalchemy import func, select

    engine, SessionMaker = fresh_db()
    with SessionMaker() as db:
        db.add(Author(name="A")); db.commit()
        db.add_all([Book(title="One", year=2000, author_id=1),
                    Book(title="Two", year=2001, author_id=1)])
        db.commit()

        print("before:", db.scalar(select(func.count()).select_from(Book)))
        db.delete(db.get(Book, 1))
        db.commit()
        print("after: ", db.scalar(select(func.count()).select_from(Book)))
        print("fetch deleted:", db.get(Book, 1))     # None


def exercise_7():
    from sqlalchemy import func, select

    engine, SessionMaker = fresh_db()
    with SessionMaker() as db:
        before = db.scalar(select(func.count()).select_from(Author))
        try:
            db.add_all([Author(name="Temp 1"), Author(name="Temp 2")])
            db.flush()
            print("inside transaction:",
                  db.scalar(select(func.count()).select_from(Author)))
            raise ValueError("abort")
        except ValueError:
            db.rollback()
        after = db.scalar(select(func.count()).select_from(Author))
        print(f"before={before} after={after}")      # 0 and 0


def exercise_8():
    from sqlalchemy import func, select

    engine, SessionMaker = fresh_db()
    with SessionMaker() as db:
        db.add_all([Author(name="Le Guin"), Author(name="Gibson")])
        db.commit()
        db.add_all([Book(title="B1", year=1974, author_id=1),
                    Book(title="B2", year=1968, author_id=1),
                    Book(title="B3", year=1984, author_id=2)])
        db.commit()

        rows = db.execute(
            select(Author.name, func.count(Book.id).label("n"))
            .join(Book, Book.author_id == Author.id)
            .group_by(Author.id)
            .order_by(func.count(Book.id).desc())
        ).all()
        for row in rows:
            print(f"{row.name}: {row.n}")


def exercise_9():
    from fastapi import Depends, FastAPI, status
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    engine, SessionMaker = fresh_db()
    app = FastAPI()

    def get_db():
        db = SessionMaker()
        try:
            yield db
        finally:
            db.close()

    @app.post("/authors", response_model=AuthorPublic,
              status_code=status.HTTP_201_CREATED)
    def create(payload: AuthorCreate,
               db: Annotated[Session, Depends(get_db)]):
        author = Author(**payload.model_dump())
        db.add(author)
        db.commit()
        db.refresh(author)
        return author

    client = TestClient(app)
    r = client.post("/authors", json={"name": "Le Guin", "country": "US"})
    print(r.status_code, r.json())


def exercise_10():
    from typing import List
    from fastapi import Depends, FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from sqlalchemy import select
    from typing_extensions import Annotated

    engine, SessionMaker = fresh_db()
    with SessionMaker() as db:
        db.add_all([Author(name=f"Author {n}") for n in range(1, 6)])
        db.commit()

    app = FastAPI()

    def get_db():
        db = SessionMaker()
        try:
            yield db
        finally:
            db.close()

    Db = Annotated[Session, Depends(get_db)]

    @app.get("/authors", response_model=List[AuthorPublic])
    def list_authors(db: Db, skip: int = 0, limit: int = 10):
        return db.scalars(select(Author).offset(skip).limit(limit)).all()

    @app.get("/authors/{author_id}", response_model=AuthorPublic)
    def get_author(author_id: int, db: Db):
        author = db.get(Author, author_id)
        if author is None:
            raise HTTPException(404, f"No author {author_id}")
        return author

    client = TestClient(app)
    print(len(client.get("/authors").json()))                 # 5
    print([a["name"] for a in client.get("/authors?skip=2&limit=2").json()])
    print(client.get("/authors/1").json())
    print(client.get("/authors/99").status_code)              # 404


def exercise_11():
    from typing import Optional
    from fastapi import Depends, FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from pydantic import BaseModel
    from typing_extensions import Annotated

    engine, SessionMaker = fresh_db()
    with SessionMaker() as db:
        db.add(Author(name="Original Name", country="UK"))
        db.commit()

    app = FastAPI()

    def get_db():
        db = SessionMaker()
        try:
            yield db
        finally:
            db.close()

    class AuthorUpdate(BaseModel):
        name: Optional[str] = None
        country: Optional[str] = None

    @app.patch("/authors/{author_id}", response_model=AuthorPublic)
    def patch(author_id: int, changes: AuthorUpdate,
              db: Annotated[Session, Depends(get_db)]):
        author = db.get(Author, author_id)
        if author is None:
            raise HTTPException(404, "not found")
        for field, value in changes.model_dump(exclude_unset=True).items():
            setattr(author, field, value)
        db.commit()
        db.refresh(author)
        return author

    client = TestClient(app)
    print("before:", client.get if False else "Original Name / UK")
    print("after: ", client.patch("/authors/1", json={"country": "US"}).json())
    # name is still "Original Name" - exclude_unset never wrote None over it


def exercise_12():
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    engine, SessionMaker = fresh_db()
    with SessionMaker() as db:
        for n in range(1, 5):
            db.add(Author(name=f"Author {n}"))
        db.commit()
        for author_id in range(1, 5):
            db.add_all([Book(title=f"B{author_id}-1", year=2000,
                             author_id=author_id),
                        Book(title=f"B{author_id}-2", year=2001,
                             author_id=author_id)])
        db.commit()

    with SessionMaker() as db:
        authors = db.scalars(select(Author)).all()
        counts = [len(a.books) for a in authors]
        print(f"lazy:         1 + {len(authors)} = {1 + len(authors)} queries "
              f"-> {counts}")

    with SessionMaker() as db:
        authors = db.scalars(
            select(Author).options(selectinload(Author.books))).all()
        counts = [len(a.books) for a in authors]
        print(f"selectinload: 2 queries -> {counts}")

    # Lazy loading issues one query for the authors and then one MORE
    # every time you touch author.books - N+1 in total. selectinload
    # fetches every related book in a single extra SELECT ... WHERE
    # author_id IN (...), so the count stays at 2 however many authors
    # there are.
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
