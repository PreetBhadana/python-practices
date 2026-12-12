"""
04 - DEPENDENCY INJECTION

The feature that makes FastAPI scale to a real application.

A dependency is just a function. You declare that your endpoint needs its
result, and FastAPI calls it for you - resolving its own dependencies
first, validating its parameters, caching it within the request, and
cleaning up afterwards.

It is how you share database sessions, authentication, pagination and
configuration without passing them through every function by hand - and
how you swap any of them out in tests with one line.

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

from fastapi import (APIRouter, Depends, FastAPI, Header, HTTPException,
                     Query, Request, status)
from fastapi.testclient import TestClient
from pydantic import BaseModel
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
    print(f"  {label:<34}{response.status_code}  {body[:92]}")


app = FastAPI(title="Dependencies")
client = TestClient(app)


# ==========================================================================
# LESSON
# ==========================================================================

heading("1. The problem dependencies solve")

# Without dependencies, shared parameters get copy-pasted:


@app.get("/duplicated/books")
def books_duplicated(skip: int = 0, limit: int = 10, sort: str = "name"):
    return {"skip": skip, "limit": limit, "sort": sort}


@app.get("/duplicated/users")
def users_duplicated(skip: int = 0, limit: int = 10, sort: str = "name"):
    return {"skip": skip, "limit": limit, "sort": sort}


# With a dependency, declared once:


def pagination(skip: int = 0,
               limit: Annotated[int, Query(ge=1, le=100)] = 10,
               sort: str = "name") -> dict:
    """An ordinary function. Its parameters become QUERY PARAMETERS of
    every endpoint that depends on it - validation and documentation
    included."""
    return {"skip": skip, "limit": limit, "sort": sort}


@app.get("/books")
def list_books(page: Annotated[dict, Depends(pagination)]):
    return {"endpoint": "books", **page}


@app.get("/users")
def list_users(page: Annotated[dict, Depends(pagination)]):
    return {"endpoint": "users", **page}


show(client.get("/books?limit=5"), "GET /books?limit=5")
show(client.get("/users?skip=20&sort=date"), "GET /users?skip=20")
show(client.get("/books?limit=500"), "limit=500 (validated)")

print("""
  One definition, used everywhere. Change pagination's rules once and
  every endpoint using it changes - including its documentation.

  Older style (still everywhere, still fine):
      def list_books(page: dict = Depends(pagination)):
  Annotated style (preferred now):
      def list_books(page: Annotated[dict, Depends(pagination)]):""")


heading("2. Dependencies that depend on dependencies")


def get_api_key(x_api_key: Annotated[Optional[str], Header()] = None) -> str:
    """Level 1 - reads a header."""
    if x_api_key is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "X-API-Key required")
    return x_api_key


FAKE_KEYS = {"key-ada": "ada", "key-bob": "bob", "key-admin": "admin"}


def get_current_user(api_key: Annotated[str, Depends(get_api_key)]) -> dict:
    """Level 2 - depends on level 1. FastAPI resolves the chain."""
    username = FAKE_KEYS.get(api_key)
    if username is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
    return {"username": username, "is_admin": username == "admin"}


def require_admin(user: Annotated[dict, Depends(get_current_user)]) -> dict:
    """Level 3 - depends on level 2."""
    if not user["is_admin"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin only")
    return user


@app.get("/me")
def read_me(user: Annotated[dict, Depends(get_current_user)]):
    return user


@app.delete("/admin/everything")
def danger(admin: Annotated[dict, Depends(require_admin)]):
    return {"deleted_by": admin["username"]}


show(client.get("/me"), "no key")
show(client.get("/me", headers={"X-API-Key": "nope"}), "bad key")
show(client.get("/me", headers={"X-API-Key": "key-ada"}), "valid key")
show(client.delete("/admin/everything",
                   headers={"X-API-Key": "key-ada"}), "non-admin")
show(client.delete("/admin/everything",
                   headers={"X-API-Key": "key-admin"}), "admin")

print("""
  Your endpoint asks for `require_admin` and FastAPI works backwards:
  header -> api key -> user -> admin check. Each layer is a small
  function you can test on its own.""")


heading("3. Caching within a request")

call_log: List[str] = []


def expensive_lookup() -> str:
    """Imagine a database query or a config read."""
    call_log.append("called")
    return "the-value"


def uses_it_a(value: Annotated[str, Depends(expensive_lookup)]):
    return value


def uses_it_b(value: Annotated[str, Depends(expensive_lookup)]):
    return value


@app.get("/cached")
def cached(a: Annotated[str, Depends(uses_it_a)],
           b: Annotated[str, Depends(uses_it_b)],
           c: Annotated[str, Depends(expensive_lookup)]):
    return {"calls_this_request": len(call_log)}


call_log.clear()
show(client.get("/cached"), "three paths to one dependency")
print(f"  expensive_lookup actually ran {len(call_log)} time(s)")

# Opt out when you genuinely want it re-run:
call_log.clear()


@app.get("/uncached")
def uncached(a: Annotated[str, Depends(expensive_lookup, use_cache=False)],
             b: Annotated[str, Depends(expensive_lookup, use_cache=False)]):
    return {"calls_this_request": len(call_log)}


show(client.get("/uncached"), "use_cache=False")
print(f"  with use_cache=False it ran {len(call_log)} times")

print("""
  Within ONE request, the same dependency is called once and its result
  reused. Across requests nothing is cached - every request starts
  fresh. That is exactly what you want for a database session.""")


heading("4. Dependencies with yield - setup and teardown")

# This is the pattern for anything that must be closed: database
# sessions, file handles, locks, network connections.

events: List[str] = []


class FakeSession:
    def __init__(self, session_id: int):
        self.id = session_id
        self.closed = False
        self.queries: List[str] = []

    def query(self, sql: str):
        if self.closed:
            raise RuntimeError("session is closed")
        self.queries.append(sql)
        return [{"row": 1}]

    def close(self):
        self.closed = True


_session_counter = {"n": 0}


def get_session():
    """Everything before `yield` is setup; everything after is teardown.
    The teardown runs even if the endpoint raises - exactly like the
    context managers in python_practice file 26."""
    _session_counter["n"] += 1
    session = FakeSession(_session_counter["n"])
    events.append(f"open-{session.id}")
    try:
        yield session
    finally:
        session.close()
        events.append(f"close-{session.id}")


@app.get("/query")
def run_query(session: Annotated[FakeSession, Depends(get_session)]):
    session.query("SELECT 1")
    return {"session_id": session.id, "queries": session.queries}


@app.get("/query-that-fails")
def failing_query(session: Annotated[FakeSession, Depends(get_session)]):
    session.query("SELECT 1")
    raise HTTPException(500, "something went wrong")


events.clear()
show(client.get("/query"), "successful request")
print(f"  events: {events}")

events.clear()
show(client.get("/query-that-fails"), "failing request")
print(f"  events: {events}   <- closed anyway")

print("""
  try/finally around the yield is what guarantees the close. This is the
  single most important dependency pattern you will use - file 05 builds
  the real database version on exactly this shape.""")


heading("5. Class-based dependencies")

# When a dependency needs configuration, make it a class with __call__
# (python_practice file 36) or use its __init__ as the dependency.


class Paginator:
    """__init__ parameters become query parameters."""

    def __init__(self, skip: int = 0,
                 limit: Annotated[int, Query(ge=1, le=50)] = 10):
        self.skip = skip
        self.limit = limit

    def slice(self, items: list) -> list:
        return items[self.skip:self.skip + self.limit]


@app.get("/paged")
def paged(paginator: Annotated[Paginator, Depends(Paginator)]):
    data = list(range(100))
    return {"skip": paginator.skip, "limit": paginator.limit,
            "items": paginator.slice(data)}


show(client.get("/paged?skip=10&limit=5"), "class dependency")


class RoleChecker:
    """CONFIGURED at import time, CALLED per request. The way to build a
    reusable permission check."""

    def __init__(self, allowed_roles: List[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, user: Annotated[dict, Depends(get_current_user)]):
        role = "admin" if user["is_admin"] else "user"
        if role not in self.allowed_roles:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"requires one of: {', '.join(self.allowed_roles)}")
        return user


allow_admin = RoleChecker(["admin"])
allow_anyone = RoleChecker(["admin", "user"])


@app.get("/reports")
def reports(user: Annotated[dict, Depends(allow_anyone)]):
    return {"report": "for " + user["username"]}


@app.get("/audit")
def audit(user: Annotated[dict, Depends(allow_admin)]):
    return {"audit": "for " + user["username"]}


show(client.get("/reports", headers={"X-API-Key": "key-ada"}), "user -> reports")
show(client.get("/audit", headers={"X-API-Key": "key-ada"}), "user -> audit")
show(client.get("/audit", headers={"X-API-Key": "key-admin"}), "admin -> audit")


heading("6. Dependencies that return nothing")

# Sometimes you only want the SIDE EFFECT - a check that raises, or
# logging. Use the `dependencies=` argument instead of a parameter.

audit_log: List[str] = []


def verify_content_type(request: Request):
    """Raises or returns nothing. We never need its value."""
    if request.method in ("POST", "PUT"):
        content_type = request.headers.get("content-type", "")
        if not content_type.startswith("application/json"):
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                f"expected application/json, got {content_type!r}")


def record_access(request: Request):
    audit_log.append(f"{request.method} {request.url.path}")


@app.post("/strict", dependencies=[Depends(verify_content_type),
                                   Depends(record_access)])
def strict_endpoint(payload: dict):
    return {"received": payload}


audit_log.clear()
show(client.post("/strict", json={"a": 1}), "correct content type")
show(client.post("/strict", content="raw",
                 headers={"Content-Type": "text/plain"}), "wrong content type")
print(f"  audit log: {audit_log}")


heading("7. Dependencies at every level")

# You can attach them to a single endpoint, a router, or the whole app.
# They run OUTERMOST FIRST: app -> router -> endpoint.

order: List[str] = []


def app_level():
    order.append("app")


def router_level():
    order.append("router")


def endpoint_level():
    order.append("endpoint")


layered = FastAPI(dependencies=[Depends(app_level)])
layered_router = APIRouter(prefix="/items",
                           dependencies=[Depends(router_level)])


@layered_router.get("/{item_id}", dependencies=[Depends(endpoint_level)])
def get_item(item_id: int):
    return {"item_id": item_id, "dependency_order": list(order)}


layered.include_router(layered_router)
layered_client = TestClient(layered)

order.clear()
show(layered_client.get("/items/1"), "three levels")

print("""
  app        -> authentication, request ids, global rate limits
  router     -> "everything under /admin requires an admin"
  endpoint   -> a check specific to this one operation

  A dependency declared on the app runs for every route YOU declare -
  but not for /docs, /redoc or /openapi.json. FastAPI adds those as
  plain Starlette routes, so router dependencies never reach them.
  practice_questions.py question 14 proves it. To protect the docs,
  pass docs_url=None and serve your own guarded route.""")


heading("8. Dependency overrides - why testing gets easy")

# This is the feature that justifies the whole mechanism.

real_app = FastAPI()


def get_settings() -> dict:
    """In reality this would read environment variables or a file."""
    return {"env": "production", "feature_x": False,
            "database_url": "postgresql://prod-server/db"}


def get_db():
    """In reality this would open a real connection."""
    session = FakeSession(999)
    try:
        yield session
    finally:
        session.close()


@real_app.get("/config")
def read_config(settings: Annotated[dict, Depends(get_settings)],
                db: Annotated[FakeSession, Depends(get_db)]):
    return {"env": settings["env"], "feature_x": settings["feature_x"],
            "db_session": db.id}


real_client = TestClient(real_app)
show(real_client.get("/config"), "the real dependencies")


# Now replace them, with no change to the application code:
def fake_settings() -> dict:
    return {"env": "test", "feature_x": True,
            "database_url": "sqlite:///:memory:"}


def fake_db():
    session = FakeSession(1)
    try:
        yield session
    finally:
        session.close()


real_app.dependency_overrides[get_settings] = fake_settings
real_app.dependency_overrides[get_db] = fake_db

show(real_client.get("/config"), "with overrides")

real_app.dependency_overrides.clear()
show(real_client.get("/config"), "after clearing")

print("""
      app.dependency_overrides[get_db] = fake_db

  Your endpoints never learn they are being tested. No monkeypatching,
  no import tricks, no global flags. In a pytest fixture:

      @pytest.fixture
      def client():
          app.dependency_overrides[get_db] = fake_db
          yield TestClient(app)
          app.dependency_overrides.clear()

  Always clear afterwards - the dict is global to the app object.""")


heading("9. A realistic composition")

# A settings object (would be pydantic-settings in a real project),
# a database session, the current user, and pagination - composed.


class Settings(BaseModel):
    app_name: str = "Practice API"
    max_page_size: int = 50
    require_auth: bool = True


_settings = Settings()


def settings_dependency() -> Settings:
    """Returning a module-level object means it is built once, not per
    request. Use functools.lru_cache for a more explicit version."""
    return _settings


class ListParams(BaseModel):
    skip: int
    limit: int
    search: Optional[str]


def list_params(
    settings: Annotated[Settings, Depends(settings_dependency)],
    skip: int = 0,
    limit: int = 10,
    search: Optional[str] = None,
) -> ListParams:
    """A dependency that validates against CONFIGURATION - something a
    plain Query() constraint cannot do."""
    if limit > settings.max_page_size:
        raise HTTPException(
            422, f"limit may not exceed {settings.max_page_size}")
    return ListParams(skip=skip, limit=limit, search=search)


ARTICLES = [{"id": n, "title": f"Article {n}",
             "author": "ada" if n % 2 else "bob"} for n in range(1, 31)]


@app.get("/articles")
def list_articles(
    params: Annotated[ListParams, Depends(list_params)],
    session: Annotated[FakeSession, Depends(get_session)],
    user: Annotated[dict, Depends(get_current_user)],
):
    session.query("SELECT * FROM articles")
    results = ARTICLES
    if params.search:
        results = [a for a in results
                   if params.search.lower() in a["title"].lower()]
    page = results[params.skip:params.skip + params.limit]
    return {"user": user["username"], "total": len(results),
            "returned": len(page), "items": page[:3]}


headers = {"X-API-Key": "key-ada"}
show(client.get("/articles?limit=5", headers=headers), "paged list")
show(client.get("/articles?search=Article 1&limit=3", headers=headers), "search")
show(client.get("/articles?limit=999", headers=headers), "over max_page_size")
show(client.get("/articles"), "unauthenticated")

print("""
  That endpoint's signature is a precise statement of what it needs:
  pagination, a session and a user. Nothing is hidden in globals, and
  every piece can be replaced in a test.""")


heading("10. Guidelines")

print("""
  DO
    [ ] one dependency, one job
    [ ] use `yield` + try/finally for anything that must be closed
    [ ] compose small dependencies rather than writing one large one
    [ ] use dependencies=[...] when you only want the side effect
    [ ] put shared ones in a dependencies.py module
    [ ] use dependency_overrides in tests instead of monkeypatching

  DO NOT
    [ ] do heavy work in a dependency that runs on every request
    [ ] hide surprising side effects in one (they are hard to trace)
    [ ] create circular dependencies - FastAPI will not detect them
    [ ] assume an app-level dependency protects /docs - it does not

  The mental model: your endpoint's parameters are a CONTRACT saying
  what it needs. FastAPI's job is to satisfy that contract.""")


