"""V2 stories: map data, technical views and the city they become.

Each entry selects a staged game sequence and gives it its own editorial arc.
The technical view is a visualization of rendered depth, not a literal wireframe.
"""
import mapfx
import reels
from shots import car, drone, holo, holo_pulse

# source reel, map centre, title, opening, development, payoff, closing line
STORIES = [
 (1, reels.SQUARE, 'Град_од_податоци', 'Една точка на *мапа*.', 'Од улици и згради...', '...се раѓа *Скопје*.', 'Најди ја својата улица.'),
 (2, reels.BRIDGE, 'Вардар_се_буди', 'Пред градот да се разбуди...', 'Мостот го поврзува градот.', 'Првата светлина е над *Вардар*.', 'Започни го денот покрај Вардар.'),
 (3, reels.BOULEVARD, 'Ноќна_линија', 'Кога ќе се изгаснат прозорците...', 'Булеварот сè уште живее.', 'Една ноќ. *Цел град*.', 'Возење низ ноќно Скопје.'),
 (4, reels.SQUARE, 'Лица_на_градот', 'Градот има многу лица.', 'Секој лик гледа поинаку.', 'Кого ќе го *избереш*?', 'Еден град. Многу приказни.'),
 (5, reels.BOULEVARD, 'Од_Фиќо_до_денес', 'Сè почнува со едно возило.', 'Различни форми. Различни времиња.', 'Клучевите се *твои*.', 'Избери го твоето возење.'),
 (6, reels.SQUARE, 'Бегство_низ_мрежата', 'Еден свиок. Сирени зад тебе.', 'Улиците се твоите избори.', 'Каде води *следниот свиок*?', 'Потера низ Скопје.'),
 (7, reels.KARPOS, 'Пат_за_помош', 'Некој чека помош.', 'Градот мора да се помине.', 'Секоја улица е *важна*.', 'Возила што го движат градот.'),
 (32, reels.SQUARE, 'Маалски_пријатели', 'Некој те чека во маалото.', 'Има рута низ својот град.', 'Скопје има и *четири шепи*.', 'Запознај ги маалските кучиња.'),
 (9, reels.SQUARE, 'Црвена_линија', 'Градот го препознаваш и по ова.', 'По булевари и низ маала.', 'Црвениот двокатец е *тука*.', 'Погледни го градот од автобус.'),
 (10, reels.SQUARE, 'Над_покривите', 'Што има над познатите улици?', 'Покрив по покрив...', '...се отвора друг *поглед*.', 'Ист град. Нова перспектива.'),
 (11, reels.SQUARE, 'Град_и_хаос', 'Мирна улица. Засега.', 'Планот може да се смени.', 'А потоа доаѓа *хаос*.', 'Скопје со твои правила.'),
 (12, reels.STATUE, 'Град_од_воздух', 'Познатите улици стануваат линии.', 'Зградите го откриваат градот.', 'Погледни го Скопје *од воздух*.', 'Прелетај го својот град.'),
 (13, reels.CROSS, 'Пат_до_Водно', 'Од мапата до планината.', 'Градот останува под тебе.', 'На врвот: *Милениумскиот крст*.', 'Водно те чека.'),
 (14, reels.BRIDGE, 'Град_на_дожд', 'Исти улици. Друго време.', 'Капки, светлина и асфалт.', 'Скопје има и *дождливи приказни*.', 'Излези и кога врне.'),
 (15, reels.SQUARE, 'Еден_ден_во_градот', 'Утрото го црта градот.', 'Сонцето се движи над улиците.', 'Потоа светнува *ноќта*.', 'Еден град, цел ден.'),
 (16, reels.BAZAAR, 'Низ_чаршијата', 'Остави го булеварот зад себе.', 'Влези меѓу тесните улици.', 'Ова е *Старата чаршија*.', 'Прошетај низ Чаршија.'),
 (17, reels.STATUE, 'Град_за_спомени', 'Една мапа. Многу места.', 'Најди го својот кадар.', 'Зачувај го моментот со *селфи*.', 'Каде ќе се сликаш прво?'),
 (18, reels.SQUARE, 'Средба_во_ГТЦ', 'Се гледаме во ГТЦ.', 'Од улицата до внатре.', 'Познато место. *Нов поглед*.', 'Прошетај низ ГТЦ.'),
 (19, reels.BOULEVARD, 'Град_во_шпиц', 'Сите тргнале некаде.', 'Улици, ленти и возила.', 'А ти си среде *шпицот*.', 'Возење низ жив град.'),
 (20, reels.KARPOS, 'Црвено_светло', 'Кога повикот ќе стигне...', 'Екипата тргнува низ градот.', 'Направи место за *пожарната*.', 'Градски служби во движење.'),
 (21, reels.BOULEVARD, 'Две_тркала_една_мапа', 'Не ти требаат четири тркала.', 'Булеварот станува твоја рута.', 'Почувствувај го градот на *две*.', 'Избери го својот пат.'),
 (22, reels.KARPOS, 'Трактор_во_град', 'Кој рече дека ова е само за коли?', 'И тракторот има своја рута.', 'Скопје од *друга брзина*.', 'Прошетај со трактор.'),
 (23, reels.SQUARE, 'Свадба_низ_маало', 'Денес градот има повод.', 'Возилата се редат едно по друго.', 'Следи ја *свадбарската колона*.', 'Свадба по скопски.'),
 (24, reels.SQUARE, 'Мапа_одозгора', 'Од неколку линии на мапа...', '...до улици и покриви.', 'Колку од градот *препознаваш*?', 'Погледни го Скопје одозгора.'),
 (25, reels.STATUE, 'Каде_сме', 'Овој агол ти е познат?', 'Следува уште едно место.', 'Колку од нив ќе *погодиш*?', 'Пронајди ги низ градот.'),
 (26, reels.BOULEVARD, 'Мала_кола_голем_град', 'Мала кола. Голем предизвик.', 'Две возила, ист булевар.', 'Кого би го избрал *ти*?', 'Трка по твоите правила.'),
 (27, reels.QUAY, 'Утринска_рута', 'Градот сè уште се буди.', 'Една рута низ утринското Скопје.', 'Застани. Погледни. *Продолжи*.', 'Започни го утрото во градот.'),
 (28, reels.BOULEVARD, 'Големи_машини', 'Некои возила бараат повеќе место.', 'Големи машини на градските улици.', 'Која машина би ја *возел*?', 'Избери го твоето возило.'),
 (31, reels.SQUARE, 'Град_од_птичји_агол', 'Како изгледа градот одозгора?', 'Меѓу покривите и улиците...', '...една поинаква *перспектива*.', 'Погледни го градот од воздух.'),
 (29, reels.SQUARE, 'Заедно_низ_градот', 'Една улица. Неколку возила.', 'Собери ја својата екипа.', 'Каде ќе возите *заедно*?', 'Скопје е уште подобро со друштво.'),
]


