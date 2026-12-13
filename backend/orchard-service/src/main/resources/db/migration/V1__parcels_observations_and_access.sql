-- PostGIS is provisioned by the database administrator, not by the application role.
CREATE TABLE orchard_sources (
    id UUID PRIMARY KEY,
    kind VARCHAR(20) NOT NULL CHECK (kind IN ('PARCELS','OBSERVATIONS')),
    dataset_key VARCHAR(100) NOT NULL,
    file_name VARCHAR(200) NOT NULL,
    sha256 CHAR(64) NOT NULL,
    expected_rows INTEGER NOT NULL CHECK (expected_rows > 0),
    status VARCHAR(20) NOT NULL DEFAULT 'IN_PROGRESS' CHECK (status IN ('IN_PROGRESS','COMPLETE')),
    imported_by UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP WITH TIME ZONE,
    UNIQUE(kind,dataset_key)
);
CREATE TABLE orchard_farms (
    id UUID PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE orchard_parcels (
    id UUID PRIMARY KEY,
    source_id VARCHAR(160) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    region VARCHAR(100) NOT NULL,
    crop VARCHAR(80) NOT NULL,
    farm_id UUID REFERENCES orchard_farms(id),
    area_ha DOUBLE PRECISION CHECK (area_ha > 0),
    geometry geometry(MultiPolygon,4326) NOT NULL,
    metadata JSONB NOT NULL,
    source UUID NOT NULL REFERENCES orchard_sources(id),
    content_hash CHAR(64) NOT NULL,
    CHECK (ST_IsValid(geometry) AND NOT ST_IsEmpty(geometry) AND ST_Area(geometry) > 0)
);
CREATE INDEX idx_orchard_geometry ON orchard_parcels USING GIST(geometry);
CREATE TABLE orchard_observations (
    parcel_id UUID NOT NULL REFERENCES orchard_parcels(id),
    observation_month DATE NOT NULL CHECK (EXTRACT(DAY FROM observation_month)=1),
    accepted BOOLEAN NOT NULL,
    status VARCHAR(100) NOT NULL,
    ndvi DOUBLE PRECISION CHECK (ndvi BETWEEN -1 AND 1),
    savi DOUBLE PRECISION,
    red DOUBLE PRECISION,
    nir DOUBLE PRECISION,
    valid_fraction DOUBLE PRECISION CHECK (valid_fraction BETWEEN 0 AND 1),
    acquisition_date TIMESTAMP WITH TIME ZONE,
    provider VARCHAR(100),
    metadata JSONB NOT NULL,
    source UUID NOT NULL REFERENCES orchard_sources(id),
    content_hash CHAR(64) NOT NULL,
    PRIMARY KEY(parcel_id,observation_month),
    CHECK ((accepted AND ndvi IS NOT NULL AND savi IS NOT NULL AND red IS NOT NULL AND nir IS NOT NULL AND acquisition_date IS NOT NULL)
        OR (NOT accepted AND ndvi IS NULL AND savi IS NULL AND red IS NULL AND nir IS NULL))
);
CREATE INDEX idx_orchard_observation_source ON orchard_observations(source);
CREATE TABLE orchard_parcel_access (
    parcel_id UUID NOT NULL REFERENCES orchard_parcels(id) ON DELETE CASCADE,
    user_id UUID NOT NULL,
    granted_by UUID NOT NULL,
    granted_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(parcel_id,user_id)
);
CREATE INDEX idx_orchard_access_user ON orchard_parcel_access(user_id,parcel_id);
CREATE TABLE orchard_access_audit (
    id UUID PRIMARY KEY,
    parcel_id UUID NOT NULL REFERENCES orchard_parcels(id),
    user_id UUID NOT NULL,
    actor_id UUID NOT NULL,
    action VARCHAR(10) NOT NULL CHECK (action IN ('GRANTED','REVOKED')),
    occurred_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
