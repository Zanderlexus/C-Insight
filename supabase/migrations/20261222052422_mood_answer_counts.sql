-- The mood table also shows how the answers of the guests inside are spread: levels = [quiet, filling up, busy, packed],
-- moods = [calm, good, energetic], each counted over the latest rating per person from the last 90 minutes.
create or replace function public.club_moods() returns jsonb
language sql stable security definer set search_path = '' as $$
  with tonight as (select * from public.mood_reports where updated_at > now() - interval '10 hours'),
  latest as (select distinct on (user_id, club_id) * from tonight where updated_at > now() - interval '90 minutes' order by user_id, club_id, updated_at desc),
  live as (select club_id, jsonb_build_object('reports', count(*), 'level', round(avg(level), 2), 'mood', round(avg(mood), 2), 'at', date_trunc('minute', max(updated_at)),
    'levels', jsonb_build_array(count(*) filter (where level = 1), count(*) filter (where level = 2), count(*) filter (where level = 3), count(*) filter (where level = 4)),
    'moods', jsonb_build_array(count(*) filter (where mood = 1), count(*) filter (where mood = 2), count(*) filter (where mood = 3))) as j from latest group by club_id),
  per_hour as (select club_id, hour, round(avg(level), 2) as level from tonight group by club_id, hour),
  hours as (select club_id, jsonb_agg(jsonb_build_object('hour', hour, 'level', level) order by hour) as j from per_hour group by club_id)
  select coalesce(jsonb_agg(jsonb_build_object('club', h.club_id, 'now', l.j, 'hours', h.j)), '[]'::jsonb) from hours h left join live l using (club_id)
$$;
revoke execute on function public.club_moods() from public;
grant execute on function public.club_moods() to anon, authenticated;
