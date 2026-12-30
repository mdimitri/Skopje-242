"""Procedural daily life for Skopje 242 NPCs: unique 100+ task schedules, POI/bench/transit/vehicle behaviors,
contextual approaches (explain / directions / help), and talk-to-anyone day-and-tasks chat.

All per-NPC life state lives in NpcLife.lives (keyed by Ped.pid) so Ped.__dict__ stays lean for trafficproc IPC.
"""
from dataclasses import dataclass
import sys
import math
import random

import actions
import bible_lines
import convo
import convo_lines
import vehicles
from frame_native import install
from street_profiles import ROLES
from street_profiles import STORIES
from street_profiles import DETAILS
from street_profiles import MOTIONS
from street_profiles import VOICES

# -------------------------------------------------------------------------------------- archetype -> life role
_ROLE_KEYWORDS = (
    ("kid", ("dete", "palavko", "mali", "ucenik", "trotinet dete")),
    ("elder", ("baba", "dedo", "penzioner")),
    ("student", ("student", "srednoskolec", "gimnazijalec", "skejter")),
    ("office", ("biznismen", "advokat", "administratorka", "bankar", "inzener", "programer", "menadzer", "politicar")),
    ("social", ("shmizla", "influenser", "hipster", "fitka", "bilder", "manekenka", "dj")),
    ("family", ("majka", "tatko", "tetkica", "domakinka", "nastavnica", "doktor", "sestra")),
    ("worker", ("radnik", "majstor", "dostavuvac", "glovo", "taksist", "burek", "boza", "mesar", "pekar", "komunalec")),
)

_CAR_OWN_PROB = {
    "office": 0.62,
    "family": 0.56,
    "worker": 0.52,
    "social": 0.44,
    "street": 0.38,
    "elder": 0.28,
    "student": 0.22,
    "kid": 0.0,
}

_CAR_LABELS = (
    "голфот", "опелот", "југото", "пежото", "шкодата", "реното",
    "фијатот", "пасатот", "корсата", "пунтото", "полото", "сеатот",
)

_FALLBACK_HOODS = (
    "Центар", "Дебар Маало", "Карпош", "Аеродром", "Кисела Вода",
    "Ново Лисиче", "Чаир", "Влае", "Капиштец", "Тафталиџе", "Автокоманда", "Ѓорче Петров",
)

_TEMPERAMENTS = (
    ("брза", "Малку сум во брзање денес"),
    ("опуштен", "Денес терам полека, без стрес"),
    ("муабетџија", "Баш ми требаше малку муабет попат"),
    ("уморен", "Од сабајле сум на нозе, ама се турка"),
    ("љубопитен", "Гледам што има ново низ градов"),
    ("практичен", "Си ги терам обврските една по една по список"),
)

_COMPASS = (
    "исток", "североисток", "север", "северозапад",
    "запад", "југозапад", "југ", "југоисток",
)


def role_of(arch_id):
    if arch_id in ROLES:
        return ROLES[arch_id].routine
    low = (arch_id or "").lower()
    for role, keys in _ROLE_KEYWORDS:
        if any(k in low for k in keys):
            return role
    if bible_lines.style_of(arch_id) == "kid":
        return "kid"
    return "street"


def compass_dir(dx, dy):
    """Macedonian 8-way compass bearing from vector (dx, dy) (+X east, +Y south/north depending on world)."""
    ang = math.atan2(-dy, dx)
    idx = int(round(ang / (math.pi / 4.0))) % 8
    return _COMPASS[idx]


@dataclass(frozen=True)
class Task:
    tid: str
    domain: str           # cafe | food | market | shop | money | public | health | school | culture | sport | play | sight | worship | bench | transit | car_take | car_park | car_check | fuel | night | hotel | neighborhood | action_cycle
    poi_cat: str          # world.pois category or "bench" | "transit" | "car" | "hood" | "action"
    target_name: str
    tx: float | None
    ty: float | None
    summary: str          # "да ..." Macedonian infinitive phrase describing the exact task
    actions: tuple        # 1..3 clip names from actions.CLIPS
    hours: tuple          # (start_hour, end_hour), wrapping allowed when start > end
    outdoor: bool
    help_kind: str        # "directions" | "help" | "explain"
    detail: str           # short extra flavor used in babble/help dialogue


# -------------------------------------------------------------------------------------- procedural intent banks
# Each entry: (verb_phrase, detail, actions_tuple, (h0, h1), outdoor, help_kind, allowed_roles_or_None)
# None for allowed_roles means all adult roles (kids are explicitly opted in via "kid").
_ADULT = frozenset(("elder", "student", "worker", "office", "social", "family", "street"))
_ALL = _ADULT | frozenset(("kid",))

