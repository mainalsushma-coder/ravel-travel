from decimal import Decimal

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Trip, TripExpense, User
from app.schemas.budget import BudgetSummary, ExpenseInput, ExpenseResponse
from app.security import get_current_user

router = APIRouter(prefix="/api/trips/{trip_id}/budget", tags=["Budget"])


def owned_trip(trip_id: str, db: Session, user: User) -> Trip:
    trip = db.query(Trip).filter(Trip.id == trip_id, Trip.user_id == user.id).first()
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    return trip


def expense_output(expense: TripExpense) -> ExpenseResponse:
    return ExpenseResponse(id=expense.id, trip_id=expense.trip_id, category=expense.category,
                           amount=float(expense.amount), description=expense.description,
                           expense_date=expense.expense_date, currency=expense.currency)


def validate_expense_date(trip: Trip, expense_date) -> None:
    if expense_date < trip.start_date or expense_date > trip.end_date:
        raise HTTPException(status_code=422, detail="Expense date must fall within the trip dates")


@router.get("", response_model=BudgetSummary)
def budget_summary(trip_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    trip = owned_trip(trip_id, db, user)
    expenses = db.query(TripExpense).filter(TripExpense.trip_id == trip.id).order_by(
        TripExpense.expense_date.desc(), TripExpense.created_at.desc()).all()
    totals: dict[str, Decimal] = {}
    for expense in expenses:
        totals[expense.category] = totals.get(expense.category, Decimal("0")) + Decimal(expense.amount)
    spent = sum(totals.values(), Decimal("0"))
    budget = Decimal(trip.budget)
    return BudgetSummary(trip_id=trip.id, currency="INR", budget=float(budget), spent=float(spent),
                         remaining=float(budget-spent), percent_used=float(spent / budget * 100),
                         category_totals={name: float(value) for name, value in totals.items()}, expenses=[expense_output(item) for item in expenses])


@router.post("/expenses", response_model=ExpenseResponse, status_code=201)
def create_expense(trip_id: str, data: ExpenseInput, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    trip = owned_trip(trip_id, db, user)
    validate_expense_date(trip, data.expense_date)
    if idempotency_key:
        if len(idempotency_key) > 100:
            raise HTTPException(status_code=422, detail="Idempotency key is too long")
        existing = db.query(TripExpense).filter(TripExpense.trip_id == trip.id, TripExpense.idempotency_key == idempotency_key).first()
        if existing:
            same_input = (existing.category == data.category and Decimal(existing.amount) == data.amount
                          and existing.description == data.description and existing.expense_date == data.expense_date)
            if not same_input:
                raise HTTPException(status_code=409, detail="Idempotency key was already used for a different expense")
            return expense_output(existing)
    expense = TripExpense(trip_id=trip.id, category=data.category, amount=data.amount,
                          description=data.description, expense_date=data.expense_date, currency="INR", idempotency_key=idempotency_key)
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense_output(expense)


@router.put("/expenses/{expense_id}", response_model=ExpenseResponse)
def update_expense(trip_id: str, expense_id: str, data: ExpenseInput, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    trip = owned_trip(trip_id, db, user)
    validate_expense_date(trip, data.expense_date)
    expense = db.query(TripExpense).filter(TripExpense.id == expense_id, TripExpense.trip_id == trip_id).first()
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    for key, value in data.model_dump().items():
        setattr(expense, key, value)
    expense.description = expense.description.strip()
    db.commit()
    db.refresh(expense)
    return expense_output(expense)


@router.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(trip_id: str, expense_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_trip(trip_id, db, user)
    expense = db.query(TripExpense).filter(TripExpense.id == expense_id, TripExpense.trip_id == trip_id).first()
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    db.delete(expense)
    db.commit()
    return Response(status_code=204)
