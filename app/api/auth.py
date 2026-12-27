import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.auth.login import authenticate
from app.auth.tokens import InvalidToken, create_token, read_token
from app.auth.users import get_user_by_id
from app.config import settings
from app.db import connect
from app.auth.throttle import LoginThrottle

router = APIRouter()
bearer = HTTPBearer(auto_error=False)
throttle = LoginThrottle()


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    username: str
    department: str


def unauthorized(detail):
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


@router.post(
    "/auth/login",
    response_model=TokenResponse,
    responses={
        401: {"description": "Kullanıcı adı veya parola hatalı"},
        429: {"description": "Çok fazla başarısız deneme; Retry-After başlığına bak"},
        503: {"description": "Veritabanına ulaşılamıyor"},
    },
)
def login(body: LoginRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    key = (client_ip, body.username.strip().lower())
    if throttle.is_blocked(key):
        raise HTTPException(
            status_code=429,
            detail="Çok fazla başarısız deneme. Lütfen daha sonra tekrar deneyin.",
            headers={"Retry-After": str(throttle.retry_after(key))},
        )
    try:
        with connect() as conn:
            user = authenticate(conn, body.username, body.password)
    except psycopg.OperationalError:
        raise HTTPException(status_code=503, detail="Veritabanına ulaşılamıyor")
    if user is None:
        throttle.record_failure(key)
        raise unauthorized("Kullanıcı adı veya parola hatalı")
    throttle.reset(key)
    token = create_token(user["id"], settings.jwt_secret, settings.jwt_expire_minutes)
    return TokenResponse(
        access_token=token,
        expires_in=settings.jwt_expire_minutes * 60,
        username=user["username"],
        department=user["department"],
    )


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if credentials is None:
        raise unauthorized("Giriş gerekli")
    try:
        user_id = read_token(credentials.credentials, settings.jwt_secret)
    except InvalidToken:
        raise unauthorized("Geçersiz veya süresi dolmuş oturum")
    try:
        with connect() as conn:
            user = get_user_by_id(conn, user_id)
    except psycopg.OperationalError:
        raise HTTPException(status_code=503, detail="Veritabanına ulaşılamıyor")
    if user is None or not user["is_active"]:
        raise unauthorized("Geçersiz veya süresi dolmuş oturum")
    return user