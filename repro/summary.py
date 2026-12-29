import statistics,collections
m=collections.defaultdict(list)
for line in open('bench.log'):
    v=line.split()
    if not v:continue
    if v[0] in ('exporter','fixed'):key=v[0]
    if v[0].startswith('BenchmarkWaitSnapshot'):
        m[v[0].split('/')[1].split('-')[0],key].append([int(v[i]) for i in [2,4,6]])
for size in ['100','10000']:
    for name in ['exporter','fixed']:
        assert len(m[size,name])==5
        print(size,name,'median ns/op, B/op, allocs/op',*[statistics.median(x) for x in zip(*m[size,name])], 'ns/op samples',[a[0] for a in m[size,name]])
