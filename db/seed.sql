-- RepairIQ Seed Data
-- The 10 shops and their locations are real (OpenStreetMap). Technicians, customers, prices and the whole
-- repair history are DEMO DATA generated for this project and say nothing about the real businesses.
-- Matches all API, analytics, and E2E test expectations.

BEGIN;

-- 1. 10 Locations (Bengaluru)
INSERT INTO locations (city, area, pincode, state) VALUES
('Bengaluru', 'Koramangala',     '560034', 'Karnataka'),
('Bengaluru', 'Indiranagar',     '560038', 'Karnataka'),
('Bengaluru', 'Jayanagar',       '560041', 'Karnataka'),
('Bengaluru', 'HSR Layout',      '560102', 'Karnataka'),
('Bengaluru', 'Whitefield',      '560066', 'Karnataka'),
('Bengaluru', 'BTM Layout',      '560076', 'Karnataka'),
('Bengaluru', 'Malleshwaram',    '560003', 'Karnataka'),
('Bengaluru', 'Electronic City', '560100', 'Karnataka'),
('Bengaluru', 'Marathahalli',    '560037', 'Karnataka'),
('Bengaluru', 'Rajajinagar',     '560010', 'Karnataka');

-- 2. 12 Device Models (6 Smartphones + 6 Laptops)
INSERT INTO device_models (category, brand, model_name, release_year) VALUES
('Smartphone', 'Samsung', 'Galaxy S23',      2023), -- id 1
('Smartphone', 'Apple',   'iPhone 13',       2021), -- id 2
('Smartphone', 'OnePlus', '11R 5G',          2023), -- id 3
('Smartphone', 'Google',  'Pixel 7a',        2023), -- id 4
('Smartphone', 'Xiaomi',  'Redmi Note 12',   2023), -- id 5
('Smartphone', 'Apple',   'iPhone 14',       2022), -- id 6
('Laptop',     'Apple',   'MacBook Air M2',  2022), -- id 7
('Laptop',     'Dell',    'XPS 13 9315',     2022), -- id 8
('Laptop',     'Lenovo',  'ThinkPad X1 C10', 2022), -- id 9
('Laptop',     'HP',      'Pavilion 15',     2023), -- id 10
('Laptop',     'ASUS',    'ROG Zephyrus G14',2023), -- id 11
('Laptop',     'Acer',    'Swift Go 14',     2023); -- id 12

-- 3. 18 Faults across 9 categories (fault_id 5 = Cracked screen)
INSERT INTO faults (fault_category, fault_name, description) VALUES
('Battery',     'Battery drains fast',      'Rapid battery discharge or sudden shutdowns under normal load'),     -- 1
('Battery',     'Swollen battery',          'Physical battery swelling pushing against screen or back panel'),    -- 2
('Charging',    'Loose charging port',      'Intermittent charging or cable fails to lock into USB-C/Lightning'), -- 3
('Charging',    'Not charging at all',      'No power draw or charging indicator when plugged in'),               -- 4
('Display',     'Cracked screen',           'Shattered front glass or damaged OLED/LCD display panel'),           -- 5
('Display',     'Display flickering',       'Screen flickers, shows vertical lines, or blacks out intermittently'),-- 6
('Camera',      'Blurry rear camera',       'Main camera fails to focus or OIS module vibrates'),                -- 7
('Camera',      'Camera lens cracked',      'Protective camera glass cracked or dust inside lens'),               -- 8
('Speaker',     'Distorted speaker audio',  'Crackling, low volume, or muffled sound from main speaker'),         -- 9
('Speaker',     'Earpiece no sound',        'No call audio through top earpiece speaker'),                        -- 10
('Microphone',  'Microphone not picking up','Other party cannot hear voice on calls or recordings'),             -- 11
('Microphone',  'Muffled mic audio',        'Background static or heavily attenuated microphone input'),          -- 12
('Buttons',     'Power button stuck',       'Power key unresponsive, jammed, or triggers boot loops'),           -- 13
('Buttons',     'Keyboard key failure',     'One or more laptop keys unresponsive or repeating'),                 -- 14
('Motherboard', 'Liquid damage',            'Spill corrosion causing shorts or failure to power on'),             -- 15
('Motherboard', 'No power / dead board',    'Device completely unresponsive; motherboard IC fault'),              -- 16
('Software',    'Boot loop / OS crash',     'Device stuck on logo screen or failing OS boot'),                    -- 17
('Software',    'Thermal throttling',       'Excessive overheating due to dried thermal paste or firmware bug');  -- 18

