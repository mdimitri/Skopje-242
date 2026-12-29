// Pigeons met around Skopje. sample(seed) always returns the same bird for the same number.
(() => {
const { lerp } = PigeonModel.util;
function rng(seed) { let a = (seed * 2654435761) >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
// Palettes: head neck breast belly back wing bar flight tail band rump; ir = neck shine
const BLUE = { head: '#4d5762', neck: '#465058', breast: '#6f7a86', belly: '#8b95a0', back: '#8d96a0', wing: '#929ca6', bar: '#23262c', flight: '#4e535b', tail: '#69727d', band: '#25282e', rump: '#d3d8db', ir: 1 };
const P = (o, b = BLUE) => ({ ...b, ...o });
const ASH = P({ head: '#8a6f68', neck: '#7a5046', breast: '#8d6f67', belly: '#b3aaa6', back: '#b5afab', wing: '#c4bfba', bar: '#7f4d3e', flight: '#aca6a1', tail: '#c2beb9', band: '#cbc7c2', rump: '#d2cecb', ir: .7 });
const DARK = P({ head: '#25282d', neck: '#22262b', breast: '#2c3035', belly: '#32363b', back: '#292c31', wing: '#2a2d32', bar: '#1a1c20', flight: '#232529', tail: '#292c31', band: '#1b1d20', rump: '#303338', ir: 1 });
const WHITE = P({ head: '#eeece7', neck: '#eceae5', breast: '#efede9', belly: '#f0efeb', back: '#ecebe6', wing: '#eeece8', bar: '#e8e6e1', flight: '#ebe9e4', tail: '#edebe7', band: '#e8e6e1', rump: '#f1f0ec', ir: .1 });
const RED = P({ head: '#5c3a30', neck: '#553228', breast: '#654236', belly: '#7d5d50', back: '#634136', wing: '#6a463a', bar: '#5a382d', flight: '#6e5045', tail: '#715044', band: '#644438', rump: '#80655a', ir: .55 });
const BROWN = P({ head: '#6b5b4e', neck: '#5d4b40', breast: '#83715f', belly: '#a09282', back: '#ac9e8c', wing: '#b5a692', bar: '#5f4838', flight: '#7d6d5e', tail: '#93836f', band: '#5d493b', rump: '#c9bfb1', ir: .5 });
const SILVER = P({ head: '#8b8f96', neck: '#7d8187', breast: '#a3a8ad', belly: '#bcc0c3', back: '#c3c5c4', wing: '#cdcecb', bar: '#6e6a68', flight: '#95969a', tail: '#aeb1b4', band: '#77757a', rump: '#e0e2e1', ir: .7 });
const DOVE = P({ head: '#b9a9a1', neck: '#bda9a0', breast: '#c3aea6', belly: '#c0b5ae', back: '#a8988a', wing: '#ac9d90', bar: '#a99a8d', flight: '#574f4a', tail: '#b0a598', band: '#d9d4cd', rump: '#a99c92', ir: 0 });
const WOOD = P({ head: '#77828f', neck: '#707b85', breast: '#a18f8c', belly: '#bcb1ad', back: '#77777a', wing: '#82868c', bar: '#7f8288', flight: '#4a4b4f', tail: '#75797f', band: '#292a2d', rump: '#8d97a1', ir: .75 });
const TURTLE = P({ head: '#8f98a3', neck: '#a08e8b', breast: '#ad958f', belly: '#d9d1cb', back: '#8d7a68', wing: '#97704f', bar: '#2e2722', flight: '#4b4541', tail: '#5b5450', band: '#e6e2dc', rump: '#8b8178', ir: 0 });
const YOUNG = P({ head: '#5b5856', neck: '#5a5856', breast: '#77726d', belly: '#918d89', back: '#8b8884', wing: '#98948f', flight: '#575450', tail: '#77746f', ir: .12 });
// pattern: 0 plain, 1 bars, 2 checker, 3 dark checker; w = how common
const CLASSES = [
  { id: 'bluebar', mk: 'Градски гулаб', en: 'City blue-bar', w: 20, pal: BLUE, pattern: 1 }, { id: 'checker', mk: 'Шарен градски', en: 'City checker', w: 16, pal: BLUE, pattern: 2 },
  { id: 'tcheck', mk: 'Темен шарен', en: 'Dark checker', w: 9, pal: P({ head: '#3e454d', breast: '#4f5861', wing: '#878f98', back: '#6e767f' }), pattern: 3 }, { id: 'barless', mk: 'Плав без пруги', en: 'Barless blue', w: 3, pal: BLUE, pattern: 0 },
  { id: 'black', mk: 'Црн гулаб', en: 'Black', w: 7, pal: DARK, pattern: 0 }, { id: 'ashbar', mk: 'Пепелав црвен', en: 'Ash-red bar', w: 6, pal: ASH, pattern: 1 }, { id: 'ashcheck', mk: 'Пепелав шарен', en: 'Ash-red checker', w: 5, pal: ASH, pattern: 2 },
  { id: 'red', mk: 'Црвен гулаб', en: 'Red', w: 3, pal: RED, pattern: 0 }, { id: 'brown', mk: 'Кафеав гулаб', en: 'Brown bar', w: 4, pal: BROWN, pattern: 1 }, { id: 'silver', mk: 'Сребрен гулаб', en: 'Silver', w: 4, pal: SILVER, pattern: 1 },
  { id: 'white', mk: 'Бел свадбар', en: 'White wedding pigeon', w: 5, pal: WHITE, pattern: 0 }, { id: 'pied', mk: 'Прскан гулаб', en: 'Pied', w: 9, pal: BLUE, pattern: 2, pied: [.38, .62] }, { id: 'grizzle', mk: 'Просед гулаб', en: 'Grizzle', w: 4, pal: SILVER, pattern: 1, grizzle: .75 },
  { id: 'homer', mk: 'Писмоноша', en: 'Racing homer', w: 6, pal: BLUE, pattern: 1, ring: 1, shape: { cere: 1.45, beakL: 1.1, beakW: 1.12, bodyW: 1.06, bodyD: 1.05, neckW: 1.12, wingL: 1.06 } },
  { id: 'tumbler', mk: 'Превртач', en: 'Tumbler', w: 5, pals: [RED, DARK, WHITE, ASH], pattern: 0, ring: .7, shape: { size: .86, beakL: .62, headS: .97, cere: .7 } },
  { id: 'fantail', mk: 'Паунаш', en: 'Fantail', w: 3, pals: [WHITE, WHITE, DARK, RED], pattern: 0, ring: .5, shape: { size: .92, tailN: 28, tailFan: 76, tailUp: 58, posture: 13, cere: .8, beakL: .85, legL: .92 }, head: [-3.4, 0] },
  { id: 'crested', mk: 'Ќулавец', en: 'Crested', w: 4, pals: [BLUE, RED, DARK, ASH], pattern: 1, ring: .5, shape: { crest: 1 } }, { id: 'shell', mk: 'Качулаш', en: 'Shell-crested', w: 3, pals: [WHITE, BLUE, BROWN], pattern: 0, ring: .5, shape: { crest: 2, beakL: .8 } },
  { id: 'muffed', mk: 'Гаќаш', en: 'Feather-footed', w: 4, pals: [WHITE, RED, DARK, SILVER], pattern: 0, ring: .3, shape: { muff: 1, legL: .95 } },
  { id: 'king', mk: 'Крупен домашен', en: 'Heavy house pigeon', w: 3, pals: [WHITE, SILVER, RED], pattern: 0, ring: .4, shape: { size: 1.2, bodyW: 1.2, bodyD: 1.16, tailL: .74, neckW: 1.2, legL: 1.1, wingL: .92 } },
  { id: 'magpie', mk: 'Страчко', en: 'Magpie-marked', w: 3, pals: [DARK, RED, BROWN], pattern: 0, whiteWing: 1, whiteBelly: 1, shape: { neckLen: 1.12, bodyW: .9 } }, { id: 'helmet', mk: 'Шлемаш', en: 'Helmet', w: 3, pals: [WHITE], pattern: 0, cap: 1, shape: { beakL: .75, size: .9 } },
  { id: 'young', mk: 'Голобрадо пиле', en: 'Youngster', w: 6, pal: YOUNG, pattern: 1, iris: '#6d5a48', shape: { size: .88, cere: .55, bodyW: .92, eyeRing: .6, tailL: .92 }, young: 1 },
  { id: 'collared', mk: 'Гугутка', en: 'Collared dove', w: 11, pal: DOVE, pattern: 0, collar: 1, wild: 1, iris: '#8c1d14', bill: '#2b2a2c', cere: '#57514f', shape: { size: .86, bodyW: .84, bodyD: .84, neckW: .86, headS: .9, beakL: .84, beakW: .72, cere: .4, tailL: 1.22, eyeRing: .5, legL: .9 } },
  { id: 'wood', mk: 'Гривнеш', en: 'Wood pigeon', w: 5, pal: WOOD, pattern: 0, patch: 1, wild: 1, iris: '#d9cf9a', bill: '#d99a4a', cere: '#d9b9b0', shape: { size: 1.2, bodyW: 1.1, bodyD: 1.1, headS: .86, tailL: 1.18, cere: .75, legL: .9, eyeRing: .6 } },
  { id: 'stock', mk: 'Гулаб дупљаш', en: 'Stock dove', w: 2, pal: P({ breast: '#8d7c86', wing: '#7f8a97', back: '#77828f', rump: '#7c8896', belly: '#87919d' }), pattern: 1, barFade: .6, wild: 1, iris: '#2d1c17', bill: '#d0a566', cere: '#c79a92', shape: { size: .93, cere: .5, eyeRing: .5 } },
  { id: 'turtle', mk: 'Грлица', en: 'Turtle dove', w: 3, pal: TURTLE, pattern: 0, lace: 1, stripes: 1, wild: 1, iris: '#c9702a', bill: '#3a3533', cere: '#6b5f5c', shape: { size: .8, bodyW: .86, bodyD: .86, neckW: .85, headS: .9, beakW: .7, cere: .4, tailL: 1.12, eyeRing: 1.2 } },
];
// ---- names. Macedonian first, English in brackets under it.
const FIRST = 'Трајче,Горанчо,Стојан,Ристе,Благоја,Киро,Драге,Перо,Томе,Цане,Мите,Ѓоко,Пандо,Славе,Јордан,Тодор,Васко,Цветко,Живко,Крсте,Наќе,Боре,Миле,Зоки,Дуле,Пецо,Гоце,Љупчо,Илчо,Коле,Димче,Саше,Менде,Трпе,Панче,Бошко,Душко,Ацо,Лазо,Ставре,Шабан,Рамиз,Фаик,Беким,Џеват,Орце,Насте,Спасе,Митко,Ванчо,Сотир,Наум,Климе,Вељо,Стево,Јованка,Лепа,Стојна,Митра,Ратка,Цвета,Рада,Доста,Виолета,Снеже,Биља,Верче,Лиле,Менка,Нада,Роса,Ружа,Славица,Тодорка,Фросина,Босилка,Гордана,Донка,Зорица,Живка,Калина,Магда,Оливера,Параскева,Соња,Убавка,Цеца,Шпреса,Мерита,Златка'.split(',');
const FEM = FIRST.indexOf('Јованка'), LADY = /^(Невеста|Примадона|Балерина|Дама|Госпоѓа|Тетка|Баба|Комшивка|Библиотекарка|Поетеса)$/;
const LAT = { а: 'a', б: 'b', в: 'v', г: 'g', д: 'd', ѓ: 'gj', е: 'e', ж: 'zh', з: 'z', ѕ: 'dz', и: 'i', ј: 'j', к: 'k', л: 'l', љ: 'lj', м: 'm', н: 'n', њ: 'nj', о: 'o', п: 'p', р: 'r', с: 's', т: 't', ќ: 'kj', у: 'u', ф: 'f', х: 'h', ц: 'c', ч: 'ch', џ: 'dj', ш: 'sh' };
const latin = s => [...s].map(ch => { const l = LAT[ch.toLowerCase()] ?? ch; return ch === ch.toLowerCase() ? l : l[0].toUpperCase() + l.slice(1); }).join('');
// Titles that fit a class, epithets that fit a trait: [Macedonian, English]
const T = s => s.split(';').map(x => x.split('|'));
const TITLE = {
  _: T('Мајстор|Master;Комшија|Neighbour;Газда|Boss;Другар|Comrade;Инспектор|Inspector;Портир|Doorman;Директор|Director;Кондуктер|Conductor;Капетан|Captain;Професор|Professor;Шанкер|Barman;Таксист|Taxi driver;Домаќин|Host;Чичко|Uncle;Адвокат|Lawyer;Пензионер|Pensioner;Дежурен|On-duty;Шампион|Champion'),
  black: T('Гробар|Undertaker;Рокер|Rocker;Отец|Father;Ноќен чувар|Night watchman;Оџачар|Chimney sweep'), white: T('Невеста|Bride;Младоженец|Groom;Доктор|Doctor;Ангел|Angel;Старосват|Best man;Млекар|Milkman'),
  homer: T('Поштар|Postman;Курир|Courier;Пилот|Pilot;Експрес|Express;Маратонец|Marathoner'), tumbler: T('Акробат|Acrobat;Гимнастичар|Gymnast;Каскадер|Stuntman;Циркузант|Circus star'), fantail: T('Примадона|Diva;Гроф|Count;Манекен|Model;Балерина|Ballerina;Султан|Sultan'),
  crested: T('Фризер|Hairdresser;Панкер|Punk;Фудбалер|Footballer'), shell: T('Барон|Baron;Дама|Lady;Кардинал|Cardinal;Судија|Judge'), muffed: T('Чизмаџија|Bootmaker;Влечкар|Slipper man;Скијач|Skier;Бакал|Grocer'),
  king: T('Борач|Wrestler;Готвач|Chef;Тешкаш|Heavyweight;Ќебапџија|Kebab man;Дедо|Grandpa'), magpie: T('Келнер|Waiter;Диригент|Orchestra conductor;Пингвин|Penguin'), helmet: T('Моторџија|Biker;Рудар|Miner;Мајстор на скеле|Scaffolder;Космонавт|Cosmonaut'),
  young: T('Бруцош|Freshman;Ученик|Schoolkid;Чирак|Apprentice;Малечок|Little one;Практикант|Intern'), collared: T('Госпоѓа|Madam;Тетка|Auntie;Баба|Granny;Комшивка|Lady next door;Библиотекарка|Librarian'), wood: T('Шумар|Forester;Кмет|Village mayor;Ловочувар|Gamekeeper;Планинар|Mountaineer'),
  stock: T('Селанец|Countryman;Филозоф|Philosopher;Пустиник|Hermit'), turtle: T('Поетеса|Poetess;Романтик|Romantic;Летувач|Summer guest;Вљубен|Lovestruck'), red: T('Домат|Tomato;Пожарникар|Fireman;Пиперка|Pepper'), brown: T('Кафеџија|Coffee man;Чоколадо|Chocolate;Костен|Chestnut'),
  silver: T('Златар|Jeweller;Банкар|Banker;Господин|Gentleman'), pied: T('Молер|House painter;Уметник|Artist;Мозаик|Mosaic;Баничар|Pastry man'), grizzle: T('Мудрец|Sage;Академик|Academician;Снегулко|Snowy'), ashbar: T('Ќерамида|Roof tile;Тулар|Bricklayer'), ashcheck: T('Килимар|Carpet maker;Пазарџија|Market man'),
};
const EPI = {
  fat: T('Полн Бурек|Full Burek;Двојна Порција|Double Portion;Тавче Гравче|Baked Beans;Сарма|Cabbage Roll;Шампита|Marshmallow Pie;Лебарка|Breadbasket;Буре|Barrel'), slim: T('Чачкалица|Toothpick;Макаронче|Noodle;Без Појадок|No Breakfast;Струја|Wire;Спагет|Spaghetti'),
  big: T('Џамбо|Jumbo;Планина|Mountain;Автобус|Double-decker;Камион|Truck;Водно|Mount Vodno'), small: T('Троха|Crumb;Копче|Button;Бонбона|Bonbon;Грашок|Pea;Ситнеж|Small Change'),
  neck: T('Перископ|Periscope;Жирафа|Giraffe;Антена|Antenna;Милениумски Крст|Millennium Cross'), noNeck: T('Без Врат|No Neck;Тенџере|Cooking Pot;Топка|Ball'), beak: T('Клешта|Pliers;Шрафцигер|Screwdriver;Носоња|Big Nose;Отворач|Bottle Opener'), stub: T('Копченце|Snub;Пупка|Bud;Кусоклун|Shortbill'),
  legs: T('Штула|Stilts;Кошаркар|Basketball Player;Долги Гаќи|Long Trousers'), short: T('Ниско Возило|Low Rider;Табуре|Footstool'), shine: T('Бензин|Petrol Puddle;Дискотека|Discotheque;Шљокица|Sequin;Неон|Neon'), pied: T('Фластер|Sticking Plaster;Точкаст|Spotty;Мапа|Road Map;Недобоен|Half-painted'),
  whiteFl: T('Бели Ракави|White Sleeves;Ракавици|Gloves'), whiteHead: T('Плешко|Baldy;Пена|Foam;Павлака|Sour Cream'), whiteTail: T('Белоопаш|White Tail;Салфетка|Napkin'), ring: T('Со Алка|With a Ring;Нараквица|Bracelet;Регистриран|Fully Registered'), puff: T('Перница|Pillow;Јорган|Duvet;Кифла|Bun'),
  dark: T('Полноќ|Midnight;Турско Кафе|Turkish Coffee;Асфалт|Asphalt'), light: T('Млеко|Milk;Сирење|White Cheese;Облак|Cloud'), warm: T('Ајвар|Ajvar;Буковец|Chilli Flakes;Тула|Brick'), cere: T('Карфиол|Cauliflower;Пуканка|Popcorn'),
  worn: T('Преживеан|The Survivor;Стар Борец|Old Fighter;Половен|Second-hand;Пред Пензија|Nearly Retired;Без Технички|Failed Inspection'), wreck: T('За Делови|Sold for Parts;Реликвија|Relic;Од Пред Земјотресот|Pre-earthquake;Последна Опомена|Final Warning'),
  _: T('Брзиот|The Fast;Гладниот|The Hungry;Мрзливиот|The Lazy;Префинетиот|The Refined;Сомнителниот|The Suspicious;Дремливиот|The Drowsy;Гласниот|The Loud;Незапирливиот|The Unstoppable;Загрижениот|The Worried;Убавиот|The Handsome;Тајниот|The Secret;Вечниот|The Eternal;Збунетиот|The Confused;Гордиот|The Proud;Крадецот|The Thief;Без Билет|No Ticket;Со Попуст|On Discount;На Одмор|On Vacation;Слатко од Смокви|Fig Jam;Гевречето|The Little Gevrek'),
};
const PLACE = T('од Камен Мост|from the Stone Bridge;од Плоштад|from the Square;од Чаршија|from the Old Bazaar;од Бит Пазар|from Bit Pazar;од Карпош|from Karposh;од Аеродром|from Aerodrom;од Ѓорче|from Gjorche;од Чаир|from Chair;од Бутел|from Butel;од Кисела Вода|from Kisela Voda;од Дебар Маало|from Debar Maalo;од Капиштец|from Kapishtec;од Тафталиџе|from Taftalidje;од Автокоманда|from Avtokomanda;од Железара|from Zhelezara;од Градски Парк|from the City Park;од Кале|from the Fortress;од ГТЦ|from GTC;од Железничка|from the Railway Station;од Водно|from Vodno;од Матка|from Matka;од Кеј|from the Quay;од Лисиче|from Lisiche;од Драчево|from Drachevo;од Сарај|from Saraj;од Шуто Оризари|from Shuto Orizari;од Топаана|from Topaana;од Нерези|from Nerezi;од Козле|from Kozle;од Влае|from Vlae;од Маџари|from Madjari;од Зелен Пазар|from the Green Market;од Универзална|from Universal Hall;од Треска|from Treska;од петтиот кат|from the fifth floor;од трафиката|from the kiosk;од балконот|from the balcony;од пекарата|from the bakery');

const hex = h => { const n = parseInt(h.slice(1), 16); return [n >> 16, n >> 8 & 255, n & 255].map(v => v / 255); };
const toHex = c => '#' + c.map(v => Math.round(Math.min(1, Math.max(0, v)) * 255).toString(16).padStart(2, '0')).join('');
function sample(seed) {
  const r = rng(seed), pick = a => a[Math.floor(r() * a.length)], gauss = s => 1 + s * (r() + r() + r() - 1.5) / 1.5, maybe = p => r() < p;
  let C = CLASSES[0], x = r() * CLASSES.reduce((s, c) => s + c.w, 0); if (seed > 0) for (const c of CLASSES) if ((x -= c.w) < 0) { C = c; break; }
  const plain = seed === 0, base = C.shape || {}, shape = {}, vary = { size: .1, bodyW: .16, bodyD: .11, neckLen: .22, neckW: .15, headS: .06, beakL: .17, beakW: .14, cere: .3, eyeRing: .5, tailL: .1, wingL: .06, legL: .15, featherW: .12 };
  for (const k in vary) shape[k] = (base[k] ?? 1) * (plain ? 1 : gauss(vary[k])); for (const k of ['tailN', 'tailFan', 'tailUp', 'posture', 'crest', 'muff']) if (base[k] != null) shape[k] = base[k];
  shape.posture = (shape.posture || 0) + (plain ? 0 : 8 * (r() - .5));
  const pal = { ...(C.pals ? pick(C.pals) : C.pal) }, hue = [1 + .07 * (r() - .5), 1 + .04 * (r() - .5), 1 + .08 * (r() - .5)], lum = plain ? 1 : lerp(.8, 1.16, r());
  for (const k in pal) if (k !== 'ir') pal[k] = toHex(hex(pal[k]).map((v, i) => v * (plain ? 1 : hue[i]) * (pal.head === WHITE.head ? Math.max(.96, Math.min(1, lum)) : lum)));
  const mutt = !C.wild && !plain, irisSet = ['#d9661c', '#c94714', '#e08a24', '#b83a14', '#d8b04a', '#e8e2d2', '#7a2e16'];
  const look = { pal, pattern: C.pattern, barFade: C.barFade || 0, grizzle: C.grizzle || (mutt && maybe(.06) ? .35 : 0), pied: C.pied ? lerp(...C.pied, r()) : mutt && C.id !== 'white' && maybe(.13) ? lerp(.12, .35, r()) : 0, piedSeed: r() * 50,
    whiteFlights: mutt && maybe(.12) ? 1 + Math.floor(r() * 5) : 0, whiteHead: mutt && maybe(.05) ? 1 : 0, whiteTail: mutt && maybe(.06) ? 1 : 0, whiteWing: C.whiteWing || 0, whiteBelly: C.whiteBelly || 0, cap: C.cap ? 1 : 0, capColor: pick(['#5a2a1e', '#26282d', '#8a7a55', '#5c6570']),
    collar: C.collar || 0, patch: C.patch || 0, stripes: C.stripes || 0, lace: C.lace || (mutt && maybe(.05) ? .5 : 0), ir: pal.ir * (plain ? 1 : lerp(.65, 1.25, r())), irHue: plain ? 0 : r() * 2 - 1, contrast: plain ? 1 : lerp(.7, 1.15, r()),
    iris: C.iris || (plain ? '#d9661c' : C.id === 'white' && maybe(.5) ? '#2a1712' : pick(irisSet)), bill: C.bill || (['white', 'red', 'ashbar', 'ashcheck'].includes(C.id) ? '#c9a08e' : '#35363b'), cere: C.cere || '#d8d2cb', foot: pick(['#91504f', '#85474a', '#9d5d57', '#7c464c']), claw: maybe(.75) ? '#2b2726' : '#b79a88',
    ring: pick(['#c8202c', '#1f56a8', '#d9a514', '#1c8a4b', '#8b8f94', '#e2e2de', '#7a2b8f']), seed: r() * 100 };
  if (C.stripes || C.collar || C.patch) look.whiteFlights = 0;
  const ringed = plain ? false : maybe(C.ring ?? (C.wild ? .02 : .1)), male = r() < .5;
  // traits, most striking first
  const tags = []; const tag = (k, on) => on && tags.push(k), S = shape, B0 = k => S[k] / (base[k] ?? 1);
  tag('fat', S.bodyW * S.bodyD > 1.17); tag('slim', S.bodyW * S.bodyD < .84); tag('big', S.size > 1.1); tag('small', S.size < .87); tag('neck', S.neckLen > 1.09); tag('noNeck', S.neckLen < .91); tag('beak', B0('beakL') > 1.08); tag('stub', S.beakL < .75); tag('legs', S.legL > 1.07); tag('short', S.legL < .9);
  tag('pied', look.pied > .1); tag('whiteFl', look.whiteFlights); tag('whiteHead', look.whiteHead); tag('whiteTail', look.whiteTail); tag('ring', ringed); tag('shine', look.ir > 1.08); tag('dark', C.id === 'black' || C.id === 'tcheck'); tag('light', pal.head > '#e'); tag('warm', ['red', 'ashbar', 'ashcheck'].includes(C.id)); tag('cere', S.cere > 1.3); tag('puff', S.featherW > 1.07);
  const titles = TITLE[C.id] && maybe(.7) ? TITLE[C.id] : TITLE._, ti = pick(titles), form = r(), f = form >= .3 && form < .5 ? pick(FIRST) : pick(LADY.test(ti[0]) ? FIRST.slice(FEM) : FIRST.slice(0, FEM)), key = tags.length && maybe(.85) ? pick(tags) : '_', ep = pick(EPI[key]), pl = pick(PLACE), wornR = r();
  const name = worn => { const e = worn > .8 ? EPI.wreck[Math.floor(wornR * EPI.wreck.length)] : worn > .5 ? EPI.worn[Math.floor(wornR * EPI.worn.length)] : ep, F = latin(f);
    if (worn <= .5 && form < .3) return [`${ti[0]} ${f} ${pl[0]}`, `${ti[1]} ${F} ${pl[1]}`];
    if (worn <= .5 && form < .5) return [`${f} „${e[0]}“ ${pl[0]}`, `${F} “${e[1]}” ${pl[1]}`];
    return [`${ti[0]} ${f} „${e[0]}“`, `${ti[1]} ${F} “${e[1]}”`]; };
  const word = (v, lo, mid, hi, a = .92, b = 1.08) => v < a ? lo : v > b ? hi : mid, pats = ['plain', 'two bars', 'checker', 'dark checker'];
  const traits = [['Class', `${C.mk} (${C.en})`], ['Weight', `${Math.round(310 * S.size ** 3 * S.bodyW * S.bodyD)} g`], ['Length', `${(33 * S.size).toFixed(0)} cm`], ['Build', word(S.bodyW * S.bodyD, 'slim', 'average', 'stout')], ['Neck', word(S.neckLen, 'short', 'average', 'long')], ['Beak', word(S.beakL, 'short', 'average', 'long')], ['Legs', word(S.legL, 'short', 'average', 'long')],
    ['Wingspan', `${(68 * S.size * S.wingL).toFixed(0)} cm`], ['Tail', `${S.tailN || 12} feathers`], ['Pattern', look.lace ? 'laced' : pats[look.pattern]], ['White marks', [look.pied > .1 && 'splashes', look.whiteFlights && 'flights', look.whiteHead && 'head', look.whiteTail && 'tail', look.patch && 'neck patch', look.whiteWing && 'wings'].filter(Boolean).join(', ') || 'none'],
    ['Neck shine', look.ir < .2 ? 'none' : look.ir > 1.05 ? 'strong' : 'normal'], ['Crest', ['none', 'tuft', 'shell'][S.crest || 0]], ['Feet', S.muff ? 'feathered' : 'bare'], ['Leg ring', ringed ? 'yes' : 'no'], ['Grizzle', look.grizzle ? 'yes' : 'no'], ['Posture', word(shape.posture, 'level', 'normal', 'upright', -2, 3)]];
  return { seed, cls: C, shape, look, ringed, male, tags, name, traits, headPose: C.head };
}
const titlesN = Object.values(TITLE).reduce((s, a) => s + a.length, 0), epiN = Object.values(EPI).reduce((s, a) => s + a.length, 0);
window.PigeonBirds = { sample, CLASSES, counts: { first: FIRST.length, titles: titlesN, epithets: epiN, places: PLACE.length, combos: titlesN * FIRST.length * (epiN + PLACE.length) + FIRST.length * epiN * PLACE.length } };
})();
