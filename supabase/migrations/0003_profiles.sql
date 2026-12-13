-- Nivaya Phase 2: public profiles and papers.
-- Run in the Supabase SQL editor BEFORE deploying the Phase 2 backend.

-- Papers get the same three-level verification as outcome reports.
alter table public.papers
  add column if not exists verification text not null default 'self_reported';
alter table public.papers
  drop constraint if exists papers_verification_check;
alter table public.papers
  add constraint papers_verification_check
  check (verification in ('self_reported', 'doi_found', 'verified_author'));
comment on column public.papers.verified is 'true only when verification = verified_author';

-- The same DOI can't be listed twice on one profile.
create unique index if not exists papers_one_doi_per_user
  on public.papers (user_id, doi) where doi is not null;

-- Profiles are looked up by username for /u/<username>; the unique constraint already indexes it.
-- Feed/leaderboard (Phase 3) will read verified accepted papers.
create index if not exists papers_verified_accepted
  on public.papers (year) where outcome = 'accepted' and verification = 'verified_author';

-- RLS stays on with no policies: only the backend (service key) reads or writes these tables.
