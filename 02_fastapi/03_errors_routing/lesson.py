"""
03 - ERRORS AND ROUTING

Two things that separate a demo from an API someone can rely on:

    ERRORS   - saying clearly what went wrong, with the right status code
    ROUTING  - organising endpoints so the file does not reach 2000 lines

APIRouter is the piece most tutorials skip and every real project uses.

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
from typing import Dict, List, Optional

from fastapi import (APIRouter, Depends, FastAPI, HTTPException, Request,
                     Response, status)
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field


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
    print(f"  {label:<34}{response.status_code}  {body[:92]}")


# ==========================================================================
# LESSON
# ==========================================================================

heading("1. HTTPException - the normal way to fail")

app = FastAPI(title="Errors and Routing")
client = TestClient(app)

BOOKS: Dict[int, dict] = {
    1: {"id": 1, "title": "Dune", "owner": "ada"},
    2: {"id": 2, "title": "Neuromancer", "owner": "bob"},
}


@app.get("/books/{book_id}")
def get_book(book_id: int):
    book = BOOKS.get(book_id)
    if book is None:
        # raise, do not return. FastAPI turns this into a JSON response
        # and stops executing the function immediately.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No book with id {book_id}",
        )
    return book


show(client.get("/books/1"), "GET /books/1")
show(client.get("/books/99"), "GET /books/99")

print("""
  raise HTTPException(status_code=..., detail=...)

  `detail` can be a string or any JSON-serialisable object - a dict is
  useful when the client needs to act on the error programmatically.""")


@app.get("/books/{book_id}/detailed")
def get_book_detailed(book_id: int):
    if book_id not in BOOKS:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found",
                    "message": f"No book with id {book_id}",
                    "available_ids": sorted(BOOKS)},
        )
    return BOOKS[book_id]


show(client.get("/books/99/detailed"), "structured detail")


heading("2. Picking the right status code")

print("""
  400 Bad Request        the request is malformed in a way you detected
  401 Unauthorized       no credentials, or they are invalid
  403 Forbidden          credentials are fine, but you may not do this
  404 Not Found          no such resource
  405 Method Not Allowed wrong verb for this path (FastAPI does this)
  409 Conflict           it already exists / a version clash
  410 Gone               it existed once and will not come back
  422 Unprocessable      well-formed but semantically invalid
                         (FastAPI returns this automatically from Pydantic)
  429 Too Many Requests  rate limited
  500 Internal Error     YOUR bug. Never raise this deliberately -
                         it means "we failed", not "you did"

  The 401 vs 403 distinction is worth getting right:
      401 = "who are you?"      403 = "I know who you are, and no."