def get(name):
    try:
        number = int(name[1:])
        if name != f'v{number:02d}' or not 1 <= number <= len(STORIES):
            raise ValueError(name)
    except ValueError:
        raise SystemExit(f'unknown v2 reel {name}')
    if number == 1:
        return city_reveal()
    if number == 3:
        return sunset_drive()
    source, centre, title, opening, middle, payoff, end = STORIES[number - 1]
    result = reels.get(f'r{source:02d}')
    result.name = title
    result.seed += 1000
    result.end_line = end
    result.end_seconds = 2.0
    if number > 1:
        # A new establishing take puts each story in its own part of the city.
        # Keep the original story shots, then return to them for the payoff.
        bearing = (number * 37) % 360
        hour = 22.8 if source in (3, 6) else 17.8
        env = dict(wet=0.9) if source == 14 else None
        view = drone(4, centre, a=(bearing, bearing + 35), dist=(90, 65),
                     height=(65, 38), look=2, hour=hour, env=env)
        result.shots.insert(-1, view)
        beat = 60.0 / reels.MUSIC[result.music]['bpm']
        done = 0.0
        for shot in result.shots:
            previous, done = done, done + shot.beats * beat
            shot.dur = (round(done * 30) - round(previous * 30)) / 30.0
        result.seconds = done
    # The opening data view is drawn from the actual loaded world. Keep the
    # original beat duration, so later cuts and music stay in sync.
    old = result.shots[0]
    views = [
        dict(ppm=(0.8, 1.25), el=(90, 38), yaw=(0, 25), roads=(120, 1100), build=(0, 900)),
        dict(ppm=(0.45, 0.9), el=(72, 42), yaw=(-18, 18), roads=(300, 1500), build=(100, 1200)),
        dict(ppm=(1.35, 0.8), el=(90, 50), yaw=(20, -20), roads=(200, 1200), build=(0, 1000)),
    ]
    options = dict(views[number % len(views)])
    if source == 9:
        options.update(lines=(0.0, 1.0), labels=True)
    if source in (1, 2, 9, 12, 13, 16, 19, 24, 25, 31):
        data = mapfx.shot(old.beats, centre, origin=centre, **options)
        data.dur = old.dur
        result.shots[0] = data
    # Reveal the rendered scene from depth-derived technical views, then return
    # to the visualization later. These are editorial effects, not engine data.
    candidates = [s for s in result.shots if s.paint is None]
    if candidates:
        holo_pulse(candidates[0], ('blue', 'ghost', 'neon')[number % 3], ('scan', 'sweep', 'dissolve')[number % 3])
    if len(candidates) > 2:
        holo(candidates[-2], ('heat', 'blue', 'ghost')[number % 3], 'dissolve', 0.38, 0.88, back=True)
    total = sum(s.dur for s in result.shots)
    end_at = max(0, total - result.end_seconds)
    result.texts = [(0.0, end_at * .29, opening, 'hook'),
                    (end_at * .31, end_at * .60, middle, 'cap'),
                    (end_at * .62, end_at, payoff, 'low')]
    if source == 4:
        # Keep the opening caption below the portraits, not over their faces.
        a, b, text, _ = result.texts[0]
        result.texts[0] = (a, b, text, 'cap')
    return result


