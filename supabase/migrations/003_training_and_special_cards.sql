-- MagicBook 3.0: additive special-card and persistent practice model.
-- Apply after 002_magicbook_2.sql. Existing data/auth/owner records are preserved.
create table if not exists public.prop_special_cards (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  deck_prop_id uuid not null,
  kind text not null check (kind in ('double_face','rainbow_double_back','blank','double_back','duplicate','custom')),
  custom_name text,
  notes text,
  created_at timestamptz not null default now(),
  unique (id, owner_id),
  foreign key (deck_prop_id, owner_id) references public.props(id, owner_id) on delete cascade,
  check ((kind = 'custom' and length(trim(coalesce(custom_name,''))) between 1 and 120)
      or (kind <> 'custom' and custom_name is null))
);
create index if not exists prop_special_cards_deck_idx on public.prop_special_cards(owner_id, deck_prop_id);
create unique index if not exists prop_special_cards_unique_label
  on public.prop_special_cards(owner_id, deck_prop_id, kind, coalesce(custom_name,''));

create table if not exists public.trick_special_card_requirements (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  trick_id uuid not null,
  kind text not null check (kind in ('double_face','rainbow_double_back','blank','double_back','duplicate','custom')),
  custom_name text,
  created_at timestamptz not null default now(),
  unique (id, owner_id),
  foreign key (trick_id, owner_id) references public.tricks(id, owner_id) on delete cascade,
  check ((kind = 'custom' and length(trim(coalesce(custom_name,''))) between 1 and 120)
      or (kind <> 'custom' and custom_name is null))
);
create unique index if not exists trick_special_card_requirements_unique
  on public.trick_special_card_requirements(owner_id, trick_id, kind, coalesce(custom_name,''));

create table if not exists public.trick_training (
  trick_id uuid primary key,
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  repetitions smallint not null default 0 check (repetitions between 0 and 20),
  started_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  foreign key (trick_id, owner_id) references public.tricks(id, owner_id) on delete cascade
);
create table if not exists public.trick_training_decks (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  trick_id uuid not null,
  deck_prop_id uuid,
  deck_name_snapshot text not null,
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  foreign key (trick_id, owner_id) references public.tricks(id, owner_id) on delete cascade,
  foreign key (deck_prop_id, owner_id) references public.props(id, owner_id) on delete set null (deck_prop_id)
);
create unique index if not exists trick_training_decks_active_unique
  on public.trick_training_decks(owner_id, trick_id, deck_prop_id) where deck_prop_id is not null;
create index if not exists trick_training_decks_trick_idx on public.trick_training_decks(owner_id, trick_id);

create or replace function public.mb_validate_card_deck() returns trigger
language plpgsql security invoker set search_path = ''
as $$
begin
  if new.deck_prop_id is not null and not exists (
    select 1 from public.props p join public.categories c on c.id=p.category_id
    where p.id=new.deck_prop_id and p.owner_id=auth.uid() and c.name='Колода карт' and c.kind='prop'
  ) then
    raise exception 'special_cards_require_a_deck' using errcode='23514';
  end if;
  return new;
end $$;
create trigger prop_special_cards_validate_deck
  before insert or update of deck_prop_id on public.prop_special_cards
  for each row execute function public.mb_validate_card_deck();
create trigger trick_training_decks_validate_deck
  before insert or update of deck_prop_id on public.trick_training_decks
  for each row execute function public.mb_validate_card_deck();

create or replace function public.mb_training_touch() returns trigger
language plpgsql set search_path = ''
as $$ begin new.updated_at := now(); return new; end $$;
drop trigger if exists mb_training_touch on public.trick_training;
create trigger mb_training_touch before update on public.trick_training
  for each row execute function public.mb_training_touch();

