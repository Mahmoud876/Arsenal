"""
Arsenal inventory API.

Tracks equipment by serial number: who holds each item, stock per type, and a
full take/return history. Users are recognised by face at the kiosk.

Auth (off by default: AUTH_REQUIRED=false, for a single PC where everything is
reachable from that PC only). With AUTH_REQUIRED=true:
  * Web UI / admins: POST /login with ADMIN_USERNAME / ADMIN_PASSWORD, then send
    "Authorization: Bearer <token>".
  * Kiosk: send "X-API-Key: <KIOSK_API_KEY>". The kiosk may only recognise faces
    and scan items.
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import re
import time
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import BoundedSemaphore
from typing import Annotated, Literal, Optional, List, Dict

import cv2
import numpy as np
from deepface import DeepFace

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Query, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, APIKeyHeader
from pydantic import AfterValidator, BaseModel, Field, StringConstraints, field_validator

from sqlalchemy import (
    create_engine, Column, Integer, String, DateTime, Text, ForeignKey,
    CheckConstraint, func, select, text
)
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from sqlalchemy.dialects.postgresql import JSONB

log = logging.getLogger("arsenal")
logging.basicConfig(level=logging.INFO)

# -----------------------------------------------------------------------------
# Configuration (all from environment; see .env.example)
# -----------------------------------------------------------------------------

def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Environment variable {name} must be set (see .env.example)")
    return value


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://inventory_user:inventory_pass@db:5432/inventory_db"
)
ECHO = os.getenv("ECHO_SQL", "0") == "1"

AUTH_REQUIRED = os.getenv("AUTH_REQUIRED", "false").strip().lower() == "true"
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
if AUTH_REQUIRED:
    ADMIN_PASSWORD = _required("ADMIN_PASSWORD")
    SECRET_KEY = _required("SECRET_KEY")
    KIOSK_API_KEY = _required("KIOSK_API_KEY")
else:
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
    SECRET_KEY = os.getenv("SECRET_KEY", "") or uuid.uuid4().hex
    KIOSK_API_KEY = os.getenv("KIOSK_API_KEY", "")
TOKEN_HOURS = int(os.getenv("TOKEN_HOURS", "12"))

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

PHOTO_DIR = Path(__file__).resolve().parent / "photos"
PHOTO_KEY_PATTERN = r"users/[0-9]{8}/[0-9a-f]{32}\.jpg"
PHOTO_LINK_SECONDS = 86400

FACE_THRESHOLD = float(os.getenv("FACE_THRESHOLD", "0.35"))
FACE_INFERENCE_SLOT = BoundedSemaphore(1)
FACE_QUEUE_TIMEOUT_SECONDS = 10

# -----------------------------------------------------------------------------
# App
# -----------------------------------------------------------------------------

app = FastAPI(title="Arsenal Inventory API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,  # auth uses headers, not cookies
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = create_engine(DATABASE_URL, echo=ECHO, future=True, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, future=True)
Base = declarative_base()

# -----------------------------------------------------------------------------
# Photo storage
# -----------------------------------------------------------------------------

def photo_signature(photo_key: str, expires: int) -> str:
    message = f"photo:{photo_key}:{expires}".encode()
    return hmac.new(SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def photo_url(photo_key: Optional[str], request: Request) -> Optional[str]:
    if not photo_key or not re.fullmatch(PHOTO_KEY_PATTERN, photo_key):
        return None
    expires = int(time.time()) + PHOTO_LINK_SECONDS
    return str(request.url_for("get_photo", photo_key=photo_key).include_query_params(
        expires=expires, signature=photo_signature(photo_key, expires),
    ))


def save_photo(data: bytes) -> str:
    date = datetime.now(timezone.utc).strftime("%Y%m%d")
    photo_key = f"users/{date}/{uuid.uuid4().hex}.jpg"
    path = PHOTO_DIR / photo_key
    temp_path = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            temp_path = Path(temp.name)
            temp.write(data)
        temp_path.replace(path)
    except OSError:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        log.exception("Could not save reference photo")
        raise HTTPException(500, "could not save reference photo")
    return photo_key


@app.get("/photos/{photo_key:path}")
def get_photo(photo_key: str, expires: int, signature: str):
    if not re.fullmatch(PHOTO_KEY_PATTERN, photo_key):
        raise HTTPException(404, "photo not found")
    if expires <= time.time() or not hmac.compare_digest(signature.encode(), photo_signature(photo_key, expires).encode()):
        raise HTTPException(403, "invalid or expired photo link")

    path = (PHOTO_DIR / photo_key).resolve()
    if not path.is_relative_to(PHOTO_DIR.resolve()) or not path.is_file():
        raise HTTPException(404, "photo not found")

    # Older photos also use .jpg keys, even when their contents are another image format.
    with path.open("rb") as photo:
        header = photo.read(12)
    image_types = (
        (b"\xff\xd8\xff", "image/jpeg"),
        (b"\x89PNG\r\n\x1a\n", "image/png"),
        (b"GIF8", "image/gif"),
        (b"BM", "image/bmp"),
        (b"II*\x00", "image/tiff"),
        (b"MM\x00*", "image/tiff"),
    )
    media_type = next((mime for prefix, mime in image_types if header.startswith(prefix)), "application/octet-stream")
    if header.startswith(b"RIFF") and header[8:] == b"WEBP":
        media_type = "image/webp"
    return FileResponse(path, media_type=media_type, headers={"X-Content-Type-Options": "nosniff"})

# -----------------------------------------------------------------------------
# Auth
# -----------------------------------------------------------------------------

bearer_scheme = HTTPBearer(auto_error=False)
api_key_scheme = APIKeyHeader(name="X-API-Key", auto_error=False)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def make_token(username: str) -> (str, datetime):
    expires = datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)
    body = _b64(json.dumps({"sub": username, "exp": int(expires.timestamp())}).encode())
    sig = hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}", expires


def verify_token(token: str) -> Optional[dict]:
    try:
        body, sig = token.split(".", 1)
        expected = hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        payload = json.loads(_unb64(body))
        if payload.get("exp", 0) < time.time():
            return None
        return payload
    except Exception:
        return None


def require_auth(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    api_key: Optional[str] = Depends(api_key_scheme),
) -> str:
    """Returns the caller's role: 'admin' or 'kiosk'."""
    if not AUTH_REQUIRED:
        return "admin"
    if creds and verify_token(creds.credentials):
        return "admin"
    if api_key and KIOSK_API_KEY and hmac.compare_digest(api_key.encode(), KIOSK_API_KEY.encode()):
        return "kiosk"
    raise HTTPException(401, "not logged in")


