# Vehicle cockpit artwork

The wide cockpit sheets use vehicle IDs from `src/vehicles.py`. Each `cockpit-atlas.png` is ImageGen source artwork. The cabin is in the upper panel and the steering wheel, turn stalk, second stalk, GPS mount, left exterior mirror, and center mirror are in the lower strip. The GPS and mirror faces are blank for live game rendering.

The cockpit renderer splits each sheet into a cabin and six component textures at load time. It uses the two side-window openings to mask the exterior mirrors. The Yugo and Golf use their separate `wide-cabin.png` artwork with the shared wheel and mirror assets. Some generated sheets retain visible edges or backgrounds that can be refined individually.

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
| 18 | 1980s Renault 4 GTL, sparse dark dashboard with small rectangular hood, exposed painted door tops, tall umbrella gear lever through the dash, thin black two-spoke wheel |
| 19 | late-1980s Fiat 126p, very narrow cabin and thin pillars, tiny recessed rectangular binnacle, simple black plastic dashboard, shallow central tunnel and thin two-spoke rim |
| 20 | mid-1990s Fiat Punto Mk1, rounded gray molded dash, oval central vent panel and simple center stack, curved instrument hood, plain four-spoke wheel |
| 21 | late-1980s Fiat Uno Mk1, squared black and gray dashboard, rectangular instrument hood with prominent side switch pods, modest center stack and plain two-spoke rim |
| 22 | late-1980s Opel Kadett E, long squared charcoal dashboard, wide rectangular instrument hood and twin center vents with stacked heater controls, period plain steering wheel |
| 23 | late-1990s Opel Astra F Caravan, restrained charcoal dashboard with broad rounded instrument hood and slim horizontal center vents, squared mid-console, cloth doors and four-spoke wheel |
| 24 | late-1980s Audi 80 B3, rounded black dash with a broad hooded gauge cluster, rectangular central ventilation grille and sloping slim center stack, restrained gray fabric and plain four-spoke wheel |
| 25 | mid-1990s BMW E36 saloon, black cabin with distinctive driver-angled center stack, twin central rectangular vents, wide twin-dial hood, period manual console and plain four-spoke wheel |
| 26 | early-2000s BMW X5 E53, high upright SUV driver position, broad dashboard with wood strip and twin high central vents, integrated navigation recess left blank, tall center tunnel and plain multi-spoke wheel |
| 27 | early-1990s Mercedes-Benz W124 Balkan city taxi, black dashboard with long rectangular vents and broad three-gauge opening, understated zebrano console, small period taxi meter and plain four-spoke steering wheel |
| 28 | early-2000s Mercedes-Benz S-Class W220 saloon from 1999–2005, dark leather, rounded sweeping dashboard with a continuous walnut belt, sculpted twin center vents with a dark navigation recess and smooth rounded central cascade, period center tunnel and plain unbadged four-spoke wheel |
| 29 | classic Mercedes-Benz G-Class W463, upright near-vertical windshield and squared dash, black grab handle over glovebox, boxy center vents, short upright utility console, plain four-spoke steering wheel |
| 30 | 2006–2013 Mercedes-Benz Sprinter NCV3 high-roof European left-hand-drive delivery van, slabby molded gray dashboard with large central radio area, deep storage pockets, vents at both ends of the vertical center stack and small manual gear selector beside the steering column, tall upright windshield and plain unbadged four-spoke wheel |
| 31 | mid-1990s Volkswagen Passat B4 sedan (1993–1997), low squared factory dashboard with a wide simple analog instrument recess, horizontal vents above a plain single-DIN radio, angular early-1990s door trim, modest tall manual gearshift and plain four-spoke wheel. Keep the angular B4 cabin geometry and period controls. |
| 32 | mid-1990s Volkswagen Golf Mk3, chunky charcoal dash with arched instrument hood, two recessed center vents and stacked rotary heater controls, black cloth door cards and plain four-spoke steering wheel |
| 33 | early-2000s Volkswagen Caddy compact delivery van, durable charcoal dashboard, twin rectangular center vents, open storage cubbies and vinyl load-use trim, plain durable four-spoke wheel |
| 34 | 1990s Volkswagen Transporter T4 passenger van, tall windshield and high dash, horizontal rectangular instrument opening, utilitarian gray plastics, center vent band and floor-mounted shifter, plain four-spoke wheel |
| 35 | early-2000s Renault Clio II, rounded charcoal dash, curved center vents, compact rounded instrument hood and simple radio stack, softly molded doors and plain three-spoke steering wheel |
| 36 | early-2000s Toyota Corolla E120, practical soft-gray dash with rounded pod for instruments, two horizontal center vents above a plain radio and three rotary climate dials, gray cloth doors and plain three-spoke wheel |
| 37 | early-2000s Toyota Land Cruiser off-road wagon, tall broad windshield, sturdily padded charcoal dashboard, wide rectangular vents, molded grab handles, tall center tunnel with transfer selector and plain four-spoke wheel |
| 38 | first-generation Nissan Qashqai J10, medium-high crossover eye position, charcoal dash with twin central vents high over a compact radio screen, rounded twin-dial hood, modest silver trim and plain three-spoke wheel |
| 39 | first-generation Dacia Duster, tall SUV cabin with economical hard gray plastic, large circular vents across the dash, squared radio and rotary climate controls, tall manual shifter and plain three-spoke wheel |
| 40 | first-generation Dacia Logan sedan, low no-frills charcoal dash with four circular air vents and a small recessed radio, basic manual center tunnel, molded gray door cards and plain three-spoke wheel |
| 41 | first-generation Kia Picanto SA, narrow city-car interior, compact gray dash with hooded round instruments, small twin rectangular center vents, compact radio and climate panel, plain small rounded three-spoke wheel |
| 42 | early Tesla Model S pre-facelift, low broad dashboard with recessed digital instrument screen behind the removable wheel and a large dark blank portrait touchscreen integrated into the center stack. Adapt the console to the electric Model S with shallow storage and column selector. Bottom-row GPS asset is the portrait map touchscreen bezel, not an aftermarket standalone navigator. Plain round period three-spoke wheel with unmarked horn pad |
| 43 | mid-2000s Hummer H2, very broad upright cabin with vertical windshield, massive charcoal dashboard, silver-trimmed round air vents, thick center stack and high wide transmission tunnel with chunky automatic lever, plain thick multi-spoke wheel |
| 44 | first-generation Smart Fortwo 450, very short two-seat city cabin, broad arcing dash with compact instrument pod and separate small round upper pods, round vents, contrasting dark gray plastics and short automatic selector, plain compact two-spoke wheel |
| 45 | first-generation Porsche Cayenne 955, tall sporting SUV cabin, charcoal dash with a deep multi-dial cluster, rectangular central ventilation strip, silver upright console supports framing the dark infotainment recess, tall automatic tunnel and plain unbadged three-spoke wheel |
| 46 | early Range Rover L322, upright luxury SUV cabin with broad horizontal dash, restrained walnut and silver trim, squared center vents, vertical multimedia and climate controls, substantial auto console and plain unbadged four-spoke wheel |
| 47 | first-generation Skoda Octavia Mk1 police patrol sedan based on the game's Octavia model, charcoal utilitarian dash and paired rectangular central vents, broad molded instrument hood, plain four-spoke wheel, discreet dash-mounted patrol radio blank and GPS mount, no crests or lettering |
| 48 | Skopje high-roof ambulance with an early Mercedes Sprinter-style cab, high windshield, gray molded dashboard with short manual selector, and small plain radio and emergency-light controls; civilian ambulance driving area only, no medical markings or decals |
| 50 | European municipal refuse truck in the game's green cab-over design, tall square windshield, industrial charcoal dash, durable rubber flooring, tall driver door glass and large vertical exterior mirror assembly; blank service controls |
| 51 | European cab-over concrete mixer based on the game's orange four-axle work truck, high driver's eye, large upright windshield, deep black heavy-truck instrument surround, practical gray console and tall exterior mirror housing |
| 52 | yellow American heavy-duty pickup-based recovery tow truck, upright windshield, broad molded pickup dashboard and steering column, sturdy center storage, exterior tow mirror on a long arm and a plain dash-mounted GPS |
| 53 | small Balkan bakery delivery van based on the game's compact European panel van, basic early-2000s charcoal plastic dashboard, shallow instrument hood, tall manual shifter, durable cloth and dash-mounted blank GPS; small hint of yellow painted window surround |

