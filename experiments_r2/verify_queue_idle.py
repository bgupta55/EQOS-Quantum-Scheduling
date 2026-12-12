"""Independent recompute of the manuscript's queue-idle savings (39.87 / 7.02 / 6.60 / 35.36) from the frozen model (hardware-only, N=3,143)."""
import json, numpy as np
from common import ref, HW, save_json
inst = ref.make_instances()
ctr = [0]; sav = {k: [] for k in ("fidelity_first", "cost_first", "time_first", "round_robin")}; savA = {k: [] for k in sav}
n = 0
for (_, nm, vi, tau, c) in inst:
    cs = ref.feasible_set_precision(c, HW, tau)
    rr = ref.round_robin_feasible(c, HW, tau, ctr)       # counter advances exactly as in the frozen run_a4/a9 loop
    if not cs: continue
    n += 1
    EqA = lambda x: ref.attributed_energy(c, HW[x[0]], x[1]); EqQ = lambda x: ref.queue_idle_energy(c, HW[x[0]], x[1])
    eqA = min(cs, key=EqA); eqQ = min(cs, key=EqQ)          # EQOS re-optimises under each accounting
    fs = max(ref.feasible_set_simple(c, HW, tau), key=lambda q: ref.circuit_fidelity(c, HW[q]))
    pol = {"fidelity_first": (fs, ref.s_min_feasible(c, HW[fs], tau) or 256), "cost_first": min(cs, key=lambda x: ref.cost_usd(c, HW[x[0]], x[1])),
           "time_first": min(cs, key=lambda x: ref.wall_time_s(c, HW[x[0]])), "round_robin": rr}
    for k, v in pol.items():
        savA[k].append(100 * (EqA(v) - EqA(eqA)) / EqA(v)); sav[k].append(100 * (EqQ(v) - EqQ(eqQ)) / EqQ(v))
res = {"N": n, "attributed": {k: float(np.mean(v)) for k, v in savA.items()}, "queue_idle_EQOS_reoptimised": {k: float(np.mean(v)) for k, v in sav.items()}}
# variant: EQOS fixed at the attributed-optimal choice, evaluated under queue-idle energy
ctr = [0]; sav2 = {k: [] for k in sav}
for (_, nm, vi, tau, c) in inst:
    cs = ref.feasible_set_precision(c, HW, tau); rr = ref.round_robin_feasible(c, HW, tau, ctr)
    if not cs: continue
    EqA = lambda x: ref.attributed_energy(c, HW[x[0]], x[1]); EqQ = lambda x: ref.queue_idle_energy(c, HW[x[0]], x[1])
    eqA = min(cs, key=EqA)
    fs = max(ref.feasible_set_simple(c, HW, tau), key=lambda q: ref.circuit_fidelity(c, HW[q]))
    pol = {"fidelity_first": (fs, ref.s_min_feasible(c, HW[fs], tau) or 256), "cost_first": min(cs, key=lambda x: ref.cost_usd(c, HW[x[0]], x[1])),
           "time_first": min(cs, key=lambda x: ref.wall_time_s(c, HW[x[0]])), "round_robin": rr}
    for k, v in pol.items(): sav2[k].append(100 * (EqQ(v) - EqQ(eqA)) / EqQ(v))
res["queue_idle_EQOS_fixed_attributed_choice"] = {k: float(np.mean(v)) for k, v in sav2.items()}
save_json("verify_queue_idle.json", res); print(json.dumps(res, indent=1))
