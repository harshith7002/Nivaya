-- Nivaya Phase 0 schema. Run once in Supabase: Dashboard → SQL Editor → paste → Run.
--
-- Security model:
--   * Row Level Security is ON for every table and NO policies are defined, so the
--     anon/authenticated roles (the browser's publishable/anon key) can read or write nothing.
--   * The Flask backend uses the service key, which bypasses RLS, and enforces all
--     access rules itself after verifying the user's Supabase JWT.
--   * The browser uses Supabase only for Google sign-in.

-- ---------------------------------------------------------------- profiles
create table if not exists public.profiles (
  id           uuid primary key references auth.users (id) on delete cascade,
  email        text not null,
  username     text unique check (username ~ '^[a-z0-9_]{3,30}$'),
  full_name    text check (char_length(full_name) <= 100),
  avatar_url   text,
  college      text check (char_length(college) <= 150),
  branch       text check (char_length(branch) <= 30),
  grad_year    int  check (grad_year between 1990 and 2100),
  linkedin_url text check (char_length(linkedin_url) <= 300),
  github_url   text check (char_length(github_url) <= 300),
  is_private   boolean not null default false,
  hide_college boolean not null default false,
  hide_rejected boolean not null default false,
  is_admin     boolean not null default false,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

-- ---------------------------------------------------------------- waitlist
create table if not exists public.waitlist (
  id         bigint generated always as identity primary key,
  email      text not null unique check (email = lower(email) and char_length(email) <= 254),
  source     text not null default 'landing',
  created_at timestamptz not null default now()
);

-- ---------------------------------------------------------------- outcome_reports
create table if not exists public.outcome_reports (
  id            bigint generated always as identity primary key,
  user_id       uuid not null references public.profiles (id) on delete cascade,
  venue_id      text,                 -- id from backend/data/venues.json
  venue_other   text check (char_length(venue_other) <= 200),
  year          int  not null check (year between 2000 and 2100),
  outcome       text not null check (outcome in ('accepted', 'rejected', 'withdrawn')),
  review_weeks  numeric(5,1) check (review_weeks >= 0 and review_weeks <= 260),
  fee_inr       int  check (fee_inr >= 0 and fee_inr <= 1000000),
  college       text check (char_length(college) <= 150),
  doi           text check (char_length(doi) <= 200),
  link          text check (char_length(link) <= 500),
  verified      boolean not null default false,  -- DOI resolved via Crossref
  comment       text check (char_length(comment) <= 300),
  hidden        boolean not null default false,  -- admin moderation flag
  created_at    timestamptz not null default now(),
  check (venue_id is not null or venue_other is not null)
);

-- One report per venue per user per year.
create unique index if not exists outcome_reports_one_per_venue_year
  on public.outcome_reports (user_id, coalesce(venue_id, 'other:' || lower(venue_other)), year);
create index if not exists outcome_reports_venue on public.outcome_reports (venue_id) where not hidden;

-- ---------------------------------------------------------------- papers
create table if not exists public.papers (
  id          bigint generated always as identity primary key,
  user_id     uuid not null references public.profiles (id) on delete cascade,
  report_id   bigint references public.outcome_reports (id) on delete set null,
  title       text not null check (char_length(title) between 3 and 300),
  venue_id    text,
  venue_other text check (char_length(venue_other) <= 200),
  year        int  not null check (year between 2000 and 2100),
  outcome     text not null check (outcome in ('accepted', 'rejected', 'withdrawn')),
  doi         text check (char_length(doi) <= 200),
  link        text check (char_length(link) <= 500),  -- links only, never PDF uploads
  verified    boolean not null default false,
  created_at  timestamptz not null default now()
);
create index if not exists papers_user on public.papers (user_id);
create index if not exists papers_recent on public.papers (created_at desc) where outcome = 'accepted';

-- ---------------------------------------------------------------- updated_at trigger
create or replace function public.touch_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists profiles_touch on public.profiles;
create trigger profiles_touch before update on public.profiles
  for each row execute function public.touch_updated_at();

-- ---------------------------------------------------------------- RLS: deny-all for client roles
alter table public.profiles        enable row level security;
alter table public.waitlist        enable row level security;
alter table public.outcome_reports enable row level security;
alter table public.papers          enable row level security;
-- Intentionally no policies: only the backend (service key) can touch these tables.
