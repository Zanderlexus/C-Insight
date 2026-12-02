-- Direct chats: you may write while you are friends with the other person, even if they hid the chat.
create or replace function public.can_post(cid uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select public.is_conv_member(cid) and exists (
    select 1 from public.conversations c where c.id = cid and (
      c.kind = 'group'
      or exists (select 1 from unnest(string_to_array(c.dm_key, ':')) x where x::uuid <> auth.uid() and public.are_friends(auth.uid(), x::uuid))
    )
  )
$$;
