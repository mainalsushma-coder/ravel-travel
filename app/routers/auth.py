
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from pwdlib import PasswordHash

from app.database import get_db
from app.models import User, TravellerPreference
from app.schemas.user import (
    UserCreate,
    UserResponse,
    UserLogin,
    TokenResponse,
    UserProfileUpdate,
    TravellerPreferenceUpdate,
    TravellerPreferenceResponse
)
from app.security import create_access_token, get_current_user


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)

password_hash = PasswordHash.recommended()


# Register a new user
@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    user_data: UserCreate,
    db: Session = Depends(get_db)
):
    existing_user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    hashed_password = password_hash.hash(user_data.password)

    new_user = User(
        name=user_data.name,
        email=user_data.email,
        hashed_password=hashed_password
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user


# Login an existing user
@router.post(
    "/login",
    response_model=TokenResponse
)
def login_user(
    user_data: UserLogin,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if not user or not password_hash.verify(
        user_data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    access_token = create_access_token(user.id)

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# Get currently logged-in user's profile
@router.get(
    "/me",
    response_model=UserResponse
)
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return current_user


# Update currently logged-in user's profile
@router.put(
    "/me",
    response_model=UserResponse
)
def update_my_profile(
    profile_data: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if profile_data.name is not None:
        current_user.name = profile_data.name

    if profile_data.email is not None:

        existing_user = db.query(User).filter(
            User.email == profile_data.email,
            User.id != current_user.id
        ).first()

        if existing_user:
            raise HTTPException(
                status_code=409,
                detail="Email already registered"
            )

        current_user.email = profile_data.email

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered") from exc
    db.refresh(current_user)

    return current_user


# Get currently logged-in user's travel preferences
@router.get(
    "/me/preferences",
    response_model=TravellerPreferenceResponse
)
def get_my_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    preferences = db.query(TravellerPreference).filter(
        TravellerPreference.user_id == current_user.id
    ).first()

    if not preferences:
        raise HTTPException(
            status_code=404,
            detail="Traveller preferences not found"
        )

    return preferences


# Create or update currently logged-in user's travel preferences
@router.put(
    "/me/preferences",
    response_model=TravellerPreferenceResponse
)
def update_my_preferences(
    preference_data: TravellerPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    preferences = db.query(TravellerPreference).filter(
        TravellerPreference.user_id == current_user.id
    ).first()

    if not preferences:
        preferences = TravellerPreference(
            user_id=current_user.id
        )
        db.add(preferences)

    updated_fields = preference_data.model_dump(
        exclude_unset=True
    )

    for field, value in updated_fields.items():
        setattr(preferences, field, value)

    db.commit()
    db.refresh(preferences)

    return preferences
