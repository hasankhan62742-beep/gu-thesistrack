-- GU ThesisTrack — PostgreSQL schema (generated from SQLAlchemy models, db/schema.sql)
-- Generated: do not hand-edit; change backend/app/models.py and regenerate.
-- Requires: PostgreSQL 15+. Run: psql $DATABASE_URL -f db/schema.sql
-- All demo data lives in db/migrations/0002_seed_demo.sql, never here.
CREATE EXTENSION IF NOT EXISTS pgcrypto;


CREATE TABLE permissions (
	id VARCHAR(36) NOT NULL, 
	code VARCHAR(100) NOT NULL, 
	resource VARCHAR(100) NOT NULL, 
	action VARCHAR(100) NOT NULL, 
	description TEXT, 
	PRIMARY KEY (id), 
	UNIQUE (code)
);


CREATE TABLE roles (
	id VARCHAR(36) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	label VARCHAR(255) NOT NULL, 
	description TEXT, 
	is_system BOOLEAN, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);


CREATE TABLE tenants (
	id VARCHAR(36) NOT NULL, 
	slug VARCHAR(100) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	short_name VARCHAR(50), 
	country VARCHAR(100), 
	domain VARCHAR(255), 
	primary_color VARCHAR(7), 
	secondary_color VARCHAR(7), 
	logo_url VARCHAR(500), 
	contact_email VARCHAR(255), 
	contact_phone VARCHAR(50), 
	subscription_plan VARCHAR(50), 
	subscription_status VARCHAR(30), 
	is_demo BOOLEAN, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (slug)
);


