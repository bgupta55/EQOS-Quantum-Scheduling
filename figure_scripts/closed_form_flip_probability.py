# Closed-form flip probability (two-candidate integral) with Monte Carlo values and mean regret, from results/experiments/exp02_partB.json
from common import *; import numpy as np
from scipy import integrate, stats
style(True)
def pflip(D,s):
    f=lambda e: stats.norm.pdf(e,0,s)*(1-stats.norm.cdf(((1+D)*max(0.05,1+e)-1)/s))
    return integrate.quad(f,-1.5,6*s+1,limit=400,points=[-1,0])[0]
S=[5,10,20,35]
D={5:(ORANGE,0.05,4.58),10:(BLUE,0.10,9.17),20:(GREEN,0.20,18.33)}
mc={5:[26.1,37.4,43.8,46.3],10:[10.9,26.6,37.9,43.3],20:[0.0,11.6,27.8,37.1]}
reg={5:[1.20,1.71,2.01,2.12],10:[1.00,2.44,3.48,3.97],20:[0.00,2.13,5.10,6.80]}
fig,(a,b)=plt.subplots(1,2,figsize=(7.2,3.9))
xs=np.linspace(2,40,120)
for k,(c,d,rs) in D.items():
    a.plot(xs,[100*pflip(d,x/100) for x in xs],color=c,lw=1.6,label='closed form, Δ=%d%%'%k)
    a.plot(S,mc[k],'o',color=c,ms=5)
    b.plot(S,reg[k],'o-',color=c,lw=1.6,ms=5,label='Δ=%d%% (realized %.2f%%)'%(k,rs))
    b.axhline(rs,color=c,ls=':',lw=1)
a.set_title('(a) Flip rate (markers: Monte Carlo)',fontsize=9); a.set_xlabel('Prediction-error level σ (%)'); a.set_ylabel('Decision-flip rate (%)')
b.set_title('(b) Regret (dotted: separation bound)',fontsize=9); b.set_xlabel('Prediction-error level σ (%)'); b.set_ylabel('Mean regret (% of energy)')
h1,l1=a.get_legend_handles_labels(); h2,l2=b.get_legend_handles_labels()
fig.legend(h1,l1,loc='lower left',bbox_to_anchor=(0.06,0.0),ncol=1,fontsize=7,frameon=False,title='Panel (a)',title_fontsize=7,alignment='left')
fig.legend(h2,l2,loc='lower left',bbox_to_anchor=(0.55,0.0),ncol=1,fontsize=7,frameon=False,title='Panel (b)',title_fontsize=7,alignment='left')
fig.tight_layout(rect=(0,0.2,1,1)); fig.savefig(str(OUT/'closed_form_flip_probability.pdf'))
