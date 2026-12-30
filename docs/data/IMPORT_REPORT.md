# Import report

Built by `tools/library_docs.py` from the content files. Do not edit by hand.

| Run | Added | Updated | Unchanged | Kept (edited by the admin) |
|---|---|---|---|---|
| First run on an empty database | 1382 | 0 | 0 | 0 |
| Forced second run | 0 | 0 | 1382 | 0 |

- The app imports when it starts, only if the content changed.
- An item edited in the admin page is locked. A later import never overwrites it.
- A file loaded in the admin page adds new items as unreviewed. If an item exists and differs, it is reported and not changed.
- An old database upgrades itself and keeps its rows. A test covers it.
- Every import is recorded in `kb_import`, and every edit in `kb_revision`.

## Datasets

| Dataset | Licence | Class | Downloaded | Use |
|---|---|---|---|---|
| [PadelTracker100 v2, labels only](https://zenodo.org/records/17020011) | CC BY 4.0 | E | yes | Reference figures already in the app before this work. No new use. The labels are CC BY, but they were made from match video the authors do not own. Needs a legal view before the app is sold. |
| [Serve tactics in professional men's padel](https://zenodo.org/records/14035408) | CC BY-SA 4.0 | B | yes | Totals only, with credit and the same licence. No player codes are kept. The licence allows it with credit and share-alike. Professional men only, so it never grades an amateur. |
| [Top 50 WPT players](https://zenodo.org/records/4263268) | CC BY 4.0 | E | no | Not used. Personal data of players and no coaching value. |
| [WPT historical matches](https://zenodo.org/records/7860242) | CC BY 4.0 stated by the uploader | E | no | Not used. Collected from a website, so the uploader's right to license it is unclear. |
| [Termcat padel terms](https://huggingface.co/datasets/FrancophonIA/Termcat_Padel) | CC BY-ND | D | no | Not used. The licence does not allow changed versions. |
| [padel-rules-sft](https://huggingface.co/datasets/vevag/padel-rules-sft) | MIT as stated | E | no | Not used. The source of the text is not stated, so facts would need checking against the official rules. |
