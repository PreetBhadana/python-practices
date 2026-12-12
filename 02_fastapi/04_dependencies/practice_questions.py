"""
04 - DEPENDENCIES : EXTRA PRACTICE QUESTIONS (ANSWERED)

Not the lesson exercises. lesson.py uses books, users and articles and
practice.py is a gym studio; this file is a parcel delivery API, so the
ideas repeat but the code does not.

    Q1-Q4    Depends, chaining, sub-dependencies, config-aware validation
    Q5-Q7    caching, use_cache=False, yield setup and teardown
    Q8-Q10   class dependencies, configurable guards, side-effect-only
    Q11-Q12  app / router / endpoint levels, dependency_overrides
    Q13-Q15  three traps that cost people hours

Every question is answered. The question is the docstring, the answer is
the code under it.

    1. Run it:  python3 practice_questions.py
    2. Read the output, then read the code that produced it.
    3. Change something and run it again. Break it on purpose.

EVERY QUESTION BUILDS ITS OWN app = FastAPI()

    Partly to stop route names clashing, and partly because
    dependency_overrides is a dict living on the app object - one shared
    app would carry a leftover override from Q12 into Q15. Q15 is about
    exactly that.

Run me:   python3 practice_questions.py
"""

# pyright: reportArgumentType=false
# pyright: reportCallIssue=false

from typing import List, Optional

from fastapi import (APIRouter, Depends, FastAPI, Header, HTTPException,
                     Query, Request, status)
from fastapi.testclient import TestClient
from pydantic import BaseModel
from typing_extensions import Annotated


# ==========================================================================
# Depends, chaining, sub-dependencies
# ==========================================================================


def question_1():
    """A parameter copied into three endpoints is a parameter you will
    one day change in two of them.
    Write a dependency `tracking_params(carrier="any", limit=10)` and use
    it in /parcels, /returns and /exceptions. Call each with a different
    query string and print what the dependency handed over."""
    app = FastAPI()
    client = TestClient(app)

    def tracking_params(carrier: str = "any", limit: int = 10):
        return {"carrier": carrier, "limit": limit}

    @app.get("/parcels")
    def parcels(params: Annotated[dict, Depends(tracking_params)]):
        return {"endpoint": "parcels", **params}

    @app.get("/returns")
    def returns(params: Annotated[dict, Depends(tracking_params)]):
        return {"endpoint": "returns", **params}

    @app.get("/exceptions")
    def exceptions(params: Annotated[dict, Depends(tracking_params)]):
        return {"endpoint": "exceptions", **params}

    print("  ", client.get("/parcels?carrier=dhl").json())
    print("  ", client.get("/returns?limit=2").json())
    print("  ", client.get("/exceptions").json())

    spec = client.get("/openapi.json").json()
    names = [p["name"] for p in spec["paths"]["/parcels"]["get"]["parameters"]]
    print("   documented parameters on /parcels:", names)


def question_2():
    """A dependency is not a wrapper, it is a parameter supplier.
    Write `get_depot_key` that reads an X-Depot-Key header and raises 401
    when it is missing or unknown. Use it in one endpoint. Print the
    status and body for no header, a wrong key and a right key."""
    app = FastAPI()
    client = TestClient(app)

    DEPOTS = {"key-north": "North Depot", "key-south": "South Depot"}

    def get_depot_key(
            x_depot_key: Annotated[Optional[str], Header()] = None) -> str:
        if not x_depot_key:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "X-Depot-Key header is required")
        if x_depot_key not in DEPOTS:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "unknown depot key")
        return x_depot_key

    @app.get("/depot")
    def depot(key: Annotated[str, Depends(get_depot_key)]):
        return {"depot": DEPOTS[key]}

    for label, headers in (("no header", {}),
                           ("wrong key", {"X-Depot-Key": "key-east"}),
                           ("right key", {"X-Depot-Key": "key-north"})):
        r = client.get("/depot", headers=headers)
        print(f"   {label:<12}{r.status_code}  {r.json()}")


