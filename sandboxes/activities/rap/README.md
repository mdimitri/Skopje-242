# Меѓу блокови • city circles and standalone rehearsal

Open МИНИ ИГРИЦИ → Меѓу блокови • Рап дуел or run rap.bat after normal setup. Resize or maximise the standalone window, or toggle borderless fullscreen with F11 or Alt+Enter. In solo play open Активности → Рап дуел on the map. Walk up to a pink microphone and press U to watch, then U to choose an opponent. Launch runDebug.bat sandbox rap for a frozen answer clock (БЕЗ РОК). The beat, selection and manual submission keep working.

I stopped because a beat bounced between the balconies. I stayed to hear the bench quote my own line back. Practice starts with a 4.2-second walk towards a live set. WASD takes over immediately. E watches and U joins even during the approach. City visitors start in watch mode. Hood, beat, view, time of day, crowd, voice and dance phrase can vary. The crew keeps trading lines if you walk away.

The right hand brings up the mic, the left marks the beat. Press once on a reply or its number. Holding, dragging or releasing earns nothing extra. Let the lens drift, freeze it or orbit by hand. “Ај од клупа на микрофон!” Watch for the last word as the bar runs down. “Фати ја римата, темата ја имаш.” A bus answer in a love song earns a groan. Answer the next one cleanly for “Ете те, се врати побрзо од петка!” Leave space for the instrumental after each exchange. A quick perfect answer earns extra points.

Prove one miss and recovery before expanding the deck. Carry the exact choices to a local mixtape, replay it and compare with a second run. Keep practice and abandoned runs off the tape. Check a fresh launch, muted play, two fast inputs, clock expiry, close and reverse angles, low detail and a returning listener. Independent playtests and a full vocal session belong to later review.

## Play sheet

- Walk with WASD. Q and E cycle crews, with F replacing E up close. E watches in range. U enters setup, including from watch. Escape backs out. At the courtyard or on window close, confirm exit with Y or resume with Escape. X saves the selected or latest finished battle as a demo clip from the exit menu. Y confirms abandoning a live set.
- In setup use 1–3 to pick an MC. The next screen offers 4–7 for the format, F to browse 270 opening tracks and Enter to start. Browse with Q and E, advance to another record with F, and select with 1–5. Hover an MC to audition their look. Click or press the number to choose. Enter accepts the highlighted choice. Each set has 16 exchanges in four acts. The local opening leads to two episodes and the local payoff. F can book a guest for the first episode. The other episode stays local. The three answer widths give 16, 8 or 4 decisions.
- Врати стих and Врати строфа take 1–4 or a click. One reply pays off the setup, one stays on topic and two belong elsewhere. Сложи стих on Easy gives you four choices for the last three words. At 20 and 40 of 60 beats it places a word. Play ahead or undo. Two correct positions earn partial credit. Medium fills one word at one third of the limit. Hard stays manual. Сложи строфа offers 2, 4 or 6 lines for the next slot. Tab toggles the full bank of 8, 14 or 16. Harder opponents favour unrelated bars with matching endings. Fill four ordered slots. Click again to remove a tile, Backspace to undo, Enter to submit. G offers the next word or a rhyme clue.
- A strong answer earns 80–120, a near miss 34–54. The four-line builder averages the four judgements. Exact wording is required apart from case and punctuation in the builders. A timeout scores zero. Targets scale from 40, 68⅓ and 85 points per decision. T cycles ordinary, double and untimed play. Space pauses the verse, sound and clock for reading. H pauses for help.
- B changes the beat. M mutes all, V toggles speech. C toggles camera movement, O toggles background focus on high detail, arrows orbit, wheel zooms, R resets, N toggles night, L changes detail.
- P opens the shelf from the approach or replays the result. Q and E browse. Replays reconstruct the recorded exchanges, including older six-turn tapes with the final selected backing track. They do not capture microphone input or store audio. Completed takes live in output/rap/tapes.json. Four small marks under each opponent show victories by mode.

See [direction and play checks](direction.md) for the UI, lens, replay, writing and research notes.

## Scope and evidence

