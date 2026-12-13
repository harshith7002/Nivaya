-- Nivaya: three-level verification for outcome reports.
-- Run in the Supabase SQL editor BEFORE deploying the backend that writes `verification`.
--
--   self_reported    no DOI, IEEE/arXiv link, unknown DOI, or Crossref unreachable
--   doi_found        Crossref knows the DOI, but the reporter isn't in its author list
--   verified_author  Crossref knows the DOI and lists the reporter as an author
--
-- `verified` stays as a convenience flag and now means verified_author only.

alter table public.outcome_reports
  add column if not exists verification text not null default 'self_reported';

alter table public.outcome_reports
  drop constraint if exists outcome_reports_verification_check;
alter table public.outcome_reports
  add constraint outcome_reports_verification_check
  check (verification in ('self_reported', 'doi_found', 'verified_author'));

-- Existing "verified" rows only proved the DOI exists, not authorship.
update public.outcome_reports
   set verification = 'doi_found', verified = false
 where verified and verification = 'self_reported';

comment on column public.outcome_reports.verified is 'true only when verification = verified_author';
