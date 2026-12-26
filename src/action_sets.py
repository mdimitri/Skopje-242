"""Twenty actions for every hero and street person.  One per line: clip (actions.CLIPS), when (s standing, w walking; * = says one
of the ten lines in action_lines.py, in the order of the starred actions), and what it is for this character."""
from functools import lru_cache


@lru_cache(maxsize=None)
def actions_of(key):
    """-> [(clip, 's'/'w'/'sw', speaks, label)]"""
    out = []
    for row in SETS.get(key, '').strip().splitlines():
        name, when, label = row.split(' ', 2)
        out.append((name, when.rstrip('*'), when.endswith('*'), label))
    return out


SETS = {
# ------------------------------------------------------------------------------------------------------------------ heroes
'kumplung': """
belly s* pats his belly after lunch
wipe sw wipes sweat off his bald head
hips s stands with hands on hips, judging the parking
point sw* shows somebody a short cut
back s holds his aching lower back
watch sw checks an old wristwatch
shrug sw* shrugs: not his problem
phone sw* takes a call about a dodgy deal
steer s shows how he drove in ninety-two
scratch sw scratches his bald head
crossed s crosses his arms like a veteran
yawn s yawns loudly
rub s rubs his hands before a deal
count sw counts banknotes on his fingers
peer s peers up and down the street for his car
fist sw shakes a fist at a bad driver
wave sw waves to an old acquaintance
think s strokes his beard stubble and calculates
thumbs sw gives a mechanic's thumbs up
stretch s stretches after a long drive
""",
'maca': """
sing sw* belts out a chorus into her microphone
hair sw fixes her hairdo
kiss sw* blows a kiss to the audience
dance sw dances a few kafana steps
heart s hand on heart for a sad song
cheer sw raises the microphone to the crowd
twirl s turns out her hand like on stage
fan sw fans herself
wave sw waves to fans
offer s holds the microphone out so you sing along
glasses sw touches up around her eyes
call sw* calls for the waiter
count s counts the tips
hips s poses with hands on hips
point sw* points at a generous guest
bow s bows after the number
shrug sw shrugs off a bad night
yawn s yawns after singing till dawn
thumbs sw approves the sound check
drink sw takes a sip for her voice
""",
'mile': """
steer s* mimes turning the wheel while telling a story
smoke sw smokes by the kerb
phone sw* answers the dispatcher
watch sw checks how long the fare has waited
call sw* shouts for passengers
scratch sw scratches his head over the route
point sw* explains which street is jammed
wipe sw wipes his forehead
back s straightens a driver's stiff back
stretch s stretches behind after a shift
count sw counts the day's takings
belly s rubs his stomach, hungry
crossed s waits with arms crossed
shrug sw shrugs at the traffic
fist sw shakes a fist at another taxi
yawn s yawns on the night shift
peer s looks for the next fare
drink sw drinks cold coffee
rub s warms his hands
wave sw waves to a fellow driver
""",
'stojan': """
eat sw* takes a bite of his one sandwich
read s flips through his lecture notes
screen sw* checks if the scholarship has landed
pockets s searches his pockets for coins
scratch sw scratches his head before an exam
beg s* asks to borrow some change
yawn sw yawns after studying all night
count s counts coins twice
text sw texts a classmate
think s works out a cheaper way
facepalm sw remembers a deadline
stretch s stretches from sitting too long
show sw shows off his snack
shrug sw* shrugs: no money
wave sw waves at a colleague from faculty
cheer s cheers that he passed
watch sw checks when the bus comes
rub s rubs his hands, cold
thumbs sw thumbs up for a student discount
inspect s inspects the sandwich
""",
'influenser': """
selfie sw* films a story with his selfie stick
screen sw checks the likes
selfie s tries another angle
thumbs sw* asks for a like
glasses sw adjusts his shades
hair sw fixes his quiff
point sw* points at something viral
dance s does a trending dance
call sw* calls his followers to come closer
kiss sw blows a kiss to the camera
show s shows the phone to the world
flex s flexes for the thumbnail
wave sw waves to a subscriber
shrug sw shrugs at a hater
facepalm s sees a clip flop
cheer s celebrates a viral video
text sw answers a sponsor
think s thinks up a caption
clap s claps to start a take
salute sw salutes the camera
""",
'influenserka': """
selfie sw* takes a selfie with a pout
hair sw tosses her hair
screen sw scrolls her feed
drink sw* sips her takeaway coffee
kiss sw blows a kiss to followers
glasses sw lifts her sunglasses
show s* shows off the new phone case
hips s poses, hand on hip
dance s does a short reel dance
heart s hand on heart: too cute
fan sw fans herself in the heat
text sw* gossips in a voice message
point sw points out a shop window
wave sw waves to a friend
shrug sw shrugs: whatever
inspect s checks her nails
facepalm s cannot believe that outfit
call sw shouts to a girlfriend
clap s claps with delight
peer s looks around for good light
""",
'tetkica': """
hips s* stands guard over the entrance
fist sw* shakes her rolling pin at the youngsters
call sw* shouts up to a balcony
peer s spies who is coming home
swing s practises with the rolling pin
show sw holds up the pin as a warning
crossed s crosses her arms, unimpressed
wipe sw wipes her brow
back s rubs her back after mopping
sweep s mops an imaginary stairwell
point sw* points out a culprit
cross s crosses herself at today's youth
shrug sw shrugs: kids these days
facepalm s despairs of the neighbours
wave sw waves to a neighbour
rub s rubs her hands clean
count s counts who owes for the lift
think s remembers who parked where
yawn s yawns
hair sw straightens her headscarf
""",
'baba': """
cross s* crosses herself
back sw* complains about her back
raise sw lifts her cane to make a point
fist sw* threatens with her cane
peer s squints down the street
inspect s checks what is in her bag
count s counts her pension
wipe sw dabs her forehead
belly s pats her stomach after pills
wave sw waves to another granny
point sw* points with the cane
think s tries to remember what she came for
rub s rubs her cold hands
heart s hand on heart, short of breath
shrug sw shrugs: in my day
call sw calls for her grandson
hair sw tightens her kerchief
facepalm s at the prices
yawn s nods off
hug s clutches her bag from thieves
""",
'dedo': """
read s* reads his newspaper
point sw* lectures, pointing with the paper
back sw holds his back
peer s peers over the paper
swing sw swats a fly with the rolled paper
fist sw* shakes the paper at the government
think s ponders the old days
scratch sw scratches under his cap
watch sw winds his watch
wave sw greets an old comrade
salute s* salutes as in the army
shrug sw shrugs at modern times
count s counts his change
wipe sw wipes his forehead
yawn s yawns
stretch s stretches stiff bones
fan sw fans himself with the paper
call sw calls his friend for chess
crossed s waits grumbling
cross s thanks God for one more day
""",
'pandur': """
write s* writes a fine in his notebook
read s checks his notes
belly s pats his belly, thinking of burek
point sw* orders someone to move along
salute sw* salutes a superior
crossed s watches with arms crossed
hips s stands with thumbs on his belt
offer s asks for papers
watch sw waits for the end of the shift
yawn s yawns on patrol
scratch sw scratches under his cap
phone sw* answers the station
peer s scans for suspects
wipe sw wipes his brow
eat sw sneaks a snack
fist sw warns a troublemaker
think s decides if this is suspicious
thumbs sw approves a gift
stretch s stretches his legs
call sw shouts stop
""",
'doktor': """
glasses sw adjusts his dark glasses
watch sw* takes a pulse by his watch
show sw dangles his car keys
phone sw* cancels a patient
inspect s examines something closely
think s considers a diagnosis
hair sw smooths his quiff
screen sw checks a private message
crossed s stands confidently
count s counts the envelope
point sw* gives stern advice
shrug sw* shrugs: take some rest
yawn s yawns after a night duty
write s scribbles a prescription
rub s disinfects his hands
wave sw greets a patient from afar
facepalm s at a self-diagnosis
stretch s stretches his back
drink sw drinks a strong coffee
thumbs sw says it is nothing serious
""",
'mali': """
dance sw* dances about
cheer sw cheers for no reason
call sw* calls his friends to play
kiss sw sucks his thumb, thinking
scratch sw scratches an itch
point sw* points at something he wants
beg s* begs for a treat
eat sw munches a snack
crossed s sulks with crossed arms
facepalm s remembers homework
box sw boxes the air
flex s shows his muscles
wave sw waves wildly
peer s plays lookout
yawn s yawns
belly s says he is hungry
bend s ties his shoelace
shrug sw says it was not him
clap sw claps
salute sw plays soldier
""",
'radnik': """
drink sw* takes a swig from his bottle
wipe sw wipes sweat after work
back s* rubs his sore back
hammer s hammers an imaginary nail
belly s pats his empty stomach
stretch s stretches his shoulders
hips s watches others work
smoke sw has a smoke break
watch sw* counts down to knocking off
show s holds the bottle to the light
call sw shouts for more mortar
point sw* directs the crane
yawn s yawns at six in the morning
scratch sw scratches under his helmet
count s counts overdue wages
fist sw curses the boss
sweep s shovels
rub s rubs calloused hands
thumbs sw says it will hold
shrug sw shrugs: not paid for that
""",
'burek': """
offer s* offers hot burek from his tray
call sw* cries his wares
wipe sw wipes flour off his brow
eat s tastes his own pastry
show sw shows off the tray
belly s pats his baker's belly
clap s* claps flour off his hands
yawn s yawns, up since three
rub s rubs dough off his fingers
count sw counts the takings
thumbs sw says it is the best in town
back s stretches by the oven
hammer s kneads dough
fan sw fans away oven heat
wave sw waves to a regular
point sw* points to his bakery
shrug sw shrugs: sold out
crossed s waits for the next tray
peer s looks for hungry customers
heart s swears it is all butter
""",
'boza': """
offer s* offers a glass of boza
drink sw takes a sip himself
call sw* cries cold boza
wipe sw wipes his brow
show sw* raises the glass to the light
rub s wipes his hands on his apron
count s counts coins
belly s pats his belly
thumbs sw says it is good for health
back s rests his back from the jug
clap s claps to call customers
wave sw greets a regular
yawn s yawns
fan sw fans himself
think s thinks of grandfather's recipe
shrug sw shrugs at cola drinkers
inspect s checks the glass is clean
point sw* points where to find him
heart s swears on the recipe
scratch sw scratches under his cap
""",
'fitka': """
curl s* does a set of curls with her shaker
drink sw* drinks her protein shake
screen sw checks her step count
stretch s stretches her arms
bend s touches her toes
watch sw checks her pulse
selfie sw* takes a gym selfie
box sw shadow-boxes
flex s flexes an arm
hair sw tightens her ponytail
wipe sw wipes off sweat
dance s warms up in rhythm
thumbs sw cheers you on
call sw* shouts to move more
show s shows off the shaker
hips s stands proud
clap sw claps to the beat
facepalm s sees you eat burek
wave sw waves to a gym friend
back s loosens her back
""",
'bilder': """
flex s* flexes both arms
curl s curls a jar like a dumbbell
drink sw takes protein from his jar
box sw* warms up his punches
crossed s stands with huge arms crossed
flex s admires his biceps
stretch s stretches his lats
belly s pats his abs
show sw* shows off the jar
raise sw presses it overhead
bend s does a deadlift warm-up
thumbs sw says good pump
wipe sw wipes his neck
point sw* tells you to train
yawn s yawns between sets
clap s chalks his hands
heart s thumps his chest
shrug sw shrugs his traps
hips s stands wide
inspect s checks the label
""",
'shmizla': """
hair sw* flips her hair
glasses sw lifts her shades off her head
inspect s digs in her handbag
kiss sw blows an air kiss
show sw* shows off the designer bag
screen sw checks her phone
hips s pouts with a hand on her hip
fan sw fans herself, bored
swing sw swings her handbag
facepalm s cannot stand the tackiness
shrug sw* says whatever
wave sw waves with her fingers
text sw texts her sugar friend
count s counts the card limit
dance s sways to the music
call sw* calls a taxi
peer s looks for someone rich
heart s gasps at a price
yawn s yawns delicately
point sw points at shoes
""",
'palavko': """
eat sw* pops a stolen cherry
show sw* shows the cherries he picked
dance sw skips about
peer s checks the owner is not looking
call sw* yells to his gang
kiss s spits a cherry stone
box sw play-fights
cheer sw cheers
scratch sw scratches a mosquito bite
belly s holds a tummy ache
count s counts his cherries
pockets s checks his pockets for marbles
salute sw salutes like a captain
facepalm s sees his mother coming
shrug sw* says he did nothing
wave sw waves both at once
crossed s sulks
bend s picks something up
swing sw flings a stone
yawn s yawns
""",
'srednoskolec': """
screen sw* scrolls instead of studying
text sw types at lightning speed
selfie sw takes a moody selfie
pockets s fishes for bus money
yawn sw* yawns after first period
dance s nods along to music
hair sw pushes back his hood hair
shrug sw* shrugs: dunno
facepalm s forgot the test
box sw spars with nobody
wave sw greets a classmate
eat sw eats a sandwich
call sw* shouts to his mates
point sw points at a meme in real life
crossed s acts cool
watch sw waits for the break
think s invents an excuse
scratch sw scratches his head
thumbs sw says it is fine
stretch s stretches under the backpack
""",
'vojnik': """
salute sw* salutes smartly
offer s* offers flowers to a passer-by
inspect s admires his bouquet
hips s stands at ease
watch sw counts the days of service
wipe sw wipes under his beret
bend s does a quick warm-up
box sw practises combat
phone sw* rings home
show sw shows the flowers
think s dreams of his girl
call sw shouts a marching command
stretch s stretches his back
belly s is hungry for mum's food
count s counts days to discharge
wave sw waves to a girl
heart s hand on heart for the homeland
yawn s yawns after guard duty
swing sw swipes with the bouquet
thumbs sw* reports all quiet
""",
'navivac': """
cheer sw* chants for the club
raise sw holds his flare high
swing sw* waves the flare about
fist sw shakes a fist at the referee
clap sw claps a terrace rhythm
call sw* starts a chant
drink sw takes a swig
dance sw jumps on the spot
point sw points at a rival
facepalm s relives a missed penalty
crossed s broods after a defeat
screen sw checks the score
shrug sw shrugs: next season
heart s* kisses the badge in his heart
box sw warms up for trouble
wave sw greets the boys
yawn s yawns, lost his voice
scratch sw scratches his head
think s picks a new chant
hips s scouts the street
""",
'administratorka': """
watch sw* says it is break time
write s stamps a form
read s checks a document
glasses sw adjusts her glasses
offer s* asks for one more paper
shrug sw* says come back tomorrow
drink sw sips coffee
screen sw checks her phone
phone sw* gossips on the phone
yawn s yawns at the counter
hair sw pats her bun
facepalm s sees an unfilled form
count s counts holidays left
fan sw fans herself
crossed s refuses with arms crossed
point sw* sends you to window three
stretch s stretches from sitting
think s cannot find the file
inspect s inspects the stamp
wave sw waves to a colleague
""",
'nastavnica': """
read s* reads from her class register
write s marks a grade
pointup sw* raises a finger for silence
glasses sw peers over her glasses
show sw holds up the book
clap s claps for attention
point sw* calls a pupil to the board
crossed s waits for quiet
facepalm s reads an essay
shrug sw despairs of this generation
watch sw checks the bell
think s picks who to examine
call sw* calls after a truant
hips s stands sternly
heart s clutches her chest at the noise
hair sw fixes her bun
yawn s yawns after grading
fan sw fans herself with the book
thumbs sw gives a five
back s rests her back
""",
# ------------------------------------------------------------------------------------------------------------- street people
'Baba': """
cross s crosses herself
back sw* moans about her back
peer s spies on the neighbours
call sw* calls after a child
count s counts coins
inspect s looks into her bag
wipe sw dabs her brow
heart s catches her breath
point sw* points out what is wrong
shrug sw shrugs at prices
fist sw scolds the drivers
wave sw waves to a friend
rub s rubs her hands
hair sw ties her kerchief
facepalm s at today's fashion
think s remembers the old days
belly s holds her stomach
hug s guards her bag
yawn s dozes
swing sw* swats with her bag
""",
'Biznismen': """
phone sw* closes a deal on the phone
watch sw* is late for a meeting
screen sw reads the exchange rate
hips s owns the pavement
count sw counts profit
hair sw smooths his hair
glasses sw cleans his look
point sw* gives an order
shrug sw says business is business
show s shows his briefcase
swing sw swings the briefcase
text sw fires off an email
crossed s negotiates hard
think s calculates a margin
rub s rubs his hands at a chance
facepalm s loses a client
thumbs sw* approves
call sw hails his driver
yawn s yawns
drink sw gulps coffee
""",
'Navivach': """
cheer sw* chants
clap sw claps the rhythm
call sw* shouts the club's name
fist sw shakes a fist
dance sw jumps about
point sw points at rivals
drink sw takes a gulp
facepalm s mourns a goal
box sw shadow-boxes
crossed s looks tough
screen sw checks results
heart s* beats his chest for the club
shrug sw shrugs at the result
wave sw waves to the boys
scratch sw scratches his head
hips s sizes up the street
belly s wants a kebab
yawn s is hoarse and tired
think s plans the away trip
salute sw salutes the stand
""",
'Buregdzija': """
call sw* cries hot burek
wipe sw wipes off flour
clap s claps off flour
belly s pats his belly
rub s rubs his greasy hands
hammer s kneads dough
thumbs sw* recommends the cheese one
count sw counts change
yawn s yawns from the early shift
back s stretches his back
wave sw greets a regular
eat s* tastes a corner
shrug sw says meat is gone
fan sw cools off
point sw* points to the shop
heart s swears it is fresh
crossed s waits for customers
think s plans tomorrow's dough
watch sw watches the oven time
kiss s kisses his fingers: delicious
""",
'Dostavuvach': """
screen sw* checks the address
peer s hunts for the house number
phone sw* calls the customer
watch sw is running late
wipe sw wipes sweat
scratch sw scratches his head at the map
stretch s stretches his legs
text sw messages the app
call sw* shouts a name up to a window
point sw asks which entrance
shrug sw* says the lift is broken
belly s is hungry carrying food
count s counts tips
yawn s yawns
facepalm s got the wrong street
thumbs sw confirms delivery
back s rubs his back
wave sw waves to another courier
drink sw drinks water
think s plans the route
""",
'Chichko': """
belly s pats his belly
hips s watches roadworks
point sw* explains how it should be done
crossed s judges silently
scratch sw scratches his head
smoke sw has a smoke
watch sw checks the time
shrug sw* shrugs
wipe sw wipes his brow
back s holds his back
fist sw* grumbles at a driver
yawn s yawns
wave sw greets a neighbour
peer s cranes to see the fuss
count s counts change
phone sw* answers the wife
rub s rubs his hands
think s ponders football
facepalm s at the parking
thumbs sw agrees
""",
'Student': """
screen sw* checks exam results
read s crams from notes
yawn sw yawns
eat sw bites a sandwich
pockets s counts what is left
text sw* texts about coffee
facepalm s remembers the colloquium
think s memorises
shrug sw* says he will pass it in September
stretch s stretches his neck
wave sw greets a friend
drink sw drinks a cheap coffee
cheer s passed
watch sw waits for the bus
scratch sw scratches his head
dance s nods to headphones
call sw* calls across the street
selfie sw takes a selfie
thumbs sw says cool
rub s warms his hands
""",
'Dete': """
dance sw skips and dances
cheer sw cheers
call sw* calls mum
point sw* points at everything
beg s* wants ice cream
box sw plays fighter
flex s plays strongman
crossed s sulks
wave sw waves
scratch sw scratches
clap sw claps
peer s plays hide and seek
salute sw plays policeman
facepalm s oh no
shrug sw* says I don't know
eat sw eats a wafer
belly s is hungry
yawn s is sleepy
bend s looks at an ant
swing sw swings his arm like a sword
""",
'Rabotnik': """
hammer s hammers
wipe sw* wipes sweat, it is hot
back s holds his back
smoke sw smokes
drink sw* drinks cold beer in his head
sweep s shovels
point sw* signals the driver
call sw* shouts for the foreman
hips s leans and watches
watch sw waits for break
belly s is hungry
stretch s stretches
scratch sw scratches his head
rub s rubs his hands
fist sw curses a tool
shrug sw shrugs: tomorrow
yawn s yawns
count s counts pay
thumbs sw says done
wave sw waves to the crew
""",
'Devojka': """
screen sw* scrolls her phone
selfie sw takes a selfie
hair sw* fixes her hair
text sw* sends a voice note
kiss sw blows a kiss
wave sw waves
dance s sways to a song
shrug sw shrugs
drink sw sips a smoothie
glasses sw pushes up her glasses
hips s waits, hand on hip
watch sw is annoyed he is late
facepalm s at a message
fan sw fans herself
heart s melts at a puppy
point sw* shows a shop
call sw calls a friend
inspect s checks her nails
yawn s yawns
think s cannot choose
""",
'Ti': """
look sw looks around
watch sw checks the time
screen sw* checks the phone
scratch sw scratches his head
stretch s stretches
yawn s yawns
shrug sw* shrugs
wave sw waves
point sw* points
think s thinks
wipe sw wipes his brow
pockets s checks for keys
rub s rubs his hands
crossed s waits
belly s is hungry
call sw* calls out
phone sw answers a call
thumbs sw thumbs up
facepalm s forgot something
hips s takes in the view
""",
'Pandur': """
salute sw salutes
point sw* orders you along
write s writes a ticket
offer s* asks for your licence
crossed s watches
hips s hooks thumbs on his belt
phone sw* radios in
peer s searches the street
belly s thinks about lunch
watch sw waits out the shift
yawn s yawns
wipe sw wipes his brow
fist sw warns you
call sw* shouts halt
think s is this a fine?
scratch sw scratches under his cap
rub s smells a bribe
read s reads the rule book
thumbs sw lets it slide
stretch s stretches
""",
'Parkingar': """
write s* writes out a parking ticket
point sw* points at a badly parked car
peer s checks a number plate
watch sw times your parking
offer s hands you the slip
call sw* calls for the tow truck
shrug sw* says rules are rules
count sw counts tickets
crossed s will not budge
show sw waves his ticket pad
wipe sw wipes his brow
yawn s yawns
back s rubs his back
read s reads a number
screen sw scans a plate
facepalm s parked on the pavement
hips s patrols
rub s is pleased
swing sw swats with the pad
think s zone A or B
""",
'Pop': """
cross s* blesses himself
bow s* bows in greeting
heart s hand on heart
offer s offers a blessing
raise sw lifts his hand in blessing
pointup sw* points to heaven
think s strokes his beard
read s reads a prayer
clap s claps softly
belly s pats his belly after fasting
wave sw greets the faithful
watch sw is late for vespers
phone sw* takes a call about a baptism
wipe sw wipes his brow
count s counts candle money
facepalm s at the sins of youth
shrug sw leaves it to God
yawn s yawns
hips s surveys the flock
sing sw chants
""",
'Hipster': """
drink sw* sips oat coffee
screen sw checks a vinyl price
selfie sw takes an ironic selfie
glasses sw adjusts his frames
think s ponders the underground
shrug sw* says you wouldn't know them
dance s nods to an obscure band
hair sw smooths his hair
crossed s disapproves of the mainstream
scratch sw strokes his chin
read s reads a zine
point sw* spots a mural
facepalm s it's gone commercial
wave sw a small wave
yawn s is bored
rub s warms artisanal hands
inspect s examines a find
heart s truly moved
stretch s does a yoga stretch
thumbs sw* approves the craft
""",
'Influenser': """
selfie sw* films himself
screen sw checks views
thumbs sw* asks to subscribe
glasses sw adjusts shades
dance s does a challenge
point sw* points at content
hair sw fixes his hair
kiss sw kisses the camera
flex s flexes
cheer s hits a milestone
call sw* calls to the fans
show s shows a product
facepalm s the video flopped
text sw replies to comments
think s plans a prank
clap s claps a take
wave sw waves to the lens
shrug sw shrugs at haters
heart s thanks his followers
salute sw signs off
""",
'Telefonash': """
phone sw* talks loudly on the phone
screen sw stares at the screen
text sw types
selfie sw video-calls
peer s looks for signal
raise s holds the phone up for signal
shrug sw* says can't hear you
facepalm s battery at one percent
point sw explains to someone who cannot see
scratch sw scratches his head
yawn s yawns
show s reads something out
call sw* shouts hello hello
think s forgot who he called
hips s paces with the call
watch sw checks call length
wave sw waves absently
rub s wipes the screen
crossed s listens long
fist sw* argues with the operator
""",
'Penzioner': """
back sw* holds his back
raise sw raises his stick
fist sw* shakes his stick at cyclists
peer s watches the roadworks
point sw* points with his stick
read s reads death notices
count s counts his pension
cross s thanks God
watch sw waits for his bus
wipe sw wipes his brow
think s recalls better days
shrug sw shrugs
wave sw greets a comrade
heart s feels his pulse
call sw* calls a friend
yawn s yawns
belly s pats his belly
swing sw swipes at pigeons
crossed s lectures silently
facepalm s at the news
""",
'Kafana Chicko': """
drink sw* takes a swig from his bottle
sing sw* breaks into song
raise sw* toasts the whole street
dance sw dances a tipsy step
belly s pats his belly
call sw shouts for another round
hug s hugs his bottle
cheer sw cheers
wipe sw wipes his mouth
facepalm s has a headache
shrug sw shrugs: one more
wave sw waves at nobody
point sw* insists on a point
yawn s yawns
scratch sw scratches his head
pockets s looks for money
heart s is moved by a song
show s admires the bottle
kiss s kisses the bottle
stretch s stretches
""",
'Turist': """
peer s* gazes at the sights
selfie sw takes a holiday photo
point sw* asks what that is
screen sw checks the map
read s reads the guidebook
think s is lost
shrug sw* does not understand
wipe sw wipes off sweat
drink sw drinks water
wave sw waves at locals
thumbs sw* loves it here
call sw calls his group
look sw looks all around
heart s is charmed
clap s applauds a street player
count s converts money
facepalm s took the wrong bus
stretch s stretches sore legs
yawn s is jet-lagged
belly s wants to try burek
""",
'Gastarbajter': """
show sw* shows off his suitcases
hips s surveys his home town
watch sw* checks a Swiss watch
count sw counts euros
phone sw* calls abroad
point sw* says in Germany it is better
hair sw slicks his hair
glasses sw checks his shine
swing sw hefts a case
wipe sw wipes his brow
shrug sw shrugs at the disorder
hug s is glad to be home
heart s misses this place
wave sw waves to cousins
facepalm s at the potholes
crossed s boasts
back s aches from the drive
drink sw drinks a home rakija
call sw hails a taxi
thumbs sw approves the kebab
""",
'Majka so Kolichka': """
hug s rocks a baby in her arms
peer s checks on the baby
phone sw* whispers on the phone
yawn sw* is exhausted
screen sw reads parenting advice
wipe sw wipes her brow
call sw* calls the older child
kiss s blows the baby a kiss
wave sw waves to another mum
drink sw drinks cold coffee
watch sw minds nap time
point sw* shows the baby a bird
back s rubs her back
facepalm s forgot the dummy
shrug sw shrugs
count s counts nappies
heart s coos
clap s plays pat-a-cake
hair sw ties back her hair
stretch s stretches
""",
'Partiski Aktivist': """
raise sw* holds the party flag high
swing sw* waves the flag
cheer sw* shouts a slogan
offer s hands out a promise
point sw* canvasses a voter
clap sw applauds the leader
call sw calls people to the rally
fist sw thumps the air
heart s swears loyalty
phone sw reports to headquarters
thumbs sw promises a job
wipe sw wipes his brow
count s counts attendance
screen sw shares a post
shrug sw* blames the previous government
rub s rubs his hands
wave sw waves to voters
salute sw salutes the party
yawn s yawns at his own speech
crossed s glares at the other lot
""",
'Advokat': """
pointup sw* objects
read s reads a case file
phone sw* advises a client
watch sw bills by the minute
glasses sw adjusts his glasses
think s weighs the argument
count sw counts his fee
shrug sw* says it depends
show s presents exhibit A
swing sw swings his briefcase
crossed s awaits an answer
point sw* accuses
write s makes a note
hips s argues his case
facepalm s the client confessed
rub s smells a long trial
hair sw smooths his hair
offer s offers a card
yawn s yawns at adjournments
heart s swears innocence
""",
'Teretana Brat': """
curl s* does curls with his shaker
drink sw* downs a shake
flex s flexes
box sw shadow-boxes
show sw shows his shaker
stretch s stretches
crossed s puffs his chest
bend s warms up deadlifts
raise sw presses the shaker up
thumbs sw* says brate, strong
point sw* asks do you even lift
belly s checks his abs
clap s claps for a set
heart s thumps his chest
wipe sw wipes sweat
screen sw logs his reps
call sw calls a bro
shrug sw shrugs heavy
yawn s yawns
selfie sw mirror-less selfie
""",
'Kiosk Chika': """
count s* counts change
offer s hands over goods
call sw* calls out what she sells
shrug sw* says no change
phone sw* gossips
yawn s yawns
read s reads a tabloid
drink sw sips coffee
smoke sw smokes
fan sw fans herself
point sw* points the way
wipe sw wipes her brow
crossed s no credit
peer s watches who passes
hair sw fixes her hair
think s does the sums
facepalm s the delivery is late
wave sw greets a regular
stretch s stretches off the stool
rub s warms her hands
""",
'Ribar': """
swing s* casts his line
peer s watches the float
show sw shows his catch size
inspect s checks the hook
raise sw* holds the rod high
wipe sw wipes his brow
drink sw drinks from a thermos
eat sw eats a sandwich
yawn s yawns
point sw* points at the good spot
shrug sw* says they are not biting
scratch sw scratches his head
rub s rubs fishy hands
watch sw waits for dusk
count s counts fish
hips s stretches by the bank
think s picks a bait
wave sw waves to another angler
facepalm s the big one got away
call sw* shouts to keep quiet
""",
'Golabar': """
peer s* scans the sky for his pigeons
call sw* calls his birds
wave sw waves them home
offer s scatters grain
inspect s checks his seed bag
pointup sw* points at the champion
clap s claps to start them
count s counts the flock
heart s loves them
wipe sw wipes off a dropping
shrug sw* says they always return
think s plans breeding
kiss s coos at them
watch sw times a flight
hug s cradles his bag
yawn s up at dawn
scratch sw scratches his head
back s aches from looking up
fist sw curses a cat
cheer sw cheers a winner
""",
'Komunalec': """
sweep s* sweeps the pavement
wipe sw wipes his brow
back s holds his back
hips s leans and rests
smoke sw* has a smoke break
point sw* points at litter
shrug sw says it will be back tomorrow
drink sw drinks water
watch sw waits for end of shift
fist sw* curses litterers
call sw calls his partner
rub s rubs his gloves
yawn s yawns
scratch sw scratches his head
facepalm s who threw this
raise sw hefts his shovel
swing sw swings the tool over his shoulder
wave sw waves to shopkeepers
stretch s stretches
think s where to start
""",
'Nevesta': """
show sw* shows off her bouquet
kiss sw* blows a kiss
dance sw dances an oro step
raise sw raises the flowers
swing sw* readies to toss the bouquet
heart s is overjoyed
wave sw waves to guests
hair sw fixes her veil
fan sw fans herself
inspect s smells the flowers
selfie sw takes a wedding selfie
call sw* calls the photographer
screen sw checks the time of the hall
shrug sw shrugs
cheer sw cheers
facepalm s where is the groom
hips s poses
wipe sw dabs a tear
yawn s is tired already
bow s greets the in-laws
""",
'Jogger': """
box sw jogs on the spot, punching
stretch s* stretches
bend s touches toes
watch sw checks the pace
wipe sw wipes sweat
screen sw checks the app
drink sw drinks water
back s arches his back
curl s swings his arms
belly s holds a stitch
heart s* feels his heart rate
thumbs sw says keep going
wave sw waves to a runner
shrug sw shrugs off the smog
cheer sw* new record
yawn s early run
hips s catches breath
call sw* calls make way
fan sw cools down
flex s is pleased with his form
""",
'Paramedik': """
inspect s checks his kit
phone sw* radios the dispatcher
watch sw times a response
wipe sw wipes his brow
stretch s stretches after a shift
drink sw gulps coffee
point sw* tells people to make room
call sw* calls for a stretcher
write s fills the report
yawn s yawns
back s aches from lifting
shrug sw* says drink water
rub s disinfects his hands
crossed s waits for a call
screen sw checks the address
thumbs sw* all stable
think s recalls the protocol
eat sw eats on the run
wave sw waves to the crew
heart s shows chest compressions
""",
'Vojnik': """
salute sw* salutes
hips s stands at ease
watch sw waits for leave
wipe sw wipes under his beret
box sw drills
bend s does exercises
phone sw* calls home
call sw* barks a command
peer s on lookout
thumbs sw* all clear
yawn s after guard
belly s wants proper food
count s counts days
stretch s stretches
crossed s waits
point sw* points out the post
think s of home
heart s for the flag
rub s warms his hands
wave sw waves
""",
'Patar': """
raise sw* holds up his cone
point sw* directs the traffic
show sw shows the cone
wipe sw wipes sweat
call sw* shouts slow down
hips s supervises
smoke sw smokes
drink sw drinks water
back s holds his back
sweep s levels asphalt
hammer s pounds a marker
watch sw waits for break
shrug sw* says works end next year
fist sw curses a driver
peer s sights the line
scratch sw scratches under his helmet
yawn s yawns
swing sw swings the cone
thumbs sw signals go
count s counts cones
""",
'Obezbeduvanje': """
crossed s* folds his arms at the door
hips s stands wide
peer s scans the crowd
phone sw* speaks into his earpiece
point sw* says no entry
watch sw checks closing time
flex s flexes his neck and arms
yawn s yawns
offer s asks for an invitation
box sw warms up
glasses sw adjusts dark glasses
shrug sw* says not on the list
call sw orders you back
scratch sw scratches his head
rub s cracks his knuckles
belly s is hungry
think s checks a face
thumbs sw* lets you in
stretch s stretches
salute sw salutes the boss
""",
# --------------------------------------------------------------------------------- riders: all of these are done from the saddle
'Velosipedist': """
wave sw* waves as he passes
point sw* signals a turn
wipe sw wipes sweat
fist sw* shakes a fist at a car
drink sw drinks from a bottle
watch sw checks his time
thumbs sw thanks a driver
phone sw takes a call
screen sw checks his route
call sw* shouts to make way
look sw looks over the traffic
shrug sw shrugs
cheer sw lifts both arms
peer sw shades his eyes
salute sw salutes
hair sw adjusts his helmet strap
glasses sw adjusts his glasses
scratch sw scratches his neck
eat sw eats an energy bar
heart sw catches his breath
""",
'Dedo na Kolo': """
wave sw* waves to a neighbour
wipe sw wipes his brow
fist sw* scolds a driver
point sw shows where he is headed
call sw* calls out from the saddle
salute sw salutes
glasses sw squints
peer sw looks far ahead
look sw looks about
shrug sw* shrugs
watch sw checks the time
scratch sw scratches under his cap
heart sw catches his breath
drink sw takes a swig
eat sw chews sunflower seeds
thumbs sw thumbs up
facepalm sw forgot the bread
hair sw holds his cap
smoke sw smokes while pedalling
raise sw signals he is stopping
""",
'Moped Tomos': """
wave sw* waves
thumbs sw* praises his Tomos
fist sw* curses a truck
smoke sw smokes
call sw* shouts over the engine
wipe sw wipes dust from his face
point sw points ahead
salute sw salutes
look sw checks behind
shrug sw shrugs at the smoke it makes
phone sw takes a call
cheer sw whoops
peer sw peers into the distance
scratch sw scratches his ear
glasses sw clears his eyes
watch sw checks the time
drink sw sips
facepalm sw forgot petrol
raise sw raises a hand
heart sw pats his chest proudly
""",
'Glovo Skuter': """
screen sw* checks the order
phone sw* calls the customer
wave sw* waves through
watch sw is late
wipe sw wipes his visor
point sw asks the way
look sw looks for the number
fist sw* swears at a car
call sw shouts a name
thumbs sw* confirms
shrug sw shrugs at traffic
facepalm sw wrong address
peer sw searches the street
drink sw drinks water
scratch sw scratches
glasses sw adjusts
salute sw salutes a fellow courier
eat sw steals a fry
cheer sw last delivery
raise sw signals
""",
'Trotinet Dete': """
wave sw* waves
cheer sw* whoops
call sw* shouts to move
look sw looks back
thumbs sw shows off
point sw points
shrug sw shrugs
salute sw salutes
eat sw eats a snack
drink sw sips juice
scratch sw scratches
peer sw looks ahead
kiss sw blows a kiss
heart sw is scared and thrilled
facepalm sw nearly fell
wipe sw wipes his nose
fist sw waves a little fist
raise sw puts a hand up
show sw* shows his trick
hair sw brushes hair away
""",
'E-Trotinet Hipster': """
drink sw* sips coffee on the move
wave sw waves
screen sw checks the battery
selfie sw* films the ride
glasses sw adjusts frames
point sw signals a turn
shrug sw* shrugs about the pavement
phone sw takes a call
look sw checks behind
thumbs sw approves
call sw* says beep beep
hair sw fixes his hair
watch sw checks the time
peer sw looks for a cafe
salute sw salutes
facepalm sw battery died
kiss sw air kiss
scratch sw scratches his beard
heart sw near miss
fist sw protests at a car
""",
'Skejter': """
cheer sw* celebrates a trick
wave sw waves
show sw shows a hand sign
point sw* points at a rail
call sw* shouts watch out
thumbs sw thumbs up
drink sw drinks an energy drink
screen sw checks a clip
selfie sw films himself
shrug sw* shrugs off a fall
hair sw flicks his hair
wipe sw wipes sweat
look sw looks around
fist sw fist pump
raise sw balances with a hand up
salute sw salutes
scratch sw scratches
facepalm sw bailed again
peer sw eyes a ramp
heart sw phew
""",
'Rolerash': """
wave sw* waves gracefully
cheer sw* cheers
look sw looks back
point sw signals
drink sw drinks water
watch sw checks her time
wipe sw wipes sweat
hair sw* fixes hair on the glide
thumbs sw thumbs up
call sw* calls coming through
screen sw changes the song
phone sw answers
selfie sw films the glide
shrug sw shrugs
kiss sw blows a kiss
raise sw balances
salute sw salutes
heart sw nearly slipped
peer sw looks ahead
facepalm sw a cobbled street
""",
'Kocija': """
call sw* urges the horse on
wave sw* waves
wipe sw wipes his brow
point sw* points the way
smoke sw smokes
drink sw takes a swig
fist sw* curses a car
shrug sw shrugs
salute sw salutes
look sw looks over the load
peer sw peers ahead
scratch sw scratches under his cap
eat sw chews bread
watch sw looks at the sun
heart sw is proud of his horse
facepalm sw lost a sack
thumbs sw thumbs up
raise sw raises the whip hand
cheer sw shouts gidde-up
kiss sw clicks to the horse
""",
}


