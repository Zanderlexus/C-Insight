-- Risk spin: instead of the safe wheel, a guest can risk a spin. Three of six segments win nothing;
-- the other three hold prizes about one tier better. Spins are earned with reviews and can never be bought.
alter table public.prize_pools drop constraint prize_pools_type_check;
alter table public.prize_pools add constraint prize_pools_type_check check (type in ('discount', 'softdrink', 'shot', 'cocktail', 'entry', 'bundle', 'nothing'));
alter table public.rewards drop constraint rewards_status_check;
alter table public.rewards add constraint rewards_status_check check (status in ('spin', 'ready', 'redeemed', 'lost'));
alter table public.rewards add column risk boolean not null default false;

insert into public.prize_pools (pool, idx, type, label, amount) values
 ('r0',0,'nothing','No luck',null),('r0',1,'discount','10% off entry',10),('r0',2,'nothing','No luck',null),('r0',3,'discount','15% off entry',15),('r0',4,'nothing','No luck',null),('r0',5,'softdrink','One soft drink',null),
 ('r1',0,'nothing','No luck',null),('r1',1,'discount','20% off entry',20),('r1',2,'nothing','No luck',null),('r1',3,'discount','25% off entry',25),('r1',4,'nothing','No luck',null),('r1',5,'softdrink','One soft drink',null),
 ('r5',0,'nothing','No luck',null),('r5',1,'discount','35% off entry',35),('r5',2,'nothing','No luck',null),('r5',3,'shot','One shot · 18+',null),('r5',4,'nothing','No luck',null),('r5',5,'discount','40% off entry',40),
 ('r10',0,'nothing','No luck',null),('r10',1,'cocktail','One cocktail or mocktail',null),('r10',2,'nothing','No luck',null),('r10',3,'entry','Free entry',null),('r10',4,'nothing','No luck',null),('r10',5,'discount','60% off entry',60),
 ('r15',0,'nothing','No luck',null),('r15',1,'bundle','Free entry + a cocktail',null),('r15',2,'nothing','No luck',null),('r15',3,'cocktail','Two cocktails or mocktails',null),('r15',4,'nothing','No luck',null),('r15',5,'entry','Free entry + cloakroom',null),
 ('r20',0,'nothing','No luck',null),('r20',1,'entry','Free entry for two',null),('r20',2,'nothing','No luck',null),('r20',3,'bundle','Free entry + two cocktails',null),('r20',4,'nothing','No luck',null),('r20',5,'bundle','Free entry for two + a cocktail each',null);

drop function public.spin_reward(uuid);
create or replace function public.spin_reward(p_id uuid, p_risk boolean default false) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); w public.rewards; i int; p public.prize_pools;
begin
  select * into w from public.rewards where id = p_id and user_id = me for update;
  if not found then raise exception 'not found' using errcode = '42501'; end if;
  if w.status <> 'spin' then return to_jsonb(w) - 'user_id'; end if;
  i := public.fair_index(6);
  select * into p from public.prize_pools where pool = (case when p_risk then 'r' else 'm' end) || w.milestone and idx = i;
  if p.type = 'nothing' then
    update public.rewards set status = 'lost', risk = true, wheel_index = i, won_at = now(), label = p.label where id = p_id returning * into w;
  else
    update public.rewards set status = 'ready', risk = p_risk, type = p.type, label = p.label, amount = p.amount, wheel_index = i,
      won_at = now(), expires_at = now() + interval '90 days' where id = p_id returning * into w;
  end if;
  return to_jsonb(w) - 'user_id';
end $$;
revoke execute on function public.spin_reward(uuid, boolean) from public, anon;
grant execute on function public.spin_reward(uuid, boolean) to authenticated;

create or replace function public.check_voucher(p_code text, p_club smallint) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare w public.rewards; st text;
begin
  if not public.is_club_staff(p_club) then raise exception 'not allowed' using errcode = '42501'; end if;
  select * into w from public.rewards where code = upper(trim(p_code));
  if not found or w.status = 'lost' then return jsonb_build_object('status', 'not_found'); end if;
  st := case when w.status = 'spin' then 'not_spun'
             when w.status = 'redeemed' then 'redeemed'
             when w.expires_at < now() then 'expired'
             when w.club_id is not null and w.club_id <> p_club then 'other_club'
             else 'ok' end;
  return jsonb_build_object('status', st, 'code', w.code, 'type', w.type, 'label', w.label, 'club', w.club_id,
    'expires_at', w.expires_at, 'redeemed_at', w.redeemed_at, 'redeemed_club', w.redeemed_club);
end $$;