_DOMAIN_INTENTS = {
    "cafe": (
        ("да испие утринско еспресо на раат", "без кафе не ми почнува денот", ("drink", "watch"), (6, 12), False, "explain", _ADULT),
        ("да се најде со друштво на макијато", "се договараме цела недела", ("drink", "phone", "wave"), (9, 21), False, "directions", _ADULT),
        ("да прочита вести покрај кафе", "да видам што се случува низ Скопје", ("drink", "screen"), (7, 16), False, "explain", _ADULT),
        ("да одговори на пораки со чаша вода и кафе", "телефонот не ми престана да ѕвони", ("text", "drink"), (9, 20), False, "explain", _ADULT),
        ("да земе кафе за носе попат", "имам уште три места да поминам", ("drink", "watch"), (7, 18), False, "directions", _ADULT),
        ("да се згрее со топол чај", "малку ме фати промаја", ("drink", "rub"), (7, 22), False, "explain", _ALL),
        ("да се напие свежа лимонада", "баш ми се пие нешто освежително", ("drink", "wipe"), (10, 21), False, "directions", _ALL),
        ("да помуабети со келнерот и да плати сметка", "редовен гостин сум таму", ("drink", "think"), (8, 22), False, "explain", _ADULT),
        ("да почека познаник пред кафулето", "ми касни десет минути", ("watch", "look", "phone"), (9, 22), True, "help", _ADULT),
        ("да земе топло какао", "една пауза добро ми доаѓа", ("drink", "belly"), (9, 20), False, "directions", _ALL),
        ("да проба нов колач во кафулето", "ми рекоа дека бил многу добар", ("eat", "drink"), (10, 21), False, "directions", _ALL),
        ("да седне на кратка пауза од гужвата", "само пет минути мир да фатам", ("drink", "yawn"), (11, 20), False, "explain", _ADULT),
    ),
    "food": (
        ("да земе топол бурек со месо и јогурт", "уште е жежок од тепсија", ("eat", "drink"), (6, 14), False, "directions", _ALL),
        ("да руча десетка со кромид", "од сабајле ми мириса скара", ("eat", "belly"), (11, 18), False, "directions", _ALL),
        ("да земе тост за на нога", "немам време за долг ручек", ("eat", "watch"), (8, 21), False, "explain", _ALL),
        ("да купи свеж леб и ѓеврек за дома", "дома ме чекаат со празна маса", ("eat", "look"), (6, 19), False, "directions", _ALL),
        ("да земе пита со сирење за ужина", "таман за да издржам до вечер", ("eat", "wipe"), (8, 17), False, "explain", _ALL),
        ("да нарача чорба за ручек", "ништо не крева како топла чорба", ("eat", "drink"), (11, 16), False, "directions", _ADULT),
        ("да земе пица на парче", "брзо и сигурно", ("eat", "text"), (11, 23), False, "explain", _ALL),
        ("да купи баклава или тулумби за гости", "вечерва ми доаѓаат роднини", ("look", "think"), (10, 21), False, "help", _ALL),
        ("да земе сладолед на топки", "секогаш има место за сладолед", ("eat", "wipe"), (11, 22), True, "directions", _ALL),
        ("да провери дневно мени за ручек", "гледам дали има нешто домашно", ("peer", "think"), (11, 15), False, "explain", _ADULT),
        ("да земе вечера за носе", "денес не ми се готви дома", ("watch", "phone"), (17, 23), False, "directions", _ADULT),
        ("да купи пастрмајлија со друштво", "се договоривме уште од вчера", ("eat", "clap"), (12, 22), False, "directions", _ALL),
    ),
    "market": (
        ("да купи свежи домати и пиперки на пазар", "салата без добар домат не бива", ("look", "peer"), (6, 15), True, "directions", _ALL),
        ("да се исценка за сезонско овошје", "цените скокнаа ама се наоѓа добро", ("think", "hips"), (7, 15), True, "help", _ADULT),
        ("да земе сирење и маслинки од тезга", "знам точно кај кој продавач се најдобри", ("peer", "look"), (7, 15), True, "directions", _ADULT),
        ("да купи свеж магдонос и кромид за ручек", "само тоа ми фали за манџата", ("look", "watch"), (7, 15), True, "explain", _ALL),
        ("да земе ореви и суво овошје", "за дома, за со кафе", ("peer", "think"), (8, 16), True, "directions", _ALL),
        ("да провери цени на зеленчук низ тезгите", "прво правам круг, после купувам", ("look", "scratch"), (7, 14), True, "explain", _ADULT),
        ("да купи цвеќе за на тераса", "да заличи малку балконот", ("look", "heart"), (8, 16), True, "directions", _ALL),
        ("да земе тегла домашен мед", "за имунитет, проверен човек го продава", ("peer", "phone"), (7, 15), True, "help", _ADULT),
        ("да купи полна торба намирници за неделата", "тешки се кесите ама барем сум мирен", ("back", "look"), (7, 15), True, "help", _ADULT),
        ("да земе свежи јагоди или цреши", "мирисаат од далеку", ("eat", "look"), (8, 16), True, "directions", _ALL),
    ),
    "shop": (
        ("да купи ситници за дома во продавница", "секогаш фали по нешто ситно", ("look", "screen"), (8, 21), False, "directions", _ALL),
        ("да разгледа нови патики на излог", "стариве веќе ми попуштија", ("peer", "think"), (9, 21), False, "explain", _ALL),
        ("да купи батерии и полнач", "стариот кабел прекина баш денес", ("look", "facepalm"), (9, 20), False, "directions", _ALL),
        ("да земе подарок за роденден", "вечер сме на прослава, а уште немам ништо", ("think", "scratch"), (9, 20), False, "help", _ALL),
        ("да купи тетратка и пенкала", "ми требаат за белешки", ("look", "screen"), (8, 20), False, "directions", _ALL),
        ("да замени купена маица за друг број", "дома видов дека ми е тесна", ("watch", "hips"), (10, 20), False, "help", _ADULT),
        ("да купи вода и грицки за по пат", "да имам нешто во ранец", ("drink", "look"), (8, 22), False, "explain", _ALL),
        ("да провери попусти во дуќанот", "слушнав имало сезонско намаление", ("peer", "phone"), (10, 21), False, "directions", _ALL),
        ("да купи алат и завртки за поправка", "вратата дома ми чкрипи цел месец", ("think", "look"), (8, 19), False, "directions", _ADULT),
        ("да земе стрип или книга од трафика", "за читање пред спиење", ("screen", "look"), (8, 21), False, "directions", _ALL),
        ("да купи чоколадо и сок", "мало задоволство за попладне", ("eat", "look"), (8, 21), False, "explain", _ALL),
        ("да спореди цени пред да купи", "не се фрлаат пари без проверка", ("think", "peer"), (9, 20), False, "explain", _ADULT),
    ),
    "money": (
        ("да извади денари од банкомат", "ми треба кеш за пазар и кафе", ("screen", "watch"), (7, 22), False, "directions", _ADULT),
        ("да плати сметка за струја и вода", "да не ми дојде опомена", ("watch", "facepalm"), (8, 16), False, "directions", _ADULT),
        ("да провери состојба на сметка", "да видам дали легнала платата", ("screen", "think"), (8, 18), False, "explain", _ADULT),
        ("да уплати рата на шалтер", "секогаш има гужва баш кога одам јас", ("hips", "watch"), (8, 16), False, "help", _ADULT),
        ("да смени евра во менувачница", "ми требаат ситни денари", ("look", "watch"), (8, 20), False, "directions", _ADULT),
        ("да подигне нова картичка од банка", "старата ми истече месецов", ("watch", "phone"), (8, 16), False, "directions", _ADULT),
        ("да прати пари на роднина", "ветив дека ќе завршам денес", ("phone", "screen"), (8, 16), False, "explain", _ADULT),
        ("да провери дали стигнала пензијата", "секој први иста песна", ("watch", "think"), (8, 15), False, "directions", frozenset(("elder",))),
    ),
    "public": (
        ("да извади извод од шалтер", "ми рекоа фали уште еден печат", ("facepalm", "watch"), (8, 16), False, "help", _ADULT),
        ("да поднесе барање во општина", "се надевам нема да ме вратат за утре", ("hips", "think"), (8, 16), False, "directions", _ADULT),
        ("да подигне пратка од пошта", "ми стигна ливче во сандаче", ("watch", "look"), (8, 18), False, "directions", _ADULT),
        ("да испрати препорачано писмо", "мора да стигне до петок", ("think", "watch"), (8, 17), False, "explain", _ADULT),
        ("да завери документ на шалтер", "уште од сабајле собирам хартии", ("scratch", "watch"), (8, 16), False, "help", _ADULT),
        ("да праша за ред и бројче", "шалтериве секогаш се полни", ("peer", "hips"), (8, 16), False, "explain", _ADULT),
        ("да пријави дефект на улично светло", "три вечери темница ни е пред зграда", ("phone", "point"), (8, 16), False, "explain", _ADULT),
    ),
    "health": (
        ("да подигне рецепт во аптека", "морам да ги земам на време", ("watch", "look"), (8, 21), False, "directions", _ALL),
        ("да купи витамини и чај за настинка", "да не ме фати вирусов", ("look", "think"), (8, 21), False, "directions", _ALL),
        ("да оди на редовна контрола", "само да проверам притисок и крвна слика", ("watch", "heart"), (7, 18), False, "directions", _ALL),
        ("да земе фластери и крем од аптека", "се изгребав сабајлево", ("look", "wipe"), (8, 21), False, "explain", _ALL),
        ("да закаже преглед на шалтер", "телефонски никој не крева", ("phone", "facepalm"), (7, 17), False, "help", _ADULT),
        ("да посети познаник во клиника", "му носам овошје и сок", ("watch", "heart"), (10, 19), False, "directions", _ADULT),
        ("да праша аптекар за совет", "подобро да прашам отколку на памет", ("think", "look"), (8, 20), False, "explain", _ALL),
    ),
    "school": (
        ("да стигне на час пред ѕвонче", "ако задоцнам пак ќе ме запишат", ("watch", "screen"), (7, 19), False, "directions", frozenset(("student", "kid", "family"))),
        ("да однесе домашна и проекти", "цела вечер ги спремав", ("screen", "yawn"), (7, 18), False, "explain", frozenset(("student", "kid"))),
        ("да почека дете пред училиште", "сега треба да излезат од смена", ("watch", "look", "wave"), (11, 19), True, "explain", frozenset(("family", "elder"))),
        ("да позајми книга од библиотека", "ми треба за семинарска", ("think", "look"), (8, 19), False, "directions", _ALL),
        ("да се најде со другари во школскиот двор", "имаме договор после часови", ("wave", "text"), (10, 19), True, "directions", frozenset(("student", "kid"))),
        ("да заврши администрација во студентски прашања", "секогаш фали уште еден потпис", ("facepalm", "watch"), (8, 16), False, "help", frozenset(("student", "office"))),
        ("да повтори белешки пред испит", "главата ми е полна со податоци", ("screen", "scratch"), (8, 20), False, "explain", frozenset(("student", "kid"))),
    ),
    "culture": (
        ("да погледне изложба во галерија", "сакам да видам што изложиле", ("look", "think"), (10, 20), False, "directions", _ALL),
        ("да купи билети за претстава", "за викенд да излеземе малку", ("watch", "phone"), (10, 20), False, "directions", _ADULT),
        ("да се прошета околу музејот", "убаво е за кратка прошетка", ("look", "peer"), (9, 20), True, "explain", _ALL),
        ("да направи фотографија пред фасадата", "светлото денес е одлично", ("selfie", "look"), (9, 20), True, "help", _ALL),
        ("да разгледа репертоар за вечер", "гледам дали има концерт или филм", ("peer", "screen"), (10, 21), False, "directions", _ALL),
        ("да се сретне со пријател пред театарот", "договорени сме пред главниот влез", ("watch", "wave"), (16, 22), True, "directions", _ALL),
    ),
    "sport": (
        ("да се истегне пред тренинг", "мора добро загревање", ("stretch", "wipe"), (6, 21), True, "explain", _ALL),
        ("да одработи тренинг во сала", "трипати неделно не прескокнувам", ("stretch", "wipe"), (7, 22), False, "directions", _ALL),
        ("да погледне натпревар на теренот", "секогаш има добра атмосфера", ("clap", "look"), (10, 22), True, "directions", _ALL),
        ("да истрча неколку круга за кондиција", "малку воздух и движење", ("stretch", "hips"), (6, 21), True, "explain", _ALL),
        ("да испие вода по вежбање", "добар тренинг падна денес", ("drink", "wipe"), (7, 22), True, "explain", _ALL),
        ("да се најде со екипата за баскет", "фали уште еден за три на три", ("wave", "clap"), (13, 21), True, "help", _ALL),
    ),
    "play": (
        ("да прошета покрај игралиштето", "убава врева и живот има тука", ("look", "wave"), (9, 20), True, "explain", _ALL),
        ("да поигра со другари во паркот", "најдобро е надвор кога е убаво времето", ("clap", "stretch"), (9, 20), True, "explain", frozenset(("kid", "student"))),
        ("да ги нагледува децата додека играат", "да не се удрат на лулашките", ("look", "watch"), (9, 20), True, "explain", frozenset(("family", "elder"))),
        ("да здивне под сенка покрај паркот", "малку зеленило да одмори очи", ("stretch", "yawn"), (10, 20), True, "explain", _ALL),
        ("да нахрани птици покрај патеката", "секогаш носам малку трошки", ("look", "heart"), (8, 19), True, "explain", _ALL),
    ),
    "sight": (
        ("да направи селфи кај знаменитоста", "да пратам слика на друштвото", ("selfie", "wave"), (8, 22), True, "help", _ALL),
        ("да ја разгледа архитектурата одблизу", "секојпат забележувам нов детаљ", ("pointup", "look"), (8, 21), True, "explain", _ALL),
        ("да покаже местото на познаник по телефон", "му објаснувам каде точно стојам", ("phone", "point"), (9, 21), True, "explain", _ALL),
        ("да застане на минутка кај споменикот", "добро место за ориентација", ("look", "peer"), (8, 22), True, "directions", _ALL),
        ("да се сретне со некој кај познатото место", "сите знаат каде е, нема утка", ("watch", "look"), (9, 22), True, "directions", _ALL),
    ),
    "worship": (
        ("да запали свеќа за здравје", "убав обичај кога поминувам одовде", ("heart", "think"), (7, 19), False, "directions", _ALL),
        ("да застане во тишина во дворот", "пет минути мир од градската бучава", ("heart", "look"), (7, 20), True, "explain", _ALL),
        ("да разгледа стариот двор и фасадата", "има посебна мирна атмосфера", ("peer", "pointup"), (8, 19), True, "explain", _ALL),
        ("да се поздрави со соседите пред влезот", "секогаш среќавам некој познат", ("wave", "heart"), (8, 18), True, "explain", _ALL),
    ),
    "fuel": (
        ("да провери притисок во гумите", "едната гума ми делува мека", ("bend", "look"), (7, 22), True, "help", _ADULT),
        ("да земе кафе и течност за стакла на пумпа", "попат ми е пред да тргнам", ("drink", "look"), (6, 23), False, "directions", _ADULT),
        ("да провери цена на гориво", "пак се сменија цените од понеделник", ("peer", "facepalm"), (7, 23), True, "explain", _ADULT),
        ("да купи грицки на бензинска", "отворено е нон-стоп", ("eat", "watch"), (0, 24), False, "directions", _ALL),
    ),
    "night": (
        ("да излезе на вечерна пијачка", "после долг ден заслужувам одмор", ("drink", "wave"), (19, 4), False, "directions", frozenset(("student", "office", "social", "street", "worker"))),
        ("да послуша жива музика вечерва", "свири добар бенд во локалот", ("clap", "drink"), (20, 4), False, "directions", frozenset(("student", "office", "social", "street"))),
        ("да се собере со екипата пред клубот", "чекам уште двајца да стигнат", ("phone", "watch", "wave"), (20, 4), True, "explain", frozenset(("student", "social", "street"))),
        ("да се разлади на воздух пред локалот", "внатре е полна гужва", ("stretch", "look"), (20, 4), True, "explain", frozenset(("student", "office", "social", "street"))),
    ),
    "hotel": (
        ("да пречека гостин пред хотелот", "доаѓа од пат, треба да го однесам на ручек", ("watch", "wave"), (8, 22), True, "directions", _ADULT),
        ("да остави порака на рецепција", "само кратко да предадам плик", ("phone", "watch"), (8, 21), False, "directions", _ADULT),
        ("да седне на кафе во лобито", "мирно е за разговор", ("drink", "think"), (9, 21), False, "explain", _ADULT),
    ),
    "bench": (
        ("да седне на клупа и да ги одмори нозете", "цел ден шетам низ градот", ("yawn", "stretch"), (7, 23), True, "explain", _ALL),
        ("да погледне пораки на телефон седнат на клупа", "на мир да одговорам на сите", ("text", "screen"), (8, 22), True, "explain", _ALL),
        ("да ги гледа минувачите од клупата", "најинтересно кино во Скопје е улицата", ("look", "think"), (8, 22), True, "explain", _ALL),
        ("да фати малку сонце на клупа", "убаво грее денес", ("stretch", "heart"), (8, 19), True, "explain", _ALL),
        ("да испие вода и да здивне на клупа", "малку пауза пред следната обврска", ("drink", "wipe"), (8, 22), True, "explain", _ALL),
        ("да почека пријател на клупата", "тука секогаш се наоѓаме", ("watch", "look"), (8, 22), True, "help", _ALL),
        ("да си го испланира остатокот од денот на клупа", "уште неколку места имам на ум", ("think", "scratch"), (8, 22), True, "explain", _ALL),
        ("да одмори грб пет минути на клупа", "тешки обврски денес", ("back", "yawn"), (8, 22), True, "explain", _ALL),
    ),
    "transit": (
        ("да фати ЈСП автобус кон друга населба", "само да не ми избега пред нос", ("watch", "look"), (6, 23), True, "directions", _ALL),
        ("да почека автобус на постојката", "гледам на саат, треба да дојде секој момент", ("watch", "hips"), (6, 23), True, "help", _ALL),
        ("да провери возен ред на станицата", "да видам кој број оди најбрзо", ("peer", "screen"), (6, 23), True, "directions", _ALL),
        ("да се вози со автобус накај дома", "да не одам пешки цел пат", ("watch", "yawn"), (12, 23), True, "explain", _ALL),
        ("да фати превоз до центарот", "со автобус побрзо ќе стигнам отколку да барам паркинг", ("watch", "phone"), (6, 22), True, "directions", _ALL),
        ("да смени линија на автобуската", "префрлам од еден на друг автобус", ("look", "watch"), (7, 22), True, "help", _ALL),
    ),
    "car_take": (
        ("да си го земе паркираниот автомобил и да тргне", "доста одев пешки, време е за возење", ("look", "watch"), (6, 23), True, "explain", _ADULT),
        ("да запали кола и да оди по обврски", "треба да поминам на другиот крај од градот", ("phone", "look"), (7, 22), True, "directions", _ADULT),
        ("да седне зад волан и да се врати накај маало", "паркингот ми е полн, а време е да тргнам", ("watch", "stretch"), (10, 23), True, "explain", _ADULT),
        ("да ја премести колата во друга населба", "овде веќе завршив работа", ("look", "hips"), (8, 22), True, "explain", _ADULT),
    ),
    "car_check": (
        ("да ги провери бравите и светлата на паркираната кола", "да видам да не сум оставил светла вклучени", ("bend", "look"), (7, 23), True, "explain", _ADULT),
        ("да избрише шофершајбна на паркираното возило", "прашина се насобрала од улицата", ("wipe", "look"), (7, 21), True, "explain", _ADULT),
        ("да провери дали добро паркирал", "да не зафаќа место на комшиите", ("peer", "hips"), (7, 22), True, "help", _ADULT),
        ("да земе нешто заборавено од багажникот", "си ја оставив торбата внатре", ("bend", "scratch"), (7, 22), True, "explain", _ADULT),
    ),
    "neighborhood": (
        ("да прошета низ маалото да фати свеж воздух", "убаво е да се раздвижам малку", ("look", "stretch"), (7, 22), True, "explain", _ALL),
        ("да помине покрај старите згради во населбата", "овде пораснав, секое ќоше го знам", ("look", "point"), (8, 21), True, "explain", _ALL),
        ("да оди на гости кај роднини во населбата", "ветив дека ќе наминам на кафе", ("watch", "phone"), (9, 21), True, "directions", _ALL),
        ("да прошета пешки до соседната населба", "поубаво пешки отколку во гужва", ("stretch", "look"), (7, 21), True, "directions", _ALL),
        ("да провери што ново се отворило во маалото", "секој месец има по некој нов дуќан", ("peer", "look"), (9, 21), True, "explain", _ALL),
        ("да се врати полека кон своето маало", "уште малку и завршувам за денес", ("watch", "yawn"), (13, 23), True, "explain", _ALL),
    ),
    "action_cycle": (
        ("да застане на тротоар и да заврши важен телефонски разговор", "не можев да слушам додека одев", ("phone", "think", "look"), (7, 22), True, "explain", _ALL),
        ("да провери пораки и да се ориентира каде да оди следно", "да видам што е најблиску", ("text", "look", "watch"), (7, 22), True, "directions", _ALL),
        ("да се истегне и да го протресе заморот", "цел ден седам, ми треба движење", ("stretch", "back", "yawn"), (8, 22), True, "explain", _ALL),
        ("да ги намести очилата и да разгледа наоколу", "сонцето баш ми бие в очи", ("glasses", "peer", "look"), (8, 20), True, "explain", _ALL),
        ("да направи пауза со цигара настрана од гужвата", "само две минути и продолжувам", ("smoke", "watch", "look"), (8, 23), True, "explain", frozenset(("worker", "street", "office", "social"))),
        ("да си ја среди косата и да провери колку е часот", "да бидам среден за средбата", ("hair", "watch", "look"), (8, 22), True, "explain", _ALL),
        ("да размисли што заборавил да купи", "сигурно испуштив нешто од списокот", ("think", "scratch", "facepalm"), (8, 21), True, "help", _ALL),
        ("да мавне на познаник од спротивната страна на улицата", "ми се чини дека го видов комшијата", ("wave", "peer", "look"), (8, 21), True, "explain", _ALL),
    ),
}

