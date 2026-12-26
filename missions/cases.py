"""Seeded evidence desks. Only JSON values live in a running case."""

import json
import math
import random
from pathlib import Path

CASES = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf8"))
AFTER = {
    "03": 2,
    "05": 3,
    "08": 2,
    "16": 2,
    "23": 2,
    "27": 2,
    "29": 2,
    "32": 2,
    "33": 2,
    "35": 3,
    "36": 2,
    "39": 2,
    "41": 2,
    "48": 2,
    "49": 3,
}
SCENES = {
    "car": ("Кабина", (0.21, 0.53), (0.54, 0.64), (0.81, 0.69)),
    "stall": ("Стара чаршија", (0.16, 0.30), (0.49, 0.49), (0.91, 0.57)),
    "studio": ("Подрум", (0.22, 0.31), (0.59, 0.61), (0.87, 0.60)),
    "garage": ("Автосервис", (0.14, 0.63), (0.60, 0.54), (0.93, 0.38)),
}
FORMS = {
    "company": ("Регистар", "Име", "Основачки акт", "Адреса", "Потпис", "Пријава"),
    "visa": ("Амбасада", "Пасош", "Покана", "Превод", "Извод", "Барање"),
    "land": ("Катастар", "Парцела", "Скица", "Договор", "Такса", "Барање"),
    "register": ("Регистрација", "Шасија", "Преглед", "Полиса", "Такса", "Пријава"),
}
# Symptoms and matching parts. Each inspection draws six faults plus two distractors.
FAULTS = [
    ("Воланот има луфт во зглобот", "Спона"),
    ("Педалата пропаѓа, тече течност", "Кочен цилиндар"),
    ("Ременот свири, нема полнење", "Ремен"),
    ("Чад од дупка под седиштето", "Ауспух"),
    ("Истрошени шари на тркалото", "Гума"),
    ("Мртва нишка на фарот", "Сијалица"),
    ("Мачка линии на стаклото", "Бришач"),
    ("Капе антифриз од пукнатина", "Ладилник"),
    ("Тркалото бучи и има луфт во главината", "Лежиште"),
    ("Каросеријата отскокнува по дупка", "Амортизер"),
]
WORDS = ["ВОДНО", "ЧАИР", "ЃОРЧЕ", "ТАФТАЛИЏЕ", "ЛИСИЧЕ", "ВЛАЕ", "ДЕБАР", "КАПИШТЕЦ", "БУТЕЛ"]
ALPHABET = "АБВГДЃЕЖЗЅИЈКЛЉМНЊОПРСТЌУФХЦЧЏШ"
DIGITS = list("1234567890")
THREADS = {
    "stall": (
        "Втора каса",
        "Дуплите сметки водат до тезга без име. Кому ќе му го дадеш клучот?",
        "На оштетените продавачи",
        "На газдата на пазарот",
        "Весна ја отвори касата. Секоја тезга си го зеде кусурот.",
        "Газдата ја пресели касата. Сега и ти земаш процент.",
    ),
    "car": (
        "Ноќна линија",
        "Некој ги продава смените на патролите. Кој ќе го добие распоредот?",
        "Ноќните возачи",
        "Екипата што краде коли",
        "Таксистите фатија кој ги следи. Последниот голф се врати дома.",
        "Смената се смени. Пред станица останаа само скршени стакла.",
    ),
    "studio": (
        "Пиратска фреквенција",
        "На лентите се слуша кој ги мести резултатите. Каде ќе завршат?",
        "Во живо на радио",
        "Во сефот на Боки",
        "Тони ја пушти снимката на полувреме. Публиката си ги побара парите.",
        "Боки го купи молкот на коментаторот. Вечерва пак е единаесет спрема девет.",
    ),
    "garage": (
        "Туѓи таблици",
        "Една шасија, три сопственици. Кому му веруваш со оригиналот?",
        "На првиот купувач",
        "На Тоше од плацот",
        "Купувачот го најде својот автомобил под три слоја боја.",
        "Тоше го затвори плацот. Утредента отвори два нови.",
    ),
}