18 fictional crews, each with three selectable MCs and five support roles. The 144 names share 21 adapted street looks. The rehearsal varies colour, mural, cast, lyrics and backing across a common courtyard layout. hooks.txt holds 270 two-line openings. bars.txt and encores.txt supply four exchanges per topic with near misses that borrow a rhyme or image while missing the meaning. The ambient set plays a hook and an exchange. Each row of stories.txt supplies a plot exchange. Each group of eight frames the two four-exchange episodes. The short call-and-response pairs from signatures.txt, corners.txt and pickups.txt have their own warm-up turns. A random sentence previously attached to each answer often changed its meaning. Each crew has 60 topic exchanges and 24 story exchanges across three framing stories. Its 15 local topics can be paired in 210 orders. The catalogue has 1,512 calls, 1,512 winning replies and 1,512 near misses. The 270 watch hooks are separate. grammar.txt assigns one of five display groups to each word form in the answer banks. Homographs can be ambiguous.

The 40 backing selections include 36 ten-second cuts from six new sessions with percussion arranged on the grid. The mixer cycles 11 vocal percussion loops after 32 beats, rides the record backwards and forwards and layers 11 sampled scratches. Each of six reaction families has ten choices, including edits and layered sounds from shared recordings. The names on B are musical cues. A single recording may carry across cuts. Beat pulses use the music clock. All four answer modes slow scene time to a tenth. A turntable brake and release, drifting specks and a turn marker mark the change. The timed clock starts after 1.35 seconds of free reading. Debug and untimed play freeze both the clock and automatic placements. C suppresses camera movement and the scoring burst. Cue variety and transition timing still need extended listening. The game speech worker reads the bars, using its usual local fallback when Suze is unavailable. The speech cache keeps the unmodified performance. A separate worker in cadence.py trims long gaps, finds nearby loud syllables and fits the last prominent vowel to a beat or subdivision using pitch-preserving overlap-add. The audio callback schedules the start on the next beat, even when the previous line ended inside the same block. It ducks the backing over 8 ms and releases over 40 ms. A cold voice may wait an extra beat. A missing clip can time out after 24 beats. Exact word builds restore the written punctuation before playback and recording. Older tapes keep their saved text. V leaves the backing and reactions on.

