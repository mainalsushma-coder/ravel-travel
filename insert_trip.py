
from datetime import date
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import Trip

# Create a database session
db = SessionLocal()

try:
    # Create a new trip
    new_trip = Trip(
        destination="Manali",
        start_date=date(2026, 12, 20),
        end_date=date(2026, 12, 25),
        budget=15000,
        travellers=2
    )

    # Add trip to database
    db.add(new_trip)

    # Save changes
    db.commit()

    print("Trip saved successfully!")
    print("Trip ID:", new_trip.id)

except Exception as e:
    db.rollback()
    print("Error:", e)

finally:
    db.close()
