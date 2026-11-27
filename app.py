import os, json, sqlite3, uuid
import os, json, sqlite3, uuid
from datetime import datetime
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)
DB_PATH = os.environ.get('DATABASE_PATH', 'actionflow.db')
GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')
GROQ_MODEL = os.environ.get('GROQ_MODEL', 'llama-3.3-70b-versatile')


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS plans (
            id TEXT PRIMARY PRIMARY KEY, goal TEXT NOT NULL, deadline TEXT, hours_per_day REAL,
            created_at TEXT NOT NULL, plan_json TEXT NOT NULL)'''.replace('PRIMARY PRIMARY', 'PRIMARY'))
        conn.execute('''CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, title TEXT NOT NULL, description TEXT,
            day INTEGER, priority TEXT, completed INTEGER DEFAULT 0,
            FOREIGN KEY(plan_id) REFERENCES plans(id))''')


init_db()

def ask_groq(prompt, system="You are ActionFlow AI, a practical goal-planning assistant."):
    if not GROQ_API_KEY:
        return None
    try:
        import requests
        response = requests.post(
            'https://api.groq.com/openai/v1/chat/completions',
            headers={'Authorization': f'Bearer {GROQ_API_KEY}', 'Content-Type': 'application/json'},
            json={'model': GROQ_MODEL, 'temperature': 0.4,
                  'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}]},
            timeout=45)
        response.raise_for_status()
        return response.json()['choices'][0]['message']['content']
    except Exception as exc:
        print('Groq request failed:', exc)
        return None


def fallback_plan(goal, deadline, hours):
    days = 7
    if deadline:
        try:
            days = max(1, min(30, (datetime.strptime(deadline, '%Y-%m-%d').date() - datetime.today().date()).days + 1))
        except Exception:
            pass
    phases = ["Understand the goal and gather resources", "Break the goal into key milestones", "Work on the highest-priority milestone", "Continue focused progress and practice", "Review progress and fix gaps", "Complete remaining tasks", "Review results and prepare final outcome"]
    tasks = []
    for day in range(1, days + 1):
        title = phases[(day - 1) % len(phases)] if days > 1 else "Create a focused action plan and complete the first key task"
        if days <= 7:
            title = phases[day - 1]
        else:
            title = f"{phases[(day - 1) % len(phases)]} — {goal[:55]}"
        tasks.append({'title': title, 'description': f"Spend about {hours} hour(s) focused on: {goal}. Review what you accomplished before finishing.", 'day': day, 'priority': 'High' if day <= 2 else 'Medium'})
    return {'summary': f"A practical {days}-day roadmap to make steady progress toward: {goal}", 'tasks': tasks}



def generate_plan(goal, deadline, hours):
    prompt = f"Create a realistic action plan for this user goal. Deadline: {deadline or 'not specified'}. Available hours/day: {hours}. Goal: {goal}. Return ONLY valid JSON with keys summary and tasks. tasks must be an array of objects with title, description, day (integer starting at 1), and priority (High/Medium/Low). Keep tasks specific, actionable, and schedule a sensible number of tasks per day."
    raw = ask_groq(prompt, "You are an expert planning agent. Return only valid JSON, no markdown.")
    if raw:
        try:
            raw = raw.strip().removeprefix('```json').removesuffix('```').strip()
            parsed = json.loads(raw)
            if parsed.get('tasks'):
                return parsed
        except Exception:
            pass
    return fallback_plan(goal, deadline, hours)



@app.route('/')
def home():
    return render_template('index.html')



@app.post('/api/plans')
def create_plan():
    data = request.get_json(force=True)
    goal = (data.get('goal') or '').strip()
    deadline = data.get('deadline') or None
    hours = float(data.get('hours') or 2)
    if not goal:
        return jsonify({'error': 'Please enter your goal.'}), 400
    plan = generate_plan(goal, deadline, hours)
    plan_id = str(uuid.uuid4())
    with db() as conn:
        conn.execute('INSERT INTO plans VALUES (?, ?, ?, ?, ?, ?)', (plan_id, goal, deadline, hours, datetime.now().isoformat(), json.dumps(plan)))
        for task in plan.get('tasks', []):
            conn.execute('INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, 0)', (str(uuid.uuid4()), plan_id, task.get('title', 'Task'), task.get('description', ''), int(task.get('day', 1)), task.get('priority', 'Medium')))
    return jsonify({'id': plan_id, 'goal': goal, 'deadline': deadline, 'hours': hours, 'summary': plan.get('summary', ''), 'tasks': get_tasks(plan_id)})


def get_tasks(plan_id):
    with db() as conn:
        rows = conn.execute('SELECT * FROM tasks WHERE plan_id=? ORDER BY day, priority', (plan_id,)).fetchall()
    return [dict(row) for row in rows]



@app.get('/api/plans/<plan_id>')
def get_plan(plan_id):
    with db() as conn:
        plan = conn.execute('SELECT * FROM plans WHERE id=?', (plan_id,)).fetchone()
    if not plan:
        return jsonify({'error': 'Plan not found'}), 404
    data = dict(plan)
    data['plan'] = json.loads(data.pop('plan_json'))
    data['tasks'] = get_tasks(plan_id)
    return jsonify(data)



@app.patch('/api/tasks/<task_id>')
def update_task(task_id):
    data = request.get_json(force=True)
    completed = 1 if data.get('completed') else 0
    with db() as conn:
        result = conn.execute('UPDATE tasks SET completed=? WHERE id=?', (completed, task_id))
    if result.rowcount == 0:
        return jsonify({'error': 'Task not found'}), 404
    return jsonify({'success': True})



@app.post('/api/plans/<plan_id>/replan')
def replan(plan_id):
    with db() as conn:
        plan = conn.execute('SELECT * FROM plans WHERE id=?', (plan_id,)).fetchone()
        tasks = conn.execute('SELECT * FROM tasks WHERE plan_id=? AND completed=0 ORDER BY day', (plan_id,)).fetchall()
    if not plan:
        return jsonify({'error': 'Plan not found'}), 404
    remaining = [dict(t) for t in tasks]
    prompt = f"The user has a goal: {plan['goal']}. Here are remaining incomplete tasks: {json.dumps(remaining)}. Reorganize them into a practical revised schedule starting from day 1. Return ONLY JSON with summary and tasks array containing title, description, day, priority."
    raw = ask_groq(prompt, "You are a planning agent that adapts schedules after delays. Return only valid JSON.")
    try:
        revised = json.loads(raw.strip().removeprefix('```json').removesuffix('```').strip()) if raw else None
    except Exception:
        revised = None
    if not revised or not revised.get('tasks'):
        revised = {'summary': 'Remaining tasks have been reorganized into a fresh schedule.', 'tasks': [{**t, 'day': i+1} for i, t in enumerate(remaining)]}
    with db() as conn:
        conn.execute('DELETE FROM tasks WHERE plan_id=? AND completed=0', (plan_id,))
        for task in revised['tasks']:
            conn.execute('INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, 0)', (str(uuid.uuid4()), plan_id, task.get('title','Task'), task.get('description',''), int(task.get('day',1)), task.get('priority','Medium')))
    return jsonify({'summary': revised.get('summary', 'Plan updated.'), 'tasks': get_tasks(plan_id)})



@app.post('/api/assistant')
def assistant():
    data = request.get_json(force=True)
    message = (data.get('message') or '').strip()
    context = data.get('goal') or 'No current goal provided'
    if not message:
        return jsonify({'error': 'Enter a question.'}), 400
    reply = ask_groq(f"Current user goal: {context}\nUser asks: {message}", "You are ActionFlow AI's helpful task coach. Give practical, concise advice and actionable next steps.")
    if not reply:
        reply = "I can help you break this down. Start by identifying the next smallest action you can complete in 15–30 minutes, then do it before planning further. Add your GROQ_API_KEY to enable personalized AI responses."
    return jsonify({'reply': reply})



@app.get('/health')
def health():
    return jsonify({'status': 'healthy', 'ai_enabled': bool(GROQ_API_KEY)})



if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
