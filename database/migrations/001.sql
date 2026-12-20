CREATE TABLE schema_version(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL, migration_checksum TEXT NOT NULL);
CREATE TABLE credentials(credential_id TEXT PRIMARY KEY,provider TEXT NOT NULL,provider_ref TEXT UNIQUE NOT NULL,display_name TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE devices(
 device_id TEXT PRIMARY KEY, alias TEXT COLLATE NOCASE NOT NULL UNIQUE,
 host TEXT NOT NULL,port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535),
 protocol TEXT NOT NULL CHECK(protocol='redfish'),
 credential_id TEXT REFERENCES credentials(credential_id) ON DELETE RESTRICT,
 service_uuid TEXT, vendor TEXT, model TEXT, tags_json TEXT DEFAULT '[]',
 last_seen_at TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 UNIQUE(host,port,protocol)
);
CREATE INDEX devices_uuid ON devices(service_uuid);
CREATE TABLE audit_logs(audit_id TEXT PRIMARY KEY, actor TEXT, command_id TEXT, timestamp TEXT, outcome TEXT, exit_code INTEGER, correlation_id TEXT);
