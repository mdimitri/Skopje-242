# Странични мисии

The Skopje single-player map has 50 side quests. Use **F** at a pulsing magenta contact. The briefing pauses the city, opens again for each new intermediate task, ducks all other game audio and radio by 90%, reads the mission or task text aloud clearly, and provides a **Повтори [R]** button to replay the reading. During a quest, **K** or **Мисија** reopens the briefing, and the pink GPS arrow follows the current objective.

## Editing a brief

Each numbered Markdown file matches the same ID in [catalog.json](catalog.json). Edit the Macedonian words in the numbered file. The first heading is the mission title, followed by the introduction and the contact's quote. Each second-level heading starts a task, in play order. For a choice, its two bullet lines are the two buttons, in order. Keep the task headings and choice lines in that order so they keep their original gameplay and artwork.

A quest may have a timed objective, a vehicle or equipment requirement, a reported crime, or a point at which failure permanently closes the offer. Changing those rules, positions, or rewards takes a catalog or logic change. Artwork is kept in `assets/side quests/<id>/`. Image `0.jpg` is the contact and each remaining number is its corresponding task.

The mission reward shows the money payout and the multiplier grant. There are no separate points: a successful mission first multiplies the current global money multiplier by **1.3**, **1.7**, or **2.5**, then pays its denar reward at the new rate. The ongoing multiplier applies to all money earned from actions and crimes, and repeated similar hits or crimes within 2 seconds escalate progressively by **1.5×** per successive hit (up to 12 steps). Saves hold the active step, decisions that affect later tasks, timers, completed and permanently failed offers, and the money multiplier.

From the project root, run `python tools/test_side_quests.py --world data/cache/world` with the game runtime to verify the catalog, images, world positions, state transitions and old-save defaults.
