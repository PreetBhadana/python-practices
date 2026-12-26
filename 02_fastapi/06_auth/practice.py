"""Topic 06 - Authentication and authorisation."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from fastapi import (APIRouter, Depends, FastAPI, HTTPException, Security,
                     status)
from fastapi.security import (APIKeyHeader, OAuth2PasswordBearer,
                              OAuth2PasswordRequestForm, SecurityScopes)
from fastapi.testclient import TestClient
from jose import JWTError, jwt
from pydantic import BaseModel, Field
from typing_extensions import Annotated

SECRET_KEY = "vault-secret-read-this-from-the-environment"
ALGORITHM = "HS256"
ACCESS_MINUTES = 30
REFRESH_DAYS = 7

SCOPES = {
    "docs:read": "Read documents",
    "docs:write": "Create and edit documents",
    "admin": "Administer the vault",
}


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


class User(BaseModel):
    username: str
    email: str
    disabled: bool = False
    scopes: List[str] = []


class UserInDB(User):
    hashed_password: str


class Token(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"


class DocumentIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    body: str = ""
    shared_with: List[str] = []


class DocumentOut(BaseModel):
    id: int
    title: str
    body: str
    owner: str
    shared_with: List[str]
    created_at: datetime


USERS: Dict[str, dict] = {
    "ada": {"username": "ada", "email": "ada@vault.test", "disabled": False,
            "scopes": ["docs:read", "docs:write"],
            "hashed_password": hash_password("ada-secret")},
    "bob": {"username": "bob", "email": "bob@vault.test", "disabled": False,
            "scopes": ["docs:read"],
            "hashed_password": hash_password("bob-secret")},
    "carol": {"username": "carol", "email": "carol@vault.test",
              "disabled": False, "scopes": ["docs:read", "docs:write"],
              "hashed_password": hash_password("carol-secret")},
    "root": {"username": "root", "email": "root@vault.test", "disabled": False,
             "scopes": ["docs:read", "docs:write", "admin"],
             "hashed_password": hash_password("root-secret")},
    "mallory": {"username": "mallory", "email": "mallory@vault.test",
                "disabled": True, "scopes": ["docs:read"],
                "hashed_password": hash_password("mallory-secret")},
}

SERVICE_KEYS = {"svc-backup-9f21": "backup-agent", "svc-index-4c70": "indexer"}

DOCUMENTS: Dict[int, dict] = {}
next_id = {"value": 1}


def get_user(username: str) -> Optional[UserInDB]:
    record = USERS.get(username)
    return UserInDB(**record) if record else None


def authenticate_user(username: str, password: str) -> Optional[UserInDB]:
    user = get_user(username)
    if user is None:
        hash_password(password)
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def create_access_token(username: str, scopes: List[str]) -> str:
    now = datetime.utcnow()
    return jwt.encode({"sub": username, "scopes": scopes, "type": "access",
                       "iat": now,
                       "exp": now + timedelta(minutes=ACCESS_MINUTES)},
                      SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(username: str) -> str:
    now = datetime.utcnow()
    return jwt.encode({"sub": username, "type": "refresh",
                       "jti": secrets.token_hex(8), "iat": now,
                       "exp": now + timedelta(days=REFRESH_DAYS)},
                      SECRET_KEY, algorithm=ALGORITHM)


app = FastAPI(title="Vault")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token", scopes=SCOPES)
service_key_header = APIKeyHeader(name="X-Service-Key", auto_error=False)


def current_user(security_scopes: SecurityScopes,
                 token: Annotated[str, Depends(oauth2_scheme)]) -> User:
    authenticate_value = (f'Bearer scope="{security_scopes.scope_str}"'
                          if security_scopes.scopes else "Bearer")
    credentials_error = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Could not validate credentials",
        headers={"WWW-Authenticate": authenticate_value})

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise credentials_error

    if payload.get("type") != "access":
        raise credentials_error

    username = payload.get("sub")
    user = get_user(username) if username else None
    if user is None:
        raise credentials_error

    if user.disabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is disabled")

    granted = payload.get("scopes", [])
    for required in security_scopes.scopes:
        if required not in granted:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Not enough permissions; requires {required!r}",
                headers={"WWW-Authenticate": authenticate_value})

    return User(**user.model_dump(exclude={"hashed_password"}))


Reader = Annotated[User, Security(current_user, scopes=["docs:read"])]
Writer = Annotated[User, Security(current_user, scopes=["docs:write"])]
Admin = Annotated[User, Security(current_user, scopes=["admin"])]
AnyUser = Annotated[User, Security(current_user)]


def service_account(key: Annotated[Optional[str],
                                   Depends(service_key_header)]) -> str:
    if key is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            "X-Service-Key header required")
    name = SERVICE_KEYS.get(key)
    if name is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid service key")
    return name


@app.post("/token", response_model=Token, tags=["auth"])
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    user = authenticate_user(form.username, form.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            "Incorrect username or password",
                            headers={"WWW-Authenticate": "Bearer"})
    if user.disabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is disabled")

    requested = form.scopes or user.scopes
    granted = [s for s in requested if s in user.scopes]
    return Token(access_token=create_access_token(user.username, granted),
                 refresh_token=create_refresh_token(user.username))


@app.post("/refresh", response_model=Token, tags=["auth"])
def refresh(refresh_token: str):
    try:
        payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            "Invalid refresh token")
    if payload.get("type") != "refresh":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            "That is not a refresh token")
    user = get_user(payload["sub"])
    if user is None or user.disabled:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User unavailable")
    return Token(access_token=create_access_token(user.username, user.scopes))


@app.get("/me", response_model=User, tags=["users"])
def read_me(user: AnyUser):
    return user


docs = APIRouter(prefix="/documents", tags=["documents"])


def visible_to(document: dict, user: User) -> bool:
    return (document["owner"] == user.username
            or user.username in document["shared_with"]
            or "admin" in user.scopes)


def load_document(document_id: int, user: User) -> dict:
    document = DOCUMENTS.get(document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such document")
    if not visible_to(document, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "That document is not yours")
    return document


@docs.get("", response_model=List[DocumentOut])
def list_documents(user: Reader):
    return [d for d in DOCUMENTS.values() if visible_to(d, user)]


@docs.post("", response_model=DocumentOut,
           status_code=status.HTTP_201_CREATED)
def create_document(payload: DocumentIn, user: Writer):
    unknown = [u for u in payload.shared_with if u not in USERS]
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            f"no such user(s): {unknown}")
    document = {"id": next_id["value"], "title": payload.title,
                "body": payload.body, "owner": user.username,
                "shared_with": payload.shared_with,
                "created_at": datetime.utcnow()}
    DOCUMENTS[document["id"]] = document
    next_id["value"] += 1
    return document


@docs.get("/{document_id}", response_model=DocumentOut)
def read_document(document_id: int, user: Reader):
    return load_document(document_id, user)


@docs.patch("/{document_id}", response_model=DocumentOut)
def edit_document(document_id: int, payload: DocumentIn, user: Writer):
    document = load_document(document_id, user)
    if document["owner"] != user.username:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "Only the owner may edit")
    document.update(payload.model_dump(exclude_unset=True))
    return document


@docs.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, user: Writer):
    document = load_document(document_id, user)
    if document["owner"] != user.username and "admin" not in user.scopes:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "Only the owner or an admin may delete")
    del DOCUMENTS[document_id]
    return None


app.include_router(docs)


@app.delete("/admin/purge", tags=["admin"])
def purge(user: Admin):
    removed = len(DOCUMENTS)
    DOCUMENTS.clear()
    return {"removed": removed, "by": user.username}


@app.get("/service/stats", tags=["service"])
def service_stats(name: Annotated[str, Depends(service_account)]):
    return {"service": name, "documents": len(DOCUMENTS),
            "users": len(USERS)}


client = TestClient(app)


def login_as(username: str, password: str,
             scopes: Optional[str] = None) -> dict:
    data = {"username": username, "password": password}
    if scopes is not None:
        data["scope"] = scopes
    return client.post("/token", data=data).json()


def bearer(token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


print("LOGIN")
for username, password in [("ada", "ada-secret"), ("ada", "wrong"),
                           ("nobody", "x"), ("mallory", "mallory-secret")]:
    response = client.post("/token", data={"username": username,
                                           "password": password})
    detail = response.json().get("detail", "token issued")
    print(f"  {username + '/' + password:<28}{response.status_code}  {detail}")

ada = login_as("ada", "ada-secret")
bob = login_as("bob", "bob-secret")
carol = login_as("carol", "carol-secret")
root = login_as("root", "root-secret")

print()
print("SCOPES GRANTED AT LOGIN")
for name, tokens in [("ada", ada), ("bob", bob), ("carol", carol),
                     ("root", root)]:
    claims = jwt.decode(tokens["access_token"], SECRET_KEY,
                        algorithms=[ALGORITHM])
    print(f"  {name:<28}{claims['scopes']}")

narrowed = login_as("bob", "bob-secret", "docs:read docs:write admin")
print(f"  {'bob asking for everything':<28}"
      f"{jwt.decode(narrowed['access_token'], SECRET_KEY, algorithms=[ALGORITHM])['scopes']}")

print()
print("CREATING DOCUMENTS")
for payload, tokens, who in [
        ({"title": "Ada notes", "body": "private"}, ada, "ada"),
        ({"title": "Shared plan", "body": "team",
          "shared_with": ["bob", "carol"]}, ada, "ada"),
        ({"title": "Bob tries", "body": "nope"}, bob, "bob"),
        ({"title": "Root memo", "body": "ops"}, root, "root"),
        ({"title": "Bad share", "shared_with": ["ghost"]}, ada, "ada")]:
    response = client.post("/documents", json=payload,
                           headers=bearer(tokens["access_token"]))
    body = response.json()
    summary = f"id={body['id']}" if response.status_code == 201 else body["detail"]
    print(f"  {who + ': ' + payload['title']:<28}{response.status_code}  {summary}")

print()
print("WHO CAN SEE WHAT")
for name, tokens in [("ada", ada), ("bob", bob), ("carol", carol),
                     ("root", root)]:
    titles = [d["title"] for d in
              client.get("/documents", headers=bearer(tokens["access_token"])).json()]
    print(f"  {name:<28}{titles}")

print()
print("OWNERSHIP ON A SINGLE DOCUMENT")
checks = [
    ("ada reads her own",      "GET",    "/documents/1", ada),
    ("bob reads ada's",        "GET",    "/documents/1", bob),
    ("bob reads the shared",   "GET",    "/documents/2", bob),
    ("root reads ada's",       "GET",    "/documents/1", root),
    ("anyone reads missing",   "GET",    "/documents/99", ada),
    ("bob edits, no scope",    "PATCH",  "/documents/2", bob),
    ("carol edits, not hers",  "PATCH",  "/documents/2", carol),
    ("ada edits her own",      "PATCH",  "/documents/2", ada),
    ("carol deletes, not hers", "DELETE", "/documents/2", carol),
    ("root deletes ada's",     "DELETE", "/documents/1", root),
]
for label, method, path, tokens in checks:
    headers = bearer(tokens["access_token"])
    if method == "GET":
        response = client.get(path, headers=headers)
    elif method == "PATCH":
        response = client.patch(path, json={"title": "Edited"}, headers=headers)
    else:
        response = client.delete(path, headers=headers)
    try:
        body = response.json()
        note = body.get("detail") or body.get("title", "ok")
    except Exception:
        note = "no content"
    print(f"  {label:<28}{response.status_code}  {note}")

print()
print("BAD AND MISUSED TOKENS")
expired = jwt.encode({"sub": "ada", "scopes": ["docs:read"], "type": "access",
                      "exp": datetime.utcnow() - timedelta(minutes=1)},
                     SECRET_KEY, algorithm=ALGORITHM)
wrong_secret = jwt.encode({"sub": "root", "scopes": ["admin"], "type": "access",
                           "exp": datetime.utcnow() + timedelta(minutes=5)},
                          "not-the-real-secret", algorithm=ALGORITHM)
mallory = create_access_token("mallory", ["docs:read"])

for label, headers in [
        ("no header", {}),
        ("not a token", bearer("rubbish")),
        ("expired", bearer(expired)),
        ("signed with another key", bearer(wrong_secret)),
        ("refresh used as access", bearer(ada["refresh_token"])),
        ("disabled account", bearer(mallory))]:
    response = client.get("/documents", headers=headers)
    print(f"  {label:<28}{response.status_code}  {response.json()['detail']}")

print()
print("REFRESH")
for label, value in [("real refresh token", ada["refresh_token"]),
                     ("access token misused", ada["access_token"]),
                     ("garbage", "rubbish")]:
    response = client.post(f"/refresh?refresh_token={value}")
    body = response.json()
    note = body.get("detail", "new access token")
    print(f"  {label:<28}{response.status_code}  {note}")

print()
print("ADMIN AND SERVICE KEY")
for label, response in [
        ("ada purges", client.delete("/admin/purge",
                                     headers=bearer(ada["access_token"]))),
        ("root purges", client.delete("/admin/purge",
                                      headers=bearer(root["access_token"]))),
        ("stats, no key", client.get("/service/stats")),
        ("stats, bad key", client.get("/service/stats",
                                      headers={"X-Service-Key": "nope"})),
        ("stats, good key", client.get("/service/stats",
                                       headers={"X-Service-Key": "svc-backup-9f21"}))]:
    print(f"  {label:<28}{response.status_code}  {response.json()}")

print()
print("OVERRIDING THE USER IN A TEST")


def fake_user():
    return User(username="test-user", email="test@vault.test",
                scopes=["docs:read", "docs:write", "admin"])


app.dependency_overrides[current_user] = fake_user
print("  /me overridden            ", client.get("/me").json())
print("  no token needed           ",
      client.post("/documents", json={"title": "Made in a test"}).status_code)

app.dependency_overrides.clear()
print("  cleared, token needed again",
      client.get("/me").status_code, client.get("/me").json()["detail"])

print()
print("THE HASH NEVER LEAVES THE SERVER")
me = client.get("/me", headers=bearer(root["access_token"])).json()
print("  /me fields                ", sorted(me))
print("  hashed_password present?  ", "hashed_password" in me)
print("  but it is in the database:", USERS["root"]["hashed_password"][:34] + "...")
