-- Coach motion library for Postgres 15+ / Supabase. Needs 20261229150000_padel_library.sql first (schema and is_admin).
-- Adds only. Holds no player data and no video. To undo: supabase/rollback/20261230170000_motion_library.sql
begin;
create table padel.motion_assets (
  id text not null, version integer not null default 1 check (version > 0),
  shot text not null check (shot in ('bandeja','vibora','smash','forehand_volley','backhand_volley','defence','footwork')),
  variation text not null, name_ar text not null, name_en text not null,
  hand text not null check (hand in ('right','left','either')),
  start_pose text not null,
  contact_s real check (contact_s >= 0), contact_m jsonb,                         -- null: no contact in this movement
  duration_s real not null check (duration_s > 0),
  root_motion_m jsonb not null, space_m jsonb not null, racket_path_m jsonb, foot_events jsonb not null default '[]',
  -- made_by says how the movement was made. A drawn movement can never be filed as motion capture.
  made_by text not null check (made_by in ('procedural','video_pose','marker_mocap')),
  source text not null, source_url text, licence text not null, commercial text not null check (commercial in ('yes','check','no')),
  validation text not null default 'none' check (validation in ('none','auto_passed','auto_failed','seen')), checks jsonb not null default '{}',
  coach_status text not null default 'pending' check (coach_status in ('pending','approved','rejected')), coach text, coach_at timestamptz,
  active boolean not null default true, created_at timestamptz not null default now(),
  primary key (id, version),
  check (coach_status = 'pending' or (coach is not null and coach_at is not null)),
  check (made_by = 'procedural' or source_url is not null or source = 'own recording'),
  check (contact_s is null or contact_s <= duration_s)
);
create table padel.motion_files (
  asset_id text not null, version integer not null, kind text not null check (kind in ('glb','npz','preview')),
  path text not null, bytes bigint not null check (bytes > 0), sha256 char(64) not null,
  primary key (asset_id, version, kind), foreign key (asset_id, version) references padel.motion_assets(id, version) on delete cascade
);
create index motion_assets_shot on padel.motion_assets (shot, variation) where active;

grant select, insert, update, delete on padel.motion_assets, padel.motion_files to authenticated;
alter table padel.motion_assets enable row level security;
alter table padel.motion_files enable row level security;
create policy read_live on padel.motion_assets for select to authenticated using (active and validation <> 'auto_failed' and coach_status <> 'rejected' and commercial = 'yes');
create policy read_live on padel.motion_files for select to authenticated using (exists (select 1 from padel.motion_assets a where a.id = asset_id and a.version = motion_files.version));
create policy admin_all on padel.motion_assets for all to authenticated using (padel.is_admin()) with check (padel.is_admin());
create policy admin_all on padel.motion_files for all to authenticated using (padel.is_admin()) with check (padel.is_admin());
commit;
