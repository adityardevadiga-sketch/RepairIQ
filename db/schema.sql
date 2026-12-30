-- RepairIQ (Repair History & Service Intelligence Database) Schema
-- PostgreSQL 17+ with pgcrypto

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Locations
CREATE TABLE locations (
    location_id SERIAL PRIMARY KEY,
    city        VARCHAR(60) NOT NULL,
    area        VARCHAR(80) NOT NULL,
    pincode     VARCHAR(10) NOT NULL,
    state       VARCHAR(60) NOT NULL
);

-- 2. Customers
CREATE TABLE customers (
    customer_id   SERIAL PRIMARY KEY,
    name          VARCHAR(100) NOT NULL,
    phone         VARCHAR(15) NOT NULL,
    email         VARCHAR(120) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    location_id   INT NOT NULL REFERENCES locations(location_id),
    registered_on DATE NOT NULL DEFAULT CURRENT_DATE
);

-- 3. Repairers
CREATE TABLE repairers (
    repairer_id      SERIAL PRIMARY KEY,
    shop_name        VARCHAR(100) NOT NULL,
    technician_name  VARCHAR(100) NOT NULL,
    phone            VARCHAR(15) NOT NULL,
    email            VARCHAR(120) NOT NULL UNIQUE,
    password_hash    TEXT NOT NULL,
    specialization   VARCHAR(20) NOT NULL CHECK (specialization IN ('Smartphone', 'Laptop', 'Both')),
    experience_years INT NOT NULL CHECK (experience_years BETWEEN 0 AND 60),
    location_id      INT NOT NULL REFERENCES locations(location_id),
    registered_on    DATE NOT NULL DEFAULT CURRENT_DATE
);

-- 4. Device Models
CREATE TABLE device_models (
    device_model_id SERIAL PRIMARY KEY,
    category        VARCHAR(20) NOT NULL CHECK (category IN ('Smartphone', 'Laptop')),
    brand           VARCHAR(50) NOT NULL,
    model_name      VARCHAR(80) NOT NULL,
    release_year    INT CHECK (release_year BETWEEN 2005 AND 2035)
);

-- 5. Faults
CREATE TABLE faults (
    fault_id       SERIAL PRIMARY KEY,
    fault_category VARCHAR(50) NOT NULL,
    fault_name     VARCHAR(100) NOT NULL,
    description    TEXT
);

-- 6. Parts Catalog (device_model_id NULL = universal part)
CREATE TABLE parts (
    part_id         SERIAL PRIMARY KEY,
    part_name       VARCHAR(120) NOT NULL,
    part_category   VARCHAR(50) NOT NULL,
    device_model_id INT REFERENCES device_models(device_model_id),
    supplier_name   VARCHAR(100) NOT NULL,
    list_price      NUMERIC(10, 2) NOT NULL CHECK (list_price >= 0)
);

-- 7. Shop Inventory
CREATE TABLE inventory (
    repairer_id  INT NOT NULL REFERENCES repairers(repairer_id),
    part_id      INT NOT NULL REFERENCES parts(part_id),
    quantity     INT NOT NULL CONSTRAINT inventory_quantity_check CHECK (quantity >= 0),
    last_updated TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (repairer_id, part_id)
);

-- 8. Repair Requests
CREATE TABLE repair_requests (
    request_id            SERIAL PRIMARY KEY,
    customer_id           INT NOT NULL REFERENCES customers(customer_id),
    device_model_id       INT NOT NULL REFERENCES device_models(device_model_id),
    reported_fault_id     INT NOT NULL REFERENCES faults(fault_id),
    preferred_location_id INT NOT NULL REFERENCES locations(location_id),
    selected_repairer_id  INT REFERENCES repairers(repairer_id),
    device_serial_no      VARCHAR(40),
    problem_description   TEXT NOT NULL,
    request_date          DATE NOT NULL DEFAULT CURRENT_DATE,
    status                VARCHAR(30) NOT NULL DEFAULT 'Submitted'
        CHECK (status IN ('Submitted', 'Repairer Selected', 'Diagnosed', 'Approved', 'Rejected', 'Completed'))
);

