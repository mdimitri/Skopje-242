"""Only simple, slot-local values enter save files. A photograph is never required to open a jar."""
import copy
import uuid


def valid(data):
    if not isinstance(data, dict):
        return False
    jars = data.get("jars", [])
    gifts = data.get("gifts", {})
    if not isinstance(jars, list) or not isinstance(gifts, dict):
        return False
    for jar in jars:
        if not isinstance(jar, dict) or not isinstance(jar.get("id"), str):
            return False
        design = jar.get("design")
        if not isinstance(design, list) or len(design) not in (4,5):
            return False
        if not all(isinstance(s, str) and len(s) <= 32 for s in design[:2]):
            return False
        if not all(type(v) is int and 0 <= v < limit for v, limit in
                   [(design[2],208), (design[3],52), (design[4] if len(design)>4 else 0,10),
                    (jar.get('flakes',0),101), (jar.get('brown',0),101),
                    (jar.get('pits',0),31), (jar.get("quality"),101)]):
            return False
    return all(type(n) is int and n >= 0 for n in [data.get("spoiled",0),data.get("made",0),*gifts.values()])


def snapshot(data):
    return copy.deepcopy(data) if valid(data) else {}


def seal(data, design, quality, seed, hero, site):
    jar = dict(id=uuid.uuid4().hex, design=list(design), quality=quality, seed=seed, hero=hero, site=site)
    data.setdefault("jars", []).append(jar)
    data["made"] = data.get("made", 0)+1
    return jar


def use(data, ident, action, sim, site):
    jars = data.get("jars", [])
    for i, jar in enumerate(jars):
        if jar["id"] != ident:
            continue
        if action == "gift":
            gifts = data.setdefault("gifts", {})
            gifts[site] = gifts.get(site, 0)+1
            message = "Баба ја остави теглата за гости."
        elif action == "eat":
            if sim:
                sim.walker.health = min(100.,sim.walker.health+jar["quality"]*.25)
            if jar.get("brown",0)>=35:
                message = "Ех, загорел! И на лепчето се чувствува."
            elif jar.get("pits",0)>8 or jar.get("flakes",0)>20:
                message = "Крцкаат семки и лушпи! Другпат ќе чистиме заедно."
            else:
                message = "На здравје! Лебот го снема."
        elif action == "sell":
            amount = 30+jar["quality"]*3
            if sim:
                amount = sim.award(amount, *sim.focus()[:2], kind="ajvar", mission=True)
            message = f"Продадено на пазар за {amount} ден."
        else:
            raise ValueError(action)
        jars.pop(i)
        return message
    return ""
