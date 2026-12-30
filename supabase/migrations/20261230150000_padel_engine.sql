-- Knowledge engine for Postgres 15+ / Supabase: rules, names, movements, signs, playing options, choice rules, zones and phases,
-- seven review states, and player tables with owner rules. Same shape as the knowledge engine migration in padel/db.py.
-- Adds and widens only: no row is changed or removed. The app runs on SQLite today; this is ready for a later move.
-- To undo: supabase/rollback/20261230150000_padel_engine.sql
begin;

-- New kinds and relations are rows, so a later kind needs no schema change.
create table padel.kb_kind (kind text primary key);
create table padel.kb_rel (src_kind text not null references padel.kb_kind(kind), rel text not null, dst_kind text not null references padel.kb_kind(kind), primary key (src_kind, rel, dst_kind));
insert into padel.kb_kind values
  ('technique'),('mistake'),('cause'),('correction'),('drill'),('scenario'),('metric'),('study'),('video'),('plan'),('dataset'),('rule'),('term'),('movement'),('indicator'),('action'),('choice'),('zone'),('phase');
insert into padel.kb_rel values
  ('action','needs','movement'),('action','uses','technique'),('choice','avoids','action'),('choice','based_on','mistake'),
  ('choice','based_on','scenario'),('choice','based_on','technique'),('choice','contradicts','choice'),('choice','prefers','action'),
  ('correction','contradicts','correction'),('correction','practised_by','drill'),('drill','measured_by','metric'),('drill','trains','technique'),
  ('indicator','reveals','mistake'),('indicator','shows','technique'),('mistake','affects','technique'),('mistake','caused_by','cause'),
  ('mistake','contradicts','mistake'),('mistake','fixed_by','correction'),('mistake','measured_by','metric'),('movement','alternative','movement'),
  ('movement','spoiled_by','mistake'),('movement','supports','technique'),('phase','covered_by','movement'),('rule','contradicts','rule'),
  ('rule','exception_to','rule'),('rule','forbids','action'),('scenario','contradicts','scenario'),('scenario','exposes','mistake'),
  ('scenario','involves','technique'),('scenario','suggests','action'),('study','informs','technique'),('technique','alternative','technique'),
  ('technique','contradicts','technique'),('technique','requires','technique'),('technique','shown_in','video'),('term','means','technique'),
  ('term','part_of','term');

alter table padel.kb_item drop constraint kb_item_kind_check, drop constraint kb_item_status_check, drop constraint kb_item_check;
alter table padel.kb_item
  add constraint kb_item_kind_fk foreign key (kind) references padel.kb_kind(kind),
  add constraint kb_item_status_ok check (status in ('draft','unreviewed','coach_reviewed','approved','rejected','deprecated')),
  add constraint kb_item_reviewer check (status not in ('coach_reviewed','approved') or reviewer is not null);
alter table padel.kb_link drop constraint kb_link_check;
alter table padel.kb_link
  add constraint kb_link_rel_fk foreign key (src_kind, rel, dst_kind) references padel.kb_rel(src_kind, rel, dst_kind),
  add constraint kb_link_not_self check (src <> dst);

create function padel.is_live(s text) returns boolean language sql immutable parallel safe set search_path = '' as $$ select s in ('unreviewed','coach_reviewed','approved') $$;
-- The state people see. An unreviewed item is either backed by a source or our own words.
create function padel.kb_state(status text, evidence text) returns text language sql immutable parallel safe set search_path = '' as $$
  select case when status <> 'unreviewed' then status when evidence in ('adapted','admin','ai_linked','app_design','listing_only','official_older','study_listed','title_match') then 'ai_unverified' else 'source_supported' end
$$;
drop policy read_live on padel.kb_item;
create policy read_live on padel.kb_item for select to authenticated using (active and padel.is_live(status));
create or replace function padel.kb_search(q text, kinds text[] default null, most integer default 20)
returns table (id text, kind text, name_ar text, name_en text, evidence text, score real) language sql stable set search_path = '' as $$
  with w as (select string_agg(quote_literal(x) || ':*', ' | ')::tsquery t from regexp_split_to_table(padel.norm(q), '[^[:alnum:]]+') x where length(x) > 2)
  select i.id, i.kind, i.name_ar, i.name_en, i.evidence, ts_rank(i.search, w.t) from padel.kb_item i, w
  where i.search @@ w.t and i.active and padel.is_live(i.status) and (kinds is null or i.kind = any(kinds))
  order by 6 desc, 1 limit least(most, 100)
$$;