-- 9. Diagnoses
CREATE TABLE diagnoses (
    diagnosis_id       SERIAL PRIMARY KEY,
    request_id         INT NOT NULL REFERENCES repair_requests(request_id),
    diagnosed_fault_id INT NOT NULL REFERENCES faults(fault_id),
    estimated_cost     NUMERIC(10, 2) NOT NULL CHECK (estimated_cost >= 0),
    findings           TEXT NOT NULL,
    diagnosis_date     DATE NOT NULL DEFAULT CURRENT_DATE,
    customer_decision  VARCHAR(20) NOT NULL DEFAULT 'Pending'
        CHECK (customer_decision IN ('Pending', 'Approved', 'Rejected'))
);

-- 10. Repairs
CREATE TABLE repairs (
    repair_id       SERIAL PRIMARY KEY,
    diagnosis_id    INT NOT NULL UNIQUE REFERENCES diagnoses(diagnosis_id),
    status          VARCHAR(20) NOT NULL DEFAULT 'In Progress'
        CHECK (status IN ('In Progress', 'Completed')),
    start_date      DATE NOT NULL DEFAULT CURRENT_DATE,
    completion_date DATE,
    labour_cost     NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (labour_cost >= 0),
    total_cost      NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (total_cost >= 0),
    payment_status  VARCHAR(20) NOT NULL DEFAULT 'Pending'
        CHECK (payment_status IN ('Pending', 'Paid')),
    repair_result   VARCHAR(30)
        CHECK (repair_result IN ('Successful', 'Partially Successful', 'Failed')),
    CONSTRAINT chk_completion_after_start CHECK (completion_date IS NULL OR completion_date >= start_date),
    CONSTRAINT chk_completed_has_outcome CHECK (
        status <> 'Completed' OR (completion_date IS NOT NULL AND repair_result IS NOT NULL)
    )
);

-- 11. Repair Parts Used
CREATE TABLE repair_parts (
    repair_id           INT NOT NULL REFERENCES repairs(repair_id),
    part_id             INT NOT NULL REFERENCES parts(part_id),
    quantity            INT NOT NULL CHECK (quantity > 0),
    unit_cost_at_repair NUMERIC(10, 2) NOT NULL CHECK (unit_cost_at_repair >= 0),
    PRIMARY KEY (repair_id, part_id)
);

-- 12. Warranties
CREATE TABLE warranties (
    warranty_id          SERIAL PRIMARY KEY,
    repair_id            INT NOT NULL UNIQUE REFERENCES repairs(repair_id),
    warranty_period_days INT NOT NULL CHECK (warranty_period_days > 0),
    start_date           DATE NOT NULL,
    end_date             DATE GENERATED ALWAYS AS (start_date + warranty_period_days) STORED,
    terms                VARCHAR(500)
);

-- 13. Customer Feedback
CREATE TABLE feedback (
    feedback_id   SERIAL PRIMARY KEY,
    repair_id     INT NOT NULL UNIQUE REFERENCES repairs(repair_id),
    rating        INT NOT NULL CONSTRAINT feedback_rating_check CHECK (rating BETWEEN 1 AND 5),
    comments      VARCHAR(1000),
    feedback_date DATE NOT NULL DEFAULT CURRENT_DATE
);

-- =============================================================================
-- INDEXES (foreign keys and lookup columns used by matching, lists and views)
-- =============================================================================
CREATE INDEX idx_requests_customer     ON repair_requests (customer_id);
CREATE INDEX idx_requests_repairer     ON repair_requests (selected_repairer_id);
CREATE INDEX idx_requests_device_fault ON repair_requests (device_model_id, reported_fault_id);
CREATE INDEX idx_requests_serial       ON repair_requests (device_serial_no) WHERE device_serial_no IS NOT NULL;
CREATE INDEX idx_diagnoses_request     ON diagnoses (request_id);
CREATE INDEX idx_diagnoses_fault       ON diagnoses (diagnosed_fault_id);
CREATE INDEX idx_repairs_status        ON repairs (status);
CREATE INDEX idx_repair_parts_part     ON repair_parts (part_id);
CREATE INDEX idx_inventory_part        ON inventory (part_id);
CREATE INDEX idx_parts_device_model    ON parts (device_model_id);
CREATE INDEX idx_repairers_location    ON repairers (location_id);

-- =============================================================================
-- TRIGGERS & AUTOMATION
-- =============================================================================

-- 1. After inserting a diagnosis, mark request as 'Diagnosed'
CREATE OR REPLACE FUNCTION trg_diagnosis_created() RETURNS TRIGGER AS $$
BEGIN
    UPDATE repair_requests
       SET status = 'Diagnosed'
     WHERE request_id = NEW.request_id;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER after_diagnosis_insert
