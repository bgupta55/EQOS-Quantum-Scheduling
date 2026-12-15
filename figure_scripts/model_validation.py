# Model validation: idle-power comparison and implied active power per benchmark, computed from config/backends.json (SC-A-fast) and the gate counts in config/params.json.
from common import *; import numpy as np
style(); plt.rcParams.update({'font.size':8})
e1,e2,er=32,260,16; t1,t2,tr=0.013,0.060,0.35   # uJ and us -> W
C=[('QFT',47,26,5),('Grover',186,72,4),('VQE',48,6,4),('QAOA-wide',55,14,6),('QAOA-deep',66,18,4),
   ('Bernstein–Vazirani',21,3,5),('Deutsch–Jozsa',27,4,4),('GHZ',3,5,6),('Repetition code',4,6,5),('QFT-16q-large',421,264,16),('GHZ-20q-large',3,19,20)]
p=[(n,(g1*e1+g2*e2+m*er)/(g1*t1+g2*t2+m*tr)/1000) for n,g1,g2,m in C]
mean=np.mean([v for _,v in p]); print('mean kW',round(mean,3),'min',round(min(v for _,v in p),3),'max',round(max(v for _,v in p),3))
fig,(a,b)=plt.subplots(1,2,figsize=(7.4,3.5),gridspec_kw={'width_ratios':[1,1.05]})
# left: idle / cooling power
a.hlines(2,20,30,color='#666666',lw=5); a.plot(np.linspace(20,30,80),[2]*80,'.',color='#666666',ms=4)
a.plot([30],[1],'.',color='#666666',ms=5); a.plot([26],[0],'o',color='#666666',ms=6,mec='white',mew=0.8,zorder=5)
a.axvline(26,color=BLUE,ls='--',lw=1.6,label='Model (SC-A-fast)')
a.set_yticks([2,1,0]); a.set_yticklabels(['Davenport, Jones & Thomason 2023','Mansfield et al. 2025','Arute et al. 2019'],fontsize=7)
a.set_ylim(-0.4,2.4); a.set_xlim(19.6,30.4); a.set_xticks(range(20,31,2)); a.set_xlabel('Idle / cooling power (kW)')
a.legend(loc='upper center',bbox_to_anchor=(0.5,-0.2),fontsize=7,frameon=False)
# right: implied active power
b.axvspan(1,2,color='#dddddd',label='Davenport, Jones & Thomason 2023 range')
for i,(n,v) in enumerate(p): b.plot(v,i,'o',color=BLUE,ms=5)
b.axvline(mean,color=BLUE,ls='--',lw=1.4,label='mean = %.2f kW'%mean)
b.set_yticks(range(len(p))); b.set_yticklabels([n for n,_ in p],fontsize=7); b.set_ylim(-0.7,len(p)-0.3)
b.set_xlim(0.4,3.3); b.set_xlabel('Implied active power (kW)')
b.legend(loc='upper center',bbox_to_anchor=(0.5,-0.2),fontsize=7,frameon=False,ncol=1)
fig.tight_layout(); fig.savefig(str(OUT/'model_validation.pdf'))
