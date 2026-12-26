"""
06 - AUTH : EXTRA PRACTICE QUESTIONS (ANSWERED)

Not the lesson exercises. lesson.py uses a book API and practice.py is
a document vault; this file is an airline booking system, so the ideas
repeat but the code does not.

    Q1-Q4    401 vs 403, hashing, never storing a password, API keys
    Q5-Q8    HTTP Basic, what is inside a JWT, tampering, expiry
    Q9-Q12   the password flow, layered dependencies, scopes, ownership
    Q13-Q15  three traps that cost people hours

Every question is answered. The question is the docstring, the answer is
the code under it.

    1. Run it:  python3 practice_questions.py
    2. Read the output, then read the code that produced it.
    3. Change something and run it again. Break it on purpose.

EVERY QUESTION BUILDS ITS OWN APP

    Each question makes its own FastAPI app and its own TestClient, so
    a scope or a dependency added in one question cannot quietly change
    the answer to another.

Run me:   python3 practice_questions.py
"""

# pyright: reportArgumentType=false
# pyright: reportCallIssue=false
# pyright: reportOptionalMemberAccess=false

import base64
import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Security, status
from fastapi.security import (APIKeyHeader, HTTPBasic, HTTPBasicCredentials,
                              OAuth2PasswordBearer, OAuth2PasswordRequestForm,
                              SecurityScopes)
from fastapi.testclient import TestClient
from jose import JWTError, jwt
from pydantic import BaseModel
from typing_extensions import Annotated

SECRET_KEY = "skyhop-secret-from-the-environment"
ALGORITHM = "HS256"


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    if salt is None:
        salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)
    return f"pbkdf2_sha256${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, salt_hex, _ = stored.split("$")
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    return hmac.compare_digest(
        hash_password(password, bytes.fromhex(salt_hex)), stored)


class Passenger(BaseModel):
    username: str
    email: str
    disabled: bool = False
    scopes: List[str] = []


class PassengerInDB(Passenger):
    hashed_password: str


PASSENGERS: Dict[str, dict] = {
    "ana": {"username": "ana", "email": "ana@skyhop.test", "disabled": False,
            "scopes": ["flights:read", "bookings:write"],
            "hashed_password": hash_password("ana-secret")},
    "raj": {"username": "raj", "email": "raj@skyhop.test", "disabled": False,
            "scopes": ["flights:read"],
            "hashed_password": hash_password("raj-secret")},
    "crew": {"username": "crew", "email": "crew@skyhop.test", "disabled": False,
             "scopes": ["flights:read", "bookings:write", "crew"],
             "hashed_password": hash_password("crew-secret")},
    "lapsed": {"username": "lapsed", "email": "lapsed@skyhop.test",
               "disabled": True, "scopes": ["flights:read"],
               "hashed_password": hash_password("lapsed-secret")},
}

BOOKINGS = {
    "SKY101": {"ref": "SKY101", "passenger": "ana", "route": "LHR-JFK",
               "seat": "14A"},
    "SKY202": {"ref": "SKY202", "passenger": "raj", "route": "LHR-DEL",
               "seat": "22C"},
}


def get_passenger(username: str) -> Optional[PassengerInDB]:
    record = PASSENGERS.get(username)
    return PassengerInDB(**record) if record else None


def authenticate(username: str, password: str) -> Optional[PassengerInDB]:
    passenger = get_passenger(username)
    if passenger is None:
        hash_password(password)
        return None
    if not verify_password(password, passenger.hashed_password):
        return None
    return passenger


def make_token(username: str, scopes: Optional[List[str]] = None,
               minutes: int = 30, token_type: str = "access",
               secret: str = SECRET_KEY) -> str:
    now = datetime.utcnow()
    return jwt.encode({"sub": username, "scopes": scopes or [],
                       "type": token_type, "iat": now,
                       "exp": now + timedelta(minutes=minutes)},
                      secret, algorithm=ALGORITHM)


