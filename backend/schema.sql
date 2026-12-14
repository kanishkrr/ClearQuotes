-- Rebuild the database. This deletes existing quotes.
-- Run with: psql -d clearwater -f schema.sql

DROP TABLE IF EXISTS quote_line_items;
DROP TABLE IF EXISTS quotes;

CREATE TABLE quotes (
  id SERIAL PRIMARY KEY,
  client_name TEXT NOT NULL,
  event_date DATE NOT NULL,
  headcount INT NOT NULL,
  equipment_cost INT NOT NULL,
  labor_cost INT NOT NULL,
  total_cost INT NOT NULL,
  -- Workflow position. The CHECK stops a typo like "aproved" from being stored.
  status TEXT NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'sent', 'accepted', 'declined')),
  created_at TIMESTAMP DEFAULT NOW()
);

-- A copy of each priced row. If a price in pricing.py changes later, old quotes still show what was charged.
CREATE TABLE quote_line_items (
  id SERIAL PRIMARY KEY,
  quote_id INT NOT NULL REFERENCES quotes(id) ON DELETE CASCADE,
  item TEXT NOT NULL,
  qty NUMERIC NOT NULL,
  cost INT NOT NULL
);
