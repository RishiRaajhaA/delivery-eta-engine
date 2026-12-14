-- Adaptability example: track source fingerprints without changing the shared order contract.
CREATE TABLE ingestion_audit (
 source_sha256 text PRIMARY KEY CHECK(length(source_sha256)=64),
 manifest_sha256 text NOT NULL CHECK(length(manifest_sha256)=64),
 row_count bigint NOT NULL CHECK(row_count >= 0),
 loaded_at timestamptz NOT NULL DEFAULT now()
);
