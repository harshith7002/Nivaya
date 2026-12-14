-- Nivaya: global institutions (ROR) and institution country.
-- Run in the Supabase SQL editor (Dashboard -> SQL Editor -> paste -> Run). Safe to run more than once.
-- The backend works before this is run (without country/ROR data), so it doesn't matter whether the deploy
-- or this migration happens first.

-- 1. New columns. `college` keeps the display name, so old profiles and reports still show the same text.
alter table public.profiles
  add column if not exists college_ror_id  text check (college_ror_id ~ '^0[a-z0-9]{6}[0-9]{2}$'),
  add column if not exists college_country text check (college_country ~ '^[A-Z]{2}$');
alter table public.outcome_reports
  add column if not exists college_ror_id  text check (college_ror_id ~ '^0[a-z0-9]{6}[0-9]{2}$'),
  add column if not exists college_country text check (college_country ~ '^[A-Z]{2}$');
comment on column public.profiles.college_ror_id is 'ROR id (ror.org) of the institution, without the https://ror.org/ prefix';
comment on column public.profiles.college_country is 'ISO 3166-1 alpha-2 code of the institution''s country';

-- 2. Backfill rows that used the old dropdown (all Indian colleges). Names with no exact ROR match keep
--    ror_id null but still get country IN. Free-text "Other" colleges are left alone.
create temporary table if not exists legacy_college (name text primary key, ror_id text);
insert into legacy_college (name, ror_id) values
  ('ABV-IIITM Gwalior', null),
  ('Aligarh Muslim University (ZHCET)', '03kw9gc02'),
  ('Amrita Vishwa Vidyapeetham', '03am10p12'),
  ('Andhra University College of Engineering', null),
  ('Anna University (CEG)', null),
  ('Bharati Vidyapeeth College of Engineering, Pune', null),
  ('BITS Pilani', '001p3jz28'),
  ('BMS College of Engineering', null),
  ('Chaitanya Bharathi Institute of Technology (CBIT)', '047ymzq84'),
  ('Chandigarh University', '05t4pvx35'),
  ('Cochin University of Science and Technology (CUSAT)', '00a4kqq17'),
  ('Coimbatore Institute of Technology', '01nsshk90'),
  ('College of Engineering Pune (COEP Tech)', '008128n17'),
  ('College of Engineering Trivandrum (CET)', '01q6dzp07'),
  ('DA-IICT Gandhinagar', '02d5b7g69'),
  ('Delhi Technological University (DTU)', '01ztcvt22'),
  ('Dwarkadas J. Sanghvi College of Engineering', '04d4hxn32'),
  ('GITAM University', '0440p1d37'),
  ('IIIT Allahabad', '03rgjt374'),
  ('IIIT Bangalore', null),
  ('IIIT Delhi', null),
  ('IIIT Hyderabad', '05f11g639'),
  ('IIITDM Jabalpur', '00gmd7q80'),
  ('IIITDM Kancheepuram', '023c9pb11'),
  ('IIT (BHU) Varanasi', '01kh5gc44'),
  ('IIT (ISM) Dhanbad', '013v3cc28'),
  ('IIT Bhilai', '02sscsx71'),
  ('IIT Bhubaneswar', '04gx72j20'),
  ('IIT Bombay', '02qyf5152'),
  ('IIT Delhi', '049tgcd06'),
  ('IIT Dharwad', '0509djg30'),
  ('IIT Gandhinagar', '0036p5w23'),
  ('IIT Goa', '02v7trd43'),
  ('IIT Guwahati', '0022nd079'),
  ('IIT Hyderabad', '01j4v3x97'),
  ('IIT Indore', '01hhf7w52'),
  ('IIT Jammu', '02f0vsw63'),
  ('IIT Jodhpur', '03yacj906'),
  ('IIT Kanpur', '05pjsgx75'),
  ('IIT Kharagpur', '03w5sq511'),
  ('IIT Madras', '03v0r5n49'),
  ('IIT Mandi', '05r9r2f34'),
  ('IIT Palakkad', '0264cg909'),
  ('IIT Patna', '01ft5vz71'),
  ('IIT Roorkee', '00582g326'),
  ('IIT Ropar', '02qkhhn56'),
  ('IIT Tirupati', '01xtkxh20'),
  ('Indian Institute of Science (IISc) Bangalore', '04dese585'),
  ('Indira Gandhi Delhi Technical University for Women (IGDTUW)', '057c5p638'),
  ('Jadavpur University', '02af4h012'),
  ('Jamia Millia Islamia', '00pnhhv55'),
  ('JNTU Hyderabad', null),
  ('JSS Science and Technology University (SJCE)', '04mnmkz07'),
  ('K. J. Somaiya College of Engineering', null),
  ('KIIT University', '00k8zt527'),
  ('KL University', '02k949197'),
  ('KLE Technological University', '04yh52k23'),
  ('Kongu Engineering College', '02yndg457'),
  ('Kumaraguru College of Technology', '05dvptm82'),
  ('LNMIIT Jaipur', null),
  ('Lovely Professional University (LPU)', '00et6q107'),
  ('Manipal Institute of Technology', '00f2ys339'),
  ('Mepco Schlenk Engineering College', '00afsg865'),
  ('Netaji Subhas University of Technology (NSUT)', '01fczmh85'),
  ('NIE Mysuru', null),
  ('Nirma University', '05qkq7x38'),
  ('NIT Agartala', '03swyrn62'),
  ('NIT Allahabad (MNNIT)', '04dp7tp96'),
  ('NIT Andhra Pradesh', '0456pcg54'),
  ('NIT Arunachal Pradesh', '020cr8c43'),
  ('NIT Bhopal (MANIT)', '026vtd268'),
  ('NIT Calicut', '03yyd7552'),
  ('NIT Delhi', '032twef21'),
  ('NIT Durgapur', '04ds0jm32'),
  ('NIT Goa', '01vmfpj79'),
  ('NIT Hamirpur', '01nc8zs04'),
  ('NIT Jaipur (MNIT)', '0077k1j32'),
  ('NIT Jalandhar', '03xt0bg88'),
  ('NIT Jamshedpur', '01sebzx27'),
  ('NIT Karnataka (Surathkal)', '01hz4v948'),
  ('NIT Kurukshetra', '04909p852'),
  ('NIT Manipur', '00aazk693'),
  ('NIT Meghalaya', '020vd6n84'),
  ('NIT Mizoram', null),
  ('NIT Nagaland', '04cbvzp68'),
  ('NIT Nagpur (VNIT)', '02zrtpp84'),
  ('NIT Patna', '056wyhh33'),
  ('NIT Puducherry', '02tare285'),
  ('NIT Raipur', '02y553197'),
  ('NIT Rourkela', '011gmn932'),
  ('NIT Sikkim', '04pam3b03'),
  ('NIT Silchar', '001ws2a36'),
  ('NIT Srinagar', '03sfwvw54'),
  ('NIT Surat (SVNIT)', '02y394t43'),
  ('NIT Tiruchirappalli', '047x65e68'),
  ('NIT Uttarakhand', '05pet6f20'),
  ('NIT Warangal', '017ebfz38'),
  ('Osmania University College of Engineering', null),
  ('PES University', '05m169e78'),
  ('PSG College of Technology', '01tez1r52'),
  ('Pune Institute of Computer Technology (PICT)', null),
  ('Punjab Engineering College (PEC)', '00bsj2955'),
  ('Ramaiah Institute of Technology', '02nyr4y94'),
  ('RV College of Engineering', null),
  ('Sardar Patel Institute of Technology (SPIT)', null),
  ('SASTRA University', '032jk8892'),
  ('Sathyabama Institute of Science and Technology', '01defpn95'),
  ('Shiv Nadar University', '05aqahr97'),
  ('SRM Institute of Science and Technology', '050113w36'),
  ('SSN College of Engineering', null),
  ('Symbiosis Institute of Technology', null),
  ('Thapar Institute of Engineering and Technology', '00wdq3744'),
  ('Veermata Jijabai Technological Institute (VJTI)', null),
  ('Vellore Institute of Technology (VIT)', '00qzypv28'),
  ('Vignan''s University', null),
  ('VNR Vignana Jyothi Institute of Engineering and Technology', null),
  ('Walchand College of Engineering, Sangli', null)
on conflict do nothing;

update public.profiles p
   set college_ror_id = coalesce(p.college_ror_id, l.ror_id),
       college_country = coalesce(p.college_country, 'IN')
  from legacy_college l
 where p.college = l.name;

update public.outcome_reports r
   set college_ror_id = coalesce(r.college_ror_id, l.ror_id),
       college_country = coalesce(r.college_country, 'IN')
  from legacy_college l
 where r.college = l.name;

drop table legacy_college;

-- 3. Indexes for the explore and leaderboard filters.
create index if not exists profiles_college_country on public.profiles (college_country) where not hide_college;
create index if not exists profiles_college_ror on public.profiles (college_ror_id) where college_ror_id is not null;

-- RLS stays on with no policies: only the backend (service key) reads or writes these tables.
