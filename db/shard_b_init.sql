CREATE TABLE accounts (
    id             text PRIMARY KEY,
    num            int  NOT NULL UNIQUE,
    balance_cents  bigint NOT NULL CHECK (balance_cents >= 0),
    frozen         boolean NOT NULL DEFAULT false,
    updated_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ownership (
    range_lo  int PRIMARY KEY,
    range_hi  int NOT NULL,
    epoch     bigint NOT NULL,
    writable  boolean NOT NULL DEFAULT true
);

CREATE TABLE applied_requests (
    request_id   text PRIMARY KEY,
    op           text NOT NULL,
    accounts     text[] NOT NULL DEFAULT '{}',
    http_status  int,
    response     jsonb,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE twopc_log (
    txn_id       text PRIMARY KEY,
    kind         text NOT NULL CHECK (kind IN ('PREPARED','ABORTED')),
    account_id   text,
    delta_cents  bigint,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ledger (
    seq          bigserial PRIMARY KEY,
    account_id   text NOT NULL,
    delta_cents  bigint NOT NULL,
    kind         text NOT NULL,
    request_id   text,
    txn_id       text,
    replica_id   text,
    at           timestamptz NOT NULL DEFAULT now()
);

INSERT INTO accounts (id, num, balance_cents)
SELECT 'A' || lpad(n::text, 4, '0'), n, 100000
FROM generate_series(1001, 2000) AS n;

INSERT INTO ownership VALUES (1001, 2000, 1, true);
GRANT ALL ON SCHEMA public TO bank;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO bank;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO bank;