-- 4. 57 Spare Parts (mix of model-specific and universal)
INSERT INTO parts (part_name, part_category, device_model_id, supplier_name, list_price) VALUES
-- Galaxy S23 (1)
('Galaxy S23 AMOLED Display Assembly',     'Display',     1,    'Samsung Genuine Spares', 9500.00),
('Galaxy S23 Li-Ion Battery 3900mAh',      'Battery',     1,    'Samsung Genuine Spares', 2200.00),
('Galaxy S23 USB-C Charging Flex',         'Charging',    1,    'MobileParts India',      1100.00),
('Galaxy S23 Rear Camera Module',          'Camera',      1,    'Samsung Genuine Spares', 4200.00),
('Galaxy S23 Loudspeaker Module',          'Speaker',     1,    'MobileParts India',       850.00),
-- iPhone 13 (2)
('iPhone 13 Super Retina OLED Panel',      'Display',     2,    'Apple Authorized Parts', 11500.00),
('iPhone 13 Replacement Battery 3227mAh',  'Battery',     2,    'iSpares Bengaluru',       2800.00),
('iPhone 13 Lightning Port Flex',          'Charging',    2,    'iSpares Bengaluru',       1500.00),
('iPhone 13 Dual Camera Assembly',         'Camera',      2,    'Apple Authorized Parts',  5600.00),
('iPhone 13 Earpiece & Sensor Flex',       'Speaker',     2,    'iSpares Bengaluru',       1400.00),
-- OnePlus 11R (3)
('OnePlus 11R Fluid AMOLED Screen',        'Display',     3,    'OnePlus Service Supply',  7800.00),
('OnePlus 11R 5000mAh Dual-Cell Battery',  'Battery',     3,    'OnePlus Service Supply',  2100.00),
('OnePlus 11R SuperVOOC Charging Board',   'Charging',    3,    'MobileParts India',       1250.00),
('OnePlus 11R 50MP Camera Sensor',         'Camera',      3,    'OnePlus Service Supply',  3400.00),
-- Pixel 7a (4)
('Pixel 7a OLED Display Kit',              'Display',     4,    'iFixit Supply',           7200.00),
('Pixel 7a Replacement Battery',           'Battery',     4,    'iFixit Supply',           2300.00),
('Pixel 7a USB-C Port Daughterboard',      'Charging',    4,    'MobileParts India',       1150.00),
('Pixel 7a Rear Camera Bar Glass',         'Camera',      4,    'MobileParts India',        650.00),
-- Redmi Note 12 (5)
('Redmi Note 12 AMOLED Display',           'Display',     5,    'Mi Parts Hub',            3600.00),
('Redmi Note 12 5000mAh Battery',          'Battery',     5,    'Mi Parts Hub',            1200.00),
('Redmi Note 12 Sub-Board Charging Port',  'Charging',    5,    'Mi Parts Hub',             650.00),
('Redmi Note 12 Power Button Flex',        'Buttons',     5,    'MobileParts India',        350.00),
-- iPhone 14 (6)
('iPhone 14 OLED Display Assembly',        'Display',     6,    'Apple Authorized Parts', 12900.00),
('iPhone 14 Battery 3279mAh',              'Battery',     6,    'iSpares Bengaluru',       3100.00),
('iPhone 14 Lightning Dock Flex',          'Charging',    6,    'iSpares Bengaluru',       1650.00),
('iPhone 14 Main Camera Module',           'Camera',      6,    'Apple Authorized Parts',  6100.00),
-- MacBook Air M2 (7)
('MacBook Air M2 Liquid Retina Display',   'Display',     7,    'Apple Authorized Parts', 26500.00),
('MacBook Air M2 A2681 Battery Pack',      'Battery',     7,    'iSpares Bengaluru',       7200.00),
('MacBook Air M2 MagSafe 3 Board',         'Charging',    7,    'iSpares Bengaluru',       3200.00),
('MacBook Air M2 Backlit Keyboard',        'Buttons',     7,    'LaptopZone Spares',       4800.00),
-- Dell XPS 13 (8)
('Dell XPS 13 9315 FHD+ LCD Panel',        'Display',     8,    'Dell Parts Direct',      14500.00),
('Dell XPS 13 51Wh 3-Cell Battery',        'Battery',     8,    'Dell Parts Direct',       5200.00),
('Dell XPS 13 Palmrest Keyboard Assembly', 'Buttons',     8,    'LaptopZone Spares',       4100.00),
('Dell XPS 13 Cooling Fan Assembly',       'Motherboard', 8,    'LaptopZone Spares',       1800.00),
-- Lenovo ThinkPad X1 C10 (9)
('ThinkPad X1 C10 14-inch IPS Panel',      'Display',     9,    'Lenovo Genuine Parts',   15200.00),
('ThinkPad X1 C10 57Wh Battery',           'Battery',     9,    'Lenovo Genuine Parts',    5600.00),
('ThinkPad X1 C10 TrackPoint Keyboard',    'Buttons',     9,    'LaptopZone Spares',       4600.00),
('ThinkPad X1 C10 Dual Heatpipe Fan',      'Motherboard', 9,    'LaptopZone Spares',       2100.00),
-- HP Pavilion 15 (10)
('HP Pavilion 15 15.6" IPS Screen',        'Display',    10,    'HP Service Spares',       6800.00),
('HP Pavilion 15 HT03XL Battery',          'Battery',    10,    'HP Service Spares',       3400.00),
('HP Pavilion 15 DC Power Jack Cable',     'Charging',   10,    'LaptopZone Spares',        750.00),
('HP Pavilion 15 Keyboard Module',         'Buttons',    10,    'LaptopZone Spares',       1950.00),
-- ASUS ROG Zephyrus G14 (11)
('ROG Zephyrus G14 QHD 165Hz Panel',       'Display',    11,    'ASUS Parts India',       16800.00),
('ROG Zephyrus G14 76Wh Battery',          'Battery',    11,    'ASUS Parts India',        5900.00),
('ROG Zephyrus G14 Liquid Metal Fan Kit',  'Motherboard',11,    'LaptopZone Spares',       2900.00),
('ROG Zephyrus G14 RGB Keyboard',          'Buttons',    11,    'ASUS Parts India',        4400.00),
-- Acer Swift Go 14 (12)
('Acer Swift Go 14 OLED Panel',            'Display',    12,    'Acer Spares Hub',        11200.00),
('Acer Swift Go 14 65Wh Battery',          'Battery',    12,    'Acer Spares Hub',         3900.00),
('Acer Swift Go 14 USB-C Power IC',        'Charging',   12,    'LaptopZone Spares',       1400.00),
('Acer Swift Go 14 Keyboard Deck',         'Buttons',    12,    'LaptopZone Spares',       2600.00),
-- Universal parts (device_model_id IS NULL) -> total 50 + 7 = 57 parts
('Universal MEMS Microphone Module',       'Microphone', NULL,  'Generic MicroTech',        450.00),
('SMD Power Management IC (PMIC)',         'Motherboard',NULL,  'ChipSet Distributors',    1600.00),
('Ultrasonic PCB Cleaning & Flux Kit',     'Motherboard',NULL,  'ChemTronix',               550.00),
('Thermal Paste Arctic MX-4 (Application)','Motherboard',NULL,  'CoolTech Supplies',        400.00),
('Universal Micro-Speaker Driver',         'Speaker',    NULL,  'Generic MicroTech',        600.00),
('Micro-Soldering Jumper & BGA Reball Kit','Motherboard',NULL,  'ChipSet Distributors',     900.00),
('Universal Tactile Power Switch',         'Buttons',    NULL,  'Generic MicroTech',        250.00);

