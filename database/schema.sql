--
-- PostgreSQL database dump
--

\restrict EYKOlk3NdinSZKnEmN8dnRcsWMgf4DHB4mS8GS1Q9zcIfNaFq1Hpo1tr5EOSaLA


SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: cafe_accounting; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA cafe_accounting;


ALTER SCHEMA cafe_accounting OWNER TO postgres;

--
-- Name: cafe_core; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA cafe_core;


ALTER SCHEMA cafe_core OWNER TO postgres;

--
-- Name: cafe_migration; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA cafe_migration;


ALTER SCHEMA cafe_migration OWNER TO postgres;

--
-- Name: cafe_panel; Type: SCHEMA; Schema: -; Owner: cafe_panel_owner
--

CREATE SCHEMA cafe_panel;


ALTER SCHEMA cafe_panel OWNER TO cafe_panel_owner;

--
-- Name: cafe_radius; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA cafe_radius;


ALTER SCHEMA cafe_radius OWNER TO postgres;

--
-- Name: cafe_recovery; Type: SCHEMA; Schema: -; Owner: postgres
--

CREATE SCHEMA cafe_recovery;


ALTER SCHEMA cafe_recovery OWNER TO postgres;

--
-- Name: issue_batch(text, text, integer); Type: FUNCTION; Schema: cafe_panel; Owner: cafe_panel_owner
--

CREATE FUNCTION cafe_panel.issue_batch(p_request text, p_profile text, p_qty integer) RETURNS TABLE(username text, password text, profile text, quota_bytes bigint)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $_$

DECLARE
    b cafe_panel.batches%ROWTYPE;
    v_name text;
    v_password text;
    v_p63_bytes bytea;
    v_quota bigint;
    v_count integer;

BEGIN

    IF p_request IS NULL
       OR p_request !~ '^[0-9a-f]{32}$'
       OR p_qty IS NULL
       OR p_qty NOT BETWEEN 1 AND 20
    THEN
        RAISE EXCEPTION 'Invalid issuance request'
        USING ERRCODE='22023';
    END IF;

    CASE p_profile
        WHEN 'CAFE-1H' THEN
            v_quota := 500000000;

        WHEN 'CAFE-2H' THEN
            v_quota := 700000000;

        WHEN 'CAFE-3H' THEN
            v_quota := 1500000000;

        ELSE
            RAISE EXCEPTION 'Unsupported voucher profile'
            USING ERRCODE='22023';
    END CASE;

    INSERT INTO cafe_panel.batches (
        batch_id,profile,quantity
    )
    VALUES (
        p_request,p_profile,p_qty
    )
    ON CONFLICT DO NOTHING;

    SELECT *
    INTO STRICT b
    FROM cafe_panel.batches AS x
    WHERE x.batch_id=p_request
    FOR UPDATE;

    IF b.profile IS DISTINCT FROM p_profile
       OR b.quantity IS DISTINCT FROM p_qty
    THEN
        RAISE EXCEPTION 'Request parameters changed'
        USING ERRCODE='22023';
    END IF;

    SELECT count(*)
    INTO v_count
    FROM cafe_panel.cards AS c
    WHERE c.batch_id=p_request;

    IF v_count=0 THEN

        FOR i IN 1..p_qty LOOP

            v_name := NULL;

            FOR attempt IN 1..20 LOOP

                v_name := 'CF' || (
                    10000000 +
                    floor(random()*90000000)::integer
                )::text;

                INSERT INTO cafe_core.vouchers (
                    username,
                    profile,
                    quota_bytes,
                    enabled
                )
                VALUES (
                    v_name,
                    p_profile,
                    v_quota,
                    false
                )
                ON CONFLICT DO NOTHING;

                IF FOUND THEN
                    EXIT;
                END IF;

                v_name := NULL;

            END LOOP;

            IF v_name IS NULL THEN
                RAISE EXCEPTION
                    'Could not allocate unique username';
            END IF;

            LOOP
                v_p63_bytes := pg_catalog.uuid_send(pg_catalog.gen_random_uuid());
                v_password := '';
                FOR k_p63 IN 8..15 LOOP
                    v_password := v_password || pg_catalog.substr(
                        'ABCDEFGHJKLMNPQRSTUVWXYZ23456789',
                        1 + (pg_catalog.get_byte(v_p63_bytes, k_p63) & 31), 1
                    );
                END LOOP;
                EXIT WHEN v_password ~ '[23456789]'
                      AND v_password ~ '[ABCDEFGHJKLMNPQRSTUVWXYZ]';
            END LOOP;

            INSERT INTO cafe_radius.credentials (
                username,secret
            )
            VALUES (
                v_name,v_password
            );

            INSERT INTO cafe_panel.cards (
                batch_id,ordinal,username
            )
            VALUES (
                p_request,i,v_name
            );

        END LOOP;

    ELSIF v_count <> p_qty THEN

        RAISE EXCEPTION 'Inconsistent existing batch';

    END IF;

    RETURN QUERY

    SELECT c.username,
           r.secret,
           v.profile,
           v.quota_bytes

    FROM cafe_panel.cards AS c

    JOIN cafe_core.vouchers AS v
        ON v.username=c.username

    JOIN cafe_radius.credentials AS r
        ON r.username=c.username

    WHERE c.batch_id=p_request

    ORDER BY c.ordinal;

END;

$_$;


ALTER FUNCTION cafe_panel.issue_batch(p_request text, p_profile text, p_qty integer) OWNER TO cafe_panel_owner;

--
-- Name: issue_live_batch(text, text, integer); Type: FUNCTION; Schema: cafe_panel; Owner: cafe_panel_issue_owner
--

CREATE FUNCTION cafe_panel.issue_live_batch(p_request text, p_profile text, p_qty integer) RETURNS TABLE(username text, password text, profile text, quota_bytes bigint)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $_$

DECLARE
    is_new boolean;
    n integer;

BEGIN

    IF p_request IS NULL
       OR p_request !~ '^[0-9a-f]{32}$'
       OR p_qty IS NULL
       OR p_qty NOT BETWEEN 1 AND 20
       OR p_profile IS NULL
       OR p_profile NOT IN ('CAFE-1H','CAFE-2H','CAFE-3H')
    THEN
        RAISE EXCEPTION 'Invalid issuance request'
        USING ERRCODE='22023';
    END IF;

    INSERT INTO cafe_panel.batches (
        batch_id, profile, quantity
    )
    VALUES (
        p_request, p_profile, p_qty
    )
    ON CONFLICT DO NOTHING;

    is_new := FOUND;

    IF NOT is_new THEN

        SELECT count(*) INTO n
        FROM cafe_panel.cards c
        JOIN cafe_radius.admitted_vouchers a
          ON a.username=c.username
        WHERE c.batch_id=p_request;

        IF n <> p_qty THEN
            RAISE EXCEPTION
                'Existing batch is not admitted'
            USING ERRCODE='22023';
        END IF;

    END IF;

    RETURN QUERY
    SELECT i.username,
           i.password,
           i.profile,
           i.quota_bytes
    FROM cafe_panel.issue_batch(
        p_request,p_profile,p_qty
    ) i;

    GET DIAGNOSTICS n = ROW_COUNT;

    IF n <> p_qty THEN
        RAISE EXCEPTION 'Issuance count mismatch';
    END IF;

    IF is_new THEN

        INSERT INTO cafe_radius.admitted_vouchers (
            username
        )
        SELECT c.username
        FROM cafe_panel.cards c
        JOIN cafe_core.vouchers v
          ON v.username=c.username
        WHERE c.batch_id=p_request
          AND v.source_capture_id IS NULL
          AND v.enabled=false
          AND v.activated_at IS NULL
          AND v.expires_at IS NULL;

        GET DIAGNOSTICS n = ROW_COUNT;

        IF n <> p_qty THEN
            RAISE EXCEPTION 'Admission count mismatch';
        END IF;

        UPDATE cafe_core.vouchers v
        SET enabled=true
        FROM cafe_panel.cards c
        WHERE c.batch_id=p_request
          AND c.username=v.username
          AND v.source_capture_id IS NULL
          AND v.enabled=false
          AND v.activated_at IS NULL
          AND v.expires_at IS NULL;

        GET DIAGNOSTICS n = ROW_COUNT;

        IF n <> p_qty THEN
            RAISE EXCEPTION 'Enable count mismatch';
        END IF;

    END IF;

END;

$_$;


ALTER FUNCTION cafe_panel.issue_live_batch(p_request text, p_profile text, p_qty integer) OWNER TO cafe_panel_issue_owner;

--
-- Name: preview_batch(text, integer); Type: FUNCTION; Schema: cafe_panel; Owner: cafe_panel_owner
--

CREATE FUNCTION cafe_panel.preview_batch(p_profile text, p_qty integer) RETURNS TABLE(username text, password text, profile text, quota_bytes bigint)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $$

DECLARE
    result jsonb;

BEGIN

    BEGIN

        SELECT jsonb_agg(to_jsonb(x))
        INTO result
        FROM cafe_panel.issue_batch(
            replace(gen_random_uuid()::text,'-',''),
            p_profile,
            p_qty
        ) AS x;

        RAISE SQLSTATE 'PZ001'
        USING MESSAGE='Preview rollback';

    EXCEPTION
        WHEN SQLSTATE 'PZ001' THEN
            NULL;
    END;

    RETURN QUERY
    SELECT
        'DEMO-' || r.username,
        'DEMO-' || r.password,
        r.profile,
        r.quota_bytes
    FROM jsonb_to_recordset(result) AS r(
        username text,
        password text,
        profile text,
        quota_bytes bigint
    );

END;

$$;


ALTER FUNCTION cafe_panel.preview_batch(p_profile text, p_qty integer) OWNER TO cafe_panel_owner;

--
-- Name: activate_after_auth(text); Type: FUNCTION; Schema: cafe_radius; Owner: cafe_radius_owner
--

CREATE FUNCTION cafe_radius.activate_after_auth(p_username text) RETURNS integer
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'cafe_core', 'pg_temp'
    AS $$

DECLARE

    v cafe_core.vouchers%ROWTYPE;
    v_duration INTEGER;
    v_now TIMESTAMPTZ;
    v_remaining INTEGER;

BEGIN

    IF p_username IS DISTINCT FROM 'CF-CANARY-P36' THEN
        RETURN 0;
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_radius.credentials
        WHERE username = p_username
    ) THEN
        RETURN 0;
    END IF;

    SELECT *
    INTO v
    FROM cafe_core.vouchers
    WHERE username = p_username
    AND source_capture_id IS NULL
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN 0;
    END IF;

    IF NOT v.enabled THEN
        RETURN 0;
    END IF;

    SELECT duration_seconds
    INTO STRICT v_duration
    FROM cafe_core.plans
    WHERE profile = v.profile;

    v_now := clock_timestamp();

    IF v.activated_at IS NULL THEN

        UPDATE cafe_core.vouchers
        SET
            activated_at = v_now,
            expires_at = v_now + make_interval(
                secs => v_duration
            )
        WHERE voucher_id = v.voucher_id

        RETURNING *
        INTO v;

    END IF;

    v_now := clock_timestamp();

    IF v_now < v.activated_at THEN
        RETURN 0;
    END IF;

    IF v.expires_at <= v_now THEN
        RETURN 0;
    END IF;

    v_remaining := FLOOR(
        EXTRACT(
            EPOCH FROM (v.expires_at - v_now)
        )
    )::INTEGER;

    RETURN GREATEST(
        0,
        LEAST(v_duration, v_remaining)
    );

END;

$$;


ALTER FUNCTION cafe_radius.activate_after_auth(p_username text) OWNER TO cafe_radius_owner;

--
-- Name: bind_accounting_p37(); Type: FUNCTION; Schema: cafe_radius; Owner: cafe_radius_owner
--

CREATE FUNCTION cafe_radius.bind_accounting_p37() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $$
DECLARE
    g cafe_radius.quota_grants%ROWTYPE;
