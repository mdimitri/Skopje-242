# Promo reels

`make.py v01 v02 ... v30` captures and encodes the v2 stories into `promoReels/v2/` using the local Windows game environment. Original `r01`–`r33` scripts are retained. The capture runs the actual loaded world but deliberately stages shots, increases draw distance, and applies visual effects. The blue, neon, ghost and heat views are artistic visualizations derived from scene depth, not literal engine wireframes or thermal simulation. Map graphics use loaded world data.

Each output has a JSON sidecar with capture revision, tracked changes, selected world, render scale, track, frame and cut counts. A dirty checkout or untracked source means the revision alone cannot reproduce a capture. Review contact sheets under the temporary `sk242_promo` directory and watch/listen to the encoded files. Check text in each intended platform's safe-zone preview, verify encoded loudness/true peak, and verify the rights of every track for the intended use before publishing. The sidecar does not establish music rights.

For a quick framing check, run `capture.py v01 --preview --scale 1`. Preview captures are deliberately rejected by the encoder. Reels can be costly to render; the game and world data must be available locally.

## Editorial approach

Reel 01 leads with a recognizable landmark, reveals it is a game, shows the map building into a city, and invites viewers to find their street. This follows Meta's advice to [capture attention early and reward it with a story](https://www.secure.facebook.com/business/learn/lessons/create-fb-ig-reels), and YouTube's discussion of [hooks and short-form storytelling](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/). These are creative hypotheses, not a guarantee of reach. Compare different openings with actual retention and swipe data before deciding which performs best.