def question_3():
    """Each layer should know one thing.
    Chain get_key -> get_courier -> require_on_shift. Print the four
    outcomes: no header, unknown key, a courier who is off shift, and a
    courier who is on shift."""
    app = FastAPI()
    client = TestClient(app)

    COURIERS = {"c-ada": {"name": "ada", "on_shift": True},
                "c-bob": {"name": "bob", "on_shift": False}}

    def get_key(x_key: Annotated[Optional[str], Header()] = None) -> str:
        if not x_key:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "X-Key header is required")
        return x_key

    def get_courier(key: Annotated[str, Depends(get_key)]) -> dict:
        courier = COURIERS.get(key)
        if courier is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown key")
        return courier

    def require_on_shift(
            courier: Annotated[dict, Depends(get_courier)]) -> dict:
        if not courier["on_shift"]:
            raise HTTPException(status.HTTP_403_FORBIDDEN,
                                "this courier is not on shift")
        return courier

    @app.get("/route")
    def route(courier: Annotated[dict, Depends(require_on_shift)]):
        return {"driver": courier["name"], "stops": 14}

    for label, headers in (("no header", {}),
                           ("unknown key", {"X-Key": "c-zoe"}),
                           ("off shift", {"X-Key": "c-bob"}),
                           ("on shift", {"X-Key": "c-ada"})):
        r = client.get("/route", headers=headers)
        print(f"   {label:<14}{r.status_code}  {r.json()}")

    print("   three different failures, and the handler checks nothing")


def question_4():
    """Query() constraints are fixed at import time. Configuration is not.
    Write a `get_settings` dependency and a `list_params` dependency that
    depends on it and rejects a limit above settings.max_page_size, then
    returns a Pydantic model. Show a good request and a rejected one."""
    app = FastAPI()
    client = TestClient(app)

    class Settings(BaseModel):
        max_page_size: int = 25

    SETTINGS = Settings()

    def get_settings() -> Settings:
        return SETTINGS

    class ListParams(BaseModel):
        skip: int
        limit: int
        status: Optional[str] = None

    def list_params(settings: Annotated[Settings, Depends(get_settings)],
                    skip: int = 0,
                    limit: Annotated[int, Query(ge=1)] = 10,
                    status_filter: Optional[str] = None) -> ListParams:
        if limit > settings.max_page_size:
            raise HTTPException(
                422, f"limit may not exceed {settings.max_page_size}")
        return ListParams(skip=skip, limit=limit, status=status_filter)

    @app.get("/parcels")
    def parcels(params: Annotated[ListParams, Depends(list_params)]):
        return params

    print("   ok        ", client.get("/parcels?limit=5").json())
    print("   over max  ", client.get("/parcels?limit=500").json())
    print("   limit=0   ", client.get("/parcels?limit=0").status_code,
          "(Query(ge=1) still applies)")


# ==========================================================================
# Caching and teardown
# ==========================================================================


def question_5():
    """A chain where four things need the current user should not mean
    four database reads.
    Write a dependency that records every call, reach it by three
    different paths in one endpoint, and show how many times it ran."""
    app = FastAPI()
    client = TestClient(app)

    calls: List[str] = []

    def load_manifest() -> int:
        calls.append("read")
        return len(calls)

    def via_router(v: Annotated[int, Depends(load_manifest)]) -> int:
        return v

    def via_audit(v: Annotated[int, Depends(load_manifest)]) -> int:
        return v

    @app.get("/manifest")
    def manifest(a: Annotated[int, Depends(via_router)],
                 b: Annotated[int, Depends(via_audit)],
                 c: Annotated[int, Depends(load_manifest)]):
        return {"a": a, "b": b, "c": c, "reads": len(calls)}

    calls.clear()
    print("   one request    ", client.get("/manifest").json())

    client.get("/manifest")
    print("   two requests   ", f"{len(calls)} reads in total")
    print("   the cache is per request - nothing survives into the next one")


