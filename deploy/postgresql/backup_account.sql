BEGIN;

CREATE ROLE hotspotforge_backup
    NOLOGIN INHERIT NOSUPERUSER
    NOCREATEDB NOCREATEROLE
    NOREPLICATION BYPASSRLS;

GRANT CONNECT ON DATABASE hotspotforge
    TO hotspotforge_backup;

GRANT pg_read_all_data
    TO hotspotforge_backup;

COMMIT;
