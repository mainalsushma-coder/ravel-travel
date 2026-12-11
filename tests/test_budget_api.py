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


class BudgetApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        Base.metadata.create_all(self.engine)
        self.db = self.Session()
        self.owner = User(id="owner", name="Asha", email="asha@example.com", hashed_password="hash")
        self.db.add_all([self.owner, User(id="other", name="Other", email="other@example.com", hashed_password="hash")])
        self.db.add_all([
            Trip(id="own-trip", user_id="owner", starting_city="Delhi", destination="Agra", start_date=date(2027, 1, 10), end_date=date(2027, 1, 12), budget=1000, travellers=2),
            Trip(id="other-trip", user_id="other", starting_city="Pune", destination="Goa", start_date=date(2027, 2, 10), end_date=date(2027, 2, 12), budget=2000, travellers=2),
        ])
        self.db.commit()
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: self.db.get(User, "owner")
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_expense_crud_totals_categories_idempotency_and_ownership(self):
        url = "/api/trips/own-trip/budget/expenses"
        body = {"category": "food", "amount": 125.50, "description": "Lunch", "expense_date": "2027-01-10"}
        headers = {"Idempotency-Key": "one-lunch"}
        first = self.client.post(url, json=body, headers=headers)
        self.assertEqual(first.status_code, 201)
        duplicate = self.client.post(url, json=body, headers=headers)
        self.assertEqual(duplicate.status_code, 201)
        self.assertEqual(duplicate.json()["id"], first.json()["id"])

        changed = {**body, "category": "shopping", "amount": 50, "description": "Souvenir"}
        created_second = self.client.post(url, json=changed)
        self.assertEqual(created_second.status_code, 201)
        summary = self.client.get("/api/trips/own-trip/budget")
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.json()["spent"], 175.5)
        self.assertEqual(summary.json()["remaining"], 824.5)
        self.assertEqual(summary.json()["category_totals"], {"food": 125.5, "shopping": 50})

        edited = self.client.put(f"{url}/{first.json()['id']}", json={**body, "amount": 200})
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(self.client.get("/api/trips/own-trip/budget").json()["spent"], 250)
        self.assertEqual(self.client.delete(f"{url}/{first.json()['id']}").status_code, 204)
        self.assertEqual(self.client.get("/api/trips/own-trip/budget").json()["spent"], 50)

        self.assertEqual(self.client.get("/api/trips/other-trip/budget").status_code, 404)
        self.assertEqual(self.client.post("/api/trips/other-trip/budget/expenses", json=body).status_code, 404)

    def test_amount_category_description_and_trip_date_validation(self):
        url = "/api/trips/own-trip/budget/expenses"
        base = {"category": "food", "amount": 10, "description": "Snack", "expense_date": "2027-01-10"}
        self.assertEqual(self.client.post(url, json={**base, "amount": 0}).status_code, 422)
        self.assertEqual(self.client.post(url, json={**base, "category": "unknown"}).status_code, 422)
        self.assertEqual(self.client.post(url, json={**base, "description": "   "}).status_code, 422)
        self.assertEqual(self.client.post(url, json={**base, "expense_date": "2027-01-13"}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
