# Character animation review

Generated with `python tools/shot_character_animation.py docs/character_animation` using the game's tier-3 meshes and texture atlas. Each PNG is a labelled frame sheet; each GIF shows the same poses in sequence. Hero run timing approximates full-speed running; the other GIFs are fixed-rate previews. The landing sequence includes a jump pose and two standing frames. The pedestrian roll is a pose preview; gameplay currently triggers this recovery on the player only.

The roll's middle poses balance on the head and the transition from the back to standing is abrupt. These renders use a fixed camera and default raylib shader, so they do not represent the full in-game lighting or camera.
