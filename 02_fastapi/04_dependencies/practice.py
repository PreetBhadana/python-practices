"""Topic 04 - Dependencies."""

from typing import List, Optional

from fastapi import (APIRouter, Depends, FastAPI, Header, HTTPException,
                     Query, status)
from fastapi.testclient import TestClient
from pydantic import BaseModel
from typing_extensions import Annotated


class Settings(BaseModel):
    studio_name: str = "Riverside Studio"
    max_page_size: int = 20
    bookings_per_member: int = 2


SETTINGS = Settings()

request_log: List[str] = []
session_log: List[str] = []


def get_settings() -> Settings:
    return SETTINGS


def count_request():
    request_log.append("hit")


class Session:
    def __init__(self, session_id: int, classes: dict, bookings: list):
        self.id = session_id
        self.classes = classes
        self.bookings = bookings
        self.closed = False

    def all_classes(self) -> list:
        if self.closed:
            raise RuntimeError("session is closed")
        return list(self.classes.values())

    def get_class(self, class_id: int) -> Optional[dict]:
        return self.classes.get(class_id)

    def bookings_for(self, member: str) -> list:
        return [b for b in self.bookings if b["member"] == member]

    def add_booking(self, class_id: int, member: str) -> dict:
        booking = {"class_id": class_id, "member": member}
        self.bookings.append(booking)
        self.classes[class_id]["spots"] -= 1
        return booking

    def close(self):
        self.closed = True


CLASSES = {
    1: {"id": 1, "name": "Sunrise Yoga", "coach": "ada", "spots": 2},
    2: {"id": 2, "name": "Spin", "coach": "bob", "spots": 0},
    3: {"id": 3, "name": "Pilates", "coach": "ada", "spots": 5},
    4: {"id": 4, "name": "Barre", "coach": "bob", "spots": 4},
}

BOOKINGS: List[dict] = [{"class_id": 3, "member": "bob"}]

_session_number = {"n": 0}


def get_session():
    _session_number["n"] += 1
    session = Session(_session_number["n"], CLASSES, BOOKINGS)
    session_log.append(f"open-{session.id}")
    try:
        yield session
    finally:
        session.close()
        session_log.append(f"close-{session.id}")


MEMBERS = {
    "t-ada": {"name": "ada", "role": "member", "active": True},
    "t-bob": {"name": "bob", "role": "member", "active": True},
    "t-zoe": {"name": "zoe", "role": "admin", "active": True},
    "t-old": {"name": "old", "role": "member", "active": False},
}


def get_token(x_token: Annotated[Optional[str], Header()] = None) -> str:
    if not x_token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            "X-Token header is required")
    return x_token


def get_member(token: Annotated[str, Depends(get_token)]) -> dict:
    member = MEMBERS.get(token)
    if member is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown token")
    return member


def require_active(member: Annotated[dict, Depends(get_member)]) -> dict:
    if not member["active"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "this membership is not active")
    return member


class RoleRequired:
    def __init__(self, *allowed: str):
        self.allowed = allowed

    def __call__(self,
                 member: Annotated[dict, Depends(require_active)]) -> dict:
        if member["role"] not in self.allowed:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "requires one of: " + ", ".join(self.allowed))
        return member


admin_only = RoleRequired("admin")


class Page:
    def __init__(self, settings: Annotated[Settings, Depends(get_settings)],
                 skip: int = 0,
                 limit: Annotated[int, Query(ge=1)] = 10,
                 coach: Optional[str] = None):
        if limit > settings.max_page_size:
            raise HTTPException(
                422, f"limit may not exceed {settings.max_page_size}")
        self.skip = skip
        self.limit = limit
        self.coach = coach

    def apply(self, items: list) -> list:
        found = items
        if self.coach:
            found = [i for i in found if i["coach"] == self.coach]
        return found[self.skip:self.skip + self.limit]


app = FastAPI(title="Studio API", dependencies=[Depends(count_request)])

classes = APIRouter(prefix="/classes", tags=["classes"])
admin = APIRouter(prefix="/admin", tags=["admin"],
                  dependencies=[Depends(admin_only)])