-- 5. 10 Real Bengaluru Repair Shops (verified on OpenStreetMap; all password: 'demo123')
INSERT INTO repairers (shop_name, technician_name, phone, email, password_hash, specialization, experience_years, location_id) VALUES
('iFix India (Koramangala)',             'Arjun Menon',    '9845011101', 'fixit@demo.com',     crypt('demo123', gen_salt('bf')), 'Both',       8, 1), -- 1 (Koramangala)
('iConnect Care Technology',             'Karthik Rao',    '9845011102', 'medic@demo.com',     crypt('demo123', gen_salt('bf')), 'Smartphone', 6, 2), -- 2 (Indiranagar)
('Fixxo',                                'Sneha Kulkarni', '9845011103', 'techcare@demo.com',  crypt('demo123', gen_salt('bf')), 'Both',       7, 1), -- 3 (Koramangala)
('Techmax Solutions (Dell Service Centre)','Vikram Desai',  '9845011104', 'lapcare@demo.com',   crypt('demo123', gen_salt('bf')), 'Laptop',     9, 3), -- 4 (Jayanagar)
('F1 Info Solutions & Services',         'Rohan Nair',     '9845011105', 'circuit@demo.com',   crypt('demo123', gen_salt('bf')), 'Both',      10, 4), -- 5 (HSR Layout)
('Gadjoy Repair Services',               'Meera Iyer',     '9845011106', 'quick@demo.com',     crypt('demo123', gen_salt('bf')), 'Smartphone', 5, 5), -- 6 (Whitefield)
('Smart Mac Care',                       'Siddharth Joshi','9845011107', 'bytefix@demo.com',   crypt('demo123', gen_salt('bf')), 'Laptop',     6, 6), -- 7 (BTM Layout)
('Sankalpa Electronics',                 'Deepak Verma',   '9845011108', 'craft@demo.com',     crypt('demo123', gen_salt('bf')), 'Smartphone', 4, 7), -- 8 (Malleshwaram)
('ServiceMyMobile.com',                  'Ananya Bhat',    '9845011109', 'coreboard@demo.com', crypt('demo123', gen_salt('bf')), 'Both',       7, 8), -- 9 (Electronic City)
('Asus Laptop & Mobile Repair',          'Pranav Shetty',  '9845011110', 'novalap@demo.com',   crypt('demo123', gen_salt('bf')), 'Laptop',     5, 9); -- 10 (Marathahalli)

