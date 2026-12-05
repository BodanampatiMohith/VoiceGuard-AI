"""Initial schema

Revision ID: 0001
Revises:
Create Date: 2024-12-05
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create ENUMs
    op.execute("CREATE TYPE userrole AS ENUM ('ADMIN', 'COMPLIANCE_ANALYST', 'VIEWER')")
    op.execute("CREATE TYPE callstatus AS ENUM ('RECEIVED', 'QUEUED', 'PROCESSING', 'COMPLETED', 'FAILED', 'REQUIRES_REVIEW')")
    op.execute("CREATE TYPE auditstatus AS ENUM ('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'UNCERTAIN')")
    op.execute("CREATE TYPE policycategory AS ENUM ('PRIVACY_CONFIDENTIALITY', 'UNAUTHORIZED_COMMITMENTS', 'MISLEADING_INFORMATION', 'HARMFUL_RESPONSES', 'CONSENT_VERIFICATION', 'GENERAL_VIOLATIONS')")
    op.execute("CREATE TYPE severity AS ENUM ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')")
    op.execute("CREATE TYPE riskband AS ENUM ('SAFE', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')")
    op.execute("CREATE TYPE alertstatus AS ENUM ('OPEN', 'ACKNOWLEDGED', 'INVESTIGATING', 'RESOLVED', 'CLOSED')")
    op.execute("CREATE TYPE alerttype AS ENUM ('CRITICAL_VIOLATION', 'HIGH_RISK_CALL', 'REPEATED_VIOLATION', 'VIOLATION_SPIKE', 'PROCESSING_FAILURE', 'SYSTEM_HEALTH')")
    op.execute("CREATE TYPE detectionmethod AS ENUM ('DETERMINISTIC', 'PATTERN_MATCH', 'NLP_CLASSIFIER', 'CONTEXTUAL_ANALYSIS', 'LLM_SEMANTIC', 'COMPOSITE')")
    op.execute("CREATE TYPE feedbacklabel AS ENUM ('CORRECT_DETECTION', 'FALSE_POSITIVE', 'MISSED_VIOLATION', 'UNCERTAIN', 'REQUIRES_POLICY_CLARIFICATION')")

    # users
    op.create_table('users',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('username', sa.String(100), nullable=False),
        sa.Column('hashed_password', sa.String(255), nullable=False),
        sa.Column('full_name', sa.String(255), nullable=True),
        sa.Column('role', sa.Enum('ADMIN', 'COMPLIANCE_ANALYST', 'VIEWER', name='userrole'), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_verified', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('last_login', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
        sa.UniqueConstraint('username'),
    )
    op.create_index('ix_users_email', 'users', ['email'])
    op.create_index('ix_users_username', 'users', ['username'])

    # auth_events
    op.create_table('auth_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('event_type', sa.String(50), nullable=False),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('user_agent', sa.String(500), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )

    # policies
    op.create_table('policies',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('policy_code', sa.String(50), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('category', sa.Enum('PRIVACY_CONFIDENTIALITY', 'UNAUTHORIZED_COMMITMENTS', 'MISLEADING_INFORMATION', 'HARMFUL_RESPONSES', 'CONSENT_VERIFICATION', 'GENERAL_VIOLATIONS', name='policycategory'), nullable=False),
        sa.Column('severity', sa.Enum('LOW', 'MEDIUM', 'HIGH', 'CRITICAL', name='severity'), nullable=False),
        sa.Column('detection_config', postgresql.JSON(astext_type=sa.Text()), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('effective_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.String(255), nullable=False),
        sa.Column('updated_by', sa.String(255), nullable=True),
        sa.Column('current_version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('policy_code'),
    )
    op.create_index('ix_policies_policy_code', 'policies', ['policy_code'])
    op.create_index('ix_policies_category_active', 'policies', ['category', 'is_active'])

    # policy_versions
    op.create_table('policy_versions',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('policy_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('version_number', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('category', sa.Enum('PRIVACY_CONFIDENTIALITY', 'UNAUTHORIZED_COMMITMENTS', 'MISLEADING_INFORMATION', 'HARMFUL_RESPONSES', 'CONSENT_VERIFICATION', 'GENERAL_VIOLATIONS', name='policycategory'), nullable=False),
        sa.Column('severity', sa.Enum('LOW', 'MEDIUM', 'HIGH', 'CRITICAL', name='severity'), nullable=False),
        sa.Column('detection_config', postgresql.JSON(astext_type=sa.Text()), nullable=False),
        sa.Column('change_summary', sa.Text(), nullable=True),
        sa.Column('created_by', sa.String(255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['policy_id'], ['policies.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('policy_id', 'version_number', name='uq_policy_version'),
    )

    # calls
    op.create_table('calls',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('call_id', sa.String(255), nullable=False),
        sa.Column('agent_id', sa.String(255), nullable=False),
        sa.Column('customer_ref', sa.String(255), nullable=True),
        sa.Column('call_timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('duration_seconds', sa.Integer(), nullable=True),
        sa.Column('language', sa.String(10), nullable=False, server_default='en'),
        sa.Column('source', sa.String(100), nullable=True),
        sa.Column('status', sa.Enum('RECEIVED', 'QUEUED', 'PROCESSING', 'COMPLETED', 'FAILED', 'REQUIRES_REVIEW', name='callstatus'), nullable=False),
        sa.Column('raw_transcript', sa.Text(), nullable=False),
        sa.Column('metadata', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('idempotency_key', sa.String(255), nullable=False),
        sa.Column('payload_size_bytes', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('call_id'),
        sa.UniqueConstraint('idempotency_key'),
    )
    op.create_index('ix_calls_call_id', 'calls', ['call_id'])
    op.create_index('ix_calls_agent_id', 'calls', ['agent_id'])
    op.create_index('ix_calls_status', 'calls', ['status'])
    op.create_index('ix_calls_agent_id_created_at', 'calls', ['agent_id', 'created_at'])
    op.create_index('ix_calls_status_created_at', 'calls', ['status', 'created_at'])

    # conversation_messages
    op.create_table('conversation_messages',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('call_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('sequence_number', sa.Integer(), nullable=False),
        sa.Column('speaker', sa.String(50), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('redacted_content', sa.Text(), nullable=True),
        sa.Column('has_pii', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('timestamp_offset_ms', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['call_id'], ['calls.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('call_id', 'sequence_number', name='uq_message_call_seq'),
    )
    op.create_index('ix_messages_call_id_seq', 'conversation_messages', ['call_id', 'sequence_number'])

    # audit_jobs
    op.create_table('audit_jobs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('call_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('celery_task_id', sa.String(255), nullable=True),
        sa.Column('status', sa.Enum('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'UNCERTAIN', name='auditstatus'), nullable=False),
        sa.Column('audit_version', sa.String(50), nullable=False, server_default='1.0'),
        sa.Column('detector_version', sa.String(50), nullable=False, server_default='1.0'),
        sa.Column('policy_snapshot', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('processing_duration_ms', sa.Integer(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['call_id'], ['calls.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_audit_jobs_call_id', 'audit_jobs', ['call_id'])
    op.create_index('ix_audit_jobs_status_created', 'audit_jobs', ['status', 'created_at'])

    # audit_results
    op.create_table('audit_results',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('job_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('call_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('status', sa.Enum('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'UNCERTAIN', name='auditstatus'), nullable=False),
        sa.Column('risk_score', sa.Float(), nullable=False, server_default='0'),
        sa.Column('risk_band', sa.Enum('SAFE', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL', name='riskband'), nullable=False),
        sa.Column('has_critical_violation', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('violation_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('score_breakdown', postgresql.JSON(astext_type=sa.Text()), nullable=False),
        sa.Column('summary', sa.Text(), nullable=True),
        sa.Column('is_uncertain', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('scoring_version', sa.String(50), nullable=False, server_default='1.0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['call_id'], ['calls.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['job_id'], ['audit_jobs.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('job_id'),
    )
    op.create_index('ix_audit_results_job_id', 'audit_results', ['job_id'])
    op.create_index('ix_audit_results_call_id', 'audit_results', ['call_id'])
    op.create_index('ix_audit_results_risk_band_created', 'audit_results', ['risk_band', 'created_at'])
    op.create_index('ix_audit_results_critical_created', 'audit_results', ['has_critical_violation', 'created_at'])

    # violations
    op.create_table('violations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('audit_result_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('policy_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('policy_version', sa.Integer(), nullable=False),
        sa.Column('detection_method', sa.Enum('DETERMINISTIC', 'PATTERN_MATCH', 'NLP_CLASSIFIER', 'CONTEXTUAL_ANALYSIS', 'LLM_SEMANTIC', 'COMPOSITE', name='detectionmethod'), nullable=False),
        sa.Column('severity', sa.Enum('LOW', 'MEDIUM', 'HIGH', 'CRITICAL', name='severity'), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False),
        sa.Column('is_confirmed', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('is_uncertain', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('explanation', sa.Text(), nullable=False),
        sa.Column('recommended_action', sa.String(500), nullable=True),
        sa.Column('source_message_sequence', sa.Integer(), nullable=True),
        sa.Column('source_speaker', sa.String(50), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['audit_result_id'], ['audit_results.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['policy_id'], ['policies.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_violations_audit_result_id', 'violations', ['audit_result_id'])
    op.create_index('ix_violations_severity_created', 'violations', ['severity', 'created_at'])

    # evidence_records
    op.create_table('evidence_records',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('violation_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('source_message_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('sequence_number', sa.Integer(), nullable=False),
        sa.Column('speaker', sa.String(50), nullable=False),
        sa.Column('exact_content', sa.Text(), nullable=False),
        sa.Column('matched_pattern', sa.String(500), nullable=True),
        sa.Column('context_before', sa.Text(), nullable=True),
        sa.Column('context_after', sa.Text(), nullable=True),
        sa.Column('timestamp_offset_ms', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['violation_id'], ['violations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['source_message_id'], ['conversation_messages.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_evidence_records_violation_id', 'evidence_records', ['violation_id'])

    # reviewer_feedback
    op.create_table('reviewer_feedback',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('audit_result_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('reviewer_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('label', sa.Enum('CORRECT_DETECTION', 'FALSE_POSITIVE', 'MISSED_VIOLATION', 'UNCERTAIN', 'REQUIRES_POLICY_CLARIFICATION', name='feedbacklabel'), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('violation_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('feedback_version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['audit_result_id'], ['audit_results.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['reviewer_id'], ['users.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['violation_id'], ['violations.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_reviewer_feedback_audit_result_id', 'reviewer_feedback', ['audit_result_id'])

    # alerts
    op.create_table('alerts',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('alert_type', sa.Enum('CRITICAL_VIOLATION', 'HIGH_RISK_CALL', 'REPEATED_VIOLATION', 'VIOLATION_SPIKE', 'PROCESSING_FAILURE', 'SYSTEM_HEALTH', name='alerttype'), nullable=False),
        sa.Column('severity', sa.Enum('LOW', 'MEDIUM', 'HIGH', 'CRITICAL', name='severity'), nullable=False),
        sa.Column('status', sa.Enum('OPEN', 'ACKNOWLEDGED', 'INVESTIGATING', 'RESOLVED', 'CLOSED', name='alertstatus'), nullable=False),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('call_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('audit_result_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('agent_id', sa.String(255), nullable=True),
        sa.Column('dedup_key', sa.String(255), nullable=True),
        sa.Column('acknowledged_by', sa.String(255), nullable=True),
        sa.Column('acknowledged_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('assigned_to', sa.String(255), nullable=True),
        sa.Column('resolved_by', sa.String(255), nullable=True),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('metadata', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['audit_result_id'], ['audit_results.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['call_id'], ['calls.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('dedup_key'),
    )
    op.create_index('ix_alerts_alert_type', 'alerts', ['alert_type'])
    op.create_index('ix_alerts_status', 'alerts', ['status'])
    op.create_index('ix_alerts_call_id', 'alerts', ['call_id'])
    op.create_index('ix_alerts_agent_id', 'alerts', ['agent_id'])
    op.create_index('ix_alerts_status_severity_created', 'alerts', ['status', 'severity', 'created_at'])

    # investigation_notes
    op.create_table('investigation_notes',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('alert_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('author_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['alert_id'], ['alerts.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['author_id'], ['users.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_investigation_notes_alert_id', 'investigation_notes', ['alert_id'])

    # agent_metrics
    op.create_table('agent_metrics',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('agent_id', sa.String(255), nullable=False),
        sa.Column('metric_date', sa.Date(), nullable=False),
        sa.Column('calls_audited', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('violation_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('critical_violation_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('false_positive_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('avg_risk_score', sa.Float(), nullable=False, server_default='0'),
        sa.Column('violation_categories', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_agent_metrics_agent_date', 'agent_metrics', ['agent_id', 'metric_date'], unique=True)

    # policy_simulations
    op.create_table('policy_simulations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('policy_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('draft_config', postgresql.JSON(astext_type=sa.Text()), nullable=False),
        sa.Column('status', sa.String(50), nullable=False, server_default='PENDING'),
        sa.Column('total_calls_tested', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('new_violations_found', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('removed_violations', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('new_false_positives', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('comparison_results', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('created_by', sa.String(255), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['policy_id'], ['policies.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )

    # system_events
    op.create_table('system_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('event_type', sa.String(100), nullable=False),
        sa.Column('severity', sa.String(20), nullable=False, server_default='INFO'),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('metadata', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_system_events_event_type', 'system_events', ['event_type'])
    op.create_index('ix_system_events_created_at', 'system_events', ['created_at'])


def downgrade() -> None:
    op.drop_table('system_events')
    op.drop_table('policy_simulations')
    op.drop_table('agent_metrics')
    op.drop_table('investigation_notes')
    op.drop_table('alerts')
    op.drop_table('reviewer_feedback')
    op.drop_table('evidence_records')
    op.drop_table('violations')
    op.drop_table('audit_results')
    op.drop_table('audit_jobs')
    op.drop_table('conversation_messages')
    op.drop_table('calls')
    op.drop_table('policy_versions')
    op.drop_table('policies')
    op.drop_table('auth_events')
    op.drop_table('users')
    # Drop enums
    op.execute("DROP TYPE IF EXISTS feedbacklabel")
    op.execute("DROP TYPE IF EXISTS detectionmethod")
    op.execute("DROP TYPE IF EXISTS alerttype")
    op.execute("DROP TYPE IF EXISTS alertstatus")
    op.execute("DROP TYPE IF EXISTS riskband")
    op.execute("DROP TYPE IF EXISTS severity")
    op.execute("DROP TYPE IF EXISTS policycategory")
    op.execute("DROP TYPE IF EXISTS auditstatus")
    op.execute("DROP TYPE IF EXISTS callstatus")
    op.execute("DROP TYPE IF EXISTS userrole")
