from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: str
    status: str
    org_id: int | None
    last_login: datetime | None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    role: str


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: str | None = None
    status: str | None = None


class OrgCreate(BaseModel):
    name: str
    slug: str
    admin_email: EmailStr
    admin_full_name: str
    admin_password: str


class OrgUpdate(BaseModel):
    name: str | None = None
    status: str | None = None


class OrgOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    status: str
    created_at: datetime


class OrgWithAdminOut(BaseModel):
    org: OrgOut
    admin_user: UserOut


class ChatRequest(BaseModel):
    question: str
    conversation_id: int | None = None


class ChatResponse(BaseModel):
    conversation_id: int
    message_id: int
    answer: str
    sources: list[str]
    confidence: float


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    confidence: float | None
    created_at: datetime


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    started_at: datetime


class ConversationDetailOut(ConversationOut):
    messages: list[MessageOut]


class AnalyticsSummary(BaseModel):
    questions_this_week: int
    active_users: int
    failed_percentage: float


class TopQuestion(BaseModel):
    question: str
    count: int


class FailedQuestion(BaseModel):
    question: str
    count: int
    avg_confidence: float


class UsagePoint(BaseModel):
    date: str
    count: int


class FeedbackRequest(BaseModel):
    rating: str
    comment: str | None = None


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    message_id: int
    rating: str
    comment: str | None
    created_at: datetime


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    org_id: int
    title: str
    filename: str
    mime_type: str
    size_bytes: int
    status: str
    uploaded_by: int
    version: int
    created_at: datetime
