-- Padel library for Postgres 15+ / Supabase. Same shape as migration 2 in padel/db.py (SQLite, what the app runs today).
-- Adds only. Nothing here touches player data. To undo: supabase/rollback/20261229150000_padel_library.sql
begin;
create schema if not exists padel;

create table padel.kb_source (
  id text primary key, kind text not null, publisher text not null, title text not null, url text not null unique,
  licence text not null, class char(1) not null check (class in ('A','B','C','D','E')), access text not null,
  http integer, checked_at timestamptz
);
create table padel.kb_item (
  id text primary key,
  kind text not null check (kind in ('technique','mistake','cause','correction','drill','scenario','metric','study','video','plan','dataset')),
  category text not null, level text check (level in ('beginner','intermediate','advanced')),
  name_ar text not null, name_en text not null, body jsonb not null,
  evidence text not null, origin text not null, version integer not null default 1, content_hash text not null,
  status text not null default 'unreviewed' check (status in ('draft','unreviewed','approved','rejected')),
  reviewer text, reviewed_at timestamptz, note text not null default '',
  locked boolean not null default false, active boolean not null default true,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  search tsvector not null default ''::tsvector,
  unique (id, kind),
  check (status <> 'approved' or reviewer is not null)
);
create table padel.kb_item_source (
  item_id text not null references padel.kb_item(id) on delete cascade, source_id text not null references padel.kb_source(id), primary key (item_id, source_id)
);
create table padel.kb_link (
  src text not null, src_kind text not null, rel text not null, dst text not null, dst_kind text not null, origin text not null default 'import',
  primary key (src, rel, dst),
  foreign key (src, src_kind) references padel.kb_item(id, kind) on delete cascade, foreign key (dst, dst_kind) references padel.kb_item(id, kind) on delete cascade,
  check (src_kind || ' ' || rel || ' ' || dst_kind in (
    'technique requires technique','technique alternative technique','technique shown_in video','mistake affects technique','mistake caused_by cause',
    'mistake fixed_by correction','mistake measured_by metric','correction practised_by drill','drill trains technique','drill measured_by metric',
    'scenario involves technique','scenario exposes mistake','study informs technique'))
);
create table padel.kb_revision (
  id uuid primary key default gen_random_uuid(), item_id text not null references padel.kb_item(id) on delete cascade, version integer not null,
  action text not null, actor text not null, before jsonb, created_at timestamptz not null default now()
);
create table padel.kb_import (
  id uuid primary key default gen_random_uuid(), created_at timestamptz not null default now(), source text not null, content_hash text not null, actor text not null, counts jsonb not null
);
-- Who may edit. Filled by hand with the service role.
create table padel.kb_admin (user_id uuid primary key);

create index kb_item_kind on padel.kb_item(kind, category, status);
create index kb_item_search on padel.kb_item using gin(search);
create index kb_link_dst on padel.kb_link(dst, rel);
create index kb_item_source_src on padel.kb_item_source(source_id);
create index kb_revision_item on padel.kb_revision(item_id, created_at);

-- Same Arabic clean-up as padel/library/search.py: drop vowel marks, join letter forms, drop the article.
create function padel.norm(s text) returns text language sql immutable parallel safe set search_path = '' as $$
  select regexp_replace(translate(regexp_replace(lower(s), U&'[\0610-\061A\064B-\065F\0670\0640]', '', 'g'), 'أإآٱىةؤئڤ', 'اااايهويف'), '(^|[^[:alnum:]])(وبال|وال|بال|كال|فال|ال|لل)([[:alnum:]]{3,})', '\1\3', 'g')
$$;
create function padel.kb_fill() returns trigger language plpgsql set search_path = '' as $$
begin
  new.search := setweight(to_tsvector('simple', padel.norm(new.name_ar || ' ' || new.name_en)), 'A')
             || setweight(jsonb_to_tsvector('simple', padel.norm(new.body::text)::jsonb, '["string"]'), 'C');
  return new;
end $$;
create trigger kb_item_fill before insert or update of name_ar, name_en, body on padel.kb_item for each row execute function padel.kb_fill();