AFTER INSERT ON diagnoses
FOR EACH ROW EXECUTE FUNCTION trg_diagnosis_created();

-- 2. After updating customer_decision on diagnoses, mirror status on repair_requests
CREATE OR REPLACE FUNCTION trg_diagnosis_decision() RETURNS TRIGGER AS $$
BEGIN
    IF NEW.customer_decision IN ('Approved', 'Rejected') AND NEW.customer_decision IS DISTINCT FROM OLD.customer_decision THEN
        UPDATE repair_requests
           SET status = NEW.customer_decision
         WHERE request_id = NEW.request_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER after_diagnosis_decision
AFTER UPDATE OF customer_decision ON diagnoses
FOR EACH ROW EXECUTE FUNCTION trg_diagnosis_decision();

-- 3. Before inserting a repair, ensure the diagnosis was approved & initialize total_cost
CREATE OR REPLACE FUNCTION trg_repair_before_insert() RETURNS TRIGGER AS $$
DECLARE
    v_decision VARCHAR(20);
BEGIN
    SELECT customer_decision INTO v_decision
      FROM diagnoses
     WHERE diagnosis_id = NEW.diagnosis_id;

    IF v_decision IS DISTINCT FROM 'Approved' THEN
        RAISE EXCEPTION 'This diagnosis has not been approved by the customer' USING ERRCODE = 'P0001';
    END IF;

    NEW.total_cost := COALESCE(NEW.labour_cost, 0);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER before_repair_insert
BEFORE INSERT ON repairs
FOR EACH ROW EXECUTE FUNCTION trg_repair_before_insert();

-- 4. Before updating labour_cost on repairs, keep total_cost in sync
CREATE OR REPLACE FUNCTION trg_repair_before_update() RETURNS TRIGGER AS $$
DECLARE
    v_parts_cost NUMERIC(10, 2);
BEGIN
    IF NEW.labour_cost IS DISTINCT FROM OLD.labour_cost THEN
        SELECT COALESCE(SUM(quantity * unit_cost_at_repair), 0) INTO v_parts_cost
          FROM repair_parts
         WHERE repair_id = NEW.repair_id;
        NEW.total_cost := COALESCE(NEW.labour_cost, 0) + v_parts_cost;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER before_repair_update
BEFORE UPDATE ON repairs
FOR EACH ROW EXECUTE FUNCTION trg_repair_before_update();

-- 5. After completing a repair, mark repair_requests as 'Completed'
CREATE OR REPLACE FUNCTION trg_repair_completed() RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status = 'Completed' AND OLD.status IS DISTINCT FROM 'Completed' THEN
        UPDATE repair_requests rq
           SET status = 'Completed'
          FROM diagnoses dg
         WHERE dg.diagnosis_id = NEW.diagnosis_id
           AND rq.request_id = dg.request_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER after_repair_status_update
AFTER UPDATE OF status ON repairs
FOR EACH ROW EXECUTE FUNCTION trg_repair_completed();

-- 6. Before inserting/updating repair_parts, verify the part fits the device model
CREATE OR REPLACE FUNCTION trg_repair_part_fit_check() RETURNS TRIGGER AS $$
DECLARE
    v_part_model INT;
    v_req_model  INT;
BEGIN
    SELECT device_model_id INTO v_part_model FROM parts WHERE part_id = NEW.part_id;
    SELECT rq.device_model_id INTO v_req_model
      FROM repairs r
      JOIN diagnoses d ON d.diagnosis_id = r.diagnosis_id
      JOIN repair_requests rq ON rq.request_id = d.request_id
     WHERE r.repair_id = NEW.repair_id;

    IF v_part_model IS NOT NULL AND v_part_model <> v_req_model THEN
        RAISE EXCEPTION 'This part does not fit the device model' USING ERRCODE = 'P0001';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER before_repair_part_upsert
BEFORE INSERT OR UPDATE ON repair_parts
FOR EACH ROW EXECUTE FUNCTION trg_repair_part_fit_check();

-- 7. After insert/update/delete on repair_parts, adjust inventory stock and refresh repairs.total_cost
CREATE OR REPLACE FUNCTION trg_repair_parts_sync() RETURNS TRIGGER AS $$
DECLARE
    v_repair_id   INT;
    v_part_id     INT;
    v_delta       INT;
    v_repairer_id INT;
    v_parts_cost  NUMERIC(10, 2);