-- 6. 15 Customers (customer@demo.com = id 1, password 'demo123')
INSERT INTO customers (name, phone, email, password_hash, location_id) VALUES
('Aarav Sharma',    '9900112201', 'customer@demo.com', crypt('demo123', gen_salt('bf')), 1),
('Diya Patel',      '9900112202', 'diya@demo.com',     crypt('demo123', gen_salt('bf')), 2),
('Kabir Singh',     '9900112203', 'kabir@demo.com',    crypt('demo123', gen_salt('bf')), 3),
('Nisha Hegde',     '9900112204', 'nisha@demo.com',    crypt('demo123', gen_salt('bf')), 4),
('Rahul Kamath',    '9900112205', 'rahul@demo.com',    crypt('demo123', gen_salt('bf')), 5),
('Pooja Gowda',     '9900112206', 'pooja@demo.com',    crypt('demo123', gen_salt('bf')), 6),
('Varun Reddy',     '9900112207', 'varun@demo.com',    crypt('demo123', gen_salt('bf')), 7),
('Tanvi Kulkarni',  '9900112208', 'tanvi@demo.com',    crypt('demo123', gen_salt('bf')), 8),
('Ishaan Menon',    '9900112209', 'ishaan@demo.com',   crypt('demo123', gen_salt('bf')), 9),
('Riya Chatterjee', '9900112210', 'riya@demo.com',     crypt('demo123', gen_salt('bf')), 10),
('Aditya Kumar',    '9900112211', 'aditya@demo.com',   crypt('demo123', gen_salt('bf')), 1),
('Kavya Rao',       '9900112212', 'kavya@demo.com',    crypt('demo123', gen_salt('bf')), 2),
('Nikhil Joshi',    '9900112213', 'nikhil@demo.com',   crypt('demo123', gen_salt('bf')), 3),
('Shruti Shenoy',   '9900112214', 'shruti@demo.com',   crypt('demo123', gen_salt('bf')), 4),
('Manish Gupta',    '9900112215', 'manish@demo.com',   crypt('demo123', gen_salt('bf')), 5);