# ==========================================================================
# EXERCISES
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """Write a dependency `common_params(skip=0, limit=10)` returning a
    dict, and use it in two different endpoints. Call both with different
    query parameters."""
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    client = TestClient(app)

    def common_params(skip: int = 0, limit: int = 10):
        return {"skip": skip, "limit": limit}

    @app.get("/orders")
    def list_orders(params: Annotated[dict, Depends(common_params)]):
        return {"endpoint": "orders", **params}

    @app.get("/invoices")
    def list_invoices(params: Annotated[dict, Depends(common_params)]):
        return {"endpoint": "invoices", **params}

    orders = client.get("/orders?limit=3")
    invoices = client.get("/invoices?skip=20&limit=5")
    defaults = client.get("/orders")

    print(f"  /orders?limit=3      {orders.json()}")
    print(f"  /invoices?skip=20    {invoices.json()}")
    print(f"  no query parameters  {defaults.json()}")


def exercise_2():
    """Write a dependency that reads an X-Token header and raises 401 when
    it is missing. Use it in an endpoint and test with and without the
    header."""
    from typing import Optional

    from fastapi import Depends, FastAPI, Header, HTTPException, status
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    client = TestClient(app)

    def get_token(x_token: Annotated[Optional[str], Header()] = None) -> str:
        if x_token is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "X-Token header is required")
        return x_token

    @app.get("/secure")
    def secure(token: Annotated[str, Depends(get_token)]):
        return {"token": token}

    without = client.get("/secure")
    with_header = client.get("/secure", headers={"X-Token": "abc123"})

    print(f"  no header            {without.status_code}  {without.json()}")
    print(f"  with header          {with_header.status_code}  {with_header.json()}")


