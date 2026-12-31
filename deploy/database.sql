-- EXAMPLE. One empty database for the site. postgresql.sql runs it for the first one; for a
-- restore, run it again with a new name, as an administrator of PostgreSQL:
--
--   sudo -u postgres psql -v ON_ERROR_STOP=1 -v db=uavhub_2 -f deploy/database.sql

CREATE DATABASE :"db" OWNER uavhub_owner TEMPLATE template0 ENCODING 'UTF8';
REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"db" TO uavhub;

\connect :"db"
-- PostgreSQL 14 lets everybody create tables here; newer versions do not.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO uavhub_owner;
