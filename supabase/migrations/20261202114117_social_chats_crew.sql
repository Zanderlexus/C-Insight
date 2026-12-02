-- C-Insight step 3: real crew (friends), conversations, messages and night-plan replies.
-- People can only message friends: a friend request must be accepted first.

-- friends: one row per pair, user_low < user_high
create table public.friendships (
  user_low uuid not null references public.profiles (id) on delete cascade,
  user_high uuid not null references public.profiles (id) on delete cascade,
  requested_by uuid not null references public.profiles (id) on delete cascade,
  status text not null default 'pending' check (status in ('pending', 'accepted')),
  created_at timestamptz not null default now(),
  accepted_at timestamptz,
  primary key (user_low, user_high),
  check (user_low < user_high),
  check (requested_by in (user_low, user_high))
);
create index friendships_high_idx on public.friendships (user_high);
alter table public.friendships enable row level security;
create policy "friends: see own" on public.friendships for select to authenticated
  using ((select auth.uid()) in (user_low, user_high));
grant select on public.friendships to authenticated;

create table public.conversations (
  id uuid primary key default gen_random_uuid(),
  kind text not null check (kind in ('direct', 'group')),
  title text check (title is null or char_length(title) between 1 and 40),
  dm_key text unique,
  created_by uuid references public.profiles (id) on delete set null,
  created_at timestamptz not null default now(),
  last_message_at timestamptz not null default now(),
  check ((kind = 'direct') = (dm_key is not null))
);
alter table public.conversations enable row level security;