# Twenty things each hero does on the spot after a second or two of standing still (actions.CLIPS).
_F = lambda text: tuple(text.split())
FIDGETS = {
    'kumplung': _F('shift belly wipe neckroll sigh hips back scratch watch behindback rub yawn twist lookup peer pockets nod shrug dust think'),
    'maca': _F('shift hair shoulders fan heart twist glasses nod lookup swingarms dance inspect sigh hips behind yawn neckroll brush fingers sing'),
    'mile': _F('shift watch back neckroll pockets yawn crossed peer rub twist headshake sigh shoulders scratch behind lookup swingarms belly smoke fingers'),
    'stojan': _F('shift pockets scratch yawn screen sigh lookdown neckroll shoulders think rub swingarms behind nod count fingers stretch headshake dust lookup'),
    'influenser': _F('shift screen hair glasses shoulders selfie behind nod dance brush twist flex lookup inspect sigh neckroll swingarms thumbs yawn text'),
    'influenserka': _F('shift hair screen glasses inspect fan twist brush behind lookup sigh hips selfie neckroll shoulders lookdown heart nod dance fingers'),
    'tetkica': _F('shift hips crossed peer behind headshake wipe back sigh dust lookup swingarms rub shoulders nod swing neckroll think hair lookdown'),
    'baba': _F('shift back cross sigh peer headshake wipe rub nod behindback lookdown inspect belly behind fingers heart lookup hair yawn think'),
    'dedo': _F('shift back behindback scratch nod headshake lookup read peer sigh watch yawn think wipe behind rub lookdown stretch neckroll dust'),
    'pandur': _F('shift belly hips behindback watch scratch yawn peer neckroll shoulders wipe lookdown twist nod crossed stretch brush sigh behind rub'),
    'doktor': _F('shift watch glasses hair brush behindback nod think inspect sigh neckroll crossed shoulders lookup fingers screen behind rub twist headshake'),
    'mali': _F('shift swingarms twist scratch lookdown lookup behind dance shake neckroll shoulders pockets yawn box flex nod headshake behindback fingers dust'),
    'radnik': _F('shift wipe back shoulders neckroll rub belly yawn sigh scratch watch hips dust shake twist lookup behind crossed drink pockets'),
    'burek': _F('shift wipe rub belly dust shoulders back sigh yawn hips peer neckroll nod lookdown behind fan twist shake behindback lookup'),
    'boza': _F('shift rub wipe belly sigh behindback back nod peer lookup neckroll yawn dust fan shoulders inspect behind scratch think headshake'),
    'fitka': _F('shift shoulders neckroll twist shake swingarms stretch box bend watch hair wipe behind flex screen lookup nod sigh brush hips'),
    'bilder': _F('shift flex shoulders neckroll box shake crossed twist stretch swingarms behind nod curl hips bend sigh heart wipe lookdown inspect'),
    'shmizla': _F('shift hair inspect glasses fan sigh screen hips twist behind brush lookup shoulders neckroll headshake yawn lookdown nod fingers heart'),
    'palavko': _F('shift scratch swingarms pockets peer behind shake twist lookup lookdown behindback dance box yawn shoulders neckroll belly nod headshake dust'),
    'srednoskolec': _F('shift screen yawn pockets sigh neckroll shoulders lookdown behind swingarms nod scratch twist hair shake dance headshake lookup text fingers'),
    'vojnik': _F('shift behindback shoulders neckroll lookup wipe watch stretch shake twist nod box bend brush behind sigh yawn belly salute dust'),
    'navivac': _F('shift box shoulders neckroll crossed twist headshake scratch swingarms shake behind screen yawn sigh lookup nod pockets hips clap dust'),
    'administratorka': _F('shift glasses hair watch sigh yawn inspect fan screen neckroll shoulders headshake brush behind fingers crossed lookup lookdown nod stretch'),
    'nastavnica': _F('shift glasses crossed hair watch headshake nod sigh behindback read brush back neckroll lookdown behind shoulders hips think fingers lookup'),
}


