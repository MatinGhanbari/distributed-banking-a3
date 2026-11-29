-- Metadata database: Shard Map, replica registry and the Coordinator's durable log.

CREATE TABLE shard_ranges (
    range_lo  int  PRIMARY KEY,
    range_hi  int  NOT NULL,
    shard_id  text NOT NULL,
    epoch     bigint NOT NULL,
    CHECK (range_lo <= range_hi)
);

CREATE TABLE map_epoch (
    id     int PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    epoch  bigint NOT NULL
);

-- Replica registry. Bank Pods self-register (replica_id = Pod name, url = Pod IP).
CREATE TABLE replicas (
    replica_id  text PRIMARY KEY,
    shard_id    text NOT NULL,
    url         text NOT NULL,
    enabled     boolean NOT NULL DEFAULT true
);

CREATE TABLE txns (
    txn_id        uuid PRIMARY KEY,
    request_id    text NOT NULL UNIQUE,
    from_acct     text NOT NULL,
    to_acct       text NOT NULL,
    amount_cents  bigint NOT NULL CHECK (amount_cents > 0),
    state         text NOT NULL CHECK (state IN ('INITIATED','PREPARING','PREPARED',
                                   'COMMIT_DECIDED','ABORT_DECIDED','COMPLETED')),
    outcome       text CHECK (outcome IN ('COMMITTED','ABORTED')),
    participants  jsonb NOT NULL,
    votes         jsonb NOT NULL DEFAULT '{}',
    acks          jsonb NOT NULL DEFAULT '{}',
    history       jsonb NOT NULL DEFAULT '[]',
    reason        text,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX txns_unresolved ON txns (created_at) WHERE state <> 'COMPLETED';

INSERT INTO map_epoch VALUES (1, 1);
INSERT INTO shard_ranges VALUES (1, 1000, 'A', 1), (1001, 2000, 'B', 1);
GRANT ALL ON SCHEMA public TO bank;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO bank;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO bank;
