-- Replace the two fictional demo clubs (BLAUWERK, NACHTGARTEN) with two real Osnabrück clubs.
-- Their events cascade away; no reviews, vouchers or staff pointed at them.
delete from public.clubs where id in (1, 2) and is_fictional;

insert into public.clubs (id, slug, name, city, genre, art, tone, lat, lng, entry_age, is_fictional, info) values
  (5, 'alando-palais', 'Alando Palais', 'Osnabrück', 'Party · Charts · Theme nights', 'g-hiphop', 'cyan', 52.2712368, 8.0562127, 18, false, '{"label": "Official club information", "researched": "5 December 2026", "description": "Osnabrück''s largest club, built into a remodelled former indoor swimming pool. Club nights, theme parties, Ü30 parties, concerts and comedy across several areas.", "address": "Pottgraben 60, 49074 Osnabrück", "hours": "Most club nights start at 22:00; Ü30 parties earlier. Check the event calendar.", "entry": "Age limits depend on the event. Check each event''s entry rules.", "music": "Club nights · theme parties (90s, Schlager, Mallorca) · Ü30 · concerts and comedy", "highlights": ["Largest club in Osnabrück", "Former indoor swimming pool", "Theme parties and Ü30", "Hotel 100 m away"], "contact": "alando-palais.de/kontakt", "website": "https://alando-palais.de/", "eventsUrl": "https://alando-palais.de/club-events-osnabrueck/", "sources": [{"label": "Club & events", "url": "https://alando-palais.de/club-events-osnabrueck/"}, {"label": "Address", "url": "https://alando-palais.de/kontakt/"}, {"label": "City of Osnabrück", "url": "https://erleben.osnabrueck.de/en/experience-city/worth-seeing/alando-palais/"}]}'::jsonb),
  (6, 'kleine-freiheit', 'Kleine Freiheit', 'Osnabrück', 'Pop · Hip-Hop · Electro · Live', 'g-electronic', 'gold', 52.2679423, 8.0587698, 18, false, '{"label": "Official club information", "researched": "5 December 2026", "description": "A club and live venue in Osnabrück-Fledder. Every Thursday is “Kleiner Freitag” with pop, hip-hop and electro from the house DJs; weekends bring parties and live concerts.", "address": "Dammstraße 2, 49084 Osnabrück", "hours": "Event nights vary; check the calendar. Many club nights start at 22:00 or later.", "entry": "Kleiner Freitag: €5 entry. Age limits depend on the event; many club nights are 18+.", "music": "Pop · Hip-Hop · Electro on Thursdays; parties and live concerts at weekends", "highlights": ["Kleiner Freitag every Thursday", "Live concerts", "Near Brücks"], "contact": "Phone 0541 93131278", "website": "https://www.kleinefreiheit.info/", "eventsUrl": "https://www.kleinefreiheit.info/", "sources": [{"label": "Programme, address & phone", "url": "https://www.kleinefreiheit.info/"}, {"label": "Event example (18+)", "url": "https://de.ra.co/events/2455995"}]}'::jsonb);

-- Dates and titles from the clubs' own calendars (5 Dec 2026); prices are examples, so the rows stay marked as demo.
insert into public.events (club_id, title, starts_at, price_cents, min_age, is_demo) values
  (5,'Alando Club Nacht',('2026-12-05 22:00'::timestamp at time zone 'Europe/Berlin'),1000,18,true),
  (5,'SHINDY LIVE x 15 Jahre We Love Blackmusic',('2026-12-05 22:00'::timestamp at time zone 'Europe/Berlin'),2500,18,true),
  (5,'Cocktail Night',('2026-12-11 22:00'::timestamp at time zone 'Europe/Berlin'),800,18,true),
  (5,'BDAY Night x Karaoke',('2026-12-12 22:00'::timestamp at time zone 'Europe/Berlin'),800,18,true),
  (5,'Mallorca Party mit Lorenz Büffel',('2026-12-18 22:00'::timestamp at time zone 'Europe/Berlin'),1500,18,true),
  (5,'Ü30 Party',('2026-12-19 20:30'::timestamp at time zone 'Europe/Berlin'),1000,18,true),
  (5,'Christmas School Party',('2026-12-22 22:00'::timestamp at time zone 'Europe/Berlin'),800,18,true),
  (5,'Das Fest nach dem Fest!',('2026-12-24 23:00'::timestamp at time zone 'Europe/Berlin'),1000,18,true),
  (5,'Alando Club Nacht',('2026-12-25 22:00'::timestamp at time zone 'Europe/Berlin'),1000,18,true),
  (5,'Alando Club Nacht',('2026-12-26 22:00'::timestamp at time zone 'Europe/Berlin'),1000,18,true),
  (5,'Die Alando Silvester Party 2026',('2026-12-31 20:30'::timestamp at time zone 'Europe/Berlin'),3000,18,true),
  (5,'FOMOH',('2027-01-22 22:00'::timestamp at time zone 'Europe/Berlin'),1000,18,true),
  (5,'70 Jahre BRAVO – die größte Party',('2027-01-23 20:00'::timestamp at time zone 'Europe/Berlin'),1500,18,true),
  (6,'Disco 2000',('2026-12-05 22:00'::timestamp at time zone 'Europe/Berlin'),800,18,true),
  (6,'Kleiner Freitag',('2026-12-10 22:00'::timestamp at time zone 'Europe/Berlin'),500,18,true),
  (6,'BOUNCE',('2026-12-11 22:00'::timestamp at time zone 'Europe/Berlin'),800,18,true),
  (6,'Kleiner Freitag',('2026-12-17 22:00'::timestamp at time zone 'Europe/Berlin'),500,18,true),
  (6,'queer code',('2026-12-18 22:00'::timestamp at time zone 'Europe/Berlin'),800,18,true),
  (6,'FREIDREHEN',('2026-12-19 22:00'::timestamp at time zone 'Europe/Berlin'),800,18,true),
  (6,'Kleiner Freitag',('2026-12-24 22:00'::timestamp at time zone 'Europe/Berlin'),500,18,true),
  (6,'RE:WIND',('2026-12-25 22:00'::timestamp at time zone 'Europe/Berlin'),800,18,true),
  (6,'Silvester in Freiheit',('2026-12-31 22:00'::timestamp at time zone 'Europe/Berlin'),2000,18,true),
  (6,'Kleiner Freitag',('2027-01-07 22:00'::timestamp at time zone 'Europe/Berlin'),500,18,true),
  (6,'Kleiner Freitag',('2027-01-14 22:00'::timestamp at time zone 'Europe/Berlin'),500,18,true),
  (6,'Kleiner Freitag',('2027-01-21 22:00'::timestamp at time zone 'Europe/Berlin'),500,18,true);
