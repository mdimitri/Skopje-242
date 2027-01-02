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
         "pigeon": ("Гулаб", "sandboxes.activities.pigeon.game"),
         "rap": ("Меѓу блокови • Рап дуел", "sandboxes.activities.rap.game"),
         "sprint": ("Спринт 242 • Трка", "sandboxes.activities.sprint.game")}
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


def snapshot():
    """The finished picture of this frame, before it goes to the window."""
    rl.rl_draw_render_batch_active()
    image = rl.load_image_from_screen()
    shot = rl.load_texture_from_image(image)
    rl.unload_image(image)
    return shot


def pause(title, items, aud=None, music=None, shot=None):
    """The menu of a running mini-game. Returns the number of the chosen item, 0 (go on) for Esc, None when the window closes."""
    sel, first = 0, True
    try:
        while not rl.window_should_close():
            if music:
                music.update()
            if aud:
                aud.update(paused=True)
                aud.reap()
            ui = Canvas()
            if first:
                ui.click = False
            pick = None
            rl.begin_drawing()
            rl.clear_background(INK)
            if shot:
                rl.draw_texture_pro(shot, (0, 0, shot.width, shot.height), (0, 0, rl.get_screen_width(), rl.get_screen_height()), (0, 0), 0, (105, 105, 105, 255))
            rl.begin_mode_2d(ui.camera)
            try:
                if not shot:
                    rl.draw_rectangle_gradient_v(-2000, -720, 5280, 2160, (23, 45, 40, 255), INK)
                top = 400-37*len(items)
                text("ПАУЗА", 640, top-128, 64, GOLD, "cond", 0, True)
                text(title, 640, top-54, 24, PAPER, True, 760, True)
                sel = (sel+rl.is_key_pressed(rl.KEY_DOWN)-rl.is_key_pressed(rl.KEY_UP)) % len(items)
                moved = rl.get_mouse_delta()
                for i, label in enumerate(items):
                    y = top+74*i
                    if (moved.x or moved.y) and ui.hit(440, y, 400, 60):
                        sel = i
                    if i == sel:
                        rl.draw_rectangle_rounded((435, y-5, 410, 70), .2, 6, GOLD)
                    if ui.button(440, y, 400, 60, label, RED if i == len(items)-1 else GREEN):
                        pick = i
                if not first and rl.is_key_pressed(rl.KEY_ENTER):
                    pick = sel
                if not first and rl.is_key_pressed(rl.KEY_ESCAPE):
                    pick = 0
            finally:
                rl.end_mode_2d()
                rl.end_drawing()
                first = False
            if pick is not None:
                return pick
        return None
    finally:
        font.clear_latch()


wanted = False                                                   # a mini-game asked for the settings during its frame


def settings_button(ui, x, y, w, h):
    global wanted
    import menu
    if menu.host and ui.button(x, y, w, h, "Подесувања"):
        wanted = True


def settings(aud=None):
    """The game's own settings over a mini-game. False when the window closes."""
    global wanted
    import menu
    wanted = False
    hidden = rl.is_cursor_hidden()
    rl.enable_cursor()
    going = menu.run(*menu.host, aud=aud, settings_only=True) != "quit"
    present.off()
    if hidden:
        rl.disable_cursor()
    rl.poll_input_events()                                       # the Esc that closed the settings must not reach the game
    return going


def game_rect(i):
    return 125, 210+58*i, 424, 46