create table public.conversation_members (
  conversation_id uuid not null references public.conversations (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  joined_at timestamptz not null default now(),
  last_read_at timestamptz not null default now(),
  primary key (conversation_id, user_id)
);
create index conversation_members_user_idx on public.conversation_members (user_id);
alter table public.conversation_members enable row level security;

create table public.messages (
  id bigint generated always as identity primary key,
  conversation_id uuid not null references public.conversations (id) on delete cascade,
  sender uuid references public.profiles (id) on delete set null,
  kind text not null default 'text' check (kind in ('text', 'plan', 'home', 'sys')),
  body text not null default '' check (char_length(body) <= 2000),
  meta jsonb not null default '{}'::jsonb check (pg_column_size(meta) < 2000),
  created_at timestamptz not null default now()
);
create index messages_conv_idx on public.messages (conversation_id, created_at desc);
alter table public.messages enable row level security;

create table public.plan_rsvps (
  message_id bigint not null references public.messages (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  conversation_id uuid not null references public.conversations (id) on delete cascade,
  answer text not null check (answer in ('in', 'maybe', 'out')),
  updated_at timestamptz not null default now(),
  primary key (message_id, user_id)
);
alter table public.plan_rsvps enable row level security;

-- helpers
create or replace function public.is_conv_member(cid uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.conversation_members where conversation_id = cid and user_id = auth.uid())
$$;
create or replace function public.are_friends(a uuid, b uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.friendships where user_low = least(a, b) and user_high = greatest(a, b) and status = 'accepted')
$$;
-- in a direct chat both people must still be friends; in a group any member may post
create or replace function public.can_post(cid uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select public.is_conv_member(cid) and (
    (select kind from public.conversations where id = cid) = 'group'
    or exists (select 1 from public.conversation_members m where m.conversation_id = cid and m.user_id <> auth.uid() and public.are_friends(auth.uid(), m.user_id))
  )
$$;
revoke execute on function public.is_conv_member(uuid) from public, anon;
revoke execute on function public.are_friends(uuid, uuid) from public, anon;
revoke execute on function public.can_post(uuid) from public, anon;
grant execute on function public.is_conv_member(uuid) to authenticated;
grant execute on function public.are_friends(uuid, uuid) to authenticated;
grant execute on function public.can_post(uuid) to authenticated;

-- read access: members only
create policy "conversations: members read" on public.conversations for select to authenticated using ((select public.is_conv_member(id)));
create policy "members: members read" on public.conversation_members for select to authenticated using ((select public.is_conv_member(conversation_id)));
create policy "messages: members read" on public.messages for select to authenticated using ((select public.is_conv_member(conversation_id)));
create policy "messages: members post" on public.messages for insert to authenticated
  with check (sender = (select auth.uid()) and kind in ('text', 'plan', 'home') and (select public.can_post(conversation_id)));
create policy "messages: delete own" on public.messages for delete to authenticated using (sender = (select auth.uid()));
create policy "rsvps: members read" on public.plan_rsvps for select to authenticated using ((select public.is_conv_member(conversation_id)));
create policy "rsvps: own insert" on public.plan_rsvps for insert to authenticated
  with check (user_id = (select auth.uid()) and (select public.is_conv_member(conversation_id))
    and exists (select 1 from public.messages m where m.id = message_id and m.conversation_id = plan_rsvps.conversation_id and m.kind = 'plan'));
create policy "rsvps: own update" on public.plan_rsvps for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()) and (select public.is_conv_member(conversation_id)));

grant select on public.conversations, public.conversation_members, public.messages, public.plan_rsvps to authenticated;
grant insert (conversation_id, sender, kind, body, meta), delete on public.messages to authenticated;
grant insert, update (answer, updated_at) on public.plan_rsvps to authenticated;

-- keep conversations sorted by activity, and slow down floods (30 messages a minute)
create or replace function public.on_message() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if new.sender is not null and (select count(*) from public.messages where sender = new.sender and created_at > now() - interval '1 minute') >= 30 then
    raise exception 'slow down' using errcode = 'P0001';
  end if;
  new.created_at := now();
  update public.conversations set last_message_at = now() where id = new.conversation_id;
  return new;
end $$;
create trigger messages_before_insert before insert on public.messages for each row execute function public.on_message();

-- people: name and username of friends, requests and chat partners (never anyone else)
create or replace function public.my_contacts()
returns table (id uuid, handle text, display_name text, relation text, requested_by_me boolean)
language sql stable security definer set search_path = '' as $$
  with f as (
    select case when user_low = auth.uid() then user_high else user_low end as other, status, requested_by = auth.uid() as mine
    from public.friendships where auth.uid() in (user_low, user_high)
  ), co as (
    select distinct m2.user_id as other from public.conversation_members m1
    join public.conversation_members m2 on m2.conversation_id = m1.conversation_id and m2.user_id <> m1.user_id
    where m1.user_id = auth.uid()
  )
  select p.id, p.handle, p.display_name,
    coalesce(f.status, 'chat') as relation, coalesce(f.mine, false)
  from public.profiles p
  left join f on f.other = p.id
  where p.id in (select other from f union select other from co)
$$;

create or replace function public.find_profile(p_handle text)
returns table (id uuid, handle text, display_name text)
language sql stable security definer set search_path = '' as $$
  select p.id, p.handle, p.display_name from public.profiles p
  where auth.uid() is not null and p.handle = lower(trim(both '@ ' from p_handle))
$$;

create or replace function public.request_friend(p_handle text) returns text
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); other uuid; row public.friendships;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  select id into other from public.profiles where handle = lower(trim(both '@ ' from p_handle));
  if other is null then return 'not_found'; end if;
  if other = me then return 'self'; end if;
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
  if p_accept then
    update public.friendships set status = 'accepted', accepted_at = now()
    where user_low = least(me, p_other) and user_high = greatest(me, p_other) and status = 'pending' and requested_by = p_other;
  else
    delete from public.friendships where user_low = least(me, p_other) and user_high = greatest(me, p_other) and status = 'pending';
  end if;
end $$;

create or replace function public.remove_friend(p_other uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then raise exception 'not signed in' using errcode = '42501'; end if;
  delete from public.friendships where user_low = least(auth.uid(), p_other) and user_high = greatest(auth.uid(), p_other);
end $$;

create or replace function public.open_direct(p_other uuid) returns uuid
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); k text; cid uuid;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  if not public.are_friends(me, p_other) then raise exception 'not friends' using errcode = '42501'; end if;
  k := least(me, p_other)::text || ':' || greatest(me, p_other)::text;
  select id into cid from public.conversations where dm_key = k;
  if cid is null then
    insert into public.conversations (kind, dm_key, created_by) values ('direct', k, me) returning id into cid;
  end if;
  insert into public.conversation_members (conversation_id, user_id) values (cid, me), (cid, p_other) on conflict do nothing;
  return cid;
end $$;

create or replace function public.create_group(p_title text, p_members uuid[]) returns uuid
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); cid uuid; m uuid;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  if char_length(trim(coalesce(p_title, ''))) not between 1 and 40 then raise exception 'group name is required'; end if;
  if coalesce(array_length(p_members, 1), 0) not between 1 and 30 then raise exception 'pick 1 to 30 friends'; end if;
  foreach m in array p_members loop
    if not public.are_friends(me, m) then raise exception 'only friends can be added' using errcode = '42501'; end if;
  end loop;
  insert into public.conversations (kind, title, created_by) values ('group', trim(p_title), me) returning id into cid;
  insert into public.conversation_members (conversation_id, user_id) select cid, x from unnest(array_append(p_members, me)) x on conflict do nothing;
  insert into public.messages (conversation_id, sender, kind, body, meta) values (cid, null, 'sys', 'created', jsonb_build_object('by', me));
  return cid;
