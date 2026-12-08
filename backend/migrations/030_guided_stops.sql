CREATE TABLE guide_stops (
    card_id bigint NOT NULL,
    scroll_code text NOT NULL,
    mark text NOT NULL,
    ordinal smallint NOT NULL CHECK(ordinal BETWEEN 1 AND 32),
    dwell_ms integer NOT NULL CHECK(dwell_ms BETWEEN 1000 AND 90000),
    arrival_ms integer NOT NULL CHECK(arrival_ms >=0),
    PRIMARY KEY(card_id,mark),
    UNIQUE(card_id,ordinal),
    FOREIGN KEY(card_id,scroll_code) REFERENCES guide_cards(id,scroll_code),
    FOREIGN KEY(scroll_code,mark) REFERENCES stopping_marks(scroll_code,mark)
);
