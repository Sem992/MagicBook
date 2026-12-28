-- MagicBook 2.0: 14-criteria ratings, "on the table" format, preparation level, routines, gimmick -> deck links,
-- show events (a whole program / routine performed) and seasons with a verifiable points history.
-- Additive only: no column or table is dropped, no row is rewritten except the explicit rating conversion below,
-- so the previous version of the app keeps working while this is applied.
--
-- Naming: the table `routines` (+ `routine_tricks`) holds what the app calls «Программы».
-- The new «Рутины» live in `combos` (+ `combo_tricks`).

-- tricks ---------------------------------------------------------------------------------

alter table public.tricks
  add column prep_level text check (prep_level in ('quick', 'long')),      -- null = not chosen yet, never guessed
  add column routine_ok boolean default false,                              -- «Подходит для рутины»
  add column routine_multi boolean default false;                           -- «Можно использовать в нескольких рутинах»

alter table public.trick_formats drop constraint trick_formats_format_check;
alter table public.trick_formats add constraint trick_formats_format_check
  check (format in ('micro', 'closeup', 'stage', 'mental', 'table'));

-- ratings: 14 criteria ---------------------------------------------------------------------
-- effect, reliability, improv and appeal keep their columns. `ease` stays as it was (legacy, no longer shown).

alter table public.trick_ratings
  add column surprise smallint check (surprise between 1 and 5),
  add column beauty smallint check (beauty between 1 and 5),
  add column impossible smallint check (impossible between 1 and 5),
  add column memorable smallint check (memorable between 1 and 5),
  add column wow smallint check (wow between 1 and 5),
  add column interactive smallint check (interactive between 1 and 5),
  add column tech_difficulty smallint check (tech_difficulty between 1 and 5),   -- 1 very simple .. 5 very hard; not part of the quality mean
  add column prep_speed smallint check (prep_speed between 1 and 5),
  add column versatility smallint check (versatility between 1 and 5),
  add column compact smallint check (compact between 1 and 5);

-- the old "ease of performing" (5 = easy) is the same axis as technical difficulty read the other way round
update public.trick_ratings set tech_difficulty = 6 - ease where ease is not null and tech_difficulty is null;

-- gimmick -> the specific deck it belongs to ------------------------------------------------

alter table public.props add column parent_prop_id uuid;
alter table public.props add constraint props_parent_fk foreign key (parent_prop_id, owner_id)
  references public.props (id, owner_id) on delete set null (parent_prop_id);
alter table public.props add constraint props_parent_not_self check (parent_prop_id is distinct from id);
create index on public.props (parent_prop_id);

-- routines («Рутины») ----------------------------------------------------------------------

create table public.combos (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  name text not null check (length(trim(name)) between 1 and 200),
  description text,
  show_type text,
  cover_path text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, owner_id)
);

create table public.combo_tricks (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid(),
  combo_id uuid not null,
  trick_id uuid not null,
  position int not null,
  comment text,
  duration_sec int check (duration_sec between 1 and 86400),
  unique (combo_id, trick_id),                                -- a trick appears once inside one routine
  foreign key (combo_id, owner_id) references public.combos (id, owner_id) on delete cascade,
  foreign key (trick_id, owner_id) references public.tricks (id, owner_id) on delete cascade
);
create index on public.combo_tricks (trick_id);

-- a trick must be marked for routines, and may sit in a second routine only if it allows that
create function public.check_combo_trick() returns trigger language plpgsql set search_path = ''
as $$
declare t record;
begin
  if current_setting('magicbook.restoring', true) = 'on' then return new; end if;
  select routine_ok, routine_multi into t from public.tricks where id = new.trick_id and owner_id = new.owner_id;
  if not coalesce(t.routine_ok, false) then
    raise exception 'combo_trick_not_allowed: the trick is not marked as suitable for routines' using errcode = '23514';
  end if;
  if not coalesce(t.routine_multi, false) and exists (
       select 1 from public.combo_tricks where trick_id = new.trick_id and combo_id <> new.combo_id) then
    raise exception 'combo_trick_in_use: the trick is already in another routine' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger check_combo_trick before insert on public.combo_tricks
  for each row execute function public.check_combo_trick();

create function public.reorder_combo(p_combo uuid, p_items uuid[]) returns void
  language sql security invoker set search_path = ''
as $$
  update public.combo_tricks ct set position = o.n
  from unnest(p_items) with ordinality as o(id, n)
  where ct.id = o.id and ct.combo_id = p_combo;
$$;

-- show events: a whole program / routine performed for real ------------------------------------
-- Every trick that was really performed also gets its own row in `performances` (show_event_id points here),
-- so the journal stays the single source of truth for counts, mastery and season points.

