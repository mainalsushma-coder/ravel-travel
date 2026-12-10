import os
from pathlib import Path

from dotenv import load_dotenv

# Local development may keep secrets in the workspace's parent directory.
# Existing process/Render environment values always take precedence.
load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware

from app.routers.auth import router as auth_router
from app.routers.trips import router as trips_router
from app.routers.itinerary import router as itinerary_router
from app.routers.destination import router as destination_router
from app.routers.assistant import router as assistant_router
from app.routers.hotels import router as hotels_router
from app.routers.transport import router as transport_router

from app.security import get_current_user
from app.models import User


app = FastAPI(
    title="Ravel API",
    description="Backend API for Ravel Smart Travel Planner",
    version="0.1.0"
)

cors_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Welcome to Ravel API"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "ravel-backend"
    }


# Protected endpoint - current logged-in user
@app.get("/api/auth/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email
    }


# Register all routers
app.include_router(auth_router)
app.include_router(trips_router)
app.include_router(itinerary_router)
app.include_router(destination_router)
app.include_router(assistant_router)
app.include_router(hotels_router)
app.include_router(transport_router)
