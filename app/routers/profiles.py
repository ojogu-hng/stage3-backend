from fastapi import APIRouter, HTTPException, Depends, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional
import io
import csv

from app.database import get_db
from app.models.profile import Profile
from app.schemas.profile import (
    ProfileCreate,
    ProfileResponse,
    ProfileListResponse,
    ProfileListResponseWrapper,
    ProfileResponseWrapper,
    ProfileCreateResponseWrapper,
    ErrorResponse
)
from app.services.auth import decode_token
from app.services.external_api import external_api_client, classify_age_group
from app.models.user import User

router = APIRouter(prefix="/api/v1/profiles", tags=["profiles"])


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth_header = request.headers.get("Authorization")
    
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = auth_header.replace("Bearer ", "")
    payload = decode_token(token)
    
    if not payload or payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid token")
    
    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return user


def require_role(required_role: str):
    def role_checker(user: User = Depends(get_current_user)) -> User:
        if required_role == "admin" and user.role != "admin":
            raise HTTPException(status_code=403, detail="Admin access required")
        return user
    return role_checker


@router.post("", status_code=201, response_model=ProfileCreateResponseWrapper)
async def create_profile(
    profile_data: ProfileCreate,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db)
):
    name = profile_data.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Missing or empty name")
    
    existing = db.query(Profile).filter(func.lower(Profile.name) == name.lower()).first()
    if existing:
        return ProfileCreateResponseWrapper(
            status="success",
            message="Profile already exists",
            data=ProfileResponse(**existing.to_dict())
        )
    
    try:
        api_data = await external_api_client.fetch_all(name)
    except Exception as e:
        raise HTTPException(status_code=502, detail=ErrorResponse(status="error", message=str(e)).model_dump())
    
    age_group = classify_age_group(api_data["age"])
    
    profile = Profile(
        name=name,
        gender=api_data["gender"],
        gender_probability=api_data["gender_probability"],
        sample_size=api_data["sample_size"],
        age=api_data["age"],
        age_group=age_group,
        country_id=api_data["country_id"],
        country_probability=api_data["country_probability"]
    )
    
    db.add(profile)
    db.commit()
    db.refresh(profile)
    
    return ProfileCreateResponseWrapper(
        status="success",
        data=ProfileResponse(**profile.to_dict())
    )


@router.get("/{profile_id}", response_model=ProfileResponseWrapper)
async def get_profile(
    profile_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = db.query(Profile).filter(Profile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail=ErrorResponse(status="error", message="Profile not found").model_dump())
    
    return ProfileResponseWrapper(
        status="success",
        data=ProfileResponse(**profile.to_dict())
    )


@router.get("", response_model=ProfileListResponseWrapper)
async def get_profiles(
    gender: Optional[str] = Query(None),
    country_id: Optional[str] = Query(None),
    age_group: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    sort_by: Optional[str] = Query("created_at"),
    sort_order: Optional[str] = Query("desc"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(Profile)
    
    if gender:
        query = query.filter(func.lower(Profile.gender) == gender.lower())
    if country_id:
        query = query.filter(func.lower(Profile.country_id) == country_id.lower())
    if age_group:
        query = query.filter(func.lower(Profile.age_group) == age_group.lower())
    if search:
        search_term = f"%{search.lower()}%"
        query = query.filter(func.lower(Profile.name).like(search_term))
    
    total = query.count()
    pages = (total + limit - 1) // limit
    
    if sort_by == "name":
        order_col = Profile.name
    elif sort_by == "age":
        order_col = Profile.age
    elif sort_by == "gender":
        order_col = Profile.gender
    else:
        order_col = Profile.created_at
    
    if sort_order == "asc":
        query = query.order_by(order_col.asc())
    else:
        query = query.order_by(order_col.desc())
    
    offset = (page - 1) * limit
    profiles = query.offset(offset).limit(limit).all()
    
    return ProfileListResponseWrapper(
        status="success",
        count=len(profiles),
        page=page,
        limit=limit,
        total=total,
        pages=pages,
        data=[ProfileListResponse(**p.to_dict()) for p in profiles]
    )


@router.delete("/{profile_id}", status_code=204)
async def delete_profile(
    profile_id: str,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db)
):
    profile = db.query(Profile).filter(Profile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail=ErrorResponse(status="error", message="Profile not found").model_dump())
    
    db.delete(profile)
    db.commit()
    
    return None


@router.get("/export/csv")
async def export_profiles_csv(
    gender: Optional[str] = Query(None),
    country_id: Optional[str] = Query(None),
    age_group: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(Profile)
    
    if gender:
        query = query.filter(func.lower(Profile.gender) == gender.lower())
    if country_id:
        query = query.filter(func.lower(Profile.country_id) == country_id.lower())
    if age_group:
        query = query.filter(func.lower(Profile.age_group) == age_group.lower())
    if search:
        search_term = f"%{search.lower()}%"
        query = query.filter(func.lower(Profile.name).like(search_term))
    
    profiles = query.all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "name", "gender", "gender_probability", "sample_size", "age", "age_group", "country_id", "country_probability", "created_at"])
    
    for p in profiles:
        writer.writerow([
            p.id, p.name, p.gender, p.gender_probability, p.sample_size,
            p.age, p.age_group, p.country_id, p.country_probability, p.created_at
        ])
    
    output.seek(0)
    
    from fastapi.responses import StreamingResponse
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=profiles.csv"}
    )