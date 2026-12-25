-- HotspotForge PostgreSQL role bootstrap
-- Run as PostgreSQL administrator before schema.sql.
-- Roles are NOLOGIN until service permissions are reviewed.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cafe_panel_api') THEN
        CREATE ROLE cafe_panel_api NOLOGIN;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cafe_panel_issue_owner') THEN
        CREATE ROLE cafe_panel_issue_owner NOLOGIN;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cafe_panel_owner') THEN
        CREATE ROLE cafe_panel_owner NOLOGIN;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cafe_panel_pilot') THEN
        CREATE ROLE cafe_panel_pilot NOLOGIN;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cafe_panel_preview') THEN
        CREATE ROLE cafe_panel_preview NOLOGIN;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cafe_radius_auth') THEN
        CREATE ROLE cafe_radius_auth NOLOGIN;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cafe_radius_owner') THEN
        CREATE ROLE cafe_radius_owner NOLOGIN;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cafe_radius_service') THEN
        CREATE ROLE cafe_radius_service NOLOGIN;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cafe_recovery_job') THEN
        CREATE ROLE cafe_recovery_job NOLOGIN;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cafe_recovery_owner') THEN
        CREATE ROLE cafe_recovery_owner NOLOGIN;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cafe_recovery_worker') THEN
        CREATE ROLE cafe_recovery_worker NOLOGIN;
    END IF;
END
$$;

-- Audit role used by the imported PostgreSQL schema.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_roles WHERE rolname = 'cafe-nas-audit'
    ) THEN
        CREATE ROLE "cafe-nas-audit" NOLOGIN;
    END IF;
END
$$;
