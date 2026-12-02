-- When the last member is gone (left or deleted their account), the conversation and its messages go too.
create or replace function public.drop_empty_conversation() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  delete from public.conversations c where c.id = old.conversation_id
    and not exists (select 1 from public.conversation_members m where m.conversation_id = old.conversation_id);
  return null;
end $$;
revoke execute on function public.drop_empty_conversation() from public, anon, authenticated;
create trigger conversation_members_after_delete after delete on public.conversation_members
  for each row execute function public.drop_empty_conversation();
delete from public.conversations c where not exists (select 1 from public.conversation_members m where m.conversation_id = c.id);