BEGIN

    IF NEW.username <> 'CF-CANARY-P37'
         AND NOT EXISTS (
             SELECT 1
             FROM cafe_radius.admitted_vouchers a
             WHERE a.username=NEW.username
         ) THEN
        RAISE EXCEPTION 'Unexpected lab username';
    END IF;

    IF NEW.class IS NULL OR NEW.class = '' THEN
        RAISE EXCEPTION 'Missing accounting Class';
    END IF;

    SELECT *
    INTO g
    FROM cafe_radius.quota_grants AS q
    WHERE q.username = NEW.username
      AND (
          NEW.class = q.grant_id::text

          OR lower(NEW.class) =
              encode(
                  convert_to(q.grant_id::text,'UTF8'),
                  'hex'
              )

          OR lower(NEW.class) =
              '0x' || encode(
                  convert_to(q.grant_id::text,'UTF8'),
                  'hex'
              )
      )
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Unknown accounting grant';
    END IF;

    IF g.acctuniqueid IS NOT NULL
       AND g.acctuniqueid <> NEW.acctuniqueid THEN
        RAISE EXCEPTION 'Grant session mismatch';
    END IF;

    IF g.closed_at IS NOT NULL
       AND NEW.acctstoptime IS NULL THEN
        RAISE EXCEPTION 'Closed grant cannot reopen';
    END IF;

    UPDATE cafe_radius.quota_grants
    SET acctuniqueid = NEW.acctuniqueid,
        closed_at = CASE
            WHEN NEW.acctstoptime IS NOT NULL
            THEN COALESCE(closed_at,clock_timestamp())
            ELSE closed_at
        END
    WHERE grant_id = g.grant_id;

    RETURN NEW;

END;
$$;


ALTER FUNCTION cafe_radius.bind_accounting_p37() OWNER TO cafe_radius_owner;

--
-- Name: protect_p37_counters(); Type: FUNCTION; Schema: cafe_radius; Owner: postgres
--

CREATE FUNCTION cafe_radius.protect_p37_counters() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $$
BEGIN

    IF TG_OP = 'UPDATE' THEN

        IF NEW.username IS DISTINCT FROM OLD.username
           OR NEW.class IS DISTINCT FROM OLD.class
           OR NEW.acctuniqueid IS DISTINCT FROM OLD.acctuniqueid
        THEN
            RAISE EXCEPTION 'Accounting identity changed';
        END IF;

        IF OLD.acctstoptime IS NOT NULL THEN
            RETURN NULL;
        END IF;

        IF NEW.acctstoptime IS NOT NULL THEN

            IF NEW.acctinputoctets IS NULL
               OR NEW.acctoutputoctets IS NULL
               OR NEW.acctinputoctets <
                    COALESCE(OLD.acctinputoctets,0)
               OR NEW.acctoutputoctets <
                    COALESCE(OLD.acctoutputoctets,0)
            THEN
                RAISE EXCEPTION
                    'Final accounting counters regressed';
            END IF;

        END IF;

        NEW.acctstarttime := OLD.acctstarttime;

        NEW.acctupdatetime := GREATEST(
            NEW.acctupdatetime,
            OLD.acctupdatetime
        );

        NEW.acctsessiontime := GREATEST(
            NEW.acctsessiontime,
            OLD.acctsessiontime
        );

        NEW.acctinputoctets := GREATEST(
            NEW.acctinputoctets,
            OLD.acctinputoctets
        );

        NEW.acctoutputoctets := GREATEST(
            NEW.acctoutputoctets,
            OLD.acctoutputoctets
        );

    END IF;

    IF COALESCE(NEW.acctinputoctets,0) < 0
       OR COALESCE(NEW.acctoutputoctets,0) < 0
    THEN
        RAISE EXCEPTION 'Negative accounting counters';
    END IF;

    IF NEW.acctstoptime IS NOT NULL
       AND (
           NEW.acctinputoctets IS NULL
           OR NEW.acctoutputoctets IS NULL
       )
    THEN
        RAISE EXCEPTION 'Missing final counters';
    END IF;

    RETURN NEW;

END;
$$;


ALTER FUNCTION cafe_radius.protect_p37_counters() OWNER TO postgres;

--
-- Name: reserve_quota(text); Type: FUNCTION; Schema: cafe_radius; Owner: cafe_radius_owner
--

CREATE FUNCTION cafe_radius.reserve_quota(p_username text) RETURNS TABLE(reservation_id uuid, allowed_seconds integer, allowed_bytes bigint)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $$
DECLARE
    v cafe_core.vouchers%ROWTYPE;
    v_duration integer;
    v_seconds integer;
    v_bytes numeric;
    v_now timestamptz;
    v_grant uuid;
BEGIN

    IF p_username IS DISTINCT FROM 'CF-CANARY-P37'
         AND NOT EXISTS (
             SELECT 1
             FROM cafe_radius.admitted_vouchers a
             WHERE a.username=p_username
         ) THEN
        RETURN;
    END IF;

    SELECT *
    INTO v
    FROM cafe_core.vouchers AS u
    WHERE u.username = p_username
      AND u.source_capture_id IS NULL
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN;
    END IF;

    IF NOT v.enabled
         OR v.quota_bytes IS NULL
         OR v.quota_bytes > 4294967295 THEN
        RETURN;
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_radius.credentials AS c
        WHERE c.username = p_username
    ) THEN
        RETURN;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM cafe_radius.quota_grants AS g
        WHERE g.username = p_username
          AND g.closed_at IS NULL
    ) THEN
        RETURN;
    END IF;

    SELECT q.remaining_bytes
    INTO v_bytes
    FROM cafe_core.voucher_quota_status AS q
    WHERE q.username = p_username;

    IF v_bytes IS NULL OR v_bytes <= 0 THEN
        RETURN;
    END IF;

    SELECT p.duration_seconds
    INTO STRICT v_duration
    FROM cafe_core.plans AS p
    WHERE p.profile = v.profile;

    v_now := clock_timestamp();

    IF v.activated_at IS NULL THEN
        v.activated_at := v_now;
        v.expires_at := v_now
            + make_interval(secs => v_duration);
    END IF;

    IF v_now < v.activated_at
       OR v.expires_at <= v_now THEN
        RETURN;
    END IF;

    v_seconds := LEAST(
        v_duration,
        FLOOR(EXTRACT(
            EPOCH FROM (v.expires_at - v_now)
        ))::integer
    );

    IF v_seconds <= 0 THEN
        RETURN;
    END IF;

    UPDATE cafe_core.vouchers AS u
    SET activated_at = v.activated_at,
        expires_at = v.expires_at
    WHERE u.voucher_id = v.voucher_id
      AND u.activated_at IS NULL;

    v_grant := gen_random_uuid();

    INSERT INTO cafe_radius.quota_grants (
        grant_id,
        username,
        granted_bytes,
        granted_seconds,
        created_at
    )
    VALUES (
        v_grant,
        p_username,
        v_bytes::bigint,
        v_seconds,
        v_now
    );

    RETURN QUERY
    SELECT v_grant, v_seconds, v_bytes::bigint;

END;
$$;


ALTER FUNCTION cafe_radius.reserve_quota(p_username text) OWNER TO cafe_radius_owner;

--
-- Name: reserve_reply(); Type: FUNCTION; Schema: cafe_radius; Owner: cafe_radius_owner
--

CREATE FUNCTION cafe_radius.reserve_reply() RETURNS text
    LANGUAGE sql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $$
    SELECT reservation_id::text
           || ':' || allowed_seconds::text
           || ':' || allowed_bytes::text
    FROM cafe_radius.reserve_quota(
        'CF-CANARY-P37'
    )
    WHERE allowed_bytes BETWEEN 1 AND 4294967295;
$$;


ALTER FUNCTION cafe_radius.reserve_reply() OWNER TO cafe_radius_owner;

--
-- Name: reserve_reply(text); Type: FUNCTION; Schema: cafe_radius; Owner: cafe_radius_owner
--

CREATE FUNCTION cafe_radius.reserve_reply(p_username text) RETURNS text
    LANGUAGE sql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $$

    SELECT r.reservation_id::text
           || ':' || r.allowed_seconds::text
           || ':' || r.allowed_bytes::text

    FROM cafe_radius.reserve_quota(
        p_username
    ) AS r

    WHERE r.allowed_bytes
        BETWEEN 1 AND 4294967295;

$$;


ALTER FUNCTION cafe_radius.reserve_reply(p_username text) OWNER TO cafe_radius_owner;

--
-- Name: reserve_reply_recovery(text, text, inet); Type: FUNCTION; Schema: cafe_radius; Owner: cafe_recovery_owner
--

CREATE FUNCTION cafe_radius.reserve_reply_recovery(p_username text, p_session_id text, p_nas_ip inet) RETURNS text
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $$
BEGIN

    RETURN cafe_recovery.reserve_reply_auto(
        p_username,
        p_session_id,
        p_nas_ip
    );

END;
$$;


ALTER FUNCTION cafe_radius.reserve_reply_recovery(p_username text, p_session_id text, p_nas_ip inet) OWNER TO cafe_recovery_owner;

--
-- Name: logout_candidates(boolean); Type: FUNCTION; Schema: cafe_recovery; Owner: cafe_recovery_owner
--

CREATE FUNCTION cafe_recovery.logout_candidates(p_include_expired boolean DEFAULT false) RETURNS SETOF jsonb
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $_$

SELECT jsonb_build_object(
    'radacctid', a.radacctid,
    'acctuniqueid', a.acctuniqueid,
    'acctsessionid', a.acctsessionid,
    'username', a.username,
    'client_ip', host(a.framedipaddress),
    'started_at', a.acctstarttime,
    'updated_at', a.acctupdatetime,
    'expires_at', v.expires_at,
    'reconnected_at', r.connected_at,
    'used_bytes', q.used_bytes,
    'expired', v.expires_at <= now()
)
FROM cafe_accounting.radacct a
JOIN cafe_core.vouchers v
    ON v.username = a.username
JOIN cafe_radius.quota_grants g
    ON g.username = a.username
    AND g.acctuniqueid = a.acctuniqueid
JOIN cafe_core.voucher_quota_status q
    ON q.username = a.username
CROSS JOIN LATERAL (
    SELECT max(connected_at) AS connected_at
    FROM cafe_recovery.vpn_reconnect_evidence
    WHERE nas_ip = a.nasipaddress
      AND connected_at <= now()
) r
WHERE a.acctstoptime IS NULL
  AND g.closed_at IS NULL
  AND a.username ~ '^CF[0-9]{8}$'
  AND a.nasipaddress = '192.0.2.6'::inet
  AND a.framedipaddress <<= '198.51.100.23/24'::inet
  AND v.source_capture_id IS NULL
  AND v.activated_at IS NOT NULL
  AND v.enabled IS TRUE
  AND v.expires_at IS NOT NULL
  AND (p_include_expired OR v.expires_at > now())
  AND q.open_sessions = 1
  AND q.invalid_sessions = 0
  AND r.connected_at > a.acctupdatetime
  AND r.connected_at > g.created_at;

$_$;


ALTER FUNCTION cafe_recovery.logout_candidates(p_include_expired boolean) OWNER TO cafe_recovery_owner;

--
-- Name: reserve_reply_auto(text, text, inet); Type: FUNCTION; Schema: cafe_recovery; Owner: postgres
--

CREATE FUNCTION cafe_recovery.reserve_reply_auto(p_username text, p_session_id text, p_nas_ip inet) RETURNS text
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $_$
DECLARE
    v cafe_core.vouchers%ROWTYPE;
    a cafe_accounting.radacct%ROWTYPE;
    g cafe_radius.quota_grants%ROWTYPE;

    reconnect_time timestamptz;
    old_digit integer;
    new_digit integer;
    recovered numeric;
    new_reply text;