def require_admin(role: str = Depends(require_auth)) -> str:
    if role != "admin":
        raise HTTPException(403, "admin login required")
    return role

# -----------------------------------------------------------------------------
# Schemas
# -----------------------------------------------------------------------------

class LoginRequest(BaseModel):
    username: str
    password: str


ShortName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
FullName = Annotated[str, StringConstraints(max_length=256)]


def validate_serial(serial: str) -> str:
    if serial in {".", ".."}:
        raise ValueError("serial number cannot be a dot segment")
    return serial


NewSerial = Annotated[ShortName, AfterValidator(validate_serial)]


class CreateType(BaseModel):
    name: ShortName


class CreateUser(BaseModel):
    username: ShortName
    full_name: Optional[FullName] = None


class UpdateUser(BaseModel):
    full_name: Optional[FullName] = None


class CreateItem(BaseModel):
    serial_number: NewSerial
    type_id: int


class TxRequest(BaseModel):
    user_id: int
    serial_number: str
    qty: int = 1  # each serial number is one physical item, so this must be 1
    note: Optional[str] = None


CheckoutHours = Literal[6, 12]


class CheckoutRequest(TxRequest):
    checkout_hours: CheckoutHours


class ScanRequest(BaseModel):
    user_id: int
    serial_number: str
    scan_id: uuid.UUID = Field(description="Use a new ID for each scan and reuse it for retries.")
    checkout_hours: Optional[CheckoutHours] = None


class TxOut(BaseModel):
    id: int
    sku: str
    type_id: int
    type_name: str
    user_id: int
    user_name: str
    quantity: int
    note: Optional[str]
    created_at: datetime


class FaceRegisterResponse(BaseModel):
    message: str
    user_id: int
    image_url: Optional[str] = None


