"""Topic 05 - Databases with SQLAlchemy."""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, status
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import ForeignKey, String, create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import (DeclarativeBase, Mapped, Session, mapped_column,
                            relationship, selectinload, sessionmaker)
from sqlalchemy.pool import StaticPool
from typing_extensions import Annotated


class Base(DeclarativeBase):
    pass


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    city: Mapped[Optional[str]] = mapped_column(String(60), default=None)

    plants: Mapped[List["Plant"]] = relationship(
        back_populates="supplier", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"Supplier(id={self.id}, name={self.name!r})"


class Plant(Base):
    __tablename__ = "plants"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), index=True)
    sku: Mapped[str] = mapped_column(String(20), unique=True)
    price: Mapped[float]
    stock: Mapped[int] = mapped_column(default=0)
    indoor: Mapped[bool] = mapped_column(default=True)
    added_on: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    supplier: Mapped["Supplier"] = relationship(back_populates="plants")

    def __repr__(self) -> str:
        return f"Plant(id={self.id}, name={self.name!r}, stock={self.stock})"


engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                       poolclass=StaticPool)
SessionLocal = sessionmaker(bind=engine, autoflush=False,
                            expire_on_commit=False)
Base.metadata.create_all(engine)

queries = {"n": 0}


@event.listens_for(engine, "before_cursor_execute")
def count_queries(conn, cursor, statement, params, context, executemany):
    queries["n"] += 1


with SessionLocal() as setup:
    setup.add_all([Supplier(name="Fernwood", city="Leeds"),
                   Supplier(name="Glasshouse Co", city="Bristol"),
                   Supplier(name="Dormant Ltd", city="Hull")])
    setup.commit()
    setup.add_all([
        Plant(name="Monstera", sku="MON-1", price=24.0, stock=8, supplier_id=1),
        Plant(name="Fiddle Leaf Fig", sku="FIG-1", price=45.0, stock=0,
              supplier_id=1),
        Plant(name="Spider Plant", sku="SPI-1", price=9.5, stock=40,
              supplier_id=1),
        Plant(name="Olive Tree", sku="OLI-1", price=65.0, stock=3,
              indoor=False, supplier_id=2),
        Plant(name="Lavender", sku="LAV-1", price=7.0, stock=120,
              indoor=False, supplier_id=2),
    ])
    setup.commit()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]


class SupplierPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    city: Optional[str]


class SupplierCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    city: Optional[str] = None


class PlantCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    sku: str = Field(min_length=3, max_length=20)
    price: float = Field(gt=0)
    stock: int = Field(default=0, ge=0)
    indoor: bool = True
    supplier_id: int


class PlantUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1)
    price: Optional[float] = Field(default=None, gt=0)
    stock: Optional[int] = Field(default=None, ge=0)
    indoor: Optional[bool] = None


class PlantPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    sku: str
    price: float
    stock: int
    indoor: bool
    supplier: SupplierPublic


app = FastAPI(title="Nursery API")

suppliers = APIRouter(prefix="/suppliers", tags=["suppliers"])
plants = APIRouter(prefix="/plants", tags=["plants"])


@suppliers.post("", response_model=SupplierPublic,
                status_code=status.HTTP_201_CREATED)
def create_supplier(payload: SupplierCreate, db: DbSession):
    supplier = Supplier(**payload.model_dump())
    db.add(supplier)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"supplier {payload.name!r} already exists")
    db.refresh(supplier)
    return supplier


@suppliers.get("", response_model=List[SupplierPublic])
def list_suppliers(db: DbSession):
    return db.scalars(select(Supplier).order_by(Supplier.name)).all()


@suppliers.get("/{supplier_id}/plants", response_model=List[PlantPublic])
def supplier_plants(supplier_id: int, db: DbSession):
    supplier = db.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(404, f"no supplier with id {supplier_id}")
    return db.scalars(
        select(Plant)
        .options(selectinload(Plant.supplier))
        .where(Plant.supplier_id == supplier_id)
        .order_by(Plant.name)).all()


@plants.get("", response_model=List[PlantPublic])
def list_plants(
    db: DbSession,
    skip: int = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    search: Optional[str] = None,
    indoor: Optional[bool] = None,
    in_stock: bool = False,
    max_price: Optional[float] = None,
):
    statement = select(Plant).options(selectinload(Plant.supplier))
    if search:
        statement = statement.where(Plant.name.ilike(f"%{search}%"))
    if indoor is not None:
        statement = statement.where(Plant.indoor == indoor)
    if in_stock:
        statement = statement.where(Plant.stock > 0)
    if max_price is not None:
        statement = statement.where(Plant.price <= max_price)
    statement = statement.order_by(Plant.name).offset(skip).limit(limit)
    return db.scalars(statement).all()


@plants.get("/{plant_id}", response_model=PlantPublic)
def read_plant(plant_id: int, db: DbSession):
    plant = db.get(Plant, plant_id)
    if plant is None:
        raise HTTPException(404, f"no plant with id {plant_id}")
    return plant