BEGIN

    IF p_username IS NULL
       OR p_username !~ '^CF[0-9]{8}$'
       OR p_nas_ip IS DISTINCT FROM
           '192.0.2.6'::inet
       OR p_session_id IS NULL
       OR lower(p_session_id)
           !~ '^80[0-9a-f]{6}$'
    THEN
        RETURN NULL;
    END IF;

    SELECT * INTO v
    FROM cafe_core.vouchers
    WHERE username = p_username
      AND source_capture_id IS NULL
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    IF v.enabled IS NOT TRUE
       OR (
           v.expires_at IS NOT NULL
           AND v.expires_at <= clock_timestamp()
       )
    THEN
        RETURN NULL;
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_radius.admitted_vouchers
        WHERE username = p_username
    ) OR NOT EXISTS (
        SELECT 1
        FROM cafe_radius.credentials
        WHERE username = p_username
    ) THEN
        RETURN NULL;
    END IF;

    SELECT * INTO g
    FROM cafe_radius.quota_grants
    WHERE username = p_username
      AND closed_at IS NULL;

    -- Normal login: no previous reservation.

    IF NOT FOUND THEN
        RETURN cafe_radius.reserve_reply(
            p_username
        );
    END IF;

    -- An unbound grant cannot be recovered safely.

    IF g.acctuniqueid IS NULL THEN
        RETURN NULL;
    END IF;

    SELECT * INTO a
    FROM cafe_accounting.radacct
    WHERE username = p_username
      AND acctuniqueid = g.acctuniqueid
      AND acctstoptime IS NULL;

    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    IF a.nasipaddress IS NULL
       OR a.nasipaddress::inet <> p_nas_ip
       OR a.acctsessionid IS NULL
       OR lower(a.acctsessionid)
           !~ '^80[0-9a-f]{6}$'
    THEN
        RETURN NULL;
    END IF;

    old_digit := strpos(
        '0123456789abcdef',
        substr(lower(a.acctsessionid),3,1)
    ) - 1;

    new_digit := strpos(
        '0123456789abcdef',
        substr(lower(p_session_id),3,1)
    ) - 1;

    -- Same boot or unexpected generation: deny.

    IF new_digit <> (old_digit + 1) % 16 THEN
        RETURN NULL;
    END IF;

    SELECT max(connected_at)
    INTO reconnect_time
    FROM cafe_recovery.vpn_reconnect_evidence
    WHERE nas_ip = p_nas_ip
      AND connected_at <= clock_timestamp();

    IF reconnect_time IS NULL
       OR a.acctupdatetime IS NULL
       OR a.acctstarttime IS NULL
       OR reconnect_time <= a.acctupdatetime
       OR reconnect_time <= a.acctstarttime
       OR reconnect_time <= g.created_at
    THEN
        RETURN NULL;
    END IF;

    -- Resolve the previous reservation.

    recovered :=
        cafe_recovery.resolve_reboot_session(
            a.radacctid,
            lower(p_session_id),
            reconnect_time
        );

    -- Reserve only the remaining quota.

    new_reply :=
        cafe_radius.reserve_reply(
            p_username
        );

    IF new_reply IS NULL THEN
        RAISE EXCEPTION
            'Recovery reservation failed';
    END IF;

    RETURN new_reply;
END;
$_$;


ALTER FUNCTION cafe_recovery.reserve_reply_auto(p_username text, p_session_id text, p_nas_ip inet) OWNER TO postgres;

--
-- Name: resolve_reboot_session(bigint, text, timestamp with time zone); Type: FUNCTION; Schema: cafe_recovery; Owner: postgres
--

CREATE FUNCTION cafe_recovery.resolve_reboot_session(p_radacctid bigint, p_new_session_id text, p_reconnected_at timestamp with time zone) RETURNS numeric
    LANGUAGE plpgsql
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $_$
DECLARE
    v cafe_core.vouchers%ROWTYPE;
    a cafe_accounting.radacct%ROWTYPE;
    g cafe_radius.quota_grants%ROWTYPE;

    u text;
    old_digit integer;
    new_digit integer;

    consumed numeric;
    expected_remaining numeric;
    actual_remaining numeric;
BEGIN
    SELECT username INTO STRICT u
    FROM cafe_accounting.radacct
    WHERE radacctid = p_radacctid;

    SELECT * INTO STRICT v
    FROM cafe_core.vouchers
    WHERE username = u
    FOR UPDATE;

    IF v.enabled IS NOT TRUE
       OR v.source_capture_id IS NOT NULL
       OR v.expires_at IS NULL
       OR v.expires_at <= clock_timestamp()
       OR v.activated_at IS NULL
       OR v.quota_bytes IS NULL
    THEN
        RAISE EXCEPTION
            'Voucher is not eligible for recovery';
    END IF;

    SELECT * INTO STRICT a
    FROM cafe_accounting.radacct
    WHERE radacctid = p_radacctid
      AND username = u
    FOR UPDATE;

    IF a.acctstoptime IS NOT NULL THEN
        RAISE EXCEPTION
            'Session already closed';
    END IF;

    IF a.nasipaddress IS NULL
       OR a.nasipaddress::inet
           <> '192.0.2.6'::inet
    THEN
        RAISE EXCEPTION
            'Unexpected router identity';
    END IF;

    IF a.acctsessionid IS NULL
       OR lower(a.acctsessionid)
           !~ '^80[0-9a-f]{6}$'
       OR p_new_session_id IS NULL
       OR lower(p_new_session_id)
           !~ '^80[0-9a-f]{6}$'
    THEN
        RAISE EXCEPTION
            'Invalid session identifier';
    END IF;

    old_digit := strpos(
        '0123456789abcdef',
        substr(lower(a.acctsessionid),3,1)
    ) - 1;

    new_digit := strpos(
        '0123456789abcdef',
        substr(lower(p_new_session_id),3,1)
    ) - 1;

    IF new_digit <> (old_digit + 1) % 16 THEN
        RAISE EXCEPTION
            'Next boot generation not verified';
    END IF;

    IF p_reconnected_at IS NULL
       OR a.acctupdatetime IS NULL
       OR a.acctstarttime IS NULL
       OR p_reconnected_at <= a.acctupdatetime
       OR p_reconnected_at <= a.acctstarttime
       OR p_reconnected_at > clock_timestamp()
    THEN
        RAISE EXCEPTION
            'Invalid restart evidence timestamp';
    END IF;

    IF (
        SELECT count(*)
        FROM cafe_accounting.radacct
        WHERE username = u
          AND acctstoptime IS NULL
    ) <> 1 THEN
        RAISE EXCEPTION
            'Unexpected number of open sessions';
    END IF;

    SELECT * INTO STRICT g
    FROM cafe_radius.quota_grants
    WHERE username = u
      AND acctuniqueid = a.acctuniqueid
      AND closed_at IS NULL
    FOR UPDATE;

    IF a.acctinputoctets IS NULL
       OR a.acctoutputoctets IS NULL
       OR a.acctinputoctets < 0
       OR a.acctoutputoctets < 0
    THEN
        RAISE EXCEPTION
            'Invalid accounting counters';
    END IF;

    consumed :=
        a.acctinputoctets::numeric
        + a.acctoutputoctets::numeric;

    IF consumed > g.granted_bytes THEN
        RAISE EXCEPTION
            'Recorded consumption exceeds grant';
    END IF;

    SELECT GREATEST(
        0::numeric,
        q.quota_bytes::numeric - q.used_bytes
    )
    INTO STRICT expected_remaining
    FROM cafe_core.voucher_quota_status q
    WHERE q.username = u
      AND q.invalid_sessions = 0
      AND q.open_sessions = 1;

    INSERT INTO cafe_recovery.reboot_resolutions (
        grant_id,
        radacctid,
        username,
        old_session_id,
        new_session_id,
        vpn_reconnected_at,
        recorded_bytes,
        accounting_before,
        grant_before
    )
    VALUES (
        g.grant_id,
        a.radacctid,
        u,
        a.acctsessionid,
        lower(p_new_session_id),
        p_reconnected_at,
        consumed,
        to_jsonb(a),
        to_jsonb(g)
    );

    UPDATE cafe_accounting.radacct
    SET
        acctstoptime = p_reconnected_at,
        acctterminatecause = 'Admin-Reboot-Recovery'
    WHERE radacctid = p_radacctid
      AND acctstoptime IS NULL;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Accounting closure failed';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_radius.quota_grants
        WHERE grant_id = g.grant_id
          AND closed_at IS NOT NULL
    ) THEN
        RAISE EXCEPTION
            'Grant closure failed';
    END IF;

    SELECT remaining_bytes
    INTO STRICT actual_remaining
    FROM cafe_core.voucher_quota_status
    WHERE username = u;

    IF actual_remaining IS DISTINCT FROM
        expected_remaining
    THEN
        RAISE EXCEPTION
            'Remaining quota validation failed';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM cafe_core.vouchers
        WHERE username = u
          AND expires_at = v.expires_at
          AND activated_at = v.activated_at
    ) THEN
        RAISE EXCEPTION
            'Original deadline changed';
    END IF;

    RETURN actual_remaining;
END;
$_$;


ALTER FUNCTION cafe_recovery.resolve_reboot_session(p_radacctid bigint, p_new_session_id text, p_reconnected_at timestamp with time zone) OWNER TO postgres;

--
-- Name: resolve_verified_logout(bigint, text, timestamp with time zone, inet, timestamp with time zone, timestamp with time zone, timestamp with time zone, timestamp with time zone, timestamp with time zone, jsonb); Type: FUNCTION; Schema: cafe_recovery; Owner: cafe_recovery_owner
--

CREATE FUNCTION cafe_recovery.resolve_verified_logout(p_radacctid bigint, p_expected_unique text, p_expected_update timestamp with time zone, p_client_ip inet, p_login_at timestamp with time zone, p_logout_at timestamp with time zone, p_stop_failure_at timestamp with time zone, p_reconnected_at timestamp with time zone, p_observed_at timestamp with time zone, p_evidence jsonb) RETURNS numeric
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $$
DECLARE
    v cafe_core.vouchers%ROWTYPE;
    a cafe_accounting.radacct%ROWTYPE;
    g cafe_radius.quota_grants%ROWTYPE;
    u text;
    expected_remaining numeric;
    actual_remaining numeric;
BEGIN
    IF p_radacctid IS NULL
       OR p_expected_unique IS NULL
       OR p_expected_update IS NULL
       OR p_client_ip IS NULL
       OR p_login_at IS NULL
       OR p_logout_at IS NULL
       OR p_stop_failure_at IS NULL
       OR p_reconnected_at IS NULL
       OR p_observed_at IS NULL
       OR p_evidence IS NULL
    THEN
        RAISE EXCEPTION 'Missing recovery evidence';
    END IF;

    IF p_observed_at < clock_timestamp() - interval '60 seconds'
       OR p_observed_at > clock_timestamp()
       OR p_evidence->>'active_count' IS DISTINCT FROM '0'
       OR p_evidence->>'complete' IS DISTINCT FROM 'true'
       OR p_logout_at > p_stop_failure_at
       OR p_stop_failure_at > p_logout_at + interval '15 seconds'
       OR p_reconnected_at <= p_stop_failure_at
       OR p_observed_at < p_reconnected_at
    THEN
        RAISE EXCEPTION 'Invalid or stale router evidence';
    END IF;

    SELECT username INTO STRICT u
    FROM cafe_accounting.radacct
    WHERE radacctid = p_radacctid;

    SELECT * INTO STRICT v
    FROM cafe_core.vouchers
    WHERE username = u
    FOR UPDATE;

    IF v.enabled IS NOT TRUE
       OR v.source_capture_id IS NOT NULL
       OR v.activated_at IS NULL
       OR v.expires_at IS NULL
       OR v.expires_at <= clock_timestamp()
       OR v.quota_bytes IS NULL
    THEN
        RAISE EXCEPTION 'Voucher not eligible';
    END IF;

    SELECT * INTO STRICT a
    FROM cafe_accounting.radacct
    WHERE radacctid = p_radacctid
    FOR UPDATE;

    IF a.acctstoptime IS NOT NULL
       OR a.acctuniqueid IS DISTINCT FROM p_expected_unique
       OR a.acctupdatetime IS DISTINCT FROM p_expected_update
       OR a.framedipaddress IS DISTINCT FROM p_client_ip
       OR a.nasipaddress <> '192.0.2.6'::inet
       OR a.acctstarttime IS NULL
       OR abs(extract(epoch FROM
           (a.acctstarttime - p_login_at))) > 5
       OR p_logout_at < a.acctupdatetime
    THEN
        RAISE EXCEPTION 'Accounting identity changed';
    END IF;

    SELECT * INTO STRICT g
    FROM cafe_radius.quota_grants
    WHERE username = u
      AND acctuniqueid = a.acctuniqueid
      AND closed_at IS NULL
    FOR UPDATE;

    IF p_reconnected_at <= g.created_at
       OR NOT EXISTS (
           SELECT 1
           FROM cafe_recovery.vpn_reconnect_evidence
           WHERE nas_ip = a.nasipaddress
             AND connected_at = p_reconnected_at
       )
       OR a.acctinputoctets IS NULL
       OR a.acctoutputoctets IS NULL
       OR a.acctinputoctets < 0
       OR a.acctoutputoctets < 0
       OR a.acctinputoctets::numeric
          + a.acctoutputoctets::numeric > g.granted_bytes
    THEN
        RAISE EXCEPTION 'Invalid grant or reconnect evidence';
    END IF;

    SELECT greatest(
        0::numeric, q.quota_bytes::numeric - q.used_bytes
    )
    INTO STRICT expected_remaining
    FROM cafe_core.voucher_quota_status q
    WHERE q.username = u
      AND q.open_sessions = 1
      AND q.invalid_sessions = 0;

    INSERT INTO cafe_recovery.verified_logout_resolutions (
        radacctid, grant_id, username, logout_at,
        reconnected_at, recorded_bytes,
        accounting_before, grant_before, evidence
    )
    VALUES (
        a.radacctid, g.grant_id, u, p_logout_at,
        p_reconnected_at,
        a.acctinputoctets::numeric + a.acctoutputoctets::numeric,
        to_jsonb(a), to_jsonb(g), p_evidence
    );

    UPDATE cafe_accounting.radacct
    SET acctstoptime = p_logout_at,
        acctterminatecause = 'Admin-Verified-Logout-Recovery'
    WHERE radacctid = a.radacctid
      AND acctstoptime IS NULL;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Accounting closure failed';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM cafe_radius.quota_grants
        WHERE grant_id = g.grant_id
          AND closed_at IS NOT NULL
    ) THEN
        RAISE EXCEPTION 'Grant closure failed';
    END IF;

    SELECT remaining_bytes INTO STRICT actual_remaining
    FROM cafe_core.voucher_quota_status
    WHERE username = u;

    IF actual_remaining IS DISTINCT FROM expected_remaining
       OR NOT EXISTS (
           SELECT 1 FROM cafe_core.vouchers
           WHERE username = u
             AND expires_at = v.expires_at
             AND activated_at = v.activated_at
       )
    THEN
        RAISE EXCEPTION 'Quota or deadline changed';
    END IF;

    RETURN actual_remaining;
