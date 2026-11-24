"""phase5 guidance explainability and minimal assessment fields

Adds optional assessment fields, stored recommendation explanation inputs,
explicit roadmap task kinds, and structured catalogue source metadata. Every
column is additive and nullable/defaulted so existing profiles and catalogue
records remain valid.

Revision ID: a6b7c8d9e0f1
Revises: f5b2c3d4e5f6
Create Date: 2026-11-24 17:30:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'a6b7c8d9e0f1'
down_revision = 'f5b2c3d4e5f6'
branch_labels = None
depends_on = None


CATALOGUE_TABLES = (
    'education_pathways',
    'careers',
    'courses',
    'learning_resources',
)

TASK_KINDS = ('milestone', 'practice', 'project', 'resource', 'review')


def upgrade():
    # Minimal additional questionnaire inputs. Class 10 percentage remains the
    # only required finalisation field; no marksheet file is stored.
    op.add_column('student_profiles', sa.Column('preferred_subjects', sa.JSON(), nullable=True))
    op.add_column('student_profiles', sa.Column('preferred_stream', sa.String(length=80), nullable=True))
    op.add_column('student_profiles', sa.Column('career_goals', sa.JSON(), nullable=True))
    op.add_column(
        'student_profiles',
        sa.Column(
            'marksheet_upload_consent',
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column('student_profiles', sa.Column('marksheet_note', sa.Text(), nullable=True))

    # Stored explanation inputs for transparent rule/ML blending.
    op.add_column('recommendations', sa.Column('score_breakdown', sa.JSON(), nullable=True))
    op.add_column('recommendations', sa.Column('explanation_inputs', sa.JSON(), nullable=True))

    # Explicit task kinds make roadmap stages actionable without changing the
    # existing status/progress model.
    op.add_column(
        'roadmap_tasks',
        sa.Column(
            'task_kind',
            sa.String(length=30),
            nullable=False,
            server_default='practice',
        ),
    )
    op.create_check_constraint(
        'ck_roadmap_task_kind',
        'roadmap_tasks',
        "task_kind IN ('milestone', 'practice', 'project', 'resource', 'review')",
    )

    for table in CATALOGUE_TABLES:
        op.add_column(table, sa.Column('source_name', sa.String(length=150), nullable=True))
        op.add_column(table, sa.Column('source_url', sa.String(length=500), nullable=True))
        op.add_column(table, sa.Column('last_verified_date', sa.Date(), nullable=True))
        op.add_column(table, sa.Column('applicable_conditions', sa.Text(), nullable=True))


def downgrade():
    for table in CATALOGUE_TABLES:
        op.drop_column(table, 'applicable_conditions')
        op.drop_column(table, 'last_verified_date')
        op.drop_column(table, 'source_url')
        op.drop_column(table, 'source_name')

    op.drop_constraint('ck_roadmap_task_kind', 'roadmap_tasks', type_='check')
    op.drop_column('roadmap_tasks', 'task_kind')

    op.drop_column('recommendations', 'explanation_inputs')
    op.drop_column('recommendations', 'score_breakdown')

    op.drop_column('student_profiles', 'marksheet_note')
    op.drop_column('student_profiles', 'marksheet_upload_consent')
    op.drop_column('student_profiles', 'career_goals')
    op.drop_column('student_profiles', 'preferred_stream')
    op.drop_column('student_profiles', 'preferred_subjects')