""")


@app.post("/books", status_code=status.HTTP_201_CREATED)
def create_book(title: str, owner: str = "anonymous"):
    if any(b["title"] == title for b in BOOKS.values()):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            detail=f"A book titled {title!r} already exists")
    new_id = max(BOOKS) + 1 if BOOKS else 1
    BOOKS[new_id] = {"id": new_id, "title": title, "owner": owner}
    return BOOKS[new_id]


show(client.post("/books?title=Solaris"), "create new")
show(client.post("/books?title=Solaris"), "create duplicate")


@app.delete("/books/{book_id}")
def delete_book(book_id: int, current_user: str = "ada"):
    book = BOOKS.get(book_id)
    if book is None:
        raise HTTPException(404, "No such book")
    if book["owner"] != current_user:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "You may only delete your own books")
    del BOOKS[book_id]
    return {"deleted": book_id}


show(client.delete("/books/1?current_user=ada"), "delete own book")
show(client.delete("/books/2?current_user=ada"), "delete someone else's")


heading("3. Headers on an error")


@app.get("/limited")
def rate_limited():
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Rate limit exceeded",
        headers={"Retry-After": "60", "X-RateLimit-Limit": "100"},
    )


response = client.get("/limited")
show(response, "GET /limited")
print(f"  Retry-After header: {response.headers.get('Retry-After')}")


heading("4. Custom exception handlers")

# Define your OWN exception types, raise them deep in your business
# logic, and translate them to HTTP in ONE place. Your service layer
# then has no idea HTTP exists - which makes it testable and reusable.


class AppError(Exception):
    """Base for everything this application raises."""


class BookNotFound(AppError):
    def __init__(self, book_id: int):
        self.book_id = book_id


class InsufficientPermissions(AppError):
    def __init__(self, action: str, user: str):
        self.action = action
        self.user = user


# A separate app for this section, and the reason matters:
#
#   An app's middleware stack - which is what dispatches to exception
#   handlers - is built when the FIRST request arrives. Registering a
#   handler AFTER that has no effect; the exception escapes as if no
#   handler existed. We already made requests to `app` above, so the
#   handlers below go on a fresh app.
#
#   In a real project this is a non-issue: you register every handler at
#   import time in main.py, long before any request. It only bites in a
#   script like this one - and it is a genuinely confusing afternoon if
#   you meet it without knowing why.

domain_app = FastAPI(title="Domain errors")


@domain_app.exception_handler(BookNotFound)
def handle_book_not_found(request: Request, exc: BookNotFound):
    return JSONResponse(
        status_code=404,
        content={"error": "book_not_found", "book_id": exc.book_id,
                 "path": request.url.path},
    )


@domain_app.exception_handler(InsufficientPermissions)
def handle_permissions(request: Request, exc: InsufficientPermissions):
    return JSONResponse(
        status_code=403,
        content={"error": "forbidden",
                 "message": f"{exc.user} may not {exc.action}"},
    )


def find_book_or_raise(book_id: int) -> dict:
    """Pure business logic. Knows nothing about HTTP."""
    book = BOOKS.get(book_id)
    if book is None:
        raise BookNotFound(book_id)
    return book


@domain_app.get("/v2/books/{book_id}")
def get_book_v2(book_id: int):
    return find_book_or_raise(book_id)          # no try/except needed here


@domain_app.post("/v2/books/{book_id}/publish")
def publish(book_id: int, user: str = "guest"):
    book = find_book_or_raise(book_id)
    if user != book["owner"]:
        raise InsufficientPermissions("publish this book", user)
    return {"published": book_id}


domain_client = TestClient(domain_app)
show(domain_client.get("/v2/books/2"), "found")
show(domain_client.get("/v2/books/99"), "BookNotFound -> 404")
show(domain_client.post("/v2/books/2/publish?user=bob"), "owner publishes")
show(domain_client.post("/v2/books/2/publish?user=eve"), "someone else -> 403")

print("""
  The payoff: find_book_or_raise() can be called from a CLI, a test or a
  background job. It raises a domain error, not an HTTP one. Only the
  handler knows about status codes.""")


heading("5. Overriding the built-in handlers")

# FastAPI's default 422 body is accurate but noisy. You can reshape it.

validation_app = FastAPI()


class Payload(BaseModel):
    name: str = Field(min_length=2)
    age: int = Field(ge=0, le=150)


@validation_app.exception_handler(RequestValidationError)
def tidy_validation_errors(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_failed",
            "problems": [
                {"field": ".".join(str(p) for p in err["loc"][1:]),
                 "message": err["msg"]}
                for err in exc.errors()
            ],
        },
    )


@validation_app.post("/people")
def create_person(payload: Payload):
    return payload


vclient = TestClient(validation_app)
print("  default FastAPI shape would be a long 'detail' list.")
show(vclient.post("/people", json={"name": "A", "age": 200}), "reshaped 422")
print(f"  {json.dumps(vclient.post('/people', json={'name': 'A', 'age': 200}).json(), indent=2)}")


heading("6. A catch-all for unexpected errors")

safe_app = FastAPI()


@safe_app.exception_handler(Exception)
def handle_unexpected(request: Request, exc: Exception):
    """Never leak a stack trace to a client. LOG the detail, return a
    generic message plus an id the user can quote to support."""
    # In real code: logger.exception("unhandled error", extra={...})
    return JSONResponse(
        status_code=500,
        content={"error": "internal_error",
                 "message": "Something went wrong on our side.",
                 "request_id": "req-abc123"},
    )


@safe_app.get("/boom")
def boom():
    return 1 / 0


safe_client = TestClient(safe_app, raise_server_exceptions=False)
show(safe_client.get("/boom"), "unhandled ZeroDivisionError")

print("""
  Note TestClient(app, raise_server_exceptions=False) - by default the
  test client re-raises server errors so your tests see the real
  traceback, which is usually what you want.""")


heading("7. APIRouter - splitting the app up")

# In a real project each of these lives in its own file:
#     app/routers/books.py, app/routers/users.py, app/main.py

books_router = APIRouter(
    prefix="/api/books",                    # prepended to every path here
    tags=["books"],                         # groups them in /docs
    responses={404: {"description": "Book not found"}},
)


@books_router.get("", summary="List all books")
def list_books(limit: int = 10):
    return list(BOOKS.values())[:limit]


@books_router.get("/{book_id}", summary="Fetch one book")
def router_get_book(book_id: int):
    if book_id not in BOOKS:
        raise HTTPException(404, "Not found")
    return BOOKS[book_id]


users_router = APIRouter(prefix="/api/users", tags=["users"])

USERS = {"ada": {"username": "ada", "books": [1]},
         "bob": {"username": "bob", "books": [2]}}


@users_router.get("")
def list_users():
    return list(USERS.values())


@users_router.get("/{username}")
def get_user(username: str):
    if username not in USERS:
        raise HTTPException(404, f"No user {username!r}")
    return USERS[username]


admin_router = APIRouter(prefix="/api/admin", tags=["admin"])


@admin_router.get("/stats")
def stats():
    return {"books": len(BOOKS), "users": len(USERS)}


# Wire them into the app. This is the only place that knows about all of
# them, which keeps the routers independent and importable on their own.
app.include_router(books_router)
app.include_router(users_router)
app.include_router(admin_router)

show(client.get("/api/books"), "GET /api/books")
show(client.get("/api/books/2"), "GET /api/books/2")
show(client.get("/api/users/ada"), "GET /api/users/ada")
show(client.get("/api/admin/stats"), "GET /api/admin/stats")

print("""
  APIRouter takes the same arguments as FastAPI and the same decorators.
  The usual project layout:

      app/
          main.py              creates FastAPI(), includes routers
          routers/
              books.py         router = APIRouter(prefix="/books")
              users.py
          models.py            Pydantic models
          dependencies.py      shared Depends (file 04)

  main.py stays about 20 lines no matter how large the API grows.""")


heading("8. Router-level dependencies and prefixes")


def verify_admin_token(x_admin_token: Optional[str] = None):
    """A dependency - file 04 covers these properly."""
    if x_admin_token != "admin-secret":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            "Missing or invalid admin token")
    return True


protected = APIRouter(
    prefix="/api/protected",
    tags=["protected"],
    dependencies=[Depends(verify_admin_token)],     # applies to EVERY route
)


@protected.get("/secrets")
def secrets():
    return {"secret": "42"}


@protected.delete("/everything")
def delete_everything():
    return {"deleted": "nothing really"}


app.include_router(protected)

show(client.get("/api/protected/secrets"), "no token")
show(client.get("/api/protected/secrets",
                headers={"X-Admin-Token": "admin-secret"}), "with token")
show(client.delete("/api/protected/everything",
                   headers={"X-Admin-Token": "admin-secret"}), "also protected")

print("""
  dependencies=[...] on the router applies to every route it contains.
  One line, and you cannot forget it on a new endpoint - which is the
  whole point for authentication.""")


heading("9. Versioning")

v1 = APIRouter(prefix="/v1", tags=["v1"])
v2 = APIRouter(prefix="/v2", tags=["v2"])


@v1.get("/profile")
def profile_v1():
    return {"name": "Ada Lovelace"}             # one combined field


@v2.get("/profile")
def profile_v2():
    return {"first_name": "Ada", "last_name": "Lovelace"}   # split


app.include_router(v1)
app.include_router(v2)

show(client.get("/v1/profile"), "v1 (old clients)")
show(client.get("/v2/profile"), "v2 (new shape)")

print("""
  A prefix per version lets you change a response shape without breaking
  existing clients. The alternative - a version header - is tidier in
  theory and harder to debug in practice.""")


heading("10. Documenting your endpoints")

documented = APIRouter(prefix="/api/documented", tags=["documented"])


class BookOut(BaseModel):
    id: int
    title: str


@documented.get(
    "/{book_id}",
    response_model=BookOut,
    summary="Retrieve a single book",
    description="Returns one book by its numeric id. "
                "Raises 404 when the id does not exist.",
    response_description="The requested book",
    responses={
        200: {"description": "The book was found"},
        404: {"description": "No book with that id",
              "content": {"application/json": {
                  "example": {"detail": "No book with id 99"}}}},
    },
)
def documented_get(book_id: int):
    """This docstring also appears in the documentation, below the
    description. Markdown works here.

    - bullet points render
    - so does `code`
    """
    if book_id not in BOOKS:
        raise HTTPException(404, f"No book with id {book_id}")
    return BOOKS[book_id]


@documented.get("/legacy/thing", deprecated=True)
def legacy():
    """Marked deprecated - it still works, but /docs shows a warning."""
    return {"use": "/api/books instead"}


app.include_router(documented)

schema = client.get("/openapi.json").json()
operation = schema["paths"]["/api/documented/{book_id}"]["get"]
print(f"  summary:    {operation['summary']}")
print(f"  tags:       {operation['tags']}")
print(f"  responses:  {sorted(operation['responses'])}")
print(f"  deprecated: {schema['paths']['/api/documented/legacy/thing']['get'].get('deprecated')}")
print(f"  total paths in this app: {len(schema['paths'])}")

tags = sorted({t for path in schema["paths"].values()
               for op in path.values() for t in op.get("tags", [])})
print(f"  tag groups: {tags}")


heading("11. Other response types")

extras = FastAPI()


@extras.get("/text", response_class=PlainTextResponse)
def plain_text():
    return "Just text, not JSON"


@extras.get("/custom")
def custom_response():
    return JSONResponse(
        content={"custom": True},
        status_code=200,
        headers={"X-Custom-Header": "value"},
    )


@extras.get("/empty", status_code=status.HTTP_204_NO_CONTENT)
def empty():
    return Response(status_code=status.HTTP_204_NO_CONTENT)


eclient = TestClient(extras)
r = eclient.get("/text")
print(f"  /text    {r.status_code} {r.headers['content-type']} {r.text!r}")
r = eclient.get("/custom")
print(f"  /custom  {r.status_code} X-Custom-Header={r.headers.get('X-Custom-Header')}")
print(f"  /empty   {eclient.get('/empty').status_code} (no body)")

print("""
  jsonable_encoder() converts objects FastAPI cannot serialise by
  default - datetimes, Decimals, Pydantic models - into plain JSON
  types. You need it when building a JSONResponse by hand:""")

from datetime import datetime
print(f"  {jsonable_encoder({'when': datetime(2026, 10, 3, 12, 0)})}")


heading("12. Error-handling checklist")

print("""
  [ ] raise HTTPException, never return an error dict with a 200
  [ ] use the most specific status code that fits
  [ ] 401 for "who are you", 403 for "not allowed"
  [ ] 409 for conflicts, not 400
  [ ] never leak a stack trace - catch-all handler returning a generic 500
  [ ] log the real error server-side, with enough context to find it
  [ ] domain exceptions in your logic, translated by a handler at the edge
  [ ] include a machine-readable code, not just prose
  [ ] document the failure cases in responses={...}
  [ ] stay consistent - one error shape across the whole API""")


# ==========================================================================
# EXERCISES
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """Build an app with GET /items/{item_id} over a dict of two items.
    Raise HTTPException(404) with a helpful detail when the id is absent.
    Test a hit and a miss."""
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient

    app = FastAPI()
    client = TestClient(app)

    ITEMS = {1: {"id": 1, "name": "hammer"}, 2: {"id": 2, "name": "nails"}}

    @app.get("/items/{item_id}")
    def read_item(item_id: int):
        if item_id not in ITEMS:
            raise HTTPException(status_code=404,
                                detail=f"no item with id {item_id}")
        return ITEMS[item_id]

    hit = client.get("/items/1")
    miss = client.get("/items/99")

    print(f"  hit                  {hit.status_code}  {hit.json()}")
    print(f"  miss                 {miss.status_code}  {miss.json()}")


def exercise_2():
    """Add POST /items that raises 409 Conflict when an item with the same
    name already exists, and 201 otherwise. Test both."""
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from pydantic import BaseModel

    app = FastAPI()
    client = TestClient(app)

    ITEMS = [{"name": "hammer"}]

    class Item(BaseModel):
        name: str

    @app.post("/items", status_code=201)
    def create_item(item: Item):
        for existing in ITEMS:
            if existing["name"] == item.name:
                raise HTTPException(status_code=409,
                                    detail=f"item '{item.name}' already exists")
        ITEMS.append(item.model_dump())
        return item

    fresh = client.post("/items", json={"name": "screwdriver"})
    dupe = client.post("/items", json={"name": "hammer"})

    print(f"  new name             {fresh.status_code}  {fresh.json()}")
    print(f"  duplicate name       {dupe.status_code}  {dupe.json()}")


def exercise_3():
    """Add DELETE /items/{item_id} that returns 403 when a `user` query
    parameter does not match the item's owner, 404 when missing, and 200
    on success. Test all three."""
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient

    app = FastAPI()
    client = TestClient(app)

    ITEMS = {1: {"id": 1, "name": "hammer", "owner": "ada"}}

    @app.delete("/items/{item_id}")
    def delete_item(item_id: int, user: str):
        if item_id not in ITEMS:
            raise HTTPException(status_code=404, detail="item not found")
        if ITEMS[item_id]["owner"] != user:
            raise HTTPException(status_code=403, detail="not your item")
        return {"deleted": ITEMS.pop(item_id)["id"]}

    missing = client.delete("/items/99?user=ada")
    wrong_user = client.delete("/items/1?user=bob")
    ok = client.delete("/items/1?user=ada")

    print(f"  missing item         {missing.status_code}  {missing.json()}")
    print(f"  wrong user           {wrong_user.status_code}  {wrong_user.json()}")
    print(f"  owner                {ok.status_code}  {ok.json()}")
    print("  404 = it is not here. 403 = it is here and it is not yours.")


def exercise_4():
    """Raise an HTTPException whose detail is a DICT containing an error
    code, a message and a list of valid ids. Print the parsed JSON."""
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient

    app = FastAPI()
    client = TestClient(app)

    VALID_IDS = [1, 2, 3]

    @app.get("/items/{item_id}")
    def read_item(item_id: int):
        if item_id not in VALID_IDS:
            raise HTTPException(status_code=404, detail={
                "code": "ITEM_NOT_FOUND",
                "message": f"no item with id {item_id}",
                "valid_ids": VALID_IDS,
            })
        return {"id": item_id}

    r = client.get("/items/99")

    print(f"  status code          {r.status_code}")
    print(f"  body                 {r.json()}")
    print(f"  detail['code']       {r.json()['detail']['code']}")
    print(f"  detail['valid_ids']  {r.json()['detail']['valid_ids']}")


def exercise_5():
    """Raise a 429 with a Retry-After header of 30, and print both the
    status code and that header from the response."""
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient

    app = FastAPI()
    client = TestClient(app)

    @app.get("/search")
    def search():
        raise HTTPException(
            status_code=429,
            detail="too many requests, try again shortly",
            headers={"Retry-After": "30"},
        )

    r = client.get("/search")

    print(f"  status code          {r.status_code}")
    print(f"  body                 {r.json()}")
    print(f"  Retry-After          {r.headers['retry-after']}")
    print("  header names are case insensitive when you read them back")


def exercise_6():
    """Define a custom exception OutOfStock(item, requested, available)
    and register an @app.exception_handler for it returning 409 with
    those three values in the body. Trigger it from an endpoint."""
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    from fastapi.testclient import TestClient

    app = FastAPI()
    client = TestClient(app)

    class OutOfStock(Exception):
        def __init__(self, item, requested, available):
            self.item = item
            self.requested = requested
            self.available = available

    @app.exception_handler(OutOfStock)
    def out_of_stock_handler(request: Request, exc: OutOfStock):
        return JSONResponse(status_code=409, content={
            "error": "out_of_stock",
            "item": exc.item,
            "requested": exc.requested,
            "available": exc.available,
        })

    STOCK = {"hammer": 3}

    @app.post("/orders/{item}")
    def order(item: str, quantity: int):
        available = STOCK.get(item, 0)
        if quantity > available:
            raise OutOfStock(item, quantity, available)
        return {"item": item, "quantity": quantity}

    ok = client.post("/orders/hammer?quantity=2")
    too_many = client.post("/orders/hammer?quantity=10")

    print(f"  in stock             {ok.status_code}  {ok.json()}")
    print(f"  out of stock         {too_many.status_code}  {too_many.json()}")
    print("  the endpoint says WHAT went wrong, the handler says how to")
    print("  report it - so every endpoint reports it the same way")


def exercise_7():
    """Override RequestValidationError to return a simplified body of the
    form {"errors": ["field: message", ...]}. Trigger it with an invalid
    Pydantic body and print the result."""
    from fastapi import FastAPI, Request
    from fastapi.exceptions import RequestValidationError
    from fastapi.responses import JSONResponse
    from fastapi.testclient import TestClient
    from pydantic import BaseModel, Field

    app = FastAPI()
    client = TestClient(app)

    class Item(BaseModel):
        name: str = Field(min_length=1)
        quantity: int = Field(ge=1, le=100)

    @app.exception_handler(RequestValidationError)
    def tidy_errors(request: Request, exc: RequestValidationError):
        messages = []
        for error in exc.errors():
            field = ".".join(str(p) for p in error["loc"] if p != "body")
            messages.append(f"{field}: {error['msg']}")
        return JSONResponse(status_code=422, content={"errors": messages})

    @app.post("/items")
    def create_item(item: Item):
        return item

    r = client.post("/items", json={"name": "", "quantity": 500})

    print(f"  status code          {r.status_code}")
    print(f"  error count          {len(r.json()['errors'])}")
    for message in r.json()["errors"]:
        print(f"    {message}")


def exercise_8():
    """Add a catch-all @app.exception_handler(Exception) returning a
    generic 500 without the traceback. Trigger it with a deliberate
    ZeroDivisionError. (Use TestClient(app, raise_server_exceptions=False).)"""
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    from fastapi.testclient import TestClient

    app = FastAPI()
    client = TestClient(app, raise_server_exceptions=False)

    @app.exception_handler(Exception)
    def unexpected_error(request: Request, exc: Exception):
        return JSONResponse(status_code=500, content={
            "error": "internal_error",
            "message": "something went wrong on our side",
        })

    @app.get("/boom")
    def boom():
        return 1 / 0

    r = client.get("/boom")

    print(f"  status code          {r.status_code}")
    print(f"  body                 {r.json()}")
    print("  no traceback, no file paths, no variable names reach the client")
    print("  raise_server_exceptions=False makes TestClient behave like a")
    print("  real server instead of re-raising the error at you")


def exercise_9():
    """Create two APIRouters - one with prefix /api/products and tag
    "products", one with /api/orders and tag "orders" - each with two
    endpoints. Include both in an app and call all four."""
    from fastapi import APIRouter, FastAPI
    from fastapi.testclient import TestClient

    app = FastAPI()
    client = TestClient(app)

    products = APIRouter(prefix="/api/products", tags=["products"])
    orders = APIRouter(prefix="/api/orders", tags=["orders"])

    @products.get("/")
    def list_products():
        return ["hammer", "nails"]

    @products.get("/{name}")
    def one_product(name: str):
        return {"product": name}

    @orders.get("/")
    def list_orders():
        return [101, 102]

    @orders.get("/{order_id}")
    def one_order(order_id: int):
        return {"order_id": order_id, "status": "shipped"}

    app.include_router(products)
    app.include_router(orders)

    for path in ["/api/products/", "/api/products/hammer",
                 "/api/orders/", "/api/orders/101"]:
        print(f"  {path:<24} {client.get(path).json()}")

    print("  the prefix is written once, not on every route")


def exercise_10():
    """Create a router with a router-level dependency that requires the
    header X-Key to equal "letmein", returning 401 otherwise. Prove that
    BOTH its endpoints are protected by that one line."""
    from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException
    from fastapi.testclient import TestClient

    app = FastAPI()
    client = TestClient(app)

    def require_key(x_key: str = Header(default="")):
        if x_key != "letmein":
            raise HTTPException(status_code=401, detail="bad or missing X-Key")

    admin = APIRouter(prefix="/admin", tags=["admin"],
                      dependencies=[Depends(require_key)])

    @admin.get("/stats")
    def stats():
        return {"orders_today": 14}

    @admin.get("/users")
    def users():
        return ["ada", "bob"]

    app.include_router(admin)

    key = {"X-Key": "letmein"}

    for path in ["/admin/stats", "/admin/users"]:
        no_key = client.get(path)
        with_key = client.get(path, headers=key)
        print(f"  {path:<16} no key: {no_key.status_code}   "
              f"with key: {with_key.status_code}  {with_key.json()}")

    print("  one dependencies=[...] line protects every route in the router,")
    print("  including ones added later. A check you must remember to add is")
    print("  a check you will eventually forget to add.")


def exercise_11():
    """Build /v1/user and /v2/user routers returning different shapes for
    the same data, include both, and show the two responses side by
    side."""
    from fastapi import APIRouter, FastAPI
    from fastapi.testclient import TestClient

    app = FastAPI()
    client = TestClient(app)

    v1 = APIRouter(prefix="/v1", tags=["v1"])
    v2 = APIRouter(prefix="/v2", tags=["v2"])

    USER = {"first": "Ada", "last": "Lovelace", "city": "London",
            "country": "UK"}

    @v1.get("/user")
    def user_v1():
        return {"name": USER["first"] + " " + USER["last"],
                "location": USER["city"]}

    @v2.get("/user")
    def user_v2():
        return {"name": {"first": USER["first"], "last": USER["last"]},
                "location": {"city": USER["city"], "country": USER["country"]}}

    app.include_router(v1)
    app.include_router(v2)

    print(f"  v1                   {client.get('/v1/user').json()}")
    print(f"  v2                   {client.get('/v2/user').json()}")
    print("  same data, two shapes. Old clients keep working while new")
    print("  ones get the better structure - nobody has to upgrade on a")
    print("  day you choose.")


def exercise_12():
    """Document an endpoint with summary, description, response_model and
    a responses={404: {...}} entry. Fetch /openapi.json and print the
    summary, the tags and the documented response codes."""
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from pydantic import BaseModel

    app = FastAPI()
    client = TestClient(app)

    class Product(BaseModel):
        id: int
        name: str
        price: float

    @app.get(
        "/products/{product_id}",
        response_model=Product,
        summary="Fetch one product",
        description="Looks a product up by its numeric id.",
        tags=["products"],
        responses={404: {"description": "No product with that id"}},
    )
    def read_product(product_id: int):
        if product_id != 1:
            raise HTTPException(status_code=404, detail="no such product")
        return {"id": 1, "name": "hammer", "price": 9.99}

    spec = client.get("/openapi.json").json()
    route = spec["paths"]["/products/{product_id}"]["get"]

    print(f"  summary              {route['summary']}")
    print(f"  description          {route['description']}")
    print(f"  tags                 {route['tags']}")
    print(f"  documented codes     {sorted(route['responses'].keys())}")
    print("  200 came from response_model, 404 from responses=, and 422")
    print("  FastAPI added itself because product_id must be an int")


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
SOLUTIONS - 03_errors_routing.py
--------------------------------------------------------------------------

def exercise_1():
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient

    app = FastAPI()
    ITEMS = {1: {"id": 1, "name": "widget"}, 2: {"id": 2, "name": "gadget"}}

    @app.get("/items/{item_id}")
    def get_item(item_id: int):
        if item_id not in ITEMS:
            raise HTTPException(404, f"No item with id {item_id}")
        return ITEMS[item_id]

    client = TestClient(app)
    print(client.get("/items/1").json())
    r = client.get("/items/99")
    print(r.status_code, r.json())


def exercise_2():
    from fastapi import FastAPI, HTTPException, status
    from fastapi.testclient import TestClient

    app = FastAPI()
    ITEMS = {1: {"id": 1, "name": "widget"}}

    @app.post("/items", status_code=status.HTTP_201_CREATED)
    def create(name: str):
        if any(i["name"] == name for i in ITEMS.values()):
            raise HTTPException(status.HTTP_409_CONFLICT,
                                f"{name!r} already exists")
        new_id = max(ITEMS) + 1
        ITEMS[new_id] = {"id": new_id, "name": name}
        return ITEMS[new_id]

    client = TestClient(app)
    print(client.post("/items?name=gizmo").status_code)    # 201
    print(client.post("/items?name=widget").status_code)   # 409


def exercise_3():
    from fastapi import FastAPI, HTTPException, status
    from fastapi.testclient import TestClient

    app = FastAPI()
    ITEMS = {1: {"id": 1, "name": "widget", "owner": "ada"}}

    @app.delete("/items/{item_id}")
    def delete(item_id: int, user: str = "guest"):
        item = ITEMS.get(item_id)
        if item is None:
            raise HTTPException(404, "No such item")
        if item["owner"] != user:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not your item")
        del ITEMS[item_id]
        return {"deleted": item_id}

    client = TestClient(app)
    print(client.delete("/items/99?user=ada").status_code)   # 404
    print(client.delete("/items/1?user=bob").status_code)    # 403
    print(client.delete("/items/1?user=ada").status_code)    # 200


def exercise_4():
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient

    app = FastAPI()
    VALID = [1, 2, 3]

    @app.get("/things/{thing_id}")
    def get_thing(thing_id: int):
        if thing_id not in VALID:
            raise HTTPException(404, detail={
                "code": "thing_not_found",
                "message": f"No thing with id {thing_id}",
                "valid_ids": VALID,
            })
        return {"id": thing_id}

    print(TestClient(app).get("/things/9").json())


def exercise_5():
    from fastapi import FastAPI, HTTPException, status
    from fastapi.testclient import TestClient

    app = FastAPI()

    @app.get("/limited")
    def limited():
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            detail="slow down",
                            headers={"Retry-After": "30"})

    r = TestClient(app).get("/limited")
    print(r.status_code, r.headers["Retry-After"])      # 429 30


def exercise_6():
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    from fastapi.testclient import TestClient

    app = FastAPI()

    class OutOfStock(Exception):
        def __init__(self, item, requested, available):
            self.item, self.requested, self.available = item, requested, available

    @app.exception_handler(OutOfStock)
    def handle_out_of_stock(request: Request, exc: OutOfStock):
        return JSONResponse(status_code=409, content={
            "error": "out_of_stock",
            "item": exc.item,
            "requested": exc.requested,
            "available": exc.available,
        })

    @app.post("/buy")
    def buy(item: str, quantity: int):
        stock = {"widget": 3}
        available = stock.get(item, 0)
        if quantity > available:
            raise OutOfStock(item, quantity, available)
        return {"bought": quantity}

    client = TestClient(app)
    print(client.post("/buy?item=widget&quantity=2").json())
    r = client.post("/buy?item=widget&quantity=10")
    print(r.status_code, r.json())


def exercise_7():
    from fastapi import FastAPI, Request
    from fastapi.exceptions import RequestValidationError
    from fastapi.responses import JSONResponse
    from fastapi.testclient import TestClient
    from pydantic import BaseModel, Field

    app = FastAPI()

    class Payload(BaseModel):
        name: str = Field(min_length=2)
        age: int = Field(ge=0)

    @app.exception_handler(RequestValidationError)
    def simplify(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={
            "errors": [f"{'.'.join(str(p) for p in e['loc'][1:])}: {e['msg']}"
                       for e in exc.errors()]
        })

    @app.post("/people")
    def create(payload: Payload):
        return payload

    print(TestClient(app).post("/people", json={"name": "A", "age": -1}).json())


def exercise_8():
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    from fastapi.testclient import TestClient

    app = FastAPI()

    @app.exception_handler(Exception)
    def catch_all(request: Request, exc: Exception):
        # Real code: logger.exception(...) here. Never return str(exc).
        return JSONResponse(status_code=500,
                            content={"error": "internal_error"})

    @app.get("/boom")
    def boom():
        return 1 / 0

    client = TestClient(app, raise_server_exceptions=False)
    r = client.get("/boom")
    print(r.status_code, r.json())      # 500 {'error': 'internal_error'}


def exercise_9():
    from fastapi import APIRouter, FastAPI
    from fastapi.testclient import TestClient

    products = APIRouter(prefix="/api/products", tags=["products"])
    orders = APIRouter(prefix="/api/orders", tags=["orders"])

    @products.get("")
    def list_products(): return ["widget", "gadget"]

    @products.get("/{name}")
    def get_product(name: str): return {"name": name}

    @orders.get("")
    def list_orders(): return [{"id": 1}]

    @orders.get("/{order_id}")
    def get_order(order_id: int): return {"id": order_id}

    app = FastAPI()
    app.include_router(products)
    app.include_router(orders)

    client = TestClient(app)
    for path in ["/api/products", "/api/products/widget",
                 "/api/orders", "/api/orders/1"]:
        print(path, client.get(path).json())


def exercise_10():
    from typing import Optional
    from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
    from fastapi.testclient import TestClient

    def require_key(x_key: Optional[str] = None):
        if x_key != "letmein":
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad key")
        return True

    router = APIRouter(prefix="/secure", tags=["secure"],
                       dependencies=[Depends(require_key)])

    @router.get("/one")
    def one(): return {"endpoint": "one"}

    @router.get("/two")
    def two(): return {"endpoint": "two"}

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)

    print(client.get("/secure/one").status_code)                      # 401
    print(client.get("/secure/two").status_code)                      # 401
    headers = {"X-Key": "letmein"}
    print(client.get("/secure/one", headers=headers).json())
    print(client.get("/secure/two", headers=headers).json())
    # One `dependencies=` line protected both - and will protect the next
    # endpoint somebody adds, without them remembering to.


def exercise_11():
    from fastapi import APIRouter, FastAPI
    from fastapi.testclient import TestClient

    v1 = APIRouter(prefix="/v1", tags=["v1"])
    v2 = APIRouter(prefix="/v2", tags=["v2"])

    @v1.get("/user")
    def user_v1():
        return {"name": "Ada Lovelace", "age": 36}

    @v2.get("/user")
    def user_v2():
        return {"first_name": "Ada", "last_name": "Lovelace",
                "birth_year": 1990}

    app = FastAPI()
    app.include_router(v1)
    app.include_router(v2)

    client = TestClient(app)
    print("v1:", client.get("/v1/user").json())
    print("v2:", client.get("/v2/user").json())


def exercise_12():
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from pydantic import BaseModel

    app = FastAPI()

    class Thing(BaseModel):
        id: int
        name: str

    @app.get("/things/{thing_id}",
             response_model=Thing,
             summary="Fetch a thing",
             description="Returns one thing by id, or 404.",
             tags=["things"],
             responses={404: {"description": "No such thing"}})
    def get_thing(thing_id: int):
        if thing_id != 1:
            raise HTTPException(404, "nope")
        return {"id": 1, "name": "widget"}

    client = TestClient(app)
    operation = client.get("/openapi.json").json()["paths"]["/things/{thing_id}"]["get"]
    print("summary: ", operation["summary"])
    print("tags:    ", operation["tags"])
    print("responses:", sorted(operation["responses"]))     # ['200', '404', '422']
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
