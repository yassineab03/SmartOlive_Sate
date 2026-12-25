CREATE TABLE analysis_forecasts (
    id UUID PRIMARY KEY,
    parcel_id UUID NOT NULL,
    requested_by UUID NOT NULL,
    request_id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    target_month DATE NOT NULL CHECK (EXTRACT(DAY FROM target_month)=1),
    predicted_ndvi DOUBLE PRECISION NOT NULL,
    model_version VARCHAR(200) NOT NULL,
    preprocessing_version VARCHAR(200) NOT NULL,
    horizon_months INTEGER NOT NULL CHECK (horizon_months=1),
    input_observations JSONB NOT NULL CHECK (jsonb_array_length(input_observations)=6),
    input_provenance JSONB NOT NULL CHECK (jsonb_array_length(input_provenance)=6),
    warnings JSONB NOT NULL,
    UNIQUE(requested_by,request_id)
);
CREATE INDEX idx_analysis_parcel_created ON analysis_forecasts(parcel_id,created_at DESC,id DESC);
