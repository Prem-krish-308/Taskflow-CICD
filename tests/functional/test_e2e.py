import os, uuid, requests
BASE=os.environ['TASKFLOW_URL'].rstrip('/')
def test_task_lifecycle():
    def call(method,path,**kwargs):
        r=requests.request(method,BASE+path,timeout=10,**kwargs); r.raise_for_status(); return r.json()
    assert call('GET','/health')['status']=='ok'
    task=call('POST','/api/tasks',json={'title':'smoke-'+str(uuid.uuid4()),'priority':'high'})
    try:
        assert task['priority']=='high'
        assert call('PATCH','/api/tasks/'+task['id'],json={'status':'done'})['status']=='done'
        assert any(t['id']==task['id'] for t in call('GET','/api/tasks'))
        assert call('GET','/api/stats')['priority']['high']>=1
    finally: call('DELETE','/api/tasks/'+task['id'])