def question_6():
    """Sometimes you want it re-run: a timestamp, a random id, a fresh
    row.
    Repeat question 5 with use_cache=False and show the counts side by
    side in one run."""
    app = FastAPI()
    client = TestClient(app)

    calls: List[str] = []

    def next_id() -> int:
        calls.append("x")
        return len(calls)

    @app.get("/cached")
    def cached(a: Annotated[int, Depends(next_id)],
               b: Annotated[int, Depends(next_id)]):
        return {"a": a, "b": b}

    @app.get("/fresh")
    def fresh(a: Annotated[int, Depends(next_id, use_cache=False)],
              b: Annotated[int, Depends(next_id, use_cache=False)]):
        return {"a": a, "b": b}

    calls.clear()
    print("   default        ", client.get("/cached").json())
    calls.clear()
    print("   use_cache=False", client.get("/fresh").json())


def question_7():
    """Anything opened must be closed, including when the handler blows
    up.
    Write a yielding dependency that logs open and close, use it in a
    successful endpoint and a crashing one, and print the log both
    times."""
    app = FastAPI()
    client = TestClient(app, raise_server_exceptions=False)

    log: List[str] = []

    def get_scanner():
        log.append("open")
        try:
            yield {"device": "scanner-1"}
        finally:
            log.append("close")

    @app.get("/scan")
    def scan(scanner: Annotated[dict, Depends(get_scanner)]):
        log.append("scanned")
        return scanner

    @app.get("/scan-fail")
    def scan_fail(scanner: Annotated[dict, Depends(get_scanner)]):
        log.append("scanned")
        raise RuntimeError("the scanner jammed")

    log.clear()
    r1 = client.get("/scan")
    print(f"   success        {r1.status_code}  {log}")

    log.clear()
    r2 = client.get("/scan-fail")
    print(f"   handler raised {r2.status_code}  {log}")


# ==========================================================================
# Classes, guards, side effects
# ==========================================================================


def question_8():
    """When a dependency needs behaviour as well as values, make it a
    class.
    Write a `ParcelFilter` class whose __init__ takes status and
    max_weight query parameters and which has an apply(items) method.
    Show three different query strings."""
    app = FastAPI()
    client = TestClient(app)

    PARCELS = [
        {"id": 1, "status": "in_transit", "weight": 0.5},
        {"id": 2, "status": "delivered", "weight": 12.0},
        {"id": 3, "status": "in_transit", "weight": 20.0},
        {"id": 4, "status": "delayed", "weight": 2.0},
    ]

    class ParcelFilter:
        def __init__(self, status: Optional[str] = None,
                     max_weight: float = 1000.0):
            self.status = status
            self.max_weight = max_weight

        def apply(self, items: list) -> list:
            found = items
            if self.status:
                found = [i for i in found if i["status"] == self.status]
            return [i for i in found if i["weight"] <= self.max_weight]

    @app.get("/parcels")
    def parcels(filters: Annotated[ParcelFilter, Depends(ParcelFilter)]):
        return [p["id"] for p in filters.apply(PARCELS)]

    for query in ("", "?status=in_transit", "?max_weight=5",
                  "?status=in_transit&max_weight=5"):
        r = client.get("/parcels" + query)
        print(f"   {query or '(none)':<32}{r.json()}")


def question_9():
    """A guard that needs configuring cannot be a plain function - you
    would need one function per role list.
    Write a `RoleRequired` class taking the allowed roles in __init__ and
    doing the check in __call__. Build two guards from it and test every
    combination of two roles against two endpoints."""
    app = FastAPI()
    client = TestClient(app)

    STAFF = {"s-driver": "driver", "s-manager": "manager"}

    def get_role(x_staff: Annotated[Optional[str], Header()] = None) -> str:
        role = STAFF.get(x_staff or "")
        if role is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown staff id")
        return role

    class RoleRequired:
        def __init__(self, *allowed: str):
            self.allowed = allowed

        def __call__(self, role: Annotated[str, Depends(get_role)]) -> str:
            if role not in self.allowed:
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN,
                    "requires one of: " + ", ".join(self.allowed))
            return role

    anyone = RoleRequired("driver", "manager")
    manager_only = RoleRequired("manager")

    @app.get("/my-stops")
    def my_stops(role: Annotated[str, Depends(anyone)]):
        return {"stops": 14, "for": role}

    @app.get("/depot-report")
    def depot_report(role: Annotated[str, Depends(manager_only)]):
        return {"report": "for " + role}

    for path in ("/my-stops", "/depot-report"):
        for staff_id in ("s-driver", "s-manager"):
            r = client.get(path, headers={"X-Staff": staff_id})
            print(f"   {path:<15}{staff_id:<12}{r.status_code}  {r.json()}")

    print("   one class, two guards, configured at import time")


