# Library diagram

```mermaid
erDiagram
  KB_KIND ||--o{ KB_ITEM : "allowed kind"
  KB_KIND ||--o{ KB_REL : "allowed ends"
  KB_REL ||--o{ KB_LINK : "allowed relation"
  KB_ITEM ||--o{ KB_ITEM_SOURCE : "supported by"
  KB_SOURCE ||--o{ KB_ITEM_SOURCE : supports
  KB_ITEM ||--o{ KB_LINK : from
  KB_ITEM ||--o{ KB_LINK : to
  KB_ITEM ||--o{ KB_REVISION : history
  KB_ITEM { text id PK
    text kind
    text category
    text level
    text name_ar
    text name_en
    json body
    text evidence
    text status
    text reviewer
    int locked
    int version }
  KB_SOURCE { text id PK
    text publisher
    text url
    text licence
    text class
    int http }
  KB_LINK { text src FK
    text rel
    text dst FK }
  KB_REVISION { text item_id FK
    text action
    text actor }
  KB_IMPORT { int id PK
    json counts }
```

## How the kinds connect

```mermaid
flowchart LR
  mistake -->|affects| technique
  mistake -->|caused_by| cause
  mistake -->|fixed_by| correction
  correction -->|practised_by| drill
  drill -->|trains| technique
  scenario -->|involves| technique
  scenario -->|exposes| mistake
  study -->|informs| technique
  movement -->|supports| technique
  movement -->|spoiled_by| mistake
  indicator -->|shows| technique
  phase -->|covered_by| movement
  term -->|means| technique
  term -->|part_of| term
  action -->|uses| technique
  action -->|needs| movement
  rule -->|forbids| action
  rule -->|exception_to| rule
  choice -->|prefers / avoids| action
  choice -->|based_on| scenario
  scenario -->|suggests| action
  technique -->|shown_in| video
```

Any rule, technique, mistake, correction, choice or scenario can also be marked `contradicts` another of its kind.

Player tables are in [../DATABASE_SCHEMA.md](../DATABASE_SCHEMA.md). The library holds no player data. A player's clip report names a mistake by its id, and that is the only bridge.
