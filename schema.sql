DROP TABLE IF EXISTS quotes; 

CREATE TABLE quotes (
  id SERIAL PRIMARY KEY, 
  client_name TEXT NOT NULL, 
  headcount INT NOT NULL, 
  equipment_cost INT NOT NULL, 
  labor_cost INT NOT NULL, 
  total_cost INT NOT NULL, 
  status TEXT DEFAULT 'draft', 
  created_at TIMESTAMP DEFAULT NOW()
);