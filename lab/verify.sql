\set ON_ERROR_STOP on
-- Raise an error if inventory or essential security properties differ.
DO $$
DECLARE n integer;
BEGIN
    SELECT count(*) INTO n FROM pg_namespace WHERE nspname IN
      ('cafe_accounting','cafe_core','cafe_migration','cafe_panel','cafe_radius','cafe_recovery');
    IF n <> 6 THEN RAISE EXCEPTION 'Expected 6 schemas, got %', n; END IF;
    SELECT count(*) INTO n FROM pg_tables WHERE schemaname LIKE 'cafe\_%' ESCAPE '\';
    IF n <> 14 THEN RAISE EXCEPTION 'Expected 14 tables, got %', n; END IF;
    SELECT count(*) INTO n FROM pg_proc p JOIN pg_namespace s ON s.oid=p.pronamespace
      WHERE s.nspname LIKE 'cafe\_%' ESCAPE '\';
    IF n <> 15 THEN RAISE EXCEPTION 'Expected 15 functions, got %', n; END IF;
    SELECT count(*) INTO n FROM pg_proc p JOIN pg_namespace s ON s.oid=p.pronamespace
      WHERE s.nspname LIKE 'cafe\_%' ESCAPE '\' AND p.prosecdef;
    IF n <> 11 THEN RAISE EXCEPTION 'Expected 11 SECURITY DEFINER functions, got %', n; END IF;
    SELECT count(*) INTO n FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
      JOIN pg_namespace s ON s.oid=c.relnamespace
      WHERE s.nspname LIKE 'cafe\_%' ESCAPE '\' AND NOT t.tgisinternal;
    IF n <> 4 THEN RAISE EXCEPTION 'Expected 4 triggers, got %', n; END IF;
    SELECT count(*) INTO n FROM pg_policies WHERE schemaname LIKE 'cafe\_%' ESCAPE '\';
    IF n <> 6 THEN RAISE EXCEPTION 'Expected 6 policies, got %', n; END IF;
    SELECT count(*) INTO n FROM pg_proc p JOIN pg_namespace s ON s.oid=p.pronamespace
      WHERE s.nspname LIKE 'cafe\_%' ESCAPE '\'
        AND (p.proconfig IS NULL OR NOT EXISTS
             (SELECT 1 FROM unnest(p.proconfig) setting WHERE setting LIKE 'search_path=%'));
    IF n <> 0 THEN RAISE EXCEPTION '% functions without explicit search_path', n; END IF;
    SELECT count(*) INTO n FROM pg_proc p JOIN pg_namespace s ON s.oid=p.pronamespace
      WHERE s.nspname LIKE 'cafe\_%' ESCAPE '\'
        AND EXISTS (SELECT 1 FROM aclexplode(COALESCE(p.proacl, acldefault('f',p.proowner))) acl
                    WHERE acl.grantee = 0 AND acl.privilege_type = 'EXECUTE');
    IF n <> 0 THEN RAISE EXCEPTION '% functions executable by PUBLIC', n; END IF;
    SELECT count(*) INTO n FROM pg_roles WHERE rolname IN
      ('cafe_panel_api','cafe_panel_issue_owner','cafe_panel_owner','cafe_panel_pilot',
       'cafe_panel_preview','cafe_radius_auth','cafe_radius_owner','cafe_radius_service',
       'cafe_recovery_job','cafe_recovery_owner','cafe_recovery_worker','cafe-nas-audit')
       AND NOT rolcanlogin AND NOT rolsuper AND NOT rolcreatedb AND NOT rolcreaterole;
    IF n <> 12 THEN RAISE EXCEPTION 'Expected 12 restricted lab roles, got %', n; END IF;
END $$;
SELECT 'PASS: inventory, search_path, PUBLIC EXECUTE and role flags' AS lab_verification;
