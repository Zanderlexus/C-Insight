-- C-Insight step 2: club staff, club-managed events and drinks, insights, admin tools

-- who runs the platform
create table public.app_admins (
  user_id uuid primary key references auth.users (id) on delete cascade,
  created_at timestamptz not null default now()
);
alter table public.app_admins enable row level security;
create policy "admins: read self" on public.app_admins for select to authenticated using ((select auth.uid()) = user_id);
grant select on public.app_admins to authenticated;

-- who runs which club
create table public.club_staff (
  club_id smallint not null references public.clubs (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  role text not null default 'owner' check (role in ('owner', 'staff')),
  created_at timestamptz not null default now(),
  primary key (club_id, user_id)
);
create index club_staff_user_idx on public.club_staff (user_id);
alter table public.club_staff enable row level security;
create policy "staff: read own memberships" on public.club_staff for select to authenticated using ((select auth.uid()) = user_id);
grant select on public.club_staff to authenticated;

create or replace function public.is_app_admin() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.app_admins where user_id = auth.uid())
$$;
create or replace function public.is_club_staff(cid smallint) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.club_staff where club_id = cid and user_id = auth.uid())
      or exists (select 1 from public.app_admins where user_id = auth.uid())
$$;
revoke execute on function public.is_app_admin() from public, anon;
revoke execute on function public.is_club_staff(smallint) from public, anon;
grant execute on function public.is_app_admin() to authenticated;
grant execute on function public.is_club_staff(smallint) to authenticated;

-- clubs: staff may edit their own club's description and details (not name or location)
grant update (genre, entry_age, info) on public.clubs to authenticated;
create policy "clubs: staff update" on public.clubs for update to authenticated
  using ((select public.is_club_staff(id))) with check ((select public.is_club_staff(id)));

-- events: staff manage their own club's programme
alter table public.events add constraint events_title_len check (char_length(title) between 1 and 80);
alter table public.events add constraint events_price_max check (price_cents <= 100000);
alter table public.events add constraint events_age check (min_age is null or min_age between 16 and 30);
grant insert, update, delete on public.events to authenticated;
create policy "events: staff insert" on public.events for insert to authenticated with check ((select public.is_club_staff(club_id)));
create policy "events: staff update" on public.events for update to authenticated using ((select public.is_club_staff(club_id))) with check ((select public.is_club_staff(club_id)));
create policy "events: staff delete" on public.events for delete to authenticated using ((select public.is_club_staff(club_id)));

