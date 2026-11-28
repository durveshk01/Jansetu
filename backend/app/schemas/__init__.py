from pydantic import BaseModel, EmailStr, Field


class Register(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10)
    phone: str = ""
    city: str = ""
    state: str = ""
    language: str = "en"


class Login(BaseModel):
    email: EmailStr
    password: str


class ComplaintIn(BaseModel):
    title: str = Field(min_length=5, max_length=180)
    description: str = Field(min_length=10, max_length=10000)
    category: str = "Other civic problems"
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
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


class TriageIn(BaseModel):
    description: str = Field(min_length=1, max_length=10000)
    category: str = Field(default="", max_length=80)
    affected_people: int = Field(default=1, ge=1, le=100000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class QuestionIn(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    language: str = Field(default="en", pattern="^(en|hi|mr)$")


class TranslationIn(BaseModel):
    text: str = Field(max_length=10000)
    target_language: str = Field(default="en", max_length=20)
