-- Local stand-in for the roles and schemas a Supabase project provides out of the box.
-- Runs once, on first start of an empty data volume (docker-entrypoint-initdb.d).
-- Passwords come from POSTGRES_PASSWORD via the 01 script; nothing secret is stored here.

create role anon nologin noinherit;
create role authenticated nologin noinherit;
create role service_role nologin noinherit bypassrls;
create role authenticator login noinherit;
grant anon, authenticated, service_role to authenticator;
grant anon, authenticated, service_role to postgres;

create role supabase_auth_admin login noinherit createrole;
create role supabase_storage_admin login noinherit createrole;
grant authenticated, anon, service_role to supabase_storage_admin;

create schema if not exists extensions;
create extension if not exists pgcrypto with schema extensions;
create extension if not exists "uuid-ossp" with schema extensions;
grant usage on schema extensions to anon, authenticated, service_role, supabase_auth_admin, supabase_storage_admin;

create schema auth authorization supabase_auth_admin;
grant usage on schema auth to anon, authenticated, service_role, postgres;
alter role supabase_auth_admin set search_path = auth;

create schema storage authorization supabase_storage_admin;
grant usage on schema storage to anon, authenticated, service_role, postgres;
alter role supabase_storage_admin set search_path = storage;

grant create on database postgres to supabase_auth_admin, supabase_storage_admin;

-- Supabase grants table access to the API roles by default; RLS then decides which rows.
grant usage on schema public to anon, authenticated, service_role;
alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
alter default privileges in schema public grant all on sequences to anon, authenticated, service_role;
alter default privileges in schema public grant all on functions to anon, authenticated, service_role;

-- Lets migrations in supabase/migrations reference objects GoTrue and Storage create later.
alter role postgres set search_path = public, extensions;