class BookingOut(BaseModel):
    class_id: int
    member: str
    spots_left: int


@classes.get("")
def list_classes(page: Annotated[Page, Depends(Page)],
                 session: Annotated[Session, Depends(get_session)]):
    found = page.apply(session.all_classes())
    return {"coach": page.coach, "returned": len(found),
            "names": [c["name"] for c in found]}


@classes.get("/{class_id}")
def read_class(class_id: int,
               session: Annotated[Session, Depends(get_session)]):
    found = session.get_class(class_id)
    if found is None:
        raise HTTPException(404, f"no class with id {class_id}")
    return found


@classes.post("/{class_id}/book", response_model=BookingOut,
              status_code=status.HTTP_201_CREATED)
def book_class(class_id: int,
               member: Annotated[dict, Depends(require_active)],
               session: Annotated[Session, Depends(get_session)],
               settings: Annotated[Settings, Depends(get_settings)]):
    found = session.get_class(class_id)
    if found is None:
        raise HTTPException(404, f"no class with id {class_id}")
    if found["spots"] < 1:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"{found['name']} is full")
    mine = session.bookings_for(member["name"])
    if any(b["class_id"] == class_id for b in mine):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "you already booked this class")
    if len(mine) >= settings.bookings_per_member:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"limit of {settings.bookings_per_member} bookings reached")
    booking = session.add_booking(class_id, member["name"])
    return {"class_id": booking["class_id"], "member": booking["member"],
            "spots_left": found["spots"]}


@app.get("/me")
def read_me(member: Annotated[dict, Depends(require_active)]):
    return member


@admin.get("/bookings")
def all_bookings(session: Annotated[Session, Depends(get_session)]):
    return {"total": len(session.bookings), "bookings": session.bookings}


@admin.get("/settings")
def read_config(settings: Annotated[Settings, Depends(get_settings)]):
    return settings


app.include_router(classes)
app.include_router(admin)

client = TestClient(app)

checks = [
    ("GET", "/classes", None),
    ("GET", "/classes?coach=ada&limit=1", None),
    ("GET", "/classes?limit=50", None),
    ("GET", "/classes/9", None),
    ("GET", "/me", None),
    ("GET", "/me", {"X-Token": "nope"}),
    ("GET", "/me", {"X-Token": "t-old"}),
    ("GET", "/me", {"X-Token": "t-ada"}),
    ("POST", "/classes/1/book", {"X-Token": "t-ada"}),
    ("POST", "/classes/1/book", {"X-Token": "t-ada"}),
    ("POST", "/classes/2/book", {"X-Token": "t-ada"}),
    ("POST", "/classes/3/book", {"X-Token": "t-ada"}),
    ("POST", "/classes/4/book", {"X-Token": "t-ada"}),
    ("POST", "/classes/1/book", {"X-Token": "t-bob"}),
    ("GET", "/admin/bookings", {"X-Token": "t-ada"}),
    ("GET", "/admin/bookings", {"X-Token": "t-zoe"}),
]

request_log.clear()
session_log.clear()

for method, path, headers in checks:
    r = client.request(method, path, headers=headers)
    print(f"{method:<5} {path:<28} {(headers or {}).get('X-Token', '-'):<7} "
          f"{r.status_code}  {r.json()}")

print()
print("requests counted by the app-level dependency:", len(request_log))
print("sessions opened and closed:", session_log[:4], "...", session_log[-2:])
print("every open has its close:",
      session_log.count("open-1") == session_log.count("close-1"))

print()


def fake_session():
    session = Session(0, {7: {"id": 7, "name": "Test Class", "coach": "qa",
                              "spots": 1}}, [])
    try:
        yield session
    finally:
        session.close()


def fake_member() -> dict:
    return {"name": "tester", "role": "admin", "active": True}


print("real      ", client.get("/classes").json())

app.dependency_overrides[get_session] = fake_session
app.dependency_overrides[require_active] = fake_member

print("overridden", client.get("/classes").json())
print("no token  ", client.post("/classes/7/book").json())
print("admin too ", client.get("/admin/bookings").json())

app.dependency_overrides.clear()
print("cleared   ", client.get("/classes").json())