create table public.show_events (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  kind text not null check (kind in ('program', 'routine')),
  program_id uuid,
  combo_id uuid,
  title text not null,
  performed_at timestamptz not null,
  place text,
  audience_name text,
  spectators int check (spectators between 0 and 1000000),
  comment text,
  created_at timestamptz not null default now(),
  unique (id, owner_id),
  foreign key (program_id, owner_id) references public.routines (id, owner_id) on delete set null (program_id),
  foreign key (combo_id, owner_id) references public.combos (id, owner_id) on delete set null (combo_id)
);
create index on public.show_events (owner_id, performed_at desc);

alter table public.performances add column show_event_id uuid;
alter table public.performances add constraint performances_show_event_fk foreign key (show_event_id, owner_id)
  references public.show_events (id, owner_id) on delete cascade;
create index on public.performances (show_event_id);

-- seasons -------------------------------------------------------------------------------------
-- Points are never stored as one number: they are the sum of season_events. An event exists only while the
-- record that earned it exists (cascade), and unique indexes make every award happen at most once.

create table public.seasons (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  number int not null check (number >= 1),
  name_ru text not null,
  name_en text not null,
  status text not null default 'active' check (status in ('active', 'archived')),
  started_at timestamptz not null default now(),
  ended_at timestamptz,
  final_points int,
  final_level int,
  created_at timestamptz not null default now(),
  unique (owner_id, number),
  unique (id, owner_id)
);
create unique index seasons_one_active on public.seasons (owner_id) where status = 'active';

create table public.season_events (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  season_id uuid not null,
  kind text not null check (kind in ('learned', 'performance', 'show')),
  points smallint not null,
  trick_id uuid,
  performance_id uuid,
  show_event_id uuid,
  created_at timestamptz not null default now(),
  check (points = case kind when 'learned' then 1 when 'performance' then 3 else 5 end),
  check ((kind = 'learned' and trick_id is not null and performance_id is null and show_event_id is null)
      or (kind = 'performance' and performance_id is not null and trick_id is null and show_event_id is null)
      or (kind = 'show' and show_event_id is not null and trick_id is null and performance_id is null)),
  foreign key (season_id, owner_id) references public.seasons (id, owner_id) on delete cascade,
  foreign key (trick_id, owner_id) references public.tricks (id, owner_id) on delete cascade,
  foreign key (performance_id, owner_id) references public.performances (id, owner_id) on delete cascade,
  foreign key (show_event_id, owner_id) references public.show_events (id, owner_id) on delete cascade
);
create unique index season_events_learned on public.season_events (season_id, trick_id) where kind = 'learned';
create unique index season_events_performance on public.season_events (performance_id) where kind = 'performance';
create unique index season_events_show on public.season_events (show_event_id) where kind = 'show';
create index on public.season_events (season_id, created_at desc);

-- awards: +1 first time a trick becomes "learned" in the season (a status change, not creation),
-- +3 for each new performance row, +5 for each new show event. Updating a row never awards anything.
create function public.season_award() returns trigger language plpgsql set search_path = ''
as $$
declare s uuid;
begin
  if current_setting('magicbook.restoring', true) = 'on' then return null; end if;
  select id into s from public.seasons where owner_id = new.owner_id and status = 'active';
  if s is null then return null; end if;
  if tg_argv[0] = 'learned' then
    insert into public.season_events (owner_id, season_id, kind, points, trick_id)
      values (new.owner_id, s, 'learned', 1, new.id) on conflict do nothing;
  elsif tg_argv[0] = 'performance' then
    insert into public.season_events (owner_id, season_id, kind, points, performance_id)
      values (new.owner_id, s, 'performance', 3, new.id) on conflict do nothing;
  else
    insert into public.season_events (owner_id, season_id, kind, points, show_event_id)
      values (new.owner_id, s, 'show', 5, new.id) on conflict do nothing;
  end if;
  return null;
end $$;
create trigger season_learned after update of status on public.tricks
  for each row when (new.status = 'learned' and old.status is distinct from 'learned')
  execute function public.season_award('learned');
create trigger season_performance after insert on public.performances
  for each row execute function public.season_award('performance');
create trigger season_show after insert on public.show_events
  for each row execute function public.season_award('show');

-- closes the active season (its totals are frozen) and opens the next one
create function public.start_next_season(p_name_ru text, p_name_en text, p_level int) returns uuid
  language plpgsql security invoker set search_path = ''
as $$
declare cur public.seasons; v_id uuid;
begin
  if coalesce(trim(p_name_ru), '') = '' or coalesce(trim(p_name_en), '') = '' then raise exception 'season name is required'; end if;
  select * into cur from public.seasons where owner_id = auth.uid() and status = 'active' for update;
  if found then
    update public.seasons set status = 'archived', ended_at = now(), final_level = p_level,
      final_points = (select coalesce(sum(points), 0) from public.season_events where season_id = cur.id)
      where id = cur.id;
  end if;
  insert into public.seasons (number, name_ru, name_en)
    values (coalesce((select max(number) from public.seasons where owner_id = auth.uid()), 0) + 1, trim(p_name_ru), trim(p_name_en))
    returning id into v_id;
  return v_id;
