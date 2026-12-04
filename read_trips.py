
from app.database import SessionLocal
from app.models import Trip

db = SessionLocal()

try:
    trips = db.query(Trip).all()

    print("All saved trips:")

    for trip in trips:
        print("--------------------")
        print("Trip ID:", trip.id)
        print("Destination:", trip.destination)
        print("Start Date:", trip.start_date)
        print("End Date:", trip.end_date)
        print("Budget:", trip.budget)
        print("Travellers:", trip.travellers)

finally:
    db.close()
