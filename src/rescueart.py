"""Treatment props and the brief cartoon shock, in the patient's local frame."""
import math
from pajakrig import ease, mix


def recovery(t):
    import civicmoves
    return civicmoves.frame("rise", (t-6.85)/.9) if t < 7.8 else civicmoves.frame("stand", (t-7.8)/1.08)


def flash(j):
    return j.kind == "amb" and j.state == "treat" and .20 < j.zap_flash < .42


def draw(rl, sim, j, hands):
    p, t = j.target, j.work_t
    floor = getattr(p, "gz", None)
    if floor is None:
        floor = getattr(p, "az", None)
    if floor is None:
        floor = sim.w.ground_y(p.x, p.y)
    c, s = math.cos(p.h), math.sin(p.h)
    def pt(x, y, z):
        return p.x-c*x-s*z, floor+y, p.y-s*x+c*z
    def tube(a, b, r, color):
        if math.dist(a,b) > .001:
            rl.draw_cylinder_ex(rl.Vector3(*a), rl.Vector3(*b), r, r, 7, color)
    def ball(a, r, color):
        rl.draw_sphere(rl.Vector3(*a), r, color)
    def box(a, x, y, z, color):
        rl.draw_cube(rl.Vector3(*a), x, y, z, color)
    bone, dark = rl.Color(247,255,255,255), rl.Color(19,31,49,255)
    blue, aqua = rl.Color(50,148,255,255), rl.Color(89,255,235,255)
    gold, red = rl.Color(255,215,34,255), rl.Color(194,34,45,255)
    if not j.crew:
        return
    medic = j.crew[0]
    grip = hands.get(id(medic)) or [(medic.x, floor+.67, medic.y)]
    side = 1 if (medic.y-p.y)*c-(medic.x-p.x)*s > 0 else -1
    anchor = pt(-.58,.105,.59*side)
    anchor = anchor[0], sim.w.ground_y(anchor[0],anchor[2])+.105, anchor[2]
    deployed = ease(t,0,.92)-ease(t,7.3,1.3)
    case = mix(grip[0],anchor,deployed)
    x,y,z = case
    box(case,.4,.19,.3,red)
    box((x,y+.1,z),.38,.025,.27,dark)
    lid = (ease(t,.9,.6)-ease(t,6.85,.45))*1.36
    for i in range(10):
        d = .027*i
        box((x,y+.126+d*math.sin(lid),z-.135+d*math.cos(lid)),.405,.033,.031,red)
    if lid > .2:
        box((x-.04,y+.118,z),.235,.01,.155,dark)
        for i in range(16):
            beat = (i-int(t*14))%16
            dz = (.021,-.054,.035)[beat] if beat < 3 and t > 4.65 else 0
            box((x-.14+i*.013,y+.127,z+dz),.014,.009,.012,aqua)
        ball((x+.134,y+.138,z),.027,gold if t < 4.6 and int(t*9)%2 else aqua)
    pads = []
    for i, sign in enumerate((-1,1)):
        start = x+.1*sign,y+.12,z
        u = ease(t,1.5+i*.84,.78)-ease(t,5.55+i*.57,.66)
        if u <= 0:
            continue
        pad = mix(start, pt(.15+sign*.115,.33,sign*.134),u)
        pad = mix(pad,grip[i%len(grip)],math.sin(math.pi*u))
        prev = start
        for k in range(1,10):
            f = k/9
            a,b,d = mix(start,pad,f)
            q = a+.06*sign*math.sin(math.pi*f), max(floor+.035,b-.21*math.sin(math.pi*f)),d
            tube(prev,q,.009,dark)
            prev = q
        box(pad,.128,.029,.114,bone)
        ball((pad[0],pad[1]+.018,pad[2]),.023,red if i else blue)
        pads.append(pad)
    if flash(j):
        lift = .15*math.sin(math.pi*(j.zap_flash-.20)/.22)
        def sk(a,b):
            return pt(a,.24+lift*(1-abs(a)),b)
        ball(sk(.69,0),.167,bone)
        ball(sk(.58,0),.108,bone)
        for k in range(5):
            ball(pt(.585,.362+lift*.42,(k-2)*.026),.011,dark)
        tube(sk(-.16,0),sk(.55,0),.032,bone)
        for side in (-1,1):
            ball(pt(.71,.385+lift*.31,.063*side),.042,dark)
            tube(sk(.41,0),sk(.41,.21*side),.028,bone)
            tube(sk(.41,.21*side),sk(.12,.36*side),.026,bone)
            tube(sk(.12,.36*side),sk(-.13,.31*side),.022,bone)
            tube(sk(-.16,0),sk(-.23,.113*side),.044,bone)
            tube(sk(-.23,.113*side),sk(-.56,.16*side),.036,bone)
            tube(sk(-.56,.16*side),sk(-.89,.16*side),.026,bone)
            for i in range(5):
                x = .33-i*.077
                tube(sk(x,0),sk(x-.04,(.165-i*.012)*side),.016,bone)
            for a,b in ((-.89,.16),(-.56,.16),(.12,.36),(-.13,.31)):
                ball(sk(a,b*side),.043,bone)
    if j.zap_flash > 0 and len(pads) == 2:
        for i in range(7):
            a = i*math.tau/7
            prev = pads[i%2]
            end = pads[1] if i == 0 else pt(.8*math.cos(a),.41+.22*math.sin(i*17),.54*math.sin(a))
            for k in range(1,7):
                x,y,z = mix(pads[i%2],end,k/6)
                q = (x,y+.084*math.sin(k*17+i+t*84),z+.056*math.cos(i+k*7+t*120)) if k < 6 else end
                tube(prev,q,.017,blue)
                tube(prev,q,.009,bone)
                prev = q
    if 6.85 < t < 9:
        height = .57+.65*ease(t,6.85,.85)+.64*ease(t,7.8,1.08)
        for i in range(5):
            a = t*3+i*math.tau/5
            cx,cy,cz = pt(.65*(1-ease(t,6.85,.9))+.35*math.cos(a),height+.06*math.sin(a*2),.35*math.sin(a))
            for k in range(5):
                r = k*math.tau/5
                tube((cx,cy,cz),(cx+.067*math.sin(r),cy+.067*math.cos(r),cz),.014,gold)