class FaceEmbeddingIn(BaseModel):
    embedding: List[float]

    @field_validator("embedding")
    @classmethod
    def validate_embedding(cls, embedding: List[float]) -> List[float]:
        if normalized_embedding(embedding) is None:
            raise ValueError("embedding must contain 512 finite values and have a nonzero norm")
        return embedding


class FaceRecognizeResponse(BaseModel):
    recognized: bool
    face_found: bool = True
    user_id: Optional[int] = None
    username: Optional[str] = None
    full_name: Optional[str] = None
    distance: Optional[float] = None

# -----------------------------------------------------------------------------
# Models
# -----------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(128), unique=True, nullable=False)
    full_name = Column(String(256), nullable=True)
    image_url = Column(Text, nullable=True)   # legacy photo URL, used during schema upgrades
    image_key = Column(Text, nullable=True)   # path relative to the photo folder
    face_embedding = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Type(Base):
    __tablename__ = "types"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), unique=True, nullable=False)
    quantity = Column(Integer, nullable=False, default=0)  # items of this type in the armory
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (CheckConstraint("quantity >= 0", name="type_quantity_non_negative"),)


class Item(Base):
    __tablename__ = "items"

    serial_number = Column(String(128), primary_key=True)
    type_id = Column(Integer, ForeignKey("types.id"), nullable=False)
    type_name = Column(String(128), nullable=False)
    holder_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # NULL = in the armory
    taken_at = Column(DateTime(timezone=True), nullable=True)
    due_at = Column(DateTime(timezone=True), nullable=True)

    holder = relationship("User")


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sku = Column(String(128), ForeignKey("items.serial_number"), nullable=False)
    type_id = Column(Integer, ForeignKey("types.id"), nullable=False)
    type_name = Column(String(128), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    user_name = Column(String(256), nullable=False)
    quantity = Column(Integer, nullable=False)   # -1 take, +1 return
    note = Column(Text, nullable=True)
    scan_id = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User")
    type = relationship("Type")
    item = relationship("Item")

# -----------------------------------------------------------------------------
# Startup: wait for services, create/upgrade tables
# -----------------------------------------------------------------------------

def wait_for_db(attempts: int = 30):
    for i in range(attempts):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except OperationalError:
            log.info("database not ready, retrying (%d/%d)", i + 1, attempts)
            time.sleep(2)
    raise RuntimeError("database did not become ready")


def migrate_schema():
    """Create tables, and upgrade databases made by older versions of this API."""
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        holder_missing = conn.execute(text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'items' AND column_name = 'holder_user_id'"
        )).first() is None

        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS image_key TEXT"))
        conn.execute(text(
            "ALTER TABLE items ADD COLUMN IF NOT EXISTS holder_user_id INTEGER REFERENCES users(id)"
        ))
        conn.execute(text("ALTER TABLE items ADD COLUMN IF NOT EXISTS taken_at TIMESTAMPTZ"))
        conn.execute(text("ALTER TABLE items ADD COLUMN IF NOT EXISTS due_at TIMESTAMPTZ"))
        conn.execute(text("ALTER TABLE transactions ADD COLUMN IF NOT EXISTS scan_id VARCHAR(36)"))
        conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS transactions_scan_id_idx "
            "ON transactions (scan_id) WHERE scan_id IS NOT NULL"
        ))

        # Old rows stored a photo link; recover the relative path from it.
        conn.execute(
            text(
                "UPDATE users SET image_key = substring(image_url from :pattern) "
                "WHERE image_key IS NULL AND image_url IS NOT NULL"
            ),
            {"pattern": rf"/({PHOTO_KEY_PATTERN})(?:\?|$)"},
        )

        if holder_missing:
            log.info("upgrading items: deriving who holds each item from transaction history")
            conn.execute(text("""
                UPDATE items i
                   SET holder_user_id = t.user_id, taken_at = t.created_at
                  FROM (SELECT DISTINCT ON (sku) sku, user_id, quantity, created_at
                          FROM transactions
                      ORDER BY sku, created_at DESC, id DESC) t
                 WHERE t.sku = i.serial_number AND t.quantity < 0
            """))
            conn.execute(text("""
                UPDATE types ty
                   SET quantity = (SELECT count(*) FROM items i
                                    WHERE i.type_id = ty.id AND i.holder_user_id IS NULL)
            """))


