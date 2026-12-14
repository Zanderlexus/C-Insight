-- C-Insight focuses on Osnabrück: remove Ritter Butzke (Berlin, id 3) and Kowalski (Stuttgart, id 4).
-- Their events, reviews, drinks and staff go with them; credits and rewards keep their history (club set to null).
delete from public.clubs where id in (3, 4);
