# Меѓу блокови • standalone rehearsal

Open МИНИ ИГРИЦИ → Меѓу блокови • Рап дуел or run rap.bat after normal setup. This practice scene has no placements in the live city. Launch runDebug.bat sandbox rap for a frozen answer clock (БЕЗ РОК). The beat, selection and manual submission keep working.

I stopped because a beat bounced between the balconies. I stayed to hear the bench quote my own line back. In this practice courtyard walk up from the open side. The crew keeps trading lines if you walk away. Keep the circle out of roads, stairwells and midnight bedroom windows on the eventual city pass.

The right hand brings up the mic, the left marks the beat. Press once on a reply or its number. Holding, dragging or releasing earns nothing extra. Let the lens drift, freeze it or orbit by hand. “Ај од клупа на микрофон!” Watch for the last word as the bar runs down. “Фати ја римата, темата ја имаш.” A bus answer in a love song earns a groan. Answer the next one cleanly for “Ете те, се врати побрзо од петка!” Leave space for the instrumental after each exchange. A quick perfect answer earns extra points.

Prove one miss and recovery before expanding the deck. Carry the exact choices to a local mixtape, replay it and compare with a second run. Keep practice and abandoned runs off the tape. Check a fresh launch, muted play, two fast inputs, clock expiry, close and reverse angles, low detail and a returning listener. City placement, strangers' playtests and a full vocal session belong to later review.

## Play sheet

- Walk with WASD. Q and E cycle crews, with F replacing E up close. E watches in range. U enters setup, including from watch. Escape backs out. Y confirms abandoning a live set.
- In setup use 1–3 to pick an MC, 4–7 for the format, F to browse the 65 opening tracks and Enter to start. Six exchanges mix three local picks with less-played themes. Choosing a guest opener replaces the first local track. A four-line medley draws another six.
- Врати стих and Врати строфа take 1–4 or a click. One reply pays off the setup, one stays on topic and two belong elsewhere. Сложи стих uses a bank of 2, 2.5 or 3 times the target word count, rounded to whole words. Сложи строфа deals 12, 14 or 16 lines. Harder opponents favour unrelated bars with matching endings. Fill four ordered slots. Click again to remove a tile, Backspace to undo, Enter to submit. G offers the next word or a rhyme clue.
- A strong answer earns 80–120, a near miss 34–54. The four-line builder averages the four judgements. Exact wording is required apart from case and punctuation in the builders. A timeout scores zero. Beat the targets of 300, 410 or 510. T doubles reading time with the same proportional bonus. H pauses for help.
- B changes the beat. M mutes all, V toggles speech. C toggles camera movement, arrows orbit, wheel zooms, R resets, N toggles night, L changes detail.
- P opens the shelf from the approach or replays the result. Q and E browse. Replays reconstruct the six exchanges with the final selected backing track. They do not capture microphone input or store audio. Completed takes live in output/rap/tapes.json. Four small marks under each opponent show victories by mode.

## Scope and evidence

13 fictional crews, each with three selectable MCs and five support roles. The 104 names share 21 adapted street looks. The rehearsal varies colour, mural, cast, lyrics and backing across a common courtyard layout. hooks.txt holds 65 two-line openings. bars.txt and encores.txt supply four exchanges per topic, 780 distinct call, payoff and near-miss lines in total. The ambient set plays a hook and an exchange. These are short freestyles. The 156 tour results reuse the same catalogue.

Original Sound renders supply four instrumentals, vocal percussion, three audience cuts and three hand impacts. The mixer moves the instrumental playhead forward and backward for the scratch. The game speech worker reads the bars, using its usual local fallback when Suze is unavailable. The mixer ducks under the voice and admits each ready line on a beat boundary. Cold loads can leave gaps. Timing individual syllables remains a listening task. V leaves the backing and reactions on.

The [listening guide](listening.md) links to lyric sources for 34 credits. The game uses original lines. The optional camera pulse leaves the prompts steady. The meter borrows the idea of a beat reference from [Hi-Fi Rush](https://twinfinite.net/guides/how-to-show-timing-gauge-in-hi-fi-rush/), and the labelled current call draws on the performing voice cue described in [PaRappa](https://www.psu.com/reviews/parappa-the-rapper-review/). The 13 stencils and props are fictional neighbourhood illustrations.

Run the game Python on sandboxes/activities/rap/test_rap.py --render from the root with a local tmp folder. Hidden-window tests exercise six exchanges for all 13 crews, misses, recovery, quality, expiry, duplicate submissions, replay and reload. Check the beat, approach, orbit, hand contact and hints manually. The scene uses the game’s stylised actors and procedural materials. Animation transitions, occasional clipping, exact scratch synchronisation, realistic lighting and extended player retention need review. The live city, original studio vocal performances and full-length recorded songs are outside this build.
