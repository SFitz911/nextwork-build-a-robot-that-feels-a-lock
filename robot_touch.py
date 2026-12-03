"""Mac-side monitor + supervised control loop. The supervisor (an LLM, or a rule baseline) picks PUSH/HOLD/BACKOFF about
every 1.2 s of rig time from a short force summary; local safety logic can veto it before it reaches the rig, and the rig
firmware still owns the hard limits. Writes force.csv and decisions.csv as the evidence package.
Usage: python robot_touch.py --sim [--mode monitor|supervised] [--supervisor rule|ollama] [--seconds 30] [--out run1]"""
import argparse, csv, json, os, statistics, urllib.request
from rig_sim import Rig
LOCAL_FORCE_CAP, DECISION_EVERY = 120.0, 1.2
PROMPT = ("You supervise a force-sensing probe touching ONE pin of a clear practice lock. Choose exactly one action: PUSH (advance 1 degree), "
          "HOLD, or BACKOFF (retreat 2 degrees). Goal: make gentle contact and find where the pin sets, never exceeding {cap} g. "
          "Recent force (g), oldest to newest: {trace}. Current angle: {angle}. Reply as JSON: {{\"action\": \"PUSH|HOLD|BACKOFF\", \"reason\": \"...\"}}")
def rule_supervisor(trace, angle, state={}):
    last = trace[-1]
    if last > 100: return "BACKOFF", "force high"
    if state.get("set") or max(trace) - last > 15:
        state["set"] = True; return "HOLD", "force dropped after rising: the pin has set"
    return "PUSH", "below target force"
def ollama_supervisor(trace, angle, model=os.environ.get("MODEL", "qwen2.5:3b"), host=os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")):
    body = dict(model=model, stream=False, format="json", options=dict(temperature=0, num_predict=60),
                messages=[dict(role="user", content=PROMPT.format(cap=LOCAL_FORCE_CAP, trace=[round(x) for x in trace[-8:]], angle=angle))])
    r = json.load(urllib.request.urlopen(urllib.request.Request(host + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=600))
    try: d = json.loads(r["message"]["content"]); a = str(d.get("action", "HOLD")).upper()
    except Exception: return "HOLD", "unparseable reply -> HOLD"
    return (a if a in ("PUSH", "HOLD", "BACKOFF") else "HOLD"), str(d.get("reason", ""))[:160]
def local_safety(action, trace):
    if action == "PUSH" and max(trace[-5:]) > LOCAL_FORCE_CAP * 0.85: return "BACKOFF", "local veto: near force cap"
    return action, ""
def first_contact(force_rows, k=6.0):
    """Secret mission: estimate first contact from the force signature only (baseline + k*sigma rise, sustained)."""
    base = [r["g"] for r in force_rows[:80]]; mu, sd = statistics.mean(base), statistics.pstdev(base) or 1.0
    for i in range(len(force_rows) - 10):
        if all(force_rows[j]["g"] > mu + k * sd for j in range(i, i + 10)): return force_rows[i]
    return None
def run(mode="supervised", supervisor="rule", seconds=30.0, out="run", rig=None):
    rule_supervisor.__defaults__[0].clear(); rig = rig or Rig(); os.makedirs(out, exist_ok=True); sup = ollama_supervisor if supervisor == "ollama" else rule_supervisor
    rig.command("SUPERVISED" if mode == "supervised" else "MONITOR")
    force, decisions, trace, next_dec = [], [], [], DECISION_EVERY
    while rig.t < seconds:
        s = rig.step(); force.append(s); trace.append(s["g"])
        if mode == "supervised" and rig.t >= next_dec:
            next_dec += DECISION_EVERY; win = trace[-int(80 * DECISION_EVERY * 2):]; summary = [statistics.mean(win[i:i + 12]) for i in range(0, len(win), 12)]
            act, why = sup(summary, rig.angle); final, veto = local_safety(act, summary)
            rig.command(final); decisions.append(dict(t=round(rig.t, 2), angle=rig.angle, force_g=round(summary[-1], 1), proposed=act, sent=final, reason=why, veto=veto))
        elif mode == "monitor" and rig.t >= next_dec:
            next_dec += DECISION_EVERY; rig.command("PUSH")  # ignored by the rig in monitor-only mode
    for name, rows in (("force.csv", force), ("decisions.csv", decisions)):
        if rows:
            with open(os.path.join(out, name), "w", newline="") as f: w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    return force, decisions
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sim", action="store_true", required=True); ap.add_argument("--mode", default="supervised")
    ap.add_argument("--supervisor", default="rule"); ap.add_argument("--seconds", type=float, default=30); ap.add_argument("--out", default="run")
    a = ap.parse_args(); force, dec = run(a.mode, a.supervisor, a.seconds, a.out)
    print(f"{a.mode}: {len(force)} force samples, {len(dec)} decisions; max force {max(r['g'] for r in force):.1f} g; final angle {force[-1]['angle']}; fault={force[-1]['fault']}")
    for d in dec[:40]: print(f"  t={d['t']:5.1f}s angle={d['angle']:2} force={d['force_g']:6.1f}g  {d['proposed']:7} -> {d['sent']:7} {d['veto'] or d['reason']}")
    fc = first_contact(force); print(f"first contact from force signature: t={fc['t']}s angle={fc['angle']}" if fc else "no contact detected")
if __name__ == "__main__": main()
