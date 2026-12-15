# Noise sweep, family level: values of results/tables/noise_sweep_hardware_only.csv
from common import *; import numpy as np
style(True)
s=[5,10,20,35]
pooled=[0.0005,0.0995,2.060,4.923]; lo=[0.0,0.035,0.843,2.037]; hi=[0.0016,0.173,3.282,7.813]
maxfam=[0.0059,0.3496,4.5872,10.6725]; flip=[0.0011,0.2715,6.198,14.848]
fig,(a,b)=plt.subplots(1,2,figsize=(7.2,3.0))
a.plot(s,maxfam,'^--',color=ORANGE,label='Hardware-only: largest family gap',ms=5,lw=1.2)
a.plot(s,[0]*4,'s-',color=LBLUE,label='Hardware + simulator (0 flips in 99,000 draws)',ms=4,lw=1.2)
a.errorbar(s,pooled,yerr=[np.array(pooled)-lo,np.array(hi)-pooled],fmt='o-',color=BLUE,capsize=4,lw=1.8,ms=6,label='Hardware-only: pooled gap, 95% family-bootstrap CI')
a.set_xticks(s); a.set_xlabel('Prediction-error level σ (%)'); a.set_ylabel('Realized-energy gap vs. true EQOS (%)'); a.set_title('(a) Gap',fontsize=9)
a.legend(fontsize=6.3,loc='upper left',frameon=False)
b.plot(s,flip,'o-',color=BLUE,lw=1.8,ms=6,label='Hardware-only'); b.plot(s,[0]*4,'s-',color=LBLUE,lw=1.2,ms=4,label='Hardware + simulator')
for x,y,t in zip(s,flip,['0.0011','0.272','6.2','14.8']): b.annotate(t,(x,y),textcoords='offset points',xytext=(0,6),ha='center',fontsize=6.5)
b.set_xticks(s); b.set_xlabel('Prediction-error level σ (%)'); b.set_ylabel('Decision-flip rate (%)'); b.set_title('(b) Flip rate',fontsize=9); b.legend(fontsize=6.5,loc='upper left',frameon=False)
fig.tight_layout(); fig.savefig(str(OUT/'noise_sweep.pdf'))
