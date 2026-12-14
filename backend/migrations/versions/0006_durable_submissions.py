"""durable_submissions

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-14 16:11:44.410436
"""

from alembic import op
import sqlalchemy as sa


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(op.f('uq_assignment_versions_id_assignment_id_language'), 'assignment_versions', ['id', 'assignment_id', 'language'])
    op.create_table('submissions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('student_id', sa.Uuid(), nullable=False),
    sa.Column('assignment_id', sa.Uuid(), nullable=False),
    sa.Column('version_id', sa.Uuid(), nullable=False),
    sa.Column('language', sa.String(length=6), nullable=False),
    sa.Column('source_code', sa.Text(), nullable=False),
    sa.Column('idempotency_key', sa.String(length=80), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('score', sa.Float(), nullable=True),
    sa.Column('verdict', sa.String(length=16), nullable=True),
    sa.Column('passed_tests', sa.Integer(), nullable=True),
    sa.Column('failed_tests', sa.Integer(), nullable=True),
    sa.Column('failure_code', sa.String(length=24), nullable=True),
    sa.CheckConstraint("(status = 'completed' AND score IS NOT NULL AND score BETWEEN 0 AND 100 AND passed_tests IS NOT NULL AND failed_tests IS NOT NULL AND passed_tests >= 0 AND failed_tests >= 0 AND passed_tests + failed_tests BETWEEN 1 AND 20) OR (status <> 'completed' AND score IS NULL AND verdict IS NULL AND passed_tests IS NULL AND failed_tests IS NULL)", name=op.f('ck_submissions_grade')),
    sa.CheckConstraint("(status IN ('queued','running') AND completed_at IS NULL AND failure_code IS NULL) OR (status = 'completed' AND completed_at IS NOT NULL AND verdict IS NOT NULL AND failure_code IS NULL) OR (status = 'failed' AND completed_at IS NOT NULL AND failure_code IS NOT NULL AND failure_code IN ('grading_unavailable'))", name=op.f('ck_submissions_lifecycle')),
    sa.CheckConstraint("verdict IN ('passed', 'wrong_answer', 'compile_error', 'runtime_error', 'timeout', 'memory_limit')", name=op.f('ck_submissions_verdict')),
    sa.CheckConstraint('length(btrim(source_code)) BETWEEN 1 AND 20000', name=op.f('ck_submissions_source_size')),
    sa.ForeignKeyConstraint(['student_id'], ['users.id'], name=op.f('fk_submissions_student_id_users')),
    sa.ForeignKeyConstraint(['version_id', 'assignment_id', 'language'], ['assignment_versions.id', 'assignment_versions.assignment_id', 'assignment_versions.language'], name=op.f('fk_submissions_version_id_assignment_id_language_assignment_versions')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_submissions')),
    sa.UniqueConstraint('id', 'version_id', name=op.f('uq_submissions_id_version_id')),
    sa.UniqueConstraint('student_id', 'idempotency_key', name=op.f('uq_submissions_student_id_idempotency_key'))
    )
    op.create_index('ix_submissions_assignment_created', 'submissions', ['assignment_id', 'created_at'], unique=False)
    op.create_index('ix_submissions_status', 'submissions', ['status'], unique=False)
    op.create_index('ix_submissions_student_created', 'submissions', ['student_id', 'created_at'], unique=False)
    op.create_table('grading_jobs',
    sa.Column('submission_id', sa.Uuid(), nullable=False),
    sa.Column('attempts', sa.Integer(), nullable=False),
    sa.Column('available_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('claim_token', sa.Uuid(), nullable=True),
    sa.Column('lease_until', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint('(claim_token IS NULL) = (lease_until IS NULL)', name=op.f('ck_grading_jobs_paired_lease')),
    sa.CheckConstraint('attempts BETWEEN 0 AND 3', name=op.f('ck_grading_jobs_bounded_attempts')),
    sa.ForeignKeyConstraint(['submission_id'], ['submissions.id'], name=op.f('fk_grading_jobs_submission_id_submissions')),
    sa.PrimaryKeyConstraint('submission_id', name=op.f('pk_grading_jobs'))
    )
    op.create_index('ix_grading_jobs_available', 'grading_jobs', ['available_at', 'submission_id'], unique=False, postgresql_where=sa.text('available_at IS NOT NULL'))
    op.create_index('ix_grading_jobs_lease', 'grading_jobs', ['lease_until'], unique=False)
    op.create_table('submission_test_results',
    sa.Column('submission_id', sa.Uuid(), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('version_id', sa.Uuid(), nullable=False),
    sa.Column('verdict', sa.String(length=16), nullable=False),
    sa.Column('stdout', sa.Text(), nullable=False),
    sa.Column('stderr', sa.Text(), nullable=False),
    sa.CheckConstraint("verdict IN ('passed', 'wrong_answer', 'compile_error', 'runtime_error', 'timeout', 'memory_limit')", name=op.f('ck_submission_test_results_verdict')),
    sa.CheckConstraint('length(stdout) <= 2048 AND length(stderr) <= 2048', name=op.f('ck_submission_test_results_evidence_size')),
    sa.ForeignKeyConstraint(['submission_id', 'version_id'], ['submissions.id', 'submissions.version_id'], name=op.f('fk_submission_test_results_submission_id_version_id_submissions')),
    sa.ForeignKeyConstraint(['version_id', 'position'], ['assignment_test_cases.version_id', 'assignment_test_cases.position'], name=op.f('fk_submission_test_results_version_id_position_assignment_test_cases')),
    sa.PrimaryKeyConstraint('submission_id', 'position', name=op.f('pk_submission_test_results'))
    )
    op.create_index('ix_submission_test_results_case', 'submission_test_results', ['version_id', 'position'], unique=False)


    op.execute("""
        CREATE FUNCTION protect_submission_snapshot() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NOT EXISTS (SELECT FROM public.assignment_versions WHERE id = NEW.version_id
                               AND published_at IS NOT NULL) THEN
                    RAISE EXCEPTION 'Submissions require a published version' USING ERRCODE = '23514';
                END IF;
            ELSIF (NEW.id, NEW.student_id, NEW.assignment_id, NEW.version_id, NEW.language,
                   NEW.source_code, NEW.idempotency_key, NEW.created_at) IS DISTINCT FROM
                  (OLD.id, OLD.student_id, OLD.assignment_id, OLD.version_id, OLD.language,
                   OLD.source_code, OLD.idempotency_key, OLD.created_at) THEN
                RAISE EXCEPTION 'Submission snapshot is immutable' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER submission_snapshot_immutable
        BEFORE INSERT OR UPDATE ON submissions
        FOR EACH ROW EXECUTE FUNCTION protect_submission_snapshot()
    """)


def downgrade() -> None:
    op.drop_index('ix_submission_test_results_case', table_name='submission_test_results')
    op.drop_table('submission_test_results')
    op.drop_index('ix_grading_jobs_lease', table_name='grading_jobs')
    op.drop_index('ix_grading_jobs_available', table_name='grading_jobs')
    op.drop_table('grading_jobs')
    op.drop_index('ix_submissions_student_created', table_name='submissions')
    op.drop_index('ix_submissions_status', table_name='submissions')
    op.drop_index('ix_submissions_assignment_created', table_name='submissions')
    op.drop_table('submissions')
    op.drop_constraint(op.f('uq_assignment_versions_id_assignment_id_language'), 'assignment_versions', type_='unique')
    op.execute("DROP FUNCTION protect_submission_snapshot()")
