-- C-Insight legal basics: block and report people (Digital Services Act notice and action),
-- and record that an account holder confirmed 18+ and accepted the terms.

-- blocks: the blocker no longer sees or hears from the blocked person; they can't become friends again
create table public.user_blocks (
  blocker uuid not null references public.profiles (id) on delete cascade,
  blocked uuid not null references public.profiles (id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (blocker, blocked),
  check (blocker <> blocked)
);
create index user_blocks_blocked_idx on public.user_blocks (blocked);
alter table public.user_blocks enable row level security;
create policy "blocks: own read" on public.user_blocks for select to authenticated using ((select auth.uid()) = blocker);
grant select on public.user_blocks to authenticated;

create or replace function public.is_blocked_between(a uuid, b uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.user_blocks where (blocker = a and blocked = b) or (blocker = b and blocked = a))
$$;
revoke execute on function public.is_blocked_between(uuid, uuid) from public, anon, authenticated;

-- friends only count while neither has blocked the other (covers direct chats, new groups and adding members)
create or replace function public.are_friends(a uuid, b uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.friendships where user_low = least(a, b) and user_high = greatest(a, b) and status = 'accepted')
    and not public.is_blocked_between(a, b)
$$;

create or replace function public.request_friend(p_handle text) returns text
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); other uuid; row public.friendships;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  select id into other from public.profiles where handle = lower(trim(both '@ ' from p_handle));
  if other is null then return 'not_found'; end if;
  if other = me then return 'self'; end if;
  -- a block looks like an unknown username, so nobody learns they were blocked
  if public.is_blocked_between(me, other) then return 'not_found'; end if;
  select * into row from public.friendships where user_low = least(me, other) and user_high = greatest(me, other);
  if found then
    if row.status = 'accepted' then return 'already'; end if;
    if row.requested_by = me then return 'pending'; end if;
    update public.friendships set status = 'accepted', accepted_at = now() where user_low = row.user_low and user_high = row.user_high;
    return 'accepted';
  end if;
  if (select count(*) from public.friendships where requested_by = me and status = 'pending') >= 50 then return 'too_many'; end if;
  insert into public.friendships (user_low, user_high, requested_by) values (least(me, other), greatest(me, other), me);
  return 'sent';
end $$;

create or replace function public.respond_friend(p_other uuid, p_accept boolean) returns void
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid();
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  if p_accept and not public.is_blocked_between(me, p_other) then
    update public.friendships set status = 'accepted', accepted_at = now()
    where user_low = least(me, p_other) and user_high = greatest(me, p_other) and status = 'pending' and requested_by = p_other;
  else
    delete from public.friendships where user_low = least(me, p_other) and user_high = greatest(me, p_other) and status = 'pending';
  end if;
end $$;

-- people I can block or report: anyone I share a friendship, a request or a chat with
create or replace function public.knows_person(p_other uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.friendships where user_low = least(auth.uid(), p_other) and user_high = greatest(auth.uid(), p_other))
    or exists (select 1 from public.conversation_members m1 join public.conversation_members m2 on m2.conversation_id = m1.conversation_id
               where m1.user_id = auth.uid() and m2.user_id = p_other)
    or exists (select 1 from public.user_blocks where blocker = auth.uid() and blocked = p_other)
$$;
revoke execute on function public.knows_person(uuid) from public, anon, authenticated;

