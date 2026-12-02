-- Events added by clubs are real unless explicitly marked as demo.
alter table public.events alter column is_demo set default false;
