"""Identity and authentication

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-12 13:23:59.056927
"""

import sqlalchemy as sa
from alembic import op


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'auth_login_limits',
        sa.Column('key', sa.String(length=64), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('attempts > 0', name=op.f('ck_auth_login_limits_positive_attempts')),
        sa.PrimaryKeyConstraint('key', name=op.f('pk_auth_login_limits'))
    )
    op.create_table(
        'users',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('full_name', sa.String(length=120), nullable=False),
        sa.Column('email', sa.String(length=254), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('role', sa.String(length=7), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('must_change_password', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("email <> '' AND email = lower(btrim(email))", name=op.f('ck_users_normalized_email')),
        sa.CheckConstraint("role IN ('admin', 'teacher', 'student')", name=op.f('ck_users_role')),
        sa.CheckConstraint('length(btrim(full_name)) > 0', name=op.f('ck_users_full_name')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
        sa.UniqueConstraint('email', name=op.f('uq_users_email'))
    )
    op.create_table(
        'auth_audit_events',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('action', sa.String(length=40), nullable=False),
        sa.Column('actor_id', sa.Uuid(), nullable=True),
        sa.Column('target_id', sa.Uuid(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id'], name=op.f('fk_auth_audit_events_actor_id_users')),
        sa.ForeignKeyConstraint(['target_id'], ['users.id'], name=op.f('fk_auth_audit_events_target_id_users')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_auth_audit_events'))
    )
    op.create_table(
        'refresh_sessions',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "expires_at > created_at AND expires_at <= created_at + interval '168 hours'",
            name=op.f('ck_refresh_sessions_valid_expiry'),
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_refresh_sessions_user_id_users')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_refresh_sessions'))
    )
    op.create_index(op.f('ix_refresh_sessions_user_id'), 'refresh_sessions', ['user_id'], unique=False)
    op.create_table(
        'refresh_tokens',
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('session_id', sa.Uuid(), nullable=False),
        sa.Column('consumed_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name=op.f('ck_refresh_tokens_token_hash')),
        sa.ForeignKeyConstraint(['session_id'], ['refresh_sessions.id'], name=op.f('fk_refresh_tokens_session_id_refresh_sessions')),
        sa.PrimaryKeyConstraint('token_hash', name=op.f('pk_refresh_tokens'))
    )
    op.create_index(op.f('ix_refresh_tokens_session_id'), 'refresh_tokens', ['session_id'], unique=False)
    op.create_index('uq_refresh_tokens_current_session', 'refresh_tokens', ['session_id'], unique=True, postgresql_where=sa.text('consumed_at IS NULL'))


def downgrade() -> None:
    op.drop_index('uq_refresh_tokens_current_session', table_name='refresh_tokens', postgresql_where=sa.text('consumed_at IS NULL'))
    op.drop_index(op.f('ix_refresh_tokens_session_id'), table_name='refresh_tokens')
    op.drop_table('refresh_tokens')
    op.drop_index(op.f('ix_refresh_sessions_user_id'), table_name='refresh_sessions')
    op.drop_table('refresh_sessions')
    op.drop_table('auth_audit_events')
    op.drop_table('users')
    op.drop_table('auth_login_limits')
