-- New projects do not expose tables to the API by default: grant exactly what the app needs.
-- Row-level security policies still decide which rows each user can touch.
grant usage on schema public to anon, authenticated;
grant select on public.clubs, public.events to anon, authenticated;
grant select, update on public.profiles to authenticated;
grant select, insert, update, delete on public.reviews to authenticated;
grant select, insert, update on public.user_state to authenticated;
