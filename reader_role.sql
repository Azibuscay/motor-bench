-- Login for the public page: may read the two bench tables and nothing else.
-- Set the password separately; it never belongs in this file.
CREATE ROLE reporter LOGIN CONNECTION LIMIT 10;
ALTER ROLE reporter SET default_transaction_read_only = on;
ALTER ROLE reporter SET statement_timeout = '10s';
GRANT SELECT ON run, sample TO reporter;