_DOMAIN_TO_POI_CAT = {
    "cafe": "cafe",
    "food": "food",
    "market": "market",
    "shop": "shop",
    "money": "money",
    "public": "public",
    "health": "health",
    "school": "school",
    "culture": "culture",
    "sport": "sport",
    "play": "play",
    "sight": "sight",
    "worship": "worship",
    "fuel": "fuel",
    "night": "night",
    "hotel": "hotel",
    "bench": "bench",
    "transit": "transit",
    "car_take": "car",
    "car_check": "car",
    "neighborhood": "hood",
    "action_cycle": "action",
}

# Role weights over domains so each archetype naturally prefers logical activities
_ROLE_WEIGHTS = {
    "elder": {"market": 3.0, "bench": 3.0, "health": 2.5, "worship": 2.2, "transit": 2.4, "public": 2.0, "food": 1.6, "neighborhood": 2.0, "cafe": 1.4, "money": 1.6, "play": 1.3},
    "student": {"school": 3.0, "cafe": 2.8, "food": 2.4, "transit": 2.2, "sport": 2.0, "culture": 1.8, "shop": 1.8, "bench": 1.6, "night": 1.6, "sight": 1.5, "action_cycle": 1.6},
    "worker": {"food": 2.8, "cafe": 2.2, "shop": 2.2, "fuel": 2.0, "car_take": 2.0, "car_check": 1.8, "money": 1.8, "public": 1.6, "bench": 1.6, "transit": 1.6},
    "office": {"cafe": 3.0, "money": 2.6, "public": 2.4, "food": 2.0, "car_take": 2.2, "car_check": 1.6, "shop": 1.8, "hotel": 1.6, "culture": 1.5, "night": 1.3, "action_cycle": 1.8},
    "social": {"cafe": 3.2, "shop": 2.6, "sight": 2.4, "sport": 2.2, "culture": 2.0, "night": 2.2, "food": 1.8, "car_take": 1.6, "action_cycle": 2.0},
    "family": {"market": 2.8, "shop": 2.4, "school": 2.2, "play": 2.2, "health": 2.0, "food": 2.0, "money": 1.8, "car_take": 2.0, "bench": 1.6, "neighborhood": 1.8},
    "street": {"food": 2.6, "cafe": 2.4, "sport": 2.0, "bench": 2.2, "transit": 2.0, "night": 1.8, "shop": 1.8, "car_take": 1.8, "neighborhood": 2.0, "action_cycle": 1.8},
    "kid": {"play": 3.2, "school": 2.8, "food": 2.4, "sport": 2.4, "sight": 2.0, "bench": 2.0, "shop": 1.8, "cafe": 1.6, "transit": 1.5, "culture": 1.6, "neighborhood": 1.8, "action_cycle": 1.6},
}

