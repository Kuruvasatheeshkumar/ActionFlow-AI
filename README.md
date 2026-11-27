# ActionFlow AI
An AI-powered goal planner and adaptive task tracker for the FLARE Open Innovation Hackathon.


## Features
- Create plans from goals, deadlines, and daily availability
- AI-powered planning using Groq (optional; works without key with fallback planner)
- Task checklist and progress tracking
- Replan remaining tasks after missed work
- AI task-coach chat
- SQLite persistence


## Run locally
1. Python 3.10+
2. `python -m venv venv`
3. Activate the environment
4. `pip install -r requirements.txt`
5. Copy `.env.example` to `.env`, then set `GROQ_API_KEY` (optional)
6. Load environment variables. For Windows PowerShell, use `$env:GROQ_API_KEY="your_key"`. For Linux/macOS, use `export GROQ_API_KEY="your_key"`.
7. `python app.py`
8. Open http://127.0.0.1:5000


## Deploy on Render
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Add environment variable `GROQ_API_KEY` (optional)
- Add persistent disk if you want SQLite data to persist between deploys; set `DATABASE_PATH` to its mount path.


## API
- `POST /api/plans` create a plan
- `GET /api/plans/<id>` fetch plan
- `PATCH /api/tasks/<task_id>` mark task complete/incomplete
- `POST /api/plans/<id>/replan` replan unfinished tasks
- `POST /api/assistant` AI task coach
- `GET /health` health check
