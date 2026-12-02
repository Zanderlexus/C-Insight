-- A hidden direct chat comes back for both people as soon as one of them writes again (with the new message unread).
create or replace function public.on_message() returns trigger
language plpgsql security definer set search_path = '' as $$
declare k text;
begin
  if new.sender is not null and (select count(*) from public.messages where sender = new.sender and created_at > now() - interval '1 minute') >= 30 then
    raise exception 'slow down' using errcode = 'P0001';
  end if;
  new.created_at := now();
  update public.conversations set last_message_at = now() where id = new.conversation_id returning dm_key into k;
  if k is not null then
    insert into public.conversation_members (conversation_id, user_id, last_read_at)
    select new.conversation_id, x::uuid, now() - interval '1 millisecond' from unnest(string_to_array(k, ':')) x
    where exists (select 1 from public.profiles where id = x::uuid)
    on conflict do nothing;
  end if;
  return new;
end $$;
revoke execute on function public.on_message() from public, anon, authenticated;
