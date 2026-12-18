import os
from datetime import datetime, timezone
from typing import Generator
import httpx
from fastapi import FastAPI, Depends, HTTPException, Header
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Integer, DateTime, Numeric, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session, sessionmaker
from jose import jwt, JWTError

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://app:app@localhost:5432/order_db")
JWT_SECRET = os.getenv("JWT_SECRET", "CHANGE_THIS_DEVELOPMENT_SECRET")
PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://localhost:8002")
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)

class Base(DeclarativeBase): pass
class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    product_id: Mapped[int] = mapped_column(Integer)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(30), default="created")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class OrderCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100)

class OrderOut(BaseModel):
    id: int
    user_id: int
    product_id: int
    quantity: int
    unit_price: float
    status: str
    created_at: datetime
    model_config = {"from_attributes": True}

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try: yield db
    finally: db.close()

def current_user(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "): raise HTTPException(401, "Bearer token required")
    try:
        payload = jwt.decode(authorization[7:], JWT_SECRET, algorithms=["HS256"])
        return int(payload["sub"])
    except (JWTError, KeyError, ValueError, TypeError):
        raise HTTPException(401, "Invalid or expired token")

app = FastAPI(title="Order Service", version="1.0.0")

@app.on_event("startup")
def startup(): Base.metadata.create_all(bind=engine)

@app.get("/health")
def health(): return {"service": "order", "status": "ok"}

@app.post("/orders", response_model=OrderOut, status_code=201)
def create_order(data: OrderCreate, user_id: int = Depends(current_user), db: Session = Depends(get_db)):
    try:
        response = httpx.get(f"{PRODUCT_SERVICE_URL}/products/{data.product_id}", timeout=5.0)
        response.raise_for_status()
        product = response.json()
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404: raise HTTPException(404, "Product not found")
        raise HTTPException(502, "Product service returned an error")
    except httpx.HTTPError:
        raise HTTPException(503, "Product service is unavailable")
    if product["stock"] < data.quantity: raise HTTPException(409, "Insufficient product stock")
    # Demo note: stock reservation and order persistence are not atomic across services.
    order = Order(user_id=user_id, product_id=data.product_id, quantity=data.quantity,
                  unit_price=product["price"], status="created")
    db.add(order); db.commit(); db.refresh(order)
    return order

@app.get("/orders", response_model=list[OrderOut])
def list_orders(user_id: int = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Order).where(Order.user_id == user_id).order_by(Order.id.desc())).all()
