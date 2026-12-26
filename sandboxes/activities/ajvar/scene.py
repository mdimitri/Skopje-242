"""Close-up ajvar workbench. Input, presentation and stage transitions."""
import math
import pyray as rl
import font

from sandboxes.runtime.manager import box, text, INK, MILK, GOLD, PAPER, RED, GREEN
from .batch import Batch, COUNT, STAGES, STRIPS
from . import art, shelf
from .sounds import Sounds

X, Y = 40, 119
CREAM = (244, 224, 184, 255)
DARK = (29, 22, 21, 255)
WOOD = (149, 76, 35, 255)
IRON = (67, 74, 74, 255)
key = rl.is_key_pressed


def line(a, b, width, colour):
    rl.draw_line_ex(a,b,width,colour)


def disc(x,y,r,c):
    rl.draw_circle_v((x,y),r,c)


def bar(y, label, value, low, high, unit="%"):
    text(label,895,y,18,INK,True,226)
    text(f"{round(value*100)}{unit}",1164,y,18,RED,True)
    box(895,y+30,318,13,(194,170,133,255))
    box(895+318*low,y+30,318*(high-low),13,GREEN)
    x = 895+318*min(1,max(0,value))
    line((x,y+24),(x,y+49),5,INK)


def paragraph(msg, y, color=INK):
    for row in font.wrap(msg,18,322):
        text(row,895,y,18,color)
        y += 24