def city_reveal():
    """A recognizable place, a surprising reveal, and the player's invitation."""
    result = reels.get('r01')
    result.name = 'Град_од_податоци'
    result.seed = 1001
    result.end_line = 'Која улица ќе ја најдеш прва?'
    result.end_seconds = 2.0
    data = mapfx.shot(4, reels.SQUARE, ppm=(0.7, 1.3), el=(90, 38), yaw=(0, 25),
                      roads=(150, 1100), build=(0, 900), origin=reels.SQUARE)
    result.shots.insert(1, data)
    holo_pulse(result.shots[0], 'blue', 'scan')
    beat = 60.0 / reels.MUSIC[result.music]['bpm']
    done = 0.0
    for shot in result.shots:
        previous, done = done, done + shot.beats * beat
        shot.dur = (round(done * 30) - round(previous * 30)) / 30.0
    result.seconds = done
    result.texts = [(a * beat, b * beat, text, style) for a, b, text, style in [
        (0, 4, 'Ова е *Скопје*...', 'hook'),
        (4, 8, '...во *видео игра*.', 'hook'),
        (8, 12, 'Од мапа до *улици*.', 'hook'),
        (12, 20, 'Улици. Згради. Цел град.', 'cap'),
        (20, 28, 'И можеш да го *возиш*.', 'cap'),
        (28, 36, 'Да го откриваш...', 'low'),
        (36, 44, 'Да го наречеш *твој*.', 'low'),
    ]]
    return result


def sunset_drive():
    """The real cockpit renderer, westbound along Partizanska at low sun."""
    takes = [car(8, 0, at, 180, 13, 'chase', color=1, hour=19.5, warm=4.0)
             for at in ((-211, -93), (-700, -240), (-1219, -368), (-1930, -500), (-2600, -630))]
    for take in takes:
        take.cam = None             # main.py selects the real cockpit camera
        take.hud = True             # the cabin is drawn on the UI layer
    result = reels.Reel('Партизанска_низ_шофершајбната', 'Нема спиење до сабајле', takes, [
        (0, 8, 'Го препознаваш *булеварот*?', 'hook'),
        (8, 16, 'Партизанска.\nЗлатен час.', 'cap'),
        (16, 24, 'Сонце низ *шофершајбната*', 'cap'),
        (24, 32, 'Градот од возачкото место', 'low'),
        (32, 40, 'Каде би возел *ти*?', 'low'),
    ], 'Зајдисонце зад воланот.', look='warm', seed=1003, game_lufs=-21.0)
    result.end_seconds = 2.0
    return result
