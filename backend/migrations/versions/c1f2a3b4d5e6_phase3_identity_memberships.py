"""phase3 identity memberships

Adds institution and membership tables plus tenant linkage columns. Additive only.

Revision ID: c1f2a3b4d5e6
Revises: 9c4d7e2a1f60
Create Date: 2026-11-24 16:20:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'c1f2a3b4d5e6'
down_revision = '9c4d7e2a1f60'
branch_labels = None
depends_on = None


ACTIVE_STUDENT_WHERE = "status = 'active' AND membership_role = 'student'"


def upgrade():
    op.create_table(
        'institutions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False),
        sa.Column('institution_type', sa.String(length=50), nullable=False, server_default='school'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_institutions_code', 'institutions', ['code'], unique=True)
    op.create_index('ix_institutions_institution_type', 'institutions', ['institution_type'], unique=False)

    op.create_table(
        'institution_memberships',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('institution_id', sa.Integer(), nullable=False),
        sa.Column('membership_role', sa.String(length=30), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='active'),
        sa.Column('deactivated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'user_id', 'institution_id', 'membership_role',
            name='uq_user_institution_membership_role',
        ),
        sa.CheckConstraint(
            "membership_role IN ('student', 'counsellor', 'institution_admin')",
            name='ck_membership_role',
        ),
        sa.CheckConstraint(
            "status IN ('active', 'inactive')",
            name='ck_membership_status',
        ),
    )
    op.create_index('ix_institution_memberships_user_id', 'institution_memberships', ['user_id'], unique=False)
    op.create_index('ix_institution_memberships_institution_id', 'institution_memberships', ['institution_id'], unique=False)
    op.create_index('ix_institution_memberships_membership_role', 'institution_memberships', ['membership_role'], unique=False)
    op.create_index('ix_institution_memberships_status', 'institution_memberships', ['status'], unique=False)
    op.create_index(
        'uq_active_student_membership',
        'institution_memberships',
        ['user_id'],
        unique=True,
        sqlite_where=sa.text(ACTIVE_STUDENT_WHERE),
        postgresql_where=sa.text(ACTIVE_STUDENT_WHERE),
    )

    op.add_column(
        'student_counsellor_assignments',
        sa.Column('institution_id', sa.Integer(), nullable=True),
    )
    op.create_index(
        'ix_student_counsellor_assignments_institution_id',
        'student_counsellor_assignments',
        ['institution_id'],
        unique=False,
    )
    op.create_foreign_key(
        'fk_student_counsellor_assignments_institution',
        'student_counsellor_assignments',
        'institutions',
        ['institution_id'],
        ['id'],
        ondelete='SET NULL',
    )

    op.add_column('activity_logs', sa.Column('institution_id', sa.Integer(), nullable=True))
    op.create_index('ix_activity_logs_institution_id', 'activity_logs', ['institution_id'], unique=False)
    op.create_foreign_key(
        'fk_activity_logs_institution',
        'activity_logs',
        'institutions',
        ['institution_id'],
        ['id'],
        ondelete='SET NULL',
    )

    # Existing assignments predate institutions. Backfill where the counsellor
    # has one unambiguous active membership; unmapped rows stay null and can be
    # repaired by an administrator after institution onboarding.
    op.execute(sa.text("""
        UPDATE student_counsellor_assignments AS a
        SET institution_id = (
            SELECT m.institution_id
            FROM counsellor_profiles AS cp
            JOIN institution_memberships AS m
              ON m.user_id = cp.user_id
             AND m.membership_role = 'counsellor'
             AND m.status = 'active'
            WHERE cp.id = a.counsellor_profile_id
            LIMIT 1
        )
        WHERE a.institution_id IS NULL
    """))


def downgrade():
    op.execute(sa.text("UPDATE student_counsellor_assignments SET institution_id = NULL"))
    op.execute(sa.text("UPDATE activity_logs SET institution_id = NULL"))

    op.drop_constraint('fk_activity_logs_institution', 'activity_logs', type_='foreignkey')
    op.drop_index('ix_activity_logs_institution_id', table_name='activity_logs')
    op.drop_column('activity_logs', 'institution_id')

    op.drop_constraint(
        'fk_student_counsellor_assignments_institution',
        'student_counsellor_assignments',
        type_='foreignkey',
    )
    op.drop_index('ix_student_counsellor_assignments_institution_id', table_name='student_counsellor_assignments')
    op.drop_column('student_counsellor_assignments', 'institution_id')

    op.drop_index('uq_active_student_membership', table_name='institution_memberships')
    op.drop_index('ix_institution_memberships_status', table_name='institution_memberships')
    op.drop_index('ix_institution_memberships_membership_role', table_name='institution_memberships')
    op.drop_index('ix_institution_memberships_institution_id', table_name='institution_memberships')
    op.drop_index('ix_institution_memberships_user_id', table_name='institution_memberships')
    op.drop_table('institution_memberships')

    op.drop_index('ix_institutions_institution_type', table_name='institutions')
    op.drop_index('ix_institutions_code', table_name='institutions')
    op.drop_table('institutions')
