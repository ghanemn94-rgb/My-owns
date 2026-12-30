-- Run after the migration and the seed. Stops at the first wrong answer.
\set ON_ERROR_STOP 1
insert into padel.kb_admin values ('00000000-0000-0000-0000-000000000001');
update padel.kb_item set status = 'rejected' where id = 'gkb.m.lob.short';
do $$ declare n int; begin
  begin insert into padel.kb_link(src,src_kind,rel,dst,dst_kind) values ('gkb.d.lob.tap','drill','caused_by','gkb.r.rushes','cause'); raise exception 'bad relation accepted'; exception when foreign_key_violation then null; end;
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
-- The engine
do $$ declare n int; begin
  begin update padel.kb_item set status = 'coach_reviewed', reviewer = null where id = 'gkb.m.lob.wrist'; raise exception 'coach-reviewed with no name'; exception when check_violation then null; end;
  begin insert into padel.kb_link(src,src_kind,rel,dst,dst_kind) values ('gkb.h.no_hit_through','choice','prefers','gkb.t.lob','technique'); raise exception 'choice linked to a technique as a shot'; exception when foreign_key_violation then null; end;
  begin insert into padel.kb_link(src,src_kind,rel,dst,dst_kind) values ('gkb.l.play.double_bounce','rule','contradicts','gkb.l.play.double_bounce','rule'); raise exception 'item contradicts itself'; exception when check_violation then null; end;
  if (select count(*) from padel.official_rules where edition is null or reference is null) <> 0 then raise exception 'rule with no edition'; end if;
  if (select count(*) from padel.shot_selection_rules) < 30 or (select count(*) from padel.movements) < 15 then raise exception 'engine content missing'; end if;
  if (select sum(items) from padel.population where state in ('approved','coach_reviewed')) > 0 then raise exception 'seed claims a review'; end if;
end $$;
insert into padel.player(id, owner_id, profile) values ('p1','00000000-0000-0000-0000-000000000002','{}'), ('p2','00000000-0000-0000-0000-000000000003','{}');
set role authenticated;
select set_config('request.jwt.claims', '{"sub":"00000000-0000-0000-0000-000000000002"}', false);
do $$ declare n int; begin
  select count(*) into n from padel.player; if n <> 1 then raise exception 'player sees someone else'; end if;
  delete from padel.player where id = 'p2'; get diagnostics n = row_count; if n <> 0 then raise exception 'player deletes someone else'; end if;
  begin insert into padel.match(id,owner_id,player_id,status,context) values ('m1','00000000-0000-0000-0000-000000000002','p2','done','{}'); raise exception 'match on another owner''s player'; exception when foreign_key_violation then null; end;
  begin insert into padel.player(id,owner_id,profile) values ('p3','00000000-0000-0000-0000-000000000003','{}'); raise exception 'insert for another owner'; exception when insufficient_privilege then null; end;
  if not exists (select from padel.official_rules where id = 'gkb.l.return.no_volley') then raise exception 'rules not readable'; end if;
end $$;
reset role;
delete from padel.player;
-- The motion library
insert into padel.motion_assets(id,shot,variation,name_ar,name_en,hand,start_pose,duration_s,root_motion_m,space_m,made_by,source,licence,commercial,validation) values
  ('t.ok','footwork','split_step','س','split','right','ready',0.7,'[0,0,0]','[1,1]','procedural','ours','ours','yes','auto_passed'),
  ('t.bad','footwork','split_step','س','split','right','ready',0.7,'[0,0,0]','[1,1]','procedural','ours','ours','yes','auto_failed');
do $$ begin
  begin insert into padel.motion_assets(id,shot,variation,name_ar,name_en,hand,start_pose,duration_s,root_motion_m,space_m,made_by,source,licence,commercial) values ('t.x','smash','flat','س','s','right','ready',1,'[]','[]','marker_mocap','somewhere','?','yes'); raise exception 'motion capture with no source'; exception when check_violation then null; end;
  begin update padel.motion_assets set coach_status = 'approved' where id = 't.ok'; raise exception 'coach approval with no name'; exception when check_violation then null; end;
end $$;
set role authenticated;
select set_config('request.jwt.claims', '{"sub":"00000000-0000-0000-0000-000000000002"}', false);
do $$ declare n int; begin
  if (select string_agg(id, ',') from padel.motion_assets) <> 't.ok' then raise exception 'player sees a failed motion'; end if;
  update padel.motion_assets set name_en = 'x'; get diagnostics n = row_count; if n <> 0 then raise exception 'player can edit a motion'; end if;
end $$;
reset role;
delete from padel.motion_assets where id like 't.%';
select 'all checks passed' result;
