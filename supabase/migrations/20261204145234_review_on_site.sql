-- Reviews only from people who are at the club right now.
-- The app sends the phone's position once; the database checks the distance to the club and
-- saves the review for tonight. The position itself is not stored.
alter table public.reviews add column verified_at timestamptz;
revoke insert, update on public.reviews from authenticated;

create or replace function public.submit_review(p_club smallint, p_rating smallint, p_body text,
  p_lat double precision, p_lng double precision, p_accuracy double precision)
returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); c public.clubs; dist double precision; allowed double precision; v_night date; was_new boolean;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  if p_rating not between 1 and 5 then raise exception 'rating must be 1 to 5'; end if;
  select * into c from public.clubs where id = p_club;
  if not found then return jsonb_build_object('status', 'no_club'); end if;
  if p_lat is null or p_lng is null or p_lat not between -90 and 90 or p_lng not between -180 and 180 then
    return jsonb_build_object('status', 'no_location');
  end if;
  if coalesce(p_accuracy, 0) > 1000 then return jsonb_build_object('status', 'inaccurate'); end if;
  dist := 2 * 6371000 * asin(sqrt(power(sin(radians(c.lat - p_lat) / 2), 2)
          + cos(radians(p_lat)) * cos(radians(c.lat)) * power(sin(radians(c.lng - p_lng) / 2), 2)));
  -- 150 m around the club, plus up to 150 m for GPS inaccuracy indoors
  allowed := 150 + least(greatest(coalesce(p_accuracy, 0), 0), 150);
  if dist > allowed then return jsonb_build_object('status', 'too_far', 'distance', round(dist)); end if;
  -- a night out runs until 8 am (Berlin time)
  v_night := ((now() at time zone 'Europe/Berlin') - interval '8 hours')::date;
  insert into public.reviews (user_id, club_id, night, rating, body, verified_at)
  values (me, p_club, v_night, p_rating, left(coalesce(p_body, ''), 1000), now())
  on conflict (user_id, club_id, night) do update set rating = excluded.rating, body = excluded.body, verified_at = now(), updated_at = now()
  returning (xmax::text = '0') into was_new;
  return jsonb_build_object('status', 'ok', 'night', v_night, 'new', was_new);
end $$;
revoke execute on function public.submit_review(smallint, smallint, text, double precision, double precision, double precision) from public, anon;
grant execute on function public.submit_review(smallint, smallint, text, double precision, double precision, double precision) to authenticated;

-- credits only for reviews made at the club
create or replace function public.my_wallet() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); r record; n int; m int; cid smallint;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  perform pg_advisory_xact_lock(hashtext('wallet:' || me::text));
  for r in select v.club_id, v.night, v.created_at from public.reviews v where v.user_id = me and v.verified_at is not null
           and not exists (select 1 from public.credit_ledger l where l.user_id = me and l.ref = 'review:' || v.club_id || ':' || v.night)
           order by v.created_at loop
    if r.night between (r.created_at at time zone 'Europe/Berlin')::date - 21 and (r.created_at at time zone 'Europe/Berlin')::date + 1
       and (select count(*) from public.credit_ledger l where l.user_id = me and l.kind = 'earn' and l.created_at > now() - interval '7 days') < 4 then
      insert into public.credit_ledger (user_id, delta, kind, label, ref, club_id, night)
      values (me, 100, 'earn', 'Club-night review', 'review:' || r.club_id || ':' || r.night, r.club_id, r.night) on conflict do nothing;
    end if;
  end loop;
  -- milestones count reviews that earned credits, so made-up nights can't skip ahead
  select count(*) into n from public.credit_ledger where user_id = me and kind = 'earn';
  foreach m in array array[0, 1, 5, 10, 15, 20] loop
    if n >= m and not exists (select 1 from public.rewards where user_id = me and milestone = m) then
      select l.club_id into cid from public.credit_ledger l where l.user_id = me and l.kind = 'earn' order by l.created_at, l.id offset greatest(m - 1, 0) limit 1;
      insert into public.rewards (user_id, code, source, milestone, club_id) values (me, public.new_voucher_code(), 'milestone', m, case when m = 0 then null else cid end)
      on conflict do nothing;
    end if;
  end loop;
  return jsonb_build_object(
    'balance', (select coalesce(sum(delta), 0) from public.credit_ledger where user_id = me),
    'reviews', n,
    'ledger', coalesce((select jsonb_agg(x order by x.created_at desc) from (select delta, kind, label, club_id, night, created_at from public.credit_ledger where user_id = me order by created_at desc limit 50) x), '[]'::jsonb),
    'rewards', coalesce((select jsonb_agg(to_jsonb(w) - 'user_id' order by w.issued_at) from public.rewards w where w.user_id = me), '[]'::jsonb)
  );
end $$;