The [listening guide](listening.md) links to lyric sources for 34 credits. The game uses original lines. The [writing rulebook](../../../docs/mk%20rap%20rulebook.md), [almanac](../../../docs/mk%20rap%20alamanac.md) and [name bank](../../../docs/mk%20rap%20names.md) are authoring references. The optional camera pulse leaves the prompts steady. The meter borrows the idea of a beat reference from [Hi-Fi Rush](https://twinfinite.net/guides/how-to-show-timing-gauge-in-hi-fi-rush/), and the labelled current call draws on the performing voice cue described in [PaRappa](https://www.psu.com/reviews/parappa-the-rapper-review/). Wrist and ankle streaks sample the previous 0.36 dance beats. Only fast segments leave paint. The pavement carries 18 original neighbourhood illustrations. Two of nine painted handstyles flank the crew name. The live writer adds one of six smaller marks.

Run the game Python on sandboxes/activities/rap/test_rap.py --render from the root with a local tmp folder. Hidden-window tests exercise full sets for all 18 crews, misses, recovery, quality, expiry, duplicate submissions, replay and reload. Check the beat, approach, orbit, hand contact and hints manually. The scene uses the game’s stylised actors and procedural materials. Animation transitions, occasional clipping, exact scratch synchronisation, realistic lighting and extended player retention need review. Original studio vocal performances and full-length recorded songs are outside this build.


## Writing and motion checks

Use the [slang reference](../../../docs/Skopje_slang_bible.txt) for conversational turns, the almanac for source provenance and the rulebook for scene, pivot, breath and rhyme. In Аеродром, петка can mean the bus or a school grade. Check each group of 84 calls with both replies. The three final words must differ. In the first exchange the rider brags about three fives. The winning reply counts errors at the blackboard. The near miss reminisces about easy teachers. Rhyme helps sell both choices. It does not award points. Keep crew biography in the signature pair. The source studies are separate from playable text.

Check a gold hover against the lime selection and move off before clicking. Compare a fast clean reply, a rhyme with a literal misunderstanding, a miss and an expired answer. A stronger burst and longer speed bar reward quicker responses. Use the same camera while the dancer crosses the circle. The 24 step patterns alter foot placement, knee lift, arms and twist. The crowd draws 24 gestures per standing fan in separate bags. These are procedural motions on the existing rigs. Check contact and joints especially during turns. The clip is still a stylised rehearsal.

## City prop preview

street.py supplies two slatted benches, worn plinth, moving platters and pulsing speakers. The isolated preview calls build(hood) once, draws at ground centre with draw(model, at, angle, beat) and unloads the model. Local X runs along the benches. Reserve the 8.35 × 6.12 m apron plus space for the DJ and approach. The rehearsal cars stay in the practice scene. The city uses its existing parking.

## Solo city locations

The labels use the nearest named street. Coordinates are game metres, east then south. The two guest districts have centres beyond the built map. The scene uses the crew’s practice court after entry. The city arrangement stays outside.

| Crew and nearest street | X | Z |
| --- | ---: | ---: |
| Аеродром · Гоце Стојчевски Амбарче | 3651.7 | 1879.3 |
| Карпош · Илинден | -2625.6 | -1246.0 |
| Чаир · Панче Неделковски | 1277.1 | -1622.2 |
| Железара · Филип Филиповиќ | 2668.1 | -1513.6 |
| Кисела Вода · Борис Трајковски | 2894.3 | 2899.9 |
| Дебар Маало · Орце Николов | -624.0 | -490.2 |
| Ѓорче Петров · Шидска | -5594.2 | -1181.6 |
| Тафталиџе · Букурешка | -2554.8 | -328.1 |
| Центар · Димитрие Чуповски | 183.8 | 346.8 |
| Ново Лисиче · Видое Смилевски-Бато | 4022.5 | 1427.5 |
| Ченто • гости во Гази Баба · Палмиро Тољати | 5804.8 | -519.7 |
| Влае · Францe Прешерн | -4237.1 | -1330.0 |
| Драчево • гости во Горно Лисиче · Лисец | 4885.1 | 3545.2 |
| Аеродром · Стар · Пандил Шишков | 2061.0 | 1303.8 |
| Аеродром · Јане · Булевар Јане Сандански | 3153.6 | 1415.6 |
| Кисела Вода · Татарчев · Христо Татарчев | 1741.5 | 2929.9 |
| Чаир · Кемал · Кемал Сејфула | 1236.6 | -2000.1 |
| Хром · Кичевска | -4785.9 | -399.4 |

The sites were selected against local road widths, building footprints, parked cars, solid props, nearby paths, terrain and water. Test by approaching within 5.4 m on foot at street level. Walk away or open another activity to check sound stops. An active wanted level blocks entry. Compare the books in Карпош with the coffee tables in Дебар Маало. Verify these sites after city rebuilds. The guest choices use the east edge for Ченто and Горно Лисиче for Драчево.

## Performance

Camera movement follows the live turn over 1.8 beats. C or manual rotation disables it. A writer traces tags on the wall or pavement. On some corners a handler cues a dog to sit and raise a paw. In pitbull.py the dog uses the stage lighting and a separate pose with 15 joints. Check the back feet, the supporting paw and the lead attachment during the trick. The rehearsal adds zero, two, four or six spectators per courtyard and keeps the turnout stable across detail changes. The street crew uses the smaller footprint. Each shuffled block of six dance phrases has three solos, a mirror routine, a trade where the pair swap tricks and a linked freeze. Each phrase opens with standing footwork, takes two power moves and ends with floor work. The regular on the left steps in as the partner. Check that the second name moves from the bench to the dance credit. In breaking.py, the shoes, hands and head provide floor contact points. The back tuck and butterfly twist have an airborne interval. Each four-count returns through a shared stance. The repertoire is

Indian step, Side rock, Double kick, Two step, Knee pop, Cross rock, Kick ball change, Back rock, Heel dig, Quick shuffle, Salsa back, Double cross, Knee switch, Out step, Criss cross, Front kick, Six step, CC kick, Coffee grinder, Kick through, ZULU spin, Baby sweep, Scissors, Crab freeze, Headspin, Pike freeze, Windmill, Scissor handstand, 1990, Cartwheel, Back tuck, Butterfly twist and Sole check.

Test a quick hit, miss, comeback, partial rhyme and timeout. The verdict pops at centre and settles next to the points. Each outcome has twelve variants including a separate fast-hit group. A short audience response follows the vocal over the continuing beat. Backspace removes the last tile. Clicking an earlier one removes only that tile.

## Replay

From the results or P → Мои снимки, press X to export the chosen replay to rap battles in the game folder. ESC cancels. Video uses the Windows Media Foundation writer from tools/promo/mp4.py, H.264 at 1280 × 720 and 24 fps with 48 kHz AAC. The game regenerates performances from the saved words, result, beat and crew. It honours M and V. It does not record desktop audio, microphone input or time spent deciding. Demo cuts wait for speech off the video clock, hand off on sixteenth notes and layer reactions over the next turn. Automatic shots punch in on cuts. The high-detail lens adds radial blur and colour grading. Bitrate follows estimated duration for a 30 MB target, with an optional FFmpeg pass for oversized files. Check a cancelled export, a second export and playback with audio.

## Listening pass

Read each exchange aloud in order. Cover the last word of both replies. The winner should still answer the setup. The near miss can keep the sound or object while missing the joke. In Аеродром one rider asks for a saved seat. A reply about waiting until retirement turns the late bus against the rider. The other reply rates the seat. Keep warmups separate from scored exchanges.

Use the [artist studies](../../../docs/mk%20rap%20rulebook.md), [listening notes](../../../docs/mk%20rap%20alamanac.md) and [local vocabulary](../../../docs/Skopje_slang_bible.txt) as writing references. Word and vowel counts help check room for a breath. They cannot establish who would say a line. The 1,512 triples, 270 two-line hooks and 1,140 two-line warmups contain 7,356 lyric fields. Crowd reactions are counted separately. Run test_rap.py with --render after changing the banks or grammar.txt.

## Underground revision

The shared banks use explicit Macedonian street language. There is no separate clean version. Read the exchange as two people trying to catch each other out. A specific detail can hit harder than a swear word. Keep the delivery of the wrong answer convincing. On the riverbank the chase changes meaning when the reply tells the MC to give her bike back.

These notes describe earlier drafts and readings of linked transcriptions. Use them as craft references and keep the game text original.

* [Да Џака Накот](https://lyrics.az/da-dzaka-nakot/-/ke-se-najdeme-na-polpat.html) challenges the gap between what someone claims and gives. [Пука Козметика](https://lirik.web.id/p/puka-kozmetika/lirik-lagu-puka-kozmetika-dzingl/) cuts down a pose with everyday details. In the parking exchange the opponent claims a throne. The driver offers to park in his lap.
* [Блажеј СТР2](https://lyrics.az/amp/blazhej-str2/-/ova-e-rap.html) places similar sounds close together. [Тони Зен](https://lyrics.az/toni-zen/-/ba%2A%2A.html) repeats a physical command. Hear the difference between the coins as an orchestra and the bench ordering a driver to rev the engine.
* [Tonyo San](https://lyrics.az/tonyo-san/-/sivilo.html) brings the cost of making music into the verse. [LD Pistolero](https://ldpistol.blogspot.com/) makes the cost of space visible through a family routine. Test Железара’s overtime against the students sharing one bed in shifts.
* [Легијата](https://lyrics.az/legijata/-/legijata-sum-bil.html) lets different speakers own their memories. [Страјк](https://lyrics.az/strajk/-/nemoj.html) leaves space for a difficult admission. Let Ченто miss the absent friends before the crew imitates the engine.

When changing a song or framing story, check topics.txt. The track rows come first, followed by three plot rows per crew. Other crews’ answers with shared subjects stay out of that draw. Rhyme ranking runs afterwards. Test the wrong, partial and winning choices in the same scene.

## Listening check

Listen to the MC, winning reply and near miss in each exchange. Rotate through the crew in order. For each new voice, check both the isolated recording and the mix. In Чаир, Suze spelled out the consonant-only spelling of газ, which broke the rhythm. In Хром, listen for the low voice over the kick. At 86, 96 and 108 BPM compare the word builder with the whole line and replay. Check the last word of the first bar and the next attack in a four-line answer. Pause on the first beat and resume, then switch the backing. Check the same transition in 512-sample live and 2,000-sample export blocks.

The earlier bank’s review covered all 504 exchanges with one local opponent each, plus both player replies. With these 1,512 recordings fitted at all three tempos the first audible sample crossed 0.006 within 13 ms of the scheduled start. The median deviation of the nearby energy peak from the target was 7.22 ms. Those measurements apply to that bank and voice setup only. The new 1,512 exchanges require their own listening pass. Perceived stress, device latency and other speaker assignments require separate listening.
