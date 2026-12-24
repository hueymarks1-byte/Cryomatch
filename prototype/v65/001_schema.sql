-- V6.5 synthetic staging ONLY; run as migration owner in a fresh test database.
-- Not a production migration. No real records. Do not expose this schema via a Data API.
BEGIN;
CREATE SCHEMA cryo_stage;
REVOKE ALL ON SCHEMA cryo_stage FROM PUBLIC;
SET LOCAL search_path = cryo_stage, pg_catalog;
CREATE TABLE partner (
 id text PRIMARY KEY CHECK(id ~ '^SIM-[0-9]{1,6}$'),
 service text NOT NULL CHECK(service IN ('industry','automotive','rental','equipment')),
 region text NOT NULL CHECK(region IN ('Limburg','Noord-Brabant')),
 capacity integer NOT NULL CHECK(capacity BETWEEN 1 AND 100),
 fee_cents integer NOT NULL CHECK(fee_cents BETWEEN 1 AND 10000000),
 phase text NOT NULL DEFAULT 'pilot' CHECK(phase IN ('pilot','paid','stopped'))
);
CREATE TABLE lead (
 id text PRIMARY KEY CHECK(id ~ '^SIM-[0-9]{1,6}$'),
 service text NOT NULL CHECK(service IN ('industry','automotive','rental','equipment')),
 region text NOT NULL CHECK(region IN ('Limburg','Noord-Brabant')),
 qualified boolean NOT NULL, permission boolean NOT NULL
);
CREATE TABLE allocation (
 id text PRIMARY KEY CHECK(id ~ '^SIM-[0-9]{1,6}$'),
 lead_id text NOT NULL REFERENCES lead(id),
 partner_id text NOT NULL REFERENCES partner(id),
 period date NOT NULL CHECK(EXTRACT(DAY FROM period)=1),
 state text NOT NULL DEFAULT 'reserved' CHECK(state IN ('reserved','accepted','rejected','cancelled')),
 fee_cents integer NOT NULL CHECK(fee_cents BETWEEN 0 AND 10000000)
);
CREATE UNIQUE INDEX one_active ON allocation(lead_id) WHERE state IN ('reserved','accepted');
CREATE INDEX partner_capacity ON allocation(partner_id,period,state);
CREATE TABLE invoice (
 allocation_id text PRIMARY KEY REFERENCES allocation(id),
 amount_cents integer NOT NULL CHECK(amount_cents BETWEEN 1 AND 10000000)
);
CREATE TABLE payment (
 ref text PRIMARY KEY CHECK(ref ~ '^SIM-[0-9]{1,6}$'),
 allocation_id text UNIQUE NOT NULL REFERENCES invoice(allocation_id),
 amount_cents integer NOT NULL CHECK(amount_cents BETWEEN 1 AND 10000000)
);
-- The reference uses owner-invoked functions. All mutations must use reviewed
-- application transactions. No grants to browser/API users are included.
-- Lock order for allocation mutations: lead, partner, allocation.
CREATE FUNCTION reserve(p_id text,p_lead text,p_partner text,p_period date)
RETURNS boolean LANGUAGE plpgsql SET search_path=cryo_stage,pg_catalog AS $$
DECLARE l lead%ROWTYPE; p partner%ROWTYPE; a allocation%ROWTYPE; f integer;
BEGIN
 SELECT * INTO STRICT l FROM lead WHERE id=p_lead FOR UPDATE;
 SELECT * INTO STRICT p FROM partner WHERE id=p_partner FOR UPDATE;
 SELECT * INTO a FROM allocation WHERE id=p_id;
 IF FOUND THEN
  IF (a.lead_id,a.partner_id,a.period) IS DISTINCT FROM (p_lead,p_partner,p_period) THEN
   RAISE EXCEPTION 'conflicting reservation ID';
  END IF;
  RETURN false;
 END IF;
 IF NOT l.qualified OR NOT l.permission OR l.service<>p.service OR l.region<>p.region OR p.phase='stopped' THEN
  RAISE EXCEPTION 'ineligible';
 END IF;
 IF (SELECT count(*) FROM allocation WHERE partner_id=p_partner AND period=p_period AND state IN ('reserved','accepted'))>=p.capacity THEN
  RAISE EXCEPTION 'capacity';
 END IF;
 f:=p.fee_cents;
 IF p.phase='pilot' THEN
  IF (SELECT count(*) FROM allocation WHERE partner_id=p_partner AND fee_cents=0 AND state IN ('reserved','accepted'))>=3 THEN
   RAISE EXCEPTION 'pilot quota';
  END IF;
  f:=0;
 END IF;
 INSERT INTO allocation(id,lead_id,partner_id,period,fee_cents) VALUES(p_id,p_lead,p_partner,p_period,f);
 RETURN true;
