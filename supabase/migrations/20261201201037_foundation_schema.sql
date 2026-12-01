-- C-Insight step 1: accounts, clubs, events, reviews, synced app state

create or replace function public.set_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.updated_at = now();
  return new;
end $$;

-- profiles: one row per account
create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  handle text unique check (handle ~ '^[a-z0-9._-]{3,30}$'),
  display_name text not null default 'Night owl' check (char_length(display_name) between 1 and 40),
  is_private boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.profiles enable row level security;
create policy "profiles: owner reads" on public.profiles for select to authenticated using ((select auth.uid()) = id);
create policy "profiles: owner updates" on public.profiles for update to authenticated using ((select auth.uid()) = id) with check ((select auth.uid()) = id);
create trigger profiles_updated_at before update on public.profiles for each row execute function public.set_updated_at();

create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.profiles (id, display_name)
  values (new.id, left(coalesce(nullif(split_part(coalesce(new.email, ''), '@', 1), ''), 'Night owl'), 40));
  return new;
end $$;
revoke execute on function public.handle_new_user() from public, anon, authenticated;
create trigger on_auth_user_created after insert on auth.users for each row execute function public.handle_new_user();

-- clubs: public catalogue
create table public.clubs (
  id smallint primary key,
  slug text not null unique,
  name text not null,
  city text not null,
  genre text not null,
  art text not null default 'g-electronic',
  tone text not null default 'pink',
  lat double precision not null,
  lng double precision not null,
  entry_age smallint not null default 18,
  is_fictional boolean not null default false,
  info jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.clubs enable row level security;
create policy "clubs: everyone reads" on public.clubs for select to anon, authenticated using (true);
create trigger clubs_updated_at before update on public.clubs for each row execute function public.set_updated_at();

-- events: public programme
create table public.events (
  id bigint generated always as identity primary key,
  club_id smallint not null references public.clubs (id) on delete cascade,
  title text not null,
  starts_at timestamptz not null,
  price_cents integer not null check (price_cents >= 0),
  min_age smallint,
  is_demo boolean not null default true,
  created_at timestamptz not null default now()
);
create index events_club_start_idx on public.events (club_id, starts_at);
alter table public.events enable row level security;
create policy "events: everyone reads" on public.events for select to anon, authenticated using (true);

-- reviews: one per user, club and night
create table public.reviews (
  id bigint generated always as identity primary key,
  user_id uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  club_id smallint not null references public.clubs (id) on delete cascade,
  night date not null,
  rating smallint not null check (rating between 1 and 5),
  body text not null default '' check (char_length(body) <= 1000),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, club_id, night)
);
create index reviews_club_idx on public.reviews (club_id);
alter table public.reviews enable row level security;
create policy "reviews: owner reads" on public.reviews for select to authenticated using ((select auth.uid()) = user_id);
create policy "reviews: owner inserts" on public.reviews for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "reviews: owner updates" on public.reviews for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "reviews: owner deletes" on public.reviews for delete to authenticated using ((select auth.uid()) = user_id);
create trigger reviews_updated_at before update on public.reviews for each row execute function public.set_updated_at();

-- aggregated ratings without exposing who wrote what
create or replace function public.club_review_stats()
returns table (club_id smallint, review_count bigint, avg_rating numeric)
language sql stable security definer set search_path = '' as $$
  select r.club_id, count(*), round(avg(r.rating)::numeric, 2) from public.reviews r group by r.club_id
$$;
revoke execute on function public.club_review_stats() from public;
grant execute on function public.club_review_stats() to anon, authenticated;

-- synced app state (tickets, rewards, chats until they get their own tables)
create table public.user_state (
  user_id uuid primary key default auth.uid() references public.profiles (id) on delete cascade,
  data jsonb not null,
  updated_at timestamptz not null default now(),
  constraint user_state_size check (pg_column_size(data) < 2000000)
);
alter table public.user_state enable row level security;
create policy "state: owner reads" on public.user_state for select to authenticated using ((select auth.uid()) = user_id);
create policy "state: owner inserts" on public.user_state for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "state: owner updates" on public.user_state for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create trigger user_state_updated_at before update on public.user_state for each row execute function public.set_updated_at();

-- GDPR: users can delete their own account and all their data
create or replace function public.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then
    raise exception 'not signed in';
  end if;
  delete from auth.users where id = auth.uid();
end $$;
revoke execute on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;
