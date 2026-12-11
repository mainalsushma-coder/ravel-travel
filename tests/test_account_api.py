import os
import unittest
from datetime import date

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Trip, User
from app.security import get_current_user


class AccountApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        Base.metadata.create_all(self.engine)
        self.db = self.Session()
        self.owner = User(id="owner", name="Asha", email="asha@example.com", hashed_password="private-hash")
        self.other = User(id="other", name="Other", email="other@example.com", hashed_password="other-hash")
        self.db.add_all([self.owner, self.other])
        self.db.commit()
        self.db.add_all([
            Trip(id="own-trip", user_id="owner", starting_city="Delhi", destination="Agra", start_date=date(2027, 1, 10), end_date=date(2027, 1, 11), budget=1000, travellers=1),
            Trip(id="other-trip", user_id="other", starting_city="Pune", destination="Goa", start_date=date(2027, 2, 10), end_date=date(2027, 2, 11), budget=2000, travellers=2),
        ])
        self.db.commit()

        def db_override():
            yield self.db

        app.dependency_overrides[get_db] = db_override
        app.dependency_overrides[get_current_user] = lambda: self.db.get(User, "owner")
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_profile_get_and_update_do_not_expose_hash_or_change_other_user(self):
        response = self.client.get("/api/auth/me")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"id": "owner", "name": "Asha", "email": "asha@example.com"})
        self.assertNotIn("hashed_password", response.json())

        response = self.client.put("/api/auth/me", json={"name": "Asha Rao", "email": "asha.rao@example.com"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Asha Rao")
        self.assertEqual(response.json()["email"], "asha.rao@example.com")
        self.assertEqual(self.db.get(User, "other").email, "other@example.com")
        self.assertEqual(self.client.put("/api/auth/me", json={"name": "Asha", "user_id": "other"}).status_code, 422)

    def test_duplicate_email_returns_conflict(self):
        response = self.client.put("/api/auth/me", json={"email": "other@example.com"})
        self.assertEqual(response.status_code, 409)

    def test_preferences_missing_then_create_and_update(self):
        missing = self.client.get("/api/auth/me/preferences")
        self.assertEqual(missing.status_code, 404)
        saved = self.client.put("/api/auth/me/preferences", json={
            "travel_style": "Slow", "interests": ["Food"], "accommodation_preference": "Guesthouse",
            "transport_preference": "Train", "food_preference": "Vegetarian", "travel_pace": "Relaxed",
        })
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json()["user_id"], "owner")
        self.assertEqual(self.client.get("/api/auth/me/preferences").json()["interests"], ["Food"])
        changed = self.client.put("/api/auth/me/preferences", json={"travel_pace": "Balanced"})
        self.assertEqual(changed.json()["travel_style"], "Slow")
        self.assertEqual(changed.json()["travel_pace"], "Balanced")

    def test_trips_are_scoped_to_authenticated_owner(self):
        response = self.client.get("/api/trips")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([trip["id"] for trip in response.json()], ["own-trip"])
        self.assertEqual(self.client.get("/api/trips/other-trip").status_code, 404)


if __name__ == "__main__":
    unittest.main()
