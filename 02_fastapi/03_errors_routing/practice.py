"""Topic 03 - Errors and Routing."""

from typing import Optional

from fastapi import (APIRouter, Depends, FastAPI, Header, HTTPException,
                     Request, status)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

app = FastAPI(title="Library API")


class BookNotFound(Exception):
    def __init__(self, book_id: int):
        self.book_id = book_id


class AlreadyBorrowed(Exception):
    def __init__(self, book_id: int, borrower: str):
        self.book_id = book_id
        self.borrower = borrower


@app.exception_handler(BookNotFound)
def book_not_found_handler(request: Request, exc: BookNotFound):
    return JSONResponse(status_code=404, content={
        "code": "BOOK_NOT_FOUND",
        "book_id": exc.book_id,
        "valid_ids": sorted(BOOKS.keys()),
    })


@app.exception_handler(AlreadyBorrowed)
def already_borrowed_handler(request: Request, exc: AlreadyBorrowed):
    return JSONResponse(status_code=409, content={
        "code": "ALREADY_BORROWED",
        "book_id": exc.book_id,
        "borrower": exc.borrower,
    })


@app.exception_handler(RequestValidationError)
def tidy_422(request: Request, exc: RequestValidationError):
    messages = []
    for error in exc.errors():
        field = ".".join(str(p) for p in error["loc"] if p != "body")
        messages.append(f"{field}: {error['msg']}")
    return JSONResponse(status_code=422, content={"errors": messages})


@app.exception_handler(Exception)
def unexpected(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"code": "INTERNAL_ERROR"})


BOOKS = {
    1: {"id": 1, "title": "Neuromancer", "owner": "ada", "borrowed_by": None},
    2: {"id": 2, "title": "Dune", "owner": "bob", "borrowed_by": "cass"},
}


def require_key(x_key: str = Header(default="")):
    if x_key != "letmein":
        raise HTTPException(status_code=401, detail="bad or missing X-Key")


books = APIRouter(prefix="/books", tags=["books"])
admin = APIRouter(prefix="/admin", tags=["admin"],
                  dependencies=[Depends(require_key)])


class BookCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    owner: str = Field(min_length=1)


class BookPublic(BaseModel):
    id: int
    title: str
    owner: str


@books.get("/available", summary="List books nobody has borrowed")
def available():
    return [b["id"] for b in BOOKS.values() if b["borrowed_by"] is None]


@books.get(
    "/{book_id}",
    response_model=BookPublic,
    summary="Fetch one book",
    responses={404: {"description": "No book with that id"}},
)
def read_book(book_id: int):
    if book_id not in BOOKS:
        raise BookNotFound(book_id)
    return BOOKS[book_id]


@books.post("/", response_model=BookPublic,
            status_code=status.HTTP_201_CREATED)
def create_book(book: BookCreate):
    for existing in BOOKS.values():
        if existing["title"] == book.title:
            raise HTTPException(status_code=409,
                                detail=f"'{book.title}' is already on the shelf")
    new_id = max(BOOKS) + 1
    BOOKS[new_id] = {"id": new_id, "title": book.title, "owner": book.owner,
                     "borrowed_by": None}
    return BOOKS[new_id]


@books.post("/{book_id}/borrow")
def borrow(book_id: int, borrower: str):
    if book_id not in BOOKS:
        raise BookNotFound(book_id)
    if BOOKS[book_id]["borrowed_by"] is not None:
        raise AlreadyBorrowed(book_id, BOOKS[book_id]["borrowed_by"])
    BOOKS[book_id]["borrowed_by"] = borrower
    return BOOKS[book_id]


@books.delete("/{book_id}")
def delete_book(book_id: int, user: str):
    if book_id not in BOOKS:
        raise BookNotFound(book_id)
    if BOOKS[book_id]["owner"] != user:
        raise HTTPException(status_code=403, detail="not your book")
    return {"deleted": BOOKS.pop(book_id)["id"]}


@admin.get("/stats")
def stats():
    borrowed = [b for b in BOOKS.values() if b["borrowed_by"]]
    return {"total": len(BOOKS), "borrowed": len(borrowed)}


@admin.get("/crash")
def crash():
    return 1 / 0


app.include_router(books)
app.include_router(admin)

client = TestClient(app, raise_server_exceptions=False)

checks = [
    ("GET", "/books/available", None, None),
    ("GET", "/books/1", None, None),
    ("GET", "/books/99", None, None),
    ("POST", "/books/", {"title": "Snow Crash", "owner": "ada"}, None),
    ("POST", "/books/", {"title": "Dune", "owner": "ada"}, None),
    ("POST", "/books/", {"title": "", "owner": ""}, None),
    ("POST", "/books/1/borrow?borrower=cass", None, None),
    ("POST", "/books/2/borrow?borrower=ada", None, None),
    ("DELETE", "/books/2?user=ada", None, None),
    ("DELETE", "/books/2?user=bob", None, None),
    ("GET", "/admin/stats", None, None),
    ("GET", "/admin/stats", None, {"X-Key": "letmein"}),
    ("GET", "/admin/crash", None, {"X-Key": "letmein"}),
]

for method, path, body, headers in checks:
    r = client.request(method, path, json=body, headers=headers)
    print(f"{method:<7} {path:<34} {r.status_code}  {r.json()}")

print()
spec = client.get("/openapi.json").json()
for path, methods in sorted(spec["paths"].items()):
    for method, route in methods.items():
        print(f"{method.upper():<7} {path:<34} "
              f"{route.get('tags')}  {sorted(route['responses'])}")
