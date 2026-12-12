-- AGRI INTELLIGENCE schema for Supabase Postgres.
-- Optional: the backend creates these tables automatically on first start when DATABASE_URL is set.
-- Run in Supabase SQL editor only if you prefer to create them manually.

CREATE TABLE app_settings (
	key VARCHAR(60) NOT NULL, 
	value JSON NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (key)
);

CREATE TABLE datasets (
	id SERIAL NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	source_type VARCHAR(20) NOT NULL, 
	source_note TEXT NOT NULL, 
	original_filename VARCHAR(300), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	date_min DATE, 
	date_max DATE, 
	row_count INTEGER NOT NULL, 
	rejected_count INTEGER NOT NULL, 
	commodities JSON NOT NULL, 
	markets JSON NOT NULL, 
	report JSON NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE observations (
	id SERIAL NOT NULL, 
	dataset_id INTEGER NOT NULL, 
	commodity VARCHAR(40) NOT NULL, 
	market VARCHAR(40) NOT NULL, 
	date DATE NOT NULL, 
	modal_price FLOAT NOT NULL, 
	min_price FLOAT, 
	max_price FLOAT, 
	arrival_qtl FLOAT, 
	price_imputed BOOLEAN NOT NULL, 
	arrival_imputed BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_obs_key UNIQUE (dataset_id, commodity, market, date), 
	FOREIGN KEY(dataset_id) REFERENCES datasets (id) ON DELETE CASCADE
);

CREATE INDEX ix_obs_series ON observations (dataset_id, commodity, market, date);

-- The API connects with the database password server-side; keep Row Level Security ON so the
-- public anon key (never used by this app) cannot read these tables.
ALTER TABLE app_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE datasets ENABLE ROW LEVEL SECURITY;
ALTER TABLE observations ENABLE ROW LEVEL SECURITY;
