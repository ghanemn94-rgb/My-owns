# Privacy and security

Not legal advice. From secondary sources read on 2026-12-29; the official SDAIA text could not be opened from here and must be read before launch.

## What we hold

| Data | Where | Leaves the server? |
|---|---|---|
| Video and film | Private folder | No |
| Joints of the chosen player | Private folder | No |
| Up to 3 strips of stills per clip, measurements | – | To Claude, only when a key is set |
| Profile, injuries | Database | Injuries go to the coach only when the player asks a question |
| Email, password hash | Database | Email goes to the mail service, only when a reset is asked for and one is set |

## Controls

| Control | State |
|---|---|
| Owner check on every page and file | Done, tested |
| Consent before upload; separate, optional consent for training models | Done. Training consent is off by default |
| Guardian agreement under 13 | Done; stored with date and wording version |
| Agreements (terms, training, guardian) | Logged with date and version, included in the export |
| Automatic deletion of old videos | Done, tested on synthetic data. The person chooses the period; off by default |
| Backups | Done. Video is left out unless asked. Deleted data can stay in old copies until they rotate out (14 by default) |
| Password reset by email | Built; single use, 30 minutes. Off until a mail service is set |
| Export and delete | Done, tested |
| Upload limits, login slow-down, spending limits | Done |
| Signed links | Not needed while files are served through the owner check |
| Face blur, audit log, encryption at rest | **Missing** |
| Row security in the database | Not available in SQLite; comes with Postgres |

## Saudi law (PDPL), as reported

- In force, with enforcement since 14 September 2024. Regulator: SDAIA ([Usercentrics](https://usercentrics.com/knowledge-hub/saudi-arabia-personal-data-protection-law-pdpl)).
- Health and biometric data are sensitive and need explicit consent. Legitimate interest cannot be used for them ([Latham & Watkins](https://www.lw.com/en/insights/2023/12/Saudi-Arabias-data-protection-law-enters-into-force)).
- Transfers abroad have their own rules, including standard clauses and a risk assessment in some cases ([Securiti](https://securiti.ai/regulation-on-personal-data-transfer-outside-the-kingdom), [Chambers 2026](https://practiceguides.chambers.com/practice-guides/data-protection-privacy-2026/saudi-arabia)).
- One guide puts the child age at under 13 with a guardian's consent. We follow it until a lawyer confirms.

## AI provider

Zero retention at Anthropic is by request and approval, not the default ([help page](https://privacy.claude.com/en/articles/8956058-i-have-a-zero-data-retention-agreement-with-anthropic-what-products-does-it-apply-to)). The normal period, reported as 30 days, and the no-training term were not confirmed at the source. Read the commercial terms before inviting anyone.

## Questions for a lawyer

1. Are body joints from video biometric data?
2. Are injury answers health data here, and is our consent wording enough?
3. May stills go to a US provider, and what paperwork is needed?
4. Must the server be in Saudi Arabia?
5. What do we owe other people visible in a clip?
6. What age needs a guardian, and how should it be proven?
7. How long may we keep video?
8. Do we need to register with SDAIA or name a data officer?
9. Can the app be sold with figures derived from PadelTracker100 and with these model weights?
10. What wording avoids medical claims?
