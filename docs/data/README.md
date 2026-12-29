# Padel library

Start with [CONTENT_COVERAGE.md](CONTENT_COVERAGE.md) for counts and [MISSING_DATA.md](MISSING_DATA.md) for gaps.

- Content to edit: `padel/library/content/`, or `/admin/kb` in the app.
- After editing the files: `python tools/library_export.py && python tools/library_docs.py`
- The four registers in CSV are built by the same export command. They are not kept in git, because the repository blocks every `.csv` to protect player data.
- Admin page: open to the owner without accounts. With accounts, set `PADEL_ADMIN` to the owner's email. Otherwise it does not exist for anyone.
- Rights: text is ours. Serve totals come from Zenodo 14035408 (CC BY-SA 4.0). Everything else is a link.