def bearer(token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def read_segment(segment: str) -> dict:
    padded = segment + "=" * (-len(segment) % 4)
    return json.loads(base64.urlsafe_b64decode(padded))


def show(response, label=""):
    try:
        body = json.dumps(response.json())
    except Exception:
        body = response.text[:60]
    print(f"   {label:<30}{response.status_code}  {body[:86]}")


# ==========================================================================
# The two questions, and passwords
# ==========================================================================


def question_1():
    """401 and 403 answer different questions.
    Build one endpoint that can fail either way and show both, then say
    which one means "log in again"."""
    app = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")

    def crew_only(token: Annotated[str, Depends(scheme)]) -> str:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "Could not validate credentials")
        if "crew" not in payload.get("scopes", []):
            raise HTTPException(status.HTTP_403_FORBIDDEN,
                                "Crew members only")
        return payload["sub"]

    @app.get("/manifest")
    def manifest(user: Annotated[str, Depends(crew_only)]):
        return {"manifest": ["ana", "raj"], "read_by": user}

    client = TestClient(app)
    show(client.get("/manifest"), "no token")
    show(client.get("/manifest", headers=bearer("rubbish")), "broken token")
    show(client.get("/manifest",
                    headers=bearer(make_token("ana", ["flights:read"]))),
         "valid token, no crew scope")
    show(client.get("/manifest",
                    headers=bearer(make_token("crew", ["crew"]))), "crew")

    print("   401 means 'I do not know who you are' - logging in again helps.")
    print("   403 means 'I know exactly who you are and the answer is no' -")
    print("   logging in again changes nothing. Sending 401 there makes a")
    print("   frontend bounce the user to the login page forever.")


def question_2():
    """A password hash must be slow and salted.
    Hash the same password twice, show the results differ, time a
    verification, and compare the cost with a bare sha256."""
    first = hash_password("sunflower")
    second = hash_password("sunflower")
    print(f"   first                         {first[:44]}...")
    print(f"   second                        {second[:44]}...")
    print(f"   identical?                    {first == second}")

    start = time.perf_counter()
    ok = verify_password("sunflower", first)
    slow = time.perf_counter() - start

    start = time.perf_counter()
    hashlib.sha256(b"sunflower").hexdigest()
    fast = time.perf_counter() - start

    print(f"   verify correct                {ok}")
    print(f"   verify wrong                  {verify_password('x', first)}")
    print(f"   pbkdf2 (100k rounds)          {slow * 1000:.1f} ms")
    print(f"   bare sha256                   {fast * 1000:.4f} ms")
    print(f"   sha256 is about {slow / max(fast, 1e-9):,.0f}x faster")
    print("   That speed is the whole problem. An attacker with your table")
    print("   runs the same function - fast means billions of guesses a")
    print("   second. Slowness is the feature you are paying for.")


def question_3():
    """A hash must never reach the client either.
    Return a full database record from an endpoint declared with
    response_model=Passenger and show what the client actually gets."""
    app = FastAPI()

    @app.get("/careless", response_model=Passenger)
    def careless():
        return get_passenger("ana")

    @app.get("/really-careless")
    def really_careless():
        return get_passenger("ana").model_dump()

    client = TestClient(app)
    print("   the handler returned a PassengerInDB with the hash in it")
    print(f"   response_model=Passenger      {client.get('/careless').json()}")
    print("   no response_model             "
          f"{sorted(client.get('/really-careless').json())}")
    print("   The first one is filtered to the Passenger fields, so the hash")
    print("   cannot leak even by accident. The second returns everything.")
    print("   This is why the hash lives on PassengerInDB and nowhere else.")


def question_4():
    """An API key is the simplest scheme there is.
    Protect an endpoint with APIKeyHeader, map two keys to service
    names, and say when a key is the right answer and when it is not."""
    app = FastAPI()
    header = APIKeyHeader(name="X-API-Key", auto_error=False)
    KEYS = {"sky-report-11": "reporting", "sky-ops-22": "ops-dashboard"}

    def service(key: Annotated[Optional[str], Depends(header)]) -> str:
        if key is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "X-API-Key header required")
        name = KEYS.get(key)
        if name is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
        return name

    @app.get("/stats")
    def stats(name: Annotated[str, Depends(service)]):
        return {"service": name, "bookings": len(BOOKINGS)}

    client = TestClient(app)
    show(client.get("/stats"), "no key")
    show(client.get("/stats", headers={"X-API-Key": "guess"}), "wrong key")
    show(client.get("/stats", headers={"X-API-Key": "sky-ops-22"}), "real key")

    print("   auto_error=False gave us None instead of FastAPI's own 401, so")
    print("   we could write our own message. Keys are right for machines:")
    print("   no expiry, no claims, and revoking one means a lookup on every")
    print("   request. For humans, use tokens.")