END;
$$;


ALTER FUNCTION cafe_recovery.resolve_verified_logout(p_radacctid bigint, p_expected_unique text, p_expected_update timestamp with time zone, p_client_ip inet, p_login_at timestamp with time zone, p_logout_at timestamp with time zone, p_stop_failure_at timestamp with time zone, p_reconnected_at timestamp with time zone, p_observed_at timestamp with time zone, p_evidence jsonb) OWNER TO cafe_recovery_owner;

--
-- Name: run_scan(); Type: FUNCTION; Schema: cafe_recovery; Owner: postgres
--

CREATE FUNCTION cafe_recovery.run_scan() RETURNS TABLE(observed_items bigint, suspicious_items bigint, new_audit_records bigint)
    LANGUAGE sql
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $$

WITH observed AS MATERIALIZED (
    SELECT *
    FROM cafe_recovery.open_items
),
candidates AS MATERIALIZED (
    SELECT *
    FROM observed
    WHERE decision NOT IN (
        'RECENT_SESSION',
        'RECENT_ORPHAN_GRANT',
        'EXPIRED_AWAITING_STOP'
    )
),
inserted AS (
    INSERT INTO cafe_recovery.audit (
        object_type,
        object_id,
        decision,
        snapshot
    )
    SELECT
        c.object_type,
        c.object_id,
        c.decision,
        to_jsonb(c)
    FROM candidates c
    ON CONFLICT DO NOTHING
    RETURNING 1
)
SELECT
    (SELECT count(*) FROM observed),
    (SELECT count(*) FROM candidates),
    (SELECT count(*) FROM inserted);

$$;


ALTER FUNCTION cafe_recovery.run_scan() OWNER TO postgres;

SET default_table_access_method = heap;

--
-- Name: radacct; Type: TABLE; Schema: cafe_accounting; Owner: postgres
--

CREATE TABLE cafe_accounting.radacct (
    radacctid bigint NOT NULL,
    acctsessionid text NOT NULL,
    acctuniqueid text NOT NULL,
    username text,
    realm text,
    nasipaddress inet NOT NULL,
    nasportid text,
    nasporttype text,
    acctstarttime timestamp with time zone,
    acctupdatetime timestamp with time zone,
    acctstoptime timestamp with time zone,
    acctinterval bigint,
    acctsessiontime bigint,
    acctauthentic text,
    connectinfo_start text,
    connectinfo_stop text,
    acctinputoctets bigint,
    acctoutputoctets bigint,
    calledstationid text,
    callingstationid text,
    acctterminatecause text,
    servicetype text,
    framedprotocol text,
    framedipaddress inet,
    framedipv6address inet,
    framedipv6prefix inet,
    framedinterfaceid text,
    delegatedipv6prefix inet,
    class text
);


ALTER TABLE cafe_accounting.radacct OWNER TO postgres;

--
-- Name: radacct_radacctid_seq; Type: SEQUENCE; Schema: cafe_accounting; Owner: postgres
--

CREATE SEQUENCE cafe_accounting.radacct_radacctid_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE cafe_accounting.radacct_radacctid_seq OWNER TO postgres;

--
-- Name: radacct_radacctid_seq; Type: SEQUENCE OWNED BY; Schema: cafe_accounting; Owner: postgres
--

ALTER SEQUENCE cafe_accounting.radacct_radacctid_seq OWNED BY cafe_accounting.radacct.radacctid;


--
-- Name: plans; Type: TABLE; Schema: cafe_core; Owner: postgres
--

CREATE TABLE cafe_core.plans (
    profile text NOT NULL,
    duration_seconds integer NOT NULL,
    upload_bps integer NOT NULL,
    download_bps integer NOT NULL,
    max_sessions integer DEFAULT 1 NOT NULL,
    CONSTRAINT plans_download_bps_check CHECK ((download_bps > 0)),
    CONSTRAINT plans_duration_seconds_check CHECK ((duration_seconds > 0)),
    CONSTRAINT plans_max_sessions_check CHECK ((max_sessions = 1)),
    CONSTRAINT plans_upload_bps_check CHECK ((upload_bps > 0))
);


ALTER TABLE cafe_core.plans OWNER TO postgres;

--
-- Name: vouchers; Type: TABLE; Schema: cafe_core; Owner: postgres
--

CREATE TABLE cafe_core.vouchers (
    voucher_id bigint NOT NULL,
    username text NOT NULL,
    profile text NOT NULL,
    enabled boolean DEFAULT false NOT NULL,
    activated_at timestamp with time zone,
    expires_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    source_capture_id bigint,
    quota_bytes bigint,
    CONSTRAINT vouchers_check CHECK ((((activated_at IS NULL) AND (expires_at IS NULL)) OR ((activated_at IS NOT NULL) AND (expires_at IS NOT NULL) AND (expires_at > activated_at)))),
    CONSTRAINT vouchers_quota_bytes_check CHECK ((quota_bytes > 0)),
    CONSTRAINT vouchers_username_check CHECK ((length(username) > 0))
);


ALTER TABLE cafe_core.vouchers OWNER TO postgres;

--
-- Name: voucher_quota_status; Type: VIEW; Schema: cafe_core; Owner: postgres
--

CREATE VIEW cafe_core.voucher_quota_status WITH (security_barrier='true') AS
 WITH usage AS (
         SELECT radacct.username,
            count(*) AS session_count,
            count(*) FILTER (WHERE (radacct.acctstoptime IS NULL)) AS open_sessions,
            count(*) FILTER (WHERE ((radacct.acctinputoctets IS NULL) OR (radacct.acctoutputoctets IS NULL) OR (radacct.acctinputoctets < 0) OR (radacct.acctoutputoctets < 0))) AS invalid_sessions,
            sum(((radacct.acctinputoctets)::numeric + (radacct.acctoutputoctets)::numeric)) AS used_bytes
           FROM cafe_accounting.radacct
          GROUP BY radacct.username
        )
 SELECT v.username,
    v.profile,
    v.quota_bytes,
    COALESCE(u.used_bytes, (0)::numeric) AS used_bytes,
    COALESCE(u.session_count, (0)::bigint) AS session_count,
    COALESCE(u.open_sessions, (0)::bigint) AS open_sessions,
    COALESCE(u.invalid_sessions, (0)::bigint) AS invalid_sessions,
        CASE
            WHEN (v.quota_bytes IS NULL) THEN NULL::numeric
            WHEN (COALESCE(u.open_sessions, (0)::bigint) > 0) THEN NULL::numeric
            WHEN (COALESCE(u.invalid_sessions, (0)::bigint) > 0) THEN NULL::numeric
            ELSE GREATEST((0)::numeric, ((v.quota_bytes)::numeric - COALESCE(u.used_bytes, (0)::numeric)))
        END AS remaining_bytes
   FROM (cafe_core.vouchers v
     LEFT JOIN usage u ON ((u.username = v.username)));


ALTER TABLE cafe_core.voucher_quota_status OWNER TO postgres;

--
-- Name: voucher_status; Type: VIEW; Schema: cafe_core; Owner: postgres
--

CREATE VIEW cafe_core.voucher_status AS
 SELECT vouchers.voucher_id,
    vouchers.username,
    vouchers.profile,
    vouchers.activated_at,
    vouchers.expires_at,
        CASE
            WHEN (NOT vouchers.enabled) THEN 'DISABLED'::text
            WHEN (vouchers.activated_at IS NULL) THEN 'UNUSED'::text
            WHEN (vouchers.expires_at <= now()) THEN 'EXPIRED'::text
            ELSE 'VALID'::text
        END AS state
   FROM cafe_core.vouchers;


ALTER TABLE cafe_core.voucher_status OWNER TO postgres;

--
-- Name: vouchers_voucher_id_seq; Type: SEQUENCE; Schema: cafe_core; Owner: postgres
--

ALTER TABLE cafe_core.vouchers ALTER COLUMN voucher_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME cafe_core.vouchers_voucher_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: router_snapshots; Type: TABLE; Schema: cafe_migration; Owner: postgres
--

CREATE TABLE cafe_migration.router_snapshots (
    capture_id bigint NOT NULL,
    captured_at timestamp with time zone NOT NULL,
    payload jsonb NOT NULL,
    CONSTRAINT router_snapshots_payload_check CHECK (((jsonb_typeof((payload -> 'vouchers'::text)) = 'array'::text) AND (payload ? 'vouchers'::text))),
    CONSTRAINT router_snapshots_payload_check1 CHECK (((jsonb_typeof((payload -> 'receipts'::text)) = 'array'::text) AND (payload ? 'receipts'::text)))
);


ALTER TABLE cafe_migration.router_snapshots OWNER TO postgres;

--
-- Name: router_snapshots_capture_id_seq; Type: SEQUENCE; Schema: cafe_migration; Owner: postgres
--

ALTER TABLE cafe_migration.router_snapshots ALTER COLUMN capture_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME cafe_migration.router_snapshots_capture_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: voucher_review; Type: TABLE; Schema: cafe_migration; Owner: postgres
--

CREATE TABLE cafe_migration.voucher_review (
    capture_id bigint NOT NULL,
    username text NOT NULL,
    profile text NOT NULL,
    legacy_disabled boolean NOT NULL,
    expiry_marker boolean NOT NULL,
    legacy_deadline timestamp with time zone,
    source_state text NOT NULL,
    receipt_phase text,
    receipt_check text NOT NULL
);


ALTER TABLE cafe_migration.voucher_review OWNER TO postgres;

--
-- Name: batches; Type: TABLE; Schema: cafe_panel; Owner: cafe_panel_owner
--