create view padel.official_rules with (security_invoker = true) as select *, body ->> 'scope' as scope, body ->> 'edition' as edition, body ->> 'ref' as reference from padel.kb_item where kind = 'rule';
create view padel.shot_types with (security_invoker = true) as select *, body ->> 'dim' as dimension, body ->> 'es' as name_es from padel.kb_item where kind = 'term';
create view padel.movements with (security_invoker = true) as select * from padel.kb_item where kind = 'movement';
create view padel.technique_indicators with (security_invoker = true) as select * from padel.kb_item where kind = 'indicator';
create view padel.shot_actions with (security_invoker = true) as select *, body -> 'needs' as needs from padel.kb_item where kind = 'action';
create view padel.shot_selection_rules with (security_invoker = true) as select *, body -> 'when' as applies_when from padel.kb_item where kind = 'choice';
create view padel.court_zones with (security_invoker = true) as select * from padel.kb_item where kind = 'zone';
create view padel.shot_phases with (security_invoker = true) as select * from padel.kb_item where kind = 'phase';
create view padel.contradictions with (security_invoker = true) as select src, dst from padel.kb_link where rel = 'contradicts';
create view padel.population with (security_invoker = true) as select kind, padel.kb_state(status, evidence) as state, count(*) as items from padel.kb_item where active group by 1, 2;

-- Player data. Empty here: nothing is copied from the app. A player's rows are readable by their owner only.
create table padel.player (id text primary key, owner_id uuid not null, created_at timestamptz not null default now(), profile jsonb not null, unique (id, owner_id));
create table padel.match (id text primary key, owner_id uuid not null, player_id text not null, created_at timestamptz not null default now(), status text not null, context jsonb not null, summary jsonb, unique (id, owner_id), foreign key (player_id, owner_id) references padel.player(id, owner_id) on delete cascade);
create table padel.correction (id text primary key, owner_id uuid not null, match_id text not null, created_at timestamptz not null default now(), event_id text not null, field text not null, old text, new text, foreign key (match_id, owner_id) references padel.match(id, owner_id) on delete cascade);
create table padel.movement_history (id text primary key, owner_id uuid not null, player_id text not null, match_id text not null, created_at timestamptz not null default now(), shot_id text not null, stop text not null, racket_late text not null, steps integer, have real, cause text, body jsonb not null, unique (match_id, shot_id),
  foreign key (player_id, owner_id) references padel.player(id, owner_id) on delete cascade, foreign key (match_id, owner_id) references padel.match(id, owner_id) on delete cascade);
create table padel.decision_history (id text primary key, owner_id uuid not null, player_id text not null, match_id text not null, created_at timestamptz not null default now(), shot_id text not null, played text not null, best text, alt text, risk text, verdict text not null, body jsonb not null, unique (match_id, shot_id),
  foreign key (player_id, owner_id) references padel.player(id, owner_id) on delete cascade, foreign key (match_id, owner_id) references padel.match(id, owner_id) on delete cascade);
create index player_owner on padel.player(owner_id);
create index match_owner on padel.match(owner_id, player_id, created_at);
create index correction_match on padel.correction(match_id);
create index movement_player on padel.movement_history(owner_id, player_id, created_at);
create index decision_player on padel.decision_history(owner_id, player_id, created_at);

create function padel.me() returns uuid language sql stable set search_path = '' as $$ select nullif(nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub', '')::uuid $$;
grant execute on function padel.me() to authenticated;
do $$ declare t text; begin
  foreach t in array array['player','match','correction','movement_history','decision_history'] loop
    execute format('alter table padel.%I enable row level security', t);
    execute format('create policy own on padel.%I for all to authenticated using (owner_id = padel.me()) with check (owner_id = padel.me())', t);
    execute format('grant select, insert, update, delete on padel.%I to authenticated', t);
  end loop;
end $$;

alter table padel.kb_kind enable row level security;
alter table padel.kb_rel enable row level security;
create policy read_all on padel.kb_kind for select to authenticated using (true);
create policy read_all on padel.kb_rel for select to authenticated using (true);
create policy admin_all on padel.kb_kind for all to authenticated using (padel.is_admin()) with check (padel.is_admin());
create policy admin_all on padel.kb_rel for all to authenticated using (padel.is_admin()) with check (padel.is_admin());
grant select, insert, update, delete on padel.kb_kind, padel.kb_rel to authenticated;
grant select on padel.official_rules, padel.shot_types, padel.movements, padel.technique_indicators, padel.shot_actions, padel.shot_selection_rules, padel.court_zones, padel.shot_phases, padel.contradictions, padel.population to authenticated;
commit;