-- 7. Seed initial high inventory across all repairers so historical repair inserts can deduct parts via triggers
INSERT INTO inventory (repairer_id, part_id, quantity)
SELECT r.repairer_id, p.part_id, 500
FROM repairers r
CROSS JOIN parts p
LEFT JOIN device_models dm ON dm.device_model_id = p.device_model_id
WHERE r.specialization = 'Both'
   OR dm.category IS NULL
   OR dm.category = r.specialization;

-- 8. Generate realistic historical completed repairs (~205 repairs across all 10 repairers)
--    Notice we deliberately leave (device_model_id=12, fault_id=13) unused so at least one pair has no history.
DO $$
DECLARE
    v_idx        INT;
    v_cust_id    INT;
    v_rep_id     INT;
    v_spec       VARCHAR(20);
    v_model_id   INT;
    v_fault_id   INT;
    v_loc_id     INT;
    v_req_date   DATE;
    v_start_date DATE;
    v_comp_date  DATE;
    v_labour     NUMERIC(10, 2);
    v_est        NUMERIC(10, 2);
    v_result     VARCHAR(30);
    v_pay        VARCHAR(20);
    v_rating     INT;
    v_req_id     INT;
    v_diag_id    INT;
    v_repair_id  INT;
    v_part_id    INT;
    v_part_price NUMERIC(10, 2);
    v_part_cat   VARCHAR(50);
    v_fault_cat  VARCHAR(50);
    v_fault_name VARCHAR(100);
    v_fault_desc TEXT;
    v_device     VARCHAR(140);
    -- Weighted repairer assignment list (total 200 items, shop 1 gets 60+, every shop gets >= 10)
    v_rep_pool   INT[] := ARRAY[
        1,1,1,1,1,1,1,1,1,1, 1,1,1,1,1,1,1,1,1,1,
        1,1,1,1,1,1,1,1,1,1, 1,1,1,1,1,1,1,1,1,1,
        1,1,1,1,1,1,1,1,1,1, 1,1,1,1,1,1,1,1,1,1, -- 60 for shop 1
        2,2,2,2,2,2,2,2,2,2, 2,2,2,2,2,2,2,2,     -- 18 for shop 2
        3,3,3,3,3,3,3,3,3,3, 3,3,3,3,3,3,3,3,     -- 18 for shop 3
        4,4,4,4,4,4,4,4,4,4, 4,4,4,4,4,4,         -- 16 for shop 4
        5,5,5,5,5,5,5,5,5,5, 5,5,5,5,5,5,         -- 16 for shop 5
        6,6,6,6,6,6,6,6,6,6, 6,6,6,6,             -- 14 for shop 6
        7,7,7,7,7,7,7,7,7,7, 7,7,7,7,             -- 14 for shop 7
        8,8,8,8,8,8,8,8,8,8, 8,8,8,8,             -- 14 for shop 8
        9,9,9,9,9,9,9,9,9,9, 9,9,9,9, 9,          -- 15 for shop 9
        10,10,10,10,10,10,10,10,10,10, 10,10,10,10,10 -- 15 for shop 10
    ];
    v_phone_faults INT[] := ARRAY[5,5,5,1,1,3,4,6,7,9,11,13,15,17,2,8,10];
    v_lap_faults   INT[] := ARRAY[1,5,14,14,4,6,15,16,18,18,17,3,11,12];