END $$;
CREATE FUNCTION decide(p_id text,p_accept boolean)
RETURNS void LANGUAGE plpgsql SET search_path=cryo_stage,pg_catalog AS $$
DECLARE a allocation%ROWTYPE; l lead%ROWTYPE; p partner%ROWTYPE;
BEGIN
 IF p_accept IS NULL THEN RAISE EXCEPTION 'invalid decision'; END IF;
 SELECT * INTO STRICT a FROM allocation WHERE id=p_id;
 SELECT * INTO STRICT l FROM lead WHERE id=a.lead_id FOR UPDATE;
 SELECT * INTO STRICT p FROM partner WHERE id=a.partner_id FOR UPDATE;
 SELECT * INTO STRICT a FROM allocation WHERE id=p_id FOR UPDATE;
 IF a.state<>'reserved' THEN RAISE EXCEPTION 'not reserved'; END IF;
 IF p_accept AND (NOT l.qualified OR NOT l.permission OR p.phase='stopped' OR (a.fee_cents>0 AND p.phase<>'paid')) THEN RAISE EXCEPTION 'ineligible'; END IF;
 UPDATE allocation SET state=CASE WHEN p_accept THEN 'accepted' ELSE 'rejected' END WHERE id=p_id;
END $$;
CREATE FUNCTION revoke_permission(p_lead text)
RETURNS void LANGUAGE plpgsql SET search_path=cryo_stage,pg_catalog AS $$
BEGIN
 PERFORM 1 FROM lead WHERE id=p_lead FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'unknown lead'; END IF;
 UPDATE lead SET permission=false WHERE id=p_lead;
 UPDATE allocation SET state='cancelled' WHERE lead_id=p_lead AND state='reserved';
END $$;
CREATE FUNCTION activate_paid(p_partner text,p_agreement boolean)
RETURNS void LANGUAGE plpgsql SET search_path=cryo_stage,pg_catalog AS $$
DECLARE p partner%ROWTYPE;
BEGIN
 SELECT * INTO STRICT p FROM partner WHERE id=p_partner FOR UPDATE;
 IF p_agreement IS DISTINCT FROM true OR p.phase<>'pilot' OR
 (SELECT count(*) FROM allocation WHERE partner_id=p_partner AND fee_cents=0 AND state='accepted')<>3 THEN
  RAISE EXCEPTION 'explicit paid agreement required after pilot';
 END IF;
 UPDATE partner SET phase='paid' WHERE id=p_partner;
END $$;
CREATE FUNCTION record_invoice(p_id text)
RETURNS void LANGUAGE plpgsql SET search_path=cryo_stage,pg_catalog AS $$
DECLARE a allocation%ROWTYPE;
BEGIN
 SELECT * INTO STRICT a FROM allocation WHERE id=p_id FOR UPDATE;
 IF a.state<>'accepted' OR a.fee_cents<=0 THEN RAISE EXCEPTION 'not billable'; END IF;
 INSERT INTO invoice VALUES(p_id,a.fee_cents);
END $$;
CREATE FUNCTION settle(p_ref text,p_id text,p_amount integer)
RETURNS void LANGUAGE plpgsql SET search_path=cryo_stage,pg_catalog AS $$
DECLARE due integer;
BEGIN
 SELECT amount_cents INTO STRICT due FROM invoice WHERE allocation_id=p_id FOR UPDATE;
 IF p_amount IS DISTINCT FROM due THEN RAISE EXCEPTION 'full settlement required'; END IF;
 INSERT INTO payment VALUES(p_ref,p_id,p_amount);
END $$;
CREATE VIEW totals AS SELECT
 (SELECT coalesce(sum(amount_cents),0) FROM invoice) AS invoiced_cents,
 (SELECT coalesce(sum(amount_cents),0) FROM payment) AS received_cents;
REVOKE ALL ON ALL TABLES IN SCHEMA cryo_stage FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA cryo_stage FROM PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA cryo_stage REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
COMMIT;
