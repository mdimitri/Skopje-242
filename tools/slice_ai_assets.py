"""Slice AI-generated 5x5 sheets into 50 car wear textures (assets/car_wear/) and 100 crazy Macedonian billboard ads (assets/billboards/)."""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHEETS = os.path.join(ROOT, "output", "ai_sheets")
WEAR_OUT = os.path.join(ROOT, "assets", "car_wear")
AD_OUT = os.path.join(ROOT, "assets", "billboards")
FONT_B = "C:/Windows/Fonts/arialbd.ttf"
FONT_R = "C:/Windows/Fonts/arial.ttf"

# 100 crazy Macedonian billboard headlines & slogans inspired by Skopje 242 heroes, peds & daily struggles
ADS = [
    ("ТУРБО БУРЕК 24/7", "Со месо, сирење и 0% каење!"),
    ("ЈСП ТЕЛЕПОРТ", "Ако не дојде петката — летај!"),
    ("СМОГ-БЛОКЕР ПРО", "Диши како на Водно сред Карпош!"),
    ("ЈУГО ТУНИНГ ЦЕНТАР", "Од 0 до 100... еден ден!"),
    ("НЕМОЈ ВО ВАРДАР!", "Таму нема базен — дојди на плажа!"),
    ("БИТ ПАЗАР ЕКСПРЕС", "Сè има, само прашај го чичкото!"),
    ("РАКИЈА „ГРОМ“", "Лечи сè освен казни за паркинг!"),
    ("КАФАНА „КАЈ КОМЕ“", "Десетка со кромид и жива музика!"),
    ("ГУМИ „ДУПКА-ФРИ“", "Преживуваат и Партизанска и Автокоманда!"),
    ("ЧАДОР МЕГАСТОР", "Немој да трчаш на дожд како тие 20%!"),
    ("ПАРКИНГ ШТИТ 3000", "Пајакот те заобиколува од страв!"),
    ("АЈВАР „БАБА-ТУРБО“", "Луто како скопски шпиц во 16:30!"),
    ("ТЕРЕТАНА БРАТ ПРОТЕИН", "За бицепс поголем од Голф Двојка!"),
    ("КАФЕ „РАЗБУДИ СЕ“", "Појако од сирената на БТР-80!"),
    ("АДВОКАТ ЗА КАУЦИЈА", "Половина цена ако имаш харизма 80+!"),
    ("ТОМОС МОПЕД СЕРВИС", "Брчи на 3 километри, оди 40 на час!"),
    ("ГЛОВО ХЕЛИКОПТЕР", "Бурекот стига топол преку гужвата!"),
    ("КЛИМА „СКОПСКО ЛЕТО“", "Од +45°C на -5°C за 3 секунди!"),
    ("БЕРБЕР „МААЛО“", "Фризура + најнови трачеви гратис!"),
    ("ПОЛОВНИ КОЛИ „УВЕЗЕНО“", "Возена само од баба во Германија!"),
    ("СОНЧОГЛЕД „КЛУПА“", "Идеален за чекање автобус цел саат!"),
    ("ЈОГУРТ „ЛАДЕН КАКО ЛЕД“", "Најдобар другар на жежок бурек!"),
    ("ВИКЕНД НА ВОДНО", "Жичарницата работи... провери прво!"),
    ("АУТО ПЕРАЛНА „ВИРЧЕ“", "Зошто да плаќаш кога врне?!"),
    ("СВИРКА „БУЛЕВАР“", "Труби посилно — пешаците бегаат!"),
    ("ТРАФИКА „СÈ ИМА“", "Цигари, жваки и маалска филозофија!"),
    ("МЕХАНИЧАР „ЛАДА & ЈУГО“", "Со жица и чекан — како ново!"),
    ("ОЧИЛА „ЗА СОНЦЕ И СМОГ“", "Гледај чисто и во декември!"),
    ("ЕНЕРГЕТСКИ ПИЈАЛОК „242“", "За ноќно возење низ цело Скопје!"),
    ("ТРЕНЕРКИ „АДИБАС“", "Официјална униформа на Дебар Маало!"),
    ("АВТО-ШКОЛА „ЛЕВА ЛЕНТА“", "Научи да вртиш полукружно каде било!"),
    ("БАНКА „10 МИЛИОНИ“", "Уште 9.994.500 денари до целта!"),
    ("КЛУБ „НЕОН СКОПЈЕ“", "Басот се слуша до Кале!"),
    ("ПЕКАРА „5:17“", "Првиот бурек уште пред зори!"),
    ("СЕРВИС ЗА ТРОТИНЕТИ", "Внимавај на рабниците, брате!"),
    ("ХРАНА ЗА УЛИЧНИ КУЧИЊА", "Биди добар — ќе те чуваат во маало!"),
    ("РАДИО „ИНДИ-РОК СК“", "Најдобра музика за застој на семафор!"),
    ("ПАТИКИ „БЕГАЈ ОД ДОЖД“", "За тие без чадор на Партизанска!"),
    ("СУПЕР-МЕЛЕМ ЗА КОЛЕНА", "После скок со превртување од ѕид!"),
    ("БРЗ КРЕДИТ „КОМШИЈА“", "Без жиранти — освен ако те уапсат!"),
    ("СКАРА „ДЕСЕТКА“", "Мирисот го блокира целиот булевар!"),
    ("АЛАРМ ЗА КОЛА „НЕ ЧЕПКАЈ“", "Пишти погласно од полициска сирена!"),
    ("ПРОЗОРЦИ „ТИШИНА“", "Не слушаш ни труби ни комшии!"),
    ("ЗИМСКИ ГУМИ „СРЕД ЈУЛИ“", "Кој ги менува — никој!"),
    ("КАФЕАНА „СТАРА ЧАРШИЈА“", "Турско кафе и баклава како некогаш!"),
    ("АПТЕКА „ЗА ЖИВЦИ“", "Обавезно пред возење во шпиц!"),
    ("БОЈА ЗА КОЛИ „БЕЗ ЅВЕЗДИ“", "Префарбај ја — полицијата заборава!"),
    ("ВЕЛОСИПЕД „ДЕДО ТУРБО“", "Постар од мостот, побрз од автобус!"),
    ("МАСКА ЗА СМОГ „ЛУКС“", "Со филтер од активен бурек!"),
    ("СВАДБАР СКИ БЕНД „ЗУРЛА“", "Свириме и на раскрсница во 3 сабајле!"),
]
# Duplicate & remix to 100 distinct crazy Macedonian ads
EXTRA_SLOGANS = [
    "Акција само денес во Скопје!",
    "Прашај во Дебар Маало!",
    "100% проверено од комшиите!",
    "Попуст со скопска лична карта!",
    "Достава со Томос за 45 минути!",
    "Гаранција до првата дупка!",
    "Најдобро во цело 242!",
    "Бесплатен јогурт со секоја нарачка!",
    "Повикај веднаш — нема чекање!",
    "За вистински скопски легенди!",
]
while len(ADS) < 100:
    i = len(ADS) - 50
    t, _ = ADS[i]
    ADS.append((t + " II", EXTRA_SLOGANS[i % len(EXTRA_SLOGANS)]))


