# Feature gap analysis

Statuses: **WV** working and verified, **IU** implemented but unverified, **P** partial, **UI** interface only, **MOCK**, **BROKEN**, **M** missing.
"Verified" means by tests and synthetic clips. No row is verified on real padel video.
Readiness columns: yes, part, no, or – when it does not apply.

## MVP 1

| Feature | Now | Backend | AI | Data | Tests | Missing | Action | Priority | Depends on | Accepted when |
|---|---|---|---|---|---|---|---|---|---|---|
| 10.1 Upload | WV | yes | – | yes | yes | Trial on real iPhone and Android files | Try 5 phones | P0 | Phones | 5 of 5 formats upload and play |
| 10.2 Camera assistant | IU | yes | yes | yes | part | Limits are first guesses | Tune on real clips | P0 | Real clips | Coach and app agree on usable or not in 9 of 10 |
| 10.3 Technique analysis | IU | yes | part | yes | part | Real accuracy. Racket and ball not seen. Volley and bandeja have few measurable checks | Label 30 clips and measure | P0 | Real clips | See [AI_PIPELINE.md](AI_PIPELINE.md#evaluation) |
| 10.4 Root cause | IU | yes | part | yes | part | Live AI run | Run 10 clips with a key | P0 | API key | No made-up claim in 10 reports |
| 10.5 What If | P | yes | part | yes | yes | Drawn on a court diagram, not over the player's video | Overlay later | P1 | 10.4 | Shows real choice, options, trade-off |
| 10.6 Correction video | P | yes | – | yes | yes | Voice-over. Reference clip | Add voice, film references | P1 | Filming | Plays on iPhone, text readable, voice matches text |
| 10.7 Player DNA | WV | yes | – | yes | yes | Tactical tendencies from clips | Wait for more shots | P1 | 10.3 | Every line opens its proof |
| 10.8 Training plan | WV | yes | – | yes | yes | Demonstration video for drills | Film | P1 | Filming | Plan changes after a new clip and after the log |
| 10.9 AI coach | IU | yes | yes | yes | part | Live run in Arabic and English | 20 test questions | P0 | API key | 20 of 20 use only the player's data |
| 10.10 Progress loop | WV | yes | – | yes | yes | Real before and after | Pilot | P0 | Real clips | Refuses to compare different angles |
| Accounts | WV | yes | – | yes | yes | Password reset by email | Add with hosting | P0 | Email service | Reset works |
| English and Arabic | P | yes | yes | yes | yes | Full-match pages are Arabic only | Translate | P1 | – | No Arabic in English mode |
| Privacy controls | P | yes | – | part | yes | Automatic deletion, face blur, audit log | Build | P0 | – | See [PRIVACY.md](PRIVACY.md) |
| Hosting | M | no | – | – | no | Everything | Needs approval | P0 | Money | Outside user can sign up on HTTPS |
| Content admin | M | no | – | no | no | Everything | After first filmed clips | P2 | Filming | Upload, tag, approve |

## MVP 2

| Feature | Now | Backend | AI | Data | Tests | Missing | Action | Priority | Depends on | Accepted when |
|---|---|---|---|---|---|---|---|---|---|---|
| 11.1 Deep analysis, 3 to 15 min | P | yes | part | yes | part | A path for this length; the match pipeline expects a full match | Reuse it | P2 | MVP 1 pilot | Repeated patterns over several rallies |
| 11.2 Partner chemistry | P | part | part | yes | part | Shared weaknesses, transition timing | Extend metrics | P2 | Court lines | Both players get advice |
| 11.3 Level up engine | M | no | no | part | no | Peer data | Collect with consent | P3 | Pilot data | Goals tied to observed gaps, no level estimate |
| 11.4 Voice coach | P | yes | yes | yes | yes | English, history-wide voice | Extend | P2 | 10.9 | Natural in both languages |
| 11.5 Highlights | P | yes | part | yes | yes | Social format, cards | Extend clips | P2 | – | Share needs consent |
| 11.6 Human coach review | M | no | – | no | no | Roles | Not planned; owner declined on 2026-12-29 | – | Owner | – |
| 11.7 Subscriptions | M | no | – | no | no | Payments, plan limits | After pricing test | P2 | Pilot | Test payment and refund |

## MVP 3

| Feature | Now | Backend | AI | Data | Tests | Missing | Action | Priority | Depends on | Accepted when |
|---|---|---|---|---|---|---|---|---|---|---|
| 12.1 Full match | IU | yes | part | yes | yes | Ball tracking, real match accuracy | Label one match | P2 | Real match | Targets in accuracy.md |
| 12.2 Opponents | M | no | no | no | no | Permission model | Legal view first | P3 | Legal | Consent for each opponent |
| 12.3 3D What If | M | no | no | no | no | Valid motion | Later | P3 | Motion data | Plausible to experts |
| 12.4 Clubs | M | no | – | no | no | Partner. A Playtomic club plan can also give official levels | One club talk | P3 | Pilot result | One signed trial |
| 12.5 Coaches and academies | M | no | – | no | no | Roles, dashboards | Later | P3 | 12.4 | – |