BEGIN
    FOR v_idx IN 1..200 LOOP
        v_rep_id := v_rep_pool[v_idx];
        SELECT specialization INTO v_spec FROM repairers WHERE repairer_id = v_rep_id;
        v_cust_id := ((v_idx - 1) % 15) + 1;
        v_loc_id  := ((v_idx * 3) % 10) + 1;

        -- Ensure strong coverage of Galaxy S23 (1) + Cracked screen (5) and iPhone 13 (2)
        IF v_idx <= 16 AND v_spec IN ('Both', 'Smartphone') THEN
            v_model_id := 1;
            v_fault_id := 5;
        ELSIF v_idx <= 30 AND v_spec IN ('Both', 'Smartphone') THEN
            v_model_id := 2;
            v_fault_id := v_phone_faults[((v_idx - 1) % array_length(v_phone_faults, 1)) + 1];
        ELSIF v_spec = 'Smartphone' THEN
            v_model_id := ((v_idx - 1) % 6) + 1;
            v_fault_id := v_phone_faults[((v_idx - 1) % array_length(v_phone_faults, 1)) + 1];
        ELSIF v_spec = 'Laptop' THEN
            v_model_id := 7 + ((v_idx - 1) % 6);
            v_fault_id := v_lap_faults[((v_idx - 1) % array_length(v_lap_faults, 1)) + 1];
        ELSE
            -- 'Both'
            IF (v_idx % 2) = 0 THEN
                v_model_id := ((v_idx - 1) % 6) + 1;
                v_fault_id := v_phone_faults[((v_idx - 1) % array_length(v_phone_faults, 1)) + 1];
            ELSE
                v_model_id := 7 + ((v_idx - 1) % 6);
                v_fault_id := v_lap_faults[((v_idx - 1) % array_length(v_lap_faults, 1)) + 1];
            END IF;
        END IF;

        -- Never touch (12, 13) so test_estimate_without_history always finds an empty pair
        IF v_model_id = 12 AND v_fault_id = 13 THEN
            v_fault_id := 1;
        END IF;

        -- Dates spread across the past ~10 months
        v_req_date   := CURRENT_DATE - ((v_idx * 37) % 290 + 9);   -- every repair and its feedback ends in the past
        v_start_date := v_req_date + 1;
        v_comp_date  := v_start_date + (v_idx % 5) + 1;

        v_labour := 550 + ((v_idx * 75) % 900);
        v_result := CASE
            WHEN (v_idx % 17) = 0 THEN 'Failed'
            WHEN (v_idx % 9)  = 0 THEN 'Partially Successful'
            ELSE 'Successful'
        END;
        v_pay := CASE WHEN (v_idx % 12) = 0 THEN 'Pending' ELSE 'Paid' END;

        -- Pick the part this fault actually needs. The model's own part wins over a universal one;
        -- if neither exists (e.g. a firmware reflash) the job is labour only.
        SELECT fault_category, fault_name, description INTO v_fault_cat, v_fault_name, v_fault_desc
          FROM faults WHERE fault_id = v_fault_id;
        SELECT brand || ' ' || model_name INTO v_device FROM device_models WHERE device_model_id = v_model_id;
        v_part_id := NULL;
        v_part_price := 0;
        SELECT part_id, list_price INTO v_part_id, v_part_price
          FROM parts
         WHERE (device_model_id = v_model_id OR device_model_id IS NULL)
           AND CASE v_fault_name
                 WHEN 'Liquid damage'        THEN part_name LIKE 'Ultrasonic PCB%'
                 WHEN 'No power / dead board' THEN part_name LIKE 'SMD Power Management%'
                 WHEN 'Boot loop / OS crash' THEN FALSE
                 WHEN 'Thermal throttling'   THEN part_name LIKE 'Thermal Paste%' OR part_name LIKE '%Fan%'
                 WHEN 'Power button stuck'   THEN part_name LIKE '%Power Button%' OR part_name LIKE '%Power Switch'
                 WHEN 'Keyboard key failure' THEN part_name LIKE '%Keyboard%'
                 WHEN 'Earpiece no sound'    THEN part_name LIKE '%Earpiece%' OR part_name LIKE '%Micro-Speaker%'
                 WHEN 'Distorted speaker audio' THEN part_name LIKE '%Loudspeaker%' OR part_name LIKE '%Micro-Speaker%'
                 ELSE part_category = v_fault_cat
               END
         ORDER BY device_model_id NULLS LAST, part_id
         LIMIT 1;
        v_part_price := COALESCE(v_part_price, 0);

        -- Estimates land within a few percent of the final bill, as they do in a real shop
        v_est := ROUND((v_labour + v_part_price) * (1 + ((v_idx % 7) - 3) * 0.015), -1);

        INSERT INTO repair_requests (
            customer_id, device_model_id, reported_fault_id, preferred_location_id,
            selected_repairer_id, device_serial_no, problem_description, request_date, status
        ) VALUES (
            v_cust_id, v_model_id, v_fault_id, v_loc_id,
            v_rep_id, 'HIST-' || lpad(v_idx::text, 4, '0'),
            v_device || ': ' || v_fault_desc || '.',
            v_req_date, 'Repairer Selected'
        ) RETURNING request_id INTO v_req_id;

        INSERT INTO diagnoses (
            request_id, diagnosed_fault_id, estimated_cost, findings, diagnosis_date, customer_decision
        ) VALUES (
            v_req_id, v_fault_id, v_est,
            'Inspection confirmed: ' || lower(v_fault_name) || ' on ' || v_device || '.',
            v_req_date + 1, 'Pending'
        ) RETURNING diagnosis_id INTO v_diag_id;

        UPDATE diagnoses SET customer_decision = 'Approved' WHERE diagnosis_id = v_diag_id;

        INSERT INTO repairs (diagnosis_id, status, start_date, labour_cost)
        VALUES (v_diag_id, 'In Progress', v_start_date, v_labour)
        RETURNING repair_id INTO v_repair_id;

        IF v_part_id IS NOT NULL THEN
            INSERT INTO repair_parts (repair_id, part_id, quantity, unit_cost_at_repair)
            VALUES (v_repair_id, v_part_id, 1, v_part_price);
        END IF;

        UPDATE repairs
           SET status = 'Completed',
               completion_date = v_comp_date,
               payment_status = v_pay,
               repair_result = v_result
         WHERE repair_id = v_repair_id;

        IF v_result = 'Successful' AND (v_idx % 2) = 0 THEN
            INSERT INTO warranties (repair_id, warranty_period_days, start_date, terms)
            VALUES (v_repair_id, 90, v_comp_date, 'Covers replaced component and workmanship');
        END IF;

        IF (v_idx % 4) <> 0 THEN
            v_rating := CASE
                WHEN v_result = 'Failed' THEN 2
                WHEN v_result = 'Partially Successful' THEN 3
                WHEN (v_idx % 3) = 0 THEN 4
                ELSE 5
            END;
            INSERT INTO feedback (repair_id, rating, comments, feedback_date)
            VALUES (v_repair_id, v_rating, 'Completed in ' || (v_comp_date - v_start_date) || ' days.', v_comp_date + 1);
        END IF;
    END LOOP;
