# C-Insight database (Supabase)

Project: `smtihdcdpuwvbaqrrzhk`, region eu-west-1 (Ireland). The migrations in
`migrations/` are applied to that project; this folder keeps them in the repository
so the schema is reviewable and reproducible.

| Table | Who can read | Who can write |
|---|---|---|
| `clubs`, `events` | everyone | the club's team (events, details) and admins |
| `profiles` | the owner | the owner (name, username) |
| `reviews` | the owner; everyone else only sees totals via `club_review_stats()` | only via `submit_review`, at the club (the owner can delete) |
| `mood_reports` | the owner; everyone else only sees averages via `club_moods()` | only via `report_mood`, at the club |
| `user_state` | the owner | the owner (synced app state) |
| `drinks` | everyone (active drinks); the club team also sees hidden ones | the club team |
| `club_staff` | each person sees their own memberships | admins, via `grant_club_access` / `revoke_club_access` |
| `app_admins` | each admin sees their own row | only directly in the database |
| `friendships` | the two people involved | via `request_friend`, `respond_friend`, `remove_friend` |
| `conversations`, `conversation_members` | members of the chat | via `open_direct`, `create_group`, `add_group_member`, `leave_conversation` |
| `messages` | members of the chat | members, as themselves; direct chats only while still friends; 30 per minute |
| `plan_rsvps` | members of the chat | each person their own answer, via `set_rsvp` |
| `credit_ledger`, `rewards` | the owner | only the server, via `my_wallet`, `spin_reward`, `open_pack` |
| `voucher_redemptions` | nobody directly; clubs see counts via `club_redemptions` | via `redeem_voucher` |
| `prize_pools`, `packs` | everyone | only directly in the database |

Club teams edit their own club's events, drinks and details (`genre`, `entry_age`, `info`);
name and location stay with admins. `club_insights(club)` gives a club team its ratings
and anonymous review texts. Admins also have `list_club_staff` and `create_club`.

Crew and chats: people find each other only by exact username (`find_profile`), and only friends can
message each other. `my_contacts()` and `my_conversations()` give the app names, chats and unread counts.
New messages and plan answers reach the app live through Supabase Realtime (`messages`, `plan_rsvps`, and `crew_events` for new and accepted crew requests);
the same row-level security decides who receives them.

Reviews on site: `submit_review(club, rating, text, lat, lng, accuracy)` only saves a review when the phone is
within 40 m of the club, i.e. inside it (plus up to 40 m for GPS inaccuracy, at most 80 m; positions less accurate than 150 m are refused; migration `20261205014053_review_inside_club`), always for tonight (a night runs until 8 am
Berlin time). The position is not stored. Only these verified reviews earn credits.

Credits and vouchers (step 4): `my_wallet()` adds 100 credits per verified club night (once per club and night,
at most 4 a week, nights from the last 3 weeks) and the milestone spins, then returns balance, history and
vouchers. Prizes are drawn on the server (`spin_reward`, `open_pack`). A spin can be a safe spin (always wins) or a risk spin (`p_risk`: half the segments win nothing, the others hold better prizes). Club teams check and redeem voucher
codes at the door with `check_voucher` and `redeem_voucher`; a code works once, and redemptions are counted
per club for billing.

`delete_my_account()` lets a signed-in user delete their account and everything linked to it, including the messages they wrote.

The seed migration `20261201201100_seed_clubs_and_events` (5 clubs and 16 weeks of demo
events) is stored in the project and is not repeated here.
`20261205013227_real_osnabrueck_clubs` removes the two fictional clubs (ids 1 and 2) and adds
Alando Palais (5) and Kleine Freiheit (6) in Osnabrück, with event dates from their own calendars
(prices are examples, so those events are marked demo). The app drops old favourites, tickets and
reviews for ids 1 and 2 (`GONE_CLUBS` in index.html).

## Safety, 18+ and terms (`20261214013351_safety_reports_blocks_age.sql`)

- `user_blocks` + `block_user` / `unblock_user` / `my_blocks`: a block ends the friendship, stops direct
  messages and friend requests both ways (`are_friends` is false while a block exists), and looks like an
  unknown username to the blocked person.
- `reports` + `report_user`: people can report anyone they share a chat, friendship or request with. The
  report copies the reported person's last 20 messages in that chat as evidence. Only app admins
  (`app_admins`) can read and handle reports (`status`: open, action_taken, no_action). Admins work through them
  in the app (Profile > Club tools > Reports).
- `profiles.adult_confirmed_at` / `terms_version`: set at sign-up from the sign-in form's 18+ checkbox
  (`adult`/`terms` in the user metadata) or later with `accept_terms`. When `TERMS_VERSION` in
  index.html changes, signed-in people are asked to accept again.

## Data minimisation (`20261214035642_profile_name_minimal.sql`)

New profiles start with the display name "Night owl" instead of the part of the email address before the @,
so friends never see any part of someone's email.

## Osnabrück only (`20261214040216_osnabrueck_only.sql`)

Ritter Butzke (Berlin, id 3) and Kowalski (Stuttgart, id 4) were removed; the app now covers Osnabrück only
(Brücks, Alando Palais, Kleine Freiheit). The street map of Osnabrück is self-hosted under `map/`.

## Honest data and rights (`20261222034212_honest_data_and_rights.sql`, `20261222035443_real_programme.sql`)

- `club_review_stats()` and `club_insights()` only count ratings with `verified_at`, i.e. with a location check at the
  club. Six early test entries for Brücks have none: they stay in the table but are shown nowhere.
- `events.source`: `club` (entered by the team), `website` (from the club's public calendar, with `url` and
  `checked_on`) or `example` (old sample rows, never sent to guests). `price_cents` is null when the club names no
  price, `time_known` is false when it names no start time.
- To refresh the programme: read the three club calendars again, delete the `website` rows and insert the new ones.
  Leave out events for under-18s.
- `open_reports()` / `handle_report()`: the admin's report list in the app.
- A daily job (`cron.job` purge-closed-reports) deletes reports 12 months after they were closed.

## Live mood and reward switch (`20261222044804_live_mood_and_reward_switch.sql`)

- `report_mood(club, level, mood, lat, lng, accuracy)`: level 1 quiet to 4 packed, mood 1 calm to 3 energetic. One
  report per person, club and hour; the position is checked with `at_club()` (the same rule as for ratings) and not stored.
- `club_moods()`: for each club the average of the last 90 minutes (latest report per person, with the number of
  reports and how often each answer was given, `20261222052422_mood_answer_counts.sql`) and the averages per hour
  of this night. Everyone may call it.
- A daily job (`purge-mood-reports`) deletes reports after 7 days.
- `clubs.takes_rewards`: the club agreed to give the perks. Only the club's owner or an admin can change it, with
  `set_club_rewards(club, on)`; in the app under Club tools > Door.

## Before launch

- Fill in `LEGAL` (name, address, email) in index.html: Impressum, Datenschutz and Nutzungsbedingungen show them.
- Have the legal texts checked by a lawyer.

- Authentication → Emails → Magic Link template must contain `{{ .Token }}` (the app signs in with the numeric code; 6–10 digits are accepted).
- Authentication → URL Configuration: Site URL `https://zanderlexus.github.io/C-Insight/`.
- Set up custom SMTP (for example Resend). Without it Supabase only emails team members.

## Test accounts

Two test accounts sign in with a password (open the app with `?test` at the end of the address, then Sign in):
`gast@c-insight.test` (guest) and `club@c-insight.test` (team of club 0, Brücks). The passwords
are not stored in the repository. Delete both before launch.
