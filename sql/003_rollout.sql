-- 灰度发布配置（单行表）
CREATE TABLE IF NOT EXISTS rollout_config (
  id          INT PRIMARY KEY DEFAULT 1,
  percent     INT NOT NULL DEFAULT 0 CHECK (percent BETWEEN 0 AND 100),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO rollout_config (id, percent) VALUES (1, 0)
ON CONFLICT (id) DO NOTHING;