END $$;

-- 9. Add a couple of active (non-completed) requests for demo customer & shop 1
INSERT INTO repair_requests (
    customer_id, device_model_id, reported_fault_id, preferred_location_id,
    selected_repairer_id, device_serial_no, problem_description, request_date, status
) VALUES
(1, 2, 1, 1, 1, 'DEMO-IP13-01', 'Battery drains from 80% to 15% in two hours.', CURRENT_DATE - 1, 'Repairer Selected');

-- 10. Reset realistic inventory quantities for all repairers
--     Keep shop 1 well-stocked (>= 5) for Galaxy S23 & universal parts, plus 2 low-stock parts (qty = 2)
DELETE FROM inventory;

INSERT INTO inventory (repairer_id, part_id, quantity)
SELECT r.repairer_id, p.part_id,
       CASE
           WHEN r.repairer_id = 1 AND p.part_id IN (4, 5) THEN 2  -- low stock items (qty <= 2 AND >= 2)
           WHEN p.device_model_id = 1 OR p.device_model_id IS NULL THEN 10
           ELSE 6
       END AS qty
FROM repairers r
CROSS JOIN parts p
LEFT JOIN device_models dm ON dm.device_model_id = p.device_model_id
WHERE r.specialization = 'Both'
   OR dm.category IS NULL
   OR dm.category = r.specialization;

COMMIT;
