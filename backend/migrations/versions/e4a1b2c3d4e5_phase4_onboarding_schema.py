"""phase4 onboarding schema

Adds institution verification fields, invitations, school consent and privacy
requests. Existing institutions are backfilled to ``verified`` so Phase 3
tenants keep working without a data migration.

Revision ID: e4a1b2c3d4e5
Revises: d6e5f4a3b2c1
Create Date: 2026-11-24 17:10:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'e4a1b2c3d4e5'
down_revision = 'd6e5f4a3b2c1'
branch_labels = None
depends_on = None


ACTIVE_CONSENT_WHERE = "withdrawn_at IS NULL"


def upgrade():
    op.add_column(
        'institutions',
        sa.Column(
            'verification_status',
            sa.String(length=20),
            nullable=False,
            server_default='verified',
        ),
    )
    op.add_column('institutions', sa.Column('verification_notes', sa.Text(), nullable=True))
    op.add_column('institutions', sa.Column('verified_by_id', sa.Integer(), nullable=True))
    op.add_column('institutions', sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('institutions', sa.Column('registered_by_id', sa.Integer(), nullable=True))
    op.add_column('institutions', sa.Column('contact_email', sa.String(length=255), nullable=True))
    op.add_column('institutions', sa.Column('contact_phone', sa.String(length=50), nullable=True))
    op.add_column('institutions', sa.Column('address', sa.Text(), nullable=True))
    op.add_column('institutions', sa.Column('website', sa.String(length=500), nullable=True))
    op.add_column('institutions', sa.Column('state', sa.String(length=120), nullable=True))
    op.add_column('institutions', sa.Column('district', sa.String(length=120), nullable=True))
    op.create_foreign_key(
        'fk_institutions_verified_by', 'institutions', 'users', ['verified_by_id'], ['id'],
        ondelete='SET NULL',
    )
    op.create_foreign_key(
        'fk_institutions_registered_by', 'institutions', 'users', ['registered_by_id'], ['id'],
        ondelete='SET NULL',
    )
    op.create_index(
        'ix_institutions_verification_status', 'institutions', ['verification_status'], unique=False
    )
    op.create_index('ix_institutions_state', 'institutions', ['state'], unique=False)
    op.create_check_constraint(
        'ck_institution_verification_status',
        'institutions',
        "verification_status IN ('pending', 'verified', 'rejected', 'suspended')",
    )

    op.create_table(
        'institution_invitations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('institution_id', sa.Integer(), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('membership_role', sa.String(length=30), nullable=False),
        sa.Column('code_hash', sa.String(length=255), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('consumed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('accepted_by_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['accepted_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code_hash', name='uq_invitation_code_hash'),
        sa.CheckConstraint(
            "membership_role IN ('student', 'counsellor')",
            name='ck_invitation_membership_role',
        ),
    )
    op.create_index('ix_institution_invitations_institution_id', 'institution_invitations', ['institution_id'], unique=False)
    op.create_index('ix_institution_invitations_email', 'institution_invitations', ['email'], unique=False)
    op.create_index('ix_institution_invitations_membership_role', 'institution_invitations', ['membership_role'], unique=False)
    op.create_index('ix_institution_invitations_code_hash', 'institution_invitations', ['code_hash'], unique=True)
    op.create_index('ix_institution_invitations_expires_at', 'institution_invitations', ['expires_at'], unique=False)

    op.create_table(
        'student_school_consents',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('institution_id', sa.Integer(), nullable=False),
        sa.Column('school_participation', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('data_sharing', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('counsellor_access', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('guardian_required', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('guardian_name', sa.String(length=150), nullable=True),
        sa.Column('guardian_relationship', sa.String(length=80), nullable=True),
        sa.Column('guardian_email', sa.String(length=255), nullable=True),
        sa.Column('guardian_consent', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('guardian_consent_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('granted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('withdrawn_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_student_school_consents_user_id', 'student_school_consents', ['user_id'], unique=False)
    op.create_index('ix_student_school_consents_institution_id', 'student_school_consents', ['institution_id'], unique=False)
    op.create_index(
        'uq_active_student_school_consent',
        'student_school_consents',
        ['user_id', 'institution_id'],
        unique=True,
        sqlite_where=sa.text(ACTIVE_CONSENT_WHERE),
        postgresql_where=sa.text(ACTIVE_CONSENT_WHERE),
    )

    op.create_table(
        'privacy_requests',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('institution_id', sa.Integer(), nullable=True),
        sa.Column('request_type', sa.String(length=30), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='pending'),
        sa.Column('details', sa.Text(), nullable=True),
        sa.Column('resolution', sa.Text(), nullable=True),
        sa.Column('reviewer_id', sa.Integer(), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['reviewer_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint(
            "request_type IN ('access', 'correction', 'withdraw_consent', 'delete')",
            name='ck_privacy_request_type',
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'rejected')",
            name='ck_privacy_request_status',
        ),
    )
    op.create_index('ix_privacy_requests_user_id', 'privacy_requests', ['user_id'], unique=False)
    op.create_index('ix_privacy_requests_institution_id', 'privacy_requests', ['institution_id'], unique=False)
    op.create_index('ix_privacy_requests_request_type', 'privacy_requests', ['request_type'], unique=False)
    op.create_index('ix_privacy_requests_status', 'privacy_requests', ['status'], unique=False)

    # Make the backfill explicit even though the server default already set it.
    op.execute(sa.text("UPDATE institutions SET verification_status = 'verified' WHERE verification_status IS NULL"))


def downgrade():
    op.drop_index('ix_privacy_requests_status', table_name='privacy_requests')
    op.drop_index('ix_privacy_requests_request_type', table_name='privacy_requests')
    op.drop_index('ix_privacy_requests_institution_id', table_name='privacy_requests')
    op.drop_index('ix_privacy_requests_user_id', table_name='privacy_requests')
    op.drop_table('privacy_requests')

    op.drop_index('uq_active_student_school_consent', table_name='student_school_consents')
    op.drop_index('ix_student_school_consents_institution_id', table_name='student_school_consents')
    op.drop_index('ix_student_school_consents_user_id', table_name='student_school_consents')
    op.drop_table('student_school_consents')

    op.drop_index('ix_institution_invitations_expires_at', table_name='institution_invitations')
    op.drop_index('ix_institution_invitations_code_hash', table_name='institution_invitations')
    op.drop_index('ix_institution_invitations_membership_role', table_name='institution_invitations')
    op.drop_index('ix_institution_invitations_email', table_name='institution_invitations')
    op.drop_index('ix_institution_invitations_institution_id', table_name='institution_invitations')
    op.drop_table('institution_invitations')

    op.drop_constraint('ck_institution_verification_status', 'institutions', type_='check')
    op.drop_index('ix_institutions_state', table_name='institutions')
    op.drop_index('ix_institutions_verification_status', table_name='institutions')
    op.drop_constraint('fk_institutions_registered_by', 'institutions', type_='foreignkey')
    op.drop_constraint('fk_institutions_verified_by', 'institutions', type_='foreignkey')
    for column in (
        'district', 'state', 'website', 'address', 'contact_phone', 'contact_email',
        'registered_by_id', 'verified_at', 'verified_by_id', 'verification_notes',
        'verification_status',
    ):
        op.drop_column('institutions', column)
