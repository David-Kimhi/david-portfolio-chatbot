# Portfolio chatbot — notes for Claude Code

- Read `README.md`; **Production deployment** (under Docker Compose) explains how the live site runs.
- The server checkout in `/srv/portfoliochat` stays on `main`. Do feature work on a branch, open a pull request, and after the merge pull `main` there and delete the branch.
- The bot's facts come from David's private Resumes repo, not from this repo. To change what the bot knows or how it talks, edit that repo (`.github/skills/resume-work-history`), not code here.
- `.env` and `docker-compose.override.yml` exist only on the server and hold secrets: never commit or print them.