def exercise_3():
    """Chain three dependencies: get_token (header) -> get_user (looks the
    token up in a dict) -> require_active (rejects inactive users).
    Test a valid active user, a valid inactive user, and a bad token."""
    from typing import Optional

    from fastapi import Depends, FastAPI, Header, HTTPException, status
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    client = TestClient(app)

    USERS = {"tok-ada": {"name": "ada", "active": True},
             "tok-bob": {"name": "bob", "active": False}}

    def get_token(x_token: Annotated[Optional[str], Header()] = None) -> str:
        if not x_token:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "X-Token header is required")
        return x_token

    def get_user(token: Annotated[str, Depends(get_token)]) -> dict:
        user = USERS.get(token)
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown token")
        return user

    def require_active(user: Annotated[dict, Depends(get_user)]) -> dict:
        if not user["active"]:
            raise HTTPException(status.HTTP_403_FORBIDDEN,
                                "this account is not active")
        return user

    @app.get("/profile")
    def profile(user: Annotated[dict, Depends(require_active)]):
        return user

    for label, headers in (("no header", {}),
                           ("bad token", {"X-Token": "nope"}),
                           ("inactive user", {"X-Token": "tok-bob"}),
                           ("active user", {"X-Token": "tok-ada"})):
        r = client.get("/profile", headers=headers)
        print(f"  {label:<21}{r.status_code}  {r.json()}")

    print("  the endpoint body has no checks in it at all")


