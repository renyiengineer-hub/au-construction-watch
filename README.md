# AU Construction Watch

**Version 2.0.0** · A standalone regulatory intelligence skill for Australian construction teams. It monitors legislation, codes of practice and technical standards, downloads eligible documents and keeps a local revision history for compliance reviews and scope development.

Start with 34 public source links, including work health and safety or occupational health and safety legislation for every Australian state and territory, Commonwealth sources, model codes and selected environmental and infrastructure references.

## Run locally

Use Python 3.11 or later. No third-party packages or API keys are required. Run from this folder. Replace `python` with `py -3` on Windows if needed.

```sh
python scripts/watch.py --list
python scripts/watch.py --area NSW --area National --area "National model"
python scripts/watch.py
python -m unittest discover -s scripts
```

The third command checks all listed pages. Run only where the publisher and your organisation permit automated access. The program checks robots rules and uses HTTPS. It skips redirects and fails closed on unreadable pages. Some publishers require manual access. A first run can take several minutes.

## Review

Open `~/.au-construction-watch/report.csv` for the last result by source and `review.csv` for unresolved events. Close spreadsheets before running again. SQLite retains timestamps, source links, checksums and review notes locally. Use a separate private `--data` directory for each team or environment. Keep it outside this repository.

- BASELINE records the first successful check. Verify the edition.
- CHANGED indicates a difference in extracted page text or selected links. Compare official versions, dates and applicability.
- FAILED means source status is unknown. Open the official register manually. Exit code 2 indicates at least one failed retrieval.
- UNCHANGED means the checked fingerprint matched. It does not guarantee unchanged legislation or linked documents.

After a human review, substitute the actual event number and decision below.

```sh
python scripts/watch.py --ack 12 --note "Reviewed by administrator. Awaiting applicability decision."
```

## Optional weekly schedule

On Windows, from PowerShell run `./scripts/Schedule.ps1` to register a Sunday 10 pm local task for the signed-in user. It uses the Python launcher and system task scheduler. Keep the folder in place. Run `./scripts/Schedule.ps1 -Remove` to unregister it. Follow local IT policy. No schedule is activated by downloading this project. Other systems can run the same Python command through their scheduler.

## Limits

This starter register is selective. It does not cover all building, planning, environmental or other construction laws. Some URLs point to particular editions. Check the publisher's current-version and amendment history. Dynamic content, navigation changes, PDFs or replaced attachments may cause false alerts or missed changes. No legal advice, automatic contract changes, email alerts or endorsement is provided. Verify source permissions before saving or reproducing content. Never commit project documents, captured content, credentials or review records.

The agent instructions are in SKILL.md. Source selection is in references/sources.json. Treat edits as code changes and review destinations before running.

## Downloads and revision history

On Windows, run Download.cmd for the five eligible national model-code pages, or use the following command on any platform.

```sh
python scripts/watch.py --area "National model" --download
```

The collector looks for a single clearly labelled Safe Work Australia PDF and DOCX per configured page. It checks each file independently on every run, even if the page is unchanged. It skips redirects, blocked requests and ambiguous links. The initial list covers construction, excavation, demolition, plant and safe design. Verify publisher terms for each revision. Preserve original notices and attribution. Never redistribute the archive with this project.

For authorised text retention of specific pages add --archive-pages with --source or --area. The result is a text snapshot of visible page data and selected links, not a certified legislative consolidation. For an original obtained independently, use for example:

```sh
python scripts/watch.py --source AU01 --import-file "construction.pdf"
```

Each distinct file is saved under the private data folder by area, publisher, category, source ID and SHA-256. archive.csv maps retrieval times to files and previous checksums. Files have a 20 MB limit. Basic file checks do not replace malware scanning. Review untrusted documents before use. Failed requests remain visible in report.csv and review.csv. Back up the whole private folder. No automatic deletion occurs.

For weekly Windows downloads, use ./scripts/Schedule.ps1 -Download instead of the default metadata-only registration. Remove any older scheduled task first. Keep reports closed during updates. No cloud service runs by default.
