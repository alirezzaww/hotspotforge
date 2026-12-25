\set ON_ERROR_STOP on

BEGIN;

CREATE ROLE hf_radius_test
    LOGIN
    INHERIT
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS
    PASSWORD 'hf-radius-disposable-test-only';

GRANT cafe_radius_auth TO hf_radius_test;
GRANT cafe_radius_service TO hf_radius_test;

COMMIT;
