BEGIN;

CREATE ROLE hotspotforge_radius
    NOLOGIN INHERIT NOSUPERUSER
    NOCREATEDB NOCREATEROLE
    NOREPLICATION NOBYPASSRLS;

CREATE ROLE hotspotforge_panel
    NOLOGIN INHERIT NOSUPERUSER
    NOCREATEDB NOCREATEROLE
    NOREPLICATION NOBYPASSRLS;

CREATE ROLE hotspotforge_recovery
    NOLOGIN INHERIT NOSUPERUSER
    NOCREATEDB NOCREATEROLE
    NOREPLICATION NOBYPASSRLS;

CREATE ROLE hotspotforge_evidence
    NOLOGIN INHERIT NOSUPERUSER
    NOCREATEDB NOCREATEROLE
    NOREPLICATION NOBYPASSRLS;

GRANT cafe_radius_auth, cafe_radius_service
    TO hotspotforge_radius;

GRANT cafe_panel_pilot
    TO hotspotforge_panel;

GRANT cafe_recovery_worker
    TO hotspotforge_recovery;

GRANT cafe_recovery_job
    TO hotspotforge_evidence;

REVOKE CONNECT, TEMPORARY
    ON DATABASE hotspotforge FROM PUBLIC;

GRANT CONNECT ON DATABASE hotspotforge TO
    hotspotforge_radius,
    hotspotforge_panel,
    hotspotforge_recovery,
    hotspotforge_evidence;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

COMMIT;
