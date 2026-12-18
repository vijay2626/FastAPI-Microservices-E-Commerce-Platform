import os, json
from typing import Generator
from fastapi import FastAPI, Depends, HTTPException, Header
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Integer, Numeric, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session, sessionmaker
from jose import jwt, JWTError
import redis

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://app:app@localhost:5432/product_db")
JWT_SECRET = os.getenv("JWT_SECRET", "CHANGE_THIS_DEVELOPMENT_SECRET")
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)
cache = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"), decode_responses=True)

class Base(DeclarativeBase): pass
class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    description: Mapped[str] = mapped_column(String(1000), default="")
    price: Mapped[float] = mapped_column(Numeric(10, 2))
    stock: Mapped[int] = mapped_column(Integer, default=0)

class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    price: float = Field(gt=0)
    stock: int = Field(ge=0)

class ProductOut(BaseModel):
    id: int
    name: str
    description: str
    price: float
    stock: int
    model_config = {"from_attributes": True}

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try: yield db
    finally: db.close()

def require_user(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required")
    try:
        payload = jwt.decode(authorization[7:], JWT_SECRET, algorithms=["HS256"])
        return {"id": int(payload["sub"]), "role": payload.get("role", "customer")}
    except (JWTError, KeyError, ValueError, TypeError):
        raise HTTPException(401, "Invalid or expired token")

def require_admin(user=Depends(require_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Administrator role required")
    return user

app = FastAPI(title="Product Service", version="1.0.0")

@app.on_event("startup")
def startup(): Base.metadata.create_all(bind=engine)

@app.get("/health")
def health(): return {"service": "product", "status": "ok"}

@app.post("/products", response_model=ProductOut, status_code=201)
def create_product(data: ProductCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    product = Product(**data.model_dump())
    db.add(product); db.commit(); db.refresh(product)
    try: cache.delete("products:list")
    except redis.RedisError: pass
    return product

@app.get("/products", response_model=list[ProductOut])
def list_products(db: Session = Depends(get_db)):
    try:
        cached = cache.get("products:list")
        if cached: return json.loads(cached)
    except redis.RedisError: pass
    products = db.scalars(select(Product).order_by(Product.id.desc())).all()
    result = [ProductOut.model_validate(p).model_dump() for p in products]
    try: cache.setex("products:list", 60, json.dumps(result))
    except redis.RedisError: pass
    return result

@app.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product: raise HTTPException(404, "Product not found")
    return product

@app.patch("/products/{product_id}/stock")
def update_stock(product_id: int, quantity: int, db: Session = Depends(get_db), _=Depends(require_admin)):
    product = db.get(Product, product_id)
    if not product: raise HTTPException(404, "Product not found")
    if product.stock + quantity < 0: raise HTTPException(409, "Insufficient stock")
    product.stock += quantity; db.commit()
    try: cache.delete("products:list")
    except redis.RedisError: pass
    return {"product_id": product.id, "stock": product.stock}
