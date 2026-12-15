#!/usr/bin/env python3
"""
check_parameters.py  --  sanity checks for the EQOS frozen run.
Usage:  python3 src/check_parameters.py config/params.json
Prints: (1) parameter/circuit diffs against the reference values (backend parameters / gate counts) stored in this script,
        (2) implied active power vs the 1,000-2,000 W reference range (mean 1,534.5 W),
        (3) an independent re-simulation of the study from params.json
            (EQOS pick shares, savings vs Fidelity-first, per-instance Round-robin).
        Part (3) is a quick sanity check with its own random stream: its counts (about 3,140 feasible)
        and percentages agree only approximately with the frozen pipeline (3,143 feasible).
        The stored results are in results/frozen_pipeline/ and results/tables/.
Exit code 1 if any hard check fails.
"""
import json, math, sys
import numpy as np

REFERENCE_BACKENDS = {   # reference backend parameters
 'SC-A-fast':     dict(P=26000, e1=32.0, e2=260.0, eps2=8e-3,  w=45, c=9.0e-4),
 'SC-B-lowpower': dict(P=11000, e1=20.0, e2=160.0, eps2=1.4e-2, w=20, c=6.0e-4),
 'TI-C-precise':  dict(P=6000,  e1=0.15, e2=1.2,   eps2=1.0e-3, w=90, c=1.5e-3),
 'SIM-fallback':  dict(P=350,   e1=0.02, e2=0.08,  eps2=0.0,    w=2,  c=2.0e-5)}
REFERENCE_CIRCUITS = {   # (n_qubits, g1, g2, m)
 'QFT':(5,47,26,5),'Grover':(5,186,72,4),'VQE':(4,48,6,4),'QAOA-wide':(6,55,14,6),
 'QAOA-deep':(4,66,18,4),'BV':(6,21,3,5),'DJ':(5,27,4,4),'GHZ':(6,3,5,6),
 'Rep':(5,4,6,5),'QFT-16q':(16,421,264,16),'GHZ-20q':(20,3,19,20)}

def main(path):
    P = json.load(open(path)); fails = 0
    print("== 1. Backend parameters: params.json vs reference backend parameters ==")
    for b, ref in REFERENCE_BACKENDS.items():
        p = P['backends'][b]
        for k, v in ref.items():
            same = math.isclose(p[k], v, rel_tol=1e-9)
            if not same: fails += 1
            print(f"  {b:14s} {k:5s} reference={v:<9g} params={p[k]:<9g} {'ok' if same else 'DIFFERS'}")
    print("\n== 2. Circuit counts: params.json vs reference circuit counts ==")
    fz = list(P['circuits'].items())
    for (a, x), (b, c) in zip(REFERENCE_CIRCUITS.items(), fz):
        y = (c['n_qubits'], c['g1'], c['g2'], c['m']); same = (x == y)
        if not same: fails += 1
        print(f"  {a:10s} reference={x}  params[{b}]={y}  {'ok' if same else 'DIFFERS'}")

    print("\n== 3. Implied ACTIVE power on SC-A-fast (validation range 1,000-2,000 W; mean 1,534.5 W) ==")
    p = P['backends']['SC-A-fast']; pw = []
    for c in P['circuits'].values():
        act = c['g1']*p['e1'] + c['g2']*p['e2'] + c['m']*p['er']      # microjoules per shot
        t   = c['g1']*p['t1'] + c['g2']*p['t2'] + c['m']*p['tr']      # microseconds per shot
        pw.append(act/t)                                              # uJ/us = W
    m = float(np.mean(pw)); ok = 1000 <= m <= 2000; fails += (not ok)
    print(f"  mean implied active power = {m:.4g} W  -> {'PASS' if ok else 'FAIL'}")

    print("\n== 4. Quick independent re-simulation (hardware-only) ==")
    B = ['SC-A-fast', 'SC-B-lowpower', 'TI-C-precise']; S = P['study_design']['shots_S']
    rng = np.random.default_rng(P['study_design']['master_seed'])
    def F(b, g1, g2, m):
        q = P['backends'][b]; return (1-q['eps1'])**g1*(1-q['eps2'])**g2*(1-q['epsr'])**m
    def E(b, s, g1, g2, m):
        q = P['backends'][b]; t = s*(g1*q['t1']+g2*q['t2']+m*q['tr'])*1e-6
        return s*(g1*q['e1']+g2*q['e2']+m*q['er'])*1e-6 + q['P']*t
    def sreq(kind, Fv, tau):
        if kind == 'estimator': return math.ceil((1/(0.05*Fv))**2)
        return math.inf if Fv <= tau else math.ceil(1.645**2*Fv*(1-Fv)/(Fv-tau)**2)
    pick = {b: 0 for b in B}; ff = []; rr = []; infeas = 0
    for c in P['circuits'].values():
        for tau in P['study_design']['tau_values']:
            for _ in range(P['study_design']['n_jitter_per_family']):
                j = lambda v: max(0, int(round(v*(1+rng.uniform(-.15, .15)))))
                g1, g2, m = j(c['g1']), j(c['g2']), max(1, j(c['m']))
                cand = []
                for b in B:
                    Fv = F(b, g1, g2, m)
                    if Fv < tau: continue
                    s = next((x for x in S if x >= sreq(c['kind'], Fv, tau)), None)
                    if s: cand.append((b, Fv, s, E(b, s, g1, g2, m)))
                if not cand: infeas += 1; continue
                best = min(cand, key=lambda r: r[3]); pick[best[0]] += 1
                top = max(cand, key=lambda r: r[1]); ff.append((top[3]-best[3])/top[3])
                rr.append(np.mean([(r[3]-best[3])/r[3] for r in cand]))
    n = sum(pick.values())
    print(f"  feasible={n} infeasible={infeas}")
    print("  EQOS pick shares %:", {b: round(100*v/n, 2) for b, v in pick.items()})
    print(f"  savings vs Fidelity-first {100*np.mean(ff):.2f}%   per-instance Round-robin {100*np.mean(rr):.2f}%")
    never = [b for b, v in pick.items() if v == 0]
    if never: fails += 1; print("  WARNING: backends never chosen:", never)
    print("\nRESULT:", "all checks passed" if not fails else f"{fails} check(s) failed / differ")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "params.json")
