
import uuid

from sqlalchemy import (
    Column,
    String,
    Date,
    DateTime,
    Integer,
    ForeignKey,
    Text,
    UniqueConstraint,
    CheckConstraint,
    Index,
    JSON,
    Numeric,
    func,
)
from sqlalchemy.orm import relationship

from app.database import Base


# User Model
class User(Base):

    __tablename__ = "users"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    name = Column(String(100), nullable=False)

    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    hashed_password = Column(String(255), nullable=False)

    trips = relationship(
        "Trip",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    preferences = relationship(
        "TravellerPreference",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan"
    )


# Trip Model
class Trip(Base):

    __tablename__ = "trips"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    user_id = Column(
        String,
        ForeignKey("users.id"),
        nullable=False
    )

    starting_city = Column(String(100), nullable=True)

    destination = Column(String(100), nullable=False)

    start_date = Column(Date, nullable=False)

    end_date = Column(Date, nullable=False)

    budget = Column(Numeric(12, 2), nullable=False)

    travellers = Column(Integer, nullable=False)

    user = relationship(
        "User",
        back_populates="trips"
    )

    itineraries = relationship(
        "Itinerary",
        back_populates="trip",
        cascade="all, delete-orphan"
    )

    budget_metadata = relationship(
        "TripBudgetMetadata",
        back_populates="trip",
        uselist=False,
        cascade="all, delete-orphan"
    )

    budget_allocations = relationship(
        "BudgetAllocation",
        back_populates="trip",
        cascade="all, delete-orphan"
    )

    price_evidence = relationship(
        "PriceEvidence",
        back_populates="trip",
        cascade="all, delete-orphan"
    )

    expenses = relationship(
        "TripExpense",
        back_populates="trip",
        cascade="all, delete-orphan"
    )

    budget_replan_proposals = relationship(
        "BudgetReplanProposal",
        back_populates="trip",
        cascade="all, delete-orphan"
    )


# Itinerary Model
class Itinerary(Base):

    __tablename__ = "itineraries"

    __table_args__ = (
        UniqueConstraint(
            "trip_id",
            "day_number",
            name="uq_trip_day"
        ),
    )

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    trip_id = Column(
        String,
        ForeignKey("trips.id"),
        nullable=False
    )

    day_number = Column(Integer, nullable=False)

    title = Column(String(200), nullable=False)

    description = Column(Text, nullable=True)

    activities = Column(Text, nullable=True)

    trip = relationship(
        "Trip",
        back_populates="itineraries"
    )

    price_evidence = relationship(
        "PriceEvidence",
        back_populates="itinerary",
        passive_deletes=True
    )

    expenses = relationship(
        "TripExpense",
        back_populates="itinerary",
        passive_deletes=True
    )


class TripBudgetMetadata(Base):
    """Budget input and canonical group total for a trip."""

    __tablename__ = "trip_budgets"
    __table_args__ = (
        CheckConstraint("input_basis IN ('per_person', 'group_total')", name="ck_trip_budgets_input_basis"),
        CheckConstraint("entered_amount > 0", name="ck_trip_budgets_entered_amount_positive"),
        CheckConstraint("group_budget > 0", name="ck_trip_budgets_group_budget_positive"),
        CheckConstraint("revision > 0", name="ck_trip_budgets_revision_positive"),
    )

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, unique=True)
    input_basis = Column(String(20), nullable=False)
    entered_amount = Column(Numeric(12, 2), nullable=False)
    group_budget = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False, default="INR", server_default="INR")
    revision = Column(Integer, nullable=False, default=1, server_default="1")
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    trip = relationship("Trip", back_populates="budget_metadata")


class BudgetAllocation(Base):
    """A planning target allocation; it is not a price or a recorded expense."""

    __tablename__ = "budget_allocations"
    __table_args__ = (
        UniqueConstraint("trip_id", "category", name="uq_budget_allocations_trip_category"),
        CheckConstraint(
            "category IN ('transport', 'accommodation', 'food', 'activities', 'contingency')",
            name="ck_budget_allocations_category",
        ),
        CheckConstraint("target_amount IS NULL OR target_amount >= 0", name="ck_budget_allocations_amount_nonnegative"),
        CheckConstraint("percentage IS NULL OR (percentage >= 0 AND percentage <= 100)", name="ck_budget_allocations_percentage_range"),
        CheckConstraint("target_amount IS NOT NULL OR percentage IS NOT NULL", name="ck_budget_allocations_has_target"),
        Index("ix_budget_allocations_trip", "trip_id"),
    )

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False)
    category = Column(String(24), nullable=False)
    target_amount = Column(Numeric(12, 2), nullable=True)
    percentage = Column(Numeric(5, 2), nullable=True)
    currency = Column(String(3), nullable=False, default="INR", server_default="INR")
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    trip = relationship("Trip", back_populates="budget_allocations")


