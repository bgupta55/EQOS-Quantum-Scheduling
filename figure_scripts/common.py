"""Shared plotting style for the EQOS figure scripts.

Output goes to figures/regenerated/ by default (override with EQOS_FIG_OUT), so the
the reference PDFs in figures/ are never overwritten.
"""
import os
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = Path(os.environ.get('EQOS_FIG_OUT', Path(__file__).resolve().parent.parent / 'figures' / 'regenerated'))
OUT.mkdir(parents=True, exist_ok=True)
BLUE='#0072B2'; ORANGE='#D55E00'; GREEN='#009E73'; LBLUE='#56B4E9'; RED='#CC0000'

def style(inter=False):
    plt.rcParams.update({'pdf.fonttype':42,'font.family':'DejaVu Sans','mathtext.fontset':'dejavusans',
        'axes.spines.top':False,'axes.spines.right':False,'font.size':9})