def exercise_4():
    """Write a dependency using `yield` that appends "open" to a list
    before and "close" after. Use it in an endpoint that succeeds and one
    that raises, and print the list both times to show close always runs."""
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    client = TestClient(app, raise_server_exceptions=False)

    events = []

    def get_resource():
        events.append("open")
        try:
            yield "the-resource"
        finally:
            events.append("close")

    @app.get("/ok")
    def ok(resource: Annotated[str, Depends(get_resource)]):
        events.append("handler ran")
        return {"resource": resource}

    @app.get("/boom")
    def boom(resource: Annotated[str, Depends(get_resource)]):
        events.append("handler ran")
        raise ValueError("the handler crashed")

    events.clear()
    good = client.get("/ok")
    print(f"  success              {good.status_code}  {events}")

    events.clear()
    bad = client.get("/boom")
    print(f"  handler raised       {bad.status_code}  {events}")
    print("  try/finally is what guarantees the close")


def exercise_5():
    """Write a dependency that counts how many times it is called. Use it
    three times in one endpoint and show it only runs once per request
    because of caching."""
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    client = TestClient(app)

    calls = []

    def counted() -> int:
        calls.append(1)
        return len(calls)

    def via_a(value: Annotated[int, Depends(counted)]) -> int:
        return value

    def via_b(value: Annotated[int, Depends(counted)]) -> int:
        return value

    @app.get("/counted")
    def read_counted(a: Annotated[int, Depends(via_a)],
                     b: Annotated[int, Depends(via_b)],
                     c: Annotated[int, Depends(counted)]):
        return {"a": a, "b": b, "c": c, "ran": len(calls)}

    calls.clear()
    first = client.get("/counted")
    print(f"  one request          {first.json()}")

    client.get("/counted")
    print(f"  after two requests   ran {len(calls)} times in total")
    print("  the cache lives for one request only, never across requests")