CREATE TABLE cafe_panel.batches (
    batch_id text NOT NULL,
    profile text NOT NULL,
    quantity integer NOT NULL,
    created_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    CONSTRAINT batches_batch_id_check CHECK ((batch_id ~ '^[0-9a-f]{32}$'::text)),
    CONSTRAINT batches_profile_check CHECK ((profile = ANY (ARRAY['CAFE-1H'::text, 'CAFE-2H'::text, 'CAFE-3H'::text]))),
    CONSTRAINT batches_quantity_check CHECK (((quantity >= 1) AND (quantity <= 20)))
);


ALTER TABLE cafe_panel.batches OWNER TO cafe_panel_owner;

--
-- Name: cards; Type: TABLE; Schema: cafe_panel; Owner: cafe_panel_owner
--

CREATE TABLE cafe_panel.cards (
    batch_id text NOT NULL,
    ordinal integer NOT NULL,
    username text NOT NULL,
    CONSTRAINT cards_ordinal_check CHECK (((ordinal >= 1) AND (ordinal <= 20)))
);


ALTER TABLE cafe_panel.cards OWNER TO cafe_panel_owner;

--
-- Name: admitted_vouchers; Type: TABLE; Schema: cafe_radius; Owner: postgres
--

CREATE TABLE cafe_radius.admitted_vouchers (
    username text NOT NULL,
    admitted_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    CONSTRAINT admitted_vouchers_username_check CHECK ((username ~ '^CF[0-9]{8}$'::text))
);


ALTER TABLE cafe_radius.admitted_vouchers OWNER TO postgres;

--
-- Name: quota_grants; Type: TABLE; Schema: cafe_radius; Owner: postgres
--

CREATE TABLE cafe_radius.quota_grants (
    grant_id uuid NOT NULL,
    username text NOT NULL,
    granted_bytes bigint NOT NULL,
    granted_seconds integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    closed_at timestamp with time zone,
    acctuniqueid text,
    CONSTRAINT quota_grants_check CHECK (((closed_at IS NULL) OR (closed_at >= created_at))),
    CONSTRAINT quota_grants_granted_bytes_check CHECK ((granted_bytes > 0)),
    CONSTRAINT quota_grants_granted_seconds_check CHECK ((granted_seconds > 0))
);


ALTER TABLE cafe_radius.quota_grants OWNER TO postgres;

--
-- Name: live_list; Type: VIEW; Schema: cafe_panel; Owner: postgres
--

CREATE VIEW cafe_panel.live_list WITH (security_barrier='true') AS
 SELECT v.username,
    v.profile,
    (v.enabled)::integer AS enabled,
    v.quota_bytes,
    v.activated_at,
    v.expires_at,
    q.used_bytes,
    q.remaining_bytes,
    q.session_count,
    q.open_sessions,
    q.invalid_sessions,
    g.open_grants,
    g.last_accounting_at,
        CASE
            WHEN ((NOT v.enabled) OR (a.username IS NULL) OR (v.source_capture_id IS NOT NULL)) THEN 'disabled'::text
            WHEN (v.expires_at <= now()) THEN 'ended_time'::text
            WHEN ((v.quota_bytes IS NULL) OR (v.quota_bytes <= 0) OR (q.invalid_sessions > 0)) THEN 'review'::text
            WHEN (q.used_bytes >= (v.quota_bytes)::numeric) THEN 'ended_quota'::text
            WHEN ((q.open_sessions = 1) AND (g.open_grants = 1) AND (v.activated_at IS NOT NULL) AND (v.expires_at > now()) AND (g.last_accounting_at >= (now() - '00:07:00'::interval)) AND (g.last_accounting_at <= now())) THEN 'online'::text
            WHEN ((q.open_sessions > 0) OR (g.open_grants > 0) OR (q.remaining_bytes IS NULL)) THEN 'review'::text
            WHEN ((v.activated_at IS NULL) AND (v.expires_at IS NULL) AND (q.session_count = 0)) THEN 'ready'::text
            WHEN ((v.activated_at IS NOT NULL) AND (v.expires_at > now()) AND (q.remaining_bytes > (0)::numeric)) THEN 'valid'::text
            ELSE 'review'::text
        END AS state
   FROM ((((cafe_panel.cards c
     JOIN cafe_core.vouchers v ON ((v.username = c.username)))
     JOIN cafe_core.voucher_quota_status q ON ((q.username = v.username)))
     LEFT JOIN cafe_radius.admitted_vouchers a ON ((a.username = v.username)))
     LEFT JOIN LATERAL ( SELECT count(*) AS open_grants,
            max(COALESCE(r.acctupdatetime, r.acctstarttime)) FILTER (WHERE ((r.acctstoptime IS NULL) AND (r.acctuniqueid IS NOT NULL))) AS last_accounting_at
           FROM (cafe_radius.quota_grants g_1
             LEFT JOIN cafe_accounting.radacct r ON (((r.acctuniqueid = g_1.acctuniqueid) AND (r.username = g_1.username))))
          WHERE ((g_1.username = v.username) AND (g_1.closed_at IS NULL))) g ON (true));


ALTER TABLE cafe_panel.live_list OWNER TO postgres;

--
-- Name: preview_list; Type: VIEW; Schema: cafe_panel; Owner: postgres
--

CREATE VIEW cafe_panel.preview_list WITH (security_barrier='true') AS
 SELECT v.username,
    v.profile,
    (v.enabled)::integer AS enabled,
    v.quota_bytes,
    v.activated_at,
    v.expires_at,
    q.used_bytes,
    q.open_sessions
   FROM ((cafe_panel.cards c
     JOIN cafe_core.vouchers v USING (username))
     JOIN cafe_core.voucher_quota_status q USING (username));


ALTER TABLE cafe_panel.preview_list OWNER TO postgres;

--
-- Name: credentials; Type: TABLE; Schema: cafe_radius; Owner: postgres
--

CREATE TABLE cafe_radius.credentials (
    username text NOT NULL,
    secret text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT credentials_secret_check CHECK ((length(secret) > 0)),
    CONSTRAINT credentials_username_check CHECK (((username = ANY (ARRAY['CF-CANARY-P35'::text, 'CF-CANARY-P36'::text, 'CF-CANARY-P37'::text])) OR (username ~ '^CF[0-9]{8}$'::text)))
);


ALTER TABLE cafe_radius.credentials OWNER TO postgres;

--
-- Name: radcheck; Type: VIEW; Schema: cafe_radius; Owner: postgres
--

CREATE VIEW cafe_radius.radcheck WITH (security_barrier='true') AS
 SELECT 1 AS id,
    v.username,
    'Cleartext-Password'::text AS attribute,
    c.secret AS value,
    ':='::text AS op
   FROM (cafe_core.vouchers v
     JOIN cafe_radius.credentials c USING (username))
  WHERE (((v.username = ANY (ARRAY['CF-CANARY-P36'::text, 'CF-CANARY-P37'::text])) OR (EXISTS ( SELECT 1
           FROM cafe_radius.admitted_vouchers a
          WHERE (a.username = v.username)))) AND (v.source_capture_id IS NULL) AND v.enabled AND ((v.expires_at IS NULL) OR (v.expires_at > now())));


ALTER TABLE cafe_radius.radcheck OWNER TO postgres;

--
-- Name: radreply; Type: VIEW; Schema: cafe_radius; Owner: postgres
--

CREATE VIEW cafe_radius.radreply WITH (security_barrier='true') AS
 SELECT a.id,
    v.username,
    a.attribute,
        CASE
            WHEN (a.id = 1) THEN (((p.upload_bps)::text || '/'::text) || (p.download_bps)::text)
            ELSE (p.max_sessions)::text
        END AS value,
    ':='::text AS op
   FROM (((cafe_core.vouchers v
     JOIN cafe_core.plans p ON ((p.profile = v.profile)))
     JOIN cafe_radius.credentials c ON ((c.username = v.username)))
     CROSS JOIN ( VALUES (1,'Mikrotik-Rate-Limit'::text), (2,'Port-Limit'::text)) a(id, attribute))
  WHERE (((v.username = ANY (ARRAY['CF-CANARY-P36'::text, 'CF-CANARY-P37'::text])) OR (EXISTS ( SELECT 1
           FROM cafe_radius.admitted_vouchers av
          WHERE (av.username = v.username)))) AND (v.source_capture_id IS NULL) AND v.enabled AND ((v.expires_at IS NULL) OR (v.expires_at > now())));


ALTER TABLE cafe_radius.radreply OWNER TO postgres;

--
-- Name: radusergroup; Type: VIEW; Schema: cafe_radius; Owner: postgres
--

CREATE VIEW cafe_radius.radusergroup AS
 SELECT NULL::text AS username,
    NULL::text AS groupname,
    NULL::integer AS priority
  WHERE false;


ALTER TABLE cafe_radius.radusergroup OWNER TO postgres;

--
-- Name: audit; Type: TABLE; Schema: cafe_recovery; Owner: postgres
--

CREATE TABLE cafe_recovery.audit (
    object_type text NOT NULL,
    object_id text NOT NULL,
    decision text NOT NULL,
    first_seen_at timestamp with time zone DEFAULT now() NOT NULL,
    snapshot jsonb NOT NULL
);


ALTER TABLE cafe_recovery.audit OWNER TO postgres;

--
-- Name: open_items; Type: VIEW; Schema: cafe_recovery; Owner: postgres
--

CREATE VIEW cafe_recovery.open_items AS
 SELECT 'SESSION'::text AS object_type,
    (a.radacctid)::text AS object_id,
    a.username,
    a.radacctid,
    g.grant_id,
    v.expires_at,
    COALESCE(a.acctupdatetime, a.acctstarttime) AS evidence_at,
    g.granted_bytes,
    ((a.acctinputoctets)::numeric + (a.acctoutputoctets)::numeric) AS recorded_bytes,
        CASE
            WHEN (v.username IS NULL) THEN 'UNKNOWN_VOUCHER'::text
            WHEN (g.grant_id IS NULL) THEN 'MISSING_GRANT'::text
            WHEN (g.username IS DISTINCT FROM a.username) THEN 'GRANT_OWNER_MISMATCH'::text
            WHEN (g.closed_at IS NOT NULL) THEN 'INCONSISTENT_GRANT'::text
            WHEN (v.expires_at <= (now() - '00:15:00'::interval)) THEN 'EXPIRED_INCOMPLETE'::text
            WHEN (v.enabled IS NOT TRUE) THEN 'DISABLED_INCOMPLETE'::text
            WHEN (v.expires_at IS NULL) THEN 'UNKNOWN_EXPIRY'::text
            WHEN (COALESCE(a.acctupdatetime, a.acctstarttime) IS NULL) THEN 'UNKNOWN_TIMESTAMP'::text
            WHEN ((a.acctinputoctets IS NULL) OR (a.acctoutputoctets IS NULL) OR (a.acctinputoctets < 0) OR (a.acctoutputoctets < 0)) THEN 'INVALID_COUNTERS'::text
            WHEN (COALESCE(a.acctupdatetime, a.acctstarttime) > now()) THEN 'FUTURE_TIMESTAMP'::text
            WHEN (v.expires_at <= now()) THEN 'EXPIRED_AWAITING_STOP'::text
            WHEN (COALESCE(a.acctupdatetime, a.acctstarttime) < (now() - '00:15:00'::interval)) THEN 'STALE_VALID_HOLD'::text
            ELSE 'RECENT_SESSION'::text
        END AS decision
   FROM ((cafe_accounting.radacct a
     LEFT JOIN cafe_core.vouchers v ON ((v.username = a.username)))
     LEFT JOIN cafe_radius.quota_grants g ON ((g.acctuniqueid = a.acctuniqueid)))
  WHERE (a.acctstoptime IS NULL)
