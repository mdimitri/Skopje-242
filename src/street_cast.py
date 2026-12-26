"""Street roles shared by the simulation, dialogue and model exporter."""
from typing import NamedTuple


class Role(NamedTuple):
    name: str
    routine: str
    style: str
    domain: str
    hour: int
    speed: float
    temper: int
    hair: str
    outfit: str
    top: str
    gesture: str
    start: tuple
    end: tuple


# Hand targets relative to forward reach, followed by head pitch and yaw.
ROLES = {
    "Influenserka": Role("Инфлуенсерка", "social", "youth", "cafe", 11, 1.1, 2, "bunlong", "trend", "d14687", "frameShot", (.10,.19,-.08,-6,-16), (.23,.12,-.03,1,14)),
    "Studentka": Role("Студентка", "student", "youth", "school", 8, 1.25, 2, "pony", "pack", "5560ac", "turnPage", (-.14,-.16,-.19,20,6), (.04,-.11,-.16,16,-7)),
    "Lekarka": Role("Лекарка", "office", "posh", "health", 7, 1.3, 2, "bun", "coat", "e1f4ef", "checkPulse", (-.18,-.21,-.19,22,4), (-.12,-.19,-.16,15,0)),
    "Pekarka": Role("Пекарка", "worker", "vendor", "food", 5, 1, 3, "baker", "work", "e5b678", "knead", (-.12,-.22,-.13,18,0), (-.06,-.34,.01,24,2)),
    "Planinarka": Role("Планинарка", "social", "sport", "sport", 6, 1.4, 3, "beanie", "pack", "ca592d", "traceRidge", (-.17,.08,.04,-9,12), (.24,.22,.02,-21,-15)),
    "Bibliotekarka": Role("Библиотекарка", "office", "woman", "culture", 9, .92, 1, "bun", "formal", "526742", "shelve", (-.13,-.08,-.14,8,2), (.14,.21,.08,-12,-12)),
    "Mehanicharka": Role("Механичарка", "worker", "tough", "fuel", 8, 1.18, 4, "cap", "work", "325886", "ratchet", (.12,.02,-.04,7,-9), (-.09,-.17,-.04,14,2)),
    "Cvekarka": Role("Цвеќарка", "worker", "vendor", "market", 7, .97, 2, "long", "dress", "a4506a", "tieBouquet", (-.16,-.13,-.21,17,5), (.08,-.05,-.13,10,-4)),
    "Fotografka": Role("Фотографка", "social", "youth", "sight", 16, 1.16, 2, "beret", "pack", "594d69", "focusLens", (-.17,.12,-.16,0,9), (-.08,.16,-.08,-8,-3)),
    "Volonterka": Role("Волонтерка", "student", "youth", "public", 9, 1.32, 1, "fringe", "pack", "de5548", "passParcel", (-.12,-.21,-.24,15,4), (.02,-.11,.12,0,0)),
    "Trenerka": Role("Тренерка", "worker", "sport", "sport", 6, 1.55, 5, "pony", "sport", "1f9a94", "countReps", (.19,-.25,-.06,5,-12), (.21,.28,-.04,-9,-8)),
    "Novinarka": Role("Новинарка", "office", "posh", "public", 10, 1.28, 4, "short", "formal", "a52935", "interview", (-.19,.06,-.27,0,6), (.06,.02,.14,4,-6)),
    "Arhitektka": Role("Архитектка", "office", "posh", "sight", 8, 1.15, 3, "bunlong", "formal", "314858", "measureWall", (.02,-.23,-.03,12,0), (.03,.27,.01,-18,0)),
    "Muzicharka": Role("Улична музичарка", "social", "youth", "culture", 17, 1, 2, "long", "trend", "843aa7", "strum", (-.19,-.05,-.23,4,10), (-.13,-.32,-.22,14,7)),
    "Penzionerka": Role("Пензионерка", "elder", "old", "market", 6, .76, 3, "grey", "coat", "826269", "sortCoins", (-.20,-.23,-.25,22,8), (-.07,-.18,-.20,19,1)),
    "Programerka": Role("Програмерка", "office", "youth", "cafe", 10, 1.09, 1, "hood", "pack", "4f5283", "tapKeys", (-.14,-.24,-.08,19,6), (.02,-.20,-.12,15,-5)),
    "Krojacka": Role("Кројачка", "worker", "vendor", "shop", 9, .94, 2, "bun", "dress", "257a71", "pullThread", (-.19,-.14,-.21,15,4), (.22,.04,-.18,6,-14)),
    "Vodichka": Role("Туристичка водичка", "social", "woman", "sight", 9, 1.22, 3, "brim", "work", "f7af28", "guideGroup", (.25,.16,.01,-11,-18), (-.23,.09,.04,-4,17)),
    "Maratonka": Role("Маратонка", "social", "sport", "sport", 5, 1.75, 3, "band", "sport", "9240a5", "pace", (.12,-.25,-.19,10,-5), (-.12,.03,-.13,2,6)),
    "KafeGazdarica": Role("Газдарица на кафуле", "worker", "vendor", "cafe", 7, 1.14, 4, "short", "work", "443345", "wipeTable", (-.22,-.28,.02,20,13), (.23,-.26,.01,17,-12)),
    "Ogovaracka": Role("Маалска озборувачка", "family", "woman", "market", 9, .86, 3, "bunlong", "coat", "a77634", "whisper", (-.14,.11,-.32,1,20), (-.13,.08,-.29,5,-22)),
    "Redarka": Role("Самопрогласена редарка", "elder", "old", "money", 8, .83, 4, "grey", "formal", "53476c", "blockQueue", (.28,-.07,-.04,4,-18), (-.24,-.08,.05,1,12)),
    "Shminkerka": Role("Шминкерка", "worker", "posh", "shop", 12, 1.06, 3, "long", "trend", "a92f67", "brushCheek", (-.09,.12,-.32,-2,8), (-.02,.16,-.29,-6,5)),
    "Preprodavachka": Role("Препродавачка", "street", "vendor", "night", 18, 1.23, 4, "backcap", "pack", "994338", "flashTickets", (-.16,-.08,-.25,6,14), (.09,.06,-.11,1,-15)),
    "Direktorka": Role("Директорка", "office", "posh", "hotel", 11, 1.25, 4, "bun", "formal", "27273b", "dismiss", (-.14,.04,-.08,-5,9), (.24,.14,-.12,-8,-12)),
    "Sosedka": Role("Сосетка од куќен совет", "family", "woman", "public", 10, .93, 4, "fringe", "coat", "667f81", "knockDoor", (.03,.08,-.19,3,-4), (.04,.11,.08,-1,-3)),
    "Kockarka": Role("Коцкарка", "street", "tough", "night", 20, 1.02, 4, "beanie", "trend", "613552", "rollDice", (-.11,.02,-.32,8,4), (.18,-.31,.04,21,-12)),
    "Navivachka": Role("Навивачка", "social", "tough", "sport", 15, 1.33, 5, "backcap", "sport", "b62329", "chant", (.16,.28,-.07,-12,8), (.08,.03,-.18,-2,-6)),
    "Blogerka": Role("Критичарка на храна", "social", "posh", "food", 13, 1.04, 2, "beret", "dress", "247882", "tasteTest", (-.12,-.21,-.11,18,-2), (-.18,.06,-.31,-4,6)),
    "Agentka": Role("Агентка за недвижности", "office", "posh", "cafe", 12, 1.21, 3, "pony", "formal", "436f9b", "showView", (-.18,.14,-.06,-14,17), (.28,.05,.03,-4,-18)),
    "TetkaVrski": Role("Тетка со врски", "family", "woman", "public", 8, .95, 4, "bun", "dress", "883546", "beckon", (.13,.07,.07,0,-6), (.03,.12,-.27,6,-3)),
    "Trendseterka": Role("Трендсетерка", "social", "youth", "shop", 14, 1.13, 2, "bunlong", "trend", "387d54", "showSleeve", (.23,-.12,-.11,16,-16), (-.16,-.05,-.19,12,10)),
    "Organizatorka": Role("Организаторка на свадби", "office", "posh", "hotel", 14, 1.36, 4, "short", "dress", "a87589", "seatGuests", (-.21,-.21,.04,14,16), (.25,-.14,.02,8,-14)),
}


SCALES = {key: round(.91 + (i * 7 % 13) * .009 + (i % 5) * .007, 3) for i, key in enumerate(ROLES)}