-- drinks: each club's own menu
create table public.drinks (
  id bigint generated always as identity primary key,
  club_id smallint not null references public.clubs (id) on delete cascade,
  name text not null check (char_length(name) between 1 and 60),
  category text not null check (category in ('Alcohol-free', 'Mocktails', 'Beer', 'Cocktails')),
  size text not null default '' check (char_length(size) <= 20),
  price_cents integer not null check (price_cents between 0 and 100000),
  description text not null default '' check (char_length(description) <= 200),
  art text not null default 'd-cola' check (art in ('d-water', 'd-cola', 'd-lime', 'd-berry', 'd-beer', 'd-zero', 'd-gin', 'd-mojito')),
  alcoholic boolean not null default false,
  fizzy boolean not null default false,
  active boolean not null default true,
  sort smallint not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index drinks_club_idx on public.drinks (club_id, sort);
alter table public.drinks enable row level security;
create policy "drinks: everyone reads active" on public.drinks for select to anon, authenticated using (active);
create policy "drinks: staff read all" on public.drinks for select to authenticated using ((select public.is_club_staff(club_id)));
create policy "drinks: staff insert" on public.drinks for insert to authenticated with check ((select public.is_club_staff(club_id)));
create policy "drinks: staff update" on public.drinks for update to authenticated using ((select public.is_club_staff(club_id))) with check ((select public.is_club_staff(club_id)));
create policy "drinks: staff delete" on public.drinks for delete to authenticated using ((select public.is_club_staff(club_id)));
create trigger drinks_updated_at before update on public.drinks for each row execute function public.set_updated_at();
grant select on public.drinks to anon, authenticated;
grant insert, update, delete on public.drinks to authenticated;

-- insights for a club: ratings and anonymous review texts, never who wrote them
create or replace function public.club_insights(cid smallint) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare res jsonb;
begin
  if not public.is_club_staff(cid) then
    raise exception 'not allowed' using errcode = '42501';
  end if;
  select jsonb_build_object(
    'count', count(*),
    'avg', round(avg(r.rating)::numeric, 2),
    'last30', count(*) filter (where r.created_at > now() - interval '30 days'),
    'dist', jsonb_build_array(
      count(*) filter (where r.rating = 1), count(*) filter (where r.rating = 2), count(*) filter (where r.rating = 3),
      count(*) filter (where r.rating = 4), count(*) filter (where r.rating = 5)),
    'recent', coalesce((select jsonb_agg(x) from (
      select r2.night, r2.rating, r2.body, r2.created_at from public.reviews r2
      where r2.club_id = cid order by r2.created_at desc limit 20) x), '[]'::jsonb)
  ) into res
  from public.reviews r where r.club_id = cid;
  return res;
end $$;
revoke execute on function public.club_insights(smallint) from public, anon;
grant execute on function public.club_insights(smallint) to authenticated;

-- admin tools
create or replace function public.grant_club_access(cid smallint, member_email text, member_role text default 'owner') returns text
language plpgsql security definer set search_path = '' as $$
declare uid uuid;
begin
  if not public.is_app_admin() then raise exception 'not allowed' using errcode = '42501'; end if;
  if member_role not in ('owner', 'staff') then raise exception 'bad role'; end if;
  if not exists (select 1 from public.clubs where id = cid) then return 'no_club'; end if;
  select id into uid from auth.users where lower(email) = lower(trim(member_email));
  if uid is null then return 'no_account'; end if;
  insert into public.club_staff (club_id, user_id, role) values (cid, uid, member_role)
  on conflict (club_id, user_id) do update set role = excluded.role;
  return 'ok';
end $$;

create or replace function public.revoke_club_access(cid smallint, member uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_app_admin() then raise exception 'not allowed' using errcode = '42501'; end if;
  delete from public.club_staff where club_id = cid and user_id = member;
end $$;

create or replace function public.list_club_staff(cid smallint)
returns table (user_id uuid, email text, role text, added timestamptz)
language plpgsql stable security definer set search_path = '' as $$
begin
  if not public.is_app_admin() then raise exception 'not allowed' using errcode = '42501'; end if;
  return query select s.user_id, u.email::text, s.role, s.created_at
    from public.club_staff s join auth.users u on u.id = s.user_id where s.club_id = cid order by s.created_at;
end $$;

create or replace function public.create_club(p_name text, p_city text, p_genre text, p_lat double precision, p_lng double precision, p_address text default '')
returns smallint
language plpgsql security definer set search_path = '' as $$
declare new_id smallint; base text;
begin
  if not public.is_app_admin() then raise exception 'not allowed' using errcode = '42501'; end if;
  if char_length(trim(p_name)) not between 1 and 60 or char_length(trim(p_city)) not between 1 and 60 then raise exception 'name and city are required'; end if;
  if p_lat not between 47 and 56 or p_lng not between 5 and 16 then raise exception 'location must be in Germany'; end if;
  select coalesce(max(id), -1) + 1 into new_id from public.clubs;
  base := trim(both '-' from regexp_replace(lower(trim(p_name)), '[^a-z0-9]+', '-', 'g'));
  insert into public.clubs (id, slug, name, city, genre, lat, lng, is_fictional, info)
  values (new_id, coalesce(nullif(base, ''), 'club') || '-' || new_id, trim(p_name), trim(p_city), coalesce(nullif(trim(p_genre), ''), 'Mixed'), p_lat, p_lng, false,
          jsonb_build_object('description', '', 'address', coalesce(p_address, ''), 'hours', '', 'entry', '', 'music', '', 'highlights', '[]'::jsonb, 'contact', '', 'website', '', 'eventsUrl', '', 'sources', '[]'::jsonb));
  return new_id;
end $$;

revoke execute on function public.grant_club_access(smallint, text, text) from public, anon;
revoke execute on function public.revoke_club_access(smallint, uuid) from public, anon;
revoke execute on function public.list_club_staff(smallint) from public, anon;
revoke execute on function public.create_club(text, text, text, double precision, double precision, text) from public, anon;
grant execute on function public.grant_club_access(smallint, text, text) to authenticated;
grant execute on function public.revoke_club_access(smallint, uuid) to authenticated;
grant execute on function public.list_club_staff(smallint) to authenticated;
grant execute on function public.create_club(text, text, text, double precision, double precision, text) to authenticated;
