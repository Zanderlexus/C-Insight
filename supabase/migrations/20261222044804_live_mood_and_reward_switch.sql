-- The mood of the night: guests who are at a club right now say how full it is and how it feels. Everyone sees only
-- the average and how many reports it is based on. Plus a switch per club for taking part in rewards.

-- 1. one place for the "is this phone at the club?" rule (same rule as before: 40 m, plus up to 40 m for GPS inaccuracy)
create or replace function public.at_club(p_club smallint, p_lat double precision, p_lng double precision, p_accuracy double precision)
returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare c public.clubs; dist double precision; allowed double precision;
begin
  select * into c from public.clubs where id = p_club;
  if not found then return jsonb_build_object('status', 'no_club'); end if;
  if p_lat is null or p_lng is null or p_lat not between -90 and 90 or p_lng not between -180 and 180 then
    return jsonb_build_object('status', 'no_location');
  end if;
  if coalesce(p_accuracy, 0) > 150 then return jsonb_build_object('status', 'inaccurate'); end if;
  dist := 2 * 6371000 * asin(sqrt(power(sin(radians(c.lat - p_lat) / 2), 2)
          + cos(radians(p_lat)) * cos(radians(c.lat)) * power(sin(radians(c.lng - p_lng) / 2), 2)));
  allowed := 40 + least(greatest(coalesce(p_accuracy, 0), 0), 40);
  if dist > allowed then return jsonb_build_object('status', 'too_far', 'distance', round(dist)); end if;
  return jsonb_build_object('status', 'ok');
end $$;
revoke execute on function public.at_club(smallint, double precision, double precision, double precision) from public, anon, authenticated;

create or replace function public.submit_review(p_club smallint, p_rating smallint, p_body text, p_lat double precision, p_lng double precision, p_accuracy double precision)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); here jsonb; v_night date; was_new boolean;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  if p_rating is null or p_rating not between 1 and 5 then raise exception 'rating must be 1 to 5'; end if;
  here := public.at_club(p_club, p_lat, p_lng, p_accuracy);
  if here->>'status' <> 'ok' then return here; end if;
  -- a night out runs until 8 am (Berlin time)
  v_night := ((now() at time zone 'Europe/Berlin') - interval '8 hours')::date;
  insert into public.reviews (user_id, club_id, night, rating, body, verified_at)
  values (me, p_club, v_night, p_rating, left(coalesce(p_body, ''), 1000), now())
  on conflict (user_id, club_id, night) do update set rating = excluded.rating, body = excluded.body, verified_at = now(), updated_at = now()
  returning (xmax::text = '0') into was_new;
  return jsonb_build_object('status', 'ok', 'night', v_night, 'new', was_new);
end $$;

-- 2. reports: one per person, club and hour; a second one in the same hour replaces the first
create table public.mood_reports (
  user_id uuid not null references auth.users (id) on delete cascade,
  club_id smallint not null references public.clubs (id) on delete cascade,
  hour timestamptz not null,
  level smallint not null check (level between 1 and 4),   -- 1 quiet, 2 filling up, 3 busy, 4 packed
  mood smallint not null check (mood between 1 and 3),     -- 1 calm, 2 good, 3 energetic
  updated_at timestamptz not null default now(),
  primary key (user_id, club_id, hour)
);
create index mood_reports_club_time on public.mood_reports (club_id, updated_at);
alter table public.mood_reports enable row level security;
revoke all on public.mood_reports from anon, authenticated;
grant select on public.mood_reports to authenticated;
create policy "mood reports: own rows" on public.mood_reports for select to authenticated using ((select auth.uid()) = user_id);

create or replace function public.report_mood(p_club smallint, p_level smallint, p_mood smallint, p_lat double precision, p_lng double precision, p_accuracy double precision)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); here jsonb;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  if p_level is null or p_level not between 1 and 4 or p_mood is null or p_mood not between 1 and 3 then raise exception 'unknown value'; end if;
  here := public.at_club(p_club, p_lat, p_lng, p_accuracy);
  if here->>'status' <> 'ok' then return here; end if;
  insert into public.mood_reports (user_id, club_id, hour, level, mood) values (me, p_club, date_trunc('hour', now()), p_level, p_mood)
  on conflict (user_id, club_id, hour) do update set level = excluded.level, mood = excluded.mood, updated_at = now();
  return here;
end $$;
revoke execute on function public.report_mood(smallint, smallint, smallint, double precision, double precision, double precision) from public, anon;
grant execute on function public.report_mood(smallint, smallint, smallint, double precision, double precision, double precision) to authenticated;

-- what everyone sees: "now" is the latest report per person from the last 90 minutes, "hours" the averages of this night
create or replace function public.club_moods() returns jsonb
language sql stable security definer set search_path = '' as $$
  with tonight as (select * from public.mood_reports where updated_at > now() - interval '10 hours'),
  latest as (select distinct on (user_id, club_id) * from tonight where updated_at > now() - interval '90 minutes' order by user_id, club_id, updated_at desc),
  live as (select club_id, jsonb_build_object('reports', count(*), 'level', round(avg(level), 2), 'mood', round(avg(mood), 2), 'at', date_trunc('minute', max(updated_at))) as j from latest group by club_id),
  per_hour as (select club_id, hour, round(avg(level), 2) as level from tonight group by club_id, hour),
  hours as (select club_id, jsonb_agg(jsonb_build_object('hour', hour, 'level', level) order by hour) as j from per_hour group by club_id)
  select coalesce(jsonb_agg(jsonb_build_object('club', h.club_id, 'now', l.j, 'hours', h.j)), '[]'::jsonb) from hours h left join live l using (club_id)
$$;
revoke execute on function public.club_moods() from public;
grant execute on function public.club_moods() to anon, authenticated;

-- 3. the reports are only useful for one night: they are deleted after 7 days, as the privacy policy says
select cron.schedule('purge-mood-reports', '27 3 * * *', $$delete from public.mood_reports where updated_at < now() - interval '7 days'$$);

-- 4. rewards: a club takes part once it said yes. The club's owner or an app admin switches it on.
alter table public.clubs add column takes_rewards boolean not null default false;
create or replace function public.set_club_rewards(p_club smallint, p_on boolean) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_app_admin() and not exists (select 1 from public.club_staff where club_id = p_club and user_id = auth.uid() and role = 'owner') then
    raise exception 'not allowed' using errcode = '42501';
  end if;
  update public.clubs set takes_rewards = coalesce(p_on, false) where id = p_club;
  return found;
end $$;
revoke execute on function public.set_club_rewards(smallint, boolean) from public, anon;
grant execute on function public.set_club_rewards(smallint, boolean) to authenticated;
