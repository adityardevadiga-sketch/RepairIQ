from datetime import date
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


class DiagnosisCreate(BaseModel):
    diagnosed_fault_id: int
    estimated_cost: float = Field(ge=0, le=10_000_000)
    findings: str = Field(min_length=3, max_length=2000)


class Decision(BaseModel):
    decision: Literal["Approved", "Rejected"]


class StartRepair(BaseModel):
    labour_cost: float = Field(default=0, ge=0, le=10_000_000)


class PartUse(BaseModel):
    part_id: int
    quantity: int = Field(default=1, ge=1, le=100)
    unit_cost: Optional[float] = Field(default=None, ge=0, description="Defaults to the part's list price")


class CompleteRepair(BaseModel):
    repair_result: Literal["Successful", "Partially Successful", "Failed"]
    payment_status: Literal["Pending", "Paid"] = "Pending"
    labour_cost: Optional[float] = Field(default=None, ge=0, le=10_000_000, description="Keeps the current labour cost if omitted")
    completion_date: Optional[date] = Field(default=None, description="Defaults to today")
    warranty_days: int = Field(default=0, ge=0, le=3650, description="0 means no warranty")
    warranty_terms: Optional[str] = Field(default=None, max_length=500)


class FeedbackCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comments: Optional[str] = Field(default=None, max_length=1000)


class Restock(BaseModel):
    part_id: int
    quantity: int = Field(ge=1, le=10000)


class RepairNoteCreate(BaseModel):
    symptoms: list[str] = Field(default_factory=list, max_length=20)
    diagnostic_steps: list[str] = Field(default_factory=list, max_length=20)
    technician_tips: Optional[str] = Field(default=None, max_length=1000)
    tags: list[str] = Field(default_factory=list, max_length=15)


class OutcomeVerification(BaseModel):
    status: Literal["Confirmed", "Disputed"]
    note: Optional[str] = Field(default=None, max_length=500)