@app.on_event("startup")
def startup():
    wait_for_db()
    migrate_schema()
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    log.info("Warming the face detector and embedding model")
    embedding = compute_embedding(np.zeros((224, 224, 3), dtype=np.uint8), enforce_detection=False)
    if normalized_embedding(embedding) is None:
        raise RuntimeError("Face model warm-up did not produce a valid embedding")
    log.info("Face detector and embedding model are ready")

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------

def get_session():
    return SessionLocal()


def normalized_embedding(values) -> Optional[np.ndarray]:
    try:
        vector = np.asarray(values, dtype=np.float64)
    except (TypeError, ValueError, OverflowError):
        return None
    if vector.shape != (512,) or not np.isfinite(vector).all():
        return None
    scale = np.max(np.abs(vector))
    if scale == 0:
        return None
    scaled = vector / scale
    return scaled / np.linalg.norm(scaled)


def decode_image(data: bytes):
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "could not read the image file")
    return img


def compute_embedding(img, *, enforce_detection: bool = True) -> Optional[List[float]]:
    """Face embedding for the first face in the image, or None if no face is found."""
    # Model initialization and inference both share one slot per API process.
    if not FACE_INFERENCE_SLOT.acquire(timeout=FACE_QUEUE_TIMEOUT_SECONDS):
        raise HTTPException(503, "face recognition is busy; try again", headers={"Retry-After": "1"})
    try:
        reps = DeepFace.represent(
            img_path=img,
            model_name="Facenet512",
            detector_backend="retinaface",
            enforce_detection=enforce_detection,
        )
    except ValueError:
        if not enforce_detection:
            raise
        return None  # DeepFace raises ValueError when no face is detected
    finally:
        FACE_INFERENCE_SLOT.release()
    if not reps or reps[0].get("embedding") is None:
        return None
    return reps[0]["embedding"]


def embedding_from_upload(data: bytes) -> List[float]:
    emb = compute_embedding(decode_image(data))
    if emb is None:
        raise HTTPException(400, "no face found in the photo: use a clear, front-facing photo")
    return emb


def ensure_face_not_taken(sess, embedding: List[float], user_id: Optional[int]):
    """Refuse a face that already belongs to another user: the kiosk could pick the wrong person."""
    # Serialize enrollment checks so simultaneous uploads cannot both claim the same face.
    sess.execute(text("SELECT pg_advisory_xact_lock(512, 1)"))
    match = match_face(sess, embedding, exclude_user_id=user_id)
    if match.recognized:
        raise HTTPException(
            409, f"this face is already registered to {match.full_name or match.username} (user #{match.user_id})"
        )


def match_face(sess, embedding: List[float], exclude_user_id: Optional[int] = None) -> FaceRecognizeResponse:
    query_vector = normalized_embedding(embedding)
    if query_vector is None:
        return FaceRecognizeResponse(recognized=False)
    stmt = select(User).where(User.face_embedding.isnot(None))
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    users = sess.execute(stmt).scalars().all()
    best_user, best_dist = None, None
    for u in users:
        reference = normalized_embedding(u.face_embedding)
        if reference is None:
            continue
        dist = 1.0 - float(np.clip(query_vector @ reference, -1.0, 1.0))
        if best_dist is None or dist < best_dist:
            best_user, best_dist = u, dist
    if best_user is not None and best_dist < FACE_THRESHOLD:
        return FaceRecognizeResponse(
            recognized=True, user_id=best_user.id, username=best_user.username,
            full_name=best_user.full_name, distance=best_dist,
        )
    return FaceRecognizeResponse(recognized=False, distance=best_dist)


def user_out(u: User, request: Request) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "full_name": u.full_name,
        "image_url": photo_url(u.image_key, request),
        "has_face": normalized_embedding(u.face_embedding) is not None,
    }


def item_out(item: Item) -> dict:
    holder = item.holder
    checked_out = item.holder_user_id is not None
    now = datetime.now(timezone.utc)
    due_at = item.due_at if checked_out else None
    taken_at = item.taken_at if checked_out else None
    return {
        "serial_number": item.serial_number,
        "type_id": item.type_id,
        "type_name": item.type_name,
        "status": "out" if checked_out else "in",
        "holder_user_id": item.holder_user_id,
        "holder_name": (holder.full_name or holder.username) if holder else None,
        "taken_at": taken_at,
        "due_at": due_at,
        "overdue": due_at is not None and now >= due_at,
        "checked_out_seconds": max(0, int((now - taken_at).total_seconds())) if taken_at else None,
    }

