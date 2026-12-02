# Changelog

All notable changes to Скопје · 242. Newest first.

## Патишта и мостови

- Приклучоците на мостовите сега се усогласуваат со патиштата на копно по настилка, ширина и ознаки, а промените во бројот на ленти се изведуваат со постепено проширување или стеснување.

## Попаметно движење на сообраќајот

- Возилата што се движат во обратна насока сега правилно го пресметуваат растојанието до раскрсницата, возилата пред нив и слободните соседни ленти при расчистување метеж.
- Инспекторот за сообраќај сега го прикажува точниот преостанат пат и за двете насоки.
- Проверкава за поминување на црвено сега ја мери стоп-линијата кај вистинската раскрсница на секој семафор, а не кај центарот на групираните светла.

## Low-poly vehicle models

- Police car, police van and police helicopter carry ПОЛИЦИЈА, the ambulance БРЗА ПОМОШ and the fire engine ПОЖАРНА.
- Cars, vans, lorries, buses and the tractor use low-poly meshes (95 models, symmetric, windows kept to their openings) in `assets/cars`, with separate headlights and taillights; the BTR-80, bicycle, moped, scooters and helicopters keep their procedural models. Panels are smooth under reflections, and roof and back clutter is removed.
- The tractor pulls a single-axle trailer of steaming manure that bends like the semi and the articulated bus, and stinks like a full bin.
- Reversing a bending vehicle into its joint stop no longer drags the rear axle sideways: both parts go round together.
- Half as many cars again at every traffic density, and more of them on the multi-lane roads than on side streets.
- Many more car colours, some cars with racing stripes, and the player's Red Lightning stripes are now painted onto the body. Striped cars ride lower and their engines are twice as loud.
- Every everyday car is equally likely, moving and parked.
- The fuel tanker is a rig: a new clean cab with a hinged tank semi-trailer that bends like the semi.
- The driver's door is cut out of each model: it opens on its own hinge and leaves a doorway with the seat behind it.
- Lorries, buses, the semi and the tanker are painted in several colours (cab, box or tank, chassis, roof), varying per vehicle.
- Horns are very loud. After dark striped cars light neon underglow and run open exhausts that pop and bang.
- Paint colour is a parameter, wheels spin and steer, and indicators and night lights follow each mesh's lamps. Each model has a reference sheet (photo, render, wireframe) beside it.

## Version 4.0

- Official version 4.0 includes the current game and world-building improvements.

## Faster world build

- The world build is several times faster (1 × 1 km sample on a 20-thread laptop: 182 s -> about 30 s). One worker pool serves the whole build, road tiles are compiled and their meshes cleaned and draped in parallel, and the slowest single-threaded steps were rewritten.
- Road outlines are merged within 5 mm and buffers use fewer arc segments, so the road mesh has about 10x fewer triangles and a built world is about a third of the size.
- `python tools/build_world.py --tile 1000` builds only a 1 x 1 km square around the centre (own output folder), for quick tests.
- Road tiles are cached: an unchanged tile is loaded instead of compiled (`<world>.stages/roadtiles`).
- Setup installs the libraries with `uv` (pip remains the fallback); the map readers skip unneeded objects and terrain tiles download in parallel.
- Faster single-core steps (roads over tunnels, building moves, street furniture, clean-up), fire escapes meshed on all cores, and the stage cache saves fewer snapshots.
- No more thin see-through lines on large road surfaces: edges are split so neighbouring triangles always agree.
- Worn footpaths are generated per place, so editing the map only changes the paths (and rebuilds the road tiles) nearby. Their layout differs from before.
- Fixed: restarting the build from a middle stage could add bridge piers on the Stone Bridge.

## Traffic: dodge a standing car

- A car held up by a standing car that is not part of a queue (a side-street or slip-road car waiting at its line with its body in the lane, a breakdown) now takes a free neighbouring lane at once, by space, with no timer (`Traffic.DODGE`, switchable in the lab). Before, cars creeping at 0.3 m/s never counted as stuck and sat behind it. Lab, 12 seeds on a Partizanski Odredi sample: time boulevard cars spent blocked by side-street cars 51 s -> 23 s, no more collisions.

