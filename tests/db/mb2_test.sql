-- MagicBook 2.0 rules in the database: season points, shows, routines, gimmick -> deck, backup. Runs after rls_test.sql.
reset role;
set role authenticated;
set request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';

create function pg_temp.pts() returns bigint language sql as
  $$ select coalesce(sum(e.points), 0) from public.season_events e join public.seasons s on s.id = e.season_id where s.status = 'active' $$;

do $$
declare
  cat uuid; pcat uuid; base bigint;
  t1 uuid := gen_random_uuid(); t2 uuid := gen_random_uuid(); t3 uuid := gen_random_uuid();
  deck uuid := gen_random_uuid(); gim uuid := gen_random_uuid();
  pf uuid := gen_random_uuid(); sh uuid := gen_random_uuid(); c1 uuid := gen_random_uuid(); c2 uuid := gen_random_uuid();
  i1 uuid := gen_random_uuid(); i2 uuid := gen_random_uuid(); s1 uuid; s2 uuid; dump jsonb; n_events bigint;
begin
  select id into cat from categories where name = 'Карточные';
  select id into pcat from categories where name = 'Колода карт';
  assert (select count(*) from seasons where status = 'active' and number = 1 and name_en = 'Winter Illusion') = 1, 'Season 01 exists';
  base := pg_temp.pts();

  -- learned: +1 once per season, only on a status change
  perform save_trick(jsonb_build_object('id', t1, 'name', 'A', 'category_id', cat, 'status', 'learning', 'formats', jsonb_build_array('table')));
  perform save_trick(jsonb_build_object('id', t2, 'name', 'B', 'category_id', cat, 'status', 'learned'));
  assert pg_temp.pts() = base, 'creating a trick (even as learned) earns nothing';
  assert (select array_agg(format) from trick_formats where trick_id = t1) = array['table'], 'format "on the table"';
  perform save_trick(jsonb_build_object('id', t1, 'name', 'A', 'category_id', cat, 'status', 'learned'));
  assert pg_temp.pts() = base + 1, 'learning a trick gives +1';
  perform save_trick(jsonb_build_object('id', t1, 'name', 'A2', 'category_id', cat, 'status', 'learned'));
  update tricks set status = 'learning' where id = t1;
  update tricks set status = 'learned' where id = t1;
  assert pg_temp.pts() = base + 1, 'no points for editing or toggling the status again';

  -- new fields are kept when a caller does not send them
  perform save_trick(jsonb_build_object('id', t1, 'name', 'A', 'category_id', cat, 'status', 'learned',
    'prep_level', 'long', 'routine_ok', true, 'routine_multi', false));
  perform save_trick(jsonb_build_object('id', t1, 'name', 'A', 'category_id', cat, 'status', 'learned'));
  assert (select prep_level from tricks where id = t1) = 'long' and (select routine_ok from tricks where id = t1),
    'an older client cannot blank the new fields';
  begin update tricks set prep_level = 'huge' where id = t1; assert false, 'prep level is quick or long';
  exception when check_violation then null; end;

  -- performances: +3, once, edits and retries earn nothing, delete takes the points back
  perform save_performance(jsonb_build_object('id', pf, 'trick_id', t1, 'performed_at', now()));
  perform save_performance(jsonb_build_object('id', pf, 'trick_id', t1, 'performed_at', now(), 'place', 'Cafe'));
  assert pg_temp.pts() = base + 4, 'a show gives +3 once';
  delete from performances where id = pf;
  assert pg_temp.pts() = base + 1, 'deleting the show removes its points';

  -- a whole program: +5 and +3 per performed trick, retry-safe, deletable as one
  perform save_show(jsonb_build_object('id', sh, 'kind', 'program', 'title', 'Evening', 'performed_at', now(), 'place', 'Home',
    'items', jsonb_build_array(jsonb_build_object('trick_id', t1), jsonb_build_object('trick_id', t2))));
  perform save_show(jsonb_build_object('id', sh, 'kind', 'program', 'title', 'Evening', 'performed_at', now(),
    'items', jsonb_build_array(jsonb_build_object('trick_id', t1))));
  assert pg_temp.pts() = base + 1 + 5 + 3 + 3, 'program: +5 and +3 per trick, once';
  assert (select count(*) from performances where show_event_id = sh and place = 'Home') = 2, 'every shown trick gets a journal row';
  begin perform save_show(jsonb_build_object('id', gen_random_uuid(), 'kind', 'program', 'title', 'x', 'performed_at', now(), 'items', '[]'::jsonb));
    assert false, 'a show needs a trick'; exception when others then
      if sqlerrm like 'a show needs%' then null; else raise; end if; end;
  delete from show_events where id = sh;
  assert (select count(*) from performances where show_event_id = sh) = 0 and pg_temp.pts() = base + 1, 'deleting a show cleans rows and points';

  -- routines
  insert into combos (id, name) values (c1, 'R1'), (c2, 'R2');
  begin insert into combo_tricks (combo_id, trick_id, position) values (c1, t2, 1); assert false, 'trick not marked for routines';
  exception when check_violation then null; end;
  update tricks set routine_ok = true where id in (t1, t2);
  insert into combo_tricks (id, combo_id, trick_id, position) values (i1, c1, t1, 5), (i2, c1, t2, 6);
  begin insert into combo_tricks (combo_id, trick_id, position) values (c1, t1, 9); assert false, 'no duplicate inside a routine';
  exception when unique_violation then null; end;
  begin insert into combo_tricks (combo_id, trick_id, position) values (c2, t1, 1); assert false, 'one routine only by default';
  exception when check_violation then null; end;
  update tricks set routine_multi = true where id = t1;
  insert into combo_tricks (combo_id, trick_id, position) values (c2, t1, 1);
  perform reorder_combo(c1, array[i2, i1]);
  assert (select position from combo_tricks where id = i2) = 1 and (select position from combo_tricks where id = i1) = 2, 'reorder';
  delete from combos where id = c2;
  assert exists (select 1 from tricks where id = t1), 'removing a routine keeps the trick';

  -- gimmick -> deck
  insert into props (id, name, category_id) values (deck, 'Bicycle Red', pcat);
  insert into props (id, name, category_id, parent_prop_id) values (gim, 'Gimmick A', pcat, deck);
  begin update props set parent_prop_id = id where id = gim; assert false, 'not its own parent';
  exception when check_violation then null; end;
  delete from props where id = deck;
  assert (select parent_prop_id from props where id = gim) is null, 'deleting a deck unlinks, keeps the gimmick';

  -- ratings
  insert into trick_ratings (trick_id, surprise, tech_difficulty, compact) values (t1, 4, 5, 3);
  begin update trick_ratings set wow = 6 where trick_id = t1; assert false, 'rating 1..5'; exception when check_violation then null; end;

  -- season points are rule-bound
  begin insert into season_events (season_id, kind, points, trick_id) select id, 'learned', 99, t2 from seasons where status = 'active';
    assert false, 'points fixed by kind'; exception when check_violation then null; end;

  -- backup round trip keeps events once (no double awards while restoring)
  perform save_show(jsonb_build_object('id', sh, 'kind', 'routine', 'combo_id', c1, 'title', 'R1', 'performed_at', now(),
    'items', jsonb_build_array(jsonb_build_object('trick_id', t1))));
  base := pg_temp.pts(); n_events := (select count(*) from season_events);
  select jsonb_build_object('categories', (select jsonb_agg(x) from categories x), 'tricks', (select jsonb_agg(x) from tricks x),
    'props', (select jsonb_agg(x) from props x), 'combos', (select jsonb_agg(x) from combos x),
    'combo_tricks', (select jsonb_agg(x) from combo_tricks x), 'show_events', (select jsonb_agg(x) from show_events x),
    'performances', (select jsonb_agg(x) from performances x), 'trick_ratings', (select jsonb_agg(x) from trick_ratings x),
    'seasons', (select jsonb_agg(x) from seasons x), 'season_events', (select jsonb_agg(x) from season_events x)) into dump;
  delete from tricks; delete from combos; delete from show_events; delete from seasons;
  perform restore_backup(dump);
  perform restore_backup(dump);
  assert (select count(*) from season_events) = n_events and pg_temp.pts() = base, 'restore does not double the points';
  assert (select count(*) from combo_tricks) = 2 and (select count(*) from show_events) = 1, 'restore brings routines and shows back';

  -- next season: totals frozen, new count from zero, mastery data untouched
  select id into s1 from seasons where status = 'active';
  s2 := start_next_season('Весна', 'Spring', 3);
  assert (select status from seasons where id = s1) = 'archived' and (select final_points from seasons where id = s1) = base
     and (select final_level from seasons where id = s1) = 3, 'season archived with its totals';
  assert (select number from seasons where id = s2) = 2 and pg_temp.pts() = 0, 'the next season starts from zero';
  assert (select count(*) from performances) >= 1, 'journal is untouched';
  update tricks set status = 'learning' where id = t1;
  update tricks set status = 'learned' where id = t1;
  assert pg_temp.pts() = 1, 'a trick can earn its +1 again in a new season';
  begin insert into seasons (number, name_ru, name_en) values (9, 'x', 'x'); assert false, 'one active season';
  exception when unique_violation then null; end;
end $$;

-- the second account sees nothing of the new tables
set request.jwt.claim.sub = '22222222-2222-2222-2222-222222222222';
do $$ begin
  assert (select count(*) from combos) + (select count(*) from combo_tricks) + (select count(*) from show_events)
       + (select count(*) from seasons) + (select count(*) from season_events) = 0, 'no foreign rows';
  begin insert into seasons (number, name_ru, name_en) values (1, 'x', 'x'); assert false, 'cannot write';
  exception when insufficient_privilege then null; end;
end $$;

reset role; set role anon;
do $$ begin
  begin perform count(*) from public.seasons; assert false, 'anon must not read';
  exception when insufficient_privilege then null; end;
end $$;
select 'MB2 DB TESTS PASSED' as result;
