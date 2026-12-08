CREATE TABLE dwell_witnesses (
    card_id bigint NOT NULL,
    mark text NOT NULL,
    actual_ms integer NOT NULL CHECK(actual_ms BETWEEN 1000 AND 90000),
    witness bigint NOT NULL REFERENCES users(id),
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(card_id,mark),
    FOREIGN KEY(card_id,mark) REFERENCES guide_stops(card_id,mark)
);
