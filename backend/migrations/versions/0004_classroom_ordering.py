"""Order classroom code issuance and membership removal under the classroom row lock."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("classrooms", sa.Column(
        "join_order", sa.BigInteger(), nullable=False, server_default=sa.text("0"),
    ))
    op.add_column("classroom_join_codes", sa.Column(
        "issued_order", sa.BigInteger(), nullable=False, server_default=sa.text("0"),
    ))
    op.add_column("classroom_memberships", sa.Column("removed_order", sa.BigInteger(), nullable=True))
    # Historical wall-clock timestamps cannot establish a reliable relative order.
    op.execute("UPDATE classroom_memberships SET removed_order = 0 WHERE removed_at IS NOT NULL")
    op.execute("""
        UPDATE classroom_join_codes
        SET revoked_at = greatest(clock_timestamp(), created_at)
        WHERE revoked_at IS NULL
    """)
    op.create_check_constraint(op.f("ck_classrooms_join_order"), "classrooms", "join_order >= 0")
    op.create_check_constraint(
        op.f("ck_classroom_join_codes_issued_order"), "classroom_join_codes", "issued_order >= 0",
    )
    op.create_check_constraint(
        op.f("ck_classroom_memberships_removed_order"), "classroom_memberships",
        "(removed_at IS NULL AND removed_order IS NULL) OR "
        "(removed_at IS NOT NULL AND removed_order IS NOT NULL AND removed_order >= 0)",
    )
    op.alter_column("classroom_join_codes", "issued_order", server_default=None)


def downgrade() -> None:
    op.drop_constraint(op.f("ck_classroom_memberships_removed_order"), "classroom_memberships", type_="check")
    op.drop_constraint(op.f("ck_classroom_join_codes_issued_order"), "classroom_join_codes", type_="check")
    op.drop_constraint(op.f("ck_classrooms_join_order"), "classrooms", type_="check")
    op.drop_column("classroom_memberships", "removed_order")
    op.drop_column("classroom_join_codes", "issued_order")
    op.drop_column("classrooms", "join_order")