do $$
declare t text;
begin
  foreach t in array array['prop_special_cards','trick_special_card_requirements','trick_training','trick_training_decks'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('create policy owner_all on public.%I for all to authenticated
      using (owner_id = (select auth.uid()) and (select public.is_owner()))
      with check (owner_id = (select auth.uid()) and (select public.is_owner()))', t);
    execute format('revoke all on public.%I from anon', t);
    execute format('grant select, insert, update, delete on public.%I to authenticated', t);
  end loop;
end $$;

create or replace function public.set_trick_special_requirements(p_trick uuid, p_items jsonb) returns void
language plpgsql security invoker set search_path = ''
as $$
begin
  if not exists (select 1 from public.tricks where id = p_trick and owner_id = auth.uid()) then
    raise exception 'trick_not_found_or_forbidden';
  end if;
  delete from public.trick_special_card_requirements where trick_id = p_trick and owner_id = auth.uid();
  insert into public.trick_special_card_requirements(owner_id, trick_id, kind, custom_name)
  select auth.uid(), p_trick, x.kind, nullif(trim(x.custom_name),'')
  from jsonb_to_recordset(coalesce(p_items, '[]'::jsonb)) as x(kind text, custom_name text)
  on conflict do nothing;
end $$;

create or replace function public.set_deck_practice(p_trick uuid, p_deck uuid, p_name text, p_completed boolean) returns void
language plpgsql security invoker set search_path = ''
as $$
begin
  if not exists (select 1 from public.tricks where id = p_trick and owner_id = auth.uid()) then
    raise exception 'trick_not_found_or_forbidden';
  end if;
  if p_completed then
    insert into public.trick_training_decks(owner_id, trick_id, deck_prop_id, deck_name_snapshot, completed_at)
    values (auth.uid(), p_trick, p_deck, p_name, now())
    on conflict (owner_id, trick_id, deck_prop_id) where deck_prop_id is not null
    do update set deck_name_snapshot = excluded.deck_name_snapshot, completed_at = excluded.completed_at;
  else
    update public.trick_training_decks set completed_at = null, deck_name_snapshot = p_name
    where owner_id = auth.uid() and trick_id = p_trick and deck_prop_id = p_deck;
  end if;
end $$;

-- Winter season dates: December 1 through February 28 (not February 29).
alter table public.seasons add column if not exists period_start date;
alter table public.seasons add column if not exists period_end date;
update public.seasons
set period_start = case when extract(month from started_at) >= 12
  then make_date(extract(year from started_at)::int, 12, 1)
  else make_date(extract(year from started_at)::int - 1, 12, 1) end,
    period_end = (case when extract(month from started_at) >= 12
  then make_date(extract(year from started_at)::int, 12, 1)
  else make_date(extract(year from started_at)::int - 1, 12, 1) end + interval '2 months 27 days')::date
where period_start is null or period_end is null;

create or replace function public.ensure_current_season() returns uuid
language plpgsql security invoker set search_path = ''
as $$
declare
  v_start date;
  v_end date;
  v_active public.seasons;
  v_id uuid;
  v_year int;
begin
  if auth.uid() is null or not public.is_owner() then raise exception 'not the owner'; end if;
  v_year := extract(year from current_date)::int;
  v_start := case when extract(month from current_date) >= 12 then make_date(v_year,12,1)
                  else make_date(v_year - 1,12,1) end;
  v_end := make_date(extract(year from v_start)::int + 1, 2, 28);
  select * into v_active from public.seasons
    where owner_id = auth.uid() and status = 'active' for update;
  if current_date < v_start or current_date > v_end then
    if found then
      update public.seasons set status='archived', ended_at=now(),
        final_points=(select coalesce(sum(points),0) from public.season_events where season_id=v_active.id)
        where id=v_active.id;
    end if;
    return null;
  end if;
  if found and v_active.period_start = v_start and v_active.period_end = v_end then
    return v_active.id;
  end if;
  if found then
    update public.seasons set status='archived', ended_at=now(),
      final_points=(select coalesce(sum(points),0) from public.season_events where season_id=v_active.id)
      where id=v_active.id;
  end if;
  insert into public.seasons(owner_id, number, name_ru, name_en, period_start, period_end)
  values (auth.uid(),
    coalesce((select max(number) from public.seasons where owner_id=auth.uid()),0)+1,
    'Зимний сезон ' || extract(year from v_start)::int || '–' || (extract(year from v_start)::int + 1),
    'Winter Season ' || extract(year from v_start)::int || '–' || (extract(year from v_start)::int + 1),
    v_start, v_end)
  returning id into v_id;
  return v_id;
end $$;

-- Keep the expanded data inside the existing backup/restore workflow.
create or replace function public.restore_backup(p jsonb) returns void
  language plpgsql security invoker set search_path = ''
as $$
declare t text; keys text; cols text; sets text;
begin
  if not public.is_owner() then raise exception 'not the owner'; end if;
  perform set_config('magicbook.restoring', 'on', true);
  delete from public.categories c
   where not exists (select 1 from public.tricks x where x.category_id = c.id)
     and not exists (select 1 from public.props x where x.category_id = c.id)
     and not exists (select 1 from jsonb_array_elements(coalesce(p->'categories', '[]')) j where (j->>'id')::uuid = c.id);
  foreach t in array array['categories','tricks','props','prop_special_cards','trick_formats','trick_props',
    'trick_special_card_requirements','trick_training','trick_training_decks','routines','routine_tricks',
    'combos','combo_tricks','show_events','performances','performance_props','trick_ratings','videos','seasons','season_events'] loop
    keys := case t when 'trick_formats' then 'trick_id,format' when 'trick_props' then 'trick_id,prop_id'
      when 'performance_props' then 'performance_id,prop_id' when 'trick_ratings' then 'trick_id'
      when 'trick_training' then 'trick_id' else 'id' end;
    select string_agg(quote_ident(column_name),',' order by ordinal_position),
           string_agg(format('%I = excluded.%I',column_name,column_name),',' order by ordinal_position)
      into cols,sets from information_schema.columns where table_schema='public' and table_name=t;
    execute format('insert into public.%1$I (%2$s) select %2$s from jsonb_populate_recordset(null::public.%1$I,
      (select coalesce(jsonb_agg(e || jsonb_build_object(''owner_id'',auth.uid())),''[]'')
       from jsonb_array_elements(coalesce($1->%1$L,''[]'')) e))
      on conflict (%3$s) do update set %4$s',t,cols,keys,sets) using p;
  end loop;
  perform set_config('magicbook.restoring','off',true);
end $$;

revoke execute on function public.mb_training_touch(), public.mb_validate_card_deck(), public.set_trick_special_requirements(uuid,jsonb),
  public.set_deck_practice(uuid,uuid,text,boolean), public.ensure_current_season() from public, anon;
grant execute on function public.set_trick_special_requirements(uuid,jsonb),
  public.set_deck_practice(uuid,uuid,text,boolean), public.ensure_current_season() to authenticated;