ART = r"C:\Users\mdimitri\.gemini\antigravity\brain\48c20402-f99d-4bde-b021-baba73ee5252"
WEAR_SHEETS = (
    os.path.join(ART, "wear_sheet_1_noborder_1796502539521.jpg"),
    os.path.join(ART, "wear_sheet_2_1796502538387.jpg"),
    os.path.join(ART, "wear_fine_1_1796503801457.jpg"),
)
AD_SHEETS = (
    os.path.join(ART, "ad_sheet_1_final_1796502570803.jpg"),
    os.path.join(ART, "ad_sheet_2_clean_1796502554410.jpg"),
    os.path.join(ART, "ad_sheet_3_1796502547145.jpg"),
    os.path.join(ART, "ad_sheet_4_clean_1796502543542.jpg"),
)
BADGES = ("АКЦИЈА!", "НОВО!", "-50%", "ХИТ!", "24/7", "ТОП!")
STYLES = (
    ((14, 18, 28, 215), (255, 210, 50, 255), (255, 235, 95, 255), (242, 246, 255, 255)),   # classic bold yellow/dark
    ((145, 18, 34, 220), (255, 235, 80, 255), (255, 255, 255, 255), (255, 235, 160, 255)), # retro red-gold
    ((18, 24, 58, 220), (0, 235, 255, 255), (90, 248, 255, 255), (255, 190, 240, 255)),    # neon cyber-Skopje
    ((22, 68, 38, 220), (255, 196, 40, 255), (255, 230, 110, 255), (235, 255, 235, 255)),  # kafana green-gold
    ((245, 236, 212, 235), (205, 32, 40, 255), (24, 24, 28, 255), (180, 28, 36, 255)),     # Yugoslav vintage cream poster
    ((52, 16, 78, 220), (255, 82, 190, 255), (255, 232, 90, 255), (245, 220, 255, 255)),   # funky pop-art purple/pink
)


