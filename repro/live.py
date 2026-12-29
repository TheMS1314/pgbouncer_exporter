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
    return {line.split('{')[0]:float(line.split()[-1]) for line in lines if (line.startswith("pgbouncer_stats_") and 'database="lab"' in line) or line.startswith("pgbouncer_up ")}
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
default_pool_size = 4
max_prepared_statements = 200
stats_period = 60
""")
    start('pgbouncer',folder+'/pool.ini')
    waitfor(lambda:(path/'.s.PGSQL.16432').exists())
    psql=['psql','-X','-h',folder,'-p','16432','-U','lab']
    def show(table):
        text=sp.check_output(psql+['--csv','-d','pgbouncer','-c','SHOW '+table],text=True)
        return next(r for r in csv.DictReader(io.StringIO(text)) if r['database']=='lab')
    urls=[]
    for exe in sys.argv[1:]:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        start(exe,'--web.listen-address=127.0.0.1:'+str(port),'--pgBouncer.connectionString=host='+folder+' port=16432 user=lab dbname=pgbouncer sslmode=disable')
        urls.append(f'http://127.0.0.1:{port}/metrics')
        waitfor(lambda:sample(urls[-1]) is not None)
    for stage,clients_n in enumerate([1,4,8,16]):
        script=path/'load.sql'
        script.write_text(''.join(f'SELECT {stage*100+i}, pg_sleep(0.001);\n' for i in range(20)))
        sp.run(['pgbench','-h',folder,'-p','16432','-U','lab','-n','-M','prepared','-c',str(clients_n),'-t','3','-f',str(script),'lab'],stdout=sp.DEVNULL,check=True)
        for j in range(5):
            before=show('STATS_AVERAGES')
            scrapes=[sample(u) for u in urls]
            after=show('STATS_AVERAGES')
            totals=show('STATS_TOTALS')
            print(json.dumps(dict(stage=stage,clients=clients_n,before=before,scrapes=scrapes,after=after,totals=totals)),flush=True)
            time.sleep(.03)
with tempfile.TemporaryDirectory() as d:
    try:run(d)
    finally:
        for p in reversed(clients):
            if p.poll() is None:p.terminate()
        for p in clients:
            try:p.wait(timeout=3)
            except sp.TimeoutExpired:p.kill();p.wait()
