import json,statistics,math
from pathlib import Path
if not __debug__:raise ValueError('enable assertions')
def us(r):return int(r['wait'])*1000000+int(r['wait_us'])
n=over=miss=wrap=two=hits=0
drops=[]
for run in range(1,4):
    rows=[json.loads(line) for line in Path(f'paired{run}.jsonl').read_text().splitlines()]
    assert len(rows)==48
    last=None
    for i,r in enumerate(rows,1):
        n+=1
        a,b=r['before'],r['after']
        old,new=r['scrapes']
        assert old['up']==new['up']==1
        for k,state in [('queued','waiting'),('holder','active')]:
            assert a[k]['state']==b[k]['state']==state
            lo,hi=us(a[k]),us(b[k])
            assert lo<=new[k]<=hi,(run,i,k,lo,new[k],hi)
            assert 0<=old[k]<1000000
            assert any(lo<=old[k]+s*1000000<=hi for s in range(lo//1000000,hi//1000000+1))
        assert new['holder_queue_s']==0
        assert math.isclose(new['queued_queue_s']*1e6,new['queued'],abs_tol=.00001)
        if us(a['queued'])>=1000000:
            over+=1
            miss+=old['queued']<1000000
        if us(a['queued'])>=2000000:
            two+=1
            hits+=new['queued_queue_s']>=2
        if last:
            assert last['queued']<new['queued']
            if prev['queued']>old['queued']:
                wrap+=1
                drops.append((prev['queued']-old['queued'],run,i,prev['queued'],old['queued'],us(a['queued']),us(b['queued']),new['queued']))
        last,prev=new,old
    print('run',run,'last queued us',old['queued'],new['queued'])
print('pairs',n,'confirmed >=1s',over,'baseline misses',miss,'confirmed >=2s',two,'patched hits',hits,'baseline reversals',wrap)
print('largest fall (us,run,row,old_prior,old_now,lower,upper,new_now)',max(drops))
assert miss==over and hits==two and two>0 and wrap>=3
cadence=[json.loads(x) for x in Path('cadence.jsonl').read_text().splitlines()]
assert len(cadence)==3
for i,r in enumerate(cadence):
    old,new=r['scrapes']
    lo,hi=[us(r[k]['queued']) for k in ('before','after')]
    assert old['up']==new['up']==1
    assert all(r[k]['queued']['state']=='waiting' for k in ('before','after'))
    assert lo<=new['queued']<=hi
    assert any(lo<=old['queued']+j*1000000<=hi for j in range(lo//1000000,hi//1000000+1))
    assert math.isclose(new['queued_queue_s']*1e6,new['queued']) and new['holder_queue_s']==0
    print('cadence',15*i,'bounds us',lo,hi,'old us',old['queued'],'new us',new['queued'])
