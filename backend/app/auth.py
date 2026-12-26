
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, UserProfile
from app.schemas import SignupRequest, LoginRequest, EvalTokenRequest
from app.security import (
    hash_password,
    verify_password,
    create_access_token
)

router = APIRouter()


# 1. User signup
@router.post("/api/auth/signup")
def signup(data: SignupRequest, db: Session = Depends(get_db)):

    existing_user = db.query(User).filter(
        User.email == data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    user = User(
        email=data.email,
        password_hash=hash_password(data.password)
    )

    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        name=data.name,
        city=data.city,
        diet=data.diet,
        allergens=data.allergens,
        default_budget=data.default_budget
    )

    db.add(profile)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)

    return {
        "message": "Signup successful",
        "token": token,
        "token_type": "bearer",
        "user_id": user.id
    }


# 2. User login
@router.post("/api/auth/login")
def login(data: LoginRequest, db: Session = Depends(get_db)):

    user = db.query(User).filter(
        User.email == data.email
    ).first()

    if (
        user is None
        or user.password_hash is None
        or not verify_password(data.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_access_token(user.id)

    return {
        "message": "Login successful",
        "token": token,
        "token_type": "bearer"
    }


# 3. Evaluation token endpoint
@router.post("/api/eval/token")
def evaluation_token(
    data: EvalTokenRequest,
    db: Session = Depends(get_db)
):

    # Create a fresh user for every evaluation request
    user = User()
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        city=data.city,
        diet=data.diet,
        allergens=data.allergens,
        default_budget=data.budget
    )

    db.add(profile)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)

    # Exact evaluation response format
    return {"token": token}
