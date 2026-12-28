-- MagicBook: schema, row level security, atomic save functions, private storage.
-- Single owner: the first account that calls claim_owner() owns the app; every other account sees nothing.

create table public.app_owner (
  singleton boolean primary key default true check (singleton),
  user_id uuid not null references auth.users(id) on delete cascade
);
alter table public.app_owner enable row level security;  -- no policies: reachable only through the functions below

create function public.is_owner() returns boolean
  language sql stable security definer set search_path = ''
  as $$ select exists (select 1 from public.app_owner where user_id = auth.uid()) $$;

create function public.has_owner() returns boolean
  language sql stable security definer set search_path = ''
  as $$ select exists (select 1 from public.app_owner) $$;

create table public.categories (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  kind text not null check (kind in ('trick', 'prop')),
  name text not null check (length(trim(name)) between 1 and 60),
  sort int not null default 100,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (owner_id, kind, name),
  unique (id, owner_id)
);

create table public.tricks (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  name text not null check (length(trim(name)) between 1 and 200),
  description text,
  category_id uuid not null,
  status text not null default 'new' check (status in ('new', 'learning', 'learned')),
  needs_prep boolean not null default false,
  needs_special_props boolean not null default false,
  extra_props_text text,
  difficulty smallint check (difficulty between 1 and 5),
  duration_sec int check (duration_sec between 1 and 86400),
  audiences text[] not null default '{}' check (audiences <@ array['one', 'small', 'large']),
  repeatable boolean,
  needs_assistant boolean not null default false,
  tutorial_url text check (tutorial_url ~* '^https?://'),
  notes text,
  favorite boolean not null default false,
  cover_path text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, owner_id),
  foreign key (category_id, owner_id) references public.categories (id, owner_id)
);

create table public.trick_formats (
  trick_id uuid not null,
  owner_id uuid not null default auth.uid(),
  format text not null check (format in ('micro', 'closeup', 'stage', 'mental')),
  primary key (trick_id, format),
  foreign key (trick_id, owner_id) references public.tricks (id, owner_id) on delete cascade
);

create table public.props (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  name text not null check (length(trim(name)) between 1 and 200),
  category_id uuid not null,
  description text,
  quantity int not null default 1 check (quantity >= 0),
  condition text check (condition in ('new', 'good', 'worn', 'broken')),
  availability text not null default 'in_stock' check (availability in ('in_stock', 'lent', 'missing')),
  photo_path text,
  storage_place text,
  notes text,
  acquired_on date,
  cost numeric(12, 2) check (cost >= 0),
  shop_url text check (shop_url ~* '^https?://'),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, owner_id),
  foreign key (category_id, owner_id) references public.categories (id, owner_id)
);

create table public.trick_props (
  trick_id uuid not null,
  prop_id uuid not null,
  owner_id uuid not null default auth.uid(),
  role text not null default 'main' check (role in ('main', 'extra')),
  primary key (trick_id, prop_id),
  foreign key (trick_id, owner_id) references public.tricks (id, owner_id) on delete cascade,
  foreign key (prop_id, owner_id) references public.props (id, owner_id) on delete cascade
);

create table public.performances (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  trick_id uuid not null,
  performed_at timestamptz not null,
  place text,
  audience_name text,
  spectators int check (spectators between 0 and 1000000),
  comment text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, owner_id),
  foreign key (trick_id, owner_id) references public.tricks (id, owner_id) on delete cascade
);

create table public.performance_props (
  performance_id uuid not null,
  prop_id uuid not null,
  owner_id uuid not null default auth.uid(),
  primary key (performance_id, prop_id),
  foreign key (performance_id, owner_id) references public.performances (id, owner_id) on delete cascade,
  -- no cascade: a prop that appears in the performance journal cannot be deleted, history stays intact
  foreign key (prop_id, owner_id) references public.props (id, owner_id)
);

create table public.trick_ratings (
  trick_id uuid primary key,
  owner_id uuid not null default auth.uid(),
  effect smallint check (effect between 1 and 5),
  ease smallint check (ease between 1 and 5),
  reliability smallint check (reliability between 1 and 5),
  improv smallint check (improv between 1 and 5),
  appeal smallint check (appeal between 1 and 5),
  updated_at timestamptz not null default now(),
  foreign key (trick_id, owner_id) references public.tricks (id, owner_id) on delete cascade
);