BEGIN
    IF TG_OP = 'DELETE' THEN
        v_repair_id := OLD.repair_id;
        v_part_id   := OLD.part_id;
        v_delta     := -OLD.quantity; -- negative delta restores stock
    ELSIF TG_OP = 'UPDATE' THEN
        v_repair_id := NEW.repair_id;
        v_part_id   := NEW.part_id;
        v_delta     := NEW.quantity - OLD.quantity;
    ELSE
        v_repair_id := NEW.repair_id;
        v_part_id   := NEW.part_id;
        v_delta     := NEW.quantity;
    END IF;

    SELECT rq.selected_repairer_id INTO v_repairer_id
      FROM repairs r
      JOIN diagnoses d ON d.diagnosis_id = r.diagnosis_id
      JOIN repair_requests rq ON rq.request_id = d.request_id
     WHERE r.repair_id = v_repair_id;

    IF v_delta <> 0 THEN
        UPDATE inventory
           SET quantity = quantity - v_delta,
               last_updated = CURRENT_TIMESTAMP
         WHERE repairer_id = v_repairer_id
           AND part_id = v_part_id;

        IF NOT FOUND AND v_delta > 0 THEN
            RAISE EXCEPTION 'Not enough stock of this part' USING ERRCODE = 'P0001';
        END IF;
    END IF;

    SELECT COALESCE(SUM(quantity * unit_cost_at_repair), 0) INTO v_parts_cost
      FROM repair_parts
     WHERE repair_id = v_repair_id;

    UPDATE repairs
       SET total_cost = labour_cost + v_parts_cost
     WHERE repair_id = v_repair_id;

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER after_repair_parts_sync
AFTER INSERT OR UPDATE OR DELETE ON repair_parts
FOR EACH ROW EXECUTE FUNCTION trg_repair_parts_sync();

-- 8. Immutability guard: once a repair is Completed, disallow direct edits to cost, result, dates, or payment
CREATE OR REPLACE FUNCTION trg_lock_completed_repair() RETURNS TRIGGER AS $$
BEGIN
    IF OLD.status = 'Completed' AND (
        NEW.status IS DISTINCT FROM OLD.status
        OR NEW.diagnosis_id IS DISTINCT FROM OLD.diagnosis_id
        OR NEW.start_date IS DISTINCT FROM OLD.start_date
        OR NEW.completion_date IS DISTINCT FROM OLD.completion_date
        OR NEW.labour_cost IS DISTINCT FROM OLD.labour_cost
        OR (NEW.payment_status IS DISTINCT FROM OLD.payment_status
            AND NOT (OLD.payment_status = 'Pending' AND NEW.payment_status = 'Paid'))  -- collecting a due payment is allowed
        OR NEW.repair_result IS DISTINCT FROM OLD.repair_result
        OR (NEW.total_cost IS DISTINCT FROM OLD.total_cost AND pg_trigger_depth() <= 1)
    ) THEN
        RAISE EXCEPTION 'Completed repairs are immutable and cannot be altered' USING ERRCODE = 'P0001';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER before_completed_repair_lock
BEFORE UPDATE ON repairs
FOR EACH ROW EXECUTE FUNCTION trg_lock_completed_repair();

-- 9. Immutability guard: disallow adding, editing or removing parts after a repair is Completed.
--    Only the test cleanup scripts may bypass it, with: SET LOCAL repairiq.maintenance = 'on'
CREATE OR REPLACE FUNCTION trg_lock_completed_repair_parts() RETURNS TRIGGER AS $$
DECLARE
    v_status VARCHAR(20);
BEGIN
    SELECT status INTO v_status FROM repairs
     WHERE repair_id = CASE WHEN TG_OP = 'DELETE' THEN OLD.repair_id ELSE NEW.repair_id END;
    IF v_status = 'Completed' AND current_setting('repairiq.maintenance', true) IS DISTINCT FROM 'on' THEN
        RAISE EXCEPTION 'Parts cannot be modified after a repair is completed' USING ERRCODE = 'P0001';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER before_completed_repair_parts_lock
BEFORE INSERT OR UPDATE OR DELETE ON repair_parts
FOR EACH ROW EXECUTE FUNCTION trg_lock_completed_repair_parts();

-- =============================================================================
-- ANALYTICAL VIEWS
-- =============================================================================

