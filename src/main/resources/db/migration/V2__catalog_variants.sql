ALTER TABLE vulnerabilities ADD COLUMN variants JSON NOT NULL;
ALTER TABLE vulnerability_snapshots ADD COLUMN metadata JSON;
