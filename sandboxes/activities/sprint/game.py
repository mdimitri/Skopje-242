"""Спринт 242 • sandbox entry and dashboard."""
import math
import pyray as rl

from sandboxes.runtime.manager import text, box, MILK
from .race import Race, FLEET, TRUCKS, opponents, LIMIT, DISTANCE, record_key
from .hill import grade
from .sound import Sound
from .strip import Strip

INK = (11, 18, 30, 246)
SLATE = (41, 54, 72, 255)
MIST = (186, 204, 221, 255)
MINT = (86, 243, 181, 255)
AMBER = (255, 195, 67, 255)
RED = (255, 99, 77, 255)
CYAN = (95, 205, 255, 255)
MODELS = {0:"Југо", 5:"Такси", 1:"Голф двојка", 4:"Мерцедес 190", **{k:v.name for k,v in TRUCKS.items()}}
LAUNCHES = {"clean": "Чист старт", "spin": "Пролизгување", "slow": "Бавен старт"}
EVENTS = {"clean": "ТОЧНО!", "early": "ПРЕРАНО", "late": "ДОЦНА",
          "charge": "ДВЕ ТОЧНИ ПРОМЕНИ",
          "boost": "ТУРБО!", "wait": "ПРВО ВО ВТОРА", "clutch": "ПОЧЕКАЈ ДА СМЕНИ",
          "slow": "БАВЕН СТАРТ", "spin": "ПРОЛИЗГУВАЊЕ"}


def label(s, x, y, size, color=MILK, width=0):
    text(s, x, y, size, color, "cond" if size>=24 else True, width, True)


def seconds(value):
    return f"{value:.3f} с".replace(".", ",")