# ==========================================================================
# Tokens
# ==========================================================================


def question_5():
    """HTTP Basic sends the password every single time.
    Protect an endpoint with HTTPBasic, then decode the header the
    client sent and say why this scheme is a poor choice."""
    app = FastAPI()
    basic = HTTPBasic()

    def basic_user(creds: Annotated[HTTPBasicCredentials, Depends(basic)]) -> str:
        passenger = authenticate(creds.username, creds.password)
        if passenger is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "Incorrect username or password",
                                headers={"WWW-Authenticate": "Basic"})
        return passenger.username

    @app.get("/whoami")
    def whoami(username: Annotated[str, Depends(basic_user)]):
        return {"username": username}

    client = TestClient(app)
    show(client.get("/whoami"), "no credentials")
    show(client.get("/whoami", auth=("ana", "wrong")), "wrong password")
    show(client.get("/whoami", auth=("ana", "ana-secret")), "correct")

    sent = base64.b64encode(b"ana:ana-secret").decode()
    print(f"   header sent                   Authorization: Basic {sent}")
    print(f"   anyone can undo that          {base64.b64decode(sent).decode()!r}")
    print("   base64 is ENCODING, not encryption. The password rides along")
    print("   on every request, with no expiry and no way to log out.")


def question_6():
    """A JWT is readable by anyone holding it.
    Build a token, split it into its three parts, decode the payload
    WITHOUT the secret, and say what the signature actually proves."""
    token = make_token("ana", ["flights:read", "bookings:write"])
    head, payload, signature = token.split(".")

    print(f"   token                         {token[:44]}...")
    print(f"   part 1, header                {read_segment(head)}")
    print(f"   part 2, payload               {read_segment(payload)}")
    print(f"   part 3, signature             {signature[:28]}... (a MAC)")
    print("   Note what was NOT needed to read the payload: the secret.")
    print("   Signed is not encrypted. The signature proves the token has")
    print("   not been changed; it hides nothing. Never put a password, a")
    print("   card number or anything private in a JWT.")
    print("   Standard claims: sub who, exp expiry, iat issued at,")
    print("   iss issuer, aud audience, jti token id.")


def question_7():
    """The signature is what stops forgery.
    Take a real token, swap its payload for one claiming crew access,
    reuse the signature, and show the result. Then try the wrong key."""
    honest = make_token("raj", ["flights:read"])
    head, payload, signature = honest.split(".")

    forged_payload = base64.urlsafe_b64encode(
        json.dumps({"sub": "raj", "scopes": ["crew"], "type": "access",
                    "exp": 9999999999}).encode()).decode().rstrip("=")
    forged = f"{head}.{forged_payload}.{signature}"

    print(f"   raj's real scopes             {read_segment(payload)['scopes']}")
    print(f"   what he forged                {read_segment(forged_payload)['scopes']}")
    try:
        jwt.decode(forged, SECRET_KEY, algorithms=[ALGORITHM])
        print("   decoding the forgery          ACCEPTED - should never happen")
    except JWTError as exc:
        print(f"   decoding the forgery          {type(exc).__name__}: {exc}")

    other_key = make_token("raj", ["crew"], secret="raj-made-this-up")
    try:
        jwt.decode(other_key, SECRET_KEY, algorithms=[ALGORITHM])
        print("   token signed by raj           ACCEPTED - should never happen")
    except JWTError as exc:
        print(f"   token signed by raj           {type(exc).__name__}: {exc}")

    print("   The signature covers header AND payload. Editing either breaks")
    print("   it, and raj cannot make a new one without the server's secret.")
    print("   Which is why that secret belongs in an environment variable,")
    print("   never in source control.")


