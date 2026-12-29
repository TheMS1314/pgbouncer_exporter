from pathlib import Path
import json, math
if not __debug__:raise RuntimeError("Enable assertions")
pairs={'client_parse_count':'client_parses','server_parse_count':'server_parses','bind_count':'binds'}
averages='pgbouncer_stats_averages_'
totals='pgbouncer_stats_totals_'
def metric(n):return averages+n+'_per_second'
for version in ('124','126'):
    binds=0
    rates=[]
    count=0
    for trial in range(1,4):
        rows=list(map(json.loads,Path(f'v{version}-{trial}.jsonl').read_text().splitlines()))
        assert len(rows)==20
        for i,r in enumerate(rows):
            before,after=r['before'],r['after']
            old,new=r['scrapes']
            assert r['stage']==i//5 and r['clients']==[1,4,8,16][i//5]
            assert old['pgbouncer_up 1']==new['pgbouncer_up 1']==1
            assert set(new)-set(old)=={metric(n) for n in pairs.values()} and not set(old)-set(new)
            for k,n in pairs.items():
                raw='avg_'+k
                lo,hi=int(after[raw]),int(before[raw])
                val=new[metric(n)]
                assert 0<lo<=val<=hi,(version,trial,i,k,lo,val,hi)
                assert old[totals+n+'_total']==new[totals+n+'_total']==int(r['totals'][k])
                count+=1
            for key in old:
                if key.startswith(totals):assert old[key]==new[key]
            for name,col,denom in [('queries_duration','query_time','query_count'),('server_in_transaction','xact_time','xact_count'),('client_wait','wait_time','server_assignment_count')]:
                v=int(before[col])
                assert v==int(after[col])==int(r['totals'][col])//int(r['totals'][denom]),(version,trial,i,name,v,r['totals'])
                for snapshot in (old,new):
                    assert math.isclose(snapshot[metric(name+'_seconds')],v/1e6)
            rates.append(new[metric('binds')])
        binds+=int(rows[-1]['totals']['bind_count'])
    print(version,'60 paired scrapes,',count,'missing rates restored,',binds,'binds, range',min(rates),max(rates))
