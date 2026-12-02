-- Live crew updates: a small inbox row tells the other person's app to reload their crew right away
-- (new request, or a request accepted). Only the recipient can read their rows.
create table public.crew_events (
  id bigint generated always as identity primary key,
  user_id uuid not null references public.profiles (id) on delete cascade,
  kind text not null check (kind in ('request', 'accepted')),
  created_at timestamptz not null default now()
);
create index crew_events_user_idx on public.crew_events (user_id, created_at desc);
alter table public.crew_events enable row level security;
create policy "crew events: own" on public.crew_events for select to authenticated using (user_id = (select auth.uid()));
grant select on public.crew_events to authenticated;

create or replace function public.on_friendship() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if tg_op = 'INSERT' then
    insert into public.crew_events (user_id, kind)
    values (case when new.requested_by = new.user_low then new.user_high else new.user_low end, 'request');
  elsif new.status = 'accepted' and old.status = 'pending' then
    insert into public.crew_events (user_id, kind) values (new.requested_by, 'accepted');
  end if;
  delete from public.crew_events where created_at < now() - interval '7 days';
  return null;
end $$;
revoke execute on function public.on_friendship() from public, anon, authenticated;
create trigger friendships_notify after insert or update on public.friendships for each row execute function public.on_friendship();

alter publication supabase_realtime add table public.crew_events;
