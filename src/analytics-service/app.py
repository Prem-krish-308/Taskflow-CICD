import os
import requests
from flask import Flask, jsonify

app = Flask(__name__)
TASK_SERVICE_URL = os.getenv('TASK_SERVICE_URL', 'http://localhost:5001').rstrip('/')

@app.get('/health')
def health():
    return jsonify(status='ok', service='analytics-service')

@app.get('/api/stats')
def stats():
    try:
        response = requests.get(f'{TASK_SERVICE_URL}/api/tasks', timeout=3)
        response.raise_for_status()
        tasks = response.json()
    except (requests.RequestException, ValueError):
        return jsonify(error='Task service unavailable'), 503
    total = len(tasks)
    done = sum(task['status'] == 'done' for task in tasks)
    priority = {p: sum(t.get("priority", "medium") == p for t in tasks) for p in ("low", "medium", "high")}
    return jsonify(priority=priority, total=total, done=done, open=total-done,
                   completion_rate=round(done / total * 100, 1) if total else 0)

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
    app.run(host='0.0.0.0', port=int(os.getenv('PORT', '5002')))
