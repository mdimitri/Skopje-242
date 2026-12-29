"""Solo sandbox host. Draw directly to the window, outside the city's HDR passes."""
import importlib
import traceback

import pyray as rl
import font
import present

# Public key, display name, entry module. Only runnable activities appear here.
GAMES = {"ajvar": ("Сезона на ајвар", "sandboxes.activities.ajvar.scene"),
         "carwash": ("Автоперална", "sandboxes.activities.carwash"),
         "vulcanizer": ("Вулканизер", "sandboxes.activities.vulcanizer"),
         "fishing": ("Риболов", "sandboxes.activities.fishing"),
         "pigeon": ("Гулаб", "sandboxes.activities.pigeon.game")}
INK = (35, 29, 26, 255)
PAPER = (255, 239, 204, 255)
GOLD = (246, 181, 73, 255)
RED = (169, 47, 28, 255)
GREEN = (45, 98, 75, 255)
MILK = (255, 252, 235, 255)


class Canvas:
    """One coordinate space for layout, drawing and pointer hits, even when resized."""
    def __init__(self):
        w, h = rl.get_screen_width(), rl.get_screen_height()
        s = self.scale = max(.01, min(w/1280, h/720))
        ox, oy = (w-1280*s)/2, (h-720*s)/2
        self.camera = rl.Camera2D((ox, oy), (0, 0), 0, s)
        m = rl.get_mouse_position()
        self.x, self.y = (m.x-ox)/s, (m.y-oy)/s
        self.click = rl.is_mouse_button_pressed(0)
        self.down = rl.is_mouse_button_down(0)

    def hit(self, x, y, w, h):
        return x <= self.x < x+w and y <= self.y < y+h

    def button(self, x, y, w, h, label, base=GREEN, enabled=True):
        hot = enabled and self.hit(x, y, w, h)
        box(x, y, w, h, GOLD if hot else base if enabled else (157, 145, 123, 255))
        text(label, x+w/2, y+h/2-11, 19, INK if hot else MILK, True, w-12, True)
        return hot and self.click


def box(x, y, w, h, color):
    rl.draw_rectangle_rounded((x, y, w, h), .16, 5, color)


def text(msg, x, y, size=20, color=INK, bold=False, width=0, center=False):
    while width and size > 13 and font.measure_text(msg, size, bold) > width:
        size -= 1
    if width:
        msg = font.fit(msg, size, width, bold)
    if center:
        x -= font.measure_text(msg, size, bold)/2
    font.draw_text(msg, x, y, size, color, bold)


def panel(ui, error, games, choice):
    row = min(77, 308//(len(games)-1))
    rl.draw_rectangle_gradient_v(0, 0, 1280, 720, (23, 45, 40, 255), INK)
    text("СКОПЈЕ 242    /    СЛОБОДНА ИГРА", 95, 78, 20, GOLD, True)
    text("МИНИ ИГРИЦИ", 90, 110, 82, MILK, "cond", 530)
    text("Избери мини-игра", 95, 231, 29, PAPER, True)
    pick = None
    for i, key in enumerate(games):
        if ui.button(96, 296+row*i, 505, row-9, GAMES[key][0], RED if i == choice else GREEN):
            pick = key
    box(665, 100, 515, 460, PAPER)
    text("Пробна игра", 706, 144, 40, RED, "cond")
    if games[choice] == "carwash":
        lines = ("Без промени во зачуваната игра.", "Избери кола и боја.", "150 секунди бесплатно",
                 "A / D    Движење околу колата", "Десен клик    Пена     Лев клик    Вода", "Esc    Избери друга кола")
    elif games[choice] == "vulcanizer":
        lines = ("Пробен налог за Југо.", "Крени ја колата со дигалка.", "Најди ги дупките и избери гума.",
                 "Намести го притисокот и балансирај.", "A / D    Пробно возење", "P    Слика по поправката")
    elif games[choice] == "fishing":
        lines = ("Избери место и мамка.", "Држи над водата и пушти.", "Чекај да повлече настрана.",
                 "Лев клик    Крени ја трската", "Тркалце    Намотувај", "Десен клик    Попушти")
    elif games[choice] == "pigeon":
        lines = ("Разбуди се на покрив како скопски гулаб.", "Избери маало и полетај.", "Space    скок, држи за лет",
                 "Глувче    глава, W A S D    движење", "Shift    нуркање, S    слетување", "Без промени во зачуваната игра.")
    else:
        lines = ("Без промени во зачуваната игра.", "Пробната остава е привремена.",
                 "F1 – F6    Пробај одделна фаза", "F7    Следна пробна серија",
                 "F8    Дијагностика и мерења", "Esc    Назад")
    for i, line in enumerate(lines):
        text(line, 706, 227+45*i, 21, INK, i == 2, 448)
    if error:
        text(error, 92, 586, 19, GOLD, True, 1100)
    if ui.button(96, 620, 220, 48, "Назад", RED):
        return "back"
    return pick


def run(key=None, sim=None, site="", music=None, seed=1, aud=None, volume=0.):
    """Return False on window close. No world tick or save write inside the host.
    The pigeon needs the city: then the answer is the code main.py starts it with ("pigeon:...")."""
    qc = sim is None
    shelf = {} if qc else sim.sandbox_data
    games = list(GAMES)
    choice = games.index(key) if key else 0
    row = min(77, 308//(len(games)-1))
    scene = None
    error = ""
    first = True
    grabbed = rl.is_cursor_hidden()
    present.off()
    rl.enable_cursor()
    font.clear_latch()
    try:
        while not rl.window_should_close():
            if music:
                music.update()
            if aud:
                aud.update(paused=True)
                aud.reap()
            ui = Canvas()
            if first:
                ui.click = ui.down = False
            if key == "pigeon":
                from sandboxes.activities.pigeon import game
                pick = game.choose(music, aud, volume)
                if pick is False:
                    return False
                if pick:
                    return "pigeon:%d:%d:%s" % pick
                key, first = None, True
                continue
            if key and scene is None:
                try:
                    scene = importlib.import_module(GAMES[key][1]).Scene(sim, shelf, site, seed)
                    scene.prepare(volume)
                    error = ""
                except Exception:
                    traceback.print_exc()
                    if scene:
                        scene.close()
                        scene = None
                    if not qc:
                        raise
                    key = None
                    error = "Неуспешно вчитување. Провери го дневникот."
            rl.begin_drawing()
            rl.clear_background(INK)
            rl.begin_mode_2d(ui.camera)
            try:
                if scene is None:
                    choice = (choice+rl.is_key_pressed(rl.KEY_DOWN)-rl.is_key_pressed(rl.KEY_UP)) % len(games)
                    if rl.get_mouse_delta().x or rl.get_mouse_delta().y or ui.click:
                        for i in range(len(games)):
                            if ui.hit(96, 296+row*i, 505, row-9):
                                choice = i
                    selected = panel(ui, error, games, choice)
                    if selected == "back" or rl.is_key_pressed(rl.KEY_ESCAPE):
                        return True
                    key = games[choice] if not first and rl.is_key_pressed(rl.KEY_ENTER) else selected
                elif not scene.frame(ui, min(rl.get_frame_time(), .075) if rl.is_window_focused() else 0):
                    scene.close()
                    scene = key = None
                    if not qc:
                        return True
            finally:
                rl.end_mode_2d()
                rl.end_drawing()
                first = False
        return False
    finally:
        if scene:
            scene.close()
        if grabbed:
            rl.disable_cursor()
        font.clear_latch()
