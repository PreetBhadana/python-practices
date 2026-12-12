"""
05 - DATABASES : EXTRA PRACTICE QUESTIONS (ANSWERED)

Not the lesson exercises. lesson.py uses authors and books and
practice.py is a plant nursery; this file is a vehicle fleet, so the
ideas repeat but the code does not.

    Q1-Q4    models, NOT NULL, the four query verbs, filtering
    Q5-Q8    relationships, cascade, update, delete, transactions
    Q9-Q12   joins, a CRUD API, test databases, N+1 counted for real
    Q13-Q15  three traps that cost people hours

Every question is answered. The question is the docstring, the answer is
the code under it.

    1. Run it:  python3 practice_questions.py
    2. Read the output, then read the code that produced it.
    3. Change something and run it again. Break it on purpose.

EVERY QUESTION BUILDS ITS OWN DATABASE

    fleet_db() hands back a brand new in-memory SQLite database with the
    tables already created. Questions that write rows would otherwise see
    each other's data and the numbers would stop making sense.

Run me:   python3 practice_questions.py
"""

# pyright: reportArgumentType=false
# pyright: reportCallIssue=false
# pyright: reportOptionalMemberAccess=false

from datetime import date
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (ForeignKey, String, create_engine, event, func,
                        inspect, select)
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import (DeclarativeBase, Mapped, Session, mapped_column,
                            relationship, selectinload, sessionmaker)
from sqlalchemy.pool import StaticPool
from typing_extensions import Annotated


