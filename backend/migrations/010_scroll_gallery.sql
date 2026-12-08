CREATE TABLE display_scrolls (
    code text PRIMARY KEY,
    scene text NOT NULL,
    length_mm integer NOT NULL CHECK(length_mm BETWEEN 300 AND 5000)
);
CREATE TABLE stopping_marks (
    scroll_code text NOT NULL REFERENCES display_scrolls(code),
    mark text NOT NULL,
    position_mm integer NOT NULL CHECK(position_mm >= 0),
    caption_count integer NOT NULL CHECK(caption_count BETWEEN 0 AND 8),
    mandatory boolean NOT NULL,
    PRIMARY KEY(scroll_code,mark),
    UNIQUE(scroll_code,position_mm)
);