create function padel.kb_search(q text, kinds text[] default null, most integer default 20)
returns table (id text, kind text, name_ar text, name_en text, evidence text, score real) language sql stable set search_path = '' as $$
  with w as (select string_agg(quote_literal(x) || ':*', ' | ')::tsquery t from regexp_split_to_table(padel.norm(q), '[^[:alnum:]]+') x where length(x) > 2)
  select i.id, i.kind, i.name_ar, i.name_en, i.evidence, ts_rank(i.search, w.t) from padel.kb_item i, w
  where i.search @@ w.t and i.active and i.status in ('unreviewed','approved') and (kinds is null or i.kind = any(kinds))
  order by 6 desc, 1 limit least(most, 100)
$$;

-- One view per name used in the brief. security_invoker keeps the row rules below.
create view padel.techniques with (security_invoker = true) as select * from padel.kb_item where kind = 'technique';
create view padel.mistakes with (security_invoker = true) as select * from padel.kb_item where kind = 'mistake';
create view padel.root_causes with (security_invoker = true) as select * from padel.kb_item where kind = 'cause';
create view padel.corrections with (security_invoker = true) as select * from padel.kb_item where kind = 'correction';
create view padel.drills with (security_invoker = true) as select * from padel.kb_item where kind = 'drill';
create view padel.tactical_scenarios with (security_invoker = true) as select * from padel.kb_item where kind = 'scenario';
create view padel.scientific_studies with (security_invoker = true) as select * from padel.kb_item where kind = 'study';
create view padel.instructional_videos with (security_invoker = true) as select * from padel.kb_item where kind = 'video';
create view padel.dataset_registry with (security_invoker = true) as select * from padel.kb_item where kind = 'dataset';
create view padel.training_templates with (security_invoker = true) as select * from padel.kb_item where kind = 'plan';
create view padel.review_queue with (security_invoker = true) as select * from padel.kb_item where active and status in ('draft','unreviewed');

-- Row rules. Everyone signed in reads what is published. Only admins see drafts and write.
do $$ begin
  if not exists (select from pg_roles where rolname = 'authenticated') then create role authenticated nologin; end if;
end $$;
create function padel.is_admin() returns boolean language sql stable security definer set search_path = '' as $$
  select exists (select 1 from padel.kb_admin where user_id = nullif(current_setting('request.jwt.claims', true)::jsonb ->> 'sub', '')::uuid)
$$;
revoke all on function padel.is_admin() from public;
grant execute on function padel.is_admin() to authenticated;
grant usage on schema padel to authenticated;
grant select, insert, update, delete on padel.kb_source, padel.kb_item, padel.kb_item_source, padel.kb_link, padel.kb_revision, padel.kb_import to authenticated;
grant select on padel.techniques, padel.mistakes, padel.root_causes, padel.corrections, padel.drills, padel.tactical_scenarios, padel.scientific_studies, padel.instructional_videos, padel.dataset_registry, padel.training_templates, padel.review_queue to authenticated;

alter table padel.kb_source enable row level security;
alter table padel.kb_item enable row level security;
alter table padel.kb_item_source enable row level security;
alter table padel.kb_link enable row level security;
alter table padel.kb_revision enable row level security;
alter table padel.kb_import enable row level security;
alter table padel.kb_admin enable row level security;
create policy read_live on padel.kb_item for select to authenticated using (active and status in ('unreviewed','approved'));
create policy read_all on padel.kb_source for select to authenticated using (true);
create policy read_all on padel.kb_item_source for select to authenticated using (exists (select 1 from padel.kb_item i where i.id = item_id));
create policy read_all on padel.kb_link for select to authenticated using (exists (select 1 from padel.kb_item i where i.id = src) and exists (select 1 from padel.kb_item i where i.id = dst));
create policy admin_all on padel.kb_item for all to authenticated using (padel.is_admin()) with check (padel.is_admin());
create policy admin_all on padel.kb_source for all to authenticated using (padel.is_admin()) with check (padel.is_admin());
create policy admin_all on padel.kb_item_source for all to authenticated using (padel.is_admin()) with check (padel.is_admin());
create policy admin_all on padel.kb_link for all to authenticated using (padel.is_admin()) with check (padel.is_admin());
create policy admin_all on padel.kb_revision for all to authenticated using (padel.is_admin()) with check (padel.is_admin());
create policy admin_all on padel.kb_import for all to authenticated using (padel.is_admin()) with check (padel.is_admin());
commit;