class Base(DeclarativeBase):
    pass


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(primary_key=True)
    plate: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    model: Mapped[str] = mapped_column(String(60))
    year: Mapped[int]
    mileage: Mapped[int] = mapped_column(default=0)
    depot: Mapped[Optional[str]] = mapped_column(String(40), default=None)

    visits: Mapped[List["ServiceVisit"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"Vehicle(id={self.id}, plate={self.plate!r}, model={self.model!r})"


class ServiceVisit(Base):
    __tablename__ = "service_visits"

    id: Mapped[int] = mapped_column(primary_key=True)
    reason: Mapped[str] = mapped_column(String(100))
    cost: Mapped[float]
    visited_on: Mapped[date] = mapped_column(default=date.today)

    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"))
    vehicle: Mapped["Vehicle"] = relationship(back_populates="visits")

    def __repr__(self) -> str:
        return f"ServiceVisit(id={self.id}, reason={self.reason!r}, cost={self.cost})"


def fleet_db(expire_on_commit=False):
    engine = create_engine("sqlite://",
                           connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, autoflush=False,
                                expire_on_commit=expire_on_commit)


def seed(SessionMaker):
    with SessionMaker() as db:
        db.add_all([
            Vehicle(plate="AB12 CDE", model="Transit", year=2019,
                    mileage=81000, depot="North"),
            Vehicle(plate="FG34 HIJ", model="Sprinter", year=2021,
                    mileage=42000, depot="North"),
            Vehicle(plate="KL56 MNO", model="Transit", year=2016,
                    mileage=190000, depot="South"),
            Vehicle(plate="PQ78 RST", model="Caddy", year=2023,
                    mileage=9000, depot="South"),
        ])
        db.commit()
        db.add_all([
            ServiceVisit(reason="Brakes", cost=420.0, vehicle_id=1),
            ServiceVisit(reason="MOT", cost=55.0, vehicle_id=1),
            ServiceVisit(reason="Clutch", cost=980.0, vehicle_id=3),
            ServiceVisit(reason="MOT", cost=55.0, vehicle_id=3),
            ServiceVisit(reason="Tyres", cost=310.0, vehicle_id=3),
        ])
        db.commit()


def query_counter(engine):
    box = {"n": 0}

    @event.listens_for(engine, "before_cursor_execute")
    def _count(conn, cursor, statement, params, context, executemany):
        box["n"] += 1

    return box


# ==========================================================================
# Models and reading
# ==========================================================================


def question_1():
    """A model is a table and a type hint is a column.
    Create a fresh database, insert three vehicles, read them back
    ordered by year, and print the tables SQLAlchemy created."""
    engine, SessionMaker = fleet_db()

    with SessionMaker() as db:
        db.add_all([Vehicle(plate="AA11 AAA", model="Transit", year=2019),
                    Vehicle(plate="BB22 BBB", model="Caddy", year=2023),
                    Vehicle(plate="CC33 CCC", model="Sprinter", year=2016)])
        db.commit()

        for v in db.scalars(select(Vehicle).order_by(Vehicle.year)).all():
            print(f"   {v.year}  {v.plate:<10}{v.model}")

    print("   tables:", sorted(Base.metadata.tables))
    print("   columns on vehicles:",
          [c["name"] for c in inspect(engine).get_columns("vehicles")])


def question_2():
    """Mapped[str] and Mapped[Optional[str]] are not the same column.
    Insert a vehicle leaving the optional `depot` out, then one leaving
    the required `model` out, and print what the database says."""
    engine, SessionMaker = fleet_db()

    with SessionMaker() as db:
        db.add(Vehicle(plate="AA11 AAA", model="Transit", year=2019))
        db.commit()
        print(f"   optional left out  ok, depot = {db.get(Vehicle, 1).depot}")

        db.add(Vehicle(plate="BB22 BBB", year=2020))
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            print(f"   required left out  {type(exc).__name__}: {exc.orig}")

    print("   Mapped[int] is NOT NULL, Mapped[Optional[int]] is nullable")


def question_3():
    """Four verbs cover almost every read.
    Show db.get, db.scalar, db.scalars and db.execute on the same data,
    and say what each one gives back."""
    engine, SessionMaker = fleet_db()
    seed(SessionMaker)

    with SessionMaker() as db:
        by_pk = db.get(Vehicle, 1)
        one = db.scalar(select(Vehicle).where(Vehicle.plate == "PQ78 RST"))
        none = db.scalar(select(Vehicle).where(Vehicle.plate == "ZZ99 ZZZ"))
        every = db.scalars(select(Vehicle)).all()
        rows = db.execute(select(Vehicle.plate, Vehicle.mileage)
                          .order_by(Vehicle.mileage.desc()).limit(2)).all()

        print(f"   db.get(M, pk)      {by_pk}")
        print(f"   db.scalar(...)     {one}")
        print(f"   no match           {none}")
        print(f"   db.scalars().all() {len(every)} objects")
        print(f"   db.execute().all() {[(r.plate, r.mileage) for r in rows]}")

    print("   scalars gives objects, execute gives rows you unpack by name")


def question_4():
    """Filters are built up, not written in one go.
    Write a function that takes optional depot, min_mileage and model
    arguments, builds a select() conditionally, and show four different
    combinations."""
    engine, SessionMaker = fleet_db()
    seed(SessionMaker)

    def find(db, depot=None, min_mileage=None, model=None, limit=10):
        statement = select(Vehicle)
        if depot:
            statement = statement.where(Vehicle.depot == depot)
        if min_mileage is not None:
            statement = statement.where(Vehicle.mileage >= min_mileage)
        if model:
            statement = statement.where(Vehicle.model.ilike(f"%{model}%"))
        statement = statement.order_by(Vehicle.mileage.desc()).limit(limit)
        return [v.plate for v in db.scalars(statement).all()]

    with SessionMaker() as db:
        print(f"   everything         {find(db)}")
        print(f"   depot=North        {find(db, depot='North')}")
        print(f"   mileage >= 80000   {find(db, min_mileage=80000)}")
        print(f"   model~transit      {find(db, model='transit')}")
        print(f"   count              "
              f"{db.scalar(select(func.count()).select_from(Vehicle))}")


# ==========================================================================
# Relationships and writing
# ==========================================================================


def question_5():
    """back_populates wires both directions, cascade decides what dies
    with the parent.
    Print one vehicle's visits and one visit's vehicle, then delete the
    vehicle and show what happened to its visits."""
    engine, SessionMaker = fleet_db()
    seed(SessionMaker)

    with SessionMaker() as db:
        vehicle = db.get(Vehicle, 3)
        print(f"   vehicle.visits     "
              f"{[v.reason for v in vehicle.visits]}")
        print(f"   visit.vehicle      {db.get(ServiceVisit, 3).vehicle.plate}")

        before = db.scalar(select(func.count()).select_from(ServiceVisit))
        db.delete(vehicle)
        db.commit()
        after = db.scalar(select(func.count()).select_from(ServiceVisit))

        print(f"   visits before      {before}")
        print(f"   visits after       {after}")

    print("   cascade='all, delete-orphan' removed the children with it")


def question_6():
    """There is no UPDATE statement in SQLAlchemy code.
    Fetch a vehicle, change its mileage by assignment, commit, and show
    the value before and after. Then change one that does not exist and
    show what db.get returns."""
    engine, SessionMaker = fleet_db()
    seed(SessionMaker)

    with SessionMaker() as db:
        vehicle = db.get(Vehicle, 2)
        print(f"   before             {vehicle.mileage}")

        vehicle.mileage = 48500
        db.commit()
        db.refresh(vehicle)

        print(f"   after              {vehicle.mileage}")
        print(f"   missing id         {db.get(Vehicle, 99)}")

    with SessionMaker() as db:
        print(f"   re-read in a new session  {db.get(Vehicle, 2).mileage}")


def question_7():
    """flush sends the SQL, commit makes it permanent.
    Insert two vehicles, flush, print the count inside the transaction,
    raise, roll back, and print the count again."""
    engine, SessionMaker = fleet_db()
    seed(SessionMaker)

    with SessionMaker() as db:
        before = db.scalar(select(func.count()).select_from(Vehicle))

        try:
            db.add_all([Vehicle(plate="XX11 XXX", model="Temp", year=2024),
                        Vehicle(plate="YY22 YYY", model="Temp", year=2024)])
            db.flush()
            print(f"   after flush        "
                  f"{db.scalar(select(func.count()).select_from(Vehicle))}"
                  f"  (visible inside the transaction)")
            raise ValueError("the import file was corrupt")
        except ValueError as e:
            db.rollback()
            print(f"   rolled back        {e}")

        print(f"   before={before}  after="
              f"{db.scalar(select(func.count()).select_from(Vehicle))}")

    with SessionMaker() as db:
        try:
            with db.begin():
                db.add(Vehicle(plate="ZZ33 ZZZ", model="Temp", year=2024))
                raise RuntimeError("failing after the insert")
        except RuntimeError:
            pass
        print(f"   with db.begin()    "
              f"{db.scalar(select(func.count()).select_from(Vehicle))}"
              f"  (it rolled back for you)")


def question_8():
    """A unique constraint is the database's job, so you find out at
    commit time.
    Insert a duplicate plate, catch IntegrityError, roll back, and show
    the session still works afterwards."""
    engine, SessionMaker = fleet_db()
    seed(SessionMaker)

    with SessionMaker() as db:
        db.add(Vehicle(plate="AB12 CDE", model="Clone", year=2024))
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            print(f"   duplicate plate    {type(exc).__name__}: {exc.orig}")

        print(f"   session still usable  "
              f"{db.scalar(select(func.count()).select_from(Vehicle))} vehicles")
        db.add(Vehicle(plate="UV90 WXY", model="Caddy", year=2024))
        db.commit()
        print(f"   and still writable    "
              f"{db.scalar(select(func.count()).select_from(Vehicle))} vehicles")


# ==========================================================================
# Joins, an API, and N+1
# ==========================================================================


def question_9():
    """join drops parents with no children. outerjoin keeps them.
    Print each vehicle's plate, how many service visits it has and what
    they cost, both ways, and say which one you want for a report."""
    engine, SessionMaker = fleet_db()
    seed(SessionMaker)

    with SessionMaker() as db:
        inner = db.execute(
            select(Vehicle.plate, func.count(ServiceVisit.id).label("visits"),
                   func.sum(ServiceVisit.cost).label("spent"))
            .join(ServiceVisit, ServiceVisit.vehicle_id == Vehicle.id)
            .group_by(Vehicle.id)
            .order_by(func.sum(ServiceVisit.cost).desc())).all()

        outer = db.execute(
            select(Vehicle.plate, func.count(ServiceVisit.id).label("visits"),
                   func.sum(ServiceVisit.cost).label("spent"))
            .outerjoin(ServiceVisit, ServiceVisit.vehicle_id == Vehicle.id)
            .group_by(Vehicle.id)
            .order_by(Vehicle.plate)).all()

        print("   join:")
        for r in inner:
            print(f"     {r.plate:<10}{r.visits} visits  {r.spent}")
        print("   outerjoin:")
        for r in outer:
            print(f"     {r.plate:<10}{r.visits} visits  {r.spent or 0}")

    print("   a fleet report wants outerjoin - a van with no visits is news")


def question_10():
    """The model is the table, the schema is the response.
    Build a small API over the fleet with get_db, a response_model using
    from_attributes, a 404, and a POST that validates. Test four calls."""
    engine, SessionMaker = fleet_db()
    seed(SessionMaker)

    app = FastAPI()
    client = TestClient(app)

    def get_db():
        db = SessionMaker()
        try:
            yield db
        finally:
            db.close()

    Db = Annotated[Session, Depends(get_db)]

    class VehiclePublic(BaseModel):
        model_config = ConfigDict(from_attributes=True)
        id: int
        plate: str
        model: str
        year: int
        mileage: int

    class VehicleCreate(BaseModel):
        plate: str = Field(min_length=6, max_length=10)
        model: str = Field(min_length=1)
        year: int = Field(ge=1950, le=2100)
        mileage: int = Field(default=0, ge=0)

    @app.get("/vehicles", response_model=List[VehiclePublic])
    def list_vehicles(db: Db, skip: int = 0, limit: int = 10):
        return db.scalars(
            select(Vehicle).order_by(Vehicle.id).offset(skip).limit(limit)).all()

    @app.get("/vehicles/{vehicle_id}", response_model=VehiclePublic)
    def read_vehicle(vehicle_id: int, db: Db):
        vehicle = db.get(Vehicle, vehicle_id)
        if vehicle is None:
            raise HTTPException(404, f"no vehicle with id {vehicle_id}")
        return vehicle

    @app.post("/vehicles", response_model=VehiclePublic,
              status_code=status.HTTP_201_CREATED)
    def create_vehicle(payload: VehicleCreate, db: Db):
        vehicle = Vehicle(**payload.model_dump())
        db.add(vehicle)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, f"plate {payload.plate!r} already exists")
        db.refresh(vehicle)
        return vehicle

    print(f"   list               "
          f"{[v['plate'] for v in client.get('/vehicles?limit=2').json()]}")
    print(f"   one                {client.get('/vehicles/1').json()}")
    print(f"   missing            {client.get('/vehicles/99').status_code}  "
          f"{client.get('/vehicles/99').json()}")
    created = client.post("/vehicles", json={"plate": "UV90 WXY",
                                             "model": "Caddy", "year": 2024})
    print(f"   created            {created.status_code}  {created.json()}")
    clash = client.post("/vehicles", json={"plate": "UV90 WXY",
                                           "model": "Caddy", "year": 2024})
    print(f"   duplicate plate    {clash.status_code}  {clash.json()}")
    print("   the endpoint returned a Vehicle object, not a dict - "
          "from_attributes did the rest")


def question_11():
    """A test must not touch the real database.
    Build an app over one database, override get_db with a second empty
    one, show the responses change, clear it and show the first database
    was never touched."""
    real_engine, RealSession = fleet_db()
    seed(RealSession)

    app = FastAPI()
    client = TestClient(app)

    def get_db():
        db = RealSession()
        try:
            yield db
        finally:
            db.close()

    @app.get("/plates")
    def plates(db: Annotated[Session, Depends(get_db)]):
        return [v.plate for v in db.scalars(select(Vehicle)).all()]

    test_engine, TestSession = fleet_db()
    with TestSession() as db:
        db.add(Vehicle(plate="TE57 ING", model="Fixture", year=2024))
        db.commit()

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    print(f"   real               {client.get('/plates').json()}")

    app.dependency_overrides[get_db] = override_get_db
    print(f"   overridden         {client.get('/plates').json()}")

    app.dependency_overrides.clear()
    print(f"   cleared            {client.get('/plates').json()}")
    print("   two databases, one app, no change to the endpoint")


def question_12():
    """N+1 is not a theory - count the queries.
    Hook a counter onto the engine, load every vehicle and touch
    .visits, then do it again with selectinload, and print both counts."""
    engine, SessionMaker = fleet_db()

    with SessionMaker() as db:
        for n in range(1, 11):
            db.add(Vehicle(plate=f"VAN{n:02d} XYZ", model="Transit",
                           year=2020))
        db.commit()
        for vehicle_id in range(1, 11):
            db.add_all([ServiceVisit(reason="MOT", cost=55.0,
                                     vehicle_id=vehicle_id),
                        ServiceVisit(reason="Service", cost=180.0,
                                     vehicle_id=vehicle_id)])
        db.commit()

    counted = query_counter(engine)

    with SessionMaker() as db:
        counted["n"] = 0
        vehicles = db.scalars(select(Vehicle)).all()
        total = sum(len(v.visits) for v in vehicles)
        print(f"   lazy               {counted['n']} queries for "
              f"{len(vehicles)} vehicles, {total} visits")

    with SessionMaker() as db:
        counted["n"] = 0
        vehicles = db.scalars(
            select(Vehicle).options(selectinload(Vehicle.visits))).all()
        total = sum(len(v.visits) for v in vehicles)
        print(f"   selectinload       {counted['n']} queries for "
              f"{len(vehicles)} vehicles, {total} visits")

    print("   10 vehicles cost 11 queries. 10,000 would cost 10,001.")
    print("   selectinload stays at 2 whatever the row count.")


# ==========================================================================
# THREE TRAPS
# ==========================================================================


def question_13():
    """TRAP 1 - the default sessionmaker expires your objects.
    Create a vehicle with expire_on_commit left at its default, close
    the session, then read an attribute. Do the same with
    expire_on_commit=False."""
    engine, DefaultSession = fleet_db(expire_on_commit=True)

    db = DefaultSession()
    vehicle = Vehicle(plate="AA11 AAA", model="Transit", year=2019)
    db.add(vehicle)
    db.commit()
    db.close()

    try:
        print("   default:", vehicle.plate)
    except Exception as exc:
        print(f"   expire_on_commit=True   {type(exc).__name__}")

    engine2, KeptSession = fleet_db(expire_on_commit=False)
    db = KeptSession()
    vehicle = Vehicle(plate="BB22 BBB", model="Caddy", year=2023)
    db.add(vehicle)
    db.commit()
    db.close()
    print(f"   expire_on_commit=False  id={vehicle.id} {vehicle.plate}")

    print("   commit() expires every object, so the next attribute read goes")
    print("   back to the database - and the session is already closed.")
    print("   FastAPI serialises AFTER your get_db finally block runs, which")
    print("   is why expire_on_commit=False is in nearly every project.")


def question_14():
    """TRAP 2 - a failed commit poisons the session.
    Trigger an IntegrityError and DO NOT roll back. Then try an
    unrelated read and show what happens."""
    engine, SessionMaker = fleet_db()
    seed(SessionMaker)

    with SessionMaker() as db:
        db.add(Vehicle(plate="AB12 CDE", model="Clone", year=2024))
        try:
            db.commit()
        except IntegrityError:
            print("   commit failed      IntegrityError (rollback skipped)")

        try:
            db.scalar(select(func.count()).select_from(Vehicle))
        except Exception as exc:
            print(f"   an unrelated read  {type(exc).__name__}")

        db.rollback()
        print(f"   after rollback     "
              f"{db.scalar(select(func.count()).select_from(Vehicle))} vehicles")

    print("   the second error happens somewhere else entirely, in code that")
    print("   did nothing wrong. On any write failure, roll back immediately.")


def question_15():
    """TRAP 3 - create_all() cannot change a table that already exists.
    Create a table from one model, then define the same table with an
    extra column, call create_all() again and show what you get."""
    class BaseV1(DeclarativeBase):
        pass

    class DepotV1(BaseV1):
        __tablename__ = "depots"
        id: Mapped[int] = mapped_column(primary_key=True)
        name: Mapped[str] = mapped_column(String(50))

    engine = create_engine("sqlite://", poolclass=StaticPool)
    BaseV1.metadata.create_all(engine)
    print("   after create_all   ",
          [c["name"] for c in inspect(engine).get_columns("depots")])

    class BaseV2(DeclarativeBase):
        pass

    class DepotV2(BaseV2):
        __tablename__ = "depots"
        id: Mapped[int] = mapped_column(primary_key=True)
        name: Mapped[str] = mapped_column(String(50))
        region: Mapped[Optional[str]] = mapped_column(String(50), default=None)

    BaseV2.metadata.create_all(engine)
    print("   added a column, ran create_all again:",
          [c["name"] for c in inspect(engine).get_columns("depots")])

    SessionMaker = sessionmaker(bind=engine)
    with SessionMaker() as db:
        try:
            db.scalars(select(DepotV2)).all()
        except OperationalError as exc:
            print(f"   querying it        {type(exc).__name__}: {exc.orig}")

    print("   create_all only creates what is MISSING. It never ALTERs.")
    print("   Your model and your database silently disagree until something")
    print("   reads the new column. This is the whole reason Alembic exists.")


# ==========================================================================
# RUNNER
# ==========================================================================

QUESTIONS = [question_1, question_2, question_3, question_4, question_5,
             question_6, question_7, question_8, question_9, question_10,
             question_11, question_12, question_13, question_14, question_15]


def run_questions():
    print()
    print("=" * 74)
    print("05 DATABASES - EXTRA PRACTICE QUESTIONS (ANSWERED)")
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