def exercise_6():
    """Repeat exercise 5 but with use_cache=False, and show the call
    count differs."""
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    client = TestClient(app)

    calls = []

    def counted() -> int:
        calls.append(1)
        return len(calls)

    @app.get("/cached")
    def cached(a: Annotated[int, Depends(counted)],
               b: Annotated[int, Depends(counted)],
               c: Annotated[int, Depends(counted)]):
        return {"a": a, "b": b, "c": c, "ran": len(calls)}

    @app.get("/uncached")
    def uncached(a: Annotated[int, Depends(counted, use_cache=False)],
                 b: Annotated[int, Depends(counted, use_cache=False)],
                 c: Annotated[int, Depends(counted, use_cache=False)]):
        return {"a": a, "b": b, "c": c, "ran": len(calls)}

    calls.clear()
    print(f"  default              {client.get('/cached').json()}")

    calls.clear()
    print(f"  use_cache=False      {client.get('/uncached').json()}")


def exercise_7():
    """Write a class-based dependency `Filter` whose __init__ takes
    `category` and `min_price` query parameters and which has a method
    `apply(items)`. Use it in an endpoint over a small list of products."""
    from typing import Optional

    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    client = TestClient(app)

    PRODUCTS = [
        {"name": "hammer", "category": "tools", "price": 12.0},
        {"name": "drill", "category": "tools", "price": 89.0},
        {"name": "novel", "category": "books", "price": 15.0},
        {"name": "atlas", "category": "books", "price": 45.0},
    ]

    class Filter:
        def __init__(self, category: Optional[str] = None,
                     min_price: float = 0.0):
            self.category = category
            self.min_price = min_price

        def apply(self, items):
            found = items
            if self.category:
                found = [i for i in found if i["category"] == self.category]
            return [i for i in found if i["price"] >= self.min_price]

    @app.get("/products")
    def list_products(filters: Annotated[Filter, Depends(Filter)]):
        found = filters.apply(PRODUCTS)
        return {"category": filters.category, "min_price": filters.min_price,
                "names": [i["name"] for i in found]}

    for query in ("", "?category=tools", "?min_price=40",
                  "?category=books&min_price=40"):
        r = client.get("/products" + query)
        print(f"  {query or '(no filter)':<30}{r.json()['names']}")

    print("  __init__ parameters become query parameters, validated as usual")


def exercise_8():
    """Write a configurable RoleChecker class (taking allowed roles in
    __init__, checking in __call__). Create two instances - admin-only and
    anyone - and protect two endpoints. Test all four combinations."""
    from typing import List, Optional

    from fastapi import Depends, FastAPI, Header, HTTPException, status
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    client = TestClient(app)

    TOKENS = {"t-admin": "admin", "t-user": "user"}

    def get_role(x_token: Annotated[Optional[str], Header()] = None) -> str:
        role = TOKENS.get(x_token or "")
        if role is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown token")
        return role

    class RoleChecker:
        def __init__(self, allowed: List[str]):
            self.allowed = allowed

        def __call__(self, role: Annotated[str, Depends(get_role)]) -> str:
            if role not in self.allowed:
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN,
                    "requires one of: " + ", ".join(self.allowed))
            return role

    admin_only = RoleChecker(["admin"])
    anyone = RoleChecker(["admin", "user"])

    @app.get("/reports")
    def reports(role: Annotated[str, Depends(anyone)]):
        return {"report": "visible to " + role}

    @app.get("/audit")
    def audit(role: Annotated[str, Depends(admin_only)]):
        return {"audit": "visible to " + role}

    for path in ("/reports", "/audit"):
        for token in ("t-user", "t-admin"):
            r = client.get(path, headers={"X-Token": token})
            print(f"  {path:<10}as {token:<10}{r.status_code}  {r.json()}")

    print("  one class, two guards - a plain function would need two copies")