end $$;

-- one program / routine performed: one show event + one performance per trick that was really shown
create function public.save_show(p jsonb) returns uuid
  language plpgsql security invoker set search_path = ''
as $$
declare v_id uuid := (p->>'id')::uuid; item jsonb; v_perf uuid;
begin
  if exists (select 1 from public.show_events where id = v_id) then return v_id; end if;   -- retry or double click
  if jsonb_array_length(coalesce(p->'items', '[]')) = 0 then raise exception 'a show needs at least one performed trick'; end if;
  insert into public.show_events (id, kind, program_id, combo_id, title, performed_at, place, audience_name, spectators, comment)
  values (v_id, p->>'kind', (p->>'program_id')::uuid, (p->>'combo_id')::uuid, p->>'title',
    (p->>'performed_at')::timestamptz, p->>'place', p->>'audience_name', (p->>'spectators')::int, p->>'comment');
  for item in select * from jsonb_array_elements(p->'items') loop
    insert into public.performances (trick_id, performed_at, place, audience_name, spectators, show_event_id)
    values ((item->>'trick_id')::uuid, (p->>'performed_at')::timestamptz, p->>'place', p->>'audience_name',
      (p->>'spectators')::int, v_id)
    returning id into v_perf;
    insert into public.performance_props (performance_id, prop_id)
      select v_perf, value::uuid from jsonb_array_elements_text(coalesce(item->'prop_ids', '[]'))
      on conflict do nothing;
  end loop;
  return v_id;
end $$;

-- save_trick: new fields are written only when the caller sends them (an older client cannot blank them) ---------

create or replace function public.save_trick(p jsonb) returns uuid
  language plpgsql security invoker set search_path = ''
as $$
declare v_id uuid := (p->>'id')::uuid;
begin
  insert into public.tricks as t (id, name, description, category_id, status, needs_prep, needs_special_props,
    extra_props_text, difficulty, duration_sec, audiences, repeatable, needs_assistant, tutorial_url, notes,
    favorite, cover_path, prep_level, routine_ok, routine_multi)
  values (v_id, p->>'name', p->>'description', (p->>'category_id')::uuid, p->>'status',
    coalesce((p->>'needs_prep')::boolean, false), coalesce((p->>'needs_special_props')::boolean, false),
    p->>'extra_props_text', (p->>'difficulty')::smallint, (p->>'duration_sec')::int,
    array(select jsonb_array_elements_text(coalesce(p->'audiences', '[]'))), (p->>'repeatable')::boolean,
    coalesce((p->>'needs_assistant')::boolean, false), p->>'tutorial_url', p->>'notes',
    coalesce((p->>'favorite')::boolean, false), p->>'cover_path', p->>'prep_level',
    coalesce((p->>'routine_ok')::boolean, false), coalesce((p->>'routine_multi')::boolean, false))
  on conflict (id) do update set
    (name, description, category_id, status, needs_prep, needs_special_props, extra_props_text, difficulty,
     duration_sec, audiences, repeatable, needs_assistant, tutorial_url, notes, favorite, cover_path)
    = (excluded.name, excluded.description, excluded.category_id, excluded.status, excluded.needs_prep,
     excluded.needs_special_props, excluded.extra_props_text, excluded.difficulty, excluded.duration_sec,
     excluded.audiences, excluded.repeatable, excluded.needs_assistant, excluded.tutorial_url, excluded.notes,
     excluded.favorite, excluded.cover_path),
    prep_level = case when p ? 'prep_level' then excluded.prep_level else t.prep_level end,
    routine_ok = case when p ? 'routine_ok' then excluded.routine_ok else t.routine_ok end,
    routine_multi = case when p ? 'routine_multi' then excluded.routine_multi else t.routine_multi end;

  delete from public.trick_formats where trick_id = v_id;
  insert into public.trick_formats (trick_id, format)
    select v_id, jsonb_array_elements_text(coalesce(p->'formats', '[]'));

  delete from public.trick_props where trick_id = v_id;
  insert into public.trick_props (trick_id, prop_id, role)
    select v_id, value::uuid, 'main' from jsonb_array_elements_text(coalesce(p->'main_props', '[]'));
  insert into public.trick_props (trick_id, prop_id, role)
    select v_id, value::uuid, 'extra' from jsonb_array_elements_text(coalesce(p->'extra_props', '[]'))
    on conflict do nothing;
  return v_id;
end $$;

-- restore_backup: all tables, parents before children, and no season awards while rows are being restored ------------

