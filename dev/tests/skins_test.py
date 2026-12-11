"""Test of skins.py (camo, borrowed camo, radar) on copies of real files. Run: xvfb-run -a python3.12 skins_test.py"""
import sys, os, shutil, tempfile, types, re
sys.path.insert(0, "fb")
import skins, air_battle
SP = os.path.dirname(os.path.abspath(__file__))
TANK0 = "/mnt/user-data/outputs/radartest/ask3lad_ground_player.blk.bak-before-radar"   # ZSU-57-2, no radar
SHILKA = os.path.join(SP, "g4/aces/gamedata/units/tankmodels/ussr_zsu_23_4.blk")       # own radar, game format
MIS = "/mnt/user-data/uploads/War Thunder/UserMissions/Ask3lad/ask3lad_testdrive.blk"
wt = tempfile.mkdtemp()
td = os.path.join(wt, "content/pkg_local/gameData/units/tankModels"); os.makedirs(td)
md = os.path.join(wt, "UserMissions/Ask3lad"); os.makedirs(md)
tank, mis = os.path.join(td, "ask3lad_ground_player.blk"), os.path.join(md, "t.blk")
st, veh = {}, ["ussr_zsu_57_2"]
def wa(p, t):
    open(p, "w", encoding="utf-8", newline="").write(t)
mw = types.SimpleNamespace(load_app_settings=lambda: dict(st), write_atomic=wa,
                           player_vehicle=lambda w, c: veh[0] if "ground" in c else c)
rd = lambda p: open(p, encoding="utf-8", newline="").read()
bal = lambda t: t.count("{") == t.count("}")
ok = lambda c, what: print("ok  " if c else "FAIL", what) or c
res = []
rs = skins.radar_sets(); tor = next(k for k in rs if k.startswith("Tor-M1")); shi = next(k for k in rs if k.startswith("ZSU-23-4V"))
clean_mis = skins.set_skin(rd(MIS).replace("\r\n", "\n"), None)
# 1 no-radar tank: fit, re-apply, swap, clear
shutil.copy(TANK0, tank); wa(mis, clean_mis); t0 = rd(tank)
st.update(radars={veh[0]: tor}, skins={})
res += [ok(skins.apply_radar(wt, mw) and "9k_330_track" in rd(tank) and bal(rd(tank)), "radar fitted on a tank without one")]
res += [ok(not skins.apply_radar(wt, mw), "second apply changes nothing")]
st["radars"] = {veh[0]: shi}
res += [ok(skins.apply_radar(wt, mw) and "9k_330" not in rd(tank) and "su_1rl33" in rd(tank), "radar swapped")]
st["radars"] = {}
res += [ok(skins.apply_radar(wt, mw) and "sensors" not in rd(tank) and "Map Writer radar" not in rd(tank) and rd(tank).strip() == t0.strip(), "cleared: file as before")]
# 2 tank with its own radar (game format): fit Tor, clear -> own radar back
veh[0] = "ussr_zsu_23_4"; s0 = rd(SHILKA); wa(tank, s0); st["radars"] = {veh[0]: tor}
own = re.findall(r'blk:t="([^"]+)"', re.search(r"(?ms)^sensors\{.*?^\}", s0).group(0))
t = (skins.apply_radar(wt, mw), rd(tank))[1]
blk_live = re.findall(r'^\s+blk:t\s*=\s*"([^"]+)"', re.search(r"(?ms)^sensors \{.*?^\}", t).group(0), re.M)
res += [ok(bal(t) and all("9k_330" in b for b in blk_live) and len(blk_live) == 2, "own radar replaced, saved as comments")]
st["radars"] = {veh[0]: shi}; skins.apply_radar(wt, mw); st["radars"] = {}
skins.apply_radar(wt, mw); t = rd(tank)
back = re.findall(r'blk:t="([^"]+)"', re.search(r"(?ms)^sensors \{.*?^\}", t).group(0))
res += [ok(bal(t) and back == own and "MW-orig" not in t, "cleared after two swaps: own radars back %s" % [os.path.basename(b) for b in back])]
# 3 camos: own, borrowed, cleared
veh[0] = "ussr_zsu_57_2"; shutil.copy(TANK0, tank); wa(mis, clean_mis)
st.update(skins={veh[0]: "winter"}, radars={})
n, r = skins.apply_all(wt, mw)
res += [ok(n == 1 and 'skin:t="winter"' in rd(mis) and bal(rd(mis)) and not r, "own camo into the mission")]
st["skins"] = {veh[0]: "mw_ger_camo_carc"}
n, r = skins.apply_all(wt, mw, {"winter"})
res += [ok(n == 1 and r and 'skin:t="mw_ger_camo_carc"' in rd(mis) and 'to:t = "ger_camo_carc*"' in rd(tank) and 'from:t = "ussr_camo_green*"' in rd(tank), "borrowed camo: mission + tank file")]
res += [ok(skins.apply_all(wt, mw) == (0, False), "second apply changes nothing")]
st["skins"] = {veh[0]: "mw_us_camo_olive"}; skins.apply_all(wt, mw, {"mw_ger_camo_carc"})
res += [ok(rd(tank).count("// Map Writer camo:") == 1 and "ger_camo_carc" not in rd(tank), "borrowed camo swapped (one block)")]
st["skins"] = {}
n, r = skins.apply_all(wt, mw, {"mw_us_camo_olive"})
res += [ok(n == 1 and r and "skin:t" not in re.search(r'(?ms)^  \w+\{\n    name:t="You"\n.*?^  \}\n', rd(mis)).group(0) and rd(mis) == clean_mis and rd(tank).strip() == t0.strip(), "cleared: mission and tank file as before")]
# 4 dress(): a mission built right after Ask3lad wiped everything
shutil.copy(TANK0, tank); st.update(skins={veh[0]: "mw_ger_camo_carc"}, radars={veh[0]: tor})
d = skins.dress(wt, clean_mis, mw)
res += [ok('skin:t="mw_ger_camo_carc"' in d and bal(d) and "9k_330" in rd(tank) and "ger_camo_carc*" in rd(tank) and bal(rd(tank)), "dress(): camo + radar at build time")]
# 5 every radar set and every borrowable pattern produce balanced files
bad = [k for k in rs if not bal(skins.set_radar(t0, k, rs[k]))]
res += [ok(not bad and len(rs) >= 40, "all %d radar sets patch cleanly" % len(rs))]
lab = [skins.camo_label(veh[0], c) for c in skins.borrowed(veh[0])]
res += [ok(len(lab) == len(set(lab)) > 150, "%d borrowable patterns, labels unique" % len(lab))]
print("ALL OK" if all(res) else "FAILED", len(res), "checks")
