# Exotel practice workspace

Prepared 9 November 2026. This workspace is for inspecting and testing the existing BadaBhai telephony integration. It is separate from any eventual MotaBhai event implementation. This separation records provenance; it does not establish event eligibility.

## Source obtained

The user identified GitHub as the latest source. Its post-deadline-improvements branch was cloned at fe86518f04bf45e4824288a372cc759387730f1e into the lab below. Local main uses that revision; the remote BadaBhai main and branch were not changed. Pushes are disabled in the clone. The older D:/Dev/BadaBhai checkout was not modified.

Current practice clone:

    D:/Dev/MotaBhai/practice/exotel-lab/

The clone retains its own local Git history for provenance, with remote pushes disabled and no upstream tracking branch. No production credentials, virtual environment, recordings or logs were copied. A separate Python environment and private .env.lab were created locally; outbound calling remains disabled. Configure the missing account and destination fields locally, never in chat.

The lab source directory is ignored by the parent workspace's .gitignore. This is not an instruction to erase or conceal prior work: retain a dated provenance record and disclose relevant predecessor work to organizers.

## Current status

- Latest GitHub source: cloned from post-deadline-improvements; live server revision not independently queried.
- Older local source: inspected read-only for preliminary planning; not copied or modified.
- Exotel settings: unchanged.
- Calls, SMS and live provider API tests: not performed by this preparation. Inherited local tests passed; see the code review and lab runbook for added test tooling.
- Standalone model-free transport code: implemented and tested locally. Google model integration, SMS and cloud deployment remain pending.

Follow ../docs/EXOTEL_PRACTICE_PLAN.md and exotel-lab/lab/README.md. Start only the separate lab service for validation; do not execute inherited startup/deployment scripts against BadaBhai's live host.
