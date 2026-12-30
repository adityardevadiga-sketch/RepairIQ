-- Removes the rows created by the automated tests (serial numbers 'SN-TEST-%' and 'SN-UI-TEST').
-- Deleting repair_parts makes the database trigger return the used parts to the shop's stock.
-- Run:  psql -d repairiq -f cleanup_test_data.sql
BEGIN;
SET LOCAL repairiq.maintenance = 'on';   -- lets this script remove parts of completed test repairs
CREATE TEMP TABLE t AS
    SELECT request_id FROM repair_requests WHERE device_serial_no LIKE 'SN-TEST-%' OR device_serial_no = 'SN-UI-TEST';
CREATE TEMP TABLE tr AS
    SELECT r.repair_id FROM repairs r JOIN diagnoses d ON d.diagnosis_id = r.diagnosis_id WHERE d.request_id IN (SELECT request_id FROM t);

DELETE FROM repair_parts WHERE repair_id IN (SELECT repair_id FROM tr);   -- stock is restored by trigger
DELETE FROM feedback     WHERE repair_id IN (SELECT repair_id FROM tr);
DELETE FROM warranties   WHERE repair_id IN (SELECT repair_id FROM tr);
DELETE FROM repairs      WHERE repair_id IN (SELECT repair_id FROM tr);
DELETE FROM diagnoses    WHERE request_id IN (SELECT request_id FROM t);
DELETE FROM repair_requests WHERE request_id IN (SELECT request_id FROM t);
COMMIT;
