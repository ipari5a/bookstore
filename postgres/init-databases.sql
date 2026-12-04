-- Runs once, the first time the Postgres container starts with an empty volume.
-- One Postgres server, but a separate database for each service.
CREATE DATABASE user_db;
CREATE DATABASE order_db;
CREATE DATABASE payment_db;