def exercise_9():
    """Use `dependencies=[Depends(...)]` on an endpoint for a check whose
    return value you do not need - one that rejects requests without a
    User-Agent header. Test both cases."""
    from typing import Optional

    from fastapi import Depends, FastAPI, Header, HTTPException
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    client = TestClient(app)

    def require_user_agent(
            user_agent: Annotated[Optional[str], Header()] = None):
        if not user_agent:
            raise HTTPException(400, "User-Agent header is required")

    @app.get("/strict", dependencies=[Depends(require_user_agent)])
    def strict():
        return {"ok": True}

    with_ua = client.get("/strict")

    del client.headers["user-agent"]
    without_ua = client.get("/strict")

    print(f"  with User-Agent      {with_ua.status_code}  {with_ua.json()}")
    print(f"  without User-Agent   {without_ua.status_code}  {without_ua.json()}")
    print("  the endpoint signature stays empty - only the side effect matters")
    print("  TestClient always sends a User-Agent, so it has to be deleted")


def exercise_10():
    """Create an app with an app-level dependency, a router-level one and
    an endpoint-level one, each appending its name to a list. Call an
    endpoint and print the order they ran in."""
    from fastapi import APIRouter, Depends, FastAPI
    from fastapi.testclient import TestClient

    order = []

    def app_level():
        order.append("app")

    def router_level():
        order.append("router")

    def endpoint_level():
        order.append("endpoint")

    app = FastAPI(dependencies=[Depends(app_level)])
    router = APIRouter(prefix="/reports", dependencies=[Depends(router_level)])

    @router.get("/{report_id}", dependencies=[Depends(endpoint_level)])
    def read_report(report_id: int):
        order.append("handler")
        return {"report_id": report_id, "order": list(order)}

    app.include_router(router)
    client = TestClient(app)

    order.clear()
    r = client.get("/reports/7")

    print(f"  GET /reports/7       {r.status_code}  {r.json()}")
    print("  widest first, narrowest last: app -> router -> endpoint")


def exercise_11():
    """Write an app with a get_database dependency returning a dict of
    "production" data. Then use dependency_overrides to swap in test data,
    show the response changes, clear the override, and show it reverts."""
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    client = TestClient(app)

    def get_database() -> dict:
        return {"env": "production", "rows": 1000000,
                "url": "postgresql://prod-server/db"}

    @app.get("/info")
    def info(db: Annotated[dict, Depends(get_database)]):
        return db

    def fake_database() -> dict:
        return {"env": "test", "rows": 3, "url": "sqlite:///:memory:"}

    print(f"  real                 {client.get('/info').json()}")

    app.dependency_overrides[get_database] = fake_database
    print(f"  overridden           {client.get('/info').json()}")

    app.dependency_overrides.clear()
    print(f"  cleared              {client.get('/info').json()}")
    print("  the endpoint never learns it is being tested")


def exercise_12():
    """Compose it all: an endpoint taking pagination, a yielded session
    and an authenticated user, listing items from a fake table. Then
    override BOTH the session and the user dependency and show the same
    endpoint returning test data without any change to its code."""
    from typing import Optional

    from fastapi import Depends, FastAPI, Header, HTTPException, status
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    client = TestClient(app)

    class Session:
        def __init__(self, rows):
            self.rows = rows
            self.closed = False

        def all(self):
            if self.closed:
                raise RuntimeError("session is closed")
            return self.rows

        def close(self):
            self.closed = True

    def get_session():
        session = Session([{"id": n, "name": f"row {n}"}
                           for n in range(1, 21)])
        try:
            yield session
        finally:
            session.close()

    def get_user(x_token: Annotated[Optional[str], Header()] = None) -> dict:
        if x_token != "real-token":
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown token")
        return {"username": "ada"}

    def pagination(skip: int = 0, limit: int = 5) -> dict:
        return {"skip": skip, "limit": limit}

    @app.get("/items")
    def list_items(page: Annotated[dict, Depends(pagination)],
                   session: Annotated[Session, Depends(get_session)],
                   user: Annotated[dict, Depends(get_user)]):
        rows = session.all()
        window = rows[page["skip"]:page["skip"] + page["limit"]]
        return {"user": user["username"], "total": len(rows),
                "names": [r["name"] for r in window]}

    real = client.get("/items?limit=3", headers={"X-Token": "real-token"})
    no_auth = client.get("/items")

    print(f"  real                 {real.status_code}  {real.json()}")
    print(f"  no token             {no_auth.status_code}  {no_auth.json()}")

    def fake_session():
        session = Session([{"id": 99, "name": "test row"}])
        try:
            yield session
        finally:
            session.close()

    def fake_user() -> dict:
        return {"username": "test-user"}

    app.dependency_overrides[get_session] = fake_session
    app.dependency_overrides[get_user] = fake_user

    overridden = client.get("/items")
    print(f"  both overridden      {overridden.status_code}  {overridden.json()}")

    app.dependency_overrides.clear()
    print("  no token was needed and no endpoint code changed")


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
SOLUTIONS - 04_dependencies.py
--------------------------------------------------------------------------

