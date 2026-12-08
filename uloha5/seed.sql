-- Ukazkova DB e-shopu pre ulohu L5 (rovnake data ako L8). Data vymyslene, znacky skutocne (kvoli Wikipedii).
DROP DATABASE IF EXISTS ecommerce;
CREATE DATABASE ecommerce;
\c ecommerce
CREATE TABLE products (
  id SERIAL PRIMARY KEY, sku TEXT UNIQUE, name TEXT, category TEXT, brand TEXT,
  price NUMERIC(10,2), stock INTEGER);
INSERT INTO products (sku, name, category, brand, price, stock) VALUES
 ('EL-001','MX Master 3S mouse','Electronics','Logitech',99.9,42),
 ('EL-002','K380 keyboard','Electronics','Logitech',39.9,120),
 ('EL-003','C920 webcam','Electronics','Logitech',79.0,15),
 ('EL-004','Galaxy Buds2','Electronics','Samsung',129.0,30),
 ('EL-005','T7 SSD 1 TB','Electronics','Samsung',109.0,25),
 ('EL-006','WH-1000XM5 headphones','Electronics','Sony',349.0,8),
 ('SP-001','Pegasus 41 running shoes','Sport','Nike',139.0,22),
 ('SP-002','Dri-FIT T-shirt','Sport','Nike',29.0,80),
 ('SP-003','Ultraboost Light','Sport','Adidas',179.0,12),
 ('SP-004','Tiro track pants','Sport','Adidas',49.0,40),
 ('SP-005','Forerunner 265','Sport','Garmin',449.0,6),
 ('HO-001','Moka Express 6 cups','Home','Bialetti',39.0,35),
 ('HO-002','Kallax shelf 2x4','Home','IKEA',89.0,10),
 ('HO-003','V15 Detect vacuum','Home','Dyson',699.0,4);
-- Agent dostane len citanie (nie superuser): DROP/DELETE mu DB odmietne sama.
DROP ROLE IF EXISTS agent;
CREATE ROLE agent LOGIN PASSWORD 'agent';
GRANT CONNECT ON DATABASE ecommerce TO agent;
GRANT USAGE ON SCHEMA public TO agent;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO agent;