-- 1. Core completed-repair fact view
CREATE OR REPLACE VIEW repair_facts AS
SELECT
    r.repair_id,
    rq.request_id,
    rq.selected_repairer_id AS repairer_id,
    rq.device_model_id,
    dm.category AS device_category,
    dg.diagnosed_fault_id AS fault_id,
    ft.fault_category,
    r.start_date,
    r.completion_date,
    r.labour_cost,
    r.total_cost,
    GREATEST(0, (r.completion_date - r.start_date))::NUMERIC AS days_taken,
    r.repair_result,
    CASE r.repair_result
        WHEN 'Successful' THEN 1.0
        WHEN 'Partially Successful' THEN 0.5
        ELSE 0.0
    END::NUMERIC AS success_score,
    r.payment_status
FROM repairs r
JOIN diagnoses dg       ON dg.diagnosis_id = r.diagnosis_id
JOIN repair_requests rq ON rq.request_id = dg.request_id
JOIN device_models dm   ON dm.device_model_id = rq.device_model_id
JOIN faults ft          ON ft.fault_id = dg.diagnosed_fault_id
WHERE r.status = 'Completed';

-- 2. Repairer performance view
CREATE OR REPLACE VIEW repairer_performance AS
SELECT
    rp.repairer_id,
    rp.shop_name,
    rp.technician_name,
    l.area,
    l.city,
    COUNT(f.repair_id)::INT AS repairs_completed,
    ROUND(AVG(f.success_score) * 100, 1) AS success_rate_pct,
    ROUND(AVG(f.total_cost), 2) AS avg_total_cost,
    ROUND(AVG(f.days_taken), 1) AS avg_days,
    ROUND(AVG(fb.rating), 2) AS avg_rating
FROM repairers rp
JOIN locations l       ON l.location_id = rp.location_id
LEFT JOIN repair_facts f ON f.repairer_id = rp.repairer_id
LEFT JOIN feedback fb  ON fb.repair_id = f.repair_id
GROUP BY rp.repairer_id, rp.shop_name, rp.technician_name, l.area, l.city;

-- 3. Device & fault statistics view
CREATE OR REPLACE VIEW device_fault_stats AS
SELECT
    f.device_model_id,
    dm.brand,
    dm.model_name,
    f.fault_id,
    ft.fault_name,
    COUNT(*)::INT AS repairs,
    ROUND(AVG(f.total_cost), 2) AS avg_cost,
    ROUND(AVG(f.days_taken), 1) AS avg_days,
    ROUND(AVG(f.success_score) * 100, 1) AS success_rate_pct
FROM repair_facts f
JOIN device_models dm ON dm.device_model_id = f.device_model_id
JOIN faults ft        ON ft.fault_id = f.fault_id
GROUP BY f.device_model_id, dm.brand, dm.model_name, f.fault_id, ft.fault_name;

-- 4. Average repair cost by device & fault category
CREATE OR REPLACE VIEW average_repair_cost AS
SELECT
    f.device_category,
    f.fault_category,
    COUNT(*)::INT AS repairs,
    ROUND(AVG(f.labour_cost), 2) AS avg_labour,
    ROUND(AVG(f.total_cost), 2) AS avg_total,
    ROUND(MIN(f.total_cost), 2) AS min_total,
    ROUND(MAX(f.total_cost), 2) AS max_total
FROM repair_facts f
GROUP BY f.device_category, f.fault_category;

-- 5. Most common failures per device model
CREATE OR REPLACE VIEW common_device_failures AS
SELECT
    f.device_model_id,
    dm.brand,
    dm.model_name,
    ft.fault_name,
    COUNT(*)::INT AS repairs,
    RANK() OVER (PARTITION BY f.device_model_id ORDER BY COUNT(*) DESC)::INT AS failure_rank
FROM repair_facts f
JOIN device_models dm ON dm.device_model_id = f.device_model_id
JOIN faults ft        ON ft.fault_id = f.fault_id
GROUP BY f.device_model_id, dm.brand, dm.model_name, ft.fault_name;

