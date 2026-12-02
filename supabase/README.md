# C-Insight database (Supabase)

Project: `smtihdcdpuwvbaqrrzhk`, region eu-west-1 (Ireland). The migrations in
`migrations/` are applied to that project; this folder keeps them in the repository
so the schema is reviewable and reproducible.

| Table | Who can read | Who can write |
|---|---|---|
| `clubs`, `events` | everyone | the club's team (events, details) and admins |
| `profiles` | the owner | the owner (name, username) |
| `reviews` | the owner; everyone else only sees totals via `club_review_stats()` | the owner |
| `user_state` | the owner | the owner (synced app state) |
| `drinks` | everyone (active drinks); the club team also sees hidden ones | the club team |
| `club_staff` | each person sees their own memberships | admins, via `grant_club_access` / `revoke_club_access` |
| `app_admins` | each admin sees their own row | only directly in the database |

Club teams edit their own club's events, drinks and details (`genre`, `entry_age`, `info`);
name and location stay with admins. `club_insights(club)` gives a club team its ratings
and anonymous review texts. Admins also have `list_club_staff` and `create_club`.

`delete_my_account()` lets a signed-in user delete their account and everything linked to it.

The seed migration `20261201201100_seed_clubs_and_events` (5 clubs and 16 weeks of demo
events) is stored in the project and is not repeated here.

## Before launch

- Authentication → Emails → Magic Link template must contain `{{ .Token }}` (the app signs in with the numeric code; 6–10 digits are accepted).
- Authentication → URL Configuration: Site URL `https://zanderlexus.github.io/C-Insight/`.
- Set up custom SMTP (for example Resend). Without it Supabase only emails team members.

## Test accounts

Two test accounts sign in with a password (link "Have a test account?" in the sign-in dialog):
`gast@c-insight.test` (guest) and `club@c-insight.test` (team of club 0, Brücks). The passwords
are not stored in the repository. Delete both before launch.