def question_8():
    """Expiry is checked for you, but only if you set it.
    Decode a fresh token, one that expired a minute ago, and one with no
    exp claim at all."""
    fresh = make_token("ana", ["flights:read"], minutes=30)
    expired = make_token("ana", ["flights:read"], minutes=-1)

    print(f"   fresh                         {jwt.decode(fresh, SECRET_KEY, algorithms=[ALGORITHM])['sub']}"
          f"  ok")
    try:
        jwt.decode(expired, SECRET_KEY, algorithms=[ALGORITHM])
        print("   expired                       ACCEPTED - should never happen")
    except JWTError as exc:
        print(f"   expired                       {type(exc).__name__}: {exc}")

    print("   You wrote no expiry check - jwt.decode does it from the exp")
    print("   claim. ExpiredSignatureError subclasses JWTError, so a single")
    print("   `except JWTError` catches a bad signature and a stale token")
    print("   alike. See question 15 for what happens with no exp at all.")


# ==========================================================================
# The flow, layering, scopes and ownership
# ==========================================================================


def question_9():
    """The OAuth2 password flow, start to finish.
    Build POST /token and a protected GET /bookings, then walk a client
    through login and a protected call. Send the form the right way."""
    app = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")

    @app.post("/token")
    def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
        passenger = authenticate(form.username, form.password)
        if passenger is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "Incorrect username or password",
                                headers={"WWW-Authenticate": "Bearer"})
        return {"access_token": make_token(passenger.username,
                                           passenger.scopes),
                "token_type": "bearer"}

    def current(token: Annotated[str, Depends(scheme)]) -> str:
        try:
            return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])["sub"]
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "Could not validate credentials")

    @app.get("/bookings")
    def my_bookings(username: Annotated[str, Depends(current)]):
        return [b for b in BOOKINGS.values() if b["passenger"] == username]

    client = TestClient(app)
    show(client.post("/token", data={"username": "ana", "password": "nope"}),
         "login, wrong password")
    show(client.post("/token", json={"username": "ana",
                                     "password": "ana-secret"}),
         "login sent as json=")

    response = client.post("/token", data={"username": "ana",
                                           "password": "ana-secret"})
    show(response, "login sent as data=")
    token = response.json()["access_token"]

    show(client.get("/bookings"), "no token")
    show(client.get("/bookings", headers=bearer(token)), "with the token")

    print("   OAuth2PasswordRequestForm reads a FORM body, which is what the")
    print("   spec and /docs send - so json= is a 422 even with the right")
    print("   password. The password crosses the wire exactly once; after")
    print("   that it is tokens all the way.")


def question_10():
    """Dependencies layer, and each layer owns one failure.
    Chain token -> passenger -> active passenger, and show which layer
    answers for a bad token and which for a disabled account."""
    app = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")
    trace = []

    def decode_token(token: Annotated[str, Depends(scheme)]) -> dict:
        trace.append("decode_token")
        try:
            return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")

    def current(payload: Annotated[dict, Depends(decode_token)]) -> PassengerInDB:
        trace.append("current")
        passenger = get_passenger(payload.get("sub", ""))
        if passenger is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown user")
        return passenger

    def active(p: Annotated[PassengerInDB, Depends(current)]) -> PassengerInDB:
        trace.append("active")
        if p.disabled:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Account suspended")
        return p

    @app.get("/me")
    def me(p: Annotated[PassengerInDB, Depends(active)]):
        trace.append("handler")
        return {"username": p.username}

    client = TestClient(app)
    for label, token in [("good token, active", make_token("ana")),
                         ("good token, suspended", make_token("lapsed")),
                         ("unknown user", make_token("ghost")),
                         ("broken token", "rubbish")]:
        del trace[:]
        response = client.get("/me", headers=bearer(token))
        print(f"   {label:<24}{response.status_code}  "
              f"{str(response.json())[:30]:<32}{trace}")

    print("   Each layer stops the chain where its own check fails, so the")
    print("   handler only ever runs for a real, active passenger. Note the")
    print("   suspended account is 403, not 401 - we know who lapsed is.")


