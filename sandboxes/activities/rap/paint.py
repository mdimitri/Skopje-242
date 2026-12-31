"""Original courtyard stencils. Draw once when a new crew takes the floor."""
import math
import random

import pyray as r


def paint(hood, target):
    rng=random.Random(hood+242)
    ink=(27,18,42,255)
    white=(255,240,201,255)
    hot, cold=(((255,94,58,255),(39,206,209,255)),((238,60,131,255),(255,197,49,255)),
               ((168,228,44,255),(112,69,199,255)),((255,154,33,255),(38,159,236,255)))[hood%4]
    r.begin_texture_mode(target)
    r.clear_background(r.BLANK)

    def disc(x,y,radius,c):
        r.draw_circle(x,y,radius,c)

    def stroke(points,width,c):
        for a,b in zip(points,points[1:]):
            r.draw_line_ex(a,b,width,c)
        for x,y in points:
            disc(x,y,width/2,c)

    def line(points,w=15,c=white):
        stroke(points,w+21,ink)
        stroke(points,w,c)

    def orbit(x,y,radius,color):
        disc(x,y,radius+17,ink)
        disc(x,y,radius,color)

    def ray(t,length):
        return round(384+length*math.cos(t)),round(384+length*math.sin(t))

    # Spray cloud, angular highlights and a crooked crown.
    for i in range(1200):
        x,y=ray(rng.uniform(0,math.tau),rng.gauss(274,50))
        disc(x,y,rng.choice((1,2,3,7,12)),rng.choice((cold,hot,ink)))
    for i in range(19):
        t=i*math.tau/19
        line([ray(t,190),ray(t+.15,rng.randint(268,353)),ray(t+.26,205)],24,hot if i%2 else cold)
    orbit(384,384,252,white)
    disc(384,384,231,ink)
    for i in range(20):
        x=rng.randint(190,570)
        stroke([(x,475),(x,rng.randint(580,739))],rng.randint(4,16),ink)
    if hood==0:  # backboard, ball, seams
        orbit(384,384,181,hot)
        for s in (-1,1):
            stroke([(384+125*s,254),(384+80*s,319),(384+75*s,426),(384+126*s,511)],17,ink)
        stroke([(384,204),(384,565)],17,ink)
        stroke([(208,413),(384,354),(560,353)],18,ink)
    elif hood==1:  # open index book
        for s in (-1,1):
            for y in range(271,480,9):
                stroke([(384,y+53),(384+s*82,y),(384+s*177,y-8)],14,white)
            for y in range(305,419,40):
                stroke([(384+s*42,y+32),(384+s*148,y)],13,cold)
    elif hood==2:  # bazaar clock
        orbit(384,384,180,hot)
        for i in range(12):
            stroke([ray(i*math.pi/6,135),ray(i*math.pi/6,157)],18,ink)
        line([(312,295),(384,384),(487,320)],24)
        disc(384,384,24,ink)
    elif hood==3:  # steel gear with bolt
        for i in range(10):
            stroke([ray(i*math.pi/5,110),ray(i*math.pi/5,170)],55,cold)
        disc(384,384,146,cold)
        disc(384,384,109,ink)
        line([(442,205),(323,392),(437,367),(323,553)],38,hot)
    elif hood in (4,5):  # fizz bottle or espresso
        if hood==4:
            stroke([(384,238),(384,447)],83,cold)
            stroke([(384,363),(384,508)],157,cold)
            line([(340,225),(428,225)],23,hot)
            for x,y in ((259,258),(505,312),(485,245)):
                orbit(x,y,21,white)
        else:
            orbit(519,407,58,white)
            disc(519,407,31,ink)
            for x in (296,381,462):
                stroke([(x,314),(x-22,269),(x+18,222)],21,cold)
            stroke([(307,404),(449,404)],151,white)
            line([(230,520),(526,520)],26,hot)
        stroke([(334,398),(351,427),(411,427),(429,398)],15,ink)
    elif hood==6:  # last bus
        for y in (304,396,437):
            stroke([(301,y),(467,y)],125,hot)
        for x in (319,449):
            stroke([(x,287),(x,350)],98,ink)
            disc(x,444,29,white)
            stroke([(x,520),(x,541)],44,cold)
        stroke([(253,307),(517,260)],11,white)
    elif hood==7:  # electric guitar
        orbit(311,445,114,hot)
        orbit(369,375,83,hot)
        line([(327,438),(513,228)],43,cold)
        stroke([(282,432),(339,481)],20,ink)
        for i in range(3):
            stroke([(454+23*i,238-17*i),(521+23*i,302-17*i)],16,white)
    elif hood==8:  # arches and waves
        for x in (272,384,496):
            disc(x,408,82,white)
            disc(x,410,51,ink)
        line([(207,306),(561,306)],39,hot)
        for y in (443,501):
            line([(222+i*54,y-27*(i%2)) for i in range(7)],20,cold)
    elif hood==9:  # fox
        for s in (-1,1):
            stroke([(384,493),(384+s*131,289),(384+s*148,422),(384,516)],74,hot)
            stroke([(384+s*138,421),(384+s*43,497)],52,white)
            stroke([(384+s*50,392),(384+s*100,350)],19,ink)
        disc(384,510,37,ink)
    elif hood==10:  # tape
        for y in range(283,491,18):
            stroke([(237,y),(531,y)],53,cold)
        stroke([(275,365),(493,365)],128,white)
        for x in (290,478):
            orbit(x,365,31,hot)
            disc(x,365,12,ink)
        line([(303,485),(467,485)],20)
    elif hood==11:  # bike
        for x in (260,505):
            orbit(x,443,86,cold)
            disc(x,443,66,ink)
        line([(260,443),(365,443),(469,323),(319,323),(260,443)],15,hot)
        line([(365,443),(305,280),(274,280)],18)
        line([(505,443),(445,256),(501,256)],18)
    elif hood==13:  # camera
        for y in range(336,494,19):
            stroke([(246,y),(442,y)],33,hot)
        for x in (296,405):
            orbit(x,267,49,cold)
            disc(x,267,18,ink)
        line([(477,389),(540,352),(540,472),(477,435),(477,389)],27)
    elif hood==14:  # high top
        line([(250,259),(354,259),(366,354),(527,426),(545,482),(243,482),(250,259)],34,hot)
        for j in range(4):
            line([(307+j*33,357+j*15),(347+j*33,308+j*15)],14,cold)
        line([(251,449),(538,449)],18)
    elif hood==15:  # radio wave
        for i in range(13):
            h=34+int(117*abs(math.sin(i*1.17)))
            line([(216+28*i,384-h),(216+28*i,384+h)],14,hot if i%2 else cold)
    elif hood==16:  # scissors
        for sign in (-1,1):
            line([(384+sign*74,456),(384-sign*139,236)],28,white)
            orbit(384+sign*84,489,54,hot)
            disc(384+sign*84,489,31,ink)
        disc(384,382,14,cold)
    elif hood==17:
        for i in range(16):
            line([ray(i*math.pi/8,156),ray(i*math.pi/8,189)],33,cold)
        orbit(384,384,145,hot)
        disc(384,384,104,ink)
        line([(313,413),(385,317),(456,413),(313,413)],19)
    else:  # hot pepper
        for i in range(104):
            disc(446-i*i//48,335+i*2,99-i*.9,hot)
        line([(448,247),(423,195),(357,213)],32,cold)
        stroke([(380,314),(366,371)],20,white)
    line([(250,166),(216,66),(311,130),(358,42),(379,136),(484,82),(451,160),(250,166)],19,hot)
    for x,y in ((131,367),(609,546),(552,174)):
        stroke([(x-32,y),(x+32,y)],12,white)
        stroke([(x,y-38),(x,y+38)],12,white)
    r.end_texture_mode()