# -----------------------------------------------------------------------------
# Health & login
# -----------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok", "auth_required": AUTH_REQUIRED}


@app.post("/login")
def login(payload: LoginRequest):
    if not ADMIN_PASSWORD:
        raise HTTPException(400, "login is turned off (AUTH_REQUIRED=false)")
    ok_user = hmac.compare_digest(payload.username.encode(), ADMIN_USERNAME.encode())
    ok_pass = hmac.compare_digest(payload.password.encode(), ADMIN_PASSWORD.encode())
    if not (ok_user and ok_pass):
        raise HTTPException(401, "wrong username or password")
    token, expires = make_token(payload.username)
    return {"token": token, "expires_at": expires}

# -----------------------------------------------------------------------------
# Users
# -----------------------------------------------------------------------------

@app.post("/users", dependencies=[Depends(require_admin)])
def create_user(payload: CreateUser):
    with get_session() as sess:
        u = User(username=payload.username.strip(), full_name=payload.full_name)
        sess.add(u)
        try:
            sess.commit()
            sess.refresh(u)
            return {"id": u.id, "username": u.username}
        except IntegrityError:
            sess.rollback()
            raise HTTPException(400, "username already exists")


@app.post("/users/with_photo", dependencies=[Depends(require_admin)])
def create_user_with_photo(
    request: Request,
    username: ShortName = Form(...),
    full_name: Optional[FullName] = Form(None),
    file: UploadFile = File(...),
):
    data = file.file.read()
    if not data:
        raise HTTPException(400, "empty file")

    embedding = embedding_from_upload(data)
    with get_session() as sess:
        ensure_face_not_taken(sess, embedding, None)
        user = User(username=username, full_name=full_name)
        sess.add(user)
        try:
            sess.flush()
        except IntegrityError:
            sess.rollback()
            raise HTTPException(400, "username already exists")

        photo_key = save_photo(data)
        user.image_key = photo_key
        user.face_embedding = embedding
        committed = False
        try:
            sess.commit()
            committed = True
        finally:
            if not committed:
                sess.rollback()
                try:
                    (PHOTO_DIR / photo_key).unlink(missing_ok=True)
                except OSError:
                    log.exception("Could not remove photo after failed user creation")

        return {
            "id": user.id,
            "username": user.username,
            "image_url": photo_url(photo_key, request),
            "has_face": True,
        }


@app.get("/users", dependencies=[Depends(require_admin)])
def list_users(request: Request):
    with get_session() as sess:
        users = sess.execute(select(User).order_by(User.id)).scalars().all()
        return [user_out(u, request) for u in users]


@app.patch("/users/{user_id}", dependencies=[Depends(require_admin)])
def update_user(user_id: int, payload: UpdateUser, request: Request):
    with get_session() as sess:
        u = sess.get(User, user_id)
        if not u:
            raise HTTPException(404, "user not found")
        u.full_name = payload.full_name
        sess.commit()
        return user_out(u, request)


@app.delete("/users/{user_id}", dependencies=[Depends(require_admin)])
def delete_user(user_id: int):
    with get_session() as sess:
        u = sess.get(User, user_id)
        if not u:
            raise HTTPException(404, "user not found")
        holding = sess.execute(select(func.count()).select_from(Item).where(Item.holder_user_id == user_id)).scalar()
        if holding:
            raise HTTPException(409, f"user still holds {holding} item(s); return them first")
        history = sess.execute(select(func.count()).select_from(Transaction).where(Transaction.user_id == user_id)).scalar()
        if history:
            raise HTTPException(409, "user has transaction history and cannot be deleted")
        sess.delete(u)
        sess.commit()
        return {"deleted": user_id}


