"""Temporary Unix-socket-only pool and database. Exporters bind loopback."""
import csv,io,json,os,re,socket,subprocess as sp,tempfile,time,urllib.request,sys
from pathlib import Path
clients=[]
def start(*args,**kw):
    p=sp.Popen(args,stdout=sp.DEVNULL,**kw); clients.append(p);return p
def waitfor(f):
    for i in range(100):
        try:
            if f():return
        except (OSError,sp.CalledProcessError):pass
        time.sleep(.05)
    raise RuntimeError('service not ready')
def sample(url):
    with urllib.request.urlopen(url,timeout=3) as r:
        lines=r.read().decode().splitlines()
    result={}
    for line in lines:
        if line.startswith('pgbouncer_up '):result['up']=float(line.split()[-1])
        if line.startswith('pgbouncer_client_snapshot_max_queue_wait_seconds{'):
            app=re.search('application_name="([^"]*)"',line)[1]
            if app in ('queued','holder'):result[app+'_queue_s']=float(line.split()[-1])
        if line.startswith('pgbouncer_client_snapshot_avg_wait_microseconds{'):
            app=re.search('application_name="([^"]*)"',line)[1]
            if app in ('queued','holder'):result[app]=float(line.split()[-1])
    return result
def run(folder):
    path=Path(folder)
    sp.run(['initdb','-D',folder+'/pg','-U','lab','--no-locale','--encoding=UTF8','-A','trust'],check=True,stdout=sp.DEVNULL)
    start('postgres','-D',folder+'/pg','-k',folder,'-h','','-p','15432')
    waitfor(lambda: (path/'.s.PGSQL.15432').exists())
    (path/'users').write_text('"lab" ""\n')
    (path/'pool.ini').write_text(f"""[databases]
lab = host={folder} port=15432 dbname=postgres
[pgbouncer]
listen_addr =
listen_port = 16432
unix_socket_dir = {folder}
auth_type = trust
auth_file = {folder}/users
admin_users = lab
pool_mode = transaction
ignore_startup_parameters = extra_float_digits
default_pool_size = 1
""")
    start('pgbouncer',folder+'/pool.ini')
    waitfor(lambda:(path/'.s.PGSQL.16432').exists())
    psql=['psql','-X','-h',folder,'-p','16432','-U','lab']
    def show():
        text=sp.check_output(psql+['--csv','-d','pgbouncer','-c','SHOW CLIENTS'],text=True)
        return {r['application_name']:{k:r[k] for k in ('state','wait','wait_us')} for r in csv.DictReader(io.StringIO(text)) if r['application_name'] in ('queued','holder')}
    urls=[]
    for exe in sys.argv[1:]:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        start(exe,'--web.listen-address=127.0.0.1:'+str(port),'--pgBouncer.connectionString=host='+folder+' port=16432 user=lab dbname=pgbouncer sslmode=disable')
        urls.append(f'http://127.0.0.1:{port}/metrics')
        waitfor(lambda:sample(urls[-1]) is not None)
    def query(app,sql):
        return start(*psql,'-d','lab','-c',sql,env=dict(os.environ,PGAPPNAME=app))
    long_run = os.environ.get('CADENCE') == '15'
    holder=query('holder','SELECT pg_sleep(35)' if long_run else 'SELECT pg_sleep(16)')
    waitfor(lambda:show().get('holder',{}).get('state')=='active')
    queued=query('queued','SELECT 1')
    waitfor(lambda:show().get('queued',{}).get('state')=='waiting')
    start_time=time.monotonic()
    for i in range(3 if long_run else 48):
        if long_run: time.sleep(max(0,start_time+0.25+i*15-time.monotonic()))
        before=show()
        scrapes=[sample(u) for u in urls]
        after=show()
        assert before['queued']['state']==after['queued']['state']=='waiting'
        print(json.dumps(dict(before=before,scrapes=scrapes,after=after)),flush=True)
        time.sleep(.08)
    if long_run:
        assert holder.wait(timeout=10)==queued.wait(timeout=5)==0
        assert not show()
        for u in urls:
            assert sample(u)=={'up':1.0}
        print('Both queries completed, both application series absent, both exporters up',file=sys.stderr)
with tempfile.TemporaryDirectory() as d:
    try:run(d)
    finally:
        for p in reversed(clients):
            if p.poll() is None:p.terminate()
        for p in clients:
            try:p.wait(timeout=3)
            except sp.TimeoutExpired:p.kill();p.wait()
