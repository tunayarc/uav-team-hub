-- EXAMPLE. The database and its two users, on a PostgreSQL (14 or newer) that may hold other
-- databases: nothing here changes the server or another database. Run it once, as an
-- administrator of PostgreSQL:
--
--   sudo -u postgres psql -v ON_ERROR_STOP=1 -f deploy/postgresql.sql
--
-- deploy/make-env.sh then gives both a password and writes it into the settings files.
--
-- We recommend the password, with DATABASE_URL=postgres://uavhub:...@127.0.0.1:5432/uavhub:
-- it needs no change to PostgreSQL's own files. Two Linux users sign in as uavhub: the site's
-- (uavhub) and the backup's (uavhub-backup), each with the password in a file of its own.
--
-- The other way is a sign-in by Linux user ("peer"). uavhub-backup is no database user, so
-- peer refuses it until a map says that both may be uavhub. In pg_ident.conf:
--
--   uavhub  uavhub         uavhub
--   uavhub  uavhub-backup  uavhub
--
-- and in pg_hba.conf, above the general "local all all peer" line, then reload PostgreSQL:
--
--   local   all   uavhub   peer map=uavhub
--
-- In site.env and backup.env then: DATABASE_URL=postgres://uavhub@/uavhub (no password, no
-- host). owner.env keeps its password, or gets the same with a map for uavhub-owner.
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

\set db uavhub
\ir database.sql