def question_11():
    """One dependency can enforce every scope combination.
    Use SecurityScopes to guard three endpoints with different
    requirements, and run three passengers against all of them."""
    app = FastAPI()
    scheme = OAuth2PasswordBearer(
        tokenUrl="token",
        scopes={"flights:read": "See flights",
                "bookings:write": "Make bookings", "crew": "Crew tools"})

    def guard(security_scopes: SecurityScopes,
              token: Annotated[str, Depends(scheme)]) -> str:
        want = (f'Bearer scope="{security_scopes.scope_str}"'
                if security_scopes.scopes else "Bearer")
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token",
                                headers={"WWW-Authenticate": want})
        granted = payload.get("scopes", [])
        for required in security_scopes.scopes:
            if required not in granted:
                raise HTTPException(status.HTTP_403_FORBIDDEN,
                                    f"needs {required!r}",
                                    headers={"WWW-Authenticate": want})
        return payload["sub"]

    @app.get("/flights")
    def flights(u=Security(guard, scopes=["flights:read"])):
        return {"flights": ["SH100"], "by": u}

    @app.post("/bookings")
    def book(u=Security(guard, scopes=["bookings:write"])):
        return {"booked_by": u}

    @app.get("/crew/manifest")
    def manifest(u=Security(guard, scopes=["flights:read", "crew"])):
        return {"by": u}

    client = TestClient(app)
    print(f"   {'':<22}{'/flights':<12}{'/bookings':<12}{'/crew/manifest'}")
    for name in ("raj", "ana", "crew"):
        scopes = PASSENGERS[name]["scopes"]
        h = bearer(make_token(name, scopes))
        print(f"   {name + ' ' + str(len(scopes)) + ' scopes':<22}"
              f"{client.get('/flights', headers=h).status_code:<12}"
              f"{client.post('/bookings', headers=h).status_code:<12}"
              f"{client.get('/crew/manifest', headers=h).status_code}")

    show(client.get("/crew/manifest", headers=bearer(make_token("ana", ["crew"]))),
         "ana with crew but no read")
    print("   The last row needs BOTH scopes and ana was given only one, so")
    print("   she is refused. Every refusal here is 403: the tokens are all")
    print("   valid and correctly signed, they just lack the permission.")


def question_12():
    """Being logged in is not the same as being allowed.
    Write GET /bookings/{ref} that answers 404 for a missing booking,
    403 for someone else's, and the booking for your own."""
    app = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")

    def current(token: Annotated[str, Depends(scheme)]) -> str:
        try:
            return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])["sub"]
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")

    @app.get("/bookings/{ref}")
    def get_booking(ref: str, username: Annotated[str, Depends(current)]):
        booking = BOOKINGS.get(ref)
        if booking is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "No such booking")
        if booking["passenger"] != username:
            raise HTTPException(status.HTTP_403_FORBIDDEN,
                                "That booking is not yours")
        return booking

    client = TestClient(app)
    h = bearer(make_token("ana", ["flights:read"]))
    show(client.get("/bookings/SKY101", headers=h), "ana's own booking")
    show(client.get("/bookings/SKY202", headers=h), "raj's booking")
    show(client.get("/bookings/SKY999", headers=h), "no such booking")
    show(client.get("/bookings/SKY101"), "no token")

    print("   ana's token is perfect and she still may not read SKY202. No")
    print("   scope, role or token check catches this - only comparing the")
    print("   row's owner to the caller does. Miss it and anyone can walk")
    print("   the ids. It is the most common real hole in shipped APIs.")


# ==========================================================================
# Three traps
# ==========================================================================