from street_cast import ROLES

# Role-specific gestures in addition to the animated personal errand.
_ROUTINES = {
    "Influenserka": "selfie hair kiss heart",
    "Studentka": "read write text stretch",
    "Lekarka": "write read crossed sigh",
    "Pekarka": "wipe bend offer stretch",
    "Planinarka": "stretch peer wipe lookup",
    "Bibliotekarka": "read write glasses behindback",
    "Mehanicharka": "hammer bend wipe flex",
    "Cvekarka": "offer bow count fan",
    "Fotografka": "peer bend lookup selfie",
    "Volonterka": "wave bigwave offer thumbs",
    "Trenerka": "clap flex stretch count",
    "Novinarka": "write call text peer",
    "Arhitektka": "write lookup pointup read",
    "Muzicharka": "sing dance bow clap",
    "Penzionerka": "back lookdown fan count",
    "Programerka": "text glasses neckroll fingers",
    "Krojacka": "fingers bend offer brush",
    "Vodichka": "bigwave pointup call count",
    "Maratonka": "stretch twist swingarms wipe",
    "KafeGazdarica": "wipe offer count call",
    "Ogovaracka": "call wave peer headshake",
    "Redarka": "count crossed headshake sigh",
    "Shminkerka": "hair selfie kiss brush",
    "Preprodavachka": "count shrug show pockets",
    "Direktorka": "crossed write sigh headshake",
    "Sosedka": "call read fist headshake",
    "Kockarka": "count facepalm pockets sigh",
    "Navivachka": "cheer clap fist sing",
    "Blogerka": "eat drink selfie write",
    "Agentka": "show pointup text offer",
    "TetkaVrski": "wave kiss call shrug",
    "Trendseterka": "twirl hair selfie show",
    "Organizatorka": "count write call facepalm",
}
for key, role in ROLES.items():
    SETS[key] = f"""{role.gesture} s* {role.gesture}
phone sw* discuss the problem
watch sw* check the next errand
point sw* explain the plan
screen sw check messages
nod sw agree
look sw check surroundings
think s consider options
shift s change footing
scratch sw scratch head
yawn s yawn
behind sw look back
inspect s check hands
hips s wait
dust s dust off clothes
shoulders s loosen shoulders
""" + "\n".join(f"{clip} s {clip}" for clip in _ROUTINES[key].split())
    FIDGETS[key] = tuple(row[0] for row in actions_of(key))
