
from pydantic import BaseModel, EmailStr, Field
from typing import Literal


# User registration
class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=2, max_length=100)
    city: str
    diet: Literal["veg", "nonveg", "jain", "eggetarian"] = "veg"
    allergens: list[str] = []
    default_budget: float = Field(default=500, gt=0)


# User login
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# Evaluation token profile
class EvalTokenRequest(BaseModel):
    diet: Literal["veg", "nonveg", "jain", "eggetarian"]
    allergens: list[str] = []
    city: str
    budget: float = Field(default=500, gt=0)


# JWT response
class TokenResponse(BaseModel):
    token: str
    token_type: str = "bearer"


# General user response
class UserResponse(BaseModel):
    id: int
    email: str | None
    name: str | None
    city: str
    diet: str
