-- Club teams can edit their info: links shown as buttons must be plain https URLs.
alter table public.clubs add constraint clubs_info_links_https check (
  coalesce(info->>'website', '') = '' or (info->>'website') ~ '^https://[^\s"''<>]+$'
);
alter table public.clubs add constraint clubs_info_events_https check (
  coalesce(info->>'eventsUrl', '') = '' or (info->>'eventsUrl') ~ '^https://[^\s"''<>]+$'
);
alter table public.clubs add constraint clubs_info_size check (pg_column_size(info) < 20000);