class PriceEvidence(Base):
    """Provider-sourced or estimated price evidence; unknown amounts stay NULL."""

    __tablename__ = "price_evidence"
    __table_args__ = (
        CheckConstraint(
            "category IN ('transport', 'accommodation', 'food', 'activities', 'contingency')",
            name="ck_price_evidence_category",
        ),
        CheckConstraint(
            "evidence_type IN ('provider_quote', 'estimate', 'unknown')",
            name="ck_price_evidence_type",
        ),
        CheckConstraint(
            "(evidence_type = 'unknown' AND amount IS NULL) OR "
            "(evidence_type IN ('provider_quote', 'estimate') AND amount IS NOT NULL AND amount >= 0)",
            name="ck_price_evidence_amount_matches_type",
        ),
        Index("ix_price_evidence_trip_retrieved", "trip_id", "retrieved_at"),
        Index("ix_price_evidence_trip_category", "trip_id", "category"),
    )

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False)
    itinerary_id = Column(String, ForeignKey("itineraries.id", ondelete="SET NULL"), nullable=True)
    category = Column(String(24), nullable=False)
    amount = Column(Numeric(12, 2), nullable=True)
    currency = Column(String(3), nullable=False, default="INR", server_default="INR")
    evidence_type = Column(String(20), nullable=False)
    provider = Column(String(200), nullable=True)
    retrieved_at = Column(DateTime(timezone=True), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    trip = relationship("Trip", back_populates="price_evidence")
    itinerary = relationship("Itinerary", back_populates="price_evidence")


class TripExpense(Base):
    """An actual expense recorded against a trip."""

    __tablename__ = "trip_expenses"
    __table_args__ = (
        CheckConstraint(
            "category IN ('transport', 'accommodation', 'food', 'activities', 'shopping', 'miscellaneous')",
            name="ck_trip_expenses_category",
        ),
        CheckConstraint("amount > 0", name="ck_trip_expenses_amount_positive"),
        UniqueConstraint("trip_id", "idempotency_key", name="uq_trip_expenses_trip_idempotency"),
        Index("ix_trip_expenses_trip_date", "trip_id", "expense_date"),
        Index("ix_trip_expenses_trip_category", "trip_id", "category"),
    )

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False)
    itinerary_id = Column(String, ForeignKey("itineraries.id", ondelete="SET NULL"), nullable=True)
    category = Column(String(24), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False, default="INR", server_default="INR")
    description = Column(Text, nullable=False)
    idempotency_key = Column(String(100), nullable=True)
    expense_date = Column(Date, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    trip = relationship("Trip", back_populates="expenses")
    itinerary = relationship("Itinerary", back_populates="expenses")


class BudgetReplanProposal(Base):
    """A pending budget/itinerary adjustment awaiting a user decision."""

    __tablename__ = "budget_replan_proposals"
    __table_args__ = (
        CheckConstraint("source_budget_revision > 0", name="ck_budget_replan_source_revision_positive"),
        CheckConstraint("proposed_budget > 0", name="ck_budget_replan_proposed_budget_positive"),
        CheckConstraint("status IN ('pending', 'approved', 'rejected', 'stale')", name="ck_budget_replan_status"),
        Index("ix_budget_replan_proposals_trip_created", "trip_id", "created_at"),
        Index("ix_budget_replan_proposals_trip_status", "trip_id", "status"),
    )

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False)
    source_budget_revision = Column(Integer, nullable=False)
    proposed_budget = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False, default="INR", server_default="INR")
    proposed_allocations = Column(JSON, nullable=False)
    cost_change_inputs = Column(JSON, nullable=False)
    suggested_itinerary_adjustments = Column(JSON, nullable=False)
    status = Column(String(12), nullable=False, default="pending", server_default="pending")
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    approved_at = Column(DateTime(timezone=True), nullable=True)

    trip = relationship("Trip", back_populates="budget_replan_proposals")


# Traveller Preference Model
class TravellerPreference(Base):

    __tablename__ = "traveller_preferences"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    user_id = Column(
        String,
        ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    travel_style = Column(String(100), nullable=True)

    interests = Column(JSON, nullable=True)

    accommodation_preference = Column(
        String(100),
        nullable=True
    )

    transport_preference = Column(
        String(100),
        nullable=True
    )

    food_preference = Column(
        String(100),
        nullable=True
    )

    travel_pace = Column(String(100), nullable=True)

    user = relationship(
        "User",
        back_populates="preferences"
    )