## Traffic lab (trafficSimulator.bat)

- New `trafficSimulator.bat` opens a full-screen 2D traffic lab on the built world. It runs the game's own simulation (AI cars, buses, ambulances and fire engines, trains and level crossings, pedestrians, traffic lights) and only measures it, so the lab always matches the current game. Collision boxes and the overlap test are the game's own (`actors.parts`, `actors._sat`).
- Map: zoom, pan, colour layers (road class, live speed / limit, density, standing heat, conflicts, junction level of service, lanes), overlays and street names. Tabs: Live charts (time series, fundamental diagram, speed histogram, LOS mix, worst junctions, event log), Inspect (vehicle, road, junction with its own signal plan), Edit (close roads, obstacles, ambulance calls, car fires, breakdowns, study rectangle, scheduled incidents), Layers, Batch, Explore, Report, Scenario and nine settings tabs.
- Settings are the game's own constants (`Traffic.WAIT`, `signals.GREEN`, `trains.CLOSE`, `transit.MAX_BUSES` ...), read from the game at start and applied live. Every other numeric `Traffic` constant appears on the Advanced tab by itself.
- Study rectangle of any size, up to the whole map: it is cut into tiles of at most 700 m (the game simulates around the player), and every tile x seed runs on its own core.
- Batches: variants, sweeps and presets x seeds in parallel processes (seeded; the game orders some cars by memory address, so repeats differ slightly), with an HTML report on efficiency, safety and speed. The report has 95 % confidence intervals, Welch t-tests against the baseline, HCM level of service per junction, queues, heatmaps, a fundamental diagram and a per-tile table.
- Explore: random and evolutionary search over chosen constants and rule switches on all cores. The best candidates are re-tested on fresh seeds against the game's settings, then shown in a leaderboard.
- Apply to game: the lab writes `traffic_tuning.json`, which the game and its traffic worker load at start through `src/traffic_tuning.py`, the same code the lab runs. Closures and junction changes are stored by coordinates, so they survive a world rebuild. Delete the file to return to the defaults.

## Runtime trees

- Trees are no longer baked into the world file (world format v78): it keeps only each tree's position, radius and kind, and `src/treegen.py` makes the meshes when a chunk streams in. The synthetic demo city has 127,000 trees: about 180 MB of baked tree meshes become a 2 MB list (the real map, roughly 500,000 trees, saves around 0.7 GB).
- 19 Skopje and Balkan species (plane, linden, horse chestnut, black locust, tree of heaven, oak, walnut, maple, Judas tree, mulberry, birch, willow, poplar, cypress, spruce, black pine, cedar, old umbrella pine, dead tree), each varied per tree by a seeded script (height, crown shape, lean, heavy side, gaps, colour).
- Four levels of detail: a solid blob far away, a rounder blob, then a branch skeleton with leaf sprites (alpha-cut textured cards rooted on the limbs, 9 leaf shapes, 4 variants each). Far chunks use the cheapest level.
- A gentle wind sways the trees and shimmers the leaves (`WIND_SWAY` in `src/render.py`, 0 = still). Sun shadows use a plain crown blob so the sprites do not cast square shadows.
- Worlds older than v78 still carry baked trees and draw as before; rebuild to get runtime trees. Fall colours are in the generator (`season`) but not switched on in the game yet.

## Multiplayer world handoff

- Remote driving and turn indicators work without disabling multiplayer updates.
- During separation or a brief loss of world snapshots, a client continues local traffic and pedestrian simulation. Nearby clients wait for usable shared state before handing their simulation back to the authority.
- The multiplayer minimap has a compact 10-second receive and send graph with live ping.
- An independent UDP heartbeat keeps multiplayer connected while a game window is stalled. Closing the game sends the leave or close message before exit.
- Compound fences, gates and rooftop stairs are prepared during loading, removing their geometry build from the first gameplay frame.

