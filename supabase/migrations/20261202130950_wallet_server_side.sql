-- C-Insight step 4: credits, spins, mystery packs and vouchers live on the server.
-- The phone only shows them. Prizes are drawn here; clubs redeem vouchers at the door.

-- prize pools (same odds as the app shows: six equal segments)
create table public.prize_pools (
  pool text not null,
  idx smallint not null check (idx between 0 and 5),
  type text not null check (type in ('discount', 'softdrink', 'shot', 'cocktail', 'entry', 'bundle')),
  label text not null,
  amount smallint,
  primary key (pool, idx)
);
alter table public.prize_pools enable row level security;
create policy "prizes: everyone reads" on public.prize_pools for select to anon, authenticated using (true);
grant select on public.prize_pools to anon, authenticated;
insert into public.prize_pools (pool, idx, type, label, amount) values
 ('m0',0,'discount','1% off entry',1),('m0',1,'discount','2% off entry',2),('m0',2,'discount','3% off entry',3),('m0',3,'discount','2% off entry',2),('m0',4,'discount','3% off entry',3),('m0',5,'discount','5% off entry',5),
 ('m1',0,'discount','5% off entry',5),('m1',1,'discount','6% off entry',6),('m1',2,'discount','7% off entry',7),('m1',3,'discount','8% off entry',8),('m1',4,'discount','9% off entry',9),('m1',5,'discount','10% off entry',10),
 ('m5',0,'discount','10% off entry',10),('m5',1,'discount','12% off entry',12),('m5',2,'discount','15% off entry',15),('m5',3,'discount','18% off entry',18),('m5',4,'discount','20% off entry',20),('m5',5,'softdrink','One soft drink',null),
 ('m10',0,'discount','20% off entry',20),('m10',1,'discount','25% off entry',25),('m10',2,'discount','30% off entry',30),('m10',3,'softdrink','One soft drink',null),('m10',4,'shot','One shot · 18+',null),('m10',5,'discount','35% off entry',35),
 ('m15',0,'discount','35% off entry',35),('m15',1,'discount','40% off entry',40),('m15',2,'discount','50% off entry',50),('m15',3,'cocktail','One cocktail or mocktail',null),('m15',4,'entry','Free entry',null),('m15',5,'discount','60% off entry',60),
 ('m20',0,'cocktail','One cocktail or mocktail',null),('m20',1,'entry','Free entry',null),('m20',2,'entry','Free entry + cloakroom',null),('m20',3,'bundle','Free entry + a cocktail',null),('m20',4,'cocktail','Two cocktails or mocktails',null),('m20',5,'bundle','Free entry + a cocktail',null);
-- packs reuse milestone pools
create table public.packs (
  id text primary key, name text not null, cost integer not null check (cost > 0), pool text not null
);
alter table public.packs enable row level security;
create policy "packs: everyone reads" on public.packs for select to anon, authenticated using (true);
grant select on public.packs to anon, authenticated;
insert into public.packs values ('starter','Warm-up',100,'m1'),('silver','Night Shift',300,'m5'),('gold','Headliner',600,'m15'),('backstage','Backstage',1000,'m20');

-- credit ledger: one row per earn or spend, the balance is the sum
create table public.credit_ledger (
  id bigint generated always as identity primary key,
  user_id uuid not null references public.profiles (id) on delete cascade,
  delta integer not null,
  kind text not null check (kind in ('earn', 'spend')),
  label text not null,
  ref text not null,
  club_id smallint references public.clubs (id) on delete set null,
  night date,
  created_at timestamptz not null default now(),
  unique (user_id, ref)
);
create index credit_ledger_user_idx on public.credit_ledger (user_id, created_at desc);
alter table public.credit_ledger enable row level security;
create policy "ledger: own" on public.credit_ledger for select to authenticated using (user_id = (select auth.uid()));
grant select on public.credit_ledger to authenticated;

-- rewards: spins waiting to be spun and vouchers
create table public.rewards (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  code text not null unique,
  source text not null check (source in ('milestone', 'pack')),
  milestone smallint,
  pack_id text references public.packs (id),
  club_id smallint references public.clubs (id) on delete set null,
  status text not null default 'spin' check (status in ('spin', 'ready', 'redeemed')),
  type text, label text, amount smallint, wheel_index smallint,
  issued_at timestamptz not null default now(),
  won_at timestamptz,
  expires_at timestamptz,
  redeemed_at timestamptz,
  redeemed_club smallint references public.clubs (id) on delete set null,
  unique (user_id, milestone)
);
create index rewards_user_idx on public.rewards (user_id, issued_at desc);
alter table public.rewards enable row level security;
create policy "rewards: own" on public.rewards for select to authenticated using (user_id = (select auth.uid()));
grant select on public.rewards to authenticated;

