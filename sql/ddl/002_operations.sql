CREATE TABLE IF NOT EXISTS raw.data_source_registry (
    source_id text PRIMARY KEY,
    provider text NOT NULL,
    dataset_name text NOT NULL,
    dataset_url text NOT NULL,
    frequency text,
    geographic_scope text,
    units text,
    licence_name text,
    licence_url text,
    required_attribution text,
    last_checked_at timestamptz,
    refresh_expectation text,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS raw.etl_execution_log (
    run_id text PRIMARY KEY,
    command_name text NOT NULL,
    status text NOT NULL CHECK (status IN ('running', 'succeeded', 'partial', 'failed')),
    started_at timestamptz NOT NULL,
    completed_at timestamptz,
    rows_read bigint NOT NULL DEFAULT 0 CHECK (rows_read >= 0),
    rows_loaded bigint NOT NULL DEFAULT 0 CHECK (rows_loaded >= 0),
    rows_rejected bigint NOT NULL DEFAULT 0 CHECK (rows_rejected >= 0),
    error_message text,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    CHECK (completed_at IS NULL OR completed_at >= started_at)
);

CREATE TABLE IF NOT EXISTS raw.etl_file_manifest (
    manifest_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id text NOT NULL REFERENCES raw.etl_execution_log(run_id),
    source_id text NOT NULL REFERENCES raw.data_source_registry(source_id),
    source_url text NOT NULL,
    resolved_url text,
    file_path text NOT NULL,
    file_name text NOT NULL,
    sha256 char(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    byte_count bigint NOT NULL CHECK (byte_count >= 0),
    retrieved_at timestamptz NOT NULL,
    source_updated_at timestamptz,
    content_type text,
    attribution text,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (run_id, source_id, sha256)
);

CREATE TABLE IF NOT EXISTS raw.etl_rejected_records (
    rejected_record_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id text NOT NULL REFERENCES raw.etl_execution_log(run_id),
    source_id text NOT NULL REFERENCES raw.data_source_registry(source_id),
    rejected_file_row_number bigint,
    reason_code text NOT NULL,
    source_record jsonb NOT NULL,
    rejected_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS raw.data_quality_results (
    quality_result_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id text NOT NULL REFERENCES raw.etl_execution_log(run_id),
    source_id text NOT NULL REFERENCES raw.data_source_registry(source_id),
    rule_code text NOT NULL,
    status text NOT NULL CHECK (status IN ('passed', 'warning', 'failed')),
    checked_at timestamptz NOT NULL DEFAULT now(),
    rows_checked bigint,
    rows_affected bigint,
    details jsonb NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (run_id, source_id, rule_code)
);

CREATE TABLE IF NOT EXISTS staging.source_rows (
    run_id text NOT NULL REFERENCES raw.etl_execution_log(run_id),
    source_id text NOT NULL REFERENCES raw.data_source_registry(source_id),
    source_row_number bigint NOT NULL,
    source_record jsonb NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, source_id, source_row_number)
);
