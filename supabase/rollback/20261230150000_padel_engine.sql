-- Undoes the engine migration and keeps the first library. It removes the new kinds of items and the empty-at-creation player tables:
-- export them first if they hold anything. It stops by itself if any player row exists.
begin;
do $$ begin if exists (select from padel.player) then raise exception 'padel.player has rows: export them, then empty it yourself'; end if; end $$;
drop view padel.official_rules, padel.shot_types, padel.movements, padel.technique_indicators, padel.shot_actions, padel.shot_selection_rules, padel.court_zones, padel.shot_phases, padel.contradictions, padel.population;
drop table padel.decision_history, padel.movement_history, padel.correction, padel.match, padel.player;
drop function padel.me();
delete from padel.kb_item where kind in ('rule','term','movement','indicator','action','choice','zone','phase');
delete from padel.kb_link where rel = 'contradicts';
update padel.kb_item set status = case status when 'deprecated' then 'rejected' else 'approved' end where status in ('deprecated','coach_reviewed');
alter table padel.kb_link drop constraint kb_link_rel_fk, drop constraint kb_link_not_self;
alter table padel.kb_link add constraint kb_link_check check (src_kind || ' ' || rel || ' ' || dst_kind in (
    'technique requires technique','technique alternative technique','technique shown_in video','mistake affects technique','mistake caused_by cause',
    'mistake fixed_by correction','mistake measured_by metric','correction practised_by drill','drill trains technique','drill measured_by metric',
    'scenario involves technique','scenario exposes mistake','study informs technique'));
alter table padel.kb_item drop constraint kb_item_kind_fk, drop constraint kb_item_status_ok, drop constraint kb_item_reviewer;
alter table padel.kb_item add constraint kb_item_kind_check check (kind in ('technique','mistake','cause','correction','drill','scenario','metric','study','video','plan','dataset')),
  add constraint kb_item_status_check check (status in ('draft','unreviewed','approved','rejected')), add constraint kb_item_check check (status <> 'approved' or reviewer is not null);
drop policy read_live on padel.kb_item;
create policy read_live on padel.kb_item for select to authenticated using (active and status in ('unreviewed','approved'));
create or replace function padel.kb_search(q text, kinds text[] default null, most integer default 20)
returns table (id text, kind text, name_ar text, name_en text, evidence text, score real) language sql stable set search_path = '' as $$
  with w as (select string_agg(quote_literal(x) || ':*', ' | ')::tsquery t from regexp_split_to_table(padel.norm(q), '[^[:alnum:]]+') x where length(x) > 2)
  select i.id, i.kind, i.name_ar, i.name_en, i.evidence, ts_rank(i.search, w.t) from padel.kb_item i, w
  where i.search @@ w.t and i.active and i.status in ('unreviewed','approved') and (kinds is null or i.kind = any(kinds))
  order by 6 desc, 1 limit least(most, 100)
$$;
drop table padel.kb_rel, padel.kb_kind;
drop function padel.kb_state(text, text), padel.is_live(text);
commit;
