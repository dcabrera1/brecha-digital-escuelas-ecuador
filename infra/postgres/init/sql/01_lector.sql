-- Rol de solo lectura (ADR-001: Postgres es una copia de oro; un único escritor = el publicador).
CREATE ROLE lector LOGIN PASSWORD :'lector_pw';
ALTER ROLE lector SET default_transaction_read_only = on;
GRANT CONNECT ON DATABASE :"dbname" TO lector;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;       -- nadie crea objetos en public
CREATE SCHEMA IF NOT EXISTS oro;
GRANT USAGE ON SCHEMA oro TO lector;
GRANT SELECT ON ALL TABLES IN SCHEMA oro TO lector;
ALTER DEFAULT PRIVILEGES IN SCHEMA oro GRANT SELECT ON TABLES TO lector;   -- solo SELECT: ni INSERT, UPDATE, DELETE ni DDL
