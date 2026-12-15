# Mean EQOS energy per benchmark (J): green-boundary figure (hardware vs simulator) and large-benchmark scalability figure.
# The plotted values are constants stored in this script.
from common import *; import numpy as np
style()
def lg(y,y0,d,k0): return 10**(k0+(y-y0)/d)
# Scalability figure: ticks 10^2 at y=101.012, 46.2715 pt per decade
n7=['QFT','Grover','VQE','QAOA-wide','QAOA-deep','Bernstein–Vazirani','Deutsch–Jozsa','GHZ','Repetition code','QFT-16q-large','GHZ-20q-large']
y7=[168.657,203.898,80.739,163.504,163.520,76.547,73.587,79.714,78.195,230.933,190.450]
v7=[lg(y,101.012,46.2715,2) for y in y7]
W,H=619.2,273.6
fig=plt.figure(figsize=(W/72,H/72)); ax=fig.add_axes([50.1377/W,65.7202/H,558.2623/W,173.0798/H])
ax.bar(range(11),v7,width=0.8,color=[BLUE]*9+[RED]*2,edgecolor='black',linewidth=0.8)
ax.set_yscale('log'); ax.set_ylim(10**(2+(65.7202-101.012)/46.2715),10**(2+(238.8-101.012)/46.2715)); ax.set_xlim(-0.94,10.94)
ax.set_xticks(range(11)); ax.set_xticklabels(n7,rotation=40,ha='right',fontsize=6.5); ax.set_ylabel('Mean EQOS energy (J), log scale')
fig.savefig(str(OUT/'large_benchmark_scalability.pdf')); print('fig7',[round(v,1) for v in v7])
# Green-boundary figure: ticks 10^-2 at y=68.745, 23.796 pt per decade
n6=['Bernstein–Vazirani','Deutsch–Jozsa','GHZ','GHZ-20q-large','Grover','QAOA-deep','QAOA-wide','QFT','QFT-16q-large','Repetition code','VQE']
yh=[151.347,149.825,152.976,209.924,216.840,196.075,196.066,198.716,230.743,152.195,153.503]
ys=[73.467,75.601,69.594,82.096,98.870,86.533,84.723,87.030,110.292,70.928,80.736]
vh=[lg(y,68.745,23.796,-2) for y in yh]; vs=[lg(y,68.745,23.796,-2) for y in ys]
W,H=518.4,273.6
fig=plt.figure(figsize=(W/72,H/72)); ax=fig.add_axes([55.772/W,61.5367/H,451.828/W,177.2633/H])
x=np.arange(11); w=13.8/38.31
ax.bar(x-w/2,vh,width=w,color=BLUE,edgecolor='black',linewidth=0.8,label='Hardware-only')
ax.bar(x+w/2,vs,width=w,color=LBLUE,edgecolor='black',linewidth=0.8,label='Hardware+Simulator')
ax.set_yscale('log'); ax.set_ylim(10**(-2+(61.5367-68.745)/23.796),10**(-2+(238.8-68.745)/23.796)); ax.set_xlim(-0.896,10.897)
ax.set_xticks(x); ax.set_xticklabels(n6,rotation=30,ha='right',fontsize=6.5); ax.set_ylabel('Mean EQOS energy (J), log scale'); ax.legend(loc='upper left',fontsize=7)
fig.savefig(str(OUT/'green_boundary.pdf')); print('fig6 hw',[round(v,3) for v in vh]); print('fig6 sim',[round(v,4) for v in vs])
