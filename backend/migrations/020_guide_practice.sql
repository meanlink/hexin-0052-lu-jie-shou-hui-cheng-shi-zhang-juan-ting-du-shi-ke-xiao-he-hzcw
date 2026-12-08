CREATE TABLE guide_practice (
    sample_code text PRIMARY KEY,
    scroll_code text NOT NULL REFERENCES display_scrolls(code),
    rehearsal_code text NOT NULL,
    position_mm integer NOT NULL CHECK(position_mm>=0),
    caption_count integer NOT NULL CHECK(caption_count BETWEEN 0 AND 8),
    dwell_ms integer NOT NULL CHECK(dwell_ms BETWEEN 1000 AND 90000),
    UNIQUE(scroll_code,rehearsal_code,position_mm)
);
CREATE TABLE guide_cards (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    scroll_code text NOT NULL REFERENCES display_scrolls(code),
    max_run_ms integer NOT NULL CHECK(max_run_ms BETWEEN 10000 AND 300000),
    author bigint NOT NULL REFERENCES users(id),
    state text NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','blocked','ready','witnessed')),
    total_ms integer,
    blocker text,
    job_id bigint REFERENCES jobs(id),
    signed_by bigint REFERENCES users(id),
    UNIQUE(id,scroll_code),
    CHECK (signed_by IS NULL OR signed_by<>author)
);
