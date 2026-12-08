ALTER TABLE local_accounts ADD COLUMN full_name text NOT NULL DEFAULT ''
    CHECK (char_length(full_name) <= 100);
