# Agents, Hermes and WhatsApp

## Orchestration

```mermaid
flowchart TB
  O[Owner] --> C[Orchestrator: main Claude session]
  C --> R[product-research]
  C --> K[padel-knowledge]
  C --> V[computer-vision]
  C --> A[ai-ml]
  C --> F[mobile-frontend]
  C --> B[backend]
  C --> M[video-animation]
  C --> Q[qa-evaluation]
  C --> N[finance-cost]
  C --> S[security-privacy]
  Q --> C
  S --> C
  C --> G[GitHub branch] -.-> O
```

| | |
|---|---|
| Now | Role files in `.claude/agents/`. The main session does most work itself. |
| Target | The same, with quality and security used before each release. |
| Rule | Start an agent only for separate work. Each one costs tokens and starts without context. |
| Permissions | Read-only for research, finance, quality and security. No agent may spend, publish, merge or delete data. |
| Data and storage | Results come back as text or a commit on the working branch. |
| Dependencies | Claude Code. Cost comes from the owner's plan. |
| Missing | Automatic tests on every push. |
| Priority and tests | P1. Each file loads in Claude Code; the full suite passes before any merge. |

## WhatsApp

Nothing here is built or connected. No message can be sent.

```mermaid
flowchart LR
  subgraph Founder channel
    F[Owner's WhatsApp] -.-> WH1[Webhook 1] -.-> V1[Verify signature, drop repeats] -.-> ID[Is it the owner's number?]
    ID -.-> CMD[Fixed command list] -.-> AD[Adapter]
    AD -.-> CC[Claude Code] -.-> GH[GitHub] -.-> ST[Staging]
    ST -.-> AP{Owner approves on a signed-in page} -.-> PR[Production]
  end
  subgraph Customer channel
    P[Player's WhatsApp] -.-> WH2[Webhook 2, other number] -.-> V2[Verify, opt-in, linked account] -.-> CO[Padel coach]
  end
  CMD -.-> LOG[(Audit log)]
```

| | |
|---|---|
| Two channels | Different numbers, secrets and services. The customer side has no path to code or admin. |
| Data flow | Message in, signature check, repeat check, identity, command, audit, reply. |
| Storage | Message id, sender, command, time and result. No video. |
| Dependencies | Meta business account and number, hosting, legal view. |
| Cost | Replies inside the service window are reported as free; utility messages about USD 0.0107 and marketing about USD 0.0576 each in Saudi Arabia (third-party figures). |
| Missing | Everything above. |
| Priority | Founder P2, customer after MVP 2. |
| Tests before use | Wrong signature, repeated message, unknown number, unknown command, approval from the wrong place. |

**Policy risk.** From January 2026 Meta bars general AI assistants on its business platform, and keeps support bots allowed ([TechCrunch](https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform/)). A coach where AI is the product may be refused. Ask Meta before building the customer channel.

**Hermes.** The [Nous Research agent](https://github.com/NousResearch/hermes-agent) is reported as open source and to connect through a WhatsApp Web bridge, not the official platform. That risks a ban of the number. Not checked at the source. Recommendation: no Hermes now. The Claude app already gives the owner progress and approval from the phone.

### Commands

| Command | Does | Approval |
|---|---|---|
| /status /progress /mvp1 /mvp2 /mvp3 /backlog /bugs /cost | Reads PROGRESS, roadmap and usage | No |
| /test | Runs the fixed test suite | No |
| /demo /review | Sends a private link | No |
| /feedback text | Saves the text as a note. It is never run as a command | No |
| /pause /resume | Stops or starts queued work | Yes |

Anything else is refused. Text is never passed to a shell. Production, spending, destructive migrations, deleting data, buying infrastructure and publishing always need a signed-in approval, never a chat reply.

### Adapter

```python
class OwnerChannel(Protocol):
    def verify(self, headers: dict, body: bytes) -> bool: ...
    def read(self, body: bytes) -> tuple[str, str, str]: ...      # message id, sender, text
    def send(self, to: str, text: str) -> None: ...
```

Hermes, the official platform or Telegram can each fit behind it.
