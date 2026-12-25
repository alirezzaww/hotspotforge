\set ON_ERROR_STOP on

BEGIN;

CREATE ROLE hf_panel_test
    LOGIN
    INHERIT
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS
    PASSWORD 'hf-panel-disposable-test-only';

GRANT cafe_panel_pilot TO hf_panel_test;

COMMIT;
