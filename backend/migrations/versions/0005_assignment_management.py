"""assignment_management

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-14 15:42:05.153970
"""

from alembic import op
import sqlalchemy as sa


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('concept_tags',
    sa.Column('name', sa.String(length=40), nullable=False),
    sa.CheckConstraint("name ~ '^[a-z0-9][a-z0-9-]{0,39}$'", name=op.f('ck_concept_tags_slug')),
    sa.PrimaryKeyConstraint('name', name=op.f('pk_concept_tags'))
    )
    op.create_table('assignments',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('classroom_id', sa.Uuid(), nullable=False),
    sa.Column('created_by_id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['classroom_id'], ['classrooms.id'], name=op.f('fk_assignments_classroom_id_classrooms')),
    sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], name=op.f('fk_assignments_created_by_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_assignments'))
    )
    op.create_index(op.f('ix_assignments_classroom_id'), 'assignments', ['classroom_id'], unique=False)
    op.create_index(op.f('ix_assignments_created_by_id'), 'assignments', ['created_by_id'], unique=False)
    op.create_table('assignment_versions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('assignment_id', sa.Uuid(), nullable=False),
    sa.Column('number', sa.Integer(), nullable=False),
    sa.Column('generation', sa.BigInteger(), nullable=False),
    sa.Column('title', sa.String(length=160), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('learning_objectives', sa.String(length=4000), nullable=False),
    sa.Column('difficulty', sa.String(length=12), nullable=False),
    sa.Column('language', sa.String(length=6), nullable=False),
    sa.Column('input_format', sa.String(length=4000), nullable=False),
    sa.Column('output_format', sa.String(length=4000), nullable=False),
    sa.Column('constraints', sa.String(length=4000), nullable=False),
    sa.Column('starter_code', sa.Text(), nullable=True),
    sa.Column('deadline', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("difficulty IN ('beginner', 'intermediate', 'advanced')", name=op.f('ck_assignment_versions_difficulty')),
    sa.CheckConstraint("language IN ('python', 'c')", name=op.f('ck_assignment_versions_language')),
    sa.CheckConstraint('length(btrim(title)) > 0 AND length(btrim(description)) BETWEEN 1 AND 12000', name=op.f('ck_assignment_versions_required_text')),
    sa.CheckConstraint('number > 0 AND generation > 0', name=op.f('ck_assignment_versions_version_positive')),
    sa.CheckConstraint('starter_code IS NULL OR length(starter_code) <= 20000', name=op.f('ck_assignment_versions_starter_size')),
    sa.ForeignKeyConstraint(['assignment_id'], ['assignments.id'], name=op.f('fk_assignment_versions_assignment_id_assignments')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_assignment_versions')),
    sa.UniqueConstraint('assignment_id', 'number', name=op.f('uq_assignment_versions_assignment_id_number')),
    sa.UniqueConstraint('id', 'language', name=op.f('uq_assignment_versions_id_language'))
    )
    op.create_index('uq_assignment_versions_draft', 'assignment_versions', ['assignment_id'], unique=True, postgresql_where=sa.text('published_at IS NULL'))
    op.create_table('assignment_concepts',
    sa.Column('version_id', sa.Uuid(), nullable=False),
    sa.Column('tag', sa.String(length=40), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.CheckConstraint('position BETWEEN 1 AND 12', name=op.f('ck_assignment_concepts_position')),
    sa.ForeignKeyConstraint(['tag'], ['concept_tags.name'], name=op.f('fk_assignment_concepts_tag_concept_tags')),
    sa.ForeignKeyConstraint(['version_id'], ['assignment_versions.id'], name=op.f('fk_assignment_concepts_version_id_assignment_versions')),
    sa.PrimaryKeyConstraint('version_id', 'tag', name=op.f('pk_assignment_concepts')),
    sa.UniqueConstraint('version_id', 'position', name=op.f('uq_assignment_concepts_version_id_position'))
    )
    op.create_index(op.f('ix_assignment_concepts_tag'), 'assignment_concepts', ['tag'], unique=False)
    op.create_table('assignment_test_cases',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('version_id', sa.Uuid(), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('visibility', sa.String(length=6), nullable=False),
    sa.Column('input', sa.Text(), nullable=False),
    sa.Column('expected_output', sa.Text(), nullable=False),
    sa.CheckConstraint("visibility IN ('public', 'hidden')", name=op.f('ck_assignment_test_cases_visibility')),
    sa.CheckConstraint('length(input) <= 8000 AND length(expected_output) <= 8000', name=op.f('ck_assignment_test_cases_size')),
    sa.CheckConstraint('position BETWEEN 1 AND 20', name=op.f('ck_assignment_test_cases_position')),
    sa.ForeignKeyConstraint(['version_id'], ['assignment_versions.id'], name=op.f('fk_assignment_test_cases_version_id_assignment_versions')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_assignment_test_cases')),
    sa.UniqueConstraint('version_id', 'position', name=op.f('uq_assignment_test_cases_version_id_position'))
    )
    op.create_table('reference_solutions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('version_id', sa.Uuid(), nullable=False),
    sa.Column('language', sa.String(length=6), nullable=False),
    sa.Column('slot', sa.Integer(), nullable=False),
    sa.Column('source_code', sa.Text(), nullable=False),
    sa.Column('validation_status', sa.String(length=7), nullable=False),
    sa.Column('validated_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('validated_generation', sa.BigInteger(), nullable=True),
    sa.CheckConstraint("(validation_status = 'pending' AND validated_at IS NULL AND validated_generation IS NULL) OR (validation_status IN ('passed', 'failed') AND validated_at IS NOT NULL AND validated_generation IS NOT NULL AND validated_generation > 0)", name=op.f('ck_reference_solutions_validation_state')),
    sa.CheckConstraint('length(btrim(source_code)) BETWEEN 1 AND 20000', name=op.f('ck_reference_solutions_source_size')),
    sa.CheckConstraint('slot BETWEEN 1 AND 3', name=op.f('ck_reference_solutions_slot')),
    sa.ForeignKeyConstraint(['version_id', 'language'], ['assignment_versions.id', 'assignment_versions.language'], name=op.f('fk_reference_solutions_version_id_language_assignment_versions')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reference_solutions')),
    sa.UniqueConstraint('version_id', 'slot', name=op.f('uq_reference_solutions_version_id_slot'))
    )


    op.execute("""
        CREATE FUNCTION protect_published_assignment_version() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
        BEGIN
            IF OLD.published_at IS NOT NULL THEN
                RAISE EXCEPTION 'Published assignment version is immutable' USING ERRCODE = '23514';
            END IF;
            IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER assignment_version_immutable
        BEFORE UPDATE OR DELETE ON assignment_versions
        FOR EACH ROW EXECUTE FUNCTION protect_published_assignment_version()
    """)
    op.execute("""
        CREATE FUNCTION protect_published_assignment_child() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
        DECLARE
            parent_id uuid;
            publication timestamptz;
        BEGIN
            IF TG_OP = 'UPDATE' AND OLD.version_id IS DISTINCT FROM NEW.version_id THEN
                RAISE EXCEPTION 'Assignment child cannot move between versions' USING ERRCODE = '23514';
            END IF;
            IF TG_OP = 'DELETE' THEN parent_id := OLD.version_id;
            ELSE parent_id := NEW.version_id; END IF;
            SELECT published_at INTO publication FROM public.assignment_versions
                WHERE id = parent_id FOR UPDATE;
            IF publication IS NOT NULL THEN
                RAISE EXCEPTION 'Published assignment children are immutable' USING ERRCODE = '23514';
            END IF;
            IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
            RETURN NEW;
        END;
        $$
    """)
    for table in ("assignment_test_cases", "reference_solutions", "assignment_concepts"):
        op.execute(f"""
            CREATE TRIGGER assignment_child_immutable
            BEFORE INSERT OR UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION protect_published_assignment_child()
        """)


def downgrade() -> None:
    op.drop_table('reference_solutions')
    op.drop_table('assignment_test_cases')
    op.drop_index(op.f('ix_assignment_concepts_tag'), table_name='assignment_concepts')
    op.drop_table('assignment_concepts')
    op.drop_index('uq_assignment_versions_draft', table_name='assignment_versions', postgresql_where=sa.text('published_at IS NULL'))
    op.drop_table('assignment_versions')
    op.drop_index(op.f('ix_assignments_created_by_id'), table_name='assignments')
    op.drop_index(op.f('ix_assignments_classroom_id'), table_name='assignments')
    op.drop_table('assignments')
    op.drop_table('concept_tags')
    op.execute("DROP FUNCTION protect_published_assignment_child()")
    op.execute("DROP FUNCTION protect_published_assignment_version()")
