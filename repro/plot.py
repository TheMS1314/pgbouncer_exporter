import json
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
fig,ax=plt.subplots(figsize=(10,4.9))
fig.subplots_adjust(left=.075,right=.94,top=.74,bottom=.19)
navy='#152e46'
fig.text(.073,.89,'A 30-second wait looks like 0.27 seconds',fontsize=20,color=navy,weight='bold')
fig.text(.074,.815,'One queued client   /   PostgreSQL 17.12   /   PgBouncer 1.24.1   /   Both exporters up',color='#526378',fontsize=11)
rows=[json.loads(r) for r in open('cadence.jsonl')]
for ix,c,label in [(1,'#087a70','Patched'),(0,'#bb4127','Original')]:
    x=[0,15,30]
    y=[r['scrapes'][ix]['queued']/1e6 for r in rows]
    ax.plot(x,y,'o-',lw=2.7,ms=7,color=c,label=label)
    for i,(a,b) in enumerate(zip(x,y)):
        if ix and not i:continue
        ax.annotate(f'{b:.3f} s',(a,b),xytext=(0,12 if ix else -20),textcoords='offset points',ha='center',weight='bold',color=c)
ax.set_xlim(-2.5,32.5);ax.set_ylim(-4,35)
ax.set_xticks(x,['First scrape','+15 s','+30 s'])
ax.set_yticks([0,10,20,30]);ax.yaxis.set_major_formatter(FuncFormatter(lambda x,_:f'{x:g} s'))
ax.tick_params(length=0,colors=navy)
ax.grid(axis='y',color='#dde5ec');ax.set_axisbelow(True)
for sp in ax.spines.values():sp.set_visible(False)
ax.legend(loc='upper left',frameon=False,fontsize=11)
fig.text(.074,.043,'Local test   •   Average per application, converted from microseconds. Each interval uses sequential scrapes.',fontsize=9,color='#526378')
fig.savefig('wait.png',dpi=155)