@plants.post("", response_model=PlantPublic,
             status_code=status.HTTP_201_CREATED)
def create_plant(payload: PlantCreate, db: DbSession):
    if db.get(Supplier, payload.supplier_id) is None:
        raise HTTPException(422, f"no supplier with id {payload.supplier_id}")
    plant = Plant(**payload.model_dump())
    db.add(plant)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"sku {payload.sku!r} already exists")
    db.refresh(plant)
    return plant


@plants.patch("/{plant_id}", response_model=PlantPublic)
def update_plant(plant_id: int, changes: PlantUpdate, db: DbSession):
    plant = db.get(Plant, plant_id)
    if plant is None:
        raise HTTPException(404, f"no plant with id {plant_id}")
    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(plant, field, value)
    db.commit()
    db.refresh(plant)
    return plant


@plants.delete("/{plant_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plant(plant_id: int, db: DbSession):
    plant = db.get(Plant, plant_id)
    if plant is None:
        raise HTTPException(404, f"no plant with id {plant_id}")
    db.delete(plant)
    db.commit()


@app.get("/stats")
def stats(db: DbSession):
    rows = db.execute(
        select(Supplier.name,
               func.count(Plant.id).label("lines"),
               func.sum(Plant.stock).label("units"))
        .outerjoin(Plant, Plant.supplier_id == Supplier.id)
        .group_by(Supplier.id)
        .order_by(func.count(Plant.id).desc())
    ).all()
    return {"total_plants": db.scalar(select(func.count()).select_from(Plant)),
            "by_supplier": [{"name": r.name, "lines": r.lines,
                             "units": r.units or 0} for r in rows]}


app.include_router(suppliers)
app.include_router(plants)

client = TestClient(app)

checks = [
    ("GET", "/plants?limit=3", None),
    ("GET", "/plants?search=plant", None),
    ("GET", "/plants?indoor=false&in_stock=true", None),
    ("GET", "/plants?max_price=10", None),
    ("GET", "/plants/1", None),
    ("GET", "/plants/99", None),
    ("POST", "/plants", {"name": "Calathea", "sku": "CAL-1", "price": 18.0,
                         "stock": 6, "supplier_id": 1}),
    ("POST", "/plants", {"name": "Clone", "sku": "MON-1", "price": 18.0,
                         "supplier_id": 1}),
    ("POST", "/plants", {"name": "Orphan", "sku": "ORP-1", "price": 5.0,
                         "supplier_id": 99}),
    ("POST", "/plants", {"name": "Free", "sku": "FRE-1", "price": 0,
                         "supplier_id": 1}),
    ("PATCH", "/plants/2", {"stock": 12}),
    ("DELETE", "/plants/3", None),
    ("GET", "/plants/3", None),
    ("POST", "/suppliers", {"name": "Fernwood"}),
    ("GET", "/suppliers/1/plants", None),
    ("GET", "/stats", None),
]

for method, path, body in checks:
    r = client.request(method, path, json=body)
    if r.status_code == 204:
        payload = "(no content)"
    elif isinstance(r.json(), list):
        payload = [item["name"] for item in r.json()]
    else:
        payload = r.json()
    print(f"{method:<7}{path:<38}{r.status_code}  {str(payload)[:84]}")

print()
with SessionLocal() as db:
    queries["n"] = 0
    rows = db.scalars(select(Supplier)).all()
    lazy = [len(s.plants) for s in rows]
    print(f"lazy         {queries['n']} queries  {lazy}")

with SessionLocal() as db:
    queries["n"] = 0
    rows = db.scalars(
        select(Supplier).options(selectinload(Supplier.plants))).all()
    eager = [len(s.plants) for s in rows]
    print(f"selectinload {queries['n']} queries  {eager}")

print()
with SessionLocal() as db:
    before = db.scalar(select(func.count()).select_from(Supplier))
    try:
        db.add_all([Supplier(name="Rolled Back One"),
                    Supplier(name="Rolled Back Two")])
        db.flush()
        print("inside the transaction:",
              db.scalar(select(func.count()).select_from(Supplier)))
        raise ValueError("abandoning the import")
    except ValueError as e:
        db.rollback()
        print("rolled back after:", e)
    print(f"suppliers before={before} "
          f"after={db.scalar(select(func.count()).select_from(Supplier))}")

print()
test_engine = create_engine("sqlite://",
                            connect_args={"check_same_thread": False},
                            poolclass=StaticPool)
TestSession = sessionmaker(bind=test_engine, expire_on_commit=False)
Base.metadata.create_all(test_engine)


def override_get_db():
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

print("test db, empty   ", client.get("/suppliers").json())
print("test db, created ", client.post("/suppliers",
                                       json={"name": "Only Supplier",
                                             "city": "Nowhere"}).json())
print("test db, stats   ", client.get("/stats").json())

app.dependency_overrides.clear()

print("real db, stats   ", client.get("/stats").json()["total_plants"],
      "plants still there")
