# Backend-choice heatmap: modal EQOS backend per benchmark and fidelity threshold (cells below 80% agreement show the modal share).
from common import *; import numpy as np
from matplotlib.patches import Patch
style(True)
rows=['Bernstein–Vazirani','Deutsch–Jozsa','GHZ','Repetition code','VQE','QAOA-deep','QAOA-wide','QFT','Grover']
A,B,C=0,1,2   # SC-A-fast, SC-B-lowpower, TI-C-precise
M=[[B,B,B],[B,B,B],[B,B,B],[B,B,B],[B,B,B],[B,B,C],[B,B,A],[B,A,C],[A,C,C]]
pct={(3,2):'71%',(4,0):'76%',(4,1):'76%',(4,2):'76%',(5,2):'77%'}
cm=plt.get_cmap('viridis'); cols=[cm(0.0),cm(0.5),cm(1.0)]
fig,ax=plt.subplots(figsize=(5.6,4.4))
for i,r in enumerate(M):
    for j,v in enumerate(r):
        ax.add_patch(plt.Rectangle((j,i),1,1,facecolor=cols[v],edgecolor='white',lw=1.5))
        if (i,j) in pct: ax.text(j+.5,i+.5,pct[(i,j)],ha='center',va='center',fontsize=7,color='black' if v==C else 'white')
ax.set_xlim(0,3); ax.set_ylim(9,0); ax.set_xticks([.5,1.5,2.5]); ax.set_xticklabels(['0.5','0.7','0.85']); ax.set_yticks(np.arange(9)+.5); ax.set_yticklabels(rows,fontsize=8.5)
ax.set_xlabel('Fidelity threshold τ'); ax.tick_params(length=0)
for s in ax.spines.values(): s.set_visible(False)
ax.legend(handles=[Patch(color=cols[0],label='SC-A-fast'),Patch(color=cols[1],label='SC-B-lowpower'),Patch(color=cols[2],label='TI-C-precise')],loc='center left',bbox_to_anchor=(1.02,0.5),frameon=False,fontsize=8)
fig.tight_layout(); fig.savefig(str(OUT/'backend_choice_heatmap.pdf'))
