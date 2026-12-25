-- The tables of your LIVE database as they are today, without any customer data.
-- Get yours with: pg_dump --schema-only --no-owner "$LIVE_DATABASE" > db/live-shape.sql
create table orders (id text primary key, state text not null, session text, payment text, created timestamptz not null default now());
create table deliveries (nr bigint generated always as identity primary key, order_id text not null references orders (id), created timestamptz not null default now());
