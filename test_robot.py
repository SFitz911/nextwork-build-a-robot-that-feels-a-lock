import robot_touch as rt
from rig_sim import Rig, FORCE_LIMIT_G
def test_monitor_only_keeps_servo_parked(tmp_path):
    force, dec = rt.run("monitor", seconds=10, out=tmp_path)
    assert {r["angle"] for r in force} == {20} and dec == []
def test_supervised_makes_contact_and_stays_under_cap(tmp_path):
    force, dec = rt.run("supervised", "rule", 40, tmp_path)
    assert max(r["g"] for r in force) < rt.LOCAL_FORCE_CAP + 10 and not force[-1]["fault"]
    assert any(d["sent"] == "PUSH" for d in dec) and (tmp_path / "decisions.csv").exists()
def test_firmware_force_stop_latches():
    r = Rig(k=14.0); r.command("SUPERVISED")  # stiff pin: reaches the firmware limit
    for _ in range(60): r.command("PUSH")
    s = [r.step() for _ in range(5)]; assert s[-1]["fault"] and s[-1]["angle"] == 20
def test_command_timeout_backs_off():
    r = Rig(); r.command("SUPERVISED")
    for _ in range(15): r.command("PUSH")
    a0 = r.angle; [r.step() for _ in range(80 * 4)]; assert r.angle < a0
def test_local_veto():
    assert rt.local_safety("PUSH", [50, 90, 105, 110, 108])[0] == "BACKOFF"
def test_first_contact_blind_prediction(tmp_path):
    for contact in (36.0, 41.0, 47.0):  # secret mission: three hidden-lock trials
        rig = Rig(contact_angle=contact, seed=int(contact)); force, _ = rt.run("supervised", "rule", 40, tmp_path, rig=rig)
        fc = rt.first_contact(force); assert fc and abs(fc["angle"] - contact) <= 2, (contact, fc)
