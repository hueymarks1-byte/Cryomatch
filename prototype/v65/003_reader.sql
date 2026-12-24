-- Run once as database owner in CryoMatch synthetic Supabase staging only.
-- No password or login is created yet. No customer data or writes.
BEGIN;
CREATE ROLE cryomatch_reader NOLOGIN NOINHERIT;
GRANT USAGE ON SCHEMA cryo_stage TO cryomatch_reader;
GRANT SELECT ON cryo_stage.totals TO cryomatch_reader;
ALTER ROLE cryomatch_reader SET default_transaction_read_only = on;
COMMIT;
SELECT
  has_table_privilege('cryomatch_reader','cryo_stage.totals','SELECT') AS read_totals,
  has_table_privilege('cryomatch_reader','cryo_stage.lead','SELECT') AS read_leads,
  has_table_privilege('cryomatch_reader','cryo_stage.lead','INSERT') AS insert_leads,
  has_function_privilege('cryomatch_reader','cryo_stage.reserve(text,text,text,date)','EXECUTE') AS reserve_lead,
  (SELECT rolcanlogin FROM pg_roles WHERE rolname='cryomatch_reader') AS login_enabled;
