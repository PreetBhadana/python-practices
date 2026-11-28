"""
03 - ERRORS AND ROUTING : EXTRA PRACTICE QUESTIONS (ANSWERED)

Not the lesson exercises. lesson.py uses items, products and orders;
this file is a cinema ticket API, so the ideas repeat but the code does
not.

    Q1-Q5    HTTPException, status codes, dict details, headers
    Q6-Q8    custom handlers, overriding 422, a catch-all 500
    Q9-Q12   APIRouter, router dependencies, versioning, OpenAPI
    Q13-Q15  three traps that cost people hours

Every question is answered. The question is the docstring, the answer is
the code under it.

    1. Run it:  python3 practice_questions.py
    2. Read the output, then read the code that produced it.
    3. Change something and run it again. Break it on purpose.

The 12 exercises in lesson.py are still blank - do those to practise
writing from nothing.

WHY EVERY QUESTION BUILDS ITS OWN app = FastAPI()

    In topic 02 that was only to stop route names clashing. Here it is
    compulsory. An app freezes its exception handlers the first time it
    handles a request, so a handler registered on a shared app after
    another question has already called it would be ignored. One app per
    question, every time.

Run me:   python3 practice_questions.py
"""

# pyright: reportArgumentType=false
# pyright: reportCallIssue=false

from typing import List, Optional

from fastapi import (APIRouter, Depends, FastAPI, Header, HTTPException,
                     Request, status)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field


# ==========================================================================
# HTTPException, status codes, details, headers
# ==========================================================================


def question_1():
    """A miss must be a 404, not an empty 200.
    Build an app with GET /tickets/{ticket_id} over a dict of two tickets.
    Raise HTTPException(404) with a detail that names the id that was not
    found. Print the status code and body for a hit and for a miss."""
    app = FastAPI()
    client = TestClient(app)

    TICKETS = {1: {"id": 1, "film": "Dune", "seat": "A4"},
               2: {"id": 2, "film": "Arrival", "seat": "B7"}}

    @app.get("/tickets/{ticket_id}")
    def read_ticket(ticket_id: int):
        if ticket_id not in TICKETS:
            raise HTTPException(status_code=404,
                                detail=f"no ticket with id {ticket_id}")
        return TICKETS[ticket_id]

    hit = client.get("/tickets/1")
    miss = client.get("/tickets/99")

    print(hit.status_code, hit.json())
    print(miss.status_code, miss.json())


def question_2():
    """409 Conflict means "this clashes with what already exists".
    Add POST /tickets that raises 409 when the seat is already booked for
    that film, and returns 201 otherwise. Test a fresh seat and a
    duplicate."""
    app = FastAPI()
    client = TestClient(app)

    TICKETS = [{"film": "Dune", "seat": "A4"}]

    class Booking(BaseModel):
        film: str
        seat: str

    @app.post("/tickets", status_code=201)
    def book(booking: Booking):
        for t in TICKETS:
            if t["film"] == booking.film and t["seat"] == booking.seat:
                raise HTTPException(
                    status_code=409,
                    detail=f"seat {booking.seat} already booked for {booking.film}")
        TICKETS.append(booking.model_dump())
        return booking

    fresh = client.post("/tickets", json={"film": "Dune", "seat": "C1"})
    dupe = client.post("/tickets", json={"film": "Dune", "seat": "A4"})

    print(fresh.status_code, fresh.json())
    print(dupe.status_code, dupe.json())


def question_3():
    """403 and 404 are not the same failure.
    Add DELETE /tickets/{ticket_id} that returns 404 when the ticket does
    not exist, 403 when the `holder` query parameter is not the ticket's
    owner, and 200 on success. Test all three."""
    app = FastAPI()
    client = TestClient(app)

    TICKETS = {1: {"id": 1, "film": "Dune", "holder": "asha"}}

    @app.delete("/tickets/{ticket_id}")
    def cancel(ticket_id: int, holder: str):
        if ticket_id not in TICKETS:
            raise HTTPException(status_code=404, detail="ticket not found")
        if TICKETS[ticket_id]["holder"] != holder:
            raise HTTPException(status_code=403, detail="not your ticket")
        return {"cancelled": TICKETS.pop(ticket_id)["id"]}

    print(client.delete("/tickets/99?holder=asha").status_code)
    print(client.delete("/tickets/1?holder=ravi").status_code)
    print(client.delete("/tickets/1?holder=asha").status_code)

    print("404 = it is not here. 403 = it is here and it is not yours.")