def exercise_1():
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()

    def common_params(skip: int = 0, limit: int = 10):
        return {"skip": skip, "limit": limit}

    @app.get("/books")
    def books(params: Annotated[dict, Depends(common_params)]):
        return {"endpoint": "books", **params}

    @app.get("/users")
    def users(params: Annotated[dict, Depends(common_params)]):
        return {"endpoint": "users", **params}

    client = TestClient(app)
    print(client.get("/books?limit=3").json())
    print(client.get("/users?skip=5").json())


def exercise_2():
    from typing import Optional
    from fastapi import Depends, FastAPI, Header, HTTPException, status
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()

    def get_token(x_token: Annotated[Optional[str], Header()] = None):
        if x_token is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "X-Token header required")
        return x_token

    @app.get("/secure")
    def secure(token: Annotated[str, Depends(get_token)]):
        return {"token": token}

    client = TestClient(app)
    print(client.get("/secure").status_code)                          # 401
    print(client.get("/secure", headers={"X-Token": "abc"}).json())


def exercise_3():
    from typing import Optional
    from fastapi import Depends, FastAPI, Header, HTTPException, status
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    USERS = {"tok-ada": {"name": "ada", "active": True},
             "tok-bob": {"name": "bob", "active": False}}

    def get_token(x_token: Annotated[Optional[str], Header()] = None):
        if not x_token:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "no token")
        return x_token

    def get_user(token: Annotated[str, Depends(get_token)]):
        user = USERS.get(token)
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")
        return user

    def require_active(user: Annotated[dict, Depends(get_user)]):
        if not user["active"]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "inactive account")
        return user

    @app.get("/profile")
    def profile(user: Annotated[dict, Depends(require_active)]):
        return user

    client = TestClient(app)
    print(client.get("/profile", headers={"X-Token": "tok-ada"}).json())
    print(client.get("/profile", headers={"X-Token": "tok-bob"}).status_code)  # 403
    print(client.get("/profile", headers={"X-Token": "nope"}).status_code)     # 401


def exercise_4():
    from fastapi import Depends, FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    events = []

    def resource():
        events.append("open")
        try:
            yield "the-resource"
        finally:
            events.append("close")

    @app.get("/ok")
    def ok(r: Annotated[str, Depends(resource)]):
        return {"resource": r}

    @app.get("/fail")
    def fail(r: Annotated[str, Depends(resource)]):
        raise HTTPException(500, "boom")

    client = TestClient(app)

    events.clear(); client.get("/ok")
    print("success:", events)       # ['open', 'close']

    events.clear(); client.get("/fail")
    print("failure:", events)       # ['open', 'close'] - still closed


def exercise_5():
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    calls = []

    def counted():
        calls.append(1)
        return len(calls)

    def via_a(v: Annotated[int, Depends(counted)]): return v
    def via_b(v: Annotated[int, Depends(counted)]): return v

    @app.get("/x")
    def x(a: Annotated[int, Depends(via_a)],
          b: Annotated[int, Depends(via_b)],
          c: Annotated[int, Depends(counted)]):
        return {"calls": len(calls)}

    calls.clear()
    print(TestClient(app).get("/x").json())      # {'calls': 1}


def exercise_6():
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    calls = []

    def counted():
        calls.append(1)
        return len(calls)

    @app.get("/x")
    def x(a: Annotated[int, Depends(counted, use_cache=False)],
          b: Annotated[int, Depends(counted, use_cache=False)]):
        return {"calls": len(calls)}

    calls.clear()
    print(TestClient(app).get("/x").json())      # {'calls': 2}


def exercise_7():
    from typing import Optional
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    PRODUCTS = [
        {"name": "widget", "category": "tools", "price": 10},
        {"name": "gadget", "category": "tools", "price": 50},
        {"name": "novel", "category": "books", "price": 15},
    ]

    class Filter:
        def __init__(self, category: Optional[str] = None,
                     min_price: float = 0):
            self.category = category
            self.min_price = min_price

        def apply(self, items):
            out = items
            if self.category:
                out = [i for i in out if i["category"] == self.category]
            return [i for i in out if i["price"] >= self.min_price]

    @app.get("/products")
    def products(f: Annotated[Filter, Depends(Filter)]):
        return f.apply(PRODUCTS)

    client = TestClient(app)
    print(client.get("/products?category=tools").json())
    print(client.get("/products?min_price=20").json())