## Queued briefs

ImageGen reached its usage limit before these sheets could be generated.

| Vehicle ID | Model brief to append |
|---|---|
| 49 | European red cab-over fire engine based on the game's boxy four-door municipal fire truck, high upright windshield, charcoal heavy-truck dash, wide analog cluster, plain emergency switch bank, large nonbranded wheel, and tall reinforced exterior mirror |
| 54 | yellow Balkan postal delivery van based on the game's tall European Sprinter-style van, very upright windshield, practical gray molded dashboard with wide storage trays, small dash-mounted shifter, parcel-use fabric and windshield-mounted blank GPS |
| 55 | classic red Yugoslav IMT farm tractor with the game's boxy enclosed glazed cab. Plain small industrial gauge pod, painted red steel under the windshield, exposed hydraulic levers at seat level, spare black rubber floor, large thin steering wheel, small clamp-on GPS. Separate parts are period-appropriate tractor controls, no passenger-car center console |
| 56 | early-2000s Lincoln Town Car stretch limousine used for weddings, stock wide front cab with plush pale leather, horizontal wood-trim dashboard, broad soft analog instrument recess, column automatic shifter and front desk console, blank removable GPS and unmarked wheel |
| 57 | late-1990s or early-2000s European full-size Skopje–Ohrid intercity coach, tall panoramic forward windshield, high receding cab with wraparound molded instrument pod, separate retarder and shift lever, blank mounted GPS and large tall exterior coach mirror; no passenger compartment seats in the foreground |
| 58 | pink classic VW Type 2-style ice cream van, high panoramic windshield, simple horizontal painted-metal dash, small round dial recess and tall slim gearshift, pale pink exposed painted door tops and period vinyl, blank removable navigation phone in a dash clamp and thin wheel |