end $$;

create or replace function public.add_group_member(p_conv uuid, p_user uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid();
begin
  if not public.is_conv_member(p_conv) then raise exception 'not allowed' using errcode = '42501'; end if;
  if (select kind from public.conversations where id = p_conv) <> 'group' then raise exception 'not a group'; end if;
  if not public.are_friends(me, p_user) then raise exception 'only friends can be added' using errcode = '42501'; end if;
  if (select count(*) from public.conversation_members where conversation_id = p_conv) >= 31 then raise exception 'group is full'; end if;
  insert into public.conversation_members (conversation_id, user_id) values (p_conv, p_user) on conflict do nothing;
  if found then
    insert into public.messages (conversation_id, sender, kind, body, meta) values (p_conv, null, 'sys', 'added', jsonb_build_object('by', me, 'who', p_user));
  end if;
end $$;

create or replace function public.leave_conversation(p_conv uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid();
begin
  if not public.is_conv_member(p_conv) then return; end if;
  delete from public.conversation_members where conversation_id = p_conv and user_id = me;
  if not exists (select 1 from public.conversation_members where conversation_id = p_conv) then
    delete from public.conversations where id = p_conv;
  elsif (select kind from public.conversations where id = p_conv) = 'group' then
    insert into public.messages (conversation_id, sender, kind, body, meta) values (p_conv, null, 'sys', 'left', jsonb_build_object('who', me));
  end if;
end $$;

create or replace function public.mark_read(p_conv uuid) returns void
language sql security definer set search_path = '' as $$
  update public.conversation_members set last_read_at = now() where conversation_id = p_conv and user_id = auth.uid()
$$;

create or replace function public.set_rsvp(p_message bigint, p_answer text) returns void
language plpgsql security definer set search_path = '' as $$
declare cid uuid;
begin
  if p_answer not in ('in', 'maybe', 'out') then raise exception 'bad answer'; end if;
  select conversation_id into cid from public.messages where id = p_message and kind = 'plan';
  if cid is null or not public.is_conv_member(cid) then raise exception 'not allowed' using errcode = '42501'; end if;
  insert into public.plan_rsvps (message_id, user_id, conversation_id, answer) values (p_message, auth.uid(), cid, p_answer)
  on conflict (message_id, user_id) do update set answer = excluded.answer, updated_at = now();
end $$;

-- the chat list: one row per conversation with members, last message and unread count
create or replace function public.my_conversations()
returns table (id uuid, kind text, title text, last_message_at timestamptz, members jsonb, last jsonb, unread integer)
language sql stable security definer set search_path = '' as $$
  select c.id, c.kind, c.title, c.last_message_at,
    (select coalesce(jsonb_agg(m.user_id), '[]'::jsonb) from public.conversation_members m where m.conversation_id = c.id and m.user_id <> auth.uid()),
    (select to_jsonb(x) from (select l.sender, l.kind, left(l.body, 120) as body, l.meta, l.created_at from public.messages l where l.conversation_id = c.id order by l.created_at desc, l.id desc limit 1) x),
    (select count(*)::int from public.messages u where u.conversation_id = c.id and u.created_at > me.last_read_at and u.sender is distinct from auth.uid() and u.kind <> 'sys')
  from public.conversation_members me join public.conversations c on c.id = me.conversation_id
  where me.user_id = auth.uid()
  order by c.last_message_at desc
  limit 200
$$;

do $$ declare f text; begin
  foreach f in array array['my_contacts()', 'find_profile(text)', 'request_friend(text)', 'respond_friend(uuid, boolean)', 'remove_friend(uuid)', 'open_direct(uuid)',
    'create_group(text, uuid[])', 'add_group_member(uuid, uuid)', 'leave_conversation(uuid)', 'mark_read(uuid)', 'set_rsvp(bigint, text)', 'my_conversations()'] loop
    execute format('revoke execute on function public.%s from public, anon', f);
    execute format('grant execute on function public.%s to authenticated', f);
  end loop;
end $$;
revoke execute on function public.on_message() from public, anon, authenticated;

-- live updates in the app (inserts and updates are filtered by the policies above;
-- friendships and members are not published because delete events would reach every subscriber)
alter publication supabase_realtime add table public.messages, public.plan_rsvps;