CREATE TABLE integration_settings (
	id VARCHAR(36) NOT NULL, 
	provider VARCHAR(50) NOT NULL, 
	is_configured BOOLEAN, 
	is_enabled BOOLEAN, 
	config TEXT, 
	last_tested_at TIMESTAMP WITH TIME ZONE, 
	last_test_status VARCHAR(30), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_integration_tenant_provider UNIQUE (tenant_id, provider), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE research_workflows (
	id VARCHAR(36) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	description TEXT, 
	is_default BOOLEAN, 
	is_active BOOLEAN, 
	version INTEGER, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE role_permissions (
	role_id VARCHAR(36) NOT NULL, 
	permission_id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (role_id, permission_id), 
	FOREIGN KEY(role_id) REFERENCES roles (id), 
	FOREIGN KEY(permission_id) REFERENCES permissions (id)
);


CREATE TABLE system_settings (
	id VARCHAR(36) NOT NULL, 
	key VARCHAR(100) NOT NULL, 
	value TEXT, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_setting_tenant_key UNIQUE (tenant_id, key), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE university_profiles (
	id VARCHAR(36) NOT NULL, 
	established_year INTEGER, 
	address TEXT, 
	city VARCHAR(100), 
	province VARCHAR(100), 
	website VARCHAR(255), 
	vice_chancellor VARCHAR(255), 
	registrar VARCHAR(255), 
	director_basr VARCHAR(255), 
	controller_examinations VARCHAR(255), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE users (
	id VARCHAR(36) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	full_name VARCHAR(255) NOT NULL, 
	phone VARCHAR(50), 
	is_active BOOLEAN, 
	is_verified BOOLEAN, 
	last_login_at TIMESTAMP WITH TIME ZONE, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE audit_logs (
	id VARCHAR(36) NOT NULL, 
	tenant_id VARCHAR(36) NOT NULL, 
	actor_id VARCHAR(36), 
	actor_email VARCHAR(255), 
	action VARCHAR(100) NOT NULL, 
	resource_type VARCHAR(100) NOT NULL, 
	resource_id VARCHAR(36), 
	details TEXT, 
	ip_address VARCHAR(45), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id), 
	FOREIGN KEY(actor_id) REFERENCES users (id)
);


CREATE TABLE faculties (
	id VARCHAR(36) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	code VARCHAR(20) NOT NULL, 
	dean_user_id VARCHAR(36), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_faculty_tenant_code UNIQUE (tenant_id, code), 
	FOREIGN KEY(dean_user_id) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE notification_preferences (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	in_app_enabled BOOLEAN, 
	email_enabled BOOLEAN, 
	whatsapp_enabled BOOLEAN, 
	whatsapp_consent BOOLEAN, 
	whatsapp_phone VARCHAR(50), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE user_profiles (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	designation VARCHAR(255), 
	cnic_last4 VARCHAR(4), 
	office VARCHAR(255), 
	bio TEXT, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE user_roles (
	user_id VARCHAR(36) NOT NULL, 
	role_id VARCHAR(36) NOT NULL, 
	tenant_id VARCHAR(36) NOT NULL, 
	granted_by VARCHAR(36), 
	granted_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (user_id, role_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(role_id) REFERENCES roles (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id), 
	FOREIGN KEY(granted_by) REFERENCES users (id)
);


CREATE TABLE workflow_stages (
	id VARCHAR(36) NOT NULL, 
	workflow_id VARCHAR(36) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	description TEXT, 
	order_index INTEGER NOT NULL, 
	sla_days INTEGER NOT NULL, 
	owner_role VARCHAR(100) NOT NULL, 
	escalation_role VARCHAR(100), 
	required_documents TEXT, 
	is_mandatory_approval BOOLEAN, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(workflow_id) REFERENCES research_workflows (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE departments (
	id VARCHAR(36) NOT NULL, 
	faculty_id VARCHAR(36) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	code VARCHAR(20) NOT NULL, 
	hod_user_id VARCHAR(36), 
	coordinator_user_id VARCHAR(36), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_dept_tenant_code UNIQUE (tenant_id, code), 
	FOREIGN KEY(faculty_id) REFERENCES faculties (id), 
	FOREIGN KEY(hod_user_id) REFERENCES users (id), 
	FOREIGN KEY(coordinator_user_id) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE co_supervisors (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	department_id VARCHAR(36) NOT NULL, 
	designation VARCHAR(100), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(department_id) REFERENCES departments (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE programs (
	id VARCHAR(36) NOT NULL, 
	department_id VARCHAR(36) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	degree_level VARCHAR(20) NOT NULL, 
	duration_years NUMERIC(3, 1), 
	thesis_required BOOLEAN, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(department_id) REFERENCES departments (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE supervisors (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	department_id VARCHAR(36) NOT NULL, 
	designation VARCHAR(100), 
	max_students INTEGER, 
	is_hec_approved BOOLEAN, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(department_id) REFERENCES departments (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE academic_sessions (
	id VARCHAR(36) NOT NULL, 
	program_id VARCHAR(36) NOT NULL, 
	label VARCHAR(100) NOT NULL, 
	start_date DATE, 
	end_date DATE, 
	academic_year VARCHAR(20), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(program_id) REFERENCES programs (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE compliance_rules (
	id VARCHAR(36) NOT NULL, 
	rule_code VARCHAR(20) NOT NULL, 
	description TEXT NOT NULL, 
	program_id VARCHAR(36), 
	effective_from DATE, 
	version INTEGER, 
	is_active BOOLEAN, 
	is_approved BOOLEAN, 
	approved_by VARCHAR(255), 
	source_ref VARCHAR(100), 
	parameters TEXT, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(program_id) REFERENCES programs (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE research_students (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	registration_no VARCHAR(50) NOT NULL, 
	program_id VARCHAR(36) NOT NULL, 
	session_id VARCHAR(36), 
	department_id VARCHAR(36) NOT NULL, 
	enrollment_date DATE, 
	status VARCHAR(30), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_student_tenant_reg UNIQUE (tenant_id, registration_no), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(program_id) REFERENCES programs (id), 
	FOREIGN KEY(session_id) REFERENCES academic_sessions (id), 
	FOREIGN KEY(department_id) REFERENCES departments (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE research_cases (
	id VARCHAR(36) NOT NULL, 
	case_ref VARCHAR(50) NOT NULL, 
	student_id VARCHAR(36) NOT NULL, 
	supervisor_id VARCHAR(36), 
	co_supervisor_id VARCHAR(36), 
	title TEXT NOT NULL, 
	title_urdu TEXT, 
	research_area VARCHAR(255), 
	current_stage_id VARCHAR(36), 
	current_status VARCHAR(30), 
	progress_percent INTEGER, 
	basr_ref VARCHAR(100), 
	is_demo BOOLEAN, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_case_tenant_ref UNIQUE (tenant_id, case_ref), 
	FOREIGN KEY(student_id) REFERENCES research_students (id), 
	FOREIGN KEY(supervisor_id) REFERENCES supervisors (id), 
	FOREIGN KEY(co_supervisor_id) REFERENCES co_supervisors (id), 
	FOREIGN KEY(current_stage_id) REFERENCES workflow_stages (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE citation_records (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	raw_text TEXT NOT NULL, 
	authors VARCHAR(500), 
	year INTEGER, 
	title TEXT, 
	journal VARCHAR(500), 
	doi VARCHAR(255), 
	doi_verified BOOLEAN, 
	doi_verified_at TIMESTAMP WITH TIME ZONE, 
	doi_source VARCHAR(100), 
	is_duplicate BOOLEAN, 
	missing_fields TEXT, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE examiner_nominations (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	examiner_name VARCHAR(255) NOT NULL, 
	examiner_email VARCHAR(255), 
	institution VARCHAR(255), 
	expertise TEXT, 
	nominated_by VARCHAR(36) NOT NULL, 
	status VARCHAR(30), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(nominated_by) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE notifications (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36), 
	event_type VARCHAR(100) NOT NULL, 
	channel VARCHAR(30) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	body TEXT NOT NULL, 
	status VARCHAR(30), 
	external_id VARCHAR(255), 
	sent_at TIMESTAMP WITH TIME ZONE, 
	read_at TIMESTAMP WITH TIME ZONE, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE progress_reports (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	period_label VARCHAR(100) NOT NULL, 
	submitted_by VARCHAR(36) NOT NULL, 
	content TEXT NOT NULL, 
	supervisor_feedback TEXT, 
	status VARCHAR(30), 
	submitted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(submitted_by) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE research_milestones (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	category VARCHAR(50) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	due_date DATE, 
	completed_date DATE, 
	status VARCHAR(30), 
	progress_percent INTEGER, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE research_topics (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	title TEXT NOT NULL, 
	version INTEGER, 
	submitted_by VARCHAR(36) NOT NULL, 
	status VARCHAR(30), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(submitted_by) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE stage_approvals (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	stage_id VARCHAR(36) NOT NULL, 
	approver_id VARCHAR(36) NOT NULL, 
	decision VARCHAR(30) NOT NULL, 
	remarks TEXT, 
	decided_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(stage_id) REFERENCES workflow_stages (id), 
	FOREIGN KEY(approver_id) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE supervision_meetings (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	supervisor_id VARCHAR(36) NOT NULL, 
	meeting_date TIMESTAMP WITH TIME ZONE NOT NULL, 
	mode VARCHAR(30), 
	notes TEXT, 
	next_action TEXT, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(supervisor_id) REFERENCES supervisors (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE support_tickets (
	id VARCHAR(36) NOT NULL, 
	ticket_ref VARCHAR(50) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36), 
	subject VARCHAR(255) NOT NULL, 
	description TEXT NOT NULL, 
	status VARCHAR(30), 
	priority VARCHAR(20), 
	assigned_to VARCHAR(36), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_ticket_tenant_ref UNIQUE (tenant_id, ticket_ref), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(assigned_to) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE thesis_documents (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	category VARCHAR(50) NOT NULL, 
	file_name VARCHAR(500) NOT NULL, 
	mime_type VARCHAR(100) NOT NULL, 
	file_size_bytes INTEGER NOT NULL, 
	storage_key VARCHAR(500) NOT NULL, 
	storage_bucket VARCHAR(100), 
	status VARCHAR(30), 
	uploaded_by VARCHAR(36) NOT NULL, 
	uploaded_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(uploaded_by) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE viva_schedules (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	scheduled_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	venue VARCHAR(255), 
	mode VARCHAR(30), 
	committee TEXT, 
	status VARCHAR(30), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE workflow_instances (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	workflow_id VARCHAR(36) NOT NULL, 
	current_stage_id VARCHAR(36), 
	status VARCHAR(30), 
	started_at TIMESTAMP WITH TIME ZONE, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(workflow_id) REFERENCES research_workflows (id), 
	FOREIGN KEY(current_stage_id) REFERENCES workflow_stages (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE basr_meetings (
	id VARCHAR(36) NOT NULL, 
	meeting_ref VARCHAR(100) NOT NULL, 
	meeting_date DATE NOT NULL, 
	venue VARCHAR(255), 
	chairperson VARCHAR(255), 
	status VARCHAR(30), 
	minutes_document_id VARCHAR(36), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_basr_tenant_ref UNIQUE (tenant_id, meeting_ref), 
	FOREIGN KEY(minutes_document_id) REFERENCES thesis_documents (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE compliance_checks (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	document_id VARCHAR(36), 
	rule_id VARCHAR(36) NOT NULL, 
	rule_version INTEGER NOT NULL, 
	result VARCHAR(20) NOT NULL, 
	evidence TEXT, 
	explanation TEXT, 
	recommendation TEXT, 
	checked_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	checked_by VARCHAR(36), 
	human_verified BOOLEAN, 
	human_verifier_id VARCHAR(36), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(document_id) REFERENCES thesis_documents (id), 
	FOREIGN KEY(rule_id) REFERENCES compliance_rules (id), 
	FOREIGN KEY(checked_by) REFERENCES users (id), 
	FOREIGN KEY(human_verifier_id) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE degree_processing (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	status VARCHAR(30), 
	final_thesis_document_id VARCHAR(36), 
	repository_submitted BOOLEAN, 
	degree_no VARCHAR(100), 
	issued_date DATE, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (case_id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(final_thesis_document_id) REFERENCES thesis_documents (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE document_versions (
	id VARCHAR(36) NOT NULL, 
	document_id VARCHAR(36) NOT NULL, 
	version INTEGER NOT NULL, 
	storage_key VARCHAR(500) NOT NULL, 
	file_size_bytes INTEGER NOT NULL, 
	receipt_hash VARCHAR(128), 
	uploaded_by VARCHAR(36) NOT NULL, 
	uploaded_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	change_note TEXT, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(document_id) REFERENCES thesis_documents (id), 
	FOREIGN KEY(uploaded_by) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE examiner_assignments (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	nomination_id VARCHAR(36), 
	examiner_user_id VARCHAR(36), 
	examiner_name VARCHAR(255) NOT NULL, 
	examiner_type VARCHAR(30), 
	assigned_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	dispatch_date DATE, 
	evaluation_due_date DATE, 
	status VARCHAR(30), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(nomination_id) REFERENCES examiner_nominations (id), 
	FOREIGN KEY(examiner_user_id) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE integrity_reports (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	document_id VARCHAR(36), 
	provider VARCHAR(100), 
	similarity_percent NUMERIC(5, 2), 
	report_date DATE, 
	report_document_id VARCHAR(36), 
	reviewing_officer_id VARCHAR(36), 
	review_decision VARCHAR(50), 
	notes TEXT, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(document_id) REFERENCES thesis_documents (id), 
	FOREIGN KEY(report_document_id) REFERENCES thesis_documents (id), 
	FOREIGN KEY(reviewing_officer_id) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE policy_documents (
	id VARCHAR(36) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	ref_no VARCHAR(100), 
	issued_date DATE, 
	document_id VARCHAR(36), 
	is_approved BOOLEAN, 
	approved_by VARCHAR(255), 
	version INTEGER, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(document_id) REFERENCES thesis_documents (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE synopsis_submissions (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	document_id VARCHAR(36), 
	version INTEGER, 
	status VARCHAR(30), 
	submitted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	reviewed_by VARCHAR(36), 
	review_comment TEXT, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(document_id) REFERENCES thesis_documents (id), 
	FOREIGN KEY(reviewed_by) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE thesis_submissions (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	document_id VARCHAR(36), 
	version INTEGER, 
	submission_type VARCHAR(30), 
	status VARCHAR(30), 
	receipt_hash VARCHAR(128), 
	submitted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(document_id) REFERENCES thesis_documents (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE viva_results (
	id VARCHAR(36) NOT NULL, 
	viva_id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	outcome VARCHAR(50) NOT NULL, 
	corrections_required TEXT, 
	decided_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	recorded_by VARCHAR(36) NOT NULL, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(viva_id) REFERENCES viva_schedules (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(recorded_by) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE workflow_actions (
	id VARCHAR(36) NOT NULL, 
	instance_id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	from_stage_id VARCHAR(36), 
	to_stage_id VARCHAR(36), 
	action VARCHAR(50) NOT NULL, 
	actor_id VARCHAR(36) NOT NULL, 
	comment TEXT, 
	acted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(instance_id) REFERENCES workflow_instances (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(from_stage_id) REFERENCES workflow_stages (id), 
	FOREIGN KEY(to_stage_id) REFERENCES workflow_stages (id), 
	FOREIGN KEY(actor_id) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE basr_agenda_items (
	id VARCHAR(36) NOT NULL, 
	meeting_id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	agenda_no INTEGER NOT NULL, 
	item_type VARCHAR(50) NOT NULL, 
	status VARCHAR(30), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(meeting_id) REFERENCES basr_meetings (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE correction_records (
	id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	viva_result_id VARCHAR(36), 
	description TEXT NOT NULL, 
	status VARCHAR(30), 
	due_date DATE, 
	submitted_at TIMESTAMP WITH TIME ZONE, 
	verified_by VARCHAR(36), 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(viva_result_id) REFERENCES viva_results (id), 
	FOREIGN KEY(verified_by) REFERENCES users (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE evaluation_reports (
	id VARCHAR(36) NOT NULL, 
	assignment_id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	document_id VARCHAR(36), 
	recommendation VARCHAR(50), 
	submitted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	comments TEXT, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(assignment_id) REFERENCES examiner_assignments (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(document_id) REFERENCES thesis_documents (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);


CREATE TABLE basr_decisions (
	id VARCHAR(36) NOT NULL, 
	agenda_item_id VARCHAR(36) NOT NULL, 
	case_id VARCHAR(36) NOT NULL, 
	meeting_id VARCHAR(36) NOT NULL, 
	decision_type VARCHAR(40) NOT NULL, 
	decision_date DATE NOT NULL, 
	approval_ref VARCHAR(100), 
	decision_maker VARCHAR(255) NOT NULL, 
	remarks TEXT, 
	tenant_id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(agenda_item_id) REFERENCES basr_agenda_items (id), 
	FOREIGN KEY(case_id) REFERENCES research_cases (id), 
	FOREIGN KEY(meeting_id) REFERENCES basr_meetings (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);