## Character detail

- The full pedestrian and hero rosters use redesigned meshes. Graphics → Детали на ликовите sets the maximum detail, with three tiers selected automatically by viewing distance and frame time.

## Sound rework (2026-11-12)
- Every sound effect without a library recording is now synthesised realistically (src/sfx_synth.py): shots, explosions, crashes, glass, doors, machines, crowds, animals, birds. 116 keys that were silent before now play.
- One loudness scale for effects, engines, footsteps, sirens, library ambiences and speech (src/loudness.py, docs/SOUND_LEVELS.md); music was already level.

## v3.1 (2026-11-05)
- Loading splash is a slideshow: the main art plus every image in assets/splash/, random first image, 20 s each, torn-poster strip transition.

## v3 – нов почетен екран

- **Почетна слика:** додека се вчитува (и додека се гради градот, ~8 минути) на целиот екран стои сликата „Skopje 242: Rooftop Noir“. 3D-приказот на коли, луѓе и ликови е отстранет.
- **Мапа и ленти:** долу десно мапата на градот се полни со сè што пристигнува; најдолу преку целата ширина е вкупниот напредок, а над неа лента за чекорот што трае сега, со објаснување во самата лента. Долу лево е детален дневник, брзина на преземање и предупредувања.
- **Музика при вчитување:** случајни песни од папката music/ (исто како радиото во колата), тивко и со звук на „далечно радио“ (тесен опсег, шушкање, бранување на сигналот).
- **Ново главно мени** над сликата: Нова игра, Продолжи (последната зачувана игра), Поставки, Излез – кондензирани големи букви (фонт Oswald, OFL) и розова лента за избраното.

## Патки, гулаби и врани

- **Нови животни:** патки пливаат по реката и езерата и се шетаат по брегот, гулаби колваат по плоштадите и парковите, а врани шетаат по зелените површини. Се појавуваат само во близина на играчот на соодветните површини (никогаш на улица).
- **Плашливи:** трчање, кола, истрели и експлозии ги дигаат во воздух; летаат кружно и слетуваат на ист вид место. Не можат да се повредат. Се слуша крякање / гугукање / грактање.
- Нови модули `src/birds.py`, `src/birdart.py`; тест: `SK242_TEST_BIRDS=1`.
## Графити на ѕидовите

- **Кирилични графити на зградите:** 32 парчиња (балон-букви, тагови, стенсил, налепници, срца, круна) со фрази од речникот на сленг (ЖИМИ МАЈКА, ПЕЕР, ЗАБИ ВО ЅИД, КРИНЏ, ЏАБОЛЕБЧАНЦИ ВОН...), еден атлас (src/graffiti.py) и неколку декали по куќи и блокови (свет v33).

## Сообраќај – помалку судири и заглавувања

- **Без „телепортирање“ во други коли:** кола што е свртена попреку или спротивно на патот (на пример во средина на пресврт на крајот од улица) повеќе не се враќа наназад, а „враќањето на лентата“ се одбива ако таму веќе стои друго возило. Пресвртот на крајот од улица користи целосен волан.
- **Тесен простор:** заглавена кола се провира покрај паркирано или застанато возило со помала резерва, а ако треба и качува рабник до 0,8 м (до 3 м/с). Не тргнува кон пречката додека не заврши заобиколувањето.
- **Пешаци и коли:** пешаците ѝ отстапуваат на сообраќајна кола што наидува (досега само на возила на играчот), а колите сопираат кога некој е покрај или пред телото што се врти.
- **Јазли што не се одврзуваат:** кола заглавена 20–35 с се провлекува низ јазолот наместо да ја блокира улицата засекогаш.
- Нова алатка `tools/traffic_audit.py` брои судири, поминување на црвено, прегазувања и заглавувања на вистинската карта.

## v2.2 – улични кучиња