def clock(minutes):
    return f"{minutes // 60 % 24:02d}{minutes % 60:02d}"


def build(key, rng=None, stage=None):
    rng = rng or random.Random()
    scene, kind, story, *items = CASES[key]
    if stage == "register":
        kind, story = stage, "Прегледот помина. Сложи ја папката за регистрација."
    elif stage == "rollers":
        kind, story = (
            stage,
            "Новите делови се на место. На валјаците колата влече на една страна. Израмни ги силите.",
        )
    case = {
        "scene": scene,
        "kind": kind,
        "story": story,
        "seen": [],
        "picked": [],
        "tries": 0,
        "hint": False,
        "message": "",
    }
    if kind == "flight":
        from . import pigeon

        case.update(pigeon.start(rng.choice([-0.62, 0.62])))
        return case
    buttons = DIGITS
    if kind == "rollers":
        buttons = ["Л +", "Д +", "Р +", "Л -", "Д -", "Р -"]
        shifts = [rng.choice([-3, -2, -1, 1, 2, 3]) for _ in range(3)]
        answer = [buttons[i if v > 0 else i + 3] for i, v in enumerate(shifts) for _ in range(abs(v))]
        case["gauges"] = [0, 0, 0]
        for action in answer:
            adjust(case, (buttons.index(action) + 3) % 6)
        clues = ["Л +  /  лево +2, десно -1", "Д +  /  десно +2, рачна -1", "Р +  /  рачна +2, лево -1"]
        rule, hint = (
            "Доведи ги сите отстапувања на 0. Минус врти обратно.",
            "Збирот се менува за 1 со секој клик. Почни од најголемото отстапување.",
        )
    elif kind == "bill":
        a, b = items
        x, y = rng.randrange(6, 31) * 5, rng.randrange(4, 17) * 5
        u, v, w = rng.sample(range(2, 8), 3)
        extra = rng.randrange(101, 991)
        clues = [
            f"{u} × {a} + {b} = {u * x + y} ден.",
            f"{a} + {v} × {b} = {x + v * y} ден.",
            f"Наплатени {w * x + u * y + extra} ден. за {w} × {a} и {u} × {b}.",
        ]
        rule, hint = "Внеси ја преплатата во денари.", f"Помножи ја првата сметка со {v} и одземи ја втората."
        answer = list(str(extra))
    elif kind == "clock":
        a, b = rng.choice([(12, 18), (14, 21), (15, 24), (18, 30), (16, 28), (21, 35)])
        target = rng.randrange(6 * 60, 25 * 60)
        start = target - rng.randrange(1, math.lcm(a, b))
        first = start - (start - target) % a
        second = start - (start - target) % b
        clues = [
            f"А од {clock(first)} на секои {a} мин.",
            f"Б од {clock(second)} на секои {b} мин.",
            f"Сега е {clock(start)}. По полноќ почни од 0000.",
        ]
        rule, hint = (
            "Прв заеднички термин строго по сега (ЧЧММ).",
            "Додавај го подолгиот интервал. Провери ја разликата со другиот почеток.",
        )
        answer = list(clock(target))
    elif kind == "word":
        word = rng.choice(WORDS)
        step = rng.randrange(2, 7)
        code = "".join(
            ALPHABET[(ALPHABET.index(c) + step * (1 if i % 2 == 0 else -1)) % 31] for i, c in enumerate(word)
        )
        clues = [f"Лента наназад: {code[::-1]}", f"При снимање: непарни +{step}, парни -{step}.", ALPHABET]
        rule, hint = (
            "Врати го името. Азбуката е кружна.",
            "Преврти ја лентата. Од првата буква оди назад, од втората напред.",
        )
        buttons = sorted(set(word) | set(rng.sample(ALPHABET, 4)))
        answer = list(word)
    elif kind == "order":
        rng.shuffle(items)
        a, b, c, d, e = items
        clues = [
            f"{a} пред {e}, со три места меѓу нив.",
            f"{d} веднаш по {c}.",
            f"{b} не е до {e}. {c} не е до {a}.",
        ]
        rule, hint = "Кликни по ред, од прво до последно.", "Прво закотви ги двата краја. Потоа смести го парот."
        buttons, answer = sorted(items), items
    elif kind == "seal":
        a, b, c, d = rng.sample(range(10), 4)
        clues = [
            f"А + Б = {a + b}     В + Г = {c + d}",
            f"А - В = {a - c}     Б - Г = {b - d}",
            f"2 × Б + В = {2 * b + c}. Сите се различни.",
        ]
        rule, hint = "Внеси четири цифри по ред АБВГ.", "Изрази ги А и В преку Б и замени во последната равенка."
        answer = list(map(str, (a, b, c, d)))
    elif kind == "switch":
        buttons = list("АБВГДЕ")
        wiring = ["12", "23", "34", "45", "56", "136"]
        rng.shuffle(wiring)
        answer = rng.sample(buttons, rng.randrange(3, 6))
        lamps = {str(i) for i in range(1, 7)}
        for letter in answer:
            lamps.symmetric_difference_update(wiring[buttons.index(letter)])
        case.update(lamps=sorted(lamps), wiring=wiring)
        clues = ["   ".join(f"{buttons[i]} → {wiring[i]}" for i in (j, j + 1)) for j in (0, 2, 4)]
        rule, hint = (
            "Запали ги сите 6 светла. Секој прекинувач ги менува означените светла.",
            "Само тројниот прекинувач го менува паритетот на бројот запалени светла.",
        )
    elif kind == "repair":
        faults = rng.sample(FAULTS, 8)
        answer = [p for _, p in faults[:6]]
        buttons = sorted(p for _, p in faults)
        clues = [f"{i + 1}. {faults[i][0]} / {i + 2}. {faults[i + 1][0]}" for i in (0, 2, 4)]
        rule, hint = (
            "Намести дел за секој дефект по ред. Следи регистрација.",
            "Два дела се вишок. Спореди ги симптомите со деловите.",
        )
    else:
        office, *forms = FORMS[kind]
        tag = rng.randrange(120, 970)
        day = rng.randrange(12, 26)
        answer = [f"{form} {tag}/{rng.randrange(day - 4, day + 1)}" for form in forms]
        buttons = answer + [
            f"{forms[0]} {tag + 1}/{day}",
            f"{forms[2]} {tag}/{day - 5}",
            f"{forms[4]} {tag}/{day + 1}",
        ]
        rng.shuffle(buttons)
        clues = [
            f"{office} · предмет {tag} / ден {day}. Важат денес и 4 дена наназад.",
            f"{forms[0]} е прв документ. {forms[2]} е пред {forms[3]}.",
            f"{forms[1]} веднаш пред {forms[2]}. {forms[4]} на крај.",
        ]
        rule, hint = "Сложи ја папката по ред. Ознака = предмет/ден.", "Исфрли туѓ број, стар печат и иден датум."
    case.update(clues=clues, buttons=buttons, answer=answer, rule=rule, help=hint)
    return case


def adjust(case, idx):
    sign = 1 if idx < 3 else -1
    case["gauges"][idx % 3] += 2 * sign
    case["gauges"][(idx + 1) % 3] -= sign


def select(case, label):
    picked = case["picked"]
    if case["kind"] == "rollers":
        adjust(case, case["buttons"].index(label))
        picked.append(label)
    elif case["kind"] == "switch":
        lamps = set(case["lamps"])
        lamps.symmetric_difference_update(case["wiring"][case["buttons"].index(label)])
        case["lamps"] = sorted(lamps)
        if label in picked:
            picked.remove(label)
        else:
            picked.append(label)
    elif len(picked) < len(case["answer"]):
        picked.append(label)
    case["message"] = ""


def correct(case):
    if case["kind"] == "rollers":
        return not any(case["gauges"])
    if case["kind"] == "switch":
        return len(case["lamps"]) == 6
    return case["picked"] == case["answer"]
