-- MagicBook: card-deck gimmicks.
-- Existing prop_special_cards rows already represent multiple gimmicks attached to one deck.
-- Rename the inventory category without changing category IDs or losing linked props.
do $$
declare
  old_id uuid;
  new_id uuid;
begin
  select id into old_id from public.categories where kind='prop' and name='Карты' limit 1;
  select id into new_id from public.categories where kind='prop' and name='Колода карт' limit 1;
  if old_id is not null then
    if new_id is not null then
      update public.props set category_id=new_id where category_id=old_id;
      delete from public.categories where id=old_id;
    else
      update public.categories set name='Колода карт' where id=old_id;
    end if;
  end if;
end $$;

-- The deck category was renamed from "Карты" to "Колода карт".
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

-- New accounts receive the corrected category name as well.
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