- **Кучиња скитници:** слатки, малку чупави кучиња (4 боја на крзно) се мотаат околу киосците, местата за храна и контејнерите, одат, трчаат, седат, душкаат, спијат на тротоарите и ги следат луѓето (и преминуваат улица со нив). Не се пешаци: не можат да се застрелаат, убијат или прегазат.
- **Љубезни:** „напад“ со тупаници кон куче го милува (срца, весело скокање, па те следи). Бегаат од истрели, експлозии и тепачки, и секогаш се тргаат од автомобили.
- **Лаат:** гоненат и лаат на велосипедисти, тротинети, мопеди и коњска кола. Лаежот и скимтењето се синтетизирани (без вештачка интелигенција).
- **Лесно за играта:** кучињата постојат само до 190 м од играчот, модел од ~26 кутии по поза (по барање), ~0,2 мс по фрејм.

## v2.1 – библиотека со звуци направени со вештачка интелигенција

- **Паркирани коли:** во густо изградени населби тивките улици (станбени, до 9,5 м широки) се паркирани од двата рабника, со дијагонално паркирање каде што улицата е доволно широка; нема паркирани коли на 16 м од автобуска станица, а коли од улици што се вкрстуваат не се преклопуваат (светот v22).
- **Звучна библиотека:** при секое стартување играта ја запишува листата на потребни звуци во `sound_requests/` (221 звук, 5–10 верзии секој, формат на MOSS-SoundEffect работникот). Звучниот уметник ги генерира во `library/`; играта го наоѓа и го користи наместо вградениот синтетички звук, поединечно за секој звук. Што нема во библиотеката останува на стариот звук. Постапката е во `docs/SOUND_LIBRARY.md`.
- **Реализам:** птици (врани, гулаби, патки на Вардар, славеј, бувови, петел...), шума, парк, река, птици и жаби по предел од картата, различни мотори, гуми и сирени, оружје по вид, судири по материјал, чекори по подлога, градилишта, градски живот, ноќни и дневни амбиенти.
- **Просторен звук:** јачина по растојание и лево/десно; секој пат друга случајна верзија; изедначена гласност; амбиентите меко се вклучуваат и исклучуваат.
- **Проверка на квалитет:** при вчитување секој звук се споредува со очекуваниот профил и се одбиваат бел шум и сиктање, тивки, скратени, исечени, неочекувани тонови, прекини, пукања, повторувања и несвојствени верзии (список во `logs/sound_rejects.txt`); останатите се чистат (тишина на краевите, ниски шумови, меки почетоци и краеви, мазно спојување на циклуси) и далечните звуци се приглушуваат.
- **Звучен дизајн:** изедначена гласност на сите звуци, случајни промени на висината, секоја кола има свој мотор што не се менува (и кога ќе излезеш и влезеш пак), висината следи брзина со менувач, Доплер за коли и сирени, закаснување на звукот по растојание, и со оддалечување на камерата уличниот звук и говорот стивнуваат во пригушен шум на град и ветер.
- **Позвучно како игра:** барањата за звуци се скратени и без филмски ефекти (суво, блиску, остар почеток, без ехо), кратки еднократни звуци; променетите барања се испраќаат повторно, а старите звуци се користат додека не стигнат новите.
- Говорот и сите текстови остануваат непроменети (Suze).

## Необјавено · 242

