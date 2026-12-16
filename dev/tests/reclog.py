import json,math,collections,sys
L=[json.loads(l) for l in open(sys.argv[1])]
mi=[d["map_info"] for d in L if "map_max" in d.get("map_info",{})]; M=(mi[0]["map_max"][0]-mi[0]["map_min"][0]) if mi else 4096
st=[d["mission"].get("status") for d in L if isinstance(d.get("mission"),dict)]
L=[d for d in L if "objects" in d]; t0=L[0]["t"]; B,R="#174DFF","#fa0C00"
print("map %dm, %.1f min, samples %d, status %s"%(M,(L[-1]["t"]-t0)/60,len(L),st[-1] if st else "?"))
def gnd(d,c): return [(o["x"]*M,o["y"]*M,o["icon"]) for o in d["objects"] if o["type"]=="ground_model" and o["color"]==c and o["icon"]!="Player"]
prev={}; rows=collections.OrderedDict()
for d in L:
    b=int((d["t"]-t0)//60); r=rows.setdefault(b,collections.Counter()); r["n"]+=1; r.setdefault("nn",[])
    for c,k in ((B,"b"),(R,"r")):
        cur=gnd(d,c); r[k]+=len(cur); pv=prev.get(c)
        if pv:
            for x,y,ic in cur:
                cand=[math.hypot(x-px,y-py) for px,py,pi in pv if pi==ic]
                if cand and min(cand)<150: r[k+("s" if min(cand)<6 else "m")]+=1
        prev[c]=cur
        if k=="b" and len(cur)>1:
            r["nn"]+=[min(math.hypot(x-x2,y-y2) for j,(x2,y2,_) in enumerate(cur) if j!=i) for i,(x,y,_) in enumerate(cur)]
    for o in d["objects"]:
        if o["type"]=="capture_zone": r["z"+{B:"B",R:"R"}.get(o["color"],"W")]+=1
print("min blue red blue-still% red-still% blueNN zones(B/R/W)")
for b,r in rows.items():
    n=r["n"]; nn=sorted(r["nn"]); med=nn[len(nn)//2] if nn else 0
    print("%3d %5.1f %4.1f %6.0f %8.0f %7.0f   %.1f/%.1f/%.1f"%(b,r["b"]/n,r["r"]/n,100*r["bs"]/max(r["bs"]+r["bm"],1),100*r["rs"]/max(r["rs"]+r["rm"],1),med,r["zB"]/n,r["zR"]/n,r["zW"]/n))
spots=[]
for d in L:
    t=d["t"]-t0; zs=[(o["x"]*M,o["y"]*M) for o in d["objects"] if o["type"]=="capture_zone"]
    for o in d["objects"]:
        if o["type"]!="ground_model" or o["icon"] in ("Player","SPAA") or o["color"] not in (B,R): continue
        x,y=o["x"]*M,o["y"]*M
        for s in spots:
            if s[4]==(o["icon"],o["color"]) and math.hypot(s[0]-x,s[1]-y)<10 and t-s[3]<=11: s[3]=t; break
        else: spots.append([x,y,t,t,(o["icon"],o["color"]),min([math.hypot(x-a,y-b) for a,b in zs] or [-1])])
lg=sorted([s for s in spots if s[3]-s[2]>=60],key=lambda s:s[2])
print(len(lg),"stands >=60s (no SPAA):")
for s in lg[:12]: print("  %s %-13s (%4.0f,%4.0f) from %4.0fs for %3.0fs zone %4.0fm"%("B" if s[4][1]==B else "R",s[4][0],s[0],s[1],s[2],s[3]-s[2],s[5]))
ev=[e.get("msg","") for d in L for e in d["hud"].get("events",[])+d["hud"].get("damage",[])]
ev=list(dict.fromkeys(ev)); print(len(ev),"kill-feed lines; mine:",sum("N_Dani destroyed" in e for e in ev),"| other:",[e[:60] for e in ev if "N_Dani destroyed" not in e][:6])

# ---- verdict: did the AI teams actually fight and keep moving?
import re as _re
_A=[json.loads(l) for l in open(sys.argv[1])]
_msgs=[m.get("msg","") for d in _A if isinstance(d.get("hud"),dict) for m in d["hud"].get("damage",[])]
_me=collections.Counter(x for m in _msgs for x in _re.findall(r"(\S+) \((?:Ask3lad|ask3lad_\w+)\)",m)).most_common(1)
_me=_me[0][0] if _me else None
_kills=[m for m in _msgs if " destroyed " in m or " shot down " in m]
_ai=[m for m in _kills if not (_me and _me in m)]
_S=[d for d in _A if isinstance(d.get("objects"),list) and d["objects"]]
_half=max([sum(1 for o in d["objects"] if o.get("color")=="#174DFF" and o.get("type")=="ground_model") for d in _S] or [0])*0.8 or 1
def _c(d):
    P=[(o["x"]*M,o["y"]*M) for o in d["objects"] if o.get("color")=="#174DFF" and o.get("type")=="ground_model"]
    return (sum(p[0] for p in P)/len(P),sum(p[1] for p in P)/len(P)) if len(P)>=_half else None
_t0=_S[0]["t"] if _S else 0
_late=[c for c in (_c(d) for d in _S if d["t"]-_t0>=360) if c]
_k=max(1,len(_late)//3); _avg=lambda C:(sum(c[0] for c in C)/len(C),sum(c[1] for c in C)/len(C))
_mv=math.dist(_avg(_late[:_k]),_avg(_late[-_k:])) if len(_late)>1 else 0  # first third vs last third
# the kill feed only lists kills involving the player: count your team's deaths as markers vanishing mid-field
# (lineup respawns refill the count, so the totals stay flat). 5+ vanishing at once = mission (re)start, skipped.
_dead=0; _pv=None
for d in _S:
    _B=[(o["x"]*M,o["y"]*M) for o in d["objects"] if o.get("color")=="#174DFF" and o.get("type")=="ground_model"]
    if _pv is not None:
        _g=[p for p in _pv if min((math.dist(b,p) for b in _B),default=999)>120]
        if len(_g)<5: _dead+=len(_g)
    _pv=_B
_ai=_ai or ["x"]*0
print("VERDICT  your AI team's deaths (from the map): %d (%s) | feed lines that aren't yours: %d of %d (the feed lists ONLY the player's kills - AI kills are in the game log: gamelog.py) | your team's centre moved %d m between minute 6 and the end (%s) | samples with units: %d of %d"%(
    _dead,"ok" if _dead>=3 else "LOW: little AI fighting",len(_ai),len(_kills),_mv,"ok" if _mv>=200 else "small - normal once both sides fight over fixed points",len(_S),len(_A)))
