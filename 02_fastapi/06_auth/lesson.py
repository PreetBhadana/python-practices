"""
06 - AUTHENTICATION AND AUTHORISATION

Who are you (authentication), and what may you do (authorisation).

A warning worth reading before the code: this file teaches the MECHANICS
correctly, but uses stdlib hashlib for password hashing because passlib
is not installed here. For anything real use bcrypt or argon2 - the
reason is explained in section 2, and it is not a small detail.

Everything else - the OAuth2 flow, JWT structure, scopes, token
expiry - is exactly what you would ship.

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


import base64
import hashlib
import hmac
import json
import secrets
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from fastapi import (Depends, FastAPI, HTTPException, Request, Security,
                     status)
from fastapi.security import (APIKeyHeader, HTTPBasic, HTTPBasicCredentials,
                              OAuth2PasswordBearer, OAuth2PasswordRequestForm,
                              SecurityScopes)
from fastapi.testclient import TestClient
from jose import JWTError, jwt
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
    print(f"  {label:<34}{response.status_code}  {body[:90]}")


# ==========================================================================
# LESSON
# ==========================================================================

heading("1. Authentication vs authorisation")

print("""
  AUTHENTICATION  "who are you?"        -> 401 when it fails
  AUTHORISATION   "may you do this?"    -> 403 when it fails

  They are separate steps and separate failures. A valid token that
  lacks permission is 403, not 401. Returning 401 there tells the client
  to log in again, which will not help and is a confusing user
  experience.""")


heading("2. Password hashing - the part people get wrong")

# NEVER store a password. Store a hash, salted, from a SLOW algorithm.

def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    """PBKDF2 from the standard library.

    REAL PROJECTS SHOULD USE bcrypt OR argon2:
        pip install "passlib[bcrypt]"
        from passlib.context import CryptContext
        pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
        pwd.hash(password)  /  pwd.verify(plain, hashed)

    PBKDF2 is genuinely acceptable and is what Django used for years -
    but bcrypt and argon2 are deliberately memory-hard, which makes them
    far more expensive to attack with a GPU.
    """
    if salt is None:
        salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return f"pbkdf2_sha256${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, salt_hex, _ = stored.split("$")
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    # compare_digest, not == : a constant-time comparison, so an attacker
    # cannot learn the hash one byte at a time from response timings.
    return hmac.compare_digest(hash_password(password, bytes.fromhex(salt_hex)),
                               stored)


stored_hash = hash_password("correct-horse-battery-staple")
print(f"  stored:          {stored_hash[:52]}...")
print(f"  correct password {verify_password('correct-horse-battery-staple', stored_hash)}")
print(f"  wrong password   {verify_password('hunter2', stored_hash)}")
print(f"  same password,   {hash_password('x')[:28]}...")
print(f"  different salt:  {hash_password('x')[:28]}...")

print("""
  Three rules, no exceptions:
    1. Never store or log a plaintext password.
    2. Use a slow, salted hash (bcrypt, argon2, scrypt, PBKDF2).
       NOT md5, NOT sha256 on its own - those are fast by design, which
       is exactly wrong here.
    3. Compare with hmac.compare_digest, never ==.

  The random salt is why the same password hashes differently each time.
  It defeats rainbow tables and stops you seeing which users share a
  password.""")


heading("3. A fake user database")


class User(BaseModel):
    username: str
    email: str
    full_name: str
    disabled: bool = False
    scopes: List[str] = []


class UserInDB(User):
    """Note the separation: UserInDB has the hash, User does not. Only
    User is ever returned from an endpoint - see file 02 on input and
    output models."""
    hashed_password: str


FAKE_USERS: Dict[str, dict] = {
    "ada": {
        "username": "ada", "email": "ada@example.com",
        "full_name": "Ada Lovelace", "disabled": False,
        "scopes": ["books:read", "books:write"],
        "hashed_password": hash_password("ada-secret"),
    },
    "bob": {
        "username": "bob", "email": "bob@example.com",
        "full_name": "Bob Smith", "disabled": False,
        "scopes": ["books:read"],
        "hashed_password": hash_password("bob-secret"),
    },
    "admin": {
        "username": "admin", "email": "admin@example.com",
        "full_name": "The Admin", "disabled": False,
        "scopes": ["books:read", "books:write", "admin"],
        "hashed_password": hash_password("admin-secret"),
    },
    "zoe": {
        "username": "zoe", "email": "zoe@example.com",
        "full_name": "Zoe Disabled", "disabled": True, "scopes": [],
        "hashed_password": hash_password("zoe-secret"),
    },
}


def get_user(username: str) -> Optional[UserInDB]:
    record = FAKE_USERS.get(username)
    return UserInDB(**record) if record else None


def authenticate_user(username: str, password: str) -> Optional[UserInDB]:
    user = get_user(username)
    if user is None:
        # Hash anyway, so a missing username takes the same time as a
        # wrong password. Otherwise timing reveals which users exist.
        hash_password(password)
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


print(f"  authenticate ada/ada-secret:   {authenticate_user('ada', 'ada-secret') is not None}")
print(f"  authenticate ada/wrong:        {authenticate_user('ada', 'wrong') is not None}")
print(f"  authenticate nobody/x:         {authenticate_user('nobody', 'x') is not None}")


heading("4. The simplest scheme: an API key header")

key_app = FastAPI()
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

API_KEYS = {"key-ada": "ada", "key-bob": "bob"}


def user_from_api_key(key: Annotated[Optional[str], Depends(api_key_header)]) -> str:
    if key is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            "X-API-Key header required")
    username = API_KEYS.get(key)
    if username is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
    return username


@key_app.get("/profile")
def api_key_profile(username: Annotated[str, Depends(user_from_api_key)]):
    return {"username": username}


key_client = TestClient(key_app)
show(key_client.get("/profile"), "no key")
show(key_client.get("/profile", headers={"X-API-Key": "nope"}), "bad key")
show(key_client.get("/profile", headers={"X-API-Key": "key-ada"}), "good key")

print("""
  Good for: service-to-service calls, internal tooling, webhooks.
  Bad for: end users - keys do not expire, cannot carry claims, and
  cannot be revoked without a database lookup on every request.""")


heading("5. HTTP Basic - and why not to use it")

basic_app = FastAPI()
basic = HTTPBasic()


def basic_user(credentials: Annotated[HTTPBasicCredentials, Depends(basic)]) -> str:
    user = authenticate_user(credentials.username, credentials.password)
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Incorrect username or password",
            headers={"WWW-Authenticate": "Basic"})
    return user.username


@basic_app.get("/whoami")
def whoami(username: Annotated[str, Depends(basic_user)]):
    return {"username": username}


basic_client = TestClient(basic_app)
show(basic_client.get("/whoami"), "no credentials")
show(basic_client.get("/whoami", auth=("ada", "wrong")), "wrong password")
show(basic_client.get("/whoami", auth=("ada", "ada-secret")), "correct")

encoded = base64.b64encode(b"ada:ada-secret").decode()
print(f"  the header sent: Authorization: Basic {encoded}")
print(f"  base64 is ENCODING, not encryption: "
      f"{base64.b64decode(encoded).decode()!r}")

print("""
  Basic auth sends the password on EVERY request, merely base64-encoded.
  Over plain HTTP that is the same as sending it in clear text. Even
  over HTTPS there is no expiry and no logout. Use tokens instead.""")


heading("6. JWT - what is actually inside a token")

SECRET_KEY = "a-secret-you-would-read-from-the-environment"
ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 30


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    claims = data.copy()
    expire = datetime.utcnow() + (expires_delta or
                                  timedelta(minutes=ACCESS_TOKEN_MINUTES))
    claims.update({"exp": expire, "iat": datetime.utcnow()})
    return jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM)


token = create_access_token({"sub": "ada", "scopes": ["books:read"]})
print(f"  token: {token[:60]}...")

header_b64, payload_b64, signature_b64 = token.split(".")


def b64_decode(segment: str) -> dict:
    padded = segment + "=" * (-len(segment) % 4)
    return json.loads(base64.urlsafe_b64decode(padded))


print(f"  header:    {b64_decode(header_b64)}")
print(f"  payload:   {b64_decode(payload_b64)}")
print(f"  signature: {signature_b64[:30]}... (not decodable - it is a MAC)")

print("""
  A JWT is three base64 segments joined by dots: header.payload.signature

  THE PAYLOAD IS NOT ENCRYPTED. Anyone holding the token can read it -
  paste one into jwt.io and see. The signature proves it has not been
  TAMPERED with; it does not hide anything.

  So: never put a password, a card number or anything private in a JWT.

  Standard claims:
      sub  subject (who)     exp  expiry      iat  issued at
      iss  issuer            aud  audience    jti  token id""")

# Tampering is detected:
tampered = header_b64 + "." + base64.urlsafe_b64encode(
    json.dumps({"sub": "admin", "exp": 9999999999}).encode()
).decode().rstrip("=") + "." + signature_b64

try:
    jwt.decode(tampered, SECRET_KEY, algorithms=[ALGORITHM])
    print("  tampered token ACCEPTED - this should not happen")
except JWTError as e:
    print(f"  tampered token rejected: {type(e).__name__}")

# Expiry is checked for you:
expired = create_access_token({"sub": "ada"}, timedelta(minutes=-5))
try:
    jwt.decode(expired, SECRET_KEY, algorithms=[ALGORITHM])
except JWTError as e:
    print(f"  expired token rejected:  {type(e).__name__}")


heading("7. The OAuth2 password flow, end to end")

app = FastAPI(title="Auth API")
client = TestClient(app)

# tokenUrl tells /docs where to get a token, which makes the
# "Authorize" button work in the interactive documentation.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


@app.post("/token", response_model=Token, tags=["auth"])
def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()]):
    """OAuth2PasswordRequestForm reads a FORM body (not JSON) with the
    fields username, password and optionally scope. That is what the
    OAuth2 spec requires, and what /docs sends."""
    user = authenticate_user(form_data.username, form_data.password)
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.disabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is disabled")

    # Only grant scopes the user actually has.
    requested = form_data.scopes or user.scopes
    granted = [s for s in requested if s in user.scopes]

    return Token(access_token=create_access_token(
        {"sub": user.username, "scopes": granted}))


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]) -> User:
    credentials_error = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise credentials_error

    username = payload.get("sub")
    if username is None:
        raise credentials_error

    user = get_user(username)
    if user is None:
        raise credentials_error
    return User(**user.model_dump(exclude={"hashed_password"}))


def get_active_user(user: Annotated[User, Depends(get_current_user)]) -> User:
    """Layered on top - authentication, then a state check."""
    if user.disabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Inactive user")
    return user


CurrentUser = Annotated[User, Depends(get_active_user)]


@app.get("/users/me", response_model=User, tags=["users"])
def read_me(user: CurrentUser):
    return user


@app.get("/books", tags=["books"])
def list_books(user: CurrentUser):
    return {"books": ["Dune", "Neuromancer"], "requested_by": user.username}


# --- walk the flow --------------------------------------------------------
show(client.post("/token", data={"username": "ada", "password": "wrong"}),
     "login, wrong password")
show(client.post("/token", data={"username": "zoe", "password": "zoe-secret"}),
     "login, disabled account")

response = client.post("/token", data={"username": "ada",
                                       "password": "ada-secret"})
show(response, "login, correct")
access_token = response.json()["access_token"]

show(client.get("/users/me"), "no token")
show(client.get("/users/me", headers={"Authorization": "Bearer not-a-token"}),
     "garbage token")
show(client.get("/users/me", headers={"Authorization": f"Bearer {access_token}"}),
     "valid token")
show(client.get("/books", headers={"Authorization": f"Bearer {access_token}"}),
     "protected resource")

print("""
  The flow:
    1. POST /token with a username and password  -> an access token
    2. Send `Authorization: Bearer <token>` on every later request
    3. get_current_user decodes it and loads the user
    4. Endpoints just declare `user: CurrentUser`

  The password crosses the wire exactly once.""")


heading("8. Scopes - fine-grained permissions")

scoped_oauth2 = OAuth2PasswordBearer(
    tokenUrl="token",
    scopes={"books:read": "Read books",
            "books:write": "Create and edit books",
            "admin": "Administrative access"},
)


def user_with_scopes(security_scopes: SecurityScopes,
                     token: Annotated[str, Depends(scoped_oauth2)]) -> User:
    """SecurityScopes carries whatever the ENDPOINT required, so one
    dependency can enforce any combination."""
    authenticate_value = (f'Bearer scope="{security_scopes.scope_str}"'
                          if security_scopes.scopes else "Bearer")
    credentials_error = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Could not validate credentials",
        headers={"WWW-Authenticate": authenticate_value})

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise credentials_error

    username = payload.get("sub")
    user = get_user(username) if username else None
    if user is None:
        raise credentials_error

    token_scopes = payload.get("scopes", [])
    for required in security_scopes.scopes:
        if required not in token_scopes:
            # 403, not 401: we know who they are, they simply may not.
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Not enough permissions; requires {required!r}",
                headers={"WWW-Authenticate": authenticate_value})

    return User(**user.model_dump(exclude={"hashed_password"}))


@app.get("/scoped/books", tags=["scoped"])
def scoped_read(user: Annotated[User, Security(user_with_scopes,
                                               scopes=["books:read"])]):
    return {"books": ["Dune"], "reader": user.username}


@app.post("/scoped/books", tags=["scoped"])
def scoped_write(user: Annotated[User, Security(user_with_scopes,
                                                scopes=["books:write"])]):
    return {"created_by": user.username}


@app.delete("/scoped/everything", tags=["scoped"])
def scoped_admin(user: Annotated[User, Security(user_with_scopes,
                                                scopes=["admin"])]):
    return {"wiped_by": user.username}


def login_as(username: str, password: str) -> str:
    r = client.post("/token", data={"username": username, "password": password})
    return r.json()["access_token"]


ada_token = login_as("ada", "ada-secret")          # read + write
bob_token = login_as("bob", "bob-secret")          # read only
admin_token = login_as("admin", "admin-secret")    # everything

for label, tok in [("bob (read only)", bob_token), ("ada (read+write)", ada_token),
                   ("admin (all)", admin_token)]:
    headers = {"Authorization": f"Bearer {tok}"}
    read = client.get("/scoped/books", headers=headers).status_code
    write = client.post("/scoped/books", headers=headers).status_code
    admin = client.delete("/scoped/everything", headers=headers).status_code
    print(f"  {label:<18} read={read}  write={write}  admin={admin}")

print("""
  Security(dependency, scopes=[...]) instead of Depends(dependency).

  Note 403 rather than 401 for the refusals - the token is perfectly
  valid, it just does not carry that permission.""")


heading("9. Refresh tokens")

print("""
  A short-lived access token limits the damage if one leaks. But asking
  the user to log in every 15 minutes is unusable. Hence two tokens:

      ACCESS token    15-30 minutes, sent with every request
      REFRESH token   7-30 days, sent ONLY to /refresh, stored securely

  When the access token expires, the client posts the refresh token to
  /refresh and gets a new access token. If a refresh token is stolen you
  revoke it server-side - which means refresh tokens, unlike access
  tokens, need a database table.

      {"sub": "ada", "type": "access",  "exp": +30min}
      {"sub": "ada", "type": "refresh", "exp": +7days, "jti": "..."}

  Always check the `type` claim. Accepting a refresh token as an access
  token is a real vulnerability people ship.""")


def create_refresh_token(username: str) -> str:
    return jwt.encode({"sub": username, "type": "refresh",
                       "jti": secrets.token_hex(8),
                       "exp": datetime.utcnow() + timedelta(days=7)},
                      SECRET_KEY, algorithm=ALGORITHM)


@app.post("/refresh", response_model=Token, tags=["auth"])
def refresh(refresh_token: str):
    try:
        payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token")
    if payload.get("type") != "refresh":          # the check people forget
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            "That is not a refresh token")
    user = get_user(payload["sub"])
    if user is None or user.disabled:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User unavailable")
    return Token(access_token=create_access_token(
        {"sub": user.username, "scopes": user.scopes}))


rt = create_refresh_token("ada")
show(client.post(f"/refresh?refresh_token={rt}"), "valid refresh token")
show(client.post(f"/refresh?refresh_token={ada_token}"), "access token misused")


heading("10. Security checklist")

print("""
  PASSWORDS
    [ ] bcrypt or argon2, never a bare hash, never plaintext
    [ ] hmac.compare_digest, never ==
    [ ] identical failure message and timing for unknown user vs wrong
        password (otherwise you leak which accounts exist)
    [ ] a minimum length; check against known-breached password lists

  TOKENS
    [ ] secret from an environment variable, never in source or git
    [ ] short-lived access tokens, separate refresh tokens
    [ ] check the `type` claim
    [ ] no secrets in the payload - it is readable by anyone
    [ ] specify algorithms=[...] on decode; never accept "none"

  TRANSPORT AND STORAGE
    [ ] HTTPS everywhere, no exceptions
    [ ] httpOnly + Secure + SameSite cookies, or keep tokens in memory;
        localStorage is readable by any XSS on your page
    [ ] CORS restricted to the origins you actually serve (file 07)

  AUTHORISATION
    [ ] 401 for "who are you", 403 for "not allowed"
    [ ] check ownership, not just authentication - a logged-in user
        requesting /orders/999 must not see someone else's order
    [ ] rate-limit the login endpoint

  Use a maintained library for anything subtle. fastapi-users and
  Authlib exist precisely so you do not hand-roll this.""")


# ==========================================================================
# EXERCISES
#
# hash_password, verify_password, SECRET_KEY, ALGORITHM, FAKE_USERS,
# get_user and authenticate_user are all available to use.
# ==========================================================================

def todo():
    print("   [TODO] Not done yet. Write your code, then delete the todo() line.")


def exercise_1():
    """Hash the password "hunter2" twice and print both results, showing
    they differ because of the random salt. Then verify the correct
    password against one of them, and a wrong password."""
    first = hash_password("hunter2")
    second = hash_password("hunter2")

    print(f"   first            {first[:46]}...")
    print(f"   second           {second[:46]}...")
    print(f"   identical?       {first == second}")
    print(f"   verify hunter2   {verify_password('hunter2', first)}")
    print(f"   verify hunter3   {verify_password('hunter3', first)}")
    print("   same password, different hash - the salt is random each time,")
    print("   and it is stored in the middle field so verify can reuse it")


def exercise_2():
    """Write `check_strength(password)` returning a list of problems:
    shorter than 8, no digit, no uppercase, no symbol. Test it on
    "abc", "password1" and "Str0ng!Pass"."""
    import string

    def check_strength(password: str) -> List[str]:
        problems = []
        if len(password) < 8:
            problems.append("shorter than 8")
        if not any(c.isdigit() for c in password):
            problems.append("no digit")
        if not any(c.isupper() for c in password):
            problems.append("no uppercase")
        if not any(c in string.punctuation for c in password):
            problems.append("no symbol")
        return problems

    for candidate in ("abc", "password1", "Str0ng!Pass"):
        print(f"   {candidate:<16}{check_strength(candidate) or 'ok'}")

    print("   rules like these are the floor, not the ceiling - length beats")
    print("   complexity, and a breached-password list beats both")


def exercise_3():
    """Build an app protected by an X-API-Key header using APIKeyHeader,
    with two valid keys mapping to usernames. Test no key, a bad key and
    a good key."""
    app3 = FastAPI()
    header = APIKeyHeader(name="X-API-Key", auto_error=False)
    KEYS = {"k-ada": "ada", "k-bob": "bob"}

    def key_user(key: Annotated[Optional[str], Depends(header)]) -> str:
        if key is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "X-API-Key header required")
        username = KEYS.get(key)
        if username is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
        return username

    @app3.get("/me")
    def me(username: Annotated[str, Depends(key_user)]):
        return {"username": username}

    c = TestClient(app3)
    show(c.get("/me"), "no key")
    show(c.get("/me", headers={"X-API-Key": "nope"}), "bad key")
    show(c.get("/me", headers={"X-API-Key": "k-ada"}), "good key")
    show(c.get("/me", headers={"X-API-Key": "k-bob"}), "the other good key")


def exercise_4():
    """Create a JWT containing sub, a role and a 30-minute expiry. Decode
    it and print the claims. Then decode it with the WRONG secret and
    catch the JWTError."""
    claims = {"sub": "ada", "role": "editor",
              "exp": datetime.utcnow() + timedelta(minutes=30)}
    tok = jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM)

    print(f"   token            {tok[:46]}...")
    print(f"   decoded          {jwt.decode(tok, SECRET_KEY, algorithms=[ALGORITHM])}")

    try:
        jwt.decode(tok, "the-wrong-secret", algorithms=[ALGORITHM])
        print("   wrong secret     ACCEPTED - this should never happen")
    except JWTError as e:
        print(f"   wrong secret     {type(e).__name__}: {e}")

    print("   exp went in as a datetime and came back as a unix timestamp -")
    print("   python-jose converts it for you")


def exercise_5():
    """Create a token that expired 5 minutes ago, try to decode it, and
    print which exception type you get."""
    expired = create_access_token({"sub": "ada"}, timedelta(minutes=-5))

    print(f"   exp claim        {b64_decode(expired.split('.')[1])['exp']}"
          f"  (in the past)")
    try:
        jwt.decode(expired, SECRET_KEY, algorithms=[ALGORITHM])
        print("   decode           ACCEPTED - this should never happen")
    except JWTError as e:
        print(f"   decode           {type(e).__name__}: {e}")

    no_exp = jwt.encode({"sub": "ada"}, SECRET_KEY, algorithm=ALGORITHM)
    print(f"   no exp at all    {jwt.decode(no_exp, SECRET_KEY, algorithms=[ALGORITHM])}")
    print("   ExpiredSignatureError is a subclass of JWTError, so one except")
    print("   catches both. But a token with NO exp never expires - leaving")
    print("   the claim out is not a shortcut, it is a bug")


def exercise_6():
    """Take a valid token, tamper with its payload (change sub to
    "admin"), and show that decoding rejects it."""
    honest = create_access_token({"sub": "bob", "scopes": ["books:read"]})
    head, payload, signature = honest.split(".")

    print(f"   real payload     {b64_decode(payload)}")

    forged_payload = base64.urlsafe_b64encode(
        json.dumps({"sub": "admin", "scopes": ["admin"],
                    "exp": 9999999999}).encode()
    ).decode().rstrip("=")
    tampered_token = f"{head}.{forged_payload}.{signature}"

    print(f"   forged payload   {b64_decode(forged_payload)}")
    print("   (reading it needed no secret - the payload is public)")

    try:
        jwt.decode(tampered_token, SECRET_KEY, algorithms=[ALGORITHM])
        print("   decode           ACCEPTED - this should never happen")
    except JWTError as e:
        print(f"   decode           {type(e).__name__}: {e}")

    print("   the signature covers header AND payload, so editing either one")
    print("   breaks it - and bob cannot forge a new one without the secret")


def exercise_7():
    """Build a POST /token endpoint using OAuth2PasswordRequestForm that
    returns a JWT for a valid username/password and 401 otherwise. Test
    both. (Remember: send `data=`, not `json=`.)"""
    app7 = FastAPI()

    @app7.post("/token", response_model=Token)
    def login7(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
        user = authenticate_user(form.username, form.password)
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "Incorrect username or password",
                                headers={"WWW-Authenticate": "Bearer"})
        return Token(access_token=create_access_token({"sub": user.username}))

    c = TestClient(app7)
    show(c.post("/token", data={"username": "ada", "password": "wrong"}),
         "wrong password")
    show(c.post("/token", data={"username": "nobody", "password": "x"}),
         "no such user")
    show(c.post("/token", data={"username": "ada", "password": "ada-secret"}),
         "correct, data=")
    show(c.post("/token", json={"username": "ada", "password": "ada-secret"}),
         "correct, json=")

    print("   the last one is 422, not 401 - the credentials were right but")
    print("   OAuth2PasswordRequestForm reads a FORM body, so use data=")


def exercise_8():
    """Add a get_current_user dependency that decodes the bearer token and
    a GET /me endpoint using it. Test with no token, a bad token and the
    real token from exercise 7."""
    app8 = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")

    @app8.post("/token", response_model=Token)
    def login8(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
        user = authenticate_user(form.username, form.password)
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad credentials")
        return Token(access_token=create_access_token({"sub": user.username}))

    def current_user(token: Annotated[str, Depends(scheme)]) -> User:
        credentials_error = HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"})
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            raise credentials_error
        username = payload.get("sub")
        user = get_user(username) if username else None
        if user is None:
            raise credentials_error
        return User(**user.model_dump(exclude={"hashed_password"}))

    @app8.get("/me", response_model=User)
    def me(user: Annotated[User, Depends(current_user)]):
        return user

    c = TestClient(app8)
    show(c.get("/me"), "no token")
    show(c.get("/me", headers={"Authorization": "Bearer rubbish"}), "bad token")
    show(c.get("/me", headers={"Authorization": "rubbish"}), "no Bearer prefix")

    real = c.post("/token", data={"username": "ada",
                                  "password": "ada-secret"}).json()["access_token"]
    show(c.get("/me", headers={"Authorization": f"Bearer {real}"}), "real token")

    print("   current_user returns User, which has no hashed_password field,")
    print("   so the hash cannot leak even though get_user loaded it")


def exercise_9():
    """Add a `disabled` check as a SECOND dependency layered on top of
    get_current_user, returning 403 for a disabled account. Test with
    "ada" (active) and "zoe" (disabled)."""
    app9 = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")

    def current_user(token: Annotated[str, Depends(scheme)]) -> UserInDB:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")
        user = get_user(payload.get("sub", ""))
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown user")
        return user

    def active_user(user: Annotated[UserInDB, Depends(current_user)]) -> UserInDB:
        if user.disabled:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is disabled")
        return user

    @app9.get("/me")
    def me(user: Annotated[UserInDB, Depends(active_user)]):
        return {"username": user.username}

    c = TestClient(app9)
    for username in ("ada", "zoe"):
        token = create_access_token({"sub": username})
        show(c.get("/me", headers={"Authorization": f"Bearer {token}"}),
             f"{username} (disabled={FAKE_USERS[username]['disabled']})")
    show(c.get("/me", headers={"Authorization": "Bearer rubbish"}), "bad token")

    print("   zoe is 403 and the bad token is 401 - we know exactly who zoe")
    print("   is, she just may not come in. Two layers, two different codes")


def exercise_10():
    """Use Security(..., scopes=["items:write"]) to protect a POST
    endpoint, and scopes=["items:read"] for a GET. Issue one token with
    only read scope and show the GET succeeds (200) while the POST is
    refused with 403, not 401."""
    app10 = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token",
                                  scopes={"items:read": "Read items",
                                          "items:write": "Create items"})

    def scoped_user(security_scopes: SecurityScopes,
                    token: Annotated[str, Depends(scheme)]) -> str:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")
        granted = payload.get("scopes", [])
        for required in security_scopes.scopes:
            if required not in granted:
                raise HTTPException(status.HTTP_403_FORBIDDEN,
                                    f"Not enough permissions; needs {required!r}")
        return payload["sub"]

    @app10.get("/items")
    def read_items(user: Annotated[str, Security(scoped_user,
                                                 scopes=["items:read"])]):
        return {"items": ["hammer"], "reader": user}

    @app10.post("/items")
    def write_item(user: Annotated[str, Security(scoped_user,
                                                 scopes=["items:write"])]):
        return {"created_by": user}

    c = TestClient(app10)
    read_only = create_access_token({"sub": "ada", "scopes": ["items:read"]})
    both = create_access_token({"sub": "ada",
                                "scopes": ["items:read", "items:write"]})

    show(c.get("/items", headers={"Authorization": f"Bearer {read_only}"}),
         "read token, GET")
    show(c.post("/items", headers={"Authorization": f"Bearer {read_only}"}),
         "read token, POST")
    show(c.post("/items", headers={"Authorization": f"Bearer {both}"}),
         "read+write token, POST")

    print("   403, not 401 - the token is valid and correctly signed, it")
    print("   simply does not carry items:write. 401 would wrongly tell the")
    print("   client to log in again")


def exercise_11():
    """Write an ownership check: GET /orders/{order_id} must return 403
    when the order belongs to a different user, 404 when it does not
    exist, and the order when it is theirs. Test all three."""
    app11 = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")

    ORDERS = {1: {"id": 1, "owner": "ada", "total": 100.0},
              2: {"id": 2, "owner": "bob", "total": 50.0}}

    def current_username(token: Annotated[str, Depends(scheme)]) -> str:
        try:
            return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])["sub"]
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")

    @app11.get("/orders/{order_id}")
    def get_order(order_id: int,
                  username: Annotated[str, Depends(current_username)]):
        order = ORDERS.get(order_id)
        if order is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "No such order")
        if order["owner"] != username:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not your order")
        return order

    c = TestClient(app11)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': 'ada'})}"}
    show(c.get("/orders/1", headers=headers), "ada's own order")
    show(c.get("/orders/2", headers=headers), "bob's order")
    show(c.get("/orders/99", headers=headers), "missing order")
    show(c.get("/orders/1"), "no token at all")

    print("   authentication is NOT authorisation. ada holds a perfectly")
    print("   valid token and still may not read order 2. This check is the")
    print("   one people forget, and it is the most common real-world hole")


def exercise_12():
    """Implement /refresh: issue an access token and a refresh token at
    login, then exchange the refresh token for a new access token.
    Verify that passing an ACCESS token to /refresh is rejected because
    of the `type` claim check."""
    app12 = FastAPI()

    def make_refresh(username: str) -> str:
        return jwt.encode({"sub": username, "type": "refresh",
                           "jti": secrets.token_hex(8),
                           "exp": datetime.utcnow() + timedelta(days=7)},
                          SECRET_KEY, algorithm=ALGORITHM)

    @app12.post("/token")
    def login12(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
        user = authenticate_user(form.username, form.password)
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad credentials")
        return {"access_token": create_access_token({"sub": user.username,
                                                     "type": "access"}),
                "refresh_token": make_refresh(user.username),
                "token_type": "bearer"}

    @app12.post("/refresh", response_model=Token)
    def refresh12(refresh_token: str):
        try:
            payload = jwt.decode(refresh_token, SECRET_KEY,
                                 algorithms=[ALGORITHM])
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "Invalid refresh token")
        if payload.get("type") != "refresh":
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "That is not a refresh token")
        return Token(access_token=create_access_token(
            {"sub": payload["sub"], "type": "access"}))

    c = TestClient(app12)
    tokens = c.post("/token", data={"username": "ada",
                                    "password": "ada-secret"}).json()
    print(f"   login returned   {sorted(tokens)}")

    show(c.post(f"/refresh?refresh_token={tokens['refresh_token']}"),
         "refresh token")
    show(c.post(f"/refresh?refresh_token={tokens['access_token']}"),
         "access token misused")
    show(c.post("/refresh?refresh_token=rubbish"), "garbage")

    print("   without the type check the second line would be 200, and a")
    print("   7-day credential would work everywhere a 30-minute one does")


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
SOLUTIONS - 06_auth.py
--------------------------------------------------------------------------

def exercise_1():
    a = hash_password("hunter2")
    b = hash_password("hunter2")
    print(a[:40])
    print(b[:40])
    print("identical?", a == b)                      # False - random salts
    print("verify correct:", verify_password("hunter2", a))    # True
    print("verify wrong:  ", verify_password("hunter3", a))    # False


def exercise_2():
    import string

    def check_strength(password):
        problems = []
        if len(password) < 8:
            problems.append("shorter than 8 characters")
        if not any(c.isdigit() for c in password):
            problems.append("no digit")
        if not any(c.isupper() for c in password):
            problems.append("no uppercase letter")
        if not any(c in string.punctuation for c in password):
            problems.append("no symbol")
        return problems

    for pw in ("abc", "password1", "Str0ng!Pass"):
        print(f"{pw:<14}{check_strength(pw) or 'ok'}")


def exercise_3():
    from typing import Optional
    from fastapi import Depends, FastAPI, HTTPException, status
    from fastapi.security import APIKeyHeader
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()
    header = APIKeyHeader(name="X-API-Key", auto_error=False)
    KEYS = {"k-ada": "ada", "k-bob": "bob"}

    def current_user(key: Annotated[Optional[str], Depends(header)]):
        if key is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "key required")
        user = KEYS.get(key)
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid key")
        return user

    @app.get("/me")
    def me(user: Annotated[str, Depends(current_user)]):
        return {"user": user}

    client = TestClient(app)
    print(client.get("/me").status_code)                              # 401
    print(client.get("/me", headers={"X-API-Key": "bad"}).status_code)  # 401
    print(client.get("/me", headers={"X-API-Key": "k-ada"}).json())


def exercise_4():
    from datetime import datetime, timedelta
    from jose import JWTError, jwt

    claims = {"sub": "ada", "role": "editor",
              "exp": datetime.utcnow() + timedelta(minutes=30)}
    token = jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM)
    print(token[:50], "...")

    decoded = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    print(decoded)

    try:
        jwt.decode(token, "the-wrong-secret", algorithms=[ALGORITHM])
    except JWTError as e:
        print("wrong secret ->", type(e).__name__)


def exercise_5():
    from datetime import datetime, timedelta
    from jose import JWTError, jwt

    expired = jwt.encode(
        {"sub": "ada", "exp": datetime.utcnow() - timedelta(minutes=5)},
        SECRET_KEY, algorithm=ALGORITHM)
    try:
        jwt.decode(expired, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError as e:
        print(type(e).__name__, "-", e)      # ExpiredSignatureError


def exercise_6():
    import base64, json
    from jose import JWTError, jwt

    token = create_access_token({"sub": "ada"})
    header, payload, signature = token.split(".")

    forged = base64.urlsafe_b64encode(
        json.dumps({"sub": "admin", "exp": 9999999999}).encode()
    ).decode().rstrip("=")
    tampered = f"{header}.{forged}.{signature}"

    try:
        jwt.decode(tampered, SECRET_KEY, algorithms=[ALGORITHM])
        print("ACCEPTED - bad!")
    except JWTError as e:
        print("rejected:", type(e).__name__)
    # The signature covers header+payload, so any edit invalidates it.


def exercise_7():
    from fastapi import Depends, FastAPI, HTTPException, status
    from fastapi.security import OAuth2PasswordRequestForm
    from fastapi.testclient import TestClient
    from typing_extensions import Annotated

    app = FastAPI()

    @app.post("/token")
    def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
        user = authenticate_user(form.username, form.password)
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "Incorrect username or password",
                                headers={"WWW-Authenticate": "Bearer"})
        return {"access_token": create_access_token({"sub": user.username}),
                "token_type": "bearer"}

    client = TestClient(app)
    bad = client.post("/token", data={"username": "ada", "password": "no"})
    print("wrong:", bad.status_code)                       # 401
    good = client.post("/token", data={"username": "ada",
                                       "password": "ada-secret"})
    print("right:", good.status_code, good.json()["token_type"])


def exercise_8():
    from fastapi import Depends, FastAPI, HTTPException, status
    from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
    from fastapi.testclient import TestClient
    from jose import JWTError, jwt
    from typing_extensions import Annotated

    app = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")

    @app.post("/token")
    def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
        user = authenticate_user(form.username, form.password)
        if user is None:
            raise HTTPException(401, "bad credentials")
        return {"access_token": create_access_token({"sub": user.username}),
                "token_type": "bearer"}

    def current_user(token: Annotated[str, Depends(scheme)]):
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")
        user = get_user(payload.get("sub", ""))
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown user")
        return {"username": user.username, "email": user.email}

    @app.get("/me")
    def me(user: Annotated[dict, Depends(current_user)]):
        return user

    client = TestClient(app)
    print("no token: ", client.get("/me").status_code)          # 401
    print("bad token:", client.get("/me", headers={
        "Authorization": "Bearer rubbish"}).status_code)        # 401

    token = client.post("/token", data={"username": "ada",
                                        "password": "ada-secret"}).json()["access_token"]
    print("valid:    ", client.get("/me", headers={
        "Authorization": f"Bearer {token}"}).json())


def exercise_9():
    from fastapi import Depends, FastAPI, HTTPException, status
    from fastapi.security import OAuth2PasswordBearer
    from fastapi.testclient import TestClient
    from jose import JWTError, jwt
    from typing_extensions import Annotated

    app = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")

    def current_user(token: Annotated[str, Depends(scheme)]):
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")
        user = get_user(payload.get("sub", ""))
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown")
        return user

    def active_user(user=Depends(current_user)):
        if user.disabled:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "account disabled")
        return user

    @app.get("/me")
    def me(user=Depends(active_user)):
        return {"username": user.username}

    client = TestClient(app)
    for username in ("ada", "zoe"):
        token = create_access_token({"sub": username})
        r = client.get("/me", headers={"Authorization": f"Bearer {token}"})
        print(f"{username}: {r.status_code}")        # ada 200, zoe 403


def exercise_10():
    from typing import List
    from fastapi import Depends, FastAPI, HTTPException, Security, status
    from fastapi.security import OAuth2PasswordBearer, SecurityScopes
    from fastapi.testclient import TestClient
    from jose import JWTError, jwt
    from typing_extensions import Annotated

    app = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token",
                                  scopes={"items:read": "read",
                                          "items:write": "write"})

    def scoped_user(scopes: SecurityScopes,
                    token: Annotated[str, Depends(scheme)]):
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad token")
        granted = payload.get("scopes", [])
        for required in scopes.scopes:
            if required not in granted:
                raise HTTPException(status.HTTP_403_FORBIDDEN,
                                    f"needs {required}")
        return payload["sub"]

    @app.get("/items")
    def read_items(user: Annotated[str, Security(scoped_user,
                                                 scopes=["items:read"])]):
        return {"items": [], "user": user}

    @app.post("/items")
    def write_item(user: Annotated[str, Security(scoped_user,
                                                 scopes=["items:write"])]):
        return {"created_by": user}

    token = create_access_token({"sub": "ada", "scopes": ["items:read"]})
    headers = {"Authorization": f"Bearer {token}"}
    client = TestClient(app)
    print("GET: ", client.get("/items", headers=headers).status_code)   # 200
    print("POST:", client.post("/items", headers=headers).status_code)  # 403
    # 403 not 401 - the token is valid, it simply lacks items:write.


def exercise_11():
    from fastapi import Depends, FastAPI, HTTPException, status
    from fastapi.security import OAuth2PasswordBearer
    from fastapi.testclient import TestClient
    from jose import jwt
    from typing_extensions import Annotated

    app = FastAPI()
    scheme = OAuth2PasswordBearer(tokenUrl="token")
    ORDERS = {1: {"id": 1, "owner": "ada", "total": 100},
              2: {"id": 2, "owner": "bob", "total": 50}}

    def current_username(token: Annotated[str, Depends(scheme)]) -> str:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])["sub"]

    @app.get("/orders/{order_id}")
    def get_order(order_id: int,
                  username: Annotated[str, Depends(current_username)]):
        order = ORDERS.get(order_id)
        if order is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "no such order")
        if order["owner"] != username:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "not your order")
        return order

    headers = {"Authorization":
               f"Bearer {create_access_token({'sub': 'ada'})}"}
    client = TestClient(app)
    print("own order:  ", client.get("/orders/1", headers=headers).status_code)
    print("other's:    ", client.get("/orders/2", headers=headers).status_code)
    print("missing:    ", client.get("/orders/99", headers=headers).status_code)
    # 200 / 403 / 404. Authentication alone is NOT enough - you must
    # check ownership too.


def exercise_12():
    import secrets
    from datetime import datetime, timedelta
    from fastapi import Depends, FastAPI, HTTPException, status
    from fastapi.security import OAuth2PasswordRequestForm
    from fastapi.testclient import TestClient
    from jose import JWTError, jwt
    from typing_extensions import Annotated

    app = FastAPI()

    def make_refresh(username):
        return jwt.encode({"sub": username, "type": "refresh",
                           "jti": secrets.token_hex(8),
                           "exp": datetime.utcnow() + timedelta(days=7)},
                          SECRET_KEY, algorithm=ALGORITHM)

    @app.post("/token")
    def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
        user = authenticate_user(form.username, form.password)
        if user is None:
            raise HTTPException(401, "bad credentials")
        return {"access_token": create_access_token(
                    {"sub": user.username, "type": "access"}),
                "refresh_token": make_refresh(user.username),
                "token_type": "bearer"}

    @app.post("/refresh")
    def refresh(refresh_token: str):
        try:
            payload = jwt.decode(refresh_token, SECRET_KEY,
                                 algorithms=[ALGORITHM])
        except JWTError:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid")
        if payload.get("type") != "refresh":
            raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                                "not a refresh token")
        return {"access_token": create_access_token(
                    {"sub": payload["sub"], "type": "access"}),
                "token_type": "bearer"}

    client = TestClient(app)
    tokens = client.post("/token", data={"username": "ada",
                                         "password": "ada-secret"}).json()
    print("login gave:", sorted(tokens))

    r = client.post(f"/refresh?refresh_token={tokens['refresh_token']}")
    print("refresh ok:", r.status_code)                         # 200

    r = client.post(f"/refresh?refresh_token={tokens['access_token']}")
    print("access token misused:", r.status_code, r.json())     # 401
'''


if __name__ == "__main__":
    run_exercises()
    if "--solutions" in sys.argv:
        print(SOLUTIONS)
