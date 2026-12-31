-- EXAMPLE. The database and its two users, on a PostgreSQL (14 or newer) that may hold other
-- databases: nothing here changes the server or another database. Run it once, as an
-- administrator of PostgreSQL:
--
--   sudo -u postgres psql -v ON_ERROR_STOP=1 -f deploy/postgresql.sql
--
-- Then give each user a password, typed at the prompt so that it is in no file and no log:
--
--   sudo -u postgres psql -c '\password uavhub_owner' -c '\password uavhub'
--
-- What must stay, whatever you change: two users; uavhub, who runs the site, owns nothing, has
-- no extra rights and is a member of no other role. `manage.py db_privileges` does the rest
-- and the site does not start without it.

CREATE ROLE uavhub_owner LOGIN;  -- owns the tables: migrate, db_privileges, restore
CREATE ROLE uavhub LOGIN;        -- runs the site, and reads for the backup

-- PostgreSQL's own log must not keep rows or typed text when a statement fails. For these two
-- users only; the site's log names the error.
ALTER ROLE uavhub_owner SET log_error_verbosity = 'terse';
ALTER ROLE uavhub_owner SET log_min_error_statement = 'panic';
ALTER ROLE uavhub_owner SET log_statement = 'none';
ALTER ROLE uavhub_owner SET log_min_duration_statement = -1;
ALTER ROLE uavhub SET log_error_verbosity = 'terse';
ALTER ROLE uavhub SET log_min_error_statement = 'panic';
ALTER ROLE uavhub SET log_statement = 'none';
ALTER ROLE uavhub SET log_min_duration_statement = -1;

CREATE DATABASE uavhub OWNER uavhub_owner TEMPLATE template0 ENCODING 'UTF8';
REVOKE ALL ON DATABASE uavhub FROM PUBLIC;
GRANT CONNECT ON DATABASE uavhub TO uavhub;

\connect uavhub
-- PostgreSQL 14 lets everybody create tables here; newer versions do not.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO uavhub_owner;
