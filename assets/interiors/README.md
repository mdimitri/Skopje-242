# Vehicle cockpit artwork

The wide cockpit sheets use vehicle IDs from `src/vehicles.py`. Each `cockpit-atlas.png` is ImageGen source artwork. The cabin is in the upper panel and the steering wheel, turn stalk, second stalk, GPS mount, left exterior mirror, and center mirror are in the lower strip. The GPS and mirror faces are blank for live game rendering.

The source sheets need sprite extraction, edge cleanup, and model-specific placement before they can be used by the game. The active Yugo and Golf cockpit assets have separate filenames.

## ImageGen prompt

```text
Create one precise production sprite atlas for a logo-free driving game, wide landscape canvas, genuinely transparent RGBA apertures and sprite backgrounds. Top 75% of canvas is one continuous 16:9-ish photoreal cabin foreground shot straight ahead from the driver's left seat with a wide composition: both full A-pillars, both side window openings, tangible headliner and visors, door tops, full dash, center console and gear lever. Windscreen and side windows are genuinely transparent, with no exterior scenery. Cabin occupies the width within its panel only and ends above a clear transparent horizontal gutter. Main shot contains no steering wheel or mirrors; leave gauge faces blank. Bottom 25% is a straight strip with six visually separated isolated sprites, left to right with transparent gutters: front-on complete steering wheel with transparent holes, turn stalk, lighting or wiper stalk, dashboard GPS module with a plain dark empty screen and mounting foot, driver's exterior side-mirror housing with black blank glass, center rear-view mirror housing with black blank glass. Each sprite fits within its own sixth of the strip. Nothing touches a neighboring sprite. The mounts and controls are model-appropriate, black or dark charcoal, neutral daylight matching the main plate. No words, branding, emblems, logos, captions, labels, borders, extra objects or people. Subject model:
```

| Vehicle ID | Model brief appended to the prompt |
|---|---|
| 2 | 1970s Volkswagen Type 2 T2 Kombi, upright panoramic bus windshield, slim body-color painted steel dashboard, simple round two-dial binnacle and skinny period twin-spoke wheel, tall floor shifter |
| 3 | 1980s Lada Niva 2121, square black utilitarian dash and rectangular binnacle, tall central transmission and transfer levers, slim two-spoke wheel |
| 4 | late 1980s Mercedes-Benz 190E W201, black ribbed molded dashboard with hooded wide instrument cluster, squared recessed vents, zebrano console trim, four-spoke black wheel with a plain hub |
| 6 | late 1990s Skopje urban city transit bus, tall upright windshield and broad angular instrument pod, elevated driver's station and square bus mirrors, no passenger area in front |
| 7 | 1970 Zastava 750 Fico based on Fiat 600D, exposed body-color steel dash, tiny rounded instrument binnacle, low tunnel and thin period steering wheel |
| 9 | 1980s Zastava 101 Skala based on Fiat 128, narrow ribbed black instrument housing, simple sliders, upright low center stack and thin two-spoke wheel |
| 5 | late-1980s Mercedes-Benz 190E W201 yellow city taxi, country-correct left hand drive, simple dashboard taxi meter in addition to the blank GPS module, black cloth trim and plain period four-spoke wheel |
| 8 | 1990s compact single-cab work pickup, tall narrow windshield, upright square dashboard, ribbed vinyl door cards, rubber floor and tall manual shifter, plain four-spoke wheel |
| 10 | early-1990s Zastava Koral 55, dark charcoal dashboard with recessed rectangular binnacle, period square heater vents and black vinyl doors, thin two-spoke wheel |
| 11 | late-1980s Lada Samara 2108, early low angular dash, horizontal heater sliders, large boxy instrument hood and simple two-spoke steering wheel |
| 12 | 1970s VAZ-2103 Lada 1500, long walnut-look dashboard with round black recessed dials, slim bright trim, period thin rim and chrome door handles |
| 13 | 1970s Moskvich 412, body-tone steel and black padded dashboard, horizontal analog cluster opening, black vinyl door tops and very thin round steering wheel |
| 14 | 1980s Trabant 601, body-color painted steel dashboard, tiny circular instrument opening, shelf below dash, tubular gear-selector area and plain thin two-spoke wheel |
| 15 | Wartburg 353 W, late-1970s East German saloon, slim dark horizontal dashboard with a wide recessed strip for instruments, deeply inset glovebox, plain narrow-spoke wheel |
| 16 | early-2000s Skoda Octavia Mk1 Combi, arched recessed cluster, tall double-DIN center stack, charcoal molded plastics and plain four-spoke wheel |
| 17 | late-1970s Citroen 2CV, simple exposed painted steel and gray padded dash, ventilator flap, umbrella-style dash gear selector and single-spoke thin wheel |