create or replace function public.block_user(p_other uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid();
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  if p_other is null or p_other = me or not public.knows_person(p_other) then raise exception 'not allowed' using errcode = '42501'; end if;
  insert into public.user_blocks (blocker, blocked) values (me, p_other) on conflict do nothing;
  delete from public.friendships where user_low = least(me, p_other) and user_high = greatest(me, p_other);
end $$;

create or replace function public.unblock_user(p_other uuid) returns void
language sql security definer set search_path = '' as $$
  delete from public.user_blocks where blocker = auth.uid() and blocked = p_other
$$;

-- people I blocked, with their names, so they can be unblocked
create or replace function public.my_blocks()
returns table (id uuid, handle text, display_name text, created_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select p.id, p.handle, p.display_name, b.created_at from public.user_blocks b join public.profiles p on p.id = b.blocked
  where b.blocker = auth.uid() order by b.created_at desc
$$;

-- reports: kept for review by the C-Insight team; the reported person's recent messages are copied as evidence
create table public.reports (
  id bigint generated always as identity primary key,
  reporter uuid references public.profiles (id) on delete set null,
  reported uuid references public.profiles (id) on delete set null,
  conversation_id uuid references public.conversations (id) on delete set null,
  reason text not null check (reason in ('harassment', 'spam', 'hate', 'sexual', 'violence', 'underage', 'other')),
  note text not null default '' check (char_length(note) <= 500),
  evidence jsonb not null default '[]'::jsonb,
  status text not null default 'open' check (status in ('open', 'action_taken', 'no_action')),
  created_at timestamptz not null default now(),
  handled_at timestamptz
);
create index reports_open_idx on public.reports (status, created_at);
alter table public.reports enable row level security;
create policy "reports: own read" on public.reports for select to authenticated using ((select auth.uid()) = reporter);
create policy "reports: admins read" on public.reports for select to authenticated using ((select public.is_app_admin()));
create policy "reports: admins handle" on public.reports for update to authenticated using ((select public.is_app_admin())) with check ((select public.is_app_admin()));
grant select on public.reports to authenticated;
grant update (status, handled_at) on public.reports to authenticated;

create or replace function public.report_user(p_other uuid, p_conv uuid, p_reason text, p_note text, p_block boolean default false) returns bigint
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); ev jsonb := '[]'::jsonb; rid bigint;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  if p_other is null or p_other = me or not public.knows_person(p_other) then raise exception 'not allowed' using errcode = '42501'; end if;
  if (select count(*) from public.reports where reporter = me and created_at > now() - interval '1 day') >= 20 then
    raise exception 'too many reports today' using errcode = 'P0001';
  end if;
  if p_conv is not null then
    if not public.is_conv_member(p_conv) then raise exception 'not allowed' using errcode = '42501'; end if;
    select coalesce(jsonb_agg(jsonb_build_object('id', x.id, 'kind', x.kind, 'body', x.body, 'at', x.created_at) order by x.created_at), '[]'::jsonb) into ev
    from (select id, kind, body, created_at from public.messages where conversation_id = p_conv and sender = p_other order by created_at desc limit 20) x;
  end if;
  insert into public.reports (reporter, reported, conversation_id, reason, note, evidence)
  values (me, p_other, p_conv, p_reason, left(coalesce(p_note, ''), 500), ev) returning id into rid;
  if p_block then perform public.block_user(p_other); end if;
  return rid;
end $$;

revoke execute on function public.block_user(uuid), public.unblock_user(uuid), public.my_blocks(), public.report_user(uuid, uuid, text, text, boolean) from public, anon;
grant execute on function public.block_user(uuid), public.unblock_user(uuid), public.my_blocks(), public.report_user(uuid, uuid, text, text, boolean) to authenticated;

-- 18+ and terms: confirmed at sign-up (stored in the sign-up request) or later in the app
alter table public.profiles add column adult_confirmed_at timestamptz, add column terms_version text;

create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
declare ok boolean := coalesce(new.raw_user_meta_data ->> 'adult', '') = 'true';
begin
  insert into public.profiles (id, display_name, adult_confirmed_at, terms_version)
  values (new.id, left(coalesce(nullif(split_part(coalesce(new.email, ''), '@', 1), ''), 'Night owl'), 40),
          case when ok then now() end, case when ok then left(new.raw_user_meta_data ->> 'terms', 20) end);
  return new;
end $$;

create or replace function public.accept_terms(p_version text) returns void
language sql security definer set search_path = '' as $$
  update public.profiles set adult_confirmed_at = coalesce(adult_confirmed_at, now()), terms_version = left(p_version, 20) where id = auth.uid()
$$;
revoke execute on function public.accept_terms(text) from public, anon;
grant execute on function public.accept_terms(text) to authenticated;
