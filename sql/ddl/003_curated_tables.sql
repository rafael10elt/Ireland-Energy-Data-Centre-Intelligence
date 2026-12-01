CREATE TABLE IF NOT EXISTS curated.cso_mec02_observation (
    period_code text NOT NULL,
    consumption_group_code text NOT NULL,
    consumption_group text NOT NULL,
    value_gwh numeric(18, 3) NOT NULL CHECK (value_gwh >= 0),
    source_updated_at timestamptz,
    source_sha256 char(64) NOT NULL CHECK (source_sha256 ~ '^[0-9a-f]{64}$'),
    loaded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (period_code, consumption_group_code),
    CHECK (period_code ~ '^[0-9]{4}Q[1-4]$')
);

CREATE TABLE IF NOT EXISTS curated.seai_sei01_observation (
    energy_flow_code text NOT NULL,
    energy_flow text NOT NULL,
    year smallint NOT NULL CHECK (year BETWEEN 1900 AND 2200),
    fuel_type_code text NOT NULL,
    fuel_type text NOT NULL,
    value_ktoe numeric(20, 6) NOT NULL,
    source_updated_at timestamptz,
    source_sha256 char(64) NOT NULL CHECK (source_sha256 ~ '^[0-9a-f]{64}$'),
    loaded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (energy_flow_code, year, fuel_type_code)
);

CREATE TABLE IF NOT EXISTS curated.eirgrid_system_observation (
    datetime_excel_serial numeric(18, 12) NOT NULL,
    gmt_offset smallint NOT NULL,
    -- Keep source metrics in JSON until units, types and timezone semantics are verified.
    metrics jsonb NOT NULL,
    source_sha256 char(64) NOT NULL CHECK (source_sha256 ~ '^[0-9a-f]{64}$'),
    loaded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (datetime_excel_serial, gmt_offset)
);

CREATE TABLE IF NOT EXISTS curated.weather_daily_observation (
    source_id text NOT NULL,
    observation_date date NOT NULL,
    station_name text NOT NULL,
    station_height text,
    latitude numeric(8, 5),
    longitude numeric(8, 5),
    observations jsonb NOT NULL,
    quality_indicators jsonb NOT NULL DEFAULT '{}'::jsonb,
    source_sha256 char(64) NOT NULL CHECK (source_sha256 ~ '^[0-9a-f]{64}$'),
    loaded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source_id, observation_date),
    CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90),
    CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180)
);

CREATE INDEX IF NOT EXISTS ix_cso_mec02_period
    ON curated.cso_mec02_observation (period_code);
CREATE INDEX IF NOT EXISTS ix_seai_sei01_year
    ON curated.seai_sei01_observation (year);
CREATE INDEX IF NOT EXISTS ix_weather_daily_station_date
    ON curated.weather_daily_observation (station_name, observation_date);