_MODIFIERS = (
    "пред гужвата", "на кратко", "попат", "без брзање", "пред да се стемни",
    "додека е отворено", "уште денес", "за душа", "по договор", "со список в рака",
    "како и секој ден", "пред следниот состанок", "за промена", "на раат",
)

_KID_MODIFIERS = (
    "после часови", "со другарите", "на кратко", "попат", "без брзање",
    "додека е светло", "за забава", "по договор", "пред да оди дома", "за промена",
)


def _hour_ok(hour, window):
    h0, h1 = window
    if h0 == 0 and h1 == 24:
        return True
    if h0 <= h1:
        return h0 <= hour <= h1
    return hour >= h0 or hour <= h1


# -------------------------------------------------------------------------------------- spatial index of world anchors
class WorldIndex:
    CELL = 140.0

    def __init__(self, pois_list, places_obj, transit_obj):
        self.by_cat = {}          # cat -> [(x, y, name), ...]
        self.poi_cells = {}       # (cx, cy) -> [(category, record), ...]
        self.poi_hoods = {}       # immutable named destinations only, never actor positions
        self.benches = []         # [(x, y, name), ...]
        self.bench_cells = {}
        self.stops = []           # [(idx, x, y, name), ...]
        self.stop_cells = {}
        self.hoods = []           # [(name, x, y), ...]
        self._places = places_obj

        for p in pois_list or ():
            if len(p) < 4:
                continue
            x, y, cat, name = float(p[0]), float(p[1]), str(p[2]), str(p[3] or "").strip()
            cell = (int(x // self.CELL), int(y // self.CELL))
            if cat == "bench":
                rec = (x, y, name or "клупа во парк")
                self.benches.append(rec)
                self.bench_cells.setdefault(cell, []).append(rec)
            elif name:
                rec = (x, y, name)
                self.by_cat.setdefault(cat, []).append(rec)
                self.poi_cells.setdefault(cell, []).append((cat, rec))

        stops = getattr(transit_obj, "stops", None) or ()
        for idx, st in enumerate(stops):
            sx, sy = float(st[0]), float(st[1])
            sname = (st[6] if len(st) > 6 and st[6] else f"ЈСП станица #{idx + 1}")
            rec = (idx, sx, sy, str(sname))
            self.stops.append(rec)
            cell = (int(sx // self.CELL), int(sy // self.CELL))
            self.stop_cells.setdefault(cell, []).append(rec)

        for rec in getattr(places_obj, "list", None) or ():
            if len(rec) >= 3 and rec[0]:
                self.hoods.append((str(rec[0]), float(rec[1]), float(rec[2])))
        if not self.hoods:
            self.hoods = [(nm, (i - 6) * 260.0, ((i % 4) - 1.5) * 240.0) for i, nm in enumerate(_FALLBACK_HOODS)]

    def hood_at(self, x, y):
        if self._places is not None and hasattr(self._places, "where"):
            nm = self._places.where(x, y)
            if nm:
                return nm
        best, bd = self.hoods[0][0], 1e18
        for nm, hx, hy in self.hoods:
            d = (hx - x) ** 2 + (hy - y) ** 2
            if d < bd:
                best, bd = nm, d
        return best

    def poi_pools(self, x, y, max_d, top_k, category=None):
        """One ordered cell walk for an entire schedule. Equal distances keep map order within each cell."""
        cx, cy = int(x // self.CELL), int(y // self.CELL)
        rad = max(1, int(math.ceil(max_d / self.CELL)))
        max_d2 = max_d * max_d
        groups = {}
        for ix in range(cx - rad, cx + rad + 1):
            for iy in range(cy - rad, cy + rad + 1):
                for cat, rec in self.poi_cells.get((ix, iy), ()):
                    if category is not None and cat != category:
                        continue
                    dx, dy = rec[0] - x, rec[1] - y
                    d2 = dx ** 2 + dy ** 2
                    if d2 <= max_d2:
                        groups.setdefault(cat, []).append((d2, rec))
        pools = {}
        for cat, cand in groups.items():
            cand.sort(key=lambda t: t[0])
            pools[cat] = [r for _, r in cand[:top_k]]
        return pools

    def nearest_poi(self, cat, x, y, max_d=420.0, rng=None, top_k=6):
        pool = self.poi_pools(x, y, max_d, top_k, cat).get(cat, self.by_cat.get(cat))
        if not pool:
            return None
        return rng.choice(pool) if rng is not None else pool[0]

    def poi_hood(self, x, y):
        key = (x, y)
        if key not in self.poi_hoods:
            self.poi_hoods[key] = self.hood_at(x, y)
        return self.poi_hoods[key]

    def nearest_bench(self, x, y, max_d=240.0, rng=None):
        cx, cy = int(x // self.CELL), int(y // self.CELL)
        rad = max(1, int(math.ceil(max_d / self.CELL)))
        max_d2 = max_d * max_d
        cand = []
        for ix in range(cx - rad, cx + rad + 1):
            for iy in range(cy - rad, cy + rad + 1):
                for rec in self.bench_cells.get((ix, iy), ()):
                    d2 = (rec[0] - x) ** 2 + (rec[1] - y) ** 2
                    if 4.0 <= d2 <= max_d2:
                        cand.append((d2, rec))
        if not cand:
            return None
        cand.sort(key=lambda t: t[0])
        pick_pool = [r for _, r in cand[:4]]
        return rng.choice(pick_pool) if rng is not None else pick_pool[0]

    def nearest_stop(self, x, y, max_d=260.0):
        cx, cy = int(x // self.CELL), int(y // self.CELL)
        rad = max(1, int(math.ceil(max_d / self.CELL)))
        max_d2 = max_d * max_d
        best, bd = None, max_d2
        for ix in range(cx - rad, cx + rad + 1):
            for iy in range(cy - rad, cy + rad + 1):
                for rec in self.stop_cells.get((ix, iy), ()):
                    d2 = (rec[1] - x) ** 2 + (rec[2] - y) ** 2
                    if d2 < bd:
                        best, bd = rec, d2
        return best


install(sys.modules[__name__], WorldIndex)


# -------------------------------------------------------------------------------------- per-NPC procedural 100+ task generator
MIN_TASKS_PER_NPC = 105


def build_profile_and_tasks(pid, arch, x, y, index):
    """Build a unique personal identity and >= 105 unique, logically coherent world-anchored tasks for an NPC."""
    arch_id = vehicles.PED_IDS[arch % len(vehicles.PED_IDS)]
    role = role_of(arch_id)
    rng = random.Random(((pid * 2654435761) ^ ((arch + 17) * 40503)) & 0xFFFFFFFF)

    hoods = index.hoods
    home_rec = rng.choice(hoods)
    work_rec = rng.choice([h for h in hoods if h[0] != home_rec[0]] or hoods)
    owns_car = rng.random() < _CAR_OWN_PROB.get(role, 0.35)
    car_label = rng.choice(_CAR_LABELS) if owns_car else ""
    temp_name, temp_line = rng.choice(_TEMPERAMENTS)

    weights = _ROLE_WEIGHTS.get(role, _ROLE_WEIGHTS["street"])
    # Gather eligible (domain, intent) pairs for this role
    eligible = []
    for dom, intents in _DOMAIN_INTENTS.items():
        if dom in ("car_take", "car_check") and not owns_car:
            continue
        if dom == "car_take" and role == "kid":
            continue
        for intent in intents:
            allowed_roles = intent[6]
            if role in allowed_roles:
                eligible.append((dom, intent, weights.get(dom, 1.0)))

    rng.shuffle(eligible)
    mods = _KID_MODIFIERS if role == "kid" else _MODIFIERS
    tasks = []
    used_summaries = set()
    pools = {}

    def _make_task(dom, intent, pass_idx):
        verb, detail, clips, hours, outdoor, help_kind, _ = intent
        cat = _DOMAIN_TO_POI_CAT[dom]
        tx = ty = None
        if dom == "bench":
            b = index.nearest_bench(x, y, max_d=280.0, rng=rng)
            if b is not None:
                tx, ty, tname = b[0], b[1], b[2]
            else:
                h = rng.choice(hoods)
                tname = f"клупа во {h[0]}"
            place_phrase = f"на {tname}" if "клупа" in tname.lower() else f"кај {tname}"
        elif dom == "transit":
            st = index.nearest_stop(x, y, max_d=320.0)
            dest_h = rng.choice(hoods)[0]
            if st is not None:
                tx, ty, tname = st[1], st[2], st[3]
            else:
                tname = f"станицата кон {dest_h}"
            place_phrase = f"од {tname} кон {dest_h}"
        elif dom in ("car_take", "car_check"):
            dest_h = rng.choice((home_rec[0], work_rec[0], rng.choice(hoods)[0]))
            tname = f"{car_label} (кон {dest_h})"
            place_phrase = f"со {car_label} кон {dest_h}"
        elif dom == "neighborhood":
            h = rng.choice(hoods)
            tx, ty, tname = h[1], h[2], h[0]
            place_phrase = f"во {tname}"
        elif dom == "action_cycle":
            h = rng.choice((home_rec, work_rec, rng.choice(hoods)))
            tname = f"улица во {h[0]}"
            place_phrase = f"низ {h[0]}"
        else:
            radius = 520.0 if pass_idx == 0 else 1800.0
            if radius not in pools:
                pools[radius] = index.poi_pools(x, y, radius, 10)
            # Draw separately for every intent, including the original citywide fallback.
            choices = pools[radius].get(cat, index.by_cat.get(cat))
            if choices:
                tx, ty, tname = rng.choice(choices)
                hood_nm = index.poi_hood(tx, ty)
                place_phrase = f"кај „{tname}“ ({hood_nm})"
            else:
                h = rng.choice(hoods)
                tx, ty, tname = h[1], h[2], h[0]
                place_phrase = f"во {tname}"

        mod = "" if pass_idx == 0 else f" ({rng.choice(mods)})"
        summary = f"{verb} {place_phrase}{mod}"
        if summary in used_summaries:
            # Pair with a distinct neighborhood/modifier so every task remains unique and logical
            extra_h = rng.choice(hoods)[0]
            summary = f"{verb} {place_phrase} — {rng.choice(mods)} од {extra_h}"
            if summary in used_summaries:
                return None
        used_summaries.add(summary)
        tid = f"{pid}:{dom}:{len(used_summaries) - 1}"
        return Task(
            tid=tid,
            domain=dom,
            poi_cat=cat,
            target_name=tname,
            tx=tx,
            ty=ty,
            summary=summary,
            actions=clips,
            hours=hours,
            outdoor=outdoor,
            help_kind=help_kind,
            detail=detail,
        )

    # Pass 0: weighted sample across all eligible intents for maximum variety
    pass_idx = 0
    guard = 0
    while len(tasks) < MIN_TASKS_PER_NPC and guard < 6:
        order = list(eligible)
        # Weighted shuffle so archetype-appropriate domains dominate early slots
        order.sort(key=lambda item: -rng.random() ** (1.0 / max(0.2, item[2])))
        for dom, intent, _w in order:
            t = _make_task(dom, intent, pass_idx)
            if t is not None:
                tasks.append(t)
                if len(tasks) >= MIN_TASKS_PER_NPC + 10:
                    break
        pass_idx += 1
        guard += 1

    # The first two entries seed earlier activities. Start today's agenda
    # with a time-gated personal routine before regular neighbourhood errands.
    follow_ups = {}
    if arch_id in ROLES:
        spec, story = ROLES[arch_id], STORIES[arch_id]
        h = spec.hour
        detail, move = DETAILS[arch_id], MOTIONS[arch_id]
        first, second, last = move.moves.split()[:3]

        def personal(dom, verb, line, clips, window, help_kind="explain"):
            return _make_task(dom, (verb, line.rstrip(".!?"), clips, window,
                              dom in ("sight", "play"), help_kind, _ADULT), 0)

        routine = [
            personal(spec.domain, story.prepare, detail.gripe, (first, move.name),
                     (h - 3, h - 1), "directions"),
            personal(spec.domain, story.task, story.problem, (spec.gesture, second),
                     (h, h + 3), "help"),
            personal(spec.domain, story.finish, story.aside, (last, spec.gesture),
                     ((h + 4) % 24, (h + 7) % 24)),
            personal(spec.domain, detail.extra, detail.joke, (move.name, first),
                     ((h - 5) % 24, (h - 4) % 24)),
        ]
        tasks[2:2] = routine
        # Both outcomes are anchored at generation time, but only the one
        # selected in conversation enters the active queue.
        follow_ups = {
            "help": personal(spec.domain, detail.follow_up, story.response,
                             (move.name, "thumbs"), (0, 24)),
            "alternative": personal(detail.destination, detail.detour, detail.reply,
                                    (second, move.name, "wave"), (0, 24)),
        }

    profile = {
        "arch_id": arch_id,
        "follow_ups": follow_ups,
        "pid": pid,
        "role": role,
        "is_kid": role == "kid",
        "home": home_rec[0],
        "work": work_rec[0],
        "owns_car": owns_car,
        "car_label": car_label,
        "temperament": temp_name,
        "temp_line": temp_line,
    }
    return profile, tasks


# -------------------------------------------------------------------------------------- live state per NPC
class NpcState:
    __slots__ = (
        "profile", "tasks", "idx", "current", "done", "phase", "timer",
        "act_step", "goal", "car_body", "stop_idx", "helped", "last_babble_t",
        "route_fail", "next_replan", "encounter_kind",
    )

    def __init__(self, profile, tasks, hour, raining, rng):
        self.profile = profile
        self.tasks = tasks
        self.idx = 0
        self.done = []          # list[Task] already completed today (seeded with 1-2 earlier tasks for rich chat)
        self.phase = "travel"   # travel | poi_act | bench_sit | bus_take | car_take | action_cycle
        self.timer = 0.0
        self.act_step = 0
        self.goal = None        # (tx, ty)
        self.car_body = None
        self.stop_idx = None
        self.helped = False
        self.last_babble_t = 0.0
        self.route_fail = 0
        self.next_replan = 0.0
        self.encounter_kind = "explain"
        # Seed 2 earlier tasks from their list so they already have a "day so far" to babble about
        for _ in range(2):
            if self.idx < len(self.tasks):
                self.done.append(self.tasks[self.idx])
                self.idx += 1
        self.current = self.pick_next(hour, raining, rng)

    def pick_next(self, hour, raining, rng):
        n = len(self.tasks)
        best = None
        for offset in range(n):
            t = self.tasks[(self.idx + offset) % n]
            if not _hour_ok(hour, t.hours):
                continue
            if raining and t.outdoor and not (self.helped and offset == 0) and rng.random() < 0.72:
                continue
            self.idx = (self.idx + offset + 1) % n
            best = t
            break
        if best is None:
            best = self.tasks[self.idx % n]
            self.idx = (self.idx + 1) % n
        self.current = best
        self.phase = "travel"
        self.timer = 0.0
        self.act_step = 0
        self.goal = (best.tx, best.ty) if best.tx is not None and best.ty is not None else None
        self.car_body = None
        self.stop_idx = None
        self.helped = False
        self.route_fail = 0
        self.encounter_kind = best.help_kind
        return best

    def upcoming(self, count=3):
        n = len(self.tasks)
        return [self.tasks[(self.idx + i) % n] for i in range(min(count, n))]


# -------------------------------------------------------------------------------------- interactive life conversation
class LifeConvo:
    """Drop-in compatible with convo.Convo (same attributes & methods so convo.draw and main.py work unchanged)."""

    def __init__(self, ped, state, sim, rng=random, handoff_cb=None):
        self.ped = ped
        self.state = state
        self.sim = sim
        self.rng = rng
        self.handoff_cb = handoff_cb
        self.mood = 1
        self.turn = 0
        self.pending = None
        self.said = ""
        self.ended = False
        self.fight = False
        self.wrapped = None
        key = state.profile.get("arch_id")
        self.reflect = False
        self.jokes = []
        self.voice = VOICES.get(key)
        self.story = STORIES[key] if key in ROLES and state.current.actions[0] == ROLES[key].gesture else None
        self.list_cursor = 0
        self.handoff_to_convo = False
        self.leave_labels = tuple(convo_lines.LEAVE)
        self.text = self._opening_text()

    def allowed(self, _lang):
        return True

    def _mood_band(self):
        return 0 if self.mood <= -2 else 2 if self.mood >= 2 else 1

    def leave_label(self):
        return self.leave_labels[self._mood_band()]

    def _opening_text(self):
        st = self.state
        t = st.current
        prof = st.profile
        if self.story and st.helped:
            return self.voice.thanks
        if self.voice and getattr(self.ped, "bumps", 0) > 0:
            return self.voice.boundary
        if self.story and not st.helped and t.help_kind == "help":
            return f"{self.story.problem} Треба {t.summary}. Ќе ми помогнеш?"
        if st.phase == "bench_sit":
            return f"Еј здраво! Седнав малку на клупава {t.summary}. {prof['temp_line']}."
        if st.phase == "poi_act":
            return f"Здраво! Баш сум тука {t.summary} — {t.detail}."
        if st.phase == "bus_take":
            return f"Здраво, чекам превоз {t.summary}. {t.detail.capitalize()}."
        if t.help_kind == "directions" and not st.helped:
            return f"Извини, знаеш накај каде е {t.target_name}? Тргнав {t.summary}."
        if t.help_kind == "help" and not st.helped:
            return f"Абе пријателе, баш тргнав {t.summary}, па ми треба мала помош или совет: {t.detail}."
        return f"Здраво! Од {prof['home']} сум, баш одам {t.summary}. {t.detail.capitalize()}."

    def _next_joke(self):
        if not self.jokes:
            self.jokes = list(self.voice.jokes)
            self.rng.shuffle(self.jokes)
        return self.jokes.pop()

    def _choices(self):
        if self.reflect:
            return [("Ај кажи нешто смешно.", "joke"),
                    ("А тебе што ти се случи денес?", "confide"),
                    ("Може само малку да помолчиме?", "quiet")]
        st = self.state
        t = st.current
        out = [("Кажи ми како ти врви денот", "day")]
        if t.help_kind == "directions" and not st.helped:
            out.append((f"Покажи правец до {t.target_name[:28]}", "directions"))
        elif t.help_kind == "help" and not st.helped:
            out.append((self.story.offer if self.story else "Понуди помош со обврската", "help"))
        if self.story and not st.helped:
            out.append((DETAILS[st.profile["arch_id"]].suggestion, "alternative"))
        else:
            out.append(("Што друго имаш на листата денес?", "more_tasks"))
        if self.voice and len(out) < 3:
            out.append(("Денес баш не ми е денот.", "listen"))
        out.append(("Ај да си помуабетиме за друго", "convo"))
        return out

    def rows(self, _money, _lang):
        return [(lab, True) for lab, _ in self._choices()] + [(self.leave_label(), True)]

    def choose(self, i, _money, _lang):
        ch = self._choices()
        if i == len(ch):
            self.pending = ("leave", None)
            return self.leave_label()
        if not 0 <= i < len(ch):
            return None
        lab, act = ch[i]
        self.pending = (act, None)
        if act == "directions":
            return self._player_direction_line()
        if act == "help" and not self.story:
            return "Нема проблем, еве како најлесно да го завршиш тоа."
        return lab

    def _player_direction_line(self):
        t = self.state.current
        if t.tx is not None and t.ty is not None:
            dx, dy = t.tx - self.ped.x, t.ty - self.ped.y
            dist = int(round(math.hypot(dx, dy) / 10.0) * 10)
            bear = compass_dir(dx, dy)
            if dist < 25:
                return f"Тука ти е одма пред тебе, на неколку чекори кон {bear}!"
            return f"Оди кон {bear}, околу {dist} метри, одма ќе го најдеш {t.target_name}."
        return f"Само продолжи по главната улица, лесно ќе го најдеш {t.target_name}."

    def answer(self):
        act, _ = self.pending
        self.pending = None
        self.turn += 1
        st = self.state
        t = st.current
        prof = st.profile
        cash = 0
        if act == "leave":
            self.ended = True
            byes = (
                "Добро ајде, се брзам и јас.",
                "Фала за муабетот, се гледаме низ Скопје!",
                "Баш ми беше мило, со среќа денес!",
            )
            return byes[self._mood_band()], 0
        if act == "day":
            self.mood = min(6, self.mood + 1)
            prev = st.done[-1].summary if st.done else "да се разбудам и да тргнам од дома"
            nxt = st.upcoming(1)[0].summary if st.tasks else "да се вратам дома"
            car_note = f" Инаку кога имам подалеку, го палам {prof['car_label']}." if prof["owns_car"] else " Денес сум пешки и со ЈСП."
            if self.voice:
                if self.story and st.helped:
                    lead = self.voice.thanks
                elif self.turn == 1:
                    lead = self.voice.embarrassment
                else:
                    lead = self._next_joke()
                self.text = f"{lead} Претходно требаше {prev}. Сега треба {t.summary}. После планирам {nxt}."
            else:
                self.text = f"Претходно бев {prev}. Сега сум {t.summary}, а после планирам {nxt}.{car_note}"
        elif act == "listen":
            self.reflect = True
            self.mood = min(6, self.mood + 1)
            self.text = self.voice.empathy
        elif act in ("joke", "confide", "quiet"):
            self.reflect = False
            if act == "joke":
                self.text = self._next_joke()
            elif act == "confide":
                self.text = self.voice.embarrassment
            else:
                self.text = "Може. Тука сум, не мора ништо да ми објаснуваш."
        elif act == "directions":
            st.helped = True
            self.mood = min(6, self.mood + 2)
            cash = self.rng.choice((0, 50, 80, 100)) if not prof["is_kid"] else 0
            bonus = f" Еве ти {cash} денари за кафе, фала многу!" if cash else " Фала ти многу, да не беше ти ќе вртев во круг!"
            self.text = f"Аха, супер! Сега точно знам каде е {t.target_name}.{bonus}"
        elif act in ("help", "alternative"):
            st.helped = True
            self.mood = min(6, self.mood + 2)
            cash = self.rng.choice((0, 60, 100, 150)) if not prof["is_kid"] else 0
            bonus = f" Повели {cash} денари од мене, ми спаси време!" if cash else " Фала ти од срце, баш ми олесна!"
            if self.story:
                next_task = prof["follow_ups"][act]
                # Prioritize the chosen route even if this conversation happened
                # outdoors in rain. A return visit must not duplicate the task.
                st.tasks[:] = [t for t in st.tasks if t not in prof["follow_ups"].values()]
                st.idx = min(st.idx, len(st.tasks))
                st.tasks.insert(st.idx, next_task)
                reply = self.story.response if act == "help" else DETAILS[prof["arch_id"]].reply
                self.text = f"{reply} Сега одам {next_task.summary}.{bonus}"
                if st.phase == "poi_act":
                    st.timer = min(st.timer, 1.0)
            else:
                self.text = f"Одличен совет за {t.target_name}!{bonus}"
        elif act == "more_tasks":
            self.mood = min(6, self.mood + 1)
            n = len(st.tasks)
            picks = [st.tasks[(st.idx + self.list_cursor + k) % n] for k in range(2)]
            self.list_cursor = (self.list_cursor + 2) % max(1, n)
            self.text = (
                f"Имам полн список за денес: прво {picks[0].summary}, "
                f"па после {picks[1].summary}. Секогаш има нешто низ {prof['work']} и {prof['home']}."
            )
        elif act == "convo":
            self.handoff_to_convo = True
            self.ended = True
            return "Ајде, кажи што има ново!", 0
        self.wrapped = None
        return self.text, cash


# -------------------------------------------------------------------------------------- main NPC life manager
class NpcLife:
    """Manages unique 100+ task schedules and live behaviors for nearby pedestrians."""

    ACTIVE_R2 = 42.0 ** 2
    ARRIVE_R2 = 4.5 ** 2
    BENCH_R2 = 2.6 ** 2
    CAR_SEARCH_R = 42.0
    MAX_CARS_TAKEN_PER_MIN = 3

    def __init__(self, sim, pois_list=None):
        self.sim = sim
        self.rng = random.Random(24201)
        raw_pois = pois_list if pois_list is not None else getattr(sim.w, "pois", None) or ()
        self.index = WorldIndex(raw_pois, getattr(sim, "places", None), getattr(sim, "transit", None))
        self.lives = {}            # ped.pid -> NpcState
        self.life_openers = set()  # ped.pid whose current approach used a life opener
        self._car_cd = 6.0
        self._park_spawn_cd = 12.0
        self._prune_t = 0.0

    def ensure(self, p):
        st = self.lives.get(p.pid)
        if st is None:
            hour = getattr(getattr(self.sim, "clock", None), "hour", 12.0)
            raining = bool(getattr(getattr(self.sim, "peds", None), "raining", False))
            profile, tasks = build_profile_and_tasks(p.pid, p.arch, p.x, p.y, self.index)
            st = self.lives[p.pid] = NpcState(profile, tasks, hour, raining, self.rng)
        return st

    def opener_for(self, p):
        """Return a contextual approach line for ped `p` based on their current task."""
        st = self.ensure(p)
        t = st.current
        if t.help_kind == "directions":
            return f"Извини, знаеш каде точно е {t.target_name}? Треба {t.summary}."
        if t.help_kind == "help":
            key = st.profile.get("arch_id")
            if key in ROLES and t.actions[0] == ROLES[key].gesture:
                return f"{STORIES[key].problem} Ќе ми помогнеш?"
            return f"Извини, можеш да ми помогнеш на секунда? Одам {t.summary}."
        return f"Здраво! Баш брзам {t.summary}, па после имам уште куп обврски."

    def ambient_line(self, p):
        """Contextual ambient babble about what the NPC is doing right now."""
        st = self.ensure(p)
        t = st.current
        if st.phase == "bench_sit":
            return f"Добро ми дојде клупава… {t.detail}."
        if st.phase == "poi_act":
            key = st.profile.get("arch_id")
            if key in DETAILS and t.actions[0] == ROLES[key].gesture:
                return STORIES[key].quote if not st.helped else DETAILS[key].punchline
            return f"Уште малку тука кај {t.target_name}, па одам понатаму."
        if st.phase == "bus_take":
            return f"Кај е автобусов… треба да стигнам {t.target_name}."
        return f"Морам {t.summary}."

    def start_chat(self, p):
        """Open a LifeConvo for any pedestrian the player presses F / Enter next to."""
        st = self.ensure(p)
        if p.pose in ("sit", "sit_cross"):
            p.pose = None
        p.act_hold = False
        p.encounter = max(p.encounter, 6.0)
        p.encounter_spoke = True
        return LifeConvo(p, st, self.sim, self.rng)

    def _trigger_clip(self, p, clip_name, duration):
        if clip_name not in actions.CLIPS:
            return
        if id(p) in actions.LIVE:
            return
        riding = vehicles.PED_IDS[p.arch] in vehicles.RIDERS
        if riding and clip_name not in actions.RIDE_OK:
            return
        act = actions.Act(clip_name, actions.RIDE if riding else actions.STAND, duration, None)
        act.who = vehicles.ped_who(p)
        actions.LIVE[id(p)] = act
        p.act_hold = True

    def _find_parked_car(self, p, fx, fy):
        """Find a nearby unoccupied parked car suitable for an adult NPC to drive away."""
        sim = self.sim
        best, bd = None, self.CAR_SEARCH_R ** 2
        for b in getattr(sim, "bodies", ()):
            if b.parked_idx is None or b is sim.car or b.health < 30 or b.speed > 0.25 or b.air:
                continue
            if vehicles.STYLE[b.kind] in ("bus", "heli", "apc", "bike"):
                continue
            if (b.x - fx) ** 2 + (b.y - fy) ** 2 < 6.0 ** 2:   # don't steal a car right under the player's nose
                continue
            d2 = (b.x - p.x) ** 2 + (b.y - p.y) ** 2
            if d2 < bd:
                best, bd = b, d2
        return best

    def _board_parked_car(self, p, b):
        """Convert parked Body `b` into a live Traffic Car and remove walker `p`."""
        import actors
        sim = self.sim
        if b not in sim.bodies or b.parked_idx is None or b is sim.car:
            return False
        traffic = getattr(sim, "traffic", None)
        if traffic is None:
            return False
        car = actors.Car()
        car.x, car.y, car.h = b.x, b.y, b.h
        car.kind, car.color = b.kind, b.color
        car.v = 1.5
        car.gz = b.az
        if not traffic.adopt(car):
            return False
        sim.gone.add(b.parked_idx)
        b.parked_idx = None
        sim.bodies.remove(b)
        traffic.cars.append(car)
        if p in sim.peds.list:
            sim.peds.list.remove(p)
        self.lives.pop(p.pid, None)
        return True

    def _maybe_spawn_from_parked(self, dt, fx, fy):
        """Occasionally have an NPC step out of a nearby parked car as if they just parked and head to a POI."""
        self._park_spawn_cd -= dt
        if self._park_spawn_cd > 0:
            return
        self._park_spawn_cd = self.rng.uniform(16.0, 28.0)
        sim = self.sim
        peds = getattr(sim, "peds", None)
        if peds is None or len(peds.list) >= peds.target + 4:
            return
        import actors
        cands = [
            b for b in getattr(sim, "bodies", ())
            if b.parked_idx is not None and b is not sim.car and b.health > 40 and b.speed < 0.2
            and 12.0 ** 2 < (b.x - fx) ** 2 + (b.y - fy) ** 2 < 38.0 ** 2
            and vehicles.STYLE[b.kind] not in ("bus", "heli", "apc", "bike")
        ]
        if not cands:
            return
        b = self.rng.choice(cands)
        dx, dy = actors.door_point(b, 0.95)
        w = sim.w
        if hasattr(w, "pedestrian_ground") and not w.pedestrian_ground(dx, dy):
            return
        p = actors.Ped()
        p.arch = self.rng.choices(vehicles.PARKED_ADULTS, vehicles._PARKED_WEIGHTS)[0]
        p.skin = self.rng.randrange(4)
        p.shirt = self.rng.randrange(12)
        p.x, p.y, p.h = dx, dy, b.h + math.pi * 0.5
        p.gz = w.level(dx, dy, -1e9)
        if not peds.adopt(p):
            return
        peds.list.append(p)
        st = self.ensure(p)
        st.done.append(Task(
            tid=f"{p.pid}:just_parked",
            domain="car_park",
            poi_cat="car",
            target_name=vehicles.NAMES[b.kind],
            tx=b.x,
            ty=b.y,
            summary=f"да го паркира {vehicles.NAMES[b.kind]} покрај улицата",
            actions=("look", "watch"),
            hours=(0, 24),
            outdoor=True,
            help_kind="explain",
            detail="тукушто паркирав и одам по обврски",
        ))

    def _join_bus_stop(self, p, st):
        transit = getattr(self.sim, "transit", None)
        if transit is None or not getattr(transit, "stops", None) or st.stop_idx is None:
            return False
        k = st.stop_idx
        if not 0 <= k < len(transit.stops):
            return False
        q = transit.queue.setdefault(k, [])
        if len(q) >= 6:
            return False
        stop = transit.stops[k]
        p.mode = "queue"
        p.vx = p.vy = 0.0
        p.h = math.atan2(stop[5] - stop[1], stop[4] - stop[0])
        if sum(1 for q_ in q if getattr(q_, "bus_role", "") == "sit") < 2:
            p.bus_role = "sit"
            p.bus_sit_style = "sit_cross" if self.rng.random() < 0.35 else "sit"
            p.pose = p.bus_sit_style
            p.bus_sit_t = self.rng.uniform(20.0, 45.0)
        else:
            p.bus_role = "stand"
            p.pose = None
        q.append(p)
        return True

    def _guide_step(self, p, st, tx, ty):
        """Feed a guided route leg toward (tx, ty) when the walker's current route finishes."""
        if p.walk_route:
            return True
        dx, dy = tx - p.x, ty - p.y
        dist = math.hypot(dx, dy)
        if dist < 2.5:
            return True
        hop = min(dist, 32.0)
        gx, gy = p.x + dx / dist * hop, p.y + dy / dist * hop
        route = self.sim.peds._route_to(p, gx, gy, allow_astar=True)
        if route:
            p.walk_route = route
            st.route_fail = 0
            return True
        st.route_fail += 1
        return False

    def _complete_task(self, p, st, hour, raining):
        st.done.append(st.current)
        if len(st.done) > 12:
            st.done.pop(0)
        if p.pose in ("sit", "sit_cross"):
            p.pose = None
        p.act_hold = False
        st.pick_next(hour, raining, self.rng)

    def update(self, dt, ev):
        sim = self.sim
        peds = getattr(sim, "peds", None)
        if peds is None or not peds.list:
            return
        fx, fy = sim.focus()[:2]
        hour = getattr(getattr(sim, "clock", None), "hour", 12.0)
        raining = bool(getattr(peds, "raining", False))
        self._car_cd = max(0.0, self._car_cd - dt)
        self._maybe_spawn_from_parked(dt, fx, fy)

        self._prune_t += dt
        if self._prune_t > 8.0:
            self._prune_t = 0.0
            alive = {p.pid for p in peds.list}
            for pid in list(self.lives):
                if pid not in alive:
                    del self.lives[pid]

        for p in list(peds.list):
            if p.remote or p.work_role is not None:
                continue
            if p.mode != "walk":
                if p.pose in ("sit", "sit_cross") and p.mode not in ("queue",):
                    p.pose = None
                continue
            if p.encounter > 0 or p.down_t > 0 or p.vault > 0:
                if p.pose in ("sit", "sit_cross"):
                    p.pose = None
                continue
            if (p.x - fx) ** 2 + (p.y - fy) ** 2 > self.ACTIVE_R2:
                continue
            is_rider = vehicles.PED_IDS[p.arch] in vehicles.RIDERS
            st = self.ensure(p)
            t = st.current

            # ---- phase: sitting on a bench
            if st.phase == "bench_sit":
                st.timer -= dt
                p.vx = p.vy = 0.0
                p.anim = 0.0
                p.act_hold = True
                if st.timer <= 0.0 or raining:
                    self._complete_task(p, st, hour, raining)
                continue

            # ---- phase: performing a POI action or cycling street actions
            if st.phase in ("poi_act", "action_cycle"):
                st.timer -= dt
                p.vx = p.vy = 0.0
                p.act_hold = True
                if st.timer <= 0.0:
                    st.act_step += 1
                    if st.act_step < len(t.actions):
                        dur = self.rng.uniform(4.5, 8.0)
                        st.timer = dur
                        self._trigger_clip(p, t.actions[st.act_step], dur)
                    else:
                        self._complete_task(p, st, hour, raining)
                continue

            # ---- phase: boarding a parked car
            if st.phase == "car_take":
                b = st.car_body
                if b is None or b not in sim.bodies or b.parked_idx is None:
                    self._complete_task(p, st, hour, raining)
                    continue
                import actors
                dx, dy = actors.door_point(b, 0.9)
                if (p.x - dx) ** 2 + (p.y - dy) ** 2 < 2.2 ** 2:
                    p.vx = p.vy = 0.0
                    p.h = math.atan2(b.y - p.y, b.x - p.x)
                    st.timer -= dt
                    if st.timer <= 0.0:
                        if self._board_parked_car(p, b):
                            self._car_cd = 18.0
                            continue
                        self._complete_task(p, st, hour, raining)
                else:
                    st.next_replan -= dt
                    if st.next_replan <= 0.0:
                        st.next_replan = 1.2
                        if not self._guide_step(p, st, dx, dy) and st.route_fail >= 2:
                            self._complete_task(p, st, hour, raining)
                continue

            # ---- phase: traveling to task anchor
            if t.domain == "car_take":
                if not is_rider and not st.profile["is_kid"] and self._car_cd <= 0.0:
                    b = self._find_parked_car(p, fx, fy)
                    if b is not None:
                        st.car_body = b
                        st.phase = "car_take"
                        st.timer = 0.9
                        continue
                # No parked car right here: advance cleanly to another task
                self._complete_task(p, st, hour, raining)
                continue

            if t.domain == "action_cycle":
                if not is_rider and not raining:
                    st.phase = "action_cycle"
                    st.act_step = 0
                    dur = self.rng.uniform(5.0, 9.0)
                    st.timer = dur
                    self._trigger_clip(p, t.actions[0], dur)
                else:
                    self._complete_task(p, st, hour, raining)
                continue

            if t.domain == "bench":
                if is_rider or raining:
                    self._complete_task(p, st, hour, raining)
                    continue
                if st.goal is None:
                    b = self.index.nearest_bench(p.x, p.y, max_d=90.0, rng=self.rng)
                    if b is None:
                        self._complete_task(p, st, hour, raining)
                        continue
                    st.goal = (b[0], b[1])
                gx, gy = st.goal
                if (p.x - gx) ** 2 + (p.y - gy) ** 2 <= self.BENCH_R2:
                    st.phase = "bench_sit"
                    st.timer = self.rng.uniform(14.0, 30.0)
                    p.pose = "sit_cross" if self.rng.random() < 0.4 else "sit"
                    p.vx = p.vy = 0.0
                    p.act_hold = True
                    continue
            elif t.domain == "transit":
                if is_rider:
                    self._complete_task(p, st, hour, raining)
                    continue
                if st.stop_idx is None:
                    stop = self.index.nearest_stop(p.x, p.y, max_d=120.0)
                    if stop is None:
                        self._complete_task(p, st, hour, raining)
                        continue
                    st.stop_idx = stop[0]
                    st.goal = (stop[1], stop[2])
                gx, gy = st.goal
                if (p.x - gx) ** 2 + (p.y - gy) ** 2 <= self.ARRIVE_R2:
                    if self._join_bus_stop(p, st):
                        st.phase = "bus_take"
                        continue
                    self._complete_task(p, st, hour, raining)
                    continue
            elif t.domain == "car_check":
                b = self._find_parked_car(p, fx, fy)
                if b is None:
                    self._complete_task(p, st, hour, raining)
                    continue
                st.goal = (b.x, b.y)
                if (p.x - b.x) ** 2 + (p.y - b.y) ** 2 <= self.ARRIVE_R2:
                    st.phase = "poi_act"
                    st.act_step = 0
                    dur = self.rng.uniform(5.0, 9.0)
                    st.timer = dur
                    p.h = math.atan2(b.y - p.y, b.x - p.x)
                    if not is_rider:
                        self._trigger_clip(p, t.actions[0], dur)
                    continue
            else:
                if st.goal is None:
                    self._complete_task(p, st, hour, raining)
                    continue
                gx, gy = st.goal
                if (p.x - gx) ** 2 + (p.y - gy) ** 2 <= self.ARRIVE_R2:
                    st.phase = "poi_act"
                    st.act_step = 0
                    dur = self.rng.uniform(6.0, 11.0)
                    st.timer = dur
                    p.h = math.atan2(gy - p.y, gx - p.x)
                    if not raining:
                        self._trigger_clip(p, t.actions[0], dur)
                    if self.rng.random() < 0.35:
                        ev("shout", text=self.ambient_line(p), x=p.x, y=p.y, who=vehicles.ped_who(p))
                    continue

            # Guide walking toward st.goal
            if st.goal is not None:
                st.next_replan -= dt
                if st.next_replan <= 0.0:
                    st.next_replan = 1.6
                    if not self._guide_step(p, st, st.goal[0], st.goal[1]) and st.route_fail >= 3:
                        self._complete_task(p, st, hour, raining)