-- 6. Spare part usage & stock across all shops (aggregated separately to avoid cartesian multiplication)
CREATE OR REPLACE VIEW spare_part_usage AS
WITH used AS (
    SELECT
        rp.part_id,
        COALESCE(SUM(rp.quantity), 0)::INT AS units_used,
        COUNT(DISTINCT rp.repair_id)::INT AS repairs_using,
        COALESCE(SUM(rp.quantity * rp.unit_cost_at_repair), 0)::NUMERIC(12, 2) AS parts_revenue
    FROM repair_parts rp
    JOIN repairs r ON r.repair_id = rp.repair_id
    WHERE r.status = 'Completed'
    GROUP BY rp.part_id
),
stock AS (
    SELECT
        i.part_id,
        COALESCE(SUM(i.quantity), 0)::INT AS units_in_stock
    FROM inventory i
    GROUP BY i.part_id
)
SELECT
    p.part_id,
    p.part_name,
    p.part_category,
    COALESCE(u.units_used, 0)::INT AS units_used,
    COALESCE(u.repairs_using, 0)::INT AS repairs_using,
    COALESCE(u.parts_revenue, 0)::NUMERIC(12, 2) AS parts_revenue,
    COALESCE(s.units_in_stock, 0)::INT AS units_in_stock
FROM parts p
LEFT JOIN used u  ON u.part_id = p.part_id
LEFT JOIN stock s ON s.part_id = p.part_id;

-- 7. Anti-gaming & behavioral trust audit view (Bayesian smoothing, bounce-backs, quote drift, anomalies)
CREATE OR REPLACE VIEW repairer_trust_audit AS
WITH fact_enriched AS (
    SELECT
        f.repair_id,
        f.request_id,
        f.repairer_id,
        f.days_taken,
        f.total_cost,
        f.success_score,
        dg.estimated_cost,
        rq.customer_id,
        EXISTS (
            SELECT 1
              FROM repair_requests rq2
              LEFT JOIN diagnoses dg2 ON dg2.request_id = rq2.request_id
             WHERE rq2.request_id <> f.request_id
               AND rq.device_serial_no IS NOT NULL
               AND rq2.device_serial_no = rq.device_serial_no
               AND COALESCE(dg2.diagnosed_fault_id, rq2.reported_fault_id) = f.fault_id
               AND rq2.request_date BETWEEN f.completion_date AND (f.completion_date + 90)
        ) AS is_bounce_back
    FROM repair_facts f
    JOIN diagnoses dg        ON dg.diagnosis_id = (SELECT diagnosis_id FROM repairs WHERE repair_id = f.repair_id)
    JOIN repair_requests rq  ON rq.request_id = f.request_id
),
cust_concentration AS (
    SELECT
        repairer_id,
        MAX(cnt)::NUMERIC AS top_cust_cnt,
        SUM(cnt)::NUMERIC AS total_cust_cnt
    FROM (
        SELECT repairer_id, customer_id, COUNT(*) AS cnt
        FROM fact_enriched
        GROUP BY repairer_id, customer_id
    ) c
    GROUP BY repairer_id
),
agg AS (
    SELECT
        rp.repairer_id,
        rp.shop_name,
        l.area,
        COUNT(fe.repair_id)::INT AS repairs_completed,
        ROUND(AVG(fe.success_score) * 100, 1) AS raw_success_pct,
        ROUND(((COALESCE(SUM(CASE WHEN fe.is_bounce_back THEN 0.0 ELSE fe.success_score END), 0) + 4.0)
               / (COUNT(fe.repair_id) + 5.0)) * 100, 1) AS bayesian_success_pct,
        COUNT(*) FILTER (WHERE fe.is_bounce_back)::INT AS bounce_back_count,
        COALESCE(ROUND(AVG(CASE WHEN fe.estimated_cost > 0
                                THEN ((fe.total_cost - fe.estimated_cost) / fe.estimated_cost) * 100
                                ELSE 0 END), 1), 0.0) AS avg_quote_drift_pct,
        COUNT(*) FILTER (
            WHERE fe.repair_id IS NOT NULL
              AND (fe.days_taken = 0 OR fe.total_cost < 500)
        )::INT AS suspicious_repairs,
        COALESCE(ROUND((cc.top_cust_cnt / NULLIF(cc.total_cust_cnt, 0)) * 100, 1), 0.0) AS repeat_customer_max_pct
    FROM repairers rp
    JOIN locations l ON l.location_id = rp.location_id
    LEFT JOIN fact_enriched fe ON fe.repairer_id = rp.repairer_id
    LEFT JOIN cust_concentration cc ON cc.repairer_id = rp.repairer_id
    GROUP BY rp.repairer_id, rp.shop_name, l.area, cc.top_cust_cnt, cc.total_cust_cnt
)
SELECT
    a.*,
    CASE
        WHEN a.repairs_completed = 0 THEN 'New'
        WHEN a.bounce_back_count >= 2 OR a.suspicious_repairs >= 3 OR a.avg_quote_drift_pct > 25 THEN 'Flagged'
        WHEN a.bounce_back_count >= 1 OR a.suspicious_repairs >= 1 OR a.avg_quote_drift_pct > 15 THEN 'Watch'
        ELSE 'Verified'
    END AS trust_status