UNION ALL
 SELECT 'GRANT'::text AS object_type,
    (g.grant_id)::text AS object_id,
    g.username,
    NULL::bigint AS radacctid,
    g.grant_id,
    v.expires_at,
    g.created_at AS evidence_at,
    g.granted_bytes,
    NULL::numeric AS recorded_bytes,
        CASE
            WHEN (v.username IS NULL) THEN 'UNKNOWN_VOUCHER'::text
            WHEN (EXISTS ( SELECT 1
               FROM cafe_accounting.radacct a
              WHERE (a.acctuniqueid = g.acctuniqueid))) THEN 'OPEN_GRANT_WITH_CLOSED_ACCOUNTING'::text
            WHEN (v.expires_at <= now()) THEN 'EXPIRED_ORPHAN_GRANT'::text
            WHEN (v.enabled IS NOT TRUE) THEN 'DISABLED_ORPHAN_GRANT'::text
            WHEN (g.created_at IS NULL) THEN 'UNKNOWN_TIMESTAMP'::text
            WHEN (g.created_at > now()) THEN 'FUTURE_TIMESTAMP'::text
            WHEN (g.created_at < (now() - '00:15:00'::interval)) THEN 'STALE_ORPHAN_GRANT'::text
            ELSE 'RECENT_ORPHAN_GRANT'::text
        END AS decision
   FROM (cafe_radius.quota_grants g
     LEFT JOIN cafe_core.vouchers v ON ((v.username = g.username)))
  WHERE ((g.closed_at IS NULL) AND (NOT (EXISTS ( SELECT 1
           FROM cafe_accounting.radacct a
          WHERE ((a.acctuniqueid = g.acctuniqueid) AND (a.acctstoptime IS NULL))))));


ALTER TABLE cafe_recovery.open_items OWNER TO postgres;

--
-- Name: reboot_resolutions; Type: TABLE; Schema: cafe_recovery; Owner: postgres
--

CREATE TABLE cafe_recovery.reboot_resolutions (
    grant_id uuid NOT NULL,
    radacctid bigint NOT NULL,
    username text NOT NULL,
    old_session_id text NOT NULL,
    new_session_id text NOT NULL,
    vpn_reconnected_at timestamp with time zone NOT NULL,
    resolved_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    recorded_bytes numeric NOT NULL,
    accounting_before jsonb NOT NULL,
    grant_before jsonb NOT NULL
);


ALTER TABLE cafe_recovery.reboot_resolutions OWNER TO postgres;

--
-- Name: verified_logout_resolutions; Type: TABLE; Schema: cafe_recovery; Owner: cafe_recovery_owner
--

CREATE TABLE cafe_recovery.verified_logout_resolutions (
    radacctid bigint NOT NULL,
    grant_id uuid NOT NULL,
    username text NOT NULL,
    logout_at timestamp with time zone NOT NULL,
    reconnected_at timestamp with time zone NOT NULL,
    recorded_at timestamp with time zone DEFAULT now() NOT NULL,
    recorded_bytes numeric NOT NULL,
    accounting_before jsonb NOT NULL,
    grant_before jsonb NOT NULL,
    evidence jsonb NOT NULL
);


ALTER TABLE cafe_recovery.verified_logout_resolutions OWNER TO cafe_recovery_owner;

--
-- Name: vpn_reconnect_evidence; Type: TABLE; Schema: cafe_recovery; Owner: postgres
--

CREATE TABLE cafe_recovery.vpn_reconnect_evidence (
    nas_ip inet NOT NULL,
    connected_at timestamp with time zone NOT NULL,
    journal_cursor text NOT NULL,
    CONSTRAINT vpn_reconnect_evidence_nas_ip_check CHECK ((nas_ip = '192.0.2.6'::inet))
);


ALTER TABLE cafe_recovery.vpn_reconnect_evidence OWNER TO postgres;

--
-- Name: radacct radacctid; Type: DEFAULT; Schema: cafe_accounting; Owner: postgres
--

ALTER TABLE ONLY cafe_accounting.radacct ALTER COLUMN radacctid SET DEFAULT nextval('cafe_accounting.radacct_radacctid_seq'::regclass);


--
-- Name: radacct radacct_acctuniqueid_key; Type: CONSTRAINT; Schema: cafe_accounting; Owner: postgres
--

ALTER TABLE ONLY cafe_accounting.radacct
    ADD CONSTRAINT radacct_acctuniqueid_key UNIQUE (acctuniqueid);


--
-- Name: radacct radacct_pkey; Type: CONSTRAINT; Schema: cafe_accounting; Owner: postgres
--

ALTER TABLE ONLY cafe_accounting.radacct
    ADD CONSTRAINT radacct_pkey PRIMARY KEY (radacctid);


--
-- Name: plans plans_pkey; Type: CONSTRAINT; Schema: cafe_core; Owner: postgres
--

ALTER TABLE ONLY cafe_core.plans
    ADD CONSTRAINT plans_pkey PRIMARY KEY (profile);


--
-- Name: vouchers vouchers_pkey; Type: CONSTRAINT; Schema: cafe_core; Owner: postgres
--

ALTER TABLE ONLY cafe_core.vouchers
    ADD CONSTRAINT vouchers_pkey PRIMARY KEY (voucher_id);


--
-- Name: vouchers vouchers_username_key; Type: CONSTRAINT; Schema: cafe_core; Owner: postgres
--

ALTER TABLE ONLY cafe_core.vouchers
    ADD CONSTRAINT vouchers_username_key UNIQUE (username);


--
-- Name: router_snapshots router_snapshots_pkey; Type: CONSTRAINT; Schema: cafe_migration; Owner: postgres
--

ALTER TABLE ONLY cafe_migration.router_snapshots
    ADD CONSTRAINT router_snapshots_pkey PRIMARY KEY (capture_id);


--
-- Name: voucher_review voucher_review_pkey; Type: CONSTRAINT; Schema: cafe_migration; Owner: postgres
--

ALTER TABLE ONLY cafe_migration.voucher_review
    ADD CONSTRAINT voucher_review_pkey PRIMARY KEY (capture_id, username);


--
-- Name: batches batches_pkey; Type: CONSTRAINT; Schema: cafe_panel; Owner: cafe_panel_owner
--

ALTER TABLE ONLY cafe_panel.batches
    ADD CONSTRAINT batches_pkey PRIMARY KEY (batch_id);


--
-- Name: cards cards_pkey; Type: CONSTRAINT; Schema: cafe_panel; Owner: cafe_panel_owner
--

ALTER TABLE ONLY cafe_panel.cards
    ADD CONSTRAINT cards_pkey PRIMARY KEY (batch_id, ordinal);


--
-- Name: cards cards_username_key; Type: CONSTRAINT; Schema: cafe_panel; Owner: cafe_panel_owner
--

ALTER TABLE ONLY cafe_panel.cards
    ADD CONSTRAINT cards_username_key UNIQUE (username);


--
-- Name: admitted_vouchers admitted_vouchers_pkey; Type: CONSTRAINT; Schema: cafe_radius; Owner: postgres
--

ALTER TABLE ONLY cafe_radius.admitted_vouchers
    ADD CONSTRAINT admitted_vouchers_pkey PRIMARY KEY (username);


--
-- Name: credentials credentials_pkey; Type: CONSTRAINT; Schema: cafe_radius; Owner: postgres
--

ALTER TABLE ONLY cafe_radius.credentials
    ADD CONSTRAINT credentials_pkey PRIMARY KEY (username);


--
-- Name: quota_grants quota_grants_pkey; Type: CONSTRAINT; Schema: cafe_radius; Owner: postgres
--

ALTER TABLE ONLY cafe_radius.quota_grants
    ADD CONSTRAINT quota_grants_pkey PRIMARY KEY (grant_id);


--
-- Name: audit audit_pkey; Type: CONSTRAINT; Schema: cafe_recovery; Owner: postgres
--

ALTER TABLE ONLY cafe_recovery.audit
    ADD CONSTRAINT audit_pkey PRIMARY KEY (object_type, object_id, decision);


--
-- Name: reboot_resolutions reboot_resolutions_pkey; Type: CONSTRAINT; Schema: cafe_recovery; Owner: postgres
--

ALTER TABLE ONLY cafe_recovery.reboot_resolutions
    ADD CONSTRAINT reboot_resolutions_pkey PRIMARY KEY (grant_id);


--
-- Name: reboot_resolutions reboot_resolutions_radacctid_key; Type: CONSTRAINT; Schema: cafe_recovery; Owner: postgres
--

ALTER TABLE ONLY cafe_recovery.reboot_resolutions
    ADD CONSTRAINT reboot_resolutions_radacctid_key UNIQUE (radacctid);


--
-- Name: verified_logout_resolutions verified_logout_resolutions_grant_id_key; Type: CONSTRAINT; Schema: cafe_recovery; Owner: cafe_recovery_owner
--

ALTER TABLE ONLY cafe_recovery.verified_logout_resolutions
    ADD CONSTRAINT verified_logout_resolutions_grant_id_key UNIQUE (grant_id);


--
-- Name: verified_logout_resolutions verified_logout_resolutions_pkey; Type: CONSTRAINT; Schema: cafe_recovery; Owner: cafe_recovery_owner
--

ALTER TABLE ONLY cafe_recovery.verified_logout_resolutions
    ADD CONSTRAINT verified_logout_resolutions_pkey PRIMARY KEY (radacctid);


--
-- Name: vpn_reconnect_evidence vpn_reconnect_evidence_journal_cursor_key; Type: CONSTRAINT; Schema: cafe_recovery; Owner: postgres
--

ALTER TABLE ONLY cafe_recovery.vpn_reconnect_evidence
    ADD CONSTRAINT vpn_reconnect_evidence_journal_cursor_key UNIQUE (journal_cursor);


--
-- Name: vpn_reconnect_evidence vpn_reconnect_evidence_pkey; Type: CONSTRAINT; Schema: cafe_recovery; Owner: postgres
--

ALTER TABLE ONLY cafe_recovery.vpn_reconnect_evidence
    ADD CONSTRAINT vpn_reconnect_evidence_pkey PRIMARY KEY (nas_ip, connected_at);


--
-- Name: radacct_active_session_idx; Type: INDEX; Schema: cafe_accounting; Owner: postgres
--

CREATE INDEX radacct_active_session_idx ON cafe_accounting.radacct USING btree (acctuniqueid) WHERE (acctstoptime IS NULL);


--
-- Name: radacct_bulk_close; Type: INDEX; Schema: cafe_accounting; Owner: postgres
--

CREATE INDEX radacct_bulk_close ON cafe_accounting.radacct USING btree (nasipaddress, acctstarttime) WHERE (acctstoptime IS NULL);


--
-- Name: radacct_calss_idx; Type: INDEX; Schema: cafe_accounting; Owner: postgres
--

CREATE INDEX radacct_calss_idx ON cafe_accounting.radacct USING btree (class);


--
-- Name: radacct_start_user_idx; Type: INDEX; Schema: cafe_accounting; Owner: postgres
--

CREATE INDEX radacct_start_user_idx ON cafe_accounting.radacct USING btree (acctstarttime, username);


--
-- Name: vouchers_expiry_idx; Type: INDEX; Schema: cafe_core; Owner: postgres
--

CREATE INDEX vouchers_expiry_idx ON cafe_core.vouchers USING btree (expires_at) WHERE (enabled = true);


--
-- Name: quota_grant_session_unique; Type: INDEX; Schema: cafe_radius; Owner: postgres
--

CREATE UNIQUE INDEX quota_grant_session_unique ON cafe_radius.quota_grants USING btree (acctuniqueid) WHERE (acctuniqueid IS NOT NULL);


--
-- Name: quota_grants_one_open; Type: INDEX; Schema: cafe_radius; Owner: postgres
--

CREATE UNIQUE INDEX quota_grants_one_open ON cafe_radius.quota_grants USING btree (username) WHERE (closed_at IS NULL);


--
-- Name: radacct quota_accounting_p37; Type: TRIGGER; Schema: cafe_accounting; Owner: postgres
--

CREATE TRIGGER quota_accounting_p37 AFTER INSERT OR UPDATE ON cafe_accounting.radacct FOR EACH ROW WHEN ((new.username = 'CF-CANARY-P37'::text)) EXECUTE FUNCTION cafe_radius.bind_accounting_p37();


--
-- Name: radacct quota_accounting_regular; Type: TRIGGER; Schema: cafe_accounting; Owner: postgres
--

CREATE TRIGGER quota_accounting_regular AFTER INSERT OR UPDATE ON cafe_accounting.radacct FOR EACH ROW WHEN ((new.username ~ '^CF[0-9]{8}$'::text)) EXECUTE FUNCTION cafe_radius.bind_accounting_p37();


--
-- Name: radacct quota_counter_guard_p37; Type: TRIGGER; Schema: cafe_accounting; Owner: postgres
--