create table public.videos (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  trick_id uuid not null,
  kind text not null default 'performance' check (kind in ('performance', 'material')),
  title text not null,
  url text check (url ~* '^https?://'),
  storage_path text,
  created_at timestamptz not null default now(),
  check (num_nonnulls(url, storage_path) = 1),
  foreign key (trick_id, owner_id) references public.tricks (id, owner_id) on delete cascade
);

create table public.routines (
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

create table public.routine_tricks (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid(),
  routine_id uuid not null,
  trick_id uuid not null,
  position int not null,
  comment text,
  duration_sec int check (duration_sec between 1 and 86400),
  unique (routine_id, trick_id),
  foreign key (routine_id, owner_id) references public.routines (id, owner_id) on delete cascade,
  foreign key (trick_id, owner_id) references public.tricks (id, owner_id) on delete cascade
);

create index on public.tricks (owner_id, created_at desc);
create index on public.tricks (category_id);
create index on public.tricks (status);
create index on public.props (category_id);
create index on public.trick_props (prop_id);
create index on public.performances (trick_id);
create index on public.performances (owner_id, performed_at desc);
create index on public.performance_props (prop_id);
create index on public.videos (trick_id);
create index on public.routine_tricks (trick_id);

-- timestamps ------------------------------------------------------------------

create function public.mb_set_updated_at() returns trigger language plpgsql set search_path = ''
  as $$ begin new.updated_at = now(); return new; end $$;

do $$ declare t text; begin
  foreach t in array array['categories', 'tricks', 'props', 'performances', 'trick_ratings', 'routines'] loop
    execute format('create trigger set_updated_at before update on public.%I for each row execute function public.mb_set_updated_at()', t);
  end loop;
end $$;

-- a new rating or video counts as a change of the trick itself
create function public.touch_trick() returns trigger language plpgsql set search_path = ''
  as $$ begin
    update public.tricks set updated_at = now() where id = coalesce(new.trick_id, old.trick_id);
    return null;
  end $$;
create trigger touch_trick after insert or update or delete on public.trick_ratings for each row execute function public.touch_trick();
create trigger touch_trick after insert or update or delete on public.videos for each row execute function public.touch_trick();

-- row level security ------------------------------------------------------------

do $$ declare t text; begin
  foreach t in array array['categories', 'tricks', 'trick_formats', 'props', 'trick_props', 'performances',
                           'performance_props', 'trick_ratings', 'videos', 'routines', 'routine_tricks'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('create policy owner_all on public.%I for all to authenticated
      using (owner_id = (select auth.uid()) and (select public.is_owner()))
      with check (owner_id = (select auth.uid()) and (select public.is_owner()))', t);
    execute format('revoke all on public.%I from anon', t);
    execute format('grant select, insert, update, delete on public.%I to authenticated', t);
  end loop;
end $$;

-- owner claim -------------------------------------------------------------------

create function public.claim_owner() returns boolean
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
  return true;
end $$;

-- atomic saves: one call = one transaction; the client-generated id makes retries and double clicks harmless

create function public.save_trick(p jsonb) returns uuid
  language plpgsql security invoker set search_path = ''
as $$
declare v_id uuid := (p->>'id')::uuid;
begin
  insert into public.tricks as t (id, name, description, category_id, status, needs_prep, needs_special_props,
    extra_props_text, difficulty, duration_sec, audiences, repeatable, needs_assistant, tutorial_url, notes,
    favorite, cover_path)
  values (v_id, p->>'name', p->>'description', (p->>'category_id')::uuid, p->>'status',
    coalesce((p->>'needs_prep')::boolean, false), coalesce((p->>'needs_special_props')::boolean, false),
    p->>'extra_props_text', (p->>'difficulty')::smallint, (p->>'duration_sec')::int,
    array(select jsonb_array_elements_text(coalesce(p->'audiences', '[]'))), (p->>'repeatable')::boolean,
    coalesce((p->>'needs_assistant')::boolean, false), p->>'tutorial_url', p->>'notes',
    coalesce((p->>'favorite')::boolean, false), p->>'cover_path')
  on conflict (id) do update set
    (name, description, category_id, status, needs_prep, needs_special_props, extra_props_text, difficulty,
     duration_sec, audiences, repeatable, needs_assistant, tutorial_url, notes, favorite, cover_path)
    = (excluded.name, excluded.description, excluded.category_id, excluded.status, excluded.needs_prep,
     excluded.needs_special_props, excluded.extra_props_text, excluded.difficulty, excluded.duration_sec,
     excluded.audiences, excluded.repeatable, excluded.needs_assistant, excluded.tutorial_url, excluded.notes,
     excluded.favorite, excluded.cover_path);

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

create function public.save_performance(p jsonb) returns uuid
  language plpgsql security invoker set search_path = ''
as $$
declare v_id uuid := (p->>'id')::uuid;
begin
  insert into public.performances (id, trick_id, performed_at, place, audience_name, spectators, comment)
  values (v_id, (p->>'trick_id')::uuid, (p->>'performed_at')::timestamptz, p->>'place', p->>'audience_name',
    (p->>'spectators')::int, p->>'comment')
  on conflict (id) do update set
    (trick_id, performed_at, place, audience_name, spectators, comment)
    = (excluded.trick_id, excluded.performed_at, excluded.place, excluded.audience_name, excluded.spectators,
       excluded.comment);

  delete from public.performance_props where performance_id = v_id;
  insert into public.performance_props (performance_id, prop_id)
    select v_id, value::uuid from jsonb_array_elements_text(coalesce(p->'prop_ids', '[]'));
  return v_id;
end $$;

create function public.reorder_routine(p_routine uuid, p_items uuid[]) returns void
  language sql security invoker set search_path = ''
as $$
  update public.routine_tricks rt set position = o.n
  from unnest(p_items) with ordinality as o(id, n)
  where rt.id = o.id and rt.routine_id = p_routine;
$$;

-- restore from a backup: all or nothing, upsert by key, everything becomes the caller's
create function public.restore_backup(p jsonb) returns void
  language plpgsql security invoker set search_path = ''
as $$
declare
  t text;
  keys text;
  cols text;
  sets text;
begin
  if not public.is_owner() then raise exception 'not the owner'; end if;
  -- a fresh install already holds default categories with other ids; drop unused ones so the backup's can come in
  delete from public.categories c
   where not exists (select 1 from public.tricks x where x.category_id = c.id)
     and not exists (select 1 from public.props x where x.category_id = c.id)
     and not exists (select 1 from jsonb_array_elements(coalesce(p->'categories', '[]')) j
                     where (j->>'id')::uuid = c.id);

  foreach t in array array['categories', 'tricks', 'props', 'trick_formats', 'trick_props', 'performances',
                           'performance_props', 'trick_ratings', 'videos', 'routines', 'routine_tricks'] loop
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
end $$;

revoke execute on function public.is_owner(), public.claim_owner(), public.save_trick(jsonb),
  public.save_performance(jsonb), public.reorder_routine(uuid, uuid[]), public.restore_backup(jsonb) from public, anon;
grant execute on function public.is_owner(), public.claim_owner(), public.save_trick(jsonb),
  public.save_performance(jsonb), public.reorder_routine(uuid, uuid[]), public.restore_backup(jsonb) to authenticated;
grant execute on function public.has_owner() to anon, authenticated;
revoke execute on function public.mb_set_updated_at(), public.touch_trick() from public, anon, authenticated;

-- private file storage: <user id>/<covers|props|videos|materials>/<file>
insert into storage.buckets (id, name, public, file_size_limit)
values ('magicbook', 'magicbook', false, 52428800)
on conflict (id) do nothing;

create policy magicbook_owner on storage.objects for all to authenticated
  using (bucket_id = 'magicbook' and (storage.foldername(name))[1] = (select auth.uid())::text and (select public.is_owner()))
  with check (bucket_id = 'magicbook' and (storage.foldername(name))[1] = (select auth.uid())::text and (select public.is_owner()));