class Scene:
    BACK = "Избери противник"

    def __init__(self, sim, shelf, site, seed):
        self.data = shelf
        self.strip = Strip()
        self.audio = None
        self.dusk = sim is None or not 6 <= sim.clock.hour < 18
        self.side = False
        self.truck = 0
        self.index = 0
        self.back()

    def prepare(self, volume):
        self.audio = Sound(volume)

    def back(self):
        if self.audio:
            self.audio.stop()
        self.kind = FLEET[self.truck]
        self.rivals = opponents(self.kind)
        self.race = Race(self.rivals[self.index], self.kind)
        self.answer = 0.
        self.lobby = True
        self.help = self.best = False
        self.saved = ""

    def close(self):
        if self.audio:
            self.audio.close()
        self.strip.close()

    def step(self, dt):
        a = self.race
        p = a.player
        gas = rl.is_key_down(rl.KEY_W) or rl.is_key_down(rl.KEY_UP)
        old, gear, used = a.time, p.gear, p.used
        a.advance(dt, gas, rl.is_key_pressed(rl.KEY_SPACE),
                  rl.is_key_pressed(rl.KEY_LEFT_SHIFT) or rl.is_key_pressed(rl.KEY_RIGHT_SHIFT))
        if a.done:
            self.best = a.record(self.data)
            self.audio.stop()
            self.audio.cue("win" if a.won else "loss")
            return
        if old<0 and math.floor(old)!=math.floor(a.time):
            self.audio.cue("go" if a.time>=0 else "ready")
            if p.spin:
                self.audio.cue("spin")
        if gear!=p.gear:
            self.audio.cue("air" if self.kind else "shift")
        if not used and p.used:
            self.audio.cue("boost")
        self.audio.mix(a, gas)

    def frame(self, ui, dt):
        key = rl.is_key_pressed
        if key(rl.KEY_ESCAPE):
            if self.help:
                self.help = False
            elif self.lobby or self.race.done:
                return False
            else:
                self.audio.stop()
                return "pause"
        elif key(rl.KEY_H):
            self.help = not self.help
            self.audio.stop()
        if key(rl.KEY_L):
            self.dusk = not self.dusk
        if key(rl.KEY_O):
            self.strip.resize(not self.strip.low)
        if not self.help:
            if key(rl.KEY_C):
                self.side = not self.side
            if self.lobby or self.race.done:
                delta = (key(rl.KEY_D) or key(rl.KEY_RIGHT))-(key(rl.KEY_A) or key(rl.KEY_LEFT))
                swap = key(rl.KEY_E)-key(rl.KEY_Q)
                if delta or swap:
                    self.truck = (self.truck+swap)%len(FLEET)
                    self.index = (self.index+delta)%len(self.rivals)
                    self.back()
                elif key(rl.KEY_ENTER) or (self.lobby and ui.click and ui.hit(993, 555, 230, 60)):
                    self.back()
                    self.lobby = False
                    self.audio.cue("ready")
            if self.kind and key(rl.KEY_B) and not self.answer:
                self.audio.cue("horn")
                if self.lobby:
                    self.answer = 1.8
            if self.answer:
                if self.answer>1.1>=self.answer-dt:
                    self.audio.cue("reply")
                self.answer = max(0., self.answer-dt)
            if not self.lobby and not self.race.done and dt>0:
                self.step(dt)
        self.strip.draw(ui, self.race, self.lobby, self.side, self.dusk)
        if self.race.done and not self.help and key(rl.KEY_P):
            self.photo()
        if self.help:
            self.instructions()
        elif self.lobby:
            self.grid()
        elif self.race.done:
            self.result()
        else:
            self.dashboard()
        return True

    def photo(self):
        from datetime import datetime
        from pathlib import Path
        folder = Path(__file__).resolve().parents[3]/"selfies"/"Mini"
        path = folder/("Sprint-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".png")
        image = rl.load_image_from_texture(self.strip.target.texture)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            rl.image_flip_vertical(image)
            if not rl.export_image(image, str(path)):
                raise OSError
            self.saved = "Слика во selfies/Mini • "+path.name
        except OSError:
            self.saved = "Сликата не се зачува. Пробај пак со P."
        finally:
            rl.unload_image(image)

    def grid(self):
        r = self.race.rival
        book = self.data.get("sprint", {})
        pb = book.get(self.race.key, {}).get("ms")
        box(32, 30, 364, 112, INK)
        text("ТЕШКА СМЕНА" if self.kind else "СПРИНТ 242", 55, 34, 52, MILK, "cond", 330)
        text("ВОДНО   /   242 М НАГОРНИНА" if self.kind else "СКОПЈЕ   /   242 МЕТРИ", 57, 108, 16, AMBER if self.kind else MINT, True)
        box(787, 30, 461, 112, INK)
        wins = sum(book.get(record_key(self.kind, v.kind), {}).get("won", False) for v in self.rivals)
        title = "ТЕШКА СМЕНА ЗАВРШЕНА" if self.kind else "МААЛСКИ ШАМПИОН"
        text(title+"    3 / 3" if wins==3 else f"ПОБЕДЕНИ    {wins} / 3", 810, 48, 18, AMBER, True)
        text("Личен рекорд    "+(seconds(pb/1000) if pb else "—"), 810, 80, 23, MILK, True, 418)
        box(32, 535, 1216, 159, INK)
        medal = "   ✓" if book.get(self.race.key, {}).get("won") else ""
        text("Q / E    ТВОЕ ВОЗИЛО", 57, 549, 17, MINT, True)
        text(MODELS[self.kind].upper(), 56, 576, 33, MILK, "cond", 245)
        text(f"A / D    {self.index+1} / 3    {r.name}"+medal, 335, 549, 17, AMBER, True, 315)
        text(MODELS[r.kind].upper(), 335, 576, 33, MILK, "cond", 315)
        reply = "Потивко, комшија, ќе ја разбудиш и трета смена!"
        text(reply if 0<self.answer<1.1 else r.dare, 57, 642, 19, MILK, False, 795)
        text(TRUCKS[self.kind].special if self.kind else "E   Пробај тежок камион", 663, 550, 18, MINT, True, 311)
        text("W   Гас    Space   Смени", 663, 578, 17, MIST, True, 311)
        text("Shift   Турбо"+("    B   Сирена" if self.kind else ""), 663, 604, 17, MIST, True, 311)
        box(993, 555, 230, 60, MINT)
        label("Enter   СТАРТ", 1108, 567, 27, INK)
        text("H   Помош      Esc   Назад", 939, 643, 17, MIST, True)

    def dashboard(self):
        a = self.race
        p = a.player
        waiting = a.time < 0
        box(30, 24, 1220, 85, INK)
        text("ТЕШКА СМЕНА" if self.kind else "СПРИНТ 242", 54, 36, 36, MILK, "cond", 183)
        slope = f"    +{grade(min(p.x,DISTANCE)):.0%}" if self.kind else ""
        text(f"{min(DISTANCE,int(p.x))} / 242 м"+slope, 57, 80, 15, AMBER, True)
        for car, y, color in ((p, 46, MINT), (a.other, 80, AMBER)):
            text(MODELS[car.kind].upper(), 255, y-9, 15, color, True, 155)
            box(425, y-3, 505, 6, SLATE)
            mark = 505*min(1, car.x/DISTANCE)
            rl.draw_rectangle(425, y-3, int(mark), 6, color)
            rl.draw_circle(425+int(mark), y, 7, color)
        label(seconds(p.finish or max(0, a.time)), 1097, 37, 34)
        label("H  Помош    C  Камера", 1097, 80, 15, MIST)
        if waiting or a.time<.55:
            box(501, 132, 278, 75, INK)
            for i in range(3):
                rl.draw_circle(542+50*i, 169, 16, MINT if not waiting else AMBER if a.time>=i-3 else SLATE)
            label(str(math.ceil(-a.time)) if waiting else "ГАС", 716, 146, 34, MILK)
        elif a.time < a.until or a.time > LIMIT-5:
            box(458, 132, 364, 55, INK)
            msg = EVENTS[a.notice] if a.time<a.until else f"УШТЕ {math.ceil(LIMIT-a.time)} СЕКУНДИ"
            label(msg, 640, 142, 27, AMBER)
        box(86, 574, 1108, 121, INK)
        label(str(round(p.speed*3.6)), 164, 582, 50)
        label("км/ч", 164, 657, 16, MIST)
        box(238, 593, 73, 82, SLATE)
        label(str(p.gear), 275, 598, 54, AMBER)
        lo, hi = p.box.launch if waiting else p.box.shift
        last = p.gear==len(p.box.gears)
        good = lo<=p.rpm<=hi
        if waiting:
            prompt = "ДРЖИ ГИ ВРТЕЖИТЕ" if good else "ПУШТИ W" if p.rpm>hi else "W   ДАЈ ГАС"
        elif p.spin:
            prompt = "ПРОЛИЗГУВАЊЕ"
        elif last or p.finish:
            prompt = "ЦЕЛ!" if p.finish else "W   ПОЛН ГАС"
        else:
            prompt = "Space   СМЕНИ!" if p.rpm>=lo else "W   ГАС     •     Space   ВО ЗЕЛЕНО"
        text(prompt, 345, 591, 18, MINT if good or last else MILK, True, 414)
        text(f"{int(p.rpm)} врт/мин", 774, 591, 17, MIST, True, 166)
        rl.draw_rectangle(345, 633, 560, 25, SLATE)
        scale = 560/p.box.redline
        rl.draw_rectangle(345, 633, int(p.rpm*scale), 25, MILK)
        if not last:
            rl.draw_rectangle(345+int(lo*scale), 629, int((hi-lo)*scale), 33, MINT)
            rl.draw_rectangle(345+int(hi*scale), 633, 560-int(hi*scale), 25, RED)
        for i in range(1,56):
            rl.draw_rectangle(344+10*i, 633, 2, 25, INK)
        rl.draw_rectangle(342+int(p.rpm*scale), 624, 6, 43, AMBER)
        label("ТУРБО" if p.boost else "ИСКОРИСТЕНО" if p.used else "Shift   ТУРБО", 1051, 597, 21, CYAN, 221)
        available = "ОД ВТОРА" if p.gear==1 else "ПОЧЕКАЈ" if p.cut>0 else "ПОДГОТВЕНО"
        if self.kind and not p.charged:
            available = f"ТОЧНИ   {p.clean} / 2"
        label("Еднаш по трка" if p.used else available, 1051, 638, 16, MIST)
        charge = 1 if p.charged else p.clean/2
        rl.draw_rectangle(972, 669, int(158*(p.boost/1.65 if p.used else charge)), 4, CYAN)

    def result(self):
        a = self.race
        p = a.player
        diff = abs(p.finish-a.other.finish)
        title = "ПОБЕДА" if a.won else "ИСТЕЧЕ ВРЕМЕТО" if not p.finish else "ПОРАЗ"
        color = MINT if a.won else AMBER
        box(30, 27, 1220, 89, INK)
        text(title, 55, 39, 43, color, "cond", 335)
        label(MODELS[p.kind]+"    "+(seconds(p.finish) if p.finish else "—"), 512, 51, 26, MILK, 280)
        label(MODELS[a.other.kind]+"    "+seconds(a.other.finish), 824, 51, 25, AMBER, 286)
        label("РЕКОРД!" if self.best else "ФОТОФИНИШ", 1120, 55, 19, color)
        box(30, 543, 1220, 150, INK)
        text(f"{LAUNCHES[p.launch]}     /     Точни промени   {p.clean} од {len(p.box.gears)-1}", 55, 558, 19, MIST, True)
        margin = "< 0,001 с" if 0 < diff < .001 else seconds(diff)
        label("Разлика   "+margin if p.finish else "Лимит   24 с", 1042, 555, 24, color)
        joke = (a.rival.beaten if a.won else "Гумите ги стопи, а уште си кај пералната!" if p.launch=="spin"
                else "На прва до дома? Пробај со Space!" if p.gear==1
                else "Две точни промени за турбо. Ај уште една смена!" if self.kind and not p.charged
                else "Го чуваш турбото за на Водно?" if not p.used else "За малку! Пробај пак со менување во зелено.")
        text(self.saved or joke, 55, 598, 23, MILK, True, 1165)
        text("Enter   Реванш     Q / E   Возило     A / D   Противник     P   Слика     H   Помош     Esc   Назад", 55, 653, 18, MINT, True, 1165)

    def instructions(self):
        motor = self.race.player.box
        boost = "Две точни промени за турбо. B за сирена." if self.kind else "Турбо еднаш од втора. Додека менуваш, губиш потисок."
        box(182, 87, 916, 547, INK)
        text("СПРИНТ 242    /    ПАУЗА", 228, 115, 42, AMBER, "cond")
        for i, (name, action) in enumerate((
                ("Цел", "Искачи 242 м прв за 24 секунди. На угорница губиш брзина." if self.kind else "Мини 242 м прв за помалку од 24 секунди."),
                ("Пред старт", "Со кратки притискања на W држи %d – %d вртежи." % motor.launch),
                ("На зелено", "Држи W. Превисоки вртежи ги пролизгуваат гумите."),
                ("Space", "Смени на %d – %d. Ако задоцниш, сепак смени." % motor.shift),
                ("Shift", boost),
                ("C    /    L", "Камера во трка   /   Ден или самрак"),
                ("O", "Намален приказ" if self.strip.low else "Целосен приказ"),
                ("Esc", "Пауза во трка. Назад од старт или цел."))):
            text(name, 228, 193+46*i, 19, MINT, True)
            text(action, 413, 193+46*i, 19, MILK, False, 642)
        label("H   Продолжи", 640, 577, 23, AMBER)