- Свет v28. Паркирање: дијагонални места целосно на тротоар или трева, паралелни каде што зградата не остава место, половина од колите на широки улици, паркинзи полни 62–85%; пешаците ги заобиколуваат паркираните коли.
- Знаци: еднопосочна на почетокот и забрана за влез на крајот на еднопосочните улици, знаци за автобуска лента.
- Изнајмливи е-тротинети покрај секоја втора автобуска станица (`F`, 30 ден.); децата на игралиштата се истите деца и клоцаат топка.
- Автобуси: станици на надворешниот рабник (не на средина), патниците се обични пешаци, 48 км/ч со нежно сопирање и заобиколување според големината.
- Европски семафори: ротирани глави со бела рамка, штитници за светлата, свиткана рачка.
- Реалистични експлозии и пожар; лизгач за смог до 300% и за загадување од возила во менито.
- Тесни улици: кога две спротивни коли ќе се заглават, едната се враќа назад за да ја пропушти другата, а неколку секунди и двете вртат со двојно помал радиус.
- Возилата вртат околу задната оска (предните тркала управуваат), а не околу средината, па задниот дел не бега надвор. Автобусите заобиколуваат паркирани коли навреме и само колку што треба, само во слободна лента, и не застануваат без причина: пречките ги бараат по својата траса и со вистинската ширина.
- Сообраќај (визуелно, свет v23): семафори и на поголемите главни раскрсници што ги нема во картата, на широките улици со рачка што виси над лентите; „BUS“ ознаки на коловозот кај станиците; на улици со 3+ ленти по насока десната лента е жолта (само за автобуси, колите ја користат како и досега); предните тркала на сите возила се вртат според аголот на воланот.
- Засекување: звуците од библиотеката се декодираат и чистат на помошна нишка (порано 100–500 ms на главната при прво пуштање, по бришење од кешот, на секој круг на циклус и при промена на мотор); дневник на рамки над 100 ms во `logs/game.log`; колата на играчот не држи ослободен модел.
- Брзина: замрзнат GC, поедноставена симулација на далечни ентитети, побрзи модели на пешаци, загревање при вчитување, полесни HUD, скенирање и стриминг.
- Возови: `F` качува во воз на станица и слегува; на крајот од линијата (излегува од картата) се појавуваш на најблиската станица.
- Екран за вчитување: ги покажува сите видови пешаци и именуваните Скопјани со нивните реплики.
- Гума што заквичува: синтетизиран квик (тон околу 1,1 kHz со хармоници) наместо шум.
- Сообраќај: при заобиколување и враќање назад колите вртат 50% поостро; при враќање го свртуваат предниот дел кон слободната страна и потоа заобиколуваат; во метеж се враќа по една кола (онаа со место зад себе). Брзата помош и пожарникарите тргнуваат од раскрсницата со најкраток дозволен пат до повикот. Помалку судари: колите оставаат 25 см бочно, а автобусите гледаат напред според брзината, до задниот крај на возилото пред нив.
- Автобуси: возат во средината на најдесната лента (по истиот распоред на ленти како колите и ознаките), не по ознаката; се раѓаат во лентата; застануваат на сите вистински постојки покрај трасата (231 од 349 наместо 127), секој дел од линијата вози, и нема измислени постојки. Постојките од самата линија во OSM се читаат од датотеката на државата (`transit.json` се чита одново еднаш).
- Податоците за пругата (`rail.json`) и семафорите (`signals.json`) сега се преземаат заедно со остатокот од картата, по двата пата (Geofabrik или Overpass), со напредок на екранот за вчитување. Постоечка карта без нив ги презема само плочките за површини одново.
- Сообраќај (свет v21): предност на раскрсници без семафор (поголемиот пат прв, потоа кој прв стигнал), не се влегува во раскрсница чиј излез е затнат, лево свртување на зелено чека спротивниот сообраќај; побрзо право низ раскрсница, побавно при свртување; следење на колата напред по нејзината брзина и стоп-светла; заглавени коли надвор од видик исчезнуваат и доаѓаат нови (`src/actors.py`).
- Вистинските семафори од OSM (401 точка, `signals.json` од `country.osm.pbf`) наместо измислените, светло на секој прилаз, без светла во внатрешноста на големите раскрсници, подолго зелено за поголемиот пат, а сирената пали зелено пред возилото за итни случаи (`tools/furniture.py`, `src/signals.py`).
- Коли и итна помош се раѓаат и возат само во поврзаната мрежа; прекини до 12 м меѓу улиците се споени; број на ленти од OSM (и ознаките на патот); ограничувања на брзината од OSM без намалување; паркираните коли се до половина на тротоарот (`src/world.py`, `src/services.py`, `tools/build_world.py`, `tools/roads3d.py`).
- Возови: црвени композиции со три вагони возат по најдолгите линии, застануваат на станиците, а рампите на пружните премини се спуштаат и сообраќајот чека; станиците се со име на мапата и мини-мапата (`src/trains.py`, `tools/rail.py`, `src/hud.py`).