@app.post("/users/{user_id}/upload_reference", dependencies=[Depends(require_admin)])
def upload_reference(
    user_id: int,
    request: Request,
    file: UploadFile = File(...),
    full_name: Optional[FullName] = Form(None),
    update_name: bool = Form(False),
):
    """Store the user's reference photo AND the face data the kiosk recognises them by."""
    data = file.file.read()
    if not data:
        raise HTTPException(400, "empty file")

    with get_session() as sess:
        user = sess.get(User, user_id)
        if not user:
            raise HTTPException(404, "user not found")

        embedding = embedding_from_upload(data)  # refuse photos without a face before storing anything
        ensure_face_not_taken(sess, embedding, user_id)
        photo_key = save_photo(data)
        user.image_key = photo_key
        user.face_embedding = embedding
        if update_name:
            user.full_name = full_name
        sess.commit()
        return {
            "user_id": user.id,
            "image_url": photo_url(photo_key, request),
            "object_key": photo_key,
            "has_face": True,
        }

# -----------------------------------------------------------------------------
# Faces
# -----------------------------------------------------------------------------

@app.post("/register", response_model=FaceRegisterResponse, dependencies=[Depends(require_admin)])
def face_register(
    request: Request,
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)] = Query(...),
    user_id: Optional[int] = Query(None),
    file: UploadFile = File(...),
):
    """Create (or update, with user_id) a user from a face photo."""
    data = file.file.read()
    if not data:
        raise HTTPException(400, "empty file")

    embedding = embedding_from_upload(data)
    with get_session() as sess:
        ensure_face_not_taken(sess, embedding, user_id)
        if user_id is None:
            username = name.lower().replace(" ", "_")
            if len(username) > 128:
                raise HTTPException(422, "generated username exceeds 128 characters")
            u = User(username=username, full_name=name)
            sess.add(u)
        else:
            u = sess.get(User, user_id)
            if not u:
                raise HTTPException(404, "user not found")
            u.full_name = name
        try:
            sess.flush()  # Check database constraints before saving the photo.
        except IntegrityError:
            sess.rollback()
            raise HTTPException(400, "username already exists")
        photo_key = save_photo(data)
        u.image_key = photo_key
        u.face_embedding = embedding
        user_id = u.id
        sess.commit()

        return {"message": "User registered", "user_id": user_id, "image_url": photo_url(photo_key, request)}


@app.post("/users/{user_id}/face_embedding", dependencies=[Depends(require_admin)])
def set_face_embedding(user_id: int, payload: FaceEmbeddingIn):
    with get_session() as sess:
        u = sess.get(User, user_id)
        if not u:
            raise HTTPException(404, "user not found")
        ensure_face_not_taken(sess, payload.embedding, user_id)
        u.face_embedding = payload.embedding
        sess.commit()
        return {"message": "embedding saved", "user_id": u.id}


@app.post("/recognize", response_model=FaceRecognizeResponse, dependencies=[Depends(require_auth)])
def face_recognize(payload: FaceEmbeddingIn):
    """Match a face embedding computed by the client."""
    with get_session() as sess:
        return match_face(sess, payload.embedding)


@app.post("/recognize_image", response_model=FaceRecognizeResponse, dependencies=[Depends(require_auth)])
def face_recognize_image(file: UploadFile = File(...)):
    """Match a camera frame. Used by the kiosk, so it needs no face model of its own."""
    data = file.file.read()
    if not data:
        raise HTTPException(400, "empty file")
    emb = compute_embedding(decode_image(data))
    if emb is None:
        return FaceRecognizeResponse(recognized=False, face_found=False)
    with get_session() as sess:
        return match_face(sess, emb)

# -----------------------------------------------------------------------------
# Types
# -----------------------------------------------------------------------------

@app.post("/types", dependencies=[Depends(require_admin)])
def create_type(payload: CreateType):
    with get_session() as sess:
        t = Type(name=payload.name.strip())
        sess.add(t)
        try:
            sess.commit()
            sess.refresh(t)
            return {"id": t.id, "name": t.name, "quantity": t.quantity}
        except IntegrityError:
            sess.rollback()
            raise HTTPException(400, "type already exists")


@app.get("/types", dependencies=[Depends(require_admin)])
def list_types():
    with get_session() as sess:
        rows = sess.execute(select(Type).order_by(Type.id)).scalars().all()
        totals = dict(sess.execute(select(Item.type_id, func.count()).group_by(Item.type_id)).all())
        return [
            {
                "id": t.id,
                "name": t.name,
                "quantity": t.quantity,           # in the armory
                "total": totals.get(t.id, 0),     # all items of this type
                "created_at": t.created_at,
            }
            for t in rows
        ]


