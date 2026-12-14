-- Nivaya: first-party usage stats. Run in the Supabase SQL editor (Dashboard -> SQL Editor -> paste -> Run).
-- Safe to run more than once. Until it is run, the backend skips logging and /admin/stats shows an error.
--
-- One row per venue search (/api/analyze). No IP address, no full user agent, no abstract text, no user id:
-- only when, which country (from Cloudflare's CF-IPCountry header), whether someone was signed in, and the
-- browser family. Admin accounts and known bots/headless browsers are never logged.

create table if not exists public.usage_events (
  id          bigint generated always as identity primary key,
  event       text not null default 'analyze' check (event in ('analyze')),
  country     text check (country ~ '^[A-Z]{2}$'),
  signed_in   boolean not null default false,
  ua_family   text not null default 'Other' check (char_length(ua_family) <= 30),
  ok          boolean not null default true,      -- false when the search failed (e.g. model busy)
  created_at  timestamptz not null default now()
);
create index if not exists usage_events_created on public.usage_events (created_at);

-- RLS on with no policies: only the backend (service key) reads or writes it.
alter table public.usage_events enable row level security;

-- Daily counts for /admin/stats, computed in the database (UTC days). Only the service role may call it.
create or replace function public.admin_usage_stats(since timestamptz)
returns jsonb
language sql
stable
set search_path = public
as $$
  select jsonb_build_object(
    'searches', coalesce((
      select jsonb_agg(jsonb_build_object('day', day, 'n', n) order by day)
      from (select (created_at at time zone 'utc')::date as day, count(*) as n
              from usage_events where event = 'analyze' and created_at >= since group by 1) s), '[]'::jsonb),
    'signups', coalesce((
      select jsonb_agg(jsonb_build_object('day', day, 'n', n) order by day)
      from (select (created_at at time zone 'utc')::date as day, count(*) as n
              from profiles where not is_admin and created_at >= since group by 1) s), '[]'::jsonb),
    'reports', coalesce((
      select jsonb_agg(jsonb_build_object('day', day, 'n', n) order by day)
      from (select (created_at at time zone 'utc')::date as day, count(*) as n
              from outcome_reports where created_at >= since group by 1) s), '[]'::jsonb),
    'countries', coalesce((
      select jsonb_agg(jsonb_build_object('country', country, 'n', n) order by n desc, country nulls last)
      from (select country, count(*) as n
              from usage_events where event = 'analyze' and created_at >= since
             group by country order by n desc, country nulls last limit 10) c), '[]'::jsonb)
  );
$$;
revoke all on function public.admin_usage_stats(timestamptz) from public, anon, authenticated;
grant execute on function public.admin_usage_stats(timestamptz) to service_role;