create or replace function public.restore_backup(p jsonb) returns void
  language plpgsql security invoker set search_path = ''
as $$
declare
  t text;
  keys text;
  cols text;
  sets text;
begin
  if not public.is_owner() then raise exception 'not the owner'; end if;
  perform set_config('magicbook.restoring', 'on', true);
  delete from public.categories c
   where not exists (select 1 from public.tricks x where x.category_id = c.id)
     and not exists (select 1 from public.props x where x.category_id = c.id)
     and not exists (select 1 from jsonb_array_elements(coalesce(p->'categories', '[]')) j
                     where (j->>'id')::uuid = c.id);

  foreach t in array array['categories', 'tricks', 'props', 'trick_formats', 'trick_props', 'routines', 'routine_tricks',
                           'combos', 'combo_tricks', 'show_events', 'performances', 'performance_props',
                           'trick_ratings', 'videos', 'seasons', 'season_events'] loop
    keys := case t when 'trick_formats' then 'trick_id,format' when 'trick_props' then 'trick_id,prop_id'
                   when 'performance_props' then 'performance_id,prop_id' when 'trick_ratings' then 'trick_id'
                   else 'id' end;
    select string_agg(quote_ident(column_name), ',' order by ordinal_position),
           string_agg(format('%I = excluded.%I', column_name, column_name), ',' order by ordinal_position)
      into cols, sets
      from information_schema.columns where table_schema = 'public' and table_name = t;
    execute format(
      'insert into public.%1$I (%2$s) select %2$s from jsonb_populate_recordset(null::public.%1$I,
         (select coalesce(jsonb_agg(e || jsonb_build_object(''owner_id'', auth.uid())), ''[]'')
            from jsonb_array_elements(coalesce($1->%1$L, ''[]'')) e))
       on conflict (%3$s) do update set %4$s', t, cols, keys, sets) using p;
  end loop;
  perform set_config('magicbook.restoring', 'off', true);
end $$;

-- claim_owner also opens Season 01 for a new owner ---------------------------------------------------------------

create or replace function public.claim_owner() returns boolean
  language plpgsql security definer set search_path = ''
as $$
begin
  if auth.uid() is null then return false; end if;
  insert into public.app_owner (user_id) values (auth.uid()) on conflict (singleton) do nothing;
  if not public.is_owner() then return false; end if;
  if not exists (select 1 from public.categories where owner_id = auth.uid()) then
    insert into public.categories (owner_id, kind, name, sort)
    select auth.uid(), v.kind, v.name, v.sort from (values
      ('trick', 'Карточные', 1), ('trick', 'МКР', 2), ('trick', 'Прочий реквизит', 3),
      ('prop', 'Колода карт', 1), ('prop', 'Монеты', 2), ('prop', 'Кольца', 3), ('prop', 'Резинки', 4),
      ('prop', 'Верёвки', 5), ('prop', 'Платки', 6), ('prop', 'Губки', 7),
      ('prop', 'Специальный реквизит', 8), ('prop', 'Бытовые предметы', 9), ('prop', 'Другое', 10)
    ) as v(kind, name, sort)
    on conflict do nothing;
  end if;
  if not exists (select 1 from public.seasons where owner_id = auth.uid()) then
    insert into public.seasons (owner_id, number, name_ru, name_en) values (auth.uid(), 1, 'Зимняя иллюзия', 'Winter Illusion');
  end if;
  return true;
end $$;

-- Season 01 for the existing owner. Tricks that are already "learned" earn nothing: only a status change inside the season does.
insert into public.seasons (owner_id, number, name_ru, name_en)
select user_id, 1, 'Зимняя иллюзия', 'Winter Illusion' from public.app_owner
on conflict do nothing;

-- timestamps, row level security, privileges for the new tables ----------------------------------------------------

create trigger set_updated_at before update on public.combos for each row execute function public.mb_set_updated_at();

do $$ declare t text; begin
  foreach t in array array['combos', 'combo_tricks', 'show_events', 'seasons', 'season_events'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('create policy owner_all on public.%I for all to authenticated
      using (owner_id = (select auth.uid()) and (select public.is_owner()))
      with check (owner_id = (select auth.uid()) and (select public.is_owner()))', t);
    execute format('revoke all on public.%I from anon', t);
    execute format('grant select, insert, update, delete on public.%I to authenticated', t);
  end loop;
end $$;

revoke execute on function public.reorder_combo(uuid, uuid[]), public.start_next_season(text, text, int),
  public.save_show(jsonb) from public, anon;
grant execute on function public.reorder_combo(uuid, uuid[]), public.start_next_season(text, text, int),
  public.save_show(jsonb) to authenticated;
revoke execute on function public.check_combo_trick(), public.season_award() from public, anon, authenticated;