CREATE TRIGGER quota_counter_guard_p37 BEFORE INSERT OR UPDATE ON cafe_accounting.radacct FOR EACH ROW WHEN ((new.username = 'CF-CANARY-P37'::text)) EXECUTE FUNCTION cafe_radius.protect_p37_counters();


--
-- Name: radacct quota_counter_guard_regular; Type: TRIGGER; Schema: cafe_accounting; Owner: postgres
--

CREATE TRIGGER quota_counter_guard_regular BEFORE INSERT OR UPDATE ON cafe_accounting.radacct FOR EACH ROW WHEN ((new.username ~ '^CF[0-9]{8}$'::text)) EXECUTE FUNCTION cafe_radius.protect_p37_counters();


--
-- Name: vouchers vouchers_profile_fkey; Type: FK CONSTRAINT; Schema: cafe_core; Owner: postgres
--

ALTER TABLE ONLY cafe_core.vouchers
    ADD CONSTRAINT vouchers_profile_fkey FOREIGN KEY (profile) REFERENCES cafe_core.plans(profile);


--
-- Name: vouchers vouchers_source_capture_id_fkey; Type: FK CONSTRAINT; Schema: cafe_core; Owner: postgres
--

ALTER TABLE ONLY cafe_core.vouchers
    ADD CONSTRAINT vouchers_source_capture_id_fkey FOREIGN KEY (source_capture_id) REFERENCES cafe_migration.router_snapshots(capture_id);


--
-- Name: voucher_review voucher_review_capture_id_fkey; Type: FK CONSTRAINT; Schema: cafe_migration; Owner: postgres
--

ALTER TABLE ONLY cafe_migration.voucher_review
    ADD CONSTRAINT voucher_review_capture_id_fkey FOREIGN KEY (capture_id) REFERENCES cafe_migration.router_snapshots(capture_id);


--
-- Name: voucher_review voucher_review_profile_fkey; Type: FK CONSTRAINT; Schema: cafe_migration; Owner: postgres
--

ALTER TABLE ONLY cafe_migration.voucher_review
    ADD CONSTRAINT voucher_review_profile_fkey FOREIGN KEY (profile) REFERENCES cafe_core.plans(profile);


--
-- Name: cards cards_batch_id_fkey; Type: FK CONSTRAINT; Schema: cafe_panel; Owner: cafe_panel_owner
--

ALTER TABLE ONLY cafe_panel.cards
    ADD CONSTRAINT cards_batch_id_fkey FOREIGN KEY (batch_id) REFERENCES cafe_panel.batches(batch_id);


--
-- Name: cards cards_username_fkey; Type: FK CONSTRAINT; Schema: cafe_panel; Owner: cafe_panel_owner
--

ALTER TABLE ONLY cafe_panel.cards
    ADD CONSTRAINT cards_username_fkey FOREIGN KEY (username) REFERENCES cafe_core.vouchers(username);


--
-- Name: admitted_vouchers admitted_vouchers_username_fkey; Type: FK CONSTRAINT; Schema: cafe_radius; Owner: postgres
--

ALTER TABLE ONLY cafe_radius.admitted_vouchers
    ADD CONSTRAINT admitted_vouchers_username_fkey FOREIGN KEY (username) REFERENCES cafe_core.vouchers(username);


--
-- Name: credentials credentials_username_fkey; Type: FK CONSTRAINT; Schema: cafe_radius; Owner: postgres
--

ALTER TABLE ONLY cafe_radius.credentials
    ADD CONSTRAINT credentials_username_fkey FOREIGN KEY (username) REFERENCES cafe_core.vouchers(username) ON DELETE CASCADE;


--
-- Name: quota_grants quota_grants_username_fkey; Type: FK CONSTRAINT; Schema: cafe_radius; Owner: postgres
--

ALTER TABLE ONLY cafe_radius.quota_grants
    ADD CONSTRAINT quota_grants_username_fkey FOREIGN KEY (username) REFERENCES cafe_core.vouchers(username);


--
-- Name: radacct admitted_voucher_accounting; Type: POLICY; Schema: cafe_accounting; Owner: postgres
--

CREATE POLICY admitted_voucher_accounting ON cafe_accounting.radacct TO cafe_radius_service USING ((username IN ( SELECT a.username
   FROM cafe_radius.admitted_vouchers a))) WITH CHECK ((username IN ( SELECT a.username
   FROM cafe_radius.admitted_vouchers a)));


--
-- Name: radacct p36_canary_only; Type: POLICY; Schema: cafe_accounting; Owner: postgres
--

CREATE POLICY p36_canary_only ON cafe_accounting.radacct TO cafe_radius_service USING ((username = 'CF-CANARY-P36'::text)) WITH CHECK ((username = 'CF-CANARY-P36'::text));


--
-- Name: radacct p37_canary_only; Type: POLICY; Schema: cafe_accounting; Owner: postgres
--

CREATE POLICY p37_canary_only ON cafe_accounting.radacct TO cafe_radius_service USING ((username = 'CF-CANARY-P37'::text)) WITH CHECK ((username = 'CF-CANARY-P37'::text));


--
-- Name: radacct; Type: ROW SECURITY; Schema: cafe_accounting; Owner: postgres
--

ALTER TABLE cafe_accounting.radacct ENABLE ROW LEVEL SECURITY;

--
-- Name: radacct recovery_select; Type: POLICY; Schema: cafe_accounting; Owner: postgres
--

CREATE POLICY recovery_select ON cafe_accounting.radacct FOR SELECT TO cafe_recovery_owner USING (((username ~ '^CF[0-9]{8}$'::text) AND (nasipaddress = '192.0.2.6'::inet) AND (username IN ( SELECT a.username
   FROM cafe_radius.admitted_vouchers a))));


--
-- Name: radacct recovery_update; Type: POLICY; Schema: cafe_accounting; Owner: postgres
--

CREATE POLICY recovery_update ON cafe_accounting.radacct FOR UPDATE TO cafe_recovery_owner USING (((acctstoptime IS NULL) AND (username ~ '^CF[0-9]{8}$'::text) AND (nasipaddress = '192.0.2.6'::inet) AND (username IN ( SELECT a.username
   FROM cafe_radius.admitted_vouchers a)))) WITH CHECK (((acctstoptime IS NOT NULL) AND (acctterminatecause = 'Admin-Reboot-Recovery'::text) AND (username ~ '^CF[0-9]{8}$'::text) AND (nasipaddress = '192.0.2.6'::inet) AND (username IN ( SELECT a.username
   FROM cafe_radius.admitted_vouchers a))));


--
-- Name: radacct recovery_verified_logout; Type: POLICY; Schema: cafe_accounting; Owner: postgres
--

CREATE POLICY recovery_verified_logout ON cafe_accounting.radacct FOR UPDATE TO cafe_recovery_owner USING (((acctstoptime IS NULL) AND (username ~ '^CF[0-9]{8}$'::text) AND (nasipaddress = '192.0.2.6'::inet) AND (username IN ( SELECT admitted_vouchers.username
   FROM cafe_radius.admitted_vouchers)))) WITH CHECK (((acctstoptime IS NOT NULL) AND (acctterminatecause = 'Admin-Verified-Logout-Recovery'::text) AND (username ~ '^CF[0-9]{8}$'::text) AND (nasipaddress = '192.0.2.6'::inet) AND (username IN ( SELECT admitted_vouchers.username
   FROM cafe_radius.admitted_vouchers))));


--
-- Name: SCHEMA cafe_accounting; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA cafe_accounting TO cafe_radius_service;
GRANT USAGE ON SCHEMA cafe_accounting TO cafe_recovery_owner;


--
-- Name: SCHEMA cafe_core; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA cafe_core TO cafe_radius_owner;
GRANT USAGE ON SCHEMA cafe_core TO cafe_panel_owner;
GRANT USAGE ON SCHEMA cafe_core TO cafe_panel_issue_owner;
GRANT USAGE ON SCHEMA cafe_core TO cafe_recovery_owner;


--
-- Name: SCHEMA cafe_panel; Type: ACL; Schema: -; Owner: cafe_panel_owner
--

GRANT USAGE ON SCHEMA cafe_panel TO cafe_panel_api;
GRANT USAGE ON SCHEMA cafe_panel TO cafe_panel_preview;
GRANT USAGE ON SCHEMA cafe_panel TO cafe_panel_pilot;
GRANT USAGE ON SCHEMA cafe_panel TO cafe_panel_issue_owner;


--
-- Name: SCHEMA cafe_radius; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA cafe_radius TO cafe_radius_auth;
GRANT USAGE ON SCHEMA cafe_radius TO cafe_radius_owner;
GRANT USAGE ON SCHEMA cafe_radius TO cafe_panel_owner;
GRANT USAGE ON SCHEMA cafe_radius TO cafe_panel_issue_owner;
GRANT USAGE ON SCHEMA cafe_radius TO cafe_recovery_owner;


--
-- Name: SCHEMA cafe_recovery; Type: ACL; Schema: -; Owner: postgres
--

GRANT USAGE ON SCHEMA cafe_recovery TO cafe_recovery_worker;
GRANT USAGE ON SCHEMA cafe_recovery TO cafe_recovery_job;
GRANT USAGE ON SCHEMA cafe_recovery TO cafe_recovery_owner;
GRANT USAGE ON SCHEMA cafe_recovery TO "cafe-nas-audit";


--
-- Name: FUNCTION issue_batch(p_request text, p_profile text, p_qty integer); Type: ACL; Schema: cafe_panel; Owner: cafe_panel_owner
--

REVOKE ALL ON FUNCTION cafe_panel.issue_batch(p_request text, p_profile text, p_qty integer) FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_panel.issue_batch(p_request text, p_profile text, p_qty integer) TO cafe_panel_api;
GRANT ALL ON FUNCTION cafe_panel.issue_batch(p_request text, p_profile text, p_qty integer) TO cafe_panel_pilot;
GRANT ALL ON FUNCTION cafe_panel.issue_batch(p_request text, p_profile text, p_qty integer) TO cafe_panel_issue_owner;


--
-- Name: FUNCTION issue_live_batch(p_request text, p_profile text, p_qty integer); Type: ACL; Schema: cafe_panel; Owner: cafe_panel_issue_owner
--

REVOKE ALL ON FUNCTION cafe_panel.issue_live_batch(p_request text, p_profile text, p_qty integer) FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_panel.issue_live_batch(p_request text, p_profile text, p_qty integer) TO cafe_panel_pilot;


--
-- Name: FUNCTION preview_batch(p_profile text, p_qty integer); Type: ACL; Schema: cafe_panel; Owner: cafe_panel_owner
--

REVOKE ALL ON FUNCTION cafe_panel.preview_batch(p_profile text, p_qty integer) FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_panel.preview_batch(p_profile text, p_qty integer) TO cafe_panel_preview;


--
-- Name: FUNCTION activate_after_auth(p_username text); Type: ACL; Schema: cafe_radius; Owner: cafe_radius_owner
--

REVOKE ALL ON FUNCTION cafe_radius.activate_after_auth(p_username text) FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_radius.activate_after_auth(p_username text) TO cafe_radius_auth;


--
-- Name: FUNCTION bind_accounting_p37(); Type: ACL; Schema: cafe_radius; Owner: cafe_radius_owner
--

REVOKE ALL ON FUNCTION cafe_radius.bind_accounting_p37() FROM PUBLIC;


--
-- Name: FUNCTION protect_p37_counters(); Type: ACL; Schema: cafe_radius; Owner: postgres
--

REVOKE ALL ON FUNCTION cafe_radius.protect_p37_counters() FROM PUBLIC;


--
-- Name: FUNCTION reserve_quota(p_username text); Type: ACL; Schema: cafe_radius; Owner: cafe_radius_owner
--

REVOKE ALL ON FUNCTION cafe_radius.reserve_quota(p_username text) FROM PUBLIC;


--
-- Name: FUNCTION reserve_reply(); Type: ACL; Schema: cafe_radius; Owner: cafe_radius_owner
--

REVOKE ALL ON FUNCTION cafe_radius.reserve_reply() FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_radius.reserve_reply() TO cafe_radius_service;


--
-- Name: FUNCTION reserve_reply(p_username text); Type: ACL; Schema: cafe_radius; Owner: cafe_radius_owner
--