def question_10():
    """Some dependencies have no useful return value - they raise, or
    they log.
    Use dependencies=[...] on a router for a check that rejects a request
    without an X-Request-Id header, plus one that records every path.
    Show a rejected call, an accepted one, and the recorded log."""
    app = FastAPI()
    client = TestClient(app)

    seen: List[str] = []

    def require_request_id(
            x_request_id: Annotated[Optional[str], Header()] = None):
        if not x_request_id:
            raise HTTPException(400, "X-Request-Id header is required")

    def record(request: Request):
        seen.append(f"{request.method} {request.url.path}")

    traced = APIRouter(prefix="/parcels",
                       dependencies=[Depends(require_request_id),
                                     Depends(record)])

    @traced.get("/{parcel_id}")
    def read_parcel(parcel_id: int):
        return {"id": parcel_id, "status": "in_transit"}

    @traced.delete("/{parcel_id}")
    def cancel_parcel(parcel_id: int):
        return {"cancelled": parcel_id}

    app.include_router(traced)

    seen.clear()
    missing = client.get("/parcels/1")
    ok = client.get("/parcels/1", headers={"X-Request-Id": "r-1"})
    deleted = client.delete("/parcels/2", headers={"X-Request-Id": "r-2"})

    print(f"   no request id  {missing.status_code}  {missing.json()}")
    print(f"   with id        {ok.status_code}  {ok.json()}")
    print(f"   delete         {deleted.status_code}  {deleted.json()}")
    print(f"   recorded       {seen}")
    print("   neither handler takes a parameter for any of this")


# ==========================================================================
# Levels and overrides
# ==========================================================================


def question_11():
    """Where you attach a dependency decides how much it covers.
    Build an app with a dependency at app, router and endpoint level, and
    a second route in the same router without the endpoint-level one.
    Print the order for both routes."""
    order: List[str] = []

    def app_level():
        order.append("app")

    def router_level():
        order.append("router")

    def endpoint_level():
        order.append("endpoint")

    app = FastAPI(dependencies=[Depends(app_level)])
    depot = APIRouter(prefix="/depot", dependencies=[Depends(router_level)])

    @depot.get("/seal", dependencies=[Depends(endpoint_level)])
    def seal():
        return {"order": list(order)}

    @depot.get("/open")
    def open_depot():
        return {"order": list(order)}

    app.include_router(depot)
    client = TestClient(app)

    order.clear()
    print("   /depot/seal   ", client.get("/depot/seal").json())
    order.clear()
    print("   /depot/open   ", client.get("/depot/open").json())
    print("   widest first, narrowest last")


def question_12():
    """This is the feature the whole mechanism is for.
    Write an endpoint depending on a real get_tracking_service, override
    it with a fake, show the response change, clear the override and show
    it revert. Override a yielding dependency as well."""
    app = FastAPI()
    client = TestClient(app)

    def get_tracking_service() -> dict:
        return {"provider": "live-carrier-api", "status": "in_transit"}

    def get_db():
        db = {"rows": 2_400_000}
        try:
            yield db
        finally:
            db["closed"] = True

    @app.get("/track/{parcel_id}")
    def track(parcel_id: int,
              service: Annotated[dict, Depends(get_tracking_service)],
              db: Annotated[dict, Depends(get_db)]):
        return {"id": parcel_id, "rows": db["rows"], **service}

    def fake_service() -> dict:
        return {"provider": "fake", "status": "delivered"}

    def fake_db():
        db = {"rows": 3}
        try:
            yield db
        finally:
            db["closed"] = True

    print("   real       ", client.get("/track/1").json())

    app.dependency_overrides[get_tracking_service] = fake_service
    app.dependency_overrides[get_db] = fake_db
    print("   overridden ", client.get("/track/1").json())

    app.dependency_overrides.clear()
    print("   cleared    ", client.get("/track/1").json())
    print("   the handler never learns it is being tested")


# ==========================================================================
# THREE TRAPS
# ==========================================================================


