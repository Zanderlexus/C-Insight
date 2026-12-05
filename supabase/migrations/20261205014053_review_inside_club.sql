-- Reviews only from inside the club: 40 m around the club point, plus up to 40 m for GPS inaccuracy
-- (80 m at most, so neighbouring clubs like Brücks and Kleine Freiheit, about 95 m apart, stay separate).
create or replace function public.submit_review(p_club smallint, p_rating smallint, p_body text, p_lat double precision, p_lng double precision, p_accuracy double precision)
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare me uuid := auth.uid(); c public.clubs; dist double precision; allowed double precision; v_night date; was_new boolean;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  if p_rating not between 1 and 5 then raise exception 'rating must be 1 to 5'; end if;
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
  -- a night out runs until 8 am (Berlin time)
  v_night := ((now() at time zone 'Europe/Berlin') - interval '8 hours')::date;
  insert into public.reviews (user_id, club_id, night, rating, body, verified_at)
  values (me, p_club, v_night, p_rating, left(coalesce(p_body, ''), 1000), now())
  on conflict (user_id, club_id, night) do update set rating = excluded.rating, body = excluded.body, verified_at = now(), updated_at = now()
  returning (xmax::text = '0') into was_new;
  return jsonb_build_object('status', 'ok', 'night', v_night, 'new', was_new);
end $function$;
