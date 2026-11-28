"""Topic 02 - Pydantic Models."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, field_validator

app = FastAPI()

class Book(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    author: str = Field(min_length=1)
    year: int = Field(ge=1400, le=2100)
    pages: int = Field(default=0, ge=0)
    in_stock: bool = True

    @field_validator("title")
    @classmethod
    def title_is_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("title cannot be only whitespace")
        return cleaned

    @field_validator("author")
    @classmethod
    def tidy_author(cls, value: str) -> str:
        return value.strip().title()

@app.post("/books")
def create_book(book: Book):
    return {"received": book.title, "by": book.author, "year": book.year}

client = TestClient(app)

test = {
    "valid": {"title": "Neuromancer", "author": "Gibson", "year": 1984},
    "empty title":  {"title": "", "author": "Gibson", "year": 1984},
    "year 999":     {"title": "Old", "author": "X", "year": 999},
    "year 3000":    {"title": "Future", "author": "X", "year": 3000},
    "negative pages": {"title": "Odd", "author": "X", "year": 2000, "pages": -5},
    "blank title":  {"title": "   ", "author": "gibson", "year": 1984},
    "messy author": {"title": "Count Zero", "author": "  wiLLiam gibson  ", "year": 1986},
}

for name, payload in test.items():
    r = client.post("/books", json=payload)
    print(f"{name:<16} {r.status_code}  {r.json() if r.status_code == 200 else ''}")


# Emaple of Respose model --- 
# response_model: controlling what goes out

class UserCreate(BaseModel):
    username: str
    email: str
    password: str

class UserPublic(BaseModel):
    id: int
    username: str
    email: str

DB = []

@app.post("/users", response_model=UserPublic, status_code=201)
def create_user(user: UserCreate):
    stored = {
        "id": len(DB) + 1,
        "username": user.username,
        "email": user.email,
        "hashed_password": "pretend-hash-of-" + user.password,
        "is_admin": False,
    }
    DB.append(stored)
    return stored

r = client.post("/users", json={
    "username": "preet",
    "email": "p@x.com",
    "password": "hunter123"
})

print("stored:  ", DB[0])
print("returned:", r.json())