def question_13():
    """TRAP 1 - yield is not enough on its own.
    Write two yielding dependencies, one with try/finally and one
    without, and crash the handler that uses each. Print both logs."""
    app = FastAPI()
    client = TestClient(app, raise_server_exceptions=False)

    log: List[str] = []

    def no_finally():
        log.append("open")
        yield "resource"
        log.append("close")

    def with_finally():
        log.append("open")
        try:
            yield "resource"
        finally:
            log.append("close")

    @app.get("/unsafe")
    def unsafe(r: Annotated[str, Depends(no_finally)]):
        raise RuntimeError("boom")

    @app.get("/safe")
    def safe(r: Annotated[str, Depends(with_finally)]):
        raise RuntimeError("boom")

    log.clear()
    client.get("/unsafe")
    print(f"   no try/finally   {log}   <- never closed")

    log.clear()
    client.get("/safe")
    print(f"   with try/finally {log}")
    print("   without finally, the exception travels straight past the")
    print("   close line. Every leaked connection starts like this.")


def question_14():
    """TRAP 2 - an app-level dependency does NOT cover the docs.
    You will read everywhere that putting authentication on the app locks
    you out of /docs. Test it: count how many times an app-level
    dependency runs for a normal route, /openapi.json, /docs and /redoc."""
    hits: List[str] = []

    def gate():
        hits.append("ran")

    app = FastAPI(dependencies=[Depends(gate)])

    @app.get("/parcels")
    def parcels():
        return {"parcels": 3}

    client = TestClient(app)

    for path in ("/parcels", "/openapi.json", "/docs", "/redoc"):
        hits.clear()
        r = client.get(path)
        print(f"   {path:<16}{r.status_code}  dependency ran {len(hits)}x")

    print("   the docs routes are plain Starlette routes added by FastAPI,")
    print("   not API routes, so router dependencies never reach them.")
    print("   Guard the docs by passing docs_url=None and serving your own.")


def question_15():
    """TRAP 3 - overrides are keyed on the function object, and they do
    not expire.
    Override only the INNER dependency of a chain and show the outer one
    still runs. Then show what a forgotten .clear() does to the next
    test."""
    app = FastAPI()
    client = TestClient(app)

    def get_courier(x_key: Annotated[Optional[str], Header()] = None) -> dict:
        if not x_key:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "no key")
        return {"name": "ada", "on_shift": False}

    def require_on_shift(
            courier: Annotated[dict, Depends(get_courier)]) -> dict:
        if not courier["on_shift"]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "not on shift")
        return courier

    @app.get("/route")
    def route(courier: Annotated[dict, Depends(require_on_shift)]):
        return {"driver": courier["name"]}

    real = client.get("/route", headers={"X-Key": "c-ada"})
    print(f"   real, off shift   {real.status_code}  {real.json()}")

    app.dependency_overrides[get_courier] = lambda: {"name": "test",
                                                     "on_shift": False}
    inner = client.get("/route")
    print(f"   inner overridden  {inner.status_code}  {inner.json()}"
          "   <- outer still ran")

    app.dependency_overrides[get_courier] = lambda: {"name": "test",
                                                     "on_shift": True}
    fixed = client.get("/route")
    print(f"   made it pass      {fixed.status_code}  {fixed.json()}")

    leaked = client.get("/route", headers={"X-Key": "nonsense"})
    print(f"   a 'real' call now {leaked.status_code}  {leaked.json()}"
          "   <- override still on")

    app.dependency_overrides.clear()
    after = client.get("/route", headers={"X-Key": "c-ada"})
    print(f"   after clear()     {after.status_code}  {after.json()}")
    print("   overriding an inner dependency does not skip the outer one,")
    print("   and the dict is global to the app until you clear it.")


# ==========================================================================
# RUNNER
# ==========================================================================

QUESTIONS = [question_1, question_2, question_3, question_4, question_5,
             question_6, question_7, question_8, question_9, question_10,
             question_11, question_12, question_13, question_14, question_15]


def run_questions():
    print()
    print("=" * 74)
    print("04 DEPENDENCIES - EXTRA PRACTICE QUESTIONS (ANSWERED)")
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
