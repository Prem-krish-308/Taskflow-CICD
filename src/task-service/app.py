import os
import threading
from uuid import uuid4
from flask import Flask, jsonify, request

app = Flask(__name__)
tasks = {}
lock = threading.Lock()
VALID_PRIORITIES = {'low', 'medium', 'high'}
VALID_STATUSES = {'todo', 'in_progress', 'done'}

@app.get('/health')
def health():
    return jsonify(status='ok', service='task-service')

@app.get('/api/tasks')
def list_tasks():
    with lock:
        return jsonify(list(tasks.values()))

@app.post('/api/tasks')
def create_task():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Invalid JSON object"), 400
    title = data.get('title')
    if not isinstance(title, str) or not title.strip() or len(title) > 120:
        return jsonify(error='Title must contain 1-120 characters'), 400
    priority = data.get('priority', 'medium')
    if not isinstance(priority, str) or priority not in VALID_PRIORITIES:
        return jsonify(error='Invalid priority'), 400
    task = {'priority': priority, 'id': str(uuid4()), 'title': title.strip(), 'status': 'todo'}
    with lock:
        tasks[task['id']] = task
    return jsonify(task), 201

@app.patch('/api/tasks/<task_id>')
def update_task(task_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Invalid JSON object"), 400
    status = data.get('status')
    priority = data.get('priority')
    if ('status' in data and (not isinstance(status, str) or status not in VALID_STATUSES)) or ('priority' in data and (not isinstance(priority, str) or priority not in VALID_PRIORITIES)) or not ({'status', 'priority'} & data.keys()):
        return jsonify(error='Invalid status'), 400
    with lock:
        if task_id not in tasks:
            return jsonify(error='Task not found'), 404
        if 'status' in data:
            tasks[task_id]['status'] = status
        if 'priority' in data:
            tasks[task_id]['priority'] = priority
        return jsonify(tasks[task_id])

@app.delete('/api/tasks/<task_id>')
def delete_task(task_id):
    with lock:
        if task_id not in tasks:
            return jsonify(error='Task not found'), 404
        del tasks[task_id]
    return jsonify(deleted=True)

from flask import request as metric_request, g, Response
from collections import defaultdict
from threading import Lock
from time import monotonic
metric_lock = Lock()
counts = defaultdict(int)
durations = defaultdict(float)
@app.before_request
def metric_start():
    g.started = monotonic()
@app.after_request
def metric_finish(response):
    if metric_request.path != '/metrics':
        key = (metric_request.url_rule.rule if metric_request.url_rule else 'unknown', str(response.status_code))
        with metric_lock:
            counts[key] += 1
            durations[key] += monotonic() - g.started
    return response
@app.get('/metrics')
def metrics():
    with metric_lock:
        lines = ['# TYPE taskflow_http_requests_total counter', '# TYPE taskflow_http_request_duration_seconds_sum counter']
        for (route, status), count in counts.items():
            labels = f'route="{route}",status="{status}"'
            lines.extend([f'taskflow_http_requests_total{{{labels}}} {count}', f'taskflow_http_request_duration_seconds_sum{{{labels}}} {durations[(route,status)]}'])
    return Response('\n'.join(lines)+'\n', mimetype='text/plain')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('PORT', '5001')))