def question_4():
    """A detail does not have to be a string.
    Raise an HTTPException whose detail is a DICT holding an error code, a
    human message and the list of seats that ARE free. Print the parsed
    JSON so you can see the whole structure."""
    app = FastAPI()
    client = TestClient(app)

    FREE_SEATS = ["C1", "C2", "D9"]

    @app.get("/seats/{seat}")
    def check_seat(seat: str):
        if seat not in FREE_SEATS:
            raise HTTPException(status_code=409, detail={
                "code": "SEAT_TAKEN",
                "message": f"seat {seat} is not available",
                "free_seats": FREE_SEATS,
            })
        return {"seat": seat, "status": "free"}

    r = client.get("/seats/A4")

    print(r.status_code)
    print(r.json())
    print(r.json()["detail"]["code"])

    print("a dict detail gives the client a code to branch on, not prose")


def question_5():
    """An error can carry headers too.
    Raise a 429 Too Many Requests with a Retry-After header of 30.
    Print the status code AND that header from the response."""
    app = FastAPI()
    client = TestClient(app)

    @app.get("/book-fast")
    def book_fast():
        raise HTTPException(
            status_code=429,
            detail="slow down",
            headers={"Retry-After": "30"},
        )

    r = client.get("/book-fast")

    print(r.status_code, r.json())
    print("Retry-After:", r.headers["retry-after"])

    print("headers are how 429 and 401 tell the client what to do next")


# ==========================================================================
# Custom handlers
# ==========================================================================


def question_6():
    """Your own exception type, handled in one place.
    Define SoldOut(film, wanted, left) as a plain Exception subclass.
    Register an @app.exception_handler for it that returns 409 with those
    three values in the body. Raise it from an endpoint and show the
    result."""
    app = FastAPI()
    client = TestClient(app)

    class SoldOut(Exception):
        def __init__(self, film: str, wanted: int, left: int):
            self.film = film
            self.wanted = wanted
            self.left = left

    @app.exception_handler(SoldOut)
    def sold_out_handler(request: Request, exc: SoldOut):
        return JSONResponse(status_code=409, content={
            "error": "sold_out",
            "film": exc.film,
            "wanted": exc.wanted,
            "left": exc.left,
        })

    @app.post("/tickets/{film}")
    def buy(film: str, quantity: int):
        left = 2
        if quantity > left:
            raise SoldOut(film, quantity, left)
        return {"film": film, "quantity": quantity}

    print(client.post("/tickets/Dune?quantity=1").json())

    r = client.post("/tickets/Dune?quantity=5")
    print(r.status_code, r.json())

    print("the endpoint says WHAT went wrong, the handler says how to")
    print("report it - so every endpoint reports it identically")


def question_7():
    """Replace FastAPI's 422 body with your own shape.
    Override RequestValidationError so the body is
    {"errors": ["field: message", ...]}. Trigger it with a body that is
    wrong in TWO ways and print the status code, how many errors came
    back, and the simplified list."""
    app = FastAPI()
    client = TestClient(app)

    class Booking(BaseModel):
        film: str = Field(min_length=1)
        seats: int = Field(ge=1, le=6)

    @app.exception_handler(RequestValidationError)
    def tidy_422(request: Request, exc: RequestValidationError):
        messages = []
        for err in exc.errors():
            field = ".".join(str(p) for p in err["loc"] if p != "body")
            messages.append(f"{field}: {err['msg']}")
        return JSONResponse(status_code=422, content={"errors": messages})

    @app.post("/bookings")
    def create(booking: Booking):
        return booking

    r = client.post("/bookings", json={"film": "", "seats": 99})

    print(r.status_code, len(r.json()["errors"]), "errors")
    for message in r.json()["errors"]:
        print("  ", message)

    print("same information, a shape your own frontend can print directly")


