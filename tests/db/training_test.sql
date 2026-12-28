-- MagicBook 3.0: special-card, practice-progress, backup and season-calendar regression checks.
insert into auth.users values ('33333333-3333-3333-3333-333333333333')
on conflict do nothing;
set role authenticated;
set request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';

do $$
declare
  card_cat uuid;
  trick_cat uuid;
  coin_cat uuid;
  coin_id uuid := gen_random_uuid();
  deck_id uuid := gen_random_uuid();
  v_trick_id uuid := gen_random_uuid();
  dump jsonb;
  season_id uuid;
begin
  select id into card_cat from public.categories where kind='prop' and name='Колода карт' limit 1;
  select id into trick_cat from public.categories where kind='trick' and name='Карточные' limit 1;
  select id into coin_cat from public.categories where kind='prop' and name='Монеты' limit 1;
  insert into public.props(id,name,category_id,quantity,availability)
    values(deck_id,'Bicycle Training Deck',card_cat,1,'in_stock'),
          (coin_id,'Training Coin',coin_cat,1,'in_stock');
  begin
    insert into public.prop_special_cards(deck_prop_id,kind) values(coin_id,'duplicate');
    assert false, 'special cards can only belong to card decks';
  exception when check_violation then null; end;
  perform public.save_trick(jsonb_build_object('id',v_trick_id,'name','Training Trick',
    'category_id',trick_cat,'status','new'));
  insert into public.prop_special_cards(deck_prop_id,kind) values(deck_id,'duplicate');
  perform public.set_trick_special_requirements(v_trick_id,
    jsonb_build_array(jsonb_build_object('kind','duplicate','custom_name',null)));
  insert into public.trick_training(trick_id,repetitions) values(v_trick_id,10);
  perform public.set_deck_practice(v_trick_id,deck_id,'Bicycle Training Deck',true);
  perform public.set_deck_practice(v_trick_id,deck_id,'Bicycle Training Deck',true);
  assert (select count(*) from public.prop_special_cards where deck_prop_id=deck_id)=1, 'one special card stored';
  assert (select count(*) from public.trick_special_card_requirements where trick_id=v_trick_id)=1, 'one requirement stored';
  assert (select repetitions from public.trick_training where trick_id=v_trick_id)=10, 'base progress stored';
  assert (select count(*) from public.trick_training_decks where trick_id=v_trick_id and completed_at is not null)=1,
    'deck practice is retry-safe';

  dump := jsonb_build_object(
    'categories',(select jsonb_agg(x) from public.categories x),
    'tricks',(select jsonb_agg(x) from public.tricks x),
    'props',(select jsonb_agg(x) from public.props x),
    'prop_special_cards',(select jsonb_agg(x) from public.prop_special_cards x),
    'trick_special_card_requirements',(select jsonb_agg(x) from public.trick_special_card_requirements x),
    'trick_training',(select jsonb_agg(x) from public.trick_training x),
    'trick_training_decks',(select jsonb_agg(x) from public.trick_training_decks x));
  perform public.restore_backup(dump);
  perform public.restore_backup(dump);
  assert (select count(*) from public.prop_special_cards where deck_prop_id=deck_id)=1, 'backup restores special cards once';
  assert (select count(*) from public.trick_training_decks where trick_id=v_trick_id)=1, 'backup restores deck practice once';

  season_id := public.ensure_current_season();
  if current_date between
      (case when extract(month from current_date)>=12 then make_date(extract(year from current_date)::int,12,1)
            else make_date(extract(year from current_date)::int-1,12,1) end)
      and
      (case when extract(month from current_date)>=12 then make_date(extract(year from current_date)::int+1,2,28)
            else make_date(extract(year from current_date)::int,2,28) end) then
    assert season_id is not null, 'winter season is active inside its date window';
    assert (select period_end from public.seasons where id=season_id) =
      (select make_date(extract(year from period_start)::int+1,2,28) from public.seasons where id=season_id),
      'winter season always ends February 28';
  else
    assert season_id is null, 'no active winter season outside the date window';
  end if;
end $$;

set request.jwt.claim.sub = '33333333-3333-3333-3333-333333333333';
do $$
begin
  assert (select count(*) from public.prop_special_cards)=0, 'another account cannot read special cards';
  assert (select count(*) from public.trick_training)=0, 'another account cannot read training';
end $$;

reset role;
do $$
begin
  assert has_table_privilege('authenticated','public.prop_special_cards','select'), 'explicit authenticated grants';
  assert has_table_privilege('authenticated','public.trick_training','insert'), 'training insert grant';
  assert has_table_privilege('authenticated','public.trick_training_decks','update'), 'deck progress update grant';
end $$;
select 'TRAINING AND SEASON DB TESTS PASSED' as result;
