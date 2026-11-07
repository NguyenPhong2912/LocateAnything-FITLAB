import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':7.5})
ds=['SROIE','HierText','DocLayNet','Dense200','COCO']
stock=[38.1,29.5,67.1,47.9,77.7]; v1=[41.6,30.9,73.3,43.8,70.8]; v2=[39.0,32.1,71.6,53.6,76.7]
slow=[66.2,46.6,79.5,65.4,77.4]
fig,ax=plt.subplots(figsize=(3.5,2.1),dpi=300)
x=np.arange(5); w=0.26
cols=['#2a78d6','#eb6834','#1baf7a']
for i,(lab,v) in enumerate([('Gốc',stock),('C2 v1',v1),('C2 v2',v2)]):
    ax.bar(x+(i-1)*w,v,w*0.92,color=cols[i],label=lab,zorder=2)
for xi,s in zip(x,slow):
    ax.plot([xi-1.5*w,xi+1.5*w],[s,s],color='#222',lw=1.2,zorder=3)
ax.plot([],[],color='#222',lw=1.2,label='slow gốc (greedy)')
ax.set_xticks(x); ax.set_xticklabels(ds,fontsize=6.5)
ax.set_ylabel('F1@mIoU chế độ fast (×100)'); ax.set_ylim(0,90)
ax.grid(axis='y',color='#ddd',lw=0.5,zorder=0)
for s in ['top','right']: ax.spines[s].set_visible(False)
ax.legend(ncol=4,fontsize=6.2,frameon=False,loc='upper center',bbox_to_anchor=(0.5,1.17),handlelength=1.2,columnspacing=0.8)
fig.tight_layout(); fig.savefig('fig/fig8_c2v2.png')
