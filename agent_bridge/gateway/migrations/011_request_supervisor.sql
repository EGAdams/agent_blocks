-- A request supervisor's claim on an idle request: who holds it and until when. Empty means nobody does.
ALTER TABLE requests ADD COLUMN supervised_by TEXT;
ALTER TABLE requests ADD COLUMN supervised_label TEXT;
ALTER TABLE requests ADD COLUMN supervised_until INTEGER;
