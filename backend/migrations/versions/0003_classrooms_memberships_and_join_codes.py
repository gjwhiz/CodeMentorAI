"""Classrooms memberships and join codes

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-12 13:44:28.258787
"""

import sqlalchemy as sa
from alembic import op


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'classrooms',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('teacher_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('subject', sa.String(length=120), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('semester', sa.String(length=40), nullable=False),
        sa.Column('academic_year', sa.Integer(), nullable=False),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('academic_year BETWEEN 1900 AND 2200', name=op.f('ck_classrooms_academic_year')),
        sa.CheckConstraint('description IS NULL OR length(description) <= 2000', name=op.f('ck_classrooms_description')),
        sa.CheckConstraint('length(btrim(name)) > 0', name=op.f('ck_classrooms_name')),
        sa.CheckConstraint('length(btrim(semester)) > 0', name=op.f('ck_classrooms_semester')),
        sa.CheckConstraint('length(btrim(subject)) > 0', name=op.f('ck_classrooms_subject')),
        sa.ForeignKeyConstraint(['teacher_id'], ['users.id'], name=op.f('fk_classrooms_teacher_id_users')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_classrooms'))
    )
    op.create_index(op.f('ix_classrooms_teacher_id'), 'classrooms', ['teacher_id'], unique=False)
    op.create_table(
        'classroom_join_codes',
        sa.Column('code_hash', sa.String(length=64), nullable=False),
        sa.Column('classroom_id', sa.Uuid(), nullable=False),
        sa.Column('created_by_id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("code_hash ~ '^[0-9a-f]{64}$'", name=op.f('ck_classroom_join_codes_code_hash')),
        sa.CheckConstraint("expires_at > created_at AND expires_at <= created_at + interval '168 hours'", name=op.f('ck_classroom_join_codes_valid_expiry')),
        sa.CheckConstraint('revoked_at IS NULL OR revoked_at >= created_at', name=op.f('ck_classroom_join_codes_revocation_time')),
        sa.ForeignKeyConstraint(['classroom_id'], ['classrooms.id'], name=op.f('fk_classroom_join_codes_classroom_id_classrooms')),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], name=op.f('fk_classroom_join_codes_created_by_id_users')),
        sa.PrimaryKeyConstraint('code_hash', name=op.f('pk_classroom_join_codes'))
    )
    op.create_index(op.f('ix_classroom_join_codes_classroom_id'), 'classroom_join_codes', ['classroom_id'], unique=False)
    op.create_index('uq_classroom_join_codes_unrevoked', 'classroom_join_codes', ['classroom_id'], unique=True, postgresql_where=sa.text('revoked_at IS NULL'))
    op.create_table(
        'classroom_memberships',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('classroom_id', sa.Uuid(), nullable=False),
        sa.Column('student_id', sa.Uuid(), nullable=False),
        sa.Column('enrolled_by_id', sa.Uuid(), nullable=False),
        sa.Column('enrolled_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('removed_by_id', sa.Uuid(), nullable=True),
        sa.Column('removed_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(removed_at IS NULL AND removed_by_id IS NULL) OR "
            "(removed_at IS NOT NULL AND removed_by_id IS NOT NULL AND removed_at >= enrolled_at)",
            name=op.f("ck_classroom_memberships_removal_history"),
        ),
        sa.ForeignKeyConstraint(['classroom_id'], ['classrooms.id'], name=op.f('fk_classroom_memberships_classroom_id_classrooms')),
        sa.ForeignKeyConstraint(['enrolled_by_id'], ['users.id'], name=op.f('fk_classroom_memberships_enrolled_by_id_users')),
        sa.ForeignKeyConstraint(['removed_by_id'], ['users.id'], name=op.f('fk_classroom_memberships_removed_by_id_users')),
        sa.ForeignKeyConstraint(['student_id'], ['users.id'], name=op.f('fk_classroom_memberships_student_id_users')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_classroom_memberships'))
    )
    op.create_index('ix_classroom_memberships_active_student', 'classroom_memberships', ['student_id', 'classroom_id'], unique=False, postgresql_where=sa.text('removed_at IS NULL'))
    op.create_index(op.f('ix_classroom_memberships_classroom_id'), 'classroom_memberships', ['classroom_id'], unique=False)
    op.create_index('uq_classroom_memberships_active', 'classroom_memberships', ['classroom_id', 'student_id'], unique=True, postgresql_where=sa.text('removed_at IS NULL'))
    op.add_column('auth_audit_events', sa.Column('classroom_id', sa.Uuid(), nullable=True))
    op.create_index(op.f('ix_auth_audit_events_classroom_id'), 'auth_audit_events', ['classroom_id'], unique=False)
    op.create_foreign_key(op.f('fk_auth_audit_events_classroom_id_classrooms'), 'auth_audit_events', 'classrooms', ['classroom_id'], ['id'])


def downgrade() -> None:
    op.drop_constraint(op.f('fk_auth_audit_events_classroom_id_classrooms'), 'auth_audit_events', type_='foreignkey')
    op.drop_index(op.f('ix_auth_audit_events_classroom_id'), table_name='auth_audit_events')
    op.drop_column('auth_audit_events', 'classroom_id')
    op.drop_table('classroom_memberships')
    op.drop_table('classroom_join_codes')
    op.drop_table('classrooms')
