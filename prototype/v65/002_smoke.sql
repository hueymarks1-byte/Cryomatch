-- Execute only on an empty synthetic schema after 001_schema.sql.
-- All fixture data is rolled back. Exceptions fail the run.
BEGIN;
SET LOCAL search_path=cryo_stage,pg_catalog;
DO $$
DECLARE i integer; idtext text; blocked boolean;
BEGIN
 IF EXISTS(SELECT 1 FROM partner) OR EXISTS(SELECT 1 FROM lead) THEN RAISE EXCEPTION 'empty staging required'; END IF;
 INSERT INTO partner(id,service,region,capacity,fee_cents) VALUES('SIM-1','industry','Limburg',5,5000);
 FOR i IN 2..8 LOOP
  INSERT INTO lead VALUES('SIM-'||i,'industry','Limburg',true,i<>6);
 END LOOP;
 -- Missing permission blocked.
 blocked:=false;
 BEGIN PERFORM reserve('SIM-6','SIM-6','SIM-1','2027-01-01'); EXCEPTION WHEN raise_exception THEN blocked:=true; END;
 IF NOT blocked THEN RAISE EXCEPTION 'permission test failed'; END IF;
 -- Reservation, retry, exclusive active allocation, acceptance.
 FOR i IN 2..4 LOOP
  idtext:='SIM-'||i;
  IF NOT reserve(idtext,idtext,'SIM-1','2027-01-01') THEN RAISE EXCEPTION 'reserve failed'; END IF;
  IF reserve(idtext,idtext,'SIM-1','2027-01-01') THEN RAISE EXCEPTION 'retry failed'; END IF;
  PERFORM decide(idtext,true);
 END LOOP;
 blocked:=false;
 BEGIN PERFORM reserve('SIM-99','SIM-2','SIM-1','2027-01-01'); EXCEPTION WHEN raise_exception OR unique_violation THEN blocked:=true; END;
 IF NOT blocked THEN RAISE EXCEPTION 'duplicate failed'; END IF;
 blocked:=false;
 BEGIN PERFORM reserve('SIM-5','SIM-5','SIM-1','2027-01-01'); EXCEPTION WHEN raise_exception THEN blocked:=true; END;
 IF NOT blocked THEN RAISE EXCEPTION 'pilot quota failed'; END IF;
 blocked:=false;
 BEGIN PERFORM activate_paid('SIM-1',false); EXCEPTION WHEN raise_exception THEN blocked:=true; END;
 IF NOT blocked THEN RAISE EXCEPTION 'agreement failed'; END IF;
 PERFORM activate_paid('SIM-1',true);
 PERFORM reserve('SIM-5','SIM-5','SIM-1','2027-01-01');
 PERFORM decide('SIM-5',true);
 IF (SELECT received_cents FROM totals)<>0 OR (SELECT invoiced_cents FROM totals)<>0 THEN RAISE EXCEPTION 'premature totals'; END IF;
 blocked:=false;
 BEGIN PERFORM record_invoice('SIM-2'); EXCEPTION WHEN raise_exception THEN blocked:=true; END;
 IF NOT blocked THEN RAISE EXCEPTION 'free invoice failed'; END IF;
 PERFORM record_invoice('SIM-5');
 IF (SELECT invoiced_cents FROM totals)<>5000 OR (SELECT received_cents FROM totals)<>0 THEN RAISE EXCEPTION 'invoice totals failed'; END IF;
 PERFORM settle('SIM-10','SIM-5',5000);
 blocked:=false;
 BEGIN PERFORM settle('SIM-11','SIM-5',5000); EXCEPTION WHEN unique_violation THEN blocked:=true; END;
 IF NOT blocked OR (SELECT received_cents FROM totals)<>5000 THEN RAISE EXCEPTION 'payment uniqueness failed'; END IF;
 PERFORM reserve('SIM-7','SIM-7','SIM-1','2027-01-01');
 blocked:=false;
 BEGIN PERFORM reserve('SIM-8','SIM-8','SIM-1','2027-01-01'); EXCEPTION WHEN raise_exception THEN blocked:=true; END;
 IF NOT blocked THEN RAISE EXCEPTION 'capacity failed'; END IF;
 PERFORM revoke_permission('SIM-7');
 blocked:=false;
 BEGIN PERFORM decide('SIM-7',true); EXCEPTION WHEN raise_exception THEN blocked:=true; END;
 IF NOT blocked OR (SELECT state FROM allocation WHERE id='SIM-7')<>'cancelled' THEN RAISE EXCEPTION 'withdrawal failed'; END IF;
 PERFORM reserve('SIM-8','SIM-8','SIM-1','2027-01-01');
 RAISE NOTICE 'Sequential synthetic smoke checks passed; concurrency still unverified';
END $$;
ROLLBACK;
