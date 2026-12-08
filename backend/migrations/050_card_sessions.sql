-- 场次留痕与版本纪律：
-- 同一逻辑场次（如 10:00 白桦卷）只对应一张 guide_cards 记录、一个有效时刻版本；
-- sources 记录算卡实际采用的场次/彩排组及其角色与权重；
-- check_session_id/check_mae_ms 记录由独立场次（未参与拟合）作证的核对误差。
ALTER TABLE guide_cards ADD COLUMN IF NOT EXISTS session_label text;
ALTER TABLE guide_cards ADD COLUMN IF NOT EXISTS scheduled_at timestamptz;
ALTER TABLE guide_cards ADD COLUMN IF NOT EXISTS idempotency_key text;
ALTER TABLE guide_cards ADD COLUMN IF NOT EXISTS sources jsonb NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE guide_cards ADD COLUMN IF NOT EXISTS check_session_id bigint REFERENCES guide_cards(id);
ALTER TABLE guide_cards ADD COLUMN IF NOT EXISTS check_mae_ms double precision;
ALTER TABLE guide_cards ADD COLUMN IF NOT EXISTS calc_version integer NOT NULL DEFAULT 1;

CREATE UNIQUE INDEX IF NOT EXISTS guide_cards_idempotency_key_uidx
    ON guide_cards(idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS guide_cards_scroll_state_idx
    ON guide_cards(scroll_code, state);