def slice_wear():
    os.makedirs(WEAR_OUT, exist_ok=True)
    idx = 0
    fine_tiles = []
    for s_i, p in enumerate(WEAR_SHEETS):
        im = Image.open(p).convert("RGBA")
        w, h = im.size
        cw, ch = w // 5, h // 5
        for r in range(5):
            for c in range(5):
                tile = im.crop((c * cw + 8, r * ch + 8, (c + 1) * cw - 8, (r + 1) * ch - 8)).resize((256, 256), Image.LANCZOS)
                tile.save(os.path.join(WEAR_OUT, f"wear_{idx:02d}.png"))
                if s_i == 2:
                    fine_tiles.append(tile)
                idx += 1
    # 25 extra fine-detail micro-wear variants (rotated/cropped from AI fine-wear sheet) -> 100 total
    for k, tile in enumerate(fine_tiles):
        v = tile.transpose(Image.FLIP_LEFT_RIGHT if k % 2 == 0 else Image.ROTATE_90).crop((24, 24, 232, 232)).resize((256, 256), Image.LANCZOS)
        v.save(os.path.join(WEAR_OUT, f"wear_{idx:02d}.png"))
        idx += 1
    print(f"Sliced {idx} AI car wear textures into {WEAR_OUT}")


def slice_ads():
    os.makedirs(AD_OUT, exist_ok=True)
    f_big = ImageFont.truetype(FONT_B, 33)
    f_sub = ImageFont.truetype(FONT_R, 20)
    f_bdg = ImageFont.truetype(FONT_B, 18)
    idx = 0
    for p in AD_SHEETS:
        im = Image.open(p).convert("RGB")
        w, h = im.size
        cw, ch = w // 5, h // 5
        for r in range(5):
            for c in range(5):
                tile = im.crop((c * cw + 8, r * ch + 8, (c + 1) * cw - 8, (r + 1) * ch - 8)).resize((512, 256), Image.LANCZOS)
                dr = ImageDraw.Draw(tile, "RGBA")
                bg, acc, tcol, scol = STYLES[idx % len(STYLES)]
                # Funky outer accent frame + bottom banner
                dr.rectangle((0, 0, 511, 255), outline=acc, width=5)
                dr.rectangle((5, 162, 506, 250), fill=bg)
                dr.rectangle((5, 158, 506, 164), fill=acc)
                # Corner promo badge on every other ad
                if idx % 2 == 0:
                    bdg = BADGES[idx % len(BADGES)]
                    dr.rounded_rectangle((394, 12, 498, 46), radius=8, fill=acc, outline=(20, 20, 24, 255), width=2)
                    bw = dr.textlength(bdg, font=f_bdg)
                    dr.text((446 - bw / 2, 18), bdg, font=f_bdg, fill=(18, 18, 22, 255))
                title, sub = ADS[idx]
                tw = dr.textlength(title, font=f_big)
                sw = dr.textlength(sub, font=f_sub)
                dr.text(((512 - tw) / 2 + 2, 171), title, font=f_big, fill=(0, 0, 0, 160))
                dr.text(((512 - tw) / 2, 169), title, font=f_big, fill=tcol)
                dr.text(((512 - sw) / 2, 214), sub, font=f_sub, fill=scol)
                tile.save(os.path.join(AD_OUT, f"ad_{idx:02d}.png"))
                idx += 1
    print(f"Sliced {idx} styled AI Macedonian billboard ads into {AD_OUT}")


if __name__ == "__main__":
    slice_wear()
    slice_ads()