def question_8():
    """Never let a traceback reach the client.
    Add a catch-all @app.exception_handler(Exception) returning a generic
    500 with no detail. Trigger it with a deliberate ZeroDivisionError.
    Use TestClient(app, raise_server_exceptions=False) or the test client
    re-raises it instead of letting the handler run."""
    app = FastAPI()
    client = TestClient(app, raise_server_exceptions=False)

    @app.exception_handler(Exception)
    def unexpected(request: Request, exc: Exception):
        return JSONResponse(status_code=500, content={
            "error": "internal_error",
            "message": "something went wrong, the team has been told",
        })

    @app.get("/boom")
    def boom():
        return 1 / 0

    r = client.get("/boom")

    print(r.status_code, r.json())

    print("the real error belongs in your logs, never in the response")


# ==========================================================================
# APIRouter
# ==========================================================================


def question_9():
    """Split one app into two files' worth of routes.
    Build two APIRouters - /api/films tagged "films" and /api/screens
    tagged "screens" - with two endpoints each. Include both in an app and
    call all four."""
    app = FastAPI()
    client = TestClient(app)

    films = APIRouter(prefix="/api/films", tags=["films"])
    screens = APIRouter(prefix="/api/screens", tags=["screens"])

    @films.get("/")
    def list_films():
        return ["Dune", "Arrival"]

    @films.get("/{name}")
    def one_film(name: str):
        return {"film": name}

    @screens.get("/")
    def list_screens():
        return [1, 2, 3]

    @screens.get("/{number}")
    def one_screen(number: int):
        return {"screen": number, "seats": 120}

    app.include_router(films)
    app.include_router(screens)

    for path in ["/api/films/", "/api/films/Dune",
                 "/api/screens/", "/api/screens/2"]:
        print(path, client.get(path).json())

    print("the prefix is written once, not on every single route")


def question_10():
    """One line that protects every route in a router.
    Make a router with a router-level dependency requiring the header
    X-Key to be "letmein", 401 otherwise. Give it two endpoints and prove
    BOTH are protected by that single line."""
    app = FastAPI()
    client = TestClient(app)

    def require_key(x_key: str = Header(default="")):
        if x_key != "letmein":
            raise HTTPException(status_code=401, detail="bad or missing X-Key")

    staff = APIRouter(prefix="/staff", tags=["staff"],
                      dependencies=[Depends(require_key)])

    @staff.get("/takings")
    def takings():
        return {"today": 4820}

    @staff.get("/rota")
    def rota():
        return {"on_shift": ["asha", "ravi"]}

    app.include_router(staff)

    good = {"X-Key": "letmein"}

    for path in ["/staff/takings", "/staff/rota"]:
        no_key = client.get(path)
        with_key = client.get(path, headers=good)
        print(f"{path:<16} no key: {no_key.status_code}   "
              f"with key: {with_key.status_code} {with_key.json()}")

    print("adding a third endpoint protects it automatically - that is")
    print("the point. A check you must remember is a check you will forget")


def question_11():
    """Two versions of the same data, living side by side.
    Build /v1/film/{name} returning a flat shape and /v2/film/{name}
    returning a nested one, as two routers. Include both and print the two
    responses together."""
    app = FastAPI()
    client = TestClient(app)

    v1 = APIRouter(prefix="/v1", tags=["v1"])
    v2 = APIRouter(prefix="/v2", tags=["v2"])

    @v1.get("/film/{name}")
    def film_v1(name: str):
        return {"name": name, "director": "Villeneuve", "year": 2021}

    @v2.get("/film/{name}")
    def film_v2(name: str):
        return {"name": name,
                "credits": {"director": "Villeneuve"},
                "release": {"year": 2021}}

    app.include_router(v1)
    app.include_router(v2)

    print("v1", client.get("/v1/film/Dune").json())
    print("v2", client.get("/v2/film/Dune").json())

    print("old clients keep working, new clients get the better shape")


def question_12():
    """FastAPI writes your documentation - give it something to write.
    Document GET /films/{name} with summary, description, response_model
    and responses={404: {"description": ...}}. Then fetch /openapi.json
    and print the summary, the tags and the documented status codes."""
    app = FastAPI()
    client = TestClient(app)

    class Film(BaseModel):
        name: str
        year: int

    @app.get(
        "/films/{name}",
        response_model=Film,
        summary="Fetch one film",
        description="Looks the film up by name. Names are case sensitive.",
        tags=["films"],
        responses={404: {"description": "No film with that name"}},
    )
    def read_film(name: str):
        if name != "Dune":
            raise HTTPException(status_code=404, detail="no such film")
        return {"name": name, "year": 2021}

    spec = client.get("/openapi.json").json()
    route = spec["paths"]["/films/{name}"]["get"]

    print("summary ", route["summary"])
    print("tags    ", route["tags"])
    print("codes   ", sorted(route["responses"].keys()))

    print("every one of those lines is also visible at /docs in a browser")


