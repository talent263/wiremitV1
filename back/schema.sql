-- Wiremit Transfers Service - Database Schema & Sample Data (PostgreSQL)

BEGIN;

DROP TABLE IF EXISTS transfers CASCADE;
DROP TABLE IF EXISTS recipients CASCADE;
DROP TABLE IF EXISTS customers CASCADE;

CREATE TABLE customers (
    id BIGSERIAL PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    phone VARCHAR(40),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE recipients (
    id BIGSERIAL PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    full_name VARCHAR(150) NOT NULL,
    phone VARCHAR(40),
    country VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE transfers (
    id BIGSERIAL PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
    recipient_id BIGINT NOT NULL REFERENCES recipients(id) ON DELETE RESTRICT,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    fee NUMERIC(12, 2) NOT NULL CHECK (fee >= 0),
    total NUMERIC(12, 2) NOT NULL CHECK (total >= 0),
    status VARCHAR(20) NOT NULL CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_transfers_total_matches_amount_fee CHECK (total = amount + fee)
);

CREATE INDEX idx_recipients_customer_id ON recipients(customer_id);
CREATE INDEX idx_transfers_customer_id ON transfers(customer_id);
CREATE INDEX idx_transfers_recipient_id ON transfers(recipient_id);
CREATE INDEX idx_transfers_status_created_at ON transfers(status, created_at);
CREATE INDEX idx_transfers_created_at ON transfers(created_at DESC);

-- Sample Data: 4 customers, 5 recipients, 12 transfers
INSERT INTO customers (full_name, email, phone, created_at) VALUES
    ('Tinashe Moyo', 'tinashe.moyo@example.com', '+263771000101', NOW() - INTERVAL '45 days'),
    ('Rumbidzai Chikwanda', 'rumbidzai.c@example.com', '+263771000102', NOW() - INTERVAL '30 days'),
    ('Farai Sibanda', 'farai.sibanda@example.com', '+263771000103', NOW() - INTERVAL '20 days'),
    ('Nyasha Dube', 'nyasha.dube@example.com', '+263771000104', NOW() - INTERVAL '10 days');
-- Note: Nyasha Dube (id = 4) intentionally has 0 transfers for query (c).

INSERT INTO recipients (customer_id, full_name, phone, country, created_at) VALUES
    (1, 'Tariro Moyo', '+27821000201', 'South Africa', NOW() - INTERVAL '40 days'),
    (1, 'Tatenda Moyo', '+447700900202', 'United Kingdom', NOW() - INTERVAL '25 days'),
    (2, 'Chipo Chikwanda', '+27821000203', 'South Africa', NOW() - INTERVAL '28 days'),
    (2, 'Kudakwashe Chikwanda', '+260971000204', 'Zambia', NOW() - INTERVAL '15 days'),
    (3, 'Vimbai Sibanda', '+263772000205', 'Zimbabwe', NOW() - INTERVAL '18 days');

-- Mix of statuses (PENDING, PAID, FAILED, CANCELLED) and dates
INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
    -- Pending transfers older than 1 hour (for query a)
    (1, 1, 100.00, 3.00, 103.00, 'PENDING', NOW() - INTERVAL '3 hours'),
    (2, 3, 200.00, 6.00, 206.00, 'PENDING', NOW() - INTERVAL '90 minutes'),
    -- Recent pending transfer (< 1 hour old, should NOT appear in query a)
    (1, 2, 50.00, 2.00, 52.00, 'PENDING', NOW() - INTERVAL '20 minutes'),

    -- Current month paid/cancelled/failed transfers
    (1, 1, 250.00, 7.50, 257.50, 'PAID', DATE_TRUNC('month', NOW()) + INTERVAL '2 days'),
    (1, 2, 400.00, 12.00, 412.00, 'PAID', DATE_TRUNC('month', NOW()) + INTERVAL '4 days'),
    (2, 3, 150.00, 4.50, 154.50, 'PAID', DATE_TRUNC('month', NOW()) + INTERVAL '1 day'),
    (2, 4, 50.00, 2.00, 52.00, 'CANCELLED', DATE_TRUNC('month', NOW()) + INTERVAL '3 days'),
    (3, 5, 120.00, 3.60, 123.60, 'PAID', DATE_TRUNC('month', NOW()) + INTERVAL '5 days'),
    (3, 5, 80.00, 2.40, 82.40, 'FAILED', DATE_TRUNC('month', NOW()) + INTERVAL '5 days'),

    -- Previous month transfers (for date filtering comparison in query b)
    (1, 1, 500.00, 15.00, 515.00, 'PAID', DATE_TRUNC('month', NOW()) - INTERVAL '10 days'),
    (2, 3, 300.00, 9.00, 309.00, 'PAID', DATE_TRUNC('month', NOW()) - INTERVAL '12 days'),
    (3, 5, 75.00, 2.25, 77.25, 'CANCELLED', DATE_TRUNC('month', NOW()) - INTERVAL '8 days');

COMMIT;