class Scene:
    def __init__(self, sim, data, site, seed):
        self.sim, self.data, self.site = sim, data, site
        self.qc = sim is None
        self.kitchen = art.Kitchen()
        self.sounds = Sounds()
        self.time = self.rotation = 0.
        self.confirm = self.debug = self.guide = False
        self.speed = 1.
        self.index = -1
        self.restart(seed,0)
        if data.get("gifts",{}).get(site):
            self.say("Баба", "Уште зборуваат за твојата тегла. Пак ќе правиме?")
        elif data.get("spoiled"):
            self.say("Баба","Денес јас го чувам маслото. Знам што беше лани!")

    def restart(self, seed, stage):
        self.stage = stage
        self.batch = Batch.fixture(seed,stage)
        self.design = ["Домашен ајвар", "Од нашето маало", (seed*7)%200, 0]
        self.roll = [0.]*COUNT
        self.focus = self.lift = -1
        self.last = self.drag = None
        self.rotation = self.elapsed = self.flip = 0.
        self.confirm = self.guide = False
        self.say("Баба","Не ги оставај на една страна. Јас те гледам!")
        self.started = stage > 0
        if stage:
            self.say("Проба","Почни од оваа фаза. F7 менува тура, F8 ги покажува мерењата.")

    def close(self):
        self.sounds.close()
        self.kitchen.close()

    def say(self, who, msg):
        self.who, self.msg = who, msg

    def go(self, stage, msg):
        self.sounds.play("jar" if stage==6 else "turn")
        self.stage = stage
        self.last = self.drag = None
        self.focus = -1
        self.elapsed = 0.
        self.say("Баба" if stage%2 else "Тетка",msg)

    def photograph(self, jar):
        folder = art.ROOT/"ajvari"/("qc" if self.qc else "user")
        rl.end_mode_2d()
        try:
            self.kitchen.export(self,folder/(jar["id"]+".png"))
            return True
        except OSError:
            return False
        finally:
            rl.begin_mode_2d(self.camera)

    def show_jar(self, n):
        jars = self.data.get("jars",[])
        if jars:
            self.index = n%len(jars)
            self.design = list(jars[self.index]["design"])
            self.rotation = 0.
            self.batch.fill = .95
        self.go(6,"Земи леб, да пробаме!" if jars else "Оставата е празна. Ајде од почеток.")

    def frame(self, u, dt):
        self.camera = u.camera
        self.time += dt
        if key(rl.KEY_ESCAPE):
            if self.focus >= 0:
                self.focus = -1
            elif self.stage==6 or not self.started or self.batch.ruined:
                return False
            else:
                self.confirm = not self.confirm
        if self.qc:
            for i in range(6):
                if key(rl.KEY_F1+i):
                    self.restart(self.batch.seed,i)
            if key(rl.KEY_F7):
                self.restart(self.batch.seed+1,0)
            if key(rl.KEY_F8):
                self.debug = not self.debug
            if self.debug:
                if key(rl.KEY_F9):
                    self.speed = {1.:.25,.25:2.,2.:1.}[self.speed]
                if key(rl.KEY_F10):
                    self.restart(self.batch.seed,self.stage if self.stage<6 else 0)
                dt *= self.speed
            else:
                self.speed = 1.
        if self.confirm:
            text("Да ја оставиш турата?",640,245,48,PAPER,"cond",0,True)
            text("Незавршениот ајвар ќе се изгуби. Теглите во оставата остануваат.",640,322,21,PAPER,False,0,True)
            if u.button(379,408,245,54,"Продолжи") or key(rl.KEY_N):
                self.confirm = False
            return not (u.button(648,408,245,54,"Излези",RED) or key(rl.KEY_Y))
        self.elapsed += dt
        step = self.stage
        rl.draw_rectangle_gradient_v(0,0,1280,720,(33,60,48,255),DARK)
        text("АЈВАР",40,16,51,GOLD,"cond")
        text("СКОПЈЕ   /   242",42,78,14,PAPER,True)
        for i,name in enumerate(STAGES):
            x = 212+i*147
            text(f"{i+1:02}",x,24,16,GOLD if i==step else CREAM,True)
            text(name,x,49,21,MILK if i==step else CREAM,i==step)
            line((x,88),(x+131,88),5 if i==step else 2,GOLD if i==step else IRON)
        box(865,119,380,500,PAPER)
        line((880,123),(1230,123),7,GOLD)
        text(STAGES[step],895,144,36,RED,"cond")
        b = self.batch
        if step >= 5 and u.down and u.hit(X,Y,800,500):
            self.rotation += rl.get_mouse_delta().x/(u.scale*165)
        if self.focus < 0 and step >= 5:
            self.rotation += 2*dt*(rl.is_key_down(rl.KEY_D)-rl.is_key_down(rl.KEY_A))
        self.flip = max(0., self.flip-12*dt)
        self.kitchen.draw(self,(X,Y,800,500))
        if b.ruined:
            box(137,292,606,156,DARK)
            text(b.ruined,440,312,34,GOLD,True,570,True)
            text("Оваа тура не се поправа.",440,378,23,MILK,False,0,True)
            paragraph("Следниот пат мешај почесто и проверувај ја густината пред секое долевање.",212)
            if u.button(895,523,318,60,"Нова тура",RED):
                self.restart(b.seed+1,0)
        else:
            handler = (self.roast,self.peel,self.grind,self.cook,self.pour,self.editor,self.pantry)[step]
            if handler(u,dt) is False:
                return False
        box(40,638,800,54,INK)
        text(self.who,56,653,20,GOLD,True,100)
        text(self.msg,163,653,19,PAPER,False,655)
        text("Esc   Назад",1120,655,17,PAPER,True)
        text("QC    F1–F8" if self.qc else "Домашна зимница",870,655,17,GOLD,True,228)
        if self.debug:
            text(f"F9   ×{self.speed:g}     F10   Повтори",865,690,14,GOLD)
            box(40,119,800,36,DARK)
            text(f"QC   seed {b.seed}    {rl.get_fps()} FPS    x {u.x-X:.0f}   y {u.y-Y:.0f}    "
                 f"{self.elapsed:.1f} s    {b.temp:.1f} °C    {b.consistency:.3f}    Q {b.quality}",
                 55,127,17,GOLD,True,765)
        return True

    def roast(self,u,dt):
        b = self.batch
        if not self.started:
            paragraph("Пет пиперки, пет жешки места. Лев клик за вртење, десен за проверка. Кога двете страни се во зелено, со Space тргни ја пиперката.",206)
            text("Без наплата   /   5 пиперки",895,352,19,GREEN,True)
            if u.button(895,421,318,57,"Запали го шпоретот",RED) or key(rl.KEY_ENTER):
                self.started = True
                self.elapsed = 0.
            if u.button(895,500,318,57,f"Остава   ({len(self.data.get('jars',[]))})"):
                self.show_jar(-1)
            return
        paragraph("Лев клик за вртење, десен за проверка. Со тркалцето или Space тргни ја готовата пиперка. Држи H за мерачот.",200)
        i = int((u.x-X-25)//150) if Y+38<u.y<Y+451 else -1
        if not 0<=i<COUNT or b.off[i]:
            i = -1
        self.lift = i if rl.is_mouse_button_down(1) else -1
        b.roast(dt,self.lift)
        if self.elapsed-dt < 6 <= self.elapsed and not any(b.off):
            self.say("Тетка","Уште малку чад! Да замириса до седми кат.")
        if not all(b.off):
            self.sounds.play("fire")
        if i>=0:
            if u.click:
                self.sounds.play("turn",.85+i*.07)
                b.side[i] ^= 1
                self.roll[i] = math.pi
                if b.heat[i][1-b.side[i]] > 1.22:
                    self.say("Тетка","Малку чад реков, не цел Аеродром да го зачадиш!")
            if key(rl.KEY_SPACE) or rl.get_mouse_wheel_move():
                if not b.take(i):
                    self.say("Баба","Жива е внатре! Провери ги двете страни.")
                else:
                    self.say("Тетка","На страна со неа, да не ни изгори.")
            if rl.is_key_down(rl.KEY_H) or self.lift==i:
                bar(361,"На плотната",b.heat[i][b.side[i]]/1.6,.5,.65)
                bar(428,"Одозгора",b.heat[i][1-b.side[i]]/1.6,.5,.65)
            else:
                text("Десен клик за проверка",895,381,21,RED,True)
            # Hinged tongs close around the pepper as the player lifts it.
            mx,my = u.x,min(u.y,Y+353)
            gap = 17 if self.lift==i else 31
            for sign in (-1,1):
                a = (mx+sign*gap,my)
                end = (mx+28,my+99)
                line(a,end,10,IRON)
                line((a[0]-2,my),end,3,MILK)
                disc(*a,8,CREAM)
            line(end,(mx+43,my+136),16,WOOD)
            disc(*end,6,GOLD)
        else:
            text("Покажи кон пиперка",895,381,21,RED,True)
        for j in range(COUNT):
            cx = X+100+150*j
            self.roll[j] = math.pi if self.lift==j else max(0.,self.roll[j]-dt*13)
            if not b.off[j]:
                hot = b.heat[j][b.side[j]]
                for k in range(min(9,int(hot*9))):
                    life = (self.time*.56+k*.123+j*.21)%1
                    disc(cx+21*math.sin(5*life+j)+life*58, Y+188-life*183,
                         5+22*life,(250,235,214,int((1-life)*min(85,hot*55))))
            box(cx-49,566,98,36,GREEN if b.off[j] else GOLD if i==j else INK)
            text("Готова" if b.off[j] else str(j+1),cx,574,17,INK if i==j else PAPER,True,0,True)
        if u.button(895,519,318,58,f"Излупи   {sum(b.off)} / 5",GREEN,all(b.off)):
            self.go(1,"Семките извади ги. Не ми прави ајвар со крцки!")

    def peel(self,u,dt):
        b = self.batch
        paragraph("Влечи преку лушпата. Со десен клик сврти ја. Извади ги семките со клик. Држи H за пропуштени места.",200)
        self.guide = rl.is_key_down(rl.KEY_H)
        if rl.is_mouse_button_pressed(1) or u.button(895,446,318,48,"Сврти   /   страна "+str(b.face+1),INK):
            b.face ^= 1
            self.flip = math.pi
            self.sounds.play("turn",1.3)
            self.drag = None
        bar(365,"Излупено",b.clean,.9,1.)
        text(f"Пиперка {b.pepper+1} од 5",895,321,21,GREEN,True)
        if u.down and u.hit(295,168,287,408):
            if self.drag is not None and math.dist(self.drag,(u.x,u.y))>3:
                for k in range(STRIPS):
                    top = 168+k*408/STRIPS
                    if min(self.drag[1],u.y)<top+34 and max(self.drag[1],u.y)>=top:
                        b.peel(k)
            self.drag = (u.x,u.y)
            for finger in range(4):
                tip = (u.x+finger*14,u.y+finger*8)
                line(tip,(tip[0]+34,tip[1]+60),18,(220,144,95,255))
                disc(*tip,10,(239,172,119,255))
                disc(tip[0]+1,tip[1]+1,6,(255,204,165,255))
            rl.draw_ellipse(int(u.x+56),int(u.y+78),42,39,(220,144,95,255))
            for k in range(round(10*b.clean)):
                disc(u.x+10*math.cos(k*2),u.y+9*math.sin(k*2),3,DARK)
        else:
            self.drag = None
        for k in range(3):
            if b.seeds & (1<<k):
                x,y = 384+57*k, 261+36*(k%2)
                disc(x,y,15,WOOD)
                disc(x,y-2,13,GOLD)
                disc(x-2,y-4,9,PAPER)
                if u.click and math.hypot(u.x-x,u.y-y)<21:
                    b.seeds ^= 1<<k
        for k in range(round(b.clean*18)):
            line((177+9*math.sin(k),245+11*k),(233+18*math.cos(k),251+11*k),7,RED if k%3 else DARK)
        ready = not b.seeds and b.clean>=.9
        if b.clean>=.9 and b.seeds:
            self.say("Баба","Уште семките! Кликни на жолтите зрна.")
        elif b.clean>=.45 and b.clean<.9 and not b.face:
            self.say("Тетка","Ѕирни и од другата страна. Држи H за лушпите.")
        if u.button(895,521,318,55,"Во мелница" if b.pepper==4 else "Следна пиперка",GREEN,ready):
            self.flip = 0.
            self.say("Тетка","Чисти прсти? Е, сега пробај да го кренеш телефонот!")
            if b.advance_pepper():
                self.go(2,"Врти рамномерно. И мене да ми оставиш малку!")

    def circle(self,u,cx,cy,inner,outer,grind):
        x,y = u.x-cx,u.y-cy
        if not u.down or not inner<math.hypot(x,y)<outer:
            self.last = None
            return
        a = math.atan2(y,x)
        if self.last is not None:
            delta = math.remainder(a-self.last,math.tau)
            if abs(delta)<1.4:
                self.batch.sweep(delta,grind)
        self.last = a
        self.batch.angle = a

    def grind(self,u,dt):
        b = self.batch
        paragraph("Повлечи ги пиперките од штицата во инката. Заврти ја рачката по еден цел круг за секоја пиперка.",203)
        box(91,162,165,406,CREAM)
        for i in range(b.fed,COUNT):
            y = 206+78*i
            line((127,y-9),(212,y+12),35,RED)
            disc(128,y-9,19,RED)
            line((129,y-17),(201,y),6,(235,83,27,255))
            if u.click and u.hit(96,y-35,151,72):
                self.drag = i
        box(334,300,362,105,IRON)
        for i in range(26):
            v = int(74+115*math.exp(-((i-7)/4)**2)-36*math.exp(-((i-21)/5)**2))
            rl.draw_rectangle(347,300+4*i,340,4,(v,v+6,v+5,255))
        for x in (458,474,626,642):
            line((x,297),(x,410),10,DARK)
            line((x-2,297),(x-2,410),4,CREAM)
        box(364,398,41,131,IRON)
        box(330,516,126,27,DARK)
        for a,w,c in [(407,93,IRON),(404,76,PAPER),(402,70,IRON)]:
            disc(a,356,w,c)
        for k in range(16):
            disc(402+53*math.cos(k*.393),356+53*math.sin(k*.393),6,DARK)
        rl.draw_triangle((317,190),(374,296),(458,296),IRON)
        rl.draw_triangle((317,190),(458,296),(501,190),IRON)
        for k in range(36):
            dx = k*1.52
            v = int(121+49*math.sin(k*.12))
            line((317+dx,190),(374+dx*.44,296),2,(v,v+4,v+3,255))
        rl.draw_ellipse(409,190,101,26,MILK)
        rl.draw_ellipse(409,190,91,20,RED if b.fed>b.turns else DARK)
        rl.draw_ellipse(490,535,114,42,CREAM)
        for j in range(int(b.turns*25)):
            disc(490+math.cos(j*2.4)*math.sqrt(j)*8,537+math.sin(j*2.4)*math.sqrt(j)*2-j*.18,9,RED if j%3 else (207,58,14,255))
        if self.last is not None and b.turns<b.fed:
            for j in range(8):
                f = (self.time*2+j/8)%1
                disc(402+35*math.sin(j*6.8)+60*f,397+113*f,6,RED if j%2 else (225,85,35,255))
        if self.drag is not None:
            if u.down:
                line((u.x-35,u.y),(u.x+35,u.y+22),30,RED)
            else:
                if u.hit(304,142,210,120):
                    b.fed += 1
                self.drag = None
        elif b.fed>b.turns:
            before = int(b.turns*4)
            self.circle(u,660,350,48,175,True)
            if int(b.turns*4)!=before:
                self.sounds.play("grind",.85+.08*b.fed)
        x,y = 660+121*math.cos(b.angle),350+121*math.sin(b.angle)
        rl.draw_circle_lines(660,350,121,GOLD)
        line((660,350),(x,y),22,CREAM)
        disc(660,350,24,IRON)
        disc(x,y,28,DARK)
        disc(x,y,22,GOLD)
        text(f"Во инка   {b.fed} / 5",895,339,21,GREEN,True)
        bar(402,"Сомелено",b.turns/5,.98,1)
        if u.button(895,523,318,57,"Стави во тенџере",GREEN,b.turns>=5):
            self.go(3,"Стави дрво, не цела шума. Огнот доцни!")

    def cook(self,u,dt):
        b = self.batch
        paragraph("Мешај во круг. Додавај по едно дрво. Држи го шишето за масло. Држи ги двете стрелки во зелено.",197)
        if u.button(895,309,151,52,"+ Дрво",RED) or (u.click and u.hit(68,443,118,146)):
            b.fuel += 4.5
            self.sounds.play("turn",.6)
        if b.fuel:
            self.sounds.play("fire",.8)
        if u.button(1057,309,156,52,"Масло",GREEN):
            self.sounds.play("pour",1.3)
        self.circle(u,440,369,29,216,False)
        b.cook(dt,u.down and u.hit(1057,309,156,52))
        for i in range(2):
            box(173+452*i,339,82,60,IRON)
            box(186+452*i,352,55,34,DARK)
        x,y = 440+128*math.cos(b.angle),369+128*math.sin(b.angle)
        line((x+7,y+7),(739,535),32,(47,22,10,110))
        line((x,y),(733,529),23,WOOD)
        line((x,y-6),(733,524),6,GOLD)
        disc(x,y,37,WOOD)
        disc(x,y,28,(94,40,18,255))
        disc(x,y+9,21,RED)
        for k in range(4):
            line((74,566-17*k),(169,565-17*k),17,WOOD)
            disc(168,565-17*k,8,CREAM)
        text(f"Оган  {b.fuel:.1f} с",71,465,17,PAPER,True,128)
        bar(379,"Температура",b.temp/100,.58,.82," °C")
        bar(442,"Густина",b.consistency,.39,.73)
        bar(505,"Сварено",b.cooked,.97,1)
        if not b.stir and b.temp>57:
            self.say("Баба","Мешај! Ќе фати на дното!")
        elif b.temp>82:
            self.say("Тетка","Не ставај веќе дрва, нека стивне!")
        elif b.consistency>.73:
            self.say("Баба","Без масло! Мешај на тивко да се сврзе.")
        elif b.consistency>.67:
            self.say("Баба","Доста масло, уште малку и чорба ќе биде!")
        elif b.stir:
            self.say("Тетка","Измешај убаво, да остане патека по лажицата.")
        text(f"Загорување  {min(100,round(b.burn*20))}%",895,571,16,RED,True)
        if b.ruined:
            self.data["spoiled"] = self.data.get("spoiled",0)+1
        elif b.cooked>=1:
            self.go(4,"До вратот, а не до капачето!")

    def pour(self,u,dt):
        b = self.batch
        paragraph("Намести ја црпалката над отворот и држи лев клик. Цели на 95%. Ако претече, ќе изгубиш поени.",208)
        x = max(120,min(u.x,755))
        flowing = u.down and u.hit(X,Y,800,500)
        if flowing:
            if u.click:
                self.sounds.play("pour")
            inside = abs(x-440)<124
            b.pour(dt,inside and b.fill<1)
            line((x,155),(x,544-335*b.fill if inside else 572),15,RED)
        line((x,155),(min(825,x+138),128),13,IRON)
        rl.draw_ellipse(int(x),154,48,23,CREAM)
        rl.draw_ellipse(int(x),150,42,18,RED)
        if b.spill:
            rl.draw_ellipse(667,565,100*b.spill,38*b.spill,RED)
        bar(353,"Наполнето",b.fill,.9,.98)
        text(f"Истурено  {round(b.spill*100)}%",895,436,19,RED)
        if u.button(895,523,318,57,"Затвори ја теглата",GREEN,b.fill>=.9):
            self.go(5,"А сега потпиши ја. Да се знае кој ја направи!")

    def editor(self,u,dt):
        b = self.batch
        if u.click:
            self.focus = -1
        for i in range(2):
            y = 202+i*55
            if u.click and u.hit(895,y,318,47):
                self.focus = i
            box(895,y,318,47,MILK if self.focus!=i else GOLD)
            text(self.design[i]+("|" if self.focus==i else ""),905,y+12,20,INK,True,300)
        if self.focus>=0:
            i = self.focus
            if key(rl.KEY_BACKSPACE) or rl.is_key_pressed_repeat(rl.KEY_BACKSPACE):
                self.design[i] = self.design[i][:-1]
            if key(rl.KEY_DELETE):
                self.design[i] = ""
            while (c:=rl.get_char_pressed()):
                if (32<=c<127 or 1024<=c<1280) and len(self.design[i])<30:
                    self.design[i] += chr(c)
            if key(rl.KEY_ENTER):
                self.focus = -1
        for row,(name,count) in enumerate((("Амблем",200),("Фонт",3))):
            y = 320+row*55
            step = int(u.button(1156,y,57,44,"+"))-int(u.button(895,y,57,44,"–"))
            if u.hit(895,y,318,48):
                step += int(rl.get_mouse_wheel_move())
            self.design[row+2] = (self.design[row+2]+step)%count
            text(f"{name} {self.design[row+2]+1}/{count}",1054,y+12,18,INK,True,192,True)
        for i,colors in enumerate(art.PALETTES):
            x = 912+31*i
            if u.click and u.hit(x-14,431,29,33):
                self.design[2] = i*20+self.design[2]%20
            disc(x,447,14 if i==self.design[2]//20 else 12,INK)
            disc(x,447,10,rl.get_color(int(colors[0][1:]+"ff",16)))
        text("Влечи за вртење   /   Del за бришење",895,479,16,INK,False,317)
        if u.button(895,522,318,58,"Зачувај ја теглата",RED,bool(self.design[0].strip())):
            jar = shelf.seal(self.data,self.design,b.quality,b.seed,getattr(self.sim,"lik",0),self.site)
            self.rotation = 0.
            ok = self.photograph(jar)
            self.show_jar(-1)
            self.say("Тетка","Теглата и фотографијата се зачувани." if ok else "Теглата е во остава. Фотографијата не се зачува.")

    def pantry(self,u,dt):
        jars = self.data.get("jars",[])
        if jars:
            jar = jars[self.index]
            text(f"Квалитет   {jar['quality']} / 100",895,198,21,RED,True)
            for x,sign in [(895,-1),(1156,1)]:
                if u.button(x,242,57,42,"←" if sign<0 else "→"):
                    self.show_jar(self.index+sign)
                    return
            text(f"{self.index+1} / {len(jars)}",1054,250,20,INK,True,180,True)
            for i,(act,label) in enumerate([("eat","Касни"),("gift","Подари ѝ на баба"),("sell","Продади на пазар")]):
                if u.button(895,303+i*51,318,44,label):
                    msg = shelf.use(self.data,jar["id"],act,self.sim,self.site)
                    self.show_jar(self.index)
                    self.say("Баба",msg)
                    return
        else:
            box(190,245,500,248,DARK)
            text("Нема тегли",440,333,39,GOLD,True,0,True)
        if u.button(895,480,318,46,"Нова тура",RED):
            self.restart(self.batch.seed+1,0)
        if u.button(895,540,318,46,"Назад",INK):
            return False
