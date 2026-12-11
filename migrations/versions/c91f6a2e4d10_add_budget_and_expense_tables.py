"""add budget planning and expense tables

Revision ID: c91f6a2e4d10
Revises: aa76a46138ef
"""
from alembic import op
import sqlalchemy as sa

revision = "c91f6a2e4d10"
down_revision = "aa76a46138ef"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("trip_budgets",
        sa.Column("id", sa.String(), primary_key=True), sa.Column("trip_id", sa.String(), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("input_basis", sa.String(20), nullable=False), sa.Column("entered_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("group_budget", sa.Numeric(12, 2), nullable=False), sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("input_basis IN ('per_person', 'group_total')", name="ck_trip_budgets_input_basis"), sa.CheckConstraint("entered_amount > 0", name="ck_trip_budgets_entered_amount_positive"), sa.CheckConstraint("group_budget > 0", name="ck_trip_budgets_group_budget_positive"), sa.CheckConstraint("revision > 0", name="ck_trip_budgets_revision_positive"))
    op.create_table("budget_allocations",
        sa.Column("id", sa.String(), primary_key=True), sa.Column("trip_id", sa.String(), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(24), nullable=False), sa.Column("target_amount", sa.Numeric(12, 2)), sa.Column("percentage", sa.Numeric(5, 2)),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("trip_id", "category", name="uq_budget_allocations_trip_category"), sa.CheckConstraint("category IN ('transport', 'accommodation', 'food', 'activities', 'contingency')", name="ck_budget_allocations_category"),
        sa.CheckConstraint("target_amount IS NULL OR target_amount >= 0", name="ck_budget_allocations_amount_nonnegative"), sa.CheckConstraint("percentage IS NULL OR (percentage >= 0 AND percentage <= 100)", name="ck_budget_allocations_percentage_range"), sa.CheckConstraint("target_amount IS NOT NULL OR percentage IS NOT NULL", name="ck_budget_allocations_has_target"))
    op.create_index("ix_budget_allocations_trip", "budget_allocations", ["trip_id"])
    op.create_table("price_evidence",
        sa.Column("id", sa.String(), primary_key=True), sa.Column("trip_id", sa.String(), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("itinerary_id", sa.String(), sa.ForeignKey("itineraries.id", ondelete="SET NULL")), sa.Column("category", sa.String(24), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2)), sa.Column("currency", sa.String(3), nullable=False, server_default="INR"), sa.Column("evidence_type", sa.String(20), nullable=False),
        sa.Column("provider", sa.String(200)), sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("category IN ('transport', 'accommodation', 'food', 'activities', 'contingency')", name="ck_price_evidence_category"),
        sa.CheckConstraint("evidence_type IN ('provider_quote', 'estimate', 'unknown')", name="ck_price_evidence_type"),
        sa.CheckConstraint("(evidence_type = 'unknown' AND amount IS NULL) OR (evidence_type IN ('provider_quote', 'estimate') AND amount IS NOT NULL AND amount >= 0)", name="ck_price_evidence_amount_matches_type"))
    op.create_index("ix_price_evidence_trip_retrieved", "price_evidence", ["trip_id", "retrieved_at"])
    op.create_index("ix_price_evidence_trip_category", "price_evidence", ["trip_id", "category"])
    op.create_table("trip_expenses",
        sa.Column("id", sa.String(), primary_key=True), sa.Column("trip_id", sa.String(), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("itinerary_id", sa.String(), sa.ForeignKey("itineraries.id", ondelete="SET NULL")), sa.Column("category", sa.String(24), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False), sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("description", sa.Text(), nullable=False), sa.Column("idempotency_key", sa.String(100)), sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("category IN ('transport', 'accommodation', 'food', 'activities', 'shopping', 'miscellaneous')", name="ck_trip_expenses_category"), sa.CheckConstraint("amount > 0", name="ck_trip_expenses_amount_positive"), sa.UniqueConstraint("trip_id", "idempotency_key", name="uq_trip_expenses_trip_idempotency"))
    op.create_index("ix_trip_expenses_trip_date", "trip_expenses", ["trip_id", "expense_date"])
    op.create_index("ix_trip_expenses_trip_category", "trip_expenses", ["trip_id", "category"])
    op.create_table("budget_replan_proposals",
        sa.Column("id", sa.String(), primary_key=True), sa.Column("trip_id", sa.String(), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_budget_revision", sa.Integer(), nullable=False), sa.Column("proposed_budget", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"), sa.Column("proposed_allocations", sa.JSON(), nullable=False), sa.Column("cost_change_inputs", sa.JSON(), nullable=False),
        sa.Column("suggested_itinerary_adjustments", sa.JSON(), nullable=False), sa.Column("status", sa.String(12), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("approved_at", sa.DateTime(timezone=True)), sa.CheckConstraint("source_budget_revision > 0", name="ck_budget_replan_source_revision_positive"), sa.CheckConstraint("proposed_budget > 0", name="ck_budget_replan_proposed_budget_positive"),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected', 'stale')", name="ck_budget_replan_status"))
    op.create_index("ix_budget_replan_proposals_trip_created", "budget_replan_proposals", ["trip_id", "created_at"])
    op.create_index("ix_budget_replan_proposals_trip_status", "budget_replan_proposals", ["trip_id", "status"])


def downgrade() -> None:
    op.drop_table("budget_replan_proposals")
    op.drop_table("trip_expenses")
    op.drop_table("price_evidence")
    op.drop_table("budget_allocations")
    op.drop_table("trip_budgets")
