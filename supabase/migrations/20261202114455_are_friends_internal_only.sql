-- Only used inside other database functions; nobody needs to ask whether two other people are friends.
revoke execute on function public.are_friends(uuid, uuid) from authenticated;