-- who redeemed which voucher (for the club's records; never shown to guests)
-- (kept when the guest deletes their account, so the club's count stays right)
create table public.voucher_redemptions (
  id bigint generated always as identity primary key,
  reward_id uuid unique references public.rewards (id) on delete set null,
  club_id smallint references public.clubs (id) on delete set null,
  staff_id uuid references public.profiles (id) on delete set null,
  label text,
  redeemed_at timestamptz not null default now()
);
create index voucher_redemptions_club_idx on public.voucher_redemptions (club_id, redeemed_at desc);
alter table public.voucher_redemptions enable row level security;

-- helpers
create or replace function public.new_voucher_code() returns text
language plpgsql volatile set search_path = '' as $$
declare a text := '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'; b bytea := extensions.gen_random_bytes(8); s text := 'CI-'; i int;
begin
  for i in 0..7 loop s := s || substr(a, (get_byte(b, i) % 32) + 1, 1); end loop;
  return s;
end $$;
create or replace function public.fair_index(n int) returns int
language plpgsql volatile set search_path = '' as $$
declare v int; lim int := (256 / n) * n;
begin
  loop v := get_byte(extensions.gen_random_bytes(1), 0); exit when v < lim; end loop;
  return v % n;
end $$;
revoke execute on function public.new_voucher_code() from public, anon, authenticated;
revoke execute on function public.fair_index(int) from public, anon, authenticated;

-- the wallet: credits earned for reviews and spins for milestones are added here, once.
-- Credits: 100 per club night, counted once per club and night, at most 4 per 7 days,
-- and only for nights from the last three weeks.
create or replace function public.my_wallet() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); r record; n int; m int; cid smallint;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  perform pg_advisory_xact_lock(hashtext('wallet:' || me::text));
  for r in select v.club_id, v.night, v.created_at from public.reviews v where v.user_id = me
           and not exists (select 1 from public.credit_ledger l where l.user_id = me and l.ref = 'review:' || v.club_id || ':' || v.night)
           order by v.created_at loop
    if r.night between (r.created_at at time zone 'Europe/Berlin')::date - 21 and (r.created_at at time zone 'Europe/Berlin')::date + 1
       and (select count(*) from public.credit_ledger l where l.user_id = me and l.kind = 'earn' and l.created_at > now() - interval '7 days') < 4 then
      insert into public.credit_ledger (user_id, delta, kind, label, ref, club_id, night)
      values (me, 100, 'earn', 'Club-night review', 'review:' || r.club_id || ':' || r.night, r.club_id, r.night) on conflict do nothing;
    end if;
  end loop;
  -- milestones count reviews that earned credits, so made-up nights can't skip ahead
  select count(*) into n from public.credit_ledger where user_id = me and kind = 'earn';
  foreach m in array array[0, 1, 5, 10, 15, 20] loop
    if n >= m and not exists (select 1 from public.rewards where user_id = me and milestone = m) then
      select l.club_id into cid from public.credit_ledger l where l.user_id = me and l.kind = 'earn' order by l.created_at, l.id offset greatest(m - 1, 0) limit 1;
      insert into public.rewards (user_id, code, source, milestone, club_id) values (me, public.new_voucher_code(), 'milestone', m, case when m = 0 then null else cid end)
      on conflict do nothing;
    end if;
  end loop;
  return jsonb_build_object(
    'balance', (select coalesce(sum(delta), 0) from public.credit_ledger where user_id = me),
    'reviews', n,
    'ledger', coalesce((select jsonb_agg(x order by x.created_at desc) from (select delta, kind, label, club_id, night, created_at from public.credit_ledger where user_id = me order by created_at desc limit 50) x), '[]'::jsonb),
    'rewards', coalesce((select jsonb_agg(to_jsonb(w) - 'user_id' order by w.issued_at) from public.rewards w where w.user_id = me), '[]'::jsonb)
  );
end $$;

create or replace function public.spin_reward(p_id uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); w public.rewards; i int; p public.prize_pools;
begin
  select * into w from public.rewards where id = p_id and user_id = me for update;
  if not found then raise exception 'not found' using errcode = '42501'; end if;
  if w.status <> 'spin' then return to_jsonb(w) - 'user_id'; end if;
  i := public.fair_index(6);
  select * into p from public.prize_pools where pool = 'm' || w.milestone and idx = i;
  update public.rewards set status = 'ready', type = p.type, label = p.label, amount = p.amount, wheel_index = i,
    won_at = now(), expires_at = now() + interval '90 days' where id = p_id returning * into w;
  return to_jsonb(w) - 'user_id';
end $$;

create or replace function public.open_pack(p_pack text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); k public.packs; bal int; i int; p public.prize_pools; w public.rewards;
begin
  if me is null then raise exception 'not signed in' using errcode = '42501'; end if;
  select * into k from public.packs where id = p_pack;
  if not found then raise exception 'unknown pack'; end if;
  perform pg_advisory_xact_lock(hashtext('wallet:' || me::text));
  select coalesce(sum(delta), 0) into bal from public.credit_ledger where user_id = me;
  if bal < k.cost then raise exception 'not enough credits' using errcode = 'P0001'; end if;
  i := public.fair_index(6);
  select * into p from public.prize_pools where pool = k.pool and idx = i;
  insert into public.rewards (user_id, code, source, pack_id, status, type, label, amount, wheel_index, won_at, expires_at)
  values (me, public.new_voucher_code(), 'pack', k.id, 'ready', p.type, p.label, p.amount, i, now(), now() + interval '90 days') returning * into w;
  insert into public.credit_ledger (user_id, delta, kind, label, ref) values (me, -k.cost, 'spend', k.name || ' pack', 'pack:' || w.id);
  return to_jsonb(w) - 'user_id';
end $$;

-- at the door: club teams look a voucher up, then redeem it
create or replace function public.check_voucher(p_code text, p_club smallint) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare w public.rewards; st text;
begin
  if not public.is_club_staff(p_club) then raise exception 'not allowed' using errcode = '42501'; end if;
  select * into w from public.rewards where code = upper(trim(p_code));
  if not found then return jsonb_build_object('status', 'not_found'); end if;
  st := case when w.status = 'spin' then 'not_spun'
             when w.status = 'redeemed' then 'redeemed'
             when w.expires_at < now() then 'expired'
             when w.club_id is not null and w.club_id <> p_club then 'other_club'
             else 'ok' end;
  return jsonb_build_object('status', st, 'code', w.code, 'type', w.type, 'label', w.label, 'club', w.club_id,
    'expires_at', w.expires_at, 'redeemed_at', w.redeemed_at, 'redeemed_club', w.redeemed_club);
end $$;

create or replace function public.redeem_voucher(p_code text, p_club smallint) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare res jsonb; rid uuid;
begin
  res := public.check_voucher(p_code, p_club);
  if res->>'status' <> 'ok' then return res; end if;
  update public.rewards set status = 'redeemed', redeemed_at = now(), redeemed_club = p_club
  where code = upper(trim(p_code)) and status = 'ready' returning id into rid;
  if rid is null then return public.check_voucher(p_code, p_club); end if;
  insert into public.voucher_redemptions (reward_id, club_id, staff_id, label) values (rid, p_club, auth.uid(), res->>'label');
  return res || jsonb_build_object('status', 'redeemed_now', 'redeemed_at', now());
end $$;

-- club insights now include voucher redemptions (what clubs pay for later)
create or replace function public.club_redemptions(cid smallint) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if not public.is_club_staff(cid) then raise exception 'not allowed' using errcode = '42501'; end if;
  return jsonb_build_object(
    'last30', (select count(*) from public.voucher_redemptions where club_id = cid and redeemed_at > now() - interval '30 days'),
    'total', (select count(*) from public.voucher_redemptions where club_id = cid),
    'recent', coalesce((select jsonb_agg(x) from (select label, redeemed_at from public.voucher_redemptions where club_id = cid order by redeemed_at desc limit 10) x), '[]'::jsonb));
end $$;

do $$ declare f text; begin
  foreach f in array array['my_wallet()', 'spin_reward(uuid)', 'open_pack(text)', 'check_voucher(text, smallint)', 'redeem_voucher(text, smallint)', 'club_redemptions(smallint)'] loop
    execute format('revoke execute on function public.%s from public, anon', f);
    execute format('grant execute on function public.%s to authenticated', f);
  end loop;
end $$;

-- the guest's wallet updates live when the club redeems a voucher
alter publication supabase_realtime add table public.rewards;
