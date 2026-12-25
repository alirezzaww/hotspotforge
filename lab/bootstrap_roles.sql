\set ON_ERROR_STOP on
-- LAB ONLY: all application roles are NOLOGIN, no role memberships granted.
DO $$
DECLARE role_name text;
BEGIN
    FOREACH role_name IN ARRAY ARRAY[
        'cafe_panel_api', 'cafe_panel_issue_owner', 'cafe_panel_owner',
        'cafe_panel_pilot', 'cafe_panel_preview', 'cafe_radius_auth',
        'cafe_radius_owner', 'cafe_radius_service', 'cafe_recovery_job',
        'cafe_recovery_owner', 'cafe_recovery_worker', 'cafe-nas-audit'
    ] LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
            EXECUTE format('CREATE ROLE %I NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION', role_name);
        END IF;
    END LOOP;
END $$;
