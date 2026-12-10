# HANDOFF — EZ Man

Living status file. **Claude Code: update this at the end of every session.**

## Current status
- Phase: **0 complete**; Phase 1 next
- Last updated: 2026-12-10
- Working: uv project (Python 3.12) with deps; FastAPI skeleton with `GET /health` and Mangum handler;
  `app/config.py` (pydantic-settings); docker-compose Postgres 16 + pgvector (extension auto-created by
  `docker/initdb/`); ruff + mypy (strict) + pytest config; one passing test; CI workflow in `.github/workflows/ci.yml`.
- GitHub repo `ise6327/ez-man` (private) with CI green on first push.
- Dev container (`Dockerfile.dev`, compose service `app`, profile `tools`) for running Python tooling on Windows; see D006.
- Manuals in `data/manuals/` (local only): Mindray ePM monitor service manual (193 p), Masimo Rad-97 service manual (76 p), Atom V-2100G incubator service manual (58 p, scanned with OCR text layer). All parse with PyMuPDF in the dev container.
- Ingest note: take document names from file names, not PDF title metadata (the Mindray PDF's title says "BeneView T8").
- Project renamed from DocuMind to EZ Man (bucket names now `ez-man-docs-<env>`).

## Next step
Phase 1: `app/db/schema.sql` and `app/rag/ingest.py`.

## Before the first session (Ihsan does these by hand)
1. Install: Python 3.12, `uv`, Docker Desktop, Node 20+, Terraform, AWS CLI, Claude Code.
2. Get a Gemini API key (Google AI Studio). Put it in `.env` only, never in chat or commits.
3. Create a Neon (or Supabase) free Postgres project for later. Local dev uses Docker.
4. Download 3–5 public device manuals into `data/manuals/`.
5. `git init`, copy this starter kit in, first commit: `docs: project plan and context`.

## First prompt to paste into Claude Code
```
Read CLAUDE.md, docs/PLAN.md, docs/ARCHITECTURE.md and docs/HANDOFF.md.
Then do Phase 0 only. First show me your plan as a short checklist and wait for my OK.
After implementing, run lint and tests, update docs/HANDOFF.md, and suggest a commit message.
Explain any non-obvious choice in 2–3 lines. I'm learning as we go.
```

## Prompt for starting each later session
```
Read CLAUDE.md and docs/HANDOFF.md. Continue with the next unchecked item in docs/PLAN.md.
Plan first, wait for my OK, implement, test, update HANDOFF.md.
```

## Session log
| Date | Phase | What was done | Next |
|---|---|---|---|
| 2026-12-10 | 0 | Project docs created | Scaffold repo |
| 2026-12-10 | 0 | Scaffold, local DB, lint/type/test config, CI workflow; renamed to EZ Man | Repo, CI green, manuals |
| 2026-12-10 | 0 | Dev container for Windows (D006), 3 manuals added; Phase 0 done | Phase 1 schema + ingest |

## Open questions
- Final choice of manuals (aim for 3–5 different device types)
- Custom domain for the demo, or the CloudFront default domain? (Route 53 hosted zone costs ~US$0.50/mo)
