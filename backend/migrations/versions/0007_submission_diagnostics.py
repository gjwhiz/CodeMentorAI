"""submission_diagnostics

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-14 16:27:32.727342
"""

from alembic import op
import sqlalchemy as sa


revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('submission_diagnoses',
    sa.Column('submission_id', sa.Uuid(), nullable=False),
    sa.Column('status', sa.String(length=12), server_default='queued', nullable=False),
    sa.Column('category', sa.String(length=24), nullable=True),
    sa.Column('reason', sa.String(length=40), nullable=True),
    sa.Column('ml_used', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('advisory', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('model_version', sa.String(length=16), nullable=True),
    sa.Column('prediction_score', sa.Float(), nullable=True),
    sa.Column('reference_similarity', sa.Float(), nullable=True),
    sa.Column('attempts', sa.Integer(), server_default='0', nullable=False),
    sa.Column('claim_token', sa.Uuid(), nullable=True),
    sa.Column('lease_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("(status = 'queued' AND claim_token IS NULL AND lease_until IS NULL AND completed_at IS NULL AND category IS NULL AND reason IS NULL) OR (status = 'running' AND claim_token IS NOT NULL AND lease_until IS NOT NULL AND completed_at IS NULL AND category IS NULL AND reason IS NULL) OR (status IN ('available', 'fallback') AND completed_at IS NOT NULL AND category IS NOT NULL AND reason IS NOT NULL AND claim_token IS NULL AND lease_until IS NULL)", name=op.f('ck_submission_diagnoses_lifecycle')),
    sa.CheckConstraint("NOT advisory OR (status = 'available' AND ml_used AND category IN ('arithmetic', 'control_flow', 'initialization', 'variable_update', 'output_return'))", name=op.f('ck_submission_diagnoses_advisory')),
    sa.CheckConstraint("category IS NULL OR category IN ('correct', 'unknown', 'syntax_error', 'runtime_error', 'timeout', 'arithmetic', 'control_flow', 'initialization', 'variable_update', 'output_return')", name=op.f('ck_submission_diagnoses_controlled_category')),
    sa.CheckConstraint('(NOT ml_used AND model_version IS NULL AND prediction_score IS NULL AND reference_similarity IS NULL) OR (ml_used AND model_version IS NOT NULL AND prediction_score IS NOT NULL AND prediction_score BETWEEN 0 AND 1 AND reference_similarity IS NOT NULL AND reference_similarity BETWEEN 0 AND 1)', name=op.f('ck_submission_diagnoses_model_metadata')),
    sa.CheckConstraint('attempts BETWEEN 0 AND 2', name=op.f('ck_submission_diagnoses_attempts')),
    sa.ForeignKeyConstraint(['submission_id'], ['submissions.id'], name=op.f('fk_submission_diagnoses_submission_id_submissions')),
    sa.PrimaryKeyConstraint('submission_id', name=op.f('pk_submission_diagnoses'))
    )
    op.create_index('ix_submission_diagnoses_pending', 'submission_diagnoses', ['created_at', 'submission_id'], unique=False, postgresql_where=sa.text("status IN ('queued', 'running')"))
    op.add_column('classrooms', sa.Column('ml_assistance_enabled', sa.Boolean(), server_default=sa.text('false'), nullable=False))

    op.execute("""
        INSERT INTO submission_diagnoses (submission_id, created_at)
        SELECT id, completed_at FROM submissions WHERE status = 'completed'
    """)


def downgrade() -> None:
    op.drop_column('classrooms', 'ml_assistance_enabled')
    op.drop_index('ix_submission_diagnoses_pending', table_name='submission_diagnoses', postgresql_where=sa.text("status IN ('queued', 'running')"))
    op.drop_table('submission_diagnoses')
