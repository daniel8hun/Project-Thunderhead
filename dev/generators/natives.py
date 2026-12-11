import os, re, sys, json, collections
FM = sys.argv[1]
targets = {"kh59m":"rocketguns/su_kh_59m.blk","kh38mt":"rocketguns/su_kh_38mt.blk","kh38ml":"rocketguns/su_kh_38ml.blk",
           "agm114k":"rocketguns/us_hellfire_agm_114_k","umpk3000":"bombguns/su_umpk_3000.blk","aim120d":"rocketguns/us_aim_120d"}
FLAGS = ["laserDesignator","haveOpticTurret","havePointOfInterestDesignator","hasHelmetDesignator","haveLaserRangefinder","targetingPodFov"]
res = collections.defaultdict(list)
for fn in sorted(os.listdir(FM)):
    if not fn.endswith(".blk"): continue
    t = open(os.path.join(FM,fn), encoding="utf-8", errors="replace").read()
    low = t.lower()
    hit = [k for k,v in targets.items() if v in low]
    if not hit: continue
    flags = [f for f in FLAGS if re.search(r"^\s*"+f+r":\S+\s*=\s*(yes|true|[0-9])", t, re.M|re.I)]
    sens = sorted(set(re.findall(r'gameData/sensors/([\w\-]+)\.blk', t, re.I)))
    tgp = "hasTargetingPod:b=yes" in t.replace(" ","")
    heli = "exp_helicopter" in t
    for k in hit: res[k].append((fn[:-4], "HELI" if heli else "jet", flags, tgp, sens))
for k,v in res.items():
    print(f"\n### {k}: {len(v)} native carriers")
    for r in v[:14]: print("  ",r[0],r[1],r[2],"TGPslot" if r[3] else "", " ".join(r[4]))
