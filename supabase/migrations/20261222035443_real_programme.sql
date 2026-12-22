-- The real programme of the three clubs, read from their public calendars on 22 December 2026.
-- Prices and minimum ages only where the club's own page states them. Events for under-18s are left out.
insert into public.events (club_id, title, starts_at, price_cents, min_age, is_demo, source, url, checked_on, time_known)
select v.club_id, v.title, v.local_time::timestamp at time zone 'Europe/Berlin', v.price, v.age, false, 'website', v.url, date '2026-12-22', v.timed
from (values
  -- Brücks
  (0::smallint, 'Willkommen Zu Hause', '2026-12-25 23:00', null::int, 20::smallint, 'https://www.bruecks.club/events/willkommen-zu-hause-main-mixed-music-kubik-techno-bounce-zelt-house-25-12-2026', true),
  (0, 'Brücklyn Beats', '2026-12-26 23:00', null, 21, 'https://www.bruecks.club/events/brucklyn-beats-main-mixed-music-kubik-techno-zelt-rap-rnb-26-12-2026', true),
  (0, 'Silvester 2026/2027 auf 3 Areas', '2026-12-31 22:00', null, 20, 'https://www.bruecks.club/events/silvester-2026-2027-auf-3-areas-31-12-2026', true),
  -- Alando Palais
  (5, 'Das Fest nach dem Fest!', '2026-12-24 23:00', null, null, 'https://alando-palais.de/veranstaltungen/das-fest-nach-dem-fest/', true),
  (5, 'DARDAN live', '2026-12-25 22:00', null, null, 'https://alando-palais.de/veranstaltungen/dardan-live/', true),
  (5, 'Gonzo Vibes x Afro Power – Christmas Edition', '2026-12-26 22:00', null, null, 'https://alando-palais.de/veranstaltungen/gonzo-vibes-x-afro-power-christmas-edition/', true),
  (5, 'Russian Sensation Festival', '2026-12-26 22:00', null, null, 'https://alando-palais.de/veranstaltungen/russian-sensation-festival/', true),
  (5, 'RNBABY & KaffeeHouse – Homecoming', '2026-12-27 15:00', null, null, 'https://alando-palais.de/veranstaltungen/rnbaby-kaffeehouse-homecoming/', true),
  (5, 'Die Alando Silvester Party 2026', '2026-12-31 20:30', null, null, 'https://alando-palais.de/veranstaltungen/die-alando-silvester-party-2026/', true),
  (5, 'Flashback – 10 Jahre rückwärts!', '2027-01-02 22:00', null, null, 'https://alando-palais.de/club-events-osnabrueck/', true),
  (5, 'Ü30 Party', '2027-01-09 20:30', null, null, 'https://alando-palais.de/veranstaltungen/ue30-party/', true),
  (5, 'Fussball Players Party', '2027-01-15 20:00', null, null, 'https://alando-palais.de/veranstaltungen/fussball-players-party/', true),
  (5, 'Beats & Comedy | Stand-up meets Old School', '2027-01-16 18:00', null, null, 'https://alando-palais.de/veranstaltungen/beats-comedy-stand-up-meets-old-school/', true),
  (5, 'Alando 90er x 00er Jahre Party', '2027-01-16 22:00', null, null, 'https://alando-palais.de/veranstaltungen/alando-90er-x-00er-jahre-party/', true),
  (5, 'FOMOH', '2027-01-22 22:00', null, null, 'https://alando-palais.de/veranstaltungen/fomoh/', true),
  (5, 'Alando Karnevals-Afterparty', '2027-01-22 23:00', null, null, 'https://alando-palais.de/veranstaltungen/alando-karnevals-afterparty/', true),
  (5, '70 Jahre BRAVO – Die größte Party unserer Generation', '2027-01-23 20:00', null, null, 'https://alando-palais.de/veranstaltungen/70-jahre-bravo-die-groesste-party-unserer-generation/', true),
  (5, 'Alando NEON Clash x BDAY Night', '2027-01-23 22:00', null, null, 'https://alando-palais.de/veranstaltungen/alando-neon-clash-x-bday-night/', true),
  (5, 'Die Helene Fischer Tribute Show', '2027-01-30 18:00', null, null, 'https://alando-palais.de/veranstaltungen/die-helene-fischer-tribute-show/', true),
  (5, 'Comedy: Luisa Charlotte Schulz | Stabil instabil', '2027-02-18 18:30', null, null, 'https://alando-palais.de/veranstaltungen/comedy-luisa-charlotte-schulz-stabil-instabil/', true),
  (5, 'Outside World', '2027-02-27 20:00', null, null, 'https://alando-palais.de/veranstaltungen/outside-world/', true),
  (5, 'Alando Mallorca Party – live: Rumbombe', '2027-02-27 22:00', null, null, 'https://alando-palais.de/veranstaltungen/alando-mallorca-party-live-rumbombe/', true),
  (5, 'MAMAGEHTTANZEN', '2027-03-05 20:00', null, null, 'https://alando-palais.de/veranstaltungen/mamagehttanzen/', true),
  (5, 'Still Collins – The Very Best of Phil Collins & Genesis', '2027-03-06 18:00', null, null, 'https://alando-palais.de/veranstaltungen/still-collins-the-very-best-of-phil-collins-genesis-live/', true),
  (5, 'Quatsch Comedy Club – Die Live Show', '2027-03-11 19:00', null, null, 'https://alando-palais.de/veranstaltungen/quatsch-comedy-club-die-live-show/', true),
  (5, 'Old School Vibes', '2027-03-28 23:00', null, null, 'https://alando-palais.de/veranstaltungen/old-school-vibes/', true),
  (5, 'Gestört aber GeiL', '2027-04-03 22:00', null, null, 'https://alando-palais.de/veranstaltungen/gestoert-aber-geil/', true),
  -- Kleine Freiheit (the calendar gives no start time for Kleiner Freitag)
  (6, 'Kleiner Freitag', '2026-12-24 22:00', 500, null, 'https://www.kleinefreiheit.info/', false),
  (6, 'RE:WIND', '2026-12-25 23:00', null, null, 'https://www.kleinefreiheit.info/index.php/detail/rewind-25-12-2026/', true),
  (6, 'Silvester in Freiheit', '2026-12-31 23:00', 1500, null, 'https://www.kleinefreiheit.info/index.php/detail/silvesterparty-31-12-26/', true),
  (6, 'Kleiner Freitag', '2027-01-07 22:00', 500, null, 'https://www.kleinefreiheit.info/', false),
  (6, 'Kleiner Freitag', '2027-01-14 22:00', 500, null, 'https://www.kleinefreiheit.info/', false),
  (6, 'Live: von Grambusch', '2027-01-15 20:00', 2050, null, 'https://www.kleinefreiheit.info/index.php/detail/von-grambusch-15-01-2027/', true),
  (6, 'Kleiner Freitag', '2027-01-21 22:00', 500, null, 'https://www.kleinefreiheit.info/', false),
  (6, 'Live: Antifuchs', '2027-01-22 19:30', 3800, null, 'https://www.kleinefreiheit.info/index.php/detail/antifuchs-22-01-2027/', true),
  (6, 'Live: Gringo Mayer', '2027-02-11 20:00', 3470, null, 'https://www.kleinefreiheit.info/index.php/detail/gringo-mayer-11-02-2027/', true),
  (6, 'Live: Matze Rossi & Band', '2027-02-20 20:00', 3370, null, 'https://www.kleinefreiheit.info/index.php/detail/matze-rossi-und-band-20-02-2027/', true),
  (6, 'Live: Make A Move', '2027-04-02 20:00', 2820, null, 'https://www.kleinefreiheit.info/index.php/detail/make-a-move-02-04-2027/', true)
) as v (club_id, title, local_time, price, age, url, timed);