- Железница (свет v20): надвозник на градската пруга (7,7 км, 5,5 м над теренот) што ги пречекорува улиците, 38 пружни премини со ознаки и 5 станици (Скопје, Скопје Север, Ѓорче Петров, Лисиче, Железарница). Податоците за пругата (`rail.json`) се вадат од `country.osm.pbf` без интернет (`tools/fetch_extras.py`, `tools/rail.py`).
- Од возните ленти се отстранети 431 ламба, 32 дрва и 90 столбови и потпори што ги блокираа; столбовите на мостовите повеќе не стојат во улицата под мостот (`tools/build_world.py`, `tools/roads3d.py`).
- Анализа на сообраќајот на вистинската карта: `tools/network_audit.py` (мрежа, раскрсници, пруга, блокатори) и `tools/traffic_study.py` (симулации по населби, густина, час, расположение и итна помош).
- Градилишта на празни парцели во изградениот дел: ограда од лим што се крши, градба во шест фази (од јама со рампа до речиси готова зграда), бетоњерка при влезот, работници што одат, чукаат и копаат, звук на градилиште и прашина (најмалку 3–4 на секој изграден квадратен километар, свет v18, `tools/construction.py`, `src/works.py`).
- Преименување во **Скопје · 242** (одземање на моторно возило според Кривичниот законик): наслов, прозорец, мени, README и постер за вчитување.
- Менито е преуредено по ред: Игра, Свет, Приказ и камера, Звук, Мапа. „Игра“ е прва.
- Променливите на околината се `SK242_*`, а exe-датотеката се вика `Skopje242`.
- Сите македонски текстови се во `text/*.txt` (5554 низи во 8 теми, со коментари за уредникот; вчитани преку `src/texts.py`), проверка со `tools/check_text.py`.

## v2.0 – луѓе што се движат и зборуваат како во Скопје

### Анимација
- Скелет со нозе од колк и колено и раце од рамо и лакт, за твојот лик и за секој пешак.
- Осумфазен циклус на одење и трчање со реална брзина (еден чекор на околу 1,5 м при одење и 2,6 м при трчање), навалување напред при трчање и раце долу кога стои. Рацете што држат предмет се лулаат со него.

### Говор и сленг
- Сите реплики на пешаците, јунаците и населбите се пишувани според `docs/Skopje_slang_bible.txt` (421 збор) и прилагодени на секој тип (стар, жена, дете, кер, префинет, млад, спортист, свештеник, продавач, полицаец) и на сите 24 лика за играње.
- Јазичното ниво 2 („Без цензура“) е сега без сопирачки.
- Твојот лик зборува само кога ќе притиснеш `H` пешки. Нов ред во менито „Колку често зборуваат пешаците“ (0,1x–2x).
- **Удирање:** удри во пешак и ќе мрмори, ќе те псуе, ќе ти се заканува („ќе ти врзам шамар“, „гитла бе“, „мрш“, „фаќај магла“), а по неколку удари ќе се тепа.
- `python tools/check_slang.py --missing` ги листа зборовите од алманахот што играта сè уште не ги користи.

### Коли и звук
- Околу една од десет коли во сообраќајот пушта музика од `music/` во кабината. Приглушена е и тивка, а се слуша само една одеднаш.
- Блиските коли имаат шум од мотор.

### Борба
- Многу повеќе муниција по подигање; замавнатата палка ги крши предметите; скокачки бројки за поени што растат со наградата.

### Улици (верзија на свет 12, се гради сам)
- Улици што продолжуваат, свиваат, се шират или се стеснуваат делат ист пресек со мазен премин. Тротоарите се спојуваат во заоблени агли на раскрсници. Мали височински разлики го прекинуваат трепкањето (z-fighting).

### Документација
- Преуреден README со галерија и распоред на проектот; нови слики (возење, киоск, улици, ноќ) од вистинската мапа.