# ==========================================================================
# Three traps
# ==========================================================================


def question_13():
    """RETURNING an error is not the same as RAISING one.
    Write two endpoints for a missing film: one that RETURNS
    {"error": "not found"} and one that RAISES HTTPException(404).
    Print the status code of each. Also print status.HTTP_404_NOT_FOUND to
    show what those constants actually are."""
    app = FastAPI()
    client = TestClient(app)

    @app.get("/wrong/{name}")
    def wrong(name: str):
        return {"error": "not found"}

    @app.get("/right/{name}")
    def right(name: str):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="not found")

    print("returned", client.get("/wrong/Dune").status_code,
          client.get("/wrong/Dune").json())
    print("raised  ", client.get("/right/Dune").status_code,
          client.get("/right/Dune").json())

    print("status.HTTP_404_NOT_FOUND is just", status.HTTP_404_NOT_FOUND)
    print("the returned one says 200 OK. Every client, cache and monitor")
    print("believes it. The error is invisible to everything but a human.")


def question_14():
    """Route order bites inside a router too.
    On one router add /tickets/{ticket_id} FIRST and /tickets/latest
    after it, then call /tickets/latest. Then build a second router with
    the order swapped and call it again. Print both results."""
    app = FastAPI()
    client = TestClient(app)

    bad = APIRouter(prefix="/bad")
    good = APIRouter(prefix="/good")

    @bad.get("/tickets/{ticket_id}")
    def bad_one(ticket_id: int):
        return {"ticket_id": ticket_id}

    @bad.get("/tickets/latest")
    def bad_latest():
        return {"latest": 42}

    @good.get("/tickets/latest")
    def good_latest():
        return {"latest": 42}

    @good.get("/tickets/{ticket_id}")
    def good_one(ticket_id: int):
        return {"ticket_id": ticket_id}

    app.include_router(bad)
    app.include_router(good)

    r = client.get("/bad/tickets/latest")
    print("bad ", r.status_code, r.json())
    print("good", client.get("/good/tickets/latest").json())

    print("matching is top to bottom, first match wins. /{ticket_id}")
    print("matched 'latest' first and then failed to parse it as an int.")


def question_15():
    """A handler registered too late is silently ignored.
    Build an app, make ONE request to it, and only THEN register an
    @app.exception_handler. Trigger the error and show the handler did not
    run. Then do the same on a fresh app with the handler registered
    first, and show it does."""
    class NoSuchScreen(Exception):
        pass

    def handler(request: Request, exc: NoSuchScreen):
        return JSONResponse(status_code=404, content={"error": "no screen"})

    # --- too late ---
    late_app = FastAPI()
    late_client = TestClient(late_app, raise_server_exceptions=False)

    @late_app.get("/ping")
    def late_ping():
        return {"ok": True}

    @late_app.get("/screens/{n}")
    def late_screens(n: int):
        raise NoSuchScreen()

    late_client.get("/ping")                     # the stack freezes here
    late_app.add_exception_handler(NoSuchScreen, handler)
    print("registered late ", late_client.get("/screens/9").status_code)

    # --- in time ---
    early_app = FastAPI()
    early_app.add_exception_handler(NoSuchScreen, handler)

    @early_app.get("/screens/{n}")
    def early_screens(n: int):
        raise NoSuchScreen()

    early_client = TestClient(early_app, raise_server_exceptions=False)
    r = early_client.get("/screens/9")
    print("registered first", r.status_code, r.json())

    print("an app builds its handler stack on the FIRST request and keeps")
    print("it. Register every handler before anything calls the app.")


# ==========================================================================
# RUNNER
# ==========================================================================

QUESTIONS = [question_1, question_2, question_3, question_4, question_5,
             question_6, question_7, question_8, question_9, question_10,
             question_11, question_12, question_13, question_14, question_15]


def run_questions():
    print()
    print("=" * 74)
    print("03 ERRORS AND ROUTING - EXTRA PRACTICE QUESTIONS (ANSWERED)")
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