REVOKE ALL ON FUNCTION cafe_radius.reserve_reply(p_username text) FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_radius.reserve_reply(p_username text) TO cafe_radius_service;
GRANT ALL ON FUNCTION cafe_radius.reserve_reply(p_username text) TO cafe_recovery_owner;


--
-- Name: FUNCTION reserve_reply_recovery(p_username text, p_session_id text, p_nas_ip inet); Type: ACL; Schema: cafe_radius; Owner: cafe_recovery_owner
--

REVOKE ALL ON FUNCTION cafe_radius.reserve_reply_recovery(p_username text, p_session_id text, p_nas_ip inet) FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_radius.reserve_reply_recovery(p_username text, p_session_id text, p_nas_ip inet) TO cafe_radius_service;


--
-- Name: FUNCTION logout_candidates(p_include_expired boolean); Type: ACL; Schema: cafe_recovery; Owner: cafe_recovery_owner
--

REVOKE ALL ON FUNCTION cafe_recovery.logout_candidates(p_include_expired boolean) FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_recovery.logout_candidates(p_include_expired boolean) TO "cafe-nas-audit";


--
-- Name: FUNCTION reserve_reply_auto(p_username text, p_session_id text, p_nas_ip inet); Type: ACL; Schema: cafe_recovery; Owner: postgres
--

REVOKE ALL ON FUNCTION cafe_recovery.reserve_reply_auto(p_username text, p_session_id text, p_nas_ip inet) FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_recovery.reserve_reply_auto(p_username text, p_session_id text, p_nas_ip inet) TO cafe_recovery_owner;


--
-- Name: FUNCTION resolve_reboot_session(p_radacctid bigint, p_new_session_id text, p_reconnected_at timestamp with time zone); Type: ACL; Schema: cafe_recovery; Owner: postgres
--

REVOKE ALL ON FUNCTION cafe_recovery.resolve_reboot_session(p_radacctid bigint, p_new_session_id text, p_reconnected_at timestamp with time zone) FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_recovery.resolve_reboot_session(p_radacctid bigint, p_new_session_id text, p_reconnected_at timestamp with time zone) TO cafe_recovery_owner;


--
-- Name: FUNCTION resolve_verified_logout(p_radacctid bigint, p_expected_unique text, p_expected_update timestamp with time zone, p_client_ip inet, p_login_at timestamp with time zone, p_logout_at timestamp with time zone, p_stop_failure_at timestamp with time zone, p_reconnected_at timestamp with time zone, p_observed_at timestamp with time zone, p_evidence jsonb); Type: ACL; Schema: cafe_recovery; Owner: cafe_recovery_owner
--

REVOKE ALL ON FUNCTION cafe_recovery.resolve_verified_logout(p_radacctid bigint, p_expected_unique text, p_expected_update timestamp with time zone, p_client_ip inet, p_login_at timestamp with time zone, p_logout_at timestamp with time zone, p_stop_failure_at timestamp with time zone, p_reconnected_at timestamp with time zone, p_observed_at timestamp with time zone, p_evidence jsonb) FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_recovery.resolve_verified_logout(p_radacctid bigint, p_expected_unique text, p_expected_update timestamp with time zone, p_client_ip inet, p_login_at timestamp with time zone, p_logout_at timestamp with time zone, p_stop_failure_at timestamp with time zone, p_reconnected_at timestamp with time zone, p_observed_at timestamp with time zone, p_evidence jsonb) TO "cafe-nas-audit";


--
-- Name: FUNCTION run_scan(); Type: ACL; Schema: cafe_recovery; Owner: postgres
--

REVOKE ALL ON FUNCTION cafe_recovery.run_scan() FROM PUBLIC;
GRANT ALL ON FUNCTION cafe_recovery.run_scan() TO cafe_recovery_worker;


--
-- Name: TABLE radacct; Type: ACL; Schema: cafe_accounting; Owner: postgres
--

GRANT SELECT,INSERT,UPDATE ON TABLE cafe_accounting.radacct TO cafe_radius_service;
GRANT SELECT ON TABLE cafe_accounting.radacct TO cafe_recovery_owner;


--
-- Name: COLUMN radacct.acctstoptime; Type: ACL; Schema: cafe_accounting; Owner: postgres
--

GRANT UPDATE(acctstoptime) ON TABLE cafe_accounting.radacct TO cafe_recovery_owner;


--
-- Name: COLUMN radacct.acctterminatecause; Type: ACL; Schema: cafe_accounting; Owner: postgres
--

GRANT UPDATE(acctterminatecause) ON TABLE cafe_accounting.radacct TO cafe_recovery_owner;


--
-- Name: SEQUENCE radacct_radacctid_seq; Type: ACL; Schema: cafe_accounting; Owner: postgres
--

GRANT USAGE ON SEQUENCE cafe_accounting.radacct_radacctid_seq TO cafe_radius_service;


--
-- Name: TABLE plans; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT SELECT ON TABLE cafe_core.plans TO cafe_radius_owner;


--
-- Name: TABLE vouchers; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT SELECT ON TABLE cafe_core.vouchers TO cafe_radius_owner;
GRANT SELECT ON TABLE cafe_core.vouchers TO cafe_recovery_owner;


--
-- Name: COLUMN vouchers.voucher_id; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT UPDATE(voucher_id) ON TABLE cafe_core.vouchers TO cafe_recovery_owner;


--
-- Name: COLUMN vouchers.username; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT SELECT(username),INSERT(username),REFERENCES(username) ON TABLE cafe_core.vouchers TO cafe_panel_owner;
GRANT SELECT(username) ON TABLE cafe_core.vouchers TO cafe_panel_issue_owner;


--
-- Name: COLUMN vouchers.profile; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT SELECT(profile),INSERT(profile) ON TABLE cafe_core.vouchers TO cafe_panel_owner;


--
-- Name: COLUMN vouchers.enabled; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT SELECT(enabled),INSERT(enabled) ON TABLE cafe_core.vouchers TO cafe_panel_owner;
GRANT SELECT(enabled),UPDATE(enabled) ON TABLE cafe_core.vouchers TO cafe_panel_issue_owner;


--
-- Name: COLUMN vouchers.activated_at; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT UPDATE(activated_at) ON TABLE cafe_core.vouchers TO cafe_radius_owner;
GRANT SELECT(activated_at) ON TABLE cafe_core.vouchers TO cafe_panel_issue_owner;


--
-- Name: COLUMN vouchers.expires_at; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT UPDATE(expires_at) ON TABLE cafe_core.vouchers TO cafe_radius_owner;
GRANT SELECT(expires_at) ON TABLE cafe_core.vouchers TO cafe_panel_issue_owner;


--
-- Name: COLUMN vouchers.source_capture_id; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT SELECT(source_capture_id) ON TABLE cafe_core.vouchers TO cafe_panel_issue_owner;


--
-- Name: COLUMN vouchers.quota_bytes; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT SELECT(quota_bytes),INSERT(quota_bytes) ON TABLE cafe_core.vouchers TO cafe_panel_owner;


--
-- Name: TABLE voucher_quota_status; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT SELECT ON TABLE cafe_core.voucher_quota_status TO cafe_radius_owner;
GRANT SELECT ON TABLE cafe_core.voucher_quota_status TO cafe_recovery_owner;


--
-- Name: SEQUENCE vouchers_voucher_id_seq; Type: ACL; Schema: cafe_core; Owner: postgres
--

GRANT USAGE ON SEQUENCE cafe_core.vouchers_voucher_id_seq TO cafe_panel_owner;


--
-- Name: TABLE batches; Type: ACL; Schema: cafe_panel; Owner: cafe_panel_owner
--

GRANT SELECT,INSERT ON TABLE cafe_panel.batches TO cafe_panel_issue_owner;


--
-- Name: TABLE cards; Type: ACL; Schema: cafe_panel; Owner: cafe_panel_owner
--

GRANT SELECT ON TABLE cafe_panel.cards TO cafe_panel_issue_owner;


--
-- Name: TABLE admitted_vouchers; Type: ACL; Schema: cafe_radius; Owner: postgres
--

GRANT SELECT ON TABLE cafe_radius.admitted_vouchers TO cafe_radius_owner;
GRANT SELECT ON TABLE cafe_radius.admitted_vouchers TO cafe_radius_service;


--
-- Name: COLUMN admitted_vouchers.username; Type: ACL; Schema: cafe_radius; Owner: postgres
--

GRANT SELECT(username),INSERT(username) ON TABLE cafe_radius.admitted_vouchers TO cafe_panel_issue_owner;
GRANT SELECT(username) ON TABLE cafe_radius.admitted_vouchers TO cafe_recovery_owner;


--
-- Name: TABLE quota_grants; Type: ACL; Schema: cafe_radius; Owner: postgres
--

GRANT SELECT,INSERT,UPDATE ON TABLE cafe_radius.quota_grants TO cafe_radius_owner;
GRANT SELECT ON TABLE cafe_radius.quota_grants TO cafe_recovery_owner;


--
-- Name: COLUMN quota_grants.closed_at; Type: ACL; Schema: cafe_radius; Owner: postgres
--

GRANT UPDATE(closed_at) ON TABLE cafe_radius.quota_grants TO cafe_recovery_owner;


--
-- Name: TABLE live_list; Type: ACL; Schema: cafe_panel; Owner: postgres
--

GRANT SELECT ON TABLE cafe_panel.live_list TO cafe_panel_pilot;


--
-- Name: TABLE preview_list; Type: ACL; Schema: cafe_panel; Owner: postgres
--

GRANT SELECT ON TABLE cafe_panel.preview_list TO cafe_panel_preview;
GRANT SELECT ON TABLE cafe_panel.preview_list TO cafe_panel_pilot;


--
-- Name: COLUMN credentials.username; Type: ACL; Schema: cafe_radius; Owner: postgres
--

GRANT SELECT(username) ON TABLE cafe_radius.credentials TO cafe_radius_owner;
GRANT SELECT(username),INSERT(username) ON TABLE cafe_radius.credentials TO cafe_panel_owner;
GRANT SELECT(username) ON TABLE cafe_radius.credentials TO cafe_recovery_owner;


--
-- Name: COLUMN credentials.secret; Type: ACL; Schema: cafe_radius; Owner: postgres
--

GRANT SELECT(secret),INSERT(secret) ON TABLE cafe_radius.credentials TO cafe_panel_owner;


--
-- Name: TABLE radcheck; Type: ACL; Schema: cafe_radius; Owner: postgres
--

GRANT SELECT ON TABLE cafe_radius.radcheck TO cafe_radius_auth;


--
-- Name: TABLE radreply; Type: ACL; Schema: cafe_radius; Owner: postgres
--

GRANT SELECT ON TABLE cafe_radius.radreply TO cafe_radius_auth;


--
-- Name: TABLE radusergroup; Type: ACL; Schema: cafe_radius; Owner: postgres
--

GRANT SELECT ON TABLE cafe_radius.radusergroup TO cafe_radius_auth;


--
-- Name: TABLE audit; Type: ACL; Schema: cafe_recovery; Owner: postgres
--

GRANT SELECT,INSERT ON TABLE cafe_recovery.audit TO cafe_recovery_worker;


--
-- Name: TABLE open_items; Type: ACL; Schema: cafe_recovery; Owner: postgres
--

GRANT SELECT ON TABLE cafe_recovery.open_items TO cafe_recovery_worker;


--
-- Name: TABLE reboot_resolutions; Type: ACL; Schema: cafe_recovery; Owner: postgres
--

GRANT INSERT ON TABLE cafe_recovery.reboot_resolutions TO cafe_recovery_owner;


--
-- Name: TABLE vpn_reconnect_evidence; Type: ACL; Schema: cafe_recovery; Owner: postgres
--

GRANT INSERT ON TABLE cafe_recovery.vpn_reconnect_evidence TO cafe_recovery_job;
GRANT SELECT ON TABLE cafe_recovery.vpn_reconnect_evidence TO cafe_recovery_owner;


--
-- PostgreSQL database dump complete
--

\unrestrict EYKOlk3NdinSZKnEmN8dnRcsWMgf4DHB4mS8GS1Q9zcIfNaFq1Hpo1tr5EOSaLA
