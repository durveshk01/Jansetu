from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

Language = Literal["en", "hi", "mr"]


class ProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(default="", min_length=2, max_length=120)
    phone: str = Field(default="", max_length=30)
    city: str = Field(default="", max_length=100)
    state: str = Field(default="", max_length=100)
    language: Language = "en"
    email_updates: bool = False


class Register(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10)
    phone: str = Field(default="", max_length=30)
    city: str = Field(default="", max_length=100)
    state: str = Field(default="", max_length=100)
    language: Language = "en"


class Login(BaseModel):
    email: EmailStr
    password: str


class ChangePassword(BaseModel):
    current_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=10, max_length=72)


class Coordinates(BaseModel):
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def paired_coordinates(self) -> Self:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Supply both latitude and longitude")
        return self


class ComplaintIn(Coordinates):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=5, max_length=180)
    description: str = Field(min_length=10, max_length=10000)
    category: str = Field(default="Other civic problems", max_length=80)
    submission_key: UUID | None = None
    district: str = Field(default="", max_length=100)
    locality: str = Field(default="", max_length=100)
    location_text: str = Field(default="", max_length=255)
    affected_people: int = Field(default=1, ge=1, le=100000)


class StatusIn(BaseModel):
    status: str
    note: str = Field(default="", max_length=2000)


class AssignIn(BaseModel):
    department_id: str | None = None
    officer_id: str | None = None
    note: str = Field(default="", max_length=2000)


class FeedbackIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=2000)


class ReasonIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    reason: str = Field(default="", min_length=1, max_length=2000)


class TriageIn(Coordinates):
    description: str = Field(min_length=1, max_length=10000)
    category: str = Field(default="", max_length=80)
    affected_people: int = Field(default=1, ge=1, le=100000)


class QuestionIn(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    language: str = Field(default="en", pattern="^(en|hi|mr)$")


class TranslationIn(BaseModel):
    text: str = Field(max_length=10000)
    target_language: str = Field(default="en", max_length=20)