def exercise_8():
    from typing import List, Optional
    from fastapi import Depends, FastAPI, Header, HTTPException, status
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    TOKENS = {"t-admin": "admin", "t-user": "user"}

    def get_role(x_token: Annotated[Optional[str], Header()] = None) -> str:
        role = TOKENS.get(x_token or "")
        if role is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")
        return role

    class RoleChecker:
        def __init__(self, allowed: List[str]):
            self.allowed = allowed

        def __call__(self, role: Annotated[str, Depends(get_role)]):
            if role not in self.allowed:
                raise HTTPException(status.HTTP_403_FORBIDDEN,
                                    f"needs {self.allowed}")
            return role

    admin_only = RoleChecker(["admin"])
    anyone = RoleChecker(["admin", "user"])

    @app.get("/public")
    def public(role: Annotated[str, Depends(anyone)]):
        return {"role": role}

    @app.get("/admin")
    def admin(role: Annotated[str, Depends(admin_only)]):
        return {"role": role}

    client = TestClient(app)
    for path in ("/public", "/admin"):
        for token in ("t-user", "t-admin"):
            r = client.get(path, headers={"X-Token": token})
            print(f"{path:<8}{token:<9}{r.status_code}")


def exercise_9():
    from typing import Optional
    from fastapi import Depends, FastAPI, Header, HTTPException
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()

    def require_user_agent(
            user_agent: Annotated[Optional[str], Header()] = None):
        if not user_agent:
            raise HTTPException(400, "User-Agent header is required")
        # no return - we only want the check

    @app.get("/strict", dependencies=[Depends(require_user_agent)])
    def strict():
        return {"ok": True}

    client = TestClient(app)
    print(client.get("/strict", headers={"User-Agent": "x"}).status_code)  # 200
    print(client.get("/strict", headers={"User-Agent": ""}).status_code)   # 400


def exercise_10():
    from fastapi import APIRouter, Depends, FastAPI
    from fastapi.testclient import TestClient

    order = []

    def app_dep():      order.append("app")
    def router_dep():   order.append("router")
    def endpoint_dep(): order.append("endpoint")

    app = FastAPI(dependencies=[Depends(app_dep)])
    router = APIRouter(prefix="/r", dependencies=[Depends(router_dep)])

    @router.get("/thing", dependencies=[Depends(endpoint_dep)])
    def thing():
        return {"order": list(order)}

    app.include_router(router)

    order.clear()
    print(TestClient(app).get("/r/thing").json())
    # {'order': ['app', 'router', 'endpoint']} - outermost first


def exercise_11():
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()

    def get_database():
        return {"env": "production", "rows": 1_000_000}

    @app.get("/info")
    def info(db: Annotated[dict, Depends(get_database)]):
        return db

    client = TestClient(app)
    print("real:    ", client.get("/info").json())

    def fake_database():
        return {"env": "test", "rows": 3}

    app.dependency_overrides[get_database] = fake_database
    print("override:", client.get("/info").json())

    app.dependency_overrides.clear()
    print("cleared: ", client.get("/info").json())


def exercise_12():
    from typing import Optional
    from fastapi import Depends, FastAPI, Header, HTTPException, status
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()

    class Session:
        def __init__(self, rows):
            self.rows = rows
            self.closed = False
        def all(self):
            return self.rows
        def close(self):
            self.closed = True

    def get_session():
        session = Session([{"id": n} for n in range(1, 21)])
        try:
            yield session
        finally:
            session.close()

    def get_user(x_token: Annotated[Optional[str], Header()] = None):
        if x_token != "real-token":
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")
        return {"username": "ada"}

    def pagination(skip: int = 0, limit: int = 5):
        return {"skip": skip, "limit": limit}

    @app.get("/items")
    def items(page: Annotated[dict, Depends(pagination)],
              session: Annotated[Session, Depends(get_session)],
              user: Annotated[dict, Depends(get_user)]):
        rows = session.all()
        window = rows[page["skip"]:page["skip"] + page["limit"]]
        return {"user": user["username"], "total": len(rows), "items": window}

    client = TestClient(app)
    print("real:    ", client.get("/items?limit=3",
                                  headers={"X-Token": "real-token"}).json())
    print("no auth: ", client.get("/items").status_code)      # 401

    # Now swap BOTH out - the endpoint code is untouched.
    def fake_session():
        session = Session([{"id": 99}])
        try:
            yield session
        finally:
            session.close()

    def fake_user():
        return {"username": "test-user"}

    app.dependency_overrides[get_session] = fake_session
    app.dependency_overrides[get_user] = fake_user
    print("overridden:", client.get("/items").json())         # no token needed
    app.dependency_overrides.clear()
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
