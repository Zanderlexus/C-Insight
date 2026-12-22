-- C-Insight: only checked ratings are shown, events say where they come from, and deleting an account
-- also deletes the messages that person wrote. Admins can work through reports inside the app.

-- 1. ratings: only those whose location was checked at the club count (early test entries never had a check)
create or replace function public.club_review_stats()
returns table (club_id smallint, review_count bigint, avg_rating numeric)
language sql stable security definer set search_path = '' as $$
  select r.club_id, count(*), round(avg(r.rating)::numeric, 2) from public.reviews r where r.verified_at is not null group by r.club_id
$$;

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
      where r2.club_id = cid and r2.verified_at is not null order by r2.created_at desc limit 20) x), '[]'::jsonb)
  ) into res
  from public.reviews r where r.club_id = cid and r.verified_at is not null;
  return res;
end $$;

-- 2. deleting an account also deletes the messages the person wrote (before, they stayed without a name)
create or replace function public.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then
    raise exception 'not signed in';
  end if;
  delete from public.messages where sender = auth.uid();
  delete from auth.users where id = auth.uid();
end $$;

-- 3. events: where the entry comes from. 'club' = entered by the club's team, 'website' = taken from the club's
--    public calendar on checked_on, 'example' = old sample rows that guests never see
alter table public.events
  add column source text not null default 'club' check (source in ('club', 'website', 'example')),
  add column url text check (url is null or (url ~ '^https://[^[:space:]"''<>]+$' and char_length(url) <= 300)),
  add column checked_on date,
  add column time_known boolean not null default true;
alter table public.events alter column price_cents drop not null;
update public.events set source = 'example' where is_demo;

-- 4. reports: admins see and close them in the app
create or replace function public.open_reports() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if not public.is_app_admin() then raise exception 'not allowed' using errcode = '42501'; end if;
  return coalesce((select jsonb_agg(x) from (
    select r.id, r.reason, r.note, r.evidence, r.created_at, r.reported, a.handle as reported_handle, b.handle as reporter_handle
    from public.reports r left join public.profiles a on a.id = r.reported left join public.profiles b on b.id = r.reporter
    where r.status = 'open' order by r.created_at limit 50) x), '[]'::jsonb);
end $$;

create or replace function public.handle_report(p_id bigint, p_status text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_app_admin() then raise exception 'not allowed' using errcode = '42501'; end if;
  if p_status not in ('action_taken', 'no_action') then raise exception 'unknown status'; end if;
  update public.reports set status = p_status, handled_at = now() where id = p_id;
end $$;
revoke execute on function public.open_reports(), public.handle_report(bigint, text) from public, anon;
grant execute on function public.open_reports(), public.handle_report(bigint, text) to authenticated;

-- 5. closed reports are deleted after 12 months, as the privacy policy says
create extension if not exists pg_cron with schema pg_catalog;
select cron.schedule('purge-closed-reports', '17 3 * * *',
  $$delete from public.reports where status <> 'open' and coalesce(handled_at, created_at) < now() - interval '12 months'$$);