FROM agg a;

-- =============================================================================
-- REPAIRER RECOMMENDATION FUNCTION
-- =============================================================================

CREATE OR REPLACE FUNCTION find_repairers(
    p_device_model_id       INT,
    p_fault_id              INT,
    p_preferred_location_id INT
)
RETURNS TABLE (
    repairer_id     INT,
    shop_name       VARCHAR,
    technician_name VARCHAR,
    area            VARCHAR,
    similar_repairs BIGINT,
    success_rate    NUMERIC,
    avg_cost        NUMERIC,
    avg_days        NUMERIC,
    near_preferred  BOOLEAN,
    score           NUMERIC
) AS $$
DECLARE
    v_category VARCHAR(20);
BEGIN
    SELECT category INTO v_category FROM device_models WHERE device_model_id = p_device_model_id;

    RETURN QUERY
    WITH stats AS (
        SELECT
            rp.repairer_id,
            rp.shop_name,
            rp.technician_name,
            l.area,
            COUNT(f.repair_id) AS sim_cnt,
            -- Bayesian-smoothed success rate (prior p0 = 0.80, m = 5) with 90-day serial bounce-back penalty
            ROUND((
                (SUM(
                    CASE
                        WHEN EXISTS (
                            SELECT 1
                              FROM repair_requests rq2
                              LEFT JOIN diagnoses dg2 ON dg2.request_id = rq2.request_id
                             WHERE rq2.request_id <> f.request_id
                               AND rq1.device_serial_no IS NOT NULL
                               AND rq2.device_serial_no = rq1.device_serial_no
                               AND COALESCE(dg2.diagnosed_fault_id, rq2.reported_fault_id) = f.fault_id
                               AND rq2.request_date BETWEEN f.completion_date AND (f.completion_date + 90)
                        ) THEN 0.0
                        ELSE f.success_score
                    END
                ) + 4.0) / (COUNT(f.repair_id) + 5.0)
            )::NUMERIC, 4) AS succ_rate,
            ROUND(AVG(f.total_cost), 2) AS mean_cost,
            ROUND(AVG(f.days_taken), 1) AS mean_days,
            (rp.location_id = p_preferred_location_id) AS is_near
        FROM repairers rp
        JOIN locations l       ON l.location_id = rp.location_id
        JOIN repair_facts f    ON f.repairer_id = rp.repairer_id
        JOIN repair_requests rq1 ON rq1.request_id = f.request_id
        WHERE rp.specialization IN ('Both', v_category)
          AND f.device_model_id = p_device_model_id
          AND f.fault_id = p_fault_id
        GROUP BY rp.repairer_id, rp.shop_name, rp.technician_name, l.area, rp.location_id
    ),
    bounds AS (
        SELECT
            MAX(sim_cnt) AS max_cnt,
            NULLIF(MAX(mean_cost), 0) AS max_cost,
            NULLIF(MAX(mean_days), 0) AS max_days
        FROM stats
    )
    SELECT
        s.repairer_id,
        s.shop_name,
        s.technician_name,
        s.area,
        s.sim_cnt AS similar_repairs,
        s.succ_rate AS success_rate,
        s.mean_cost AS avg_cost,
        s.mean_days AS avg_days,
        s.is_near AS near_preferred,
        ROUND(
            (s.succ_rate * 45.0)
            + (LEAST(1.0, s.sim_cnt::NUMERIC / GREATEST(1, b.max_cnt)) * 25.0)
            + ((1.0 - COALESCE(s.mean_cost / b.max_cost, 0.5)) * 15.0)
            + ((1.0 - COALESCE(s.mean_days / b.max_days, 0.5)) * 10.0)
            + (CASE WHEN s.is_near THEN 5.0 ELSE 0.0 END),
            2
        ) AS score
    FROM stats s
    CROSS JOIN bounds b
    ORDER BY score DESC, s.sim_cnt DESC, s.repairer_id;
END;
$$ LANGUAGE plpgsql STABLE;
