-- Run after the migration and the seed. Stops at the first wrong answer.
\set ON_ERROR_STOP 1
insert into padel.kb_admin values ('00000000-0000-0000-0000-000000000001');
update padel.kb_item set status = 'rejected' where id = 'gkb.m.lob.short';
do $$ declare n int; begin
  begin insert into padel.kb_link(src,src_kind,rel,dst,dst_kind) values ('gkb.d.lob.tap','drill','caused_by','gkb.r.rushes','cause'); raise exception 'bad relation accepted'; exception when check_violation then null; end;
  begin insert into padel.kb_link(src,src_kind,rel,dst,dst_kind) values ('gkb.m.lob.wrist','mistake','caused_by','gkb.r.nothing','cause'); raise exception 'missing target accepted'; exception when foreign_key_violation then null; end;
  begin update padel.kb_item set status = 'approved' where id = 'gkb.m.lob.wrist'; raise exception 'approved with no reviewer'; exception when check_violation then null; end;
end $$;
set role authenticated;
select set_config('request.jwt.claims', '{"sub":"00000000-0000-0000-0000-000000000002"}', false);
do $$ declare n int; begin
  select count(*) into n from padel.mistakes where id = 'gkb.m.lob.short'; if n <> 0 then raise exception 'player sees a rejected item'; end if;
  update padel.kb_item set note = 'x'; get diagnostics n = row_count; if n <> 0 then raise exception 'player can edit'; end if;
  begin insert into padel.kb_import(source,content_hash,actor,counts) values ('a','b','c','{}'); raise exception 'player can insert'; exception when insufficient_privilege then null; end;
  begin perform * from padel.kb_admin; raise exception 'player reads the admin list'; exception when insufficient_privilege then null; end;
  if (select id from padel.kb_search('كيف ادافع عن الكورة في الزاوية', array['technique'], 1)) <> 'gkb.t.corner_defence' then raise exception 'arabic search'; end if;
end $$;
select set_config('request.jwt.claims', '{"sub":"00000000-0000-0000-0000-000000000001"}', false);
do $$ declare n int; begin
  select count(*) into n from padel.mistakes where id = 'gkb.m.lob.short'; if n <> 1 then raise exception 'admin cannot see all'; end if;
  update padel.kb_item set note = 'x' where id = 'gkb.m.lob.short'; get diagnostics n = row_count; if n <> 1 then raise exception 'admin cannot edit'; end if;
end $$;
reset role;
select 'all checks passed' result;
