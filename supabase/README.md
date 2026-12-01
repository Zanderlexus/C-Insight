# C-Insight database (Supabase)

Project: `smtihdcdpuwvbaqrrzhk`, region eu-west-1 (Ireland). The migrations in
`migrations/` are applied to that project; this folder keeps them in the repository
so the schema is reviewable and reproducible.

| Table | Who can read | Who can write |
|---|---|---|
| `clubs`, `events` | everyone | nobody through the API yet (club login comes in step 2) |
| `profiles` | the owner | the owner (name, username) |
| `reviews` | the owner; everyone else only sees totals via `club_review_stats()` | the owner |
| `user_state` | the owner | the owner (synced app state) |

`delete_my_account()` lets a signed-in user delete their account and everything linked to it.

The seed migration `20261201201100_seed_clubs_and_events` (5 clubs and 16 weeks of demo
events) is stored in the project and is not repeated here.

## Before launch

- Authentication → Emails → Magic Link template must contain `{{ .Token }}` (the app signs in with the numeric code; 6–10 digits are accepted).
- Authentication → URL Configuration: Site URL `https://zanderlexus.github.io/C-Insight/`.
- Set up custom SMTP (for example Resend). Without it Supabase only emails team members.