def question_13():
    """TRAP. Why did my requested scopes arrive empty?
    Post the login form with the field named `scopes`, then named
    `scope`, and compare what the endpoint received."""
    app = FastAPI()

    @app.post("/token")
    def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
        return {"username": form.username, "scopes": form.scopes}

    client = TestClient(app)
    for field in ("scopes", "scope"):
        body = client.post("/token", data={"username": "ana",
                                           "password": "ana-secret",
                                           field: "flights:read crew"}).json()
        print(f"   sent {field:<25}{body}")

    print("   The OAuth2 form field is `scope`, SINGULAR, and it is one")
    print("   space-separated string. The attribute you read is `scopes`,")
    print("   PLURAL, and it is a list - FastAPI splits it for you.")
    print("   Send `scopes=` and you get an empty list with NO error at all.")
    print("   Every token then comes out with no permissions and you go")
    print("   hunting through your scope checks, which are all fine.")


def question_14():
    """TRAP. The one-word typo that disables every scope check.
    Guard one endpoint with Security(guard, scopes=[...]) and an
    identical one with Depends(guard). Attack both with a read-only
    token."""
    app = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")
    seen = []

    def guard(security_scopes: SecurityScopes,
              token: Annotated[str, Depends(scheme)]) -> str:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        seen.append(list(security_scopes.scopes))
        for required in security_scopes.scopes:
            if required not in payload.get("scopes", []):
                raise HTTPException(status.HTTP_403_FORBIDDEN,
                                    f"needs {required!r}")
        return payload["sub"]

    @app.delete("/flights/correct")
    def correct(u=Security(guard, scopes=["crew"])):
        return {"cancelled_by": u}

    @app.delete("/flights/typo")
    def typo(u=Depends(guard)):
        return {"cancelled_by": u}

    client = TestClient(app)
    h = bearer(make_token("raj", ["flights:read"]))

    del seen[:]
    show(client.delete("/flights/correct", headers=h), "Security(.., scopes=['crew'])")
    print(f"   the guard was asked for       {seen}")

    del seen[:]
    show(client.delete("/flights/typo", headers=h), "Depends(guard)")
    print(f"   the guard was asked for       {seen}")

    print("   raj holds a read-only token and he just cancelled a flight,")
    print("   with a 200. Depends() passes NO scopes, so security_scopes is")
    print("   empty, the loop never runs and the check silently passes.")
    print("   Nothing warns you. The guard is still called, still imported,")
    print("   still looks right in review. Scope checks need Security().")


def question_15():
    """TRAP. The token that lives forever.
    Decode a token with no exp claim, and one issued in 2020, and say
    what jwt.decode does about them."""
    eternal = jwt.encode({"sub": "ana", "scopes": ["crew"]},
                         SECRET_KEY, algorithm=ALGORITHM)
    ancient = jwt.encode({"sub": "ana", "scopes": ["crew"],
                          "iat": datetime(2020, 1, 1)},
                         SECRET_KEY, algorithm=ALGORITHM)

    print(f"   has an exp claim?             "
          f"{'exp' in jwt.get_unverified_claims(eternal)}")
    print(f"   no exp, decoded               "
          f"{jwt.decode(eternal, SECRET_KEY, algorithms=[ALGORITHM])}")
    print(f"   issued 2020, decoded          "
          f"{jwt.decode(ancient, SECRET_KEY, algorithms=[ALGORITHM])}")

    app = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")

    @app.get("/crew/manifest")
    def manifest(token: Annotated[str, Depends(scheme)]):
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return {"by": payload["sub"], "scopes": payload["scopes"]}

    show(TestClient(app).get("/crew/manifest", headers=bearer(eternal)),
         "using the eternal token")

    print("   jwt.decode checks exp only when exp is there. Leave it out and")
    print("   the token is valid until you rotate the secret - which logs")
    print("   every user out at once, so in practice nobody does it.")
    print("   A leaked token like this is a permanent back door. Always set")
    print("   exp, and keep access tokens to minutes rather than days.")


# ==========================================================================
# RUNNER
# ==========================================================================

QUESTIONS = [question_1, question_2, question_3, question_4, question_5,
             question_6, question_7, question_8, question_9, question_10,
             question_11, question_12, question_13, question_14, question_15]


def run_questions():
    print()
    print("=" * 74)
    print("06 AUTH - EXTRA PRACTICE QUESTIONS (ANSWERED)")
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
