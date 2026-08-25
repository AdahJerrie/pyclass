from datetime import datetime, timedelta, timezone
from typing import Annotated
import jwt
from jwt.exceptions import InvalidTokenError
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from pwdlib import PasswordHash

# Security configuration (move SECRET_KEY to an environment variable in production)
SECRET_KEY = "replace-with-hex-string"
ALGORITHM = "algorithm-name"  # e.g., "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

app = FastAPI()
password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

# --- Models ---
class Item(BaseModel):
    name: str
    price: float
    in_stock: bool = True

class UserCreate(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

# --- In-Memory Databases ---
users_db: dict[str, dict] = {}
items_db: dict[int, dict] = {
    1: {"name": "Laptop", "price": 999.99, "in_stock": True}
}

# --- Auth Helpers ---
def create_access_token(data: dict, expires_delta: timedelta) -> str:
    to_encode = data.copy()
    to_encode["exp"] = datetime.now(timezone.utc) + expires_delta
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]) -> str:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str | None = payload.get("sub")
        if username is None or username not in users_db:
            raise credentials_exception
        return username
    except InvalidTokenError:
        raise credentials_exception

# --- Auth Endpoints ---
@app.post("/register", status_code=201)
def register(user: UserCreate):
    if user.username in users_db:
        raise HTTPException(status_code=400, detail="Username already registered")
    users_db[user.username] = {
        "username": user.username,
        "hashed_password": password_hash.hash(user.password),
    }
    return {"message": "User created successfully"}

@app.post("/token", response_model=Token)
def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()]):
    user = users_db.get(form_data.username)
    if not user or not password_hash.verify(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(data={"sub": user["username"]}, expires_delta=token_expires)
    return {"access_token": access_token, "token_type": "bearer"}

# --- Item Endpoints (Protected Write Routes) ---
@app.get("/items")
def get_all_items():
    return items_db

@app.post("/items", status_code=201)
def create_item(item: Item, current_user: Annotated[str, Depends(get_current_user)]):
    new_id = max(items_db.keys(), default=0) + 1
    items_db[new_id] = {**item.model_dump(), "created_by": current_user}
    return {"id": new_id, **items_db[new_id]}

@app.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int, current_user: Annotated[str, Depends(get_current_user)]):
    if item_id not in items_db:
        raise HTTPException(status_code=404, detail="Item not found")
    del items_db[item_id]
