-- Data minimisation: a new profile no longer takes its display name from the email address
-- (friends would see part of it). It starts as "Night owl" until the person picks a name.
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
declare ok boolean := coalesce(new.raw_user_meta_data ->> 'adult', '') = 'true';
begin
  insert into public.profiles (id, display_name, adult_confirmed_at, terms_version)
  values (new.id, 'Night owl', case when ok then now() end, case when ok then left(new.raw_user_meta_data ->> 'terms', 20) end);
  return new;
end $$;