def panel(ui, error, games, choice):
    rl.draw_rectangle_gradient_v(0, 0, 1280, 720, (23, 45, 40, 255), INK)
    text("СКОПЈЕ 242    /    СЛОБОДНА ИГРА", 125, 78, 20, GOLD, True)
    text("МИНИ ИГРИЦИ", 122, 108, 61, MILK, "cond", 530)
    pick = None
    for i, key in enumerate(games):
        if ui.button(*game_rect(i), GAMES[key][0], RED if i == choice else GREEN):
            pick = key
    box(609, 161, 545, 385, PAPER)
    text("Пробна игра", 644, 185, 36, RED, "cond")
    if games[choice] == "carwash":
        lines = ("Без промени во зачуваната игра.", "Избери кола и боја.", "150 секунди бесплатно",
                 "A / D    Движење околу колата", "Десен клик    Пена     Лев клик    Вода", "Esc    Пауза и мени")
    elif games[choice] == "vulcanizer":
        lines = ("Пробен налог за Југо.", "Крени ја колата со дигалка.", "Најди ги дупките и избери гума.",
                 "Намести го притисокот и балансирај.", "A / D    Пробно возење", "P    Слика по поправката")
    elif games[choice] == "fishing":
        lines = ("Избери место и мамка.", "Држи над водата и пушти.", "Чекај да повлече настрана.",
                 "Лев клик    Крени ја трската", "Тркалце    Намотувај", "Десен клик    Попушти")
    elif games[choice] == "sprint":
        lines = ("242 метри на затворена патека.", "Q / E    Југо или четири тешки камиони", "A / D    Избери противник",
                 "W    Гас     Space    Смени брзина", "Shift    Турбо     B    Камионска сирена", "Пробните рекорди се привремени.")
    elif games[choice] == "rap":
        lines = ("Пробен двор со 13 маала.", "Q / E    Смени маало", "W    Пријди до екипата",
                 "E    Гледај    U    Рапувај", "Избери противник и врати рима.", "Нема локации во градот.")
    elif games[choice] == "pigeon":
        lines = ("Разбуди се на покрив како скопски гулаб.", "Избери маало и полетај.", "Space    скок, држи за лет",
                 "Глувче    глава, W A S D    движење", "Shift    нуркање, S    слетување", "Без промени во зачуваната игра.")
    else:
        lines = ("Без промени во зачуваната игра.", "Пробната остава е привремена.",
                 "F1 – F6    Пробај одделна фаза", "F7    Следна пробна серија",
                 "F8    Дијагностика и мерења", "Esc    Назад")
    for i, line in enumerate(lines):
        text(line, 644, 250+43*i, 21, INK, i == 2, 448)
    if error:
        text(error, 609, 558, 18, GOLD, True, 545)
    if ui.button(125, 600, 160, 42, "Назад", RED):
        return "back"
    return pick


def run(key=None, sim=None, site="", music=None, seed=1, aud=None, volume=0.):
    """Return False on window close. No world tick or save write inside the host.
    The pigeon needs the city: then the answer is the code main.py starts it with ("pigeon:...")."""
    qc = sim is None
    shelf = {} if qc else sim.sandbox_data
    games = list(GAMES)
    choice = games.index(key) if key else 0
    scene = None
    error = ""
    first = True
    resume_music = False
    grabbed = rl.is_cursor_hidden()
    present.off()
    rl.enable_cursor()
    font.clear_latch()
    try:
        while not rl.window_should_close():
            if music and key in ("rap", "sprint"):
                if music.ok and not music.paused and not music.stopped and music.snd is not None:
                    music.toggle()
                    resume_music = True
            elif music:
                if resume_music:
                    music.toggle()
                    resume_music = False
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
            stop = False
            rl.begin_drawing()
            rl.clear_background(INK)
            rl.begin_mode_2d(ui.camera)
            try:
                if scene is None:
                    choice = (choice+rl.is_key_pressed(rl.KEY_DOWN)-rl.is_key_pressed(rl.KEY_UP)) % len(games)
                    if rl.get_mouse_delta().x or rl.get_mouse_delta().y or ui.click:
                        for i in range(len(games)):
                            if ui.hit(*game_rect(i)):
                                choice = i
                    selected = panel(ui, error, games, choice)
                    if selected == "back" or rl.is_key_pressed(rl.KEY_ESCAPE):
                        return True
                    key = games[choice] if not first and rl.is_key_pressed(rl.KEY_ENTER) else selected
                else:
                    going = scene.frame(ui, min(rl.get_frame_time(), .075) if rl.is_window_focused() else 0)
                    stop = going == "pause"
                    if not going:
                        scene.close()
                        scene = key = None
                        if not qc:
                            return True
            finally:
                rl.end_mode_2d()
                rl.end_drawing()
                first = False
            if wanted and not settings(aud):
                return False
            if stop:
                import menu
                items = ["Продолжи"]+["Подесувања"]*bool(menu.host)+[scene.BACK, "Излези"]
                while (pick := pause(GAMES[key][0], items, aud, music)) is not None and items[pick] == "Подесувања":
                    if not settings(aud):
                        return False
                if pick is None:
                    return False
                if items[pick] == scene.BACK:
                    scene.back()
                elif pick:
                    scene.close()
                    scene = key = None
                    if not qc:
                        return True
                rl.poll_input_events()
        return False
    finally:
        if scene:
            scene.close()
        if resume_music:
            music.toggle()
        if grabbed:
            rl.disable_cursor()
        font.clear_latch()
