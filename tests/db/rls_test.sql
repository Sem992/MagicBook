-- Run after stubs.sql + migration. Any failed assert aborts with an error (psql -v ON_ERROR_STOP=1).
insert into auth.users values ('11111111-1111-1111-1111-111111111111'), ('22222222-2222-2222-2222-222222222222');
set role authenticated;
set request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';

do $$
declare
  cat uuid; pcat uuid;
  tr uuid := gen_random_uuid(); pr uuid := gen_random_uuid(); pf uuid := gen_random_uuid(); rt uuid := gen_random_uuid();
  a uuid := gen_random_uuid(); dump jsonb;
begin
  assert public.claim_owner(), 'first user claims the app';
  assert (select count(*) from categories) = 13, 'default categories';
  select id into cat from categories where name = 'Карточные';
  select id into pcat from categories where name = 'Колода карт';
  insert into props (id, name, category_id) values (pr, 'Bicycle', pcat);

  perform save_trick(jsonb_build_object('id', tr, 'name', 'Ambitious', 'category_id', cat, 'status', 'new',
    'formats', jsonb_build_array('closeup'), 'audiences', jsonb_build_array('one'),
    'main_props', jsonb_build_array(pr), 'extra_props', jsonb_build_array(pr)));
  perform save_trick(jsonb_build_object('id', tr, 'name', 'Ambitious 2', 'category_id', cat, 'status', 'learned',
    'formats', jsonb_build_array('micro'), 'main_props', jsonb_build_array(pr)));
  assert (select count(*) from tricks) = 1, 'saving the same id twice makes one trick';
  assert (select array_agg(format) from trick_formats) = array['micro'], 'formats replaced';
  assert (select count(*) from trick_props) = 1;

  perform save_performance(jsonb_build_object('id', pf, 'trick_id', tr, 'performed_at', now(), 'prop_ids', jsonb_build_array(pr)));
  perform save_performance(jsonb_build_object('id', pf, 'trick_id', tr, 'performed_at', now(), 'prop_ids', jsonb_build_array(pr)));
  assert (select count(*) from performances) = 1 and (select count(*) from performance_props) = 1, 'no duplicate shows';

  begin delete from props where id = pr; assert false, 'prop with history must not be deletable';
  exception when foreign_key_violation then null; end;

  insert into trick_ratings (trick_id, effect) values (tr, 5);
  insert into videos (trick_id, title, url) values (tr, 'v', 'https://example.com/v');
  begin insert into videos (trick_id, title) values (tr, 'empty'); assert false, 'video needs a source';
  exception when check_violation then null; end;
  begin update tricks set tutorial_url = 'javascript:alert(1)'; assert false, 'only http links';
  exception when check_violation then null; end;

  insert into routines (id, name) values (rt, 'Friends');
  insert into routine_tricks (id, routine_id, trick_id, position) values (a, rt, tr, 5);
  perform reorder_routine(rt, array[a]);
  assert (select position from routine_tricks) = 1;
  insert into storage.objects (bucket_id, name) values ('magicbook', '11111111-1111-1111-1111-111111111111/videos/a.mp4');
  begin insert into storage.objects (bucket_id, name) values ('magicbook', 'someone-else/a.mp4'); assert false, 'foreign folder';
  exception when insufficient_privilege then null; end;

  -- backup -> wipe -> restore
  select jsonb_build_object(
    'categories', (select jsonb_agg(x) from categories x), 'tricks', (select jsonb_agg(x) from tricks x),
    'props', (select jsonb_agg(x) from props x), 'trick_formats', (select jsonb_agg(x) from trick_formats x),
    'trick_props', (select jsonb_agg(x) from trick_props x), 'performances', (select jsonb_agg(x) from performances x),
    'performance_props', (select jsonb_agg(x) from performance_props x), 'trick_ratings', (select jsonb_agg(x) from trick_ratings x),
    'videos', (select jsonb_agg(x) from videos x), 'routines', (select jsonb_agg(x) from routines x),
    'routine_tricks', (select jsonb_agg(x) from routine_tricks x)) into dump;
  delete from tricks; delete from props; delete from routines; delete from categories;
  insert into categories (kind, name) values ('trick', 'Карточные');  -- same name as in the backup, other id
  perform restore_backup(dump);
  perform restore_backup(dump);
  assert (select count(*) from tricks) = 1 and (select count(*) from performances) = 1
     and (select count(*) from videos) = 1 and (select count(*) from routine_tricks) = 1
     and (select count(*) from categories) = 13, 'restore brings everything back once';

  delete from tricks;
  assert (select count(*) from performances) = 0 and (select count(*) from videos) = 0
     and (select count(*) from routine_tricks) = 0, 'deleting a trick cleans its links';
  assert (select count(*) from props) = 1, 'inventory survives';
end $$;

-- a second account gets nothing
set request.jwt.claim.sub = '22222222-2222-2222-2222-222222222222';
do $$ begin
  assert not public.claim_owner(), 'second user cannot claim';
  assert (select count(*) from props) = 0 and (select count(*) from categories) = 0, 'sees no data';
  assert (select count(*) from storage.objects) = 0, 'sees no files';
  begin insert into categories (kind, name) values ('trick', 'x'); assert false, 'cannot write';
  exception when insufficient_privilege then null; end;
end $$;

reset role; set role anon;
do $$ begin
  assert public.has_owner(), 'anon may ask whether setup is done';
  begin perform count(*) from public.tricks; assert false, 'anon must not read';
  exception when insufficient_privilege then null; end;
end $$;
select 'DB TESTS PASSED' as result;
