from pydantic import BaseModel, Field
from typing import Optional


class ProfileCreate(BaseModel):
    name: str = Field(..., min_length=1)


class ProfileResponse(BaseModel):
    id: str
    name: str
    gender: Optional[str] = None
    gender_probability: Optional[float] = None
    sample_size: Optional[int] = None
    age: Optional[int] = None
    age_group: Optional[str] = None
    country_id: Optional[str] = None
    country_probability: Optional[float] = None
    created_at: str

    class Config:
        from_attributes = True


class ProfileListResponse(BaseModel):
    id: str
    name: str
    gender: Optional[str] = None
    age: Optional[int] = None
    age_group: Optional[str] = None
    country_id: Optional[str] = None

    class Config:
        from_attributes = True


class ProfileListResponseWrapper(BaseModel):
    status: str
    count: int
    page: int
    limit: int
    total: int
    pages: int
    data: list[ProfileListResponse]


class ProfileResponseWrapper(BaseModel):
    status: str
    data: ProfileResponse


class ProfileCreateResponseWrapper(BaseModel):
    status: str
    data: ProfileResponse
    message: Optional[str] = None


class PaginationParams(BaseModel):
    page: int = 1
    limit: int = 10


class ErrorResponse(BaseModel):
    status: str = "error"
    message: str