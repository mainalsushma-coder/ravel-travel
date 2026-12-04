
from app.database import engine, Base
from app import models

# Create all registered database tables
Base.metadata.create_all(bind=engine)

print("Tables created successfully!")