## v1.2 – судири, борба, продавници и радио

- **Судири:** судири на ориентирани кутии (SAT) за секоја кола со мрежа за груба проверка; сообраќајот сопира за коли настрана; точно туркање пешак–кола; внимателно возење.
- **Хаос:** предмети што се удираат, летаат и се кршат, ударни бранови, верижни пожари и експлозии меѓу коли; ударите и клоцањата ги користат вистинските екстремитети.
- **Пари:** награди за удари, предмети, удирање коли, прегазување и експлозии.
- **Продавници и места (POI):** влези во кафулиња, храна, училишта, здравство, молитвени места, пумпи, банки, маркети, полиција и повеќе преку менија 1–4, со изговорени реплики.
- **Селфи** (`P`), модели на оружје, повеќе детали по улиците.
- **Радио:** пушта локална музика од `music/` со менување станици (`Q` / `E`); нема повеќе симнување радио.
- **Служби:** преработени први одговарачи (поза со распрскување, клекнување за реанимација, повеќе задачи); гонителите се откажуваат од далеку; блок за создавање на запушени раскрсници.

## v1.1 – дотерување и 3D екран за вчитување

- **3D екран за вчитување:** бесконечна улица со сопствените згради, опрема, коли и ликови на играта, шеги и сенки од сонце.
- **11 нови лика:** администраторка, билдер, бозаџија, бурекџија, фитка, наставничка, навивач, палавко, шмизла, средношколец, војник; проширени реплики за приказот и јунаците.
- **Круг 15:** почнуваш како пешак до својата кола (`--car` почнува внатре); првата населба не се најавува; скокачките натписи траат колку што му треба на текстот; слепите улици во 7 м се спојуваат со блиски улици (верзија на свет 11, се гради сам).
- **Поправки:** стоење на мост веќе не се смета за во река; поправен пад при телепорт; поправено исфрлање од приказот така што луѓето и колите не се цртаат како голи сенки; моделот на целиот град се црта само кога недостасува парче од земјата; заеднички модели на коли со буџет и ослободени модели на удрени коли.

## v1.0 – прва јавна верзија (сè до тогаш)

- **Круг 1–2:** прототип одозгора во raylib на Скопје од OSM; генерирани згради, дрвја, сообраќај, пешаци; 59 возила, 39 учесници во сообраќајот, киосци, подигања, натписи на сленг и графити.
- **Круг 3:** 3D улици со ознаки и пешачки, ден и ноќ со осветлување, тепачка, скокање, одземање возила, синтетизиран звук и говор.
- **Круг 4:** мапа 11×7 км, вистински терен и физика на падини, мостови со патека и паѓање, брза помош и пожарна, мени со опции, имиња на населби.
- **Круг 5:** сè на македонска кирилица; екран за симнување со жива мапа од парчиња и чесна брзина; зацврстено симнување со огледала и рокови; Geofabrik PBF патека; постери со шеги.
- **Круг 6–8:** радио во колата (песни со отворена лиценца, мешање, шум); гласот Сузе како единствен глас (RHVoice преку SAPI).
- **Круг 9–10:** семафори со зелен бран, смог, вистински проектили и оружје, дупки од куршуми и црни дамки.
- **Круг 11–13:** тротоарски рабници и предмети што се кршат, јунаци со по 52 реплики, вистински автобуски постојки, ЈСП автобуси на вистински линии што можеш да ги возиш или одземеш, деца на игралишта и училишни дворови.
- **Круг 14:** потврда за излез, менување лик со `L`, профили на Сузе по говорник, реплики „луѓе со проблеми“, екран за приказ (коли и ликови).
- **Поставки и зачувување:** мени со табови, слотови за зачувување и вчитување, избор на лик.

## Сообраќај – забрана за свртување назад
- Колите повеќе не прават U-turn на булевари и повеќекратни патишта; ако го промашат свртувањето, возат околу по легален пат.
- Подобро заобиколување пречки и пешаци при свиткување.
