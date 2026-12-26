"""Two-handed follow-up gestures and personal action repertoires.

The first arm leads with the object. The second hand supports or points.
Each row also lists the incidental actions picked for that role.
"""
from typing import NamedTuple


class Motion(NamedTuple):
    name: str
    start: tuple
    end: tuple
    support: tuple
    release: tuple
    moves: str


MOTIONS = {
    "Influenserka": Motion("panRing", (.17,.14,-.07),(-.19,.15,.02),(.12,.07,-.12),(.18,.22,-.13),"selfie wave kiss heart hair dance twirl thumbs text look cheer nod behind shrug glasses"),
    "Studentka": Motion("underline", (-.06,-.14,-.13),(-.02,-.10,-.12),(-.21,-.06,-.12),(-.09,-.08,-.13),"read write text stretch yawn think scratch inspect fingers sigh nod shrug look screen pockets"),
    "Lekarka": Motion("listenChest", (.03,-.05,.03),(-.12,-.14,.02),(-.08,.14,-.24),(-.06,.12,-.23),"write read crossed sigh inspect nod call lookdown wave think offer headshake shift count behind"),
    "Pekarka": Motion("rollDough", (-.02,-.26,-.21),(-.01,-.23,.04),(-.13,-.25,-.22),(-.12,-.23,.03),"wipe bend offer stretch dust brush count eat drink fan rub wave nod belly back"),
    "Planinarka": Motion("plantPole", (.17,-.16,-.16),(.12,-.32,-.02),(.04,.18,-.21),(.13,.21,-.16),"stretch peer wipe lookup wave look behind twist shoulders drink salute swingarms pointup nod back"),
    "Bibliotekarka": Motion("stampReturn", (-.02,-.12,-.19),(-.03,-.15,-.2),(-.19,.04,-.16),(-.18,-.12,-.17),"read write glasses behindback headshake think nod inspect fingers crossed offer lookdown sigh brush bow"),
    "Mehanicharka": Motion("seatWrench", (.14,-.18,.01),(.12,-.04,.02),(-.03,-.21,.01),(-.17,-.13,.01),"hammer bend wipe flex dust inspect shrug scratch swing shoulders thumbs lookdown nod call pockets"),
    "Cvekarka": Motion("presentRoses", (-.06,-.14,-.23),(-.08,-.03,.04),(-.13,-.17,-.22),(-.11,-.06,.03),"offer bow count fan heart kiss wave brush inspect lookdown nod think call hair twirl"),
    "Fotografka": Motion("portraitTilt", (-.07,.08,-.18),(-.11,.16,-.22),(-.10,.10,-.19),(-.18,.04,-.21),"peer bend lookup selfie glasses screen inspect behind nod shrug show wave look think shift"),
    "Volonterka": Motion("liftSupplies", (.04,-.28,-.12),(-.06,-.03,-.05),(.02,-.31,-.13),(-.12,-.04,-.04),"wave bigwave offer thumbs bend call cheer count rub shrug behind salute nod show dust"),
    "Trenerka": Motion("startClock", (-.02,-.12,-.10),(.09,.08,-.06),(.17,.28,-.02),(.28,-.18,.02),"clap flex stretch count salute pointup twist fist box shoulders swingarms nod call cheer neckroll"),
    "Novinarka": Motion("liveCue", (-.13,.04,-.24),(-.09,.09,-.22),(.16,.19,-.12),(.04,-.18,-.02),"write call text peer nod think screen shrug look behind glasses read inspect wave pointup"),
    "Arhitektka": Motion("unrollPlan", (-.14,-.14,-.11),(.14,-.13,-.09),(-.14,-.14,-.11),(.14,-.13,-.09),"write lookup pointup read peer show think glasses inspect behindback sigh fingers nod screen crossed"),
    "Muzicharka": Motion("tuneString", (-.08,-.08,-.19),(-.07,-.04,-.17),(-.04,-.12,-.06),(.02,-.16,-.07),"sing dance bow clap cheer wave twist swing nod lookdown fingers kiss shake heart shift"),
    "Penzionerka": Motion("weighBag", (.14,-.33,-.17),(.11,-.16,-.12),(-.14,-.32,-.16),(-.18,-.18,-.1),"back lookdown fan count scratch call behindback yawn inspect glasses wave headshake sigh shrug offer"),
    "Programerka": Motion("unzipCase", (.03,-.24,-.08),(.01,-.22,-.11),(-.23,-.23,-.10),(.07,-.22,-.10),"text glasses neckroll fingers screen think sigh yawn drink shrug inspect headshake facepalm read pockets"),
    "Krojacka": Motion("threadNeedle", (-.10,-.01,-.13),(-.17,.03,-.14),(-.10,.01,-.13),(-.13,.03,-.15),"fingers bend offer brush inspect glasses think nod lookdown dust call crossed shift rub wave"),
    "Vodichka": Motion("rallyFlag", (.22,.12,-.06),(-.04,.22,-.02),(.15,.06,.02),(.32,.08,-.08),"bigwave pointup call count behind wave peer nod look lookup salute thumbs offer shrug show"),
    "Maratonka": Motion("openBottle", (-.10,-.15,-.19),(-.04,-.11,-.16),(-.19,-.04,-.18),(-.08,.06,-.12),"stretch twist swingarms wipe drink neckroll flex shoulders shake nod thumbs behind cheer lookup salute"),
    "KafeGazdarica": Motion("serveTray", (-.01,-.14,-.15),(.20,-.08,.02),(-.24,-.1,-.13),(-.16,-.08,.03),"wipe offer count call fan look behind sigh wave shrug crossed headshake nod bow drink"),
    "Ogovaracka": Motion("hideScreen", (-.09,.01,-.14),(.11,-.13,-.32),(-.07,.10,-.18),(-.19,.06,-.27),"call wave peer headshake text screen fan behind look shrug facepalm hair sigh pointup crossed"),
    "Redarka": Motion("checkNumbers", (-.03,-.13,-.15),(-.03,-.11,-.14),(-.13,-.07,-.14),(.27,.08,.04),"count crossed headshake sigh call write look behind read pointup fist show shift glasses nod"),
    "Shminkerka": Motion("blendPowder", (-.08,-.13,-.14),(-.14,-.09,-.19),(-.13,-.17,-.15),(-.13,-.17,-.15),"hair selfie kiss brush inspect thumbs glasses screen think offer twirl nod show lookdown fan"),
    "Preprodavachka": Motion("fanTickets", (.07,.01,-.1),(.24,.09,-.12),(-.05,-.12,-.15),(-.17,-.01,-.09),"count shrug show pockets offer look behind call peer salute fingers headshake nod wave rub"),
    "Direktorka": Motion("swipeAgenda", (-.04,-.11,-.17),(-.06,-.09,-.13),(-.23,-.04,-.12),(.02,-.04,-.12),"crossed write sigh headshake screen text read glasses pointup call look hair nod behindback shrug"),
    "Sosedka": Motion("postNotice", (-.06,-.14,-.16),(-.02,.16,.03),(-.04,-.12,-.16),(-.02,.16,.03),"call read fist headshake count wave behind peer sigh crossed write glasses pointup show think"),
    "Kockarka": Motion("cupDice", (-.08,-.09,-.21),(-.13,.02,-.18),(-.12,-.07,-.20),(-.10,.04,-.18),"count facepalm pockets sigh rub fingers shrug headshake lookdown behind shake cheer cross scratch think"),
    "Navivachka": Motion("raiseScarf", (-.03,.03,-.06),(.26,.29,-.13),(-.06,.03,-.08),(.26,.29,-.13),"cheer clap fist sing bigwave dance flex box shake wave pointup salute call twist swingarms"),
    "Blogerka": Motion("showCrust", (-.09,.02,-.19),(.03,.07,-.03),(-.08,.02,-.18),(-.17,.06,-.02),"eat drink selfie write belly fan shrug glasses think nod inspect headshake show screen fingers"),
    "Agentka": Motion("turnKey", (.03,-.17,-.04),(.08,-.08,.04),(.09,.08,.01),(.27,.13,.01),"show pointup text offer wave peer lookup nod call shrug think behind read thumbs inspect"),
    "TetkaVrski": Motion("slideFolder", (.07,-.17,-.17),(-.05,-.21,.08),(-.11,.04,-.29),(-.03,.03,-.26),"wave kiss call shrug behind peer count fingers sigh cross nod show bigwave text glasses"),
    "Trendseterka": Motion("swingBag", (.24,-.23,-.15),(-.02,-.18,.01),(.08,.13,-.20),(.15,.14,-.23),"twirl hair selfie show glasses dance wave lookdown text fan thumbs kiss brush behind nod"),
    "Organizatorka": Motion("checkSeating", (-.03,-.09,-.18),(-.1,-.12,-.2),(-.16,-.06,-.18),(.27,-.11,.05),"count write call facepalm read nod wave pointup behind sigh show text think clap bigwave"),
}
