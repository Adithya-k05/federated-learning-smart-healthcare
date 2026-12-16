-- ============================================================================
-- PostgreSQL Schema & Initial Seed Data
-- Cloud-Based Federated Learning for Smart Healthcare
-- ============================================================================

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'ROLE_ADMIN',
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS hospitals (
    id SERIAL PRIMARY KEY,
    hospital_code VARCHAR(32) NOT NULL UNIQUE,
    hospital_name VARCHAR(150) NOT NULL,
    location VARCHAR(150) NOT NULL,
    contact_email VARCHAR(120) NOT NULL,
    client_host VARCHAR(64) NOT NULL DEFAULT '127.0.0.1',
    client_port INTEGER NOT NULL UNIQUE,
    dataset_path VARCHAR(255) NOT NULL,
    local_sample_count INTEGER NOT NULL DEFAULT 0,
    approval_status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    selected_for_round BOOLEAN NOT NULL DEFAULT FALSE,
    registered_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    approved_at TIMESTAMP WITH TIME ZONE
);

CREATE TABLE IF NOT EXISTS training_rounds (
    id SERIAL PRIMARY KEY,
    round_number INTEGER NOT NULL UNIQUE,
    status VARCHAR(32) NOT NULL,
    aggregation_algorithm VARCHAR(32) NOT NULL DEFAULT 'FedAvg',
    num_sub_rounds INTEGER NOT NULL DEFAULT 3,
    local_epochs INTEGER NOT NULL DEFAULT 2,
    participating_count INTEGER NOT NULL DEFAULT 0,
    total_samples INTEGER NOT NULL DEFAULT 0,
    accuracy DOUBLE PRECISION,
    precision_score DOUBLE PRECISION,
    recall_score DOUBLE PRECISION,
    f1_score DOUBLE PRECISION,
    loss DOUBLE PRECISION,
    true_negatives INTEGER,
    false_positives INTEGER,
    false_negatives INTEGER,
    true_positives INTEGER,
    duration_seconds DOUBLE PRECISION,
    model_weights_json TEXT,
    started_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP WITH TIME ZONE
);

CREATE TABLE IF NOT EXISTS round_participations (
    id SERIAL PRIMARY KEY,
    round_id INTEGER NOT NULL REFERENCES training_rounds(id) ON DELETE CASCADE,
    round_number INTEGER NOT NULL,
    hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
    hospital_code VARCHAR(32) NOT NULL,
    hospital_name VARCHAR(150) NOT NULL,
    local_samples INTEGER NOT NULL,
    local_accuracy DOUBLE PRECISION,
    local_precision DOUBLE PRECISION,
    local_recall DOUBLE PRECISION,
    local_f1 DOUBLE PRECISION,
    local_loss DOUBLE PRECISION,
    participated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS prediction_records (
    id SERIAL PRIMARY KEY,
    patient_identifier VARCHAR(64),
    pregnancies DOUBLE PRECISION NOT NULL,
    glucose DOUBLE PRECISION NOT NULL,
    blood_pressure DOUBLE PRECISION NOT NULL,
    skin_thickness DOUBLE PRECISION NOT NULL,
    insulin DOUBLE PRECISION NOT NULL,
    bmi DOUBLE PRECISION NOT NULL,
    diabetes_pedigree_function DOUBLE PRECISION NOT NULL,
    age DOUBLE PRECISION NOT NULL,
    predicted_outcome INTEGER NOT NULL,
    prediction_label VARCHAR(64) NOT NULL,
    probability DOUBLE PRECISION NOT NULL,
    risk_level VARCHAR(64) NOT NULL,
    model_round_number INTEGER NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