@app.delete("/types/{type_id}", dependencies=[Depends(require_admin)])
def delete_type(type_id: int):
    with get_session() as sess:
        t = sess.get(Type, type_id)
        if not t:
            raise HTTPException(404, "type not found")
        count = sess.execute(select(func.count()).select_from(Item).where(Item.type_id == type_id)).scalar()
        if count:
            raise HTTPException(409, f"type still has {count} item(s); delete them first")
        sess.delete(t)
        sess.commit()
        return {"deleted": type_id}

# -----------------------------------------------------------------------------
# Items
# -----------------------------------------------------------------------------

@app.post("/items", dependencies=[Depends(require_admin)])
def create_item(payload: CreateItem):
    with get_session() as sess:
        type_obj = sess.execute(select(Type).where(Type.id == payload.type_id).with_for_update()).scalar_one_or_none()
        if type_obj is None:
            raise HTTPException(404, "type not found")
        item = Item(serial_number=payload.serial_number.strip(), type_id=type_obj.id, type_name=type_obj.name)
        sess.add(item)
        try:
            type_obj.quantity += 1  # a new item starts in the armory
            sess.commit()
            return {
                "serial_number": item.serial_number,
                "type_id": item.type_id,
                "type_name": item.type_name,
                "new_type_quantity": type_obj.quantity,
            }
        except IntegrityError:
            sess.rollback()
            raise HTTPException(400, "serial number already exists")


@app.get("/items", dependencies=[Depends(require_admin)])
def list_items():
    with get_session() as sess:
        items = sess.execute(select(Item).order_by(Item.serial_number)).scalars().all()
        return [item_out(i) for i in items]


@app.get("/items/{serial_number:path}", dependencies=[Depends(require_auth)])
def get_item(serial_number: str):
    with get_session() as sess:
        item = sess.get(Item, serial_number)
        if not item:
            raise HTTPException(404, f"item not found: {serial_number}")
        return item_out(item)


@app.delete("/items/{serial_number:path}", dependencies=[Depends(require_admin)])
def delete_item(serial_number: str):
    with get_session() as sess:
        item = sess.execute(select(Item).where(Item.serial_number == serial_number).with_for_update()).scalar_one_or_none()
        if not item:
            raise HTTPException(404, f"item not found: {serial_number}")
        if item.holder_user_id:
            raise HTTPException(409, "item is checked out; return it first")
        history = sess.execute(select(func.count()).select_from(Transaction).where(Transaction.sku == serial_number)).scalar()
        if history:
            raise HTTPException(409, "item has transaction history and cannot be deleted")
        type_row = sess.execute(select(Type).where(Type.id == item.type_id).with_for_update()).scalar_one()
        type_row.quantity -= 1
        sess.delete(item)
        sess.commit()
        return {"deleted": serial_number}

# -----------------------------------------------------------------------------
# Take / return
# -----------------------------------------------------------------------------

def _record_transaction(
    user_id: int,
    serial_number: str,
    action: Optional[str],
    note: Optional[str],
    scan_id: Optional[uuid.UUID] = None,
    *,
    checkout_hours: Optional[CheckoutHours] = None,
):
    """Choose the action for a kiosk scan while holding the item lock."""
    with get_session() as sess:
        if scan_id is not None:
            # Serialize retries before looking up the transaction, even if the payload changed.
            lock_key = int.from_bytes(scan_id.bytes[:8], byteorder="big", signed=True)
            sess.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key})
            previous = sess.execute(
                select(Transaction).where(Transaction.scan_id == str(scan_id))
            ).scalar_one_or_none()
            if previous is not None:
                if previous.user_id != user_id or previous.sku != serial_number:
                    raise HTTPException(409, "scan ID was already used for a different user or item")
                return previous

        user = sess.get(User, user_id)
        if not user:
            raise HTTPException(404, f"user not found: {user_id}")

        item = sess.execute(select(Item).where(Item.serial_number == serial_number).with_for_update()).scalar_one_or_none()
        if not item:
            raise HTTPException(404, f"item not found: {serial_number}")

        if action is None:
            # Supplying a duration explicitly requests a checkout. A change in the
            # holder while the kiosk prompts must never turn that into a return.
            action = "return" if checkout_hours is None and item.holder_user_id == user_id else "take"
            note = f"kiosk {action}"

        type_row = sess.execute(select(Type).where(Type.id == item.type_id).with_for_update()).scalar_one()

        if action == "take":
            if item.holder_user_id is not None:
                holder = item.holder
                raise HTTPException(409, f"{serial_number} is already taken by {holder.full_name or holder.username}")
            if checkout_hours is None:
                raise HTTPException(422, {
                    "code": "checkout_duration_required",
                    "message": "Choose a checkout period of 6 or 12 hours.",
                })
            item.holder_user_id = user.id
            item.taken_at = datetime.now(timezone.utc)
            item.due_at = item.taken_at + timedelta(hours=checkout_hours)
            change = -1
        else:
            if item.holder_user_id is None:
                raise HTTPException(409, f"{serial_number} is already in the armory")
            if item.holder_user_id != user.id:
                holder = item.holder
                on_behalf = f"returned on behalf of {holder.full_name or holder.username}"
                note = f"{note} ({on_behalf})" if note else on_behalf
            item.holder_user_id = None
            item.taken_at = None
            item.due_at = None
            change = 1

        type_row.quantity += change
        tx = Transaction(
            sku=item.serial_number,
            type_id=type_row.id,
            type_name=type_row.name,
            user_id=user.id,
            user_name=user.full_name or user.username,
            quantity=change,
            note=note,
            scan_id=str(scan_id) if scan_id is not None else None,
        )
        sess.add(tx)
        sess.commit()
        sess.refresh(tx)
        return tx


