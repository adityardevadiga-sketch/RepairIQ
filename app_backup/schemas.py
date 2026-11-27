from typing import Literal, Optional
from pydantic import BaseModel, Field

EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class Login(BaseModel):
    role: Literal["customer", "repairer"]
    email: str
    password: str


class CustomerRegister(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=7, max_length=15)
    email: str = Field(pattern=EMAIL, max_length=120)
    password: str = Field(min_length=6, max_length=72)
    location_id: int


class RepairerRegister(CustomerRegister):
    """`name` is the technician's name."""
    shop_name: str = Field(min_length=1, max_length=100)
    specialization: Literal["Smartphone", "Laptop", "Both"]
    experience_years: int = Field(ge=0, le=60)


class RequestCreate(BaseModel):
    device_model_id: int
    reported_fault_id: int
    preferred_location_id: int
    device_serial_no: Optional[str] = Field(default=None, max_length=40)
    problem_description: str = Field(min_length=5)


class SelectRepairer(BaseModel):
    repairer_id: int
