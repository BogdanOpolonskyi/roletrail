# PM Job Hunt (demo)

A local job-search tracker for product managers. It keeps your applications in one pipeline, scans public job boards for new roles, stores research notes for each role, and shows where your applications end up.

This demo contains fictional data only: invented companies, people and links.

## What it does

- **My Applications:** every role you applied to, with stage, contacts, next steps and an activity log.
- **Market:** scans employer job boards (Ashby, Greenhouse, Lever) and public search pages, removes duplicates and flags roles that fit your profile.
- **Research notes:** role mandate, requirements, company context and fit for each position, with a priority score.
- **To Verify, Unsuitable, Archive:** roles that need a question answered, don't fit your location or profile, or are closed.
- **Insights:** a flow chart of your applications from applied to recruiter, interview and offer, and how each one ended.

## Run it

You need Python 3. Nothing else to install.

```bash
python3 seed_demo.py   # creates the fictional sample data
python3 server.py      # then open http://127.0.0.1:8788
```

Running `seed_demo.py` again resets the sample data. It refuses to run unless the folder name contains "demo".

The demo is offline by design: outbound network is blocked. "Fetch all" reads built-in sample jobs, and a few extra postings appear on the next scan.

## Tests

```bash
python3 -m unittest discover -s tests
```

## Stack

Standard-library Python, SQLite and vanilla JavaScript. No dependencies.