def _check_qty(qty: int):
    if qty != 1:
        raise HTTPException(400, "each serial number is one item, so qty must be 1")


@app.post("/take", response_model=TxOut, dependencies=[Depends(require_admin)])
def take(payload: CheckoutRequest):
    _check_qty(payload.qty)
    return _record_transaction(
        payload.user_id, payload.serial_number, "take", payload.note, checkout_hours=payload.checkout_hours,
    )


@app.post("/return", response_model=TxOut, dependencies=[Depends(require_admin)])
def return_item(payload: TxRequest):
    _check_qty(payload.qty)
    return _record_transaction(payload.user_id, payload.serial_number, "return", payload.note)


@app.post("/scan", dependencies=[Depends(require_auth)])
def scan(payload: ScanRequest):
    """Return the holder's item or check an available item out with a selected duration."""
    tx = _record_transaction(
        payload.user_id, payload.serial_number, None, None, payload.scan_id, checkout_hours=payload.checkout_hours,
    )
    action = "return" if tx.quantity > 0 else "take"
    return {"action": action, "transaction": TxOut.model_validate(tx, from_attributes=True)}

# -----------------------------------------------------------------------------
# Transactions
# -----------------------------------------------------------------------------

@app.get("/transactions", response_model=List[TxOut], dependencies=[Depends(require_admin)])
def list_transactions(limit: int = Query(100, ge=1, le=1000)):
    with get_session() as sess:
        return sess.execute(
            select(Transaction).order_by(Transaction.created_at.desc(), Transaction.id.desc()).limit(limit)
        ).scalars().all()


@app.get("/transactions/search", response_model=List[TxOut], dependencies=[Depends(require_admin)])
def search_transactions(
    start: Optional[str] = Query(None, description="ISO datetime string, inclusive (e.g. 2025-11-01T00:00:00Z)"),
    end: Optional[str] = Query(None, description="ISO datetime string, inclusive"),
    user_id: Optional[int] = Query(None),
    type_id: Optional[int] = Query(None),
    sku: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
):
    def _parse(dt_str: Optional[str]) -> Optional[datetime]:
        if not dt_str:
            return None
        try:
            return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        except Exception:
            raise HTTPException(400, f"invalid datetime format: {dt_str}")

    start_dt, end_dt = _parse(start), _parse(end)

    with get_session() as sess:
        stmt = select(Transaction).order_by(Transaction.created_at.desc(), Transaction.id.desc())
        if start_dt:
            stmt = stmt.where(Transaction.created_at >= start_dt)
        if end_dt:
            stmt = stmt.where(Transaction.created_at <= end_dt)
        if user_id:
            stmt = stmt.where(Transaction.user_id == user_id)
        if type_id:
            stmt = stmt.where(Transaction.type_id == type_id)
        if sku:
            stmt = stmt.where(Transaction.sku == sku)
        return sess.execute(stmt.limit(limit)).scalars().all()
