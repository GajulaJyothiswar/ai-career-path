"""note versions and consent cleanup

Revision ID: 9c4d7e2a1f60
Revises: b8f1c2d3a4e5
Create Date: 2026-11-23 23:10:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '9c4d7e2a1f60'
down_revision = 'b8f1c2d3a4e5'
branch_labels = None
depends_on = None


def upgrade():
    # Backfill existing notes at version 0 so currently open clients that do
    # not send expected_version keep working (backward-compatible PATCH/DELETE).
    with op.batch_alter_table('guidance_notes', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'version',
                sa.Integer(),
                nullable=False,
                server_default='0',
            )
        )

    # No application logic reads this field; feedback consent is recorded per
    # StudentFeedback submission. SQLite batch mode safely recreates the table.
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('consent_feedback')


def downgrade():
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'consent_feedback',
                sa.Boolean(),
                nullable=False,
                server_default='0',
            )
        )

    with op.batch_alter_table('guidance_notes', schema=None) as batch_op:
        batch_op.drop_column('version')
