"""Street NPC roles for the skinned character body (characterart): colours, outfits and props, taken from the old
box-built roles in gl3d._ped_special, including riders on bikes, scooters, skates and the cart.

Each spec: build (scale, shoulder, waist, hips, gait), palette 'top trim legs shoes hair skin', hair style, outfit, props,
hat (kind, colour), boxes (static props on the torso: x forward, y base height, z side, sx, sy, sz in metres, colour),
held / held_l (props in the right / left hand: sx, sy, sz, colour)."""

SKIN = 'dba07c'
_B = (1.0, .21, .17, .185, .9)


def _p(top, trim, legs, shoes='1e1c1c', hair='3a2b27', skin=SKIN):
    return ' '.join((top, trim, legs, shoes, hair, skin))


SPECS = {
    'Chichko': dict(build=_B, palette=_p('c83c3c', 'e0e0e0', '344268'), hair='short', outfit='jacket'),
    'Student': dict(build=(.97, .2, .16, .175, .95), palette=_p('505a78', '3c4860', '3c4664'), hair='messy', outfit='jacket', props='backpack'),
    'Dete': dict(build=(.68, .19, .165, .166, 1.1), palette=_p('f0c828', '3ca0dc', '3c4a70', hair='5a3a22'), hair='messy', outfit='tee'),
    'Rabotnik': dict(build=_B, palette=_p('f07814', 'f0b040', '464854'), hair='short', outfit='jacket', hat=('helmet', 'f2c22a')),
    'Devojka': dict(build=(.96, .18, .14, .21, .92), palette=_p('dc5a8c', 'f0a0c0', 'dba07c', 'c05878', '4a3020'), hair='long', outfit='skirt'),
    'Ti': dict(build=_B, palette=_p('3c823c', '2f5f2f', '2e344e'), hair='short', outfit='tee', hat=('cap', '2e6a2e')),
    'Pandur': dict(build=(1.04, .27, .22, .21, .85), palette=_p('344f73', '536b88', '26364f', '141a22'), hair='police', outfit='uniform',
                   held=((.08, .24, .055, '20252b'),)),
    'Parkingar': dict(build=_B, palette=_p('ff9600', 'f0f070', '3c3c48'), hair='short', outfit='vest', hat=('cap', 'fadc28'),
                      held=((.2, .03, .15, 'f0f0f0'),)),
    'Pop': dict(build=(1.0, .21, .19, .2, .6), palette=_p('16161a', '16161a', '16161a', hair='3a3a3a'), hair='short', outfit='coat_skirt', hat=('tall', '16161a'),
                boxes=((.14, 1.28, 0, .1, .22, .16, 'c8c8c4'), (.1, .9, 0, .04, .35, .05, 'd2aa28')), held=((.05, .22, .12, 'd6b032'),)),
    'Hipster': dict(build=(1.0, .2, .16, .17, .95), palette=_p('c8643c', '703c28', '1e1e22'), hair='messy', outfit='jacket', hat=('beanie', '404042'),
                    props='backpack stubble'),
    'Influenser': dict(build=(1.0, .19, .15, .17, 1.0), palette=_p('e878ac', 'f0f0f0', 'f0f0f0', 'f0f0f0'), hair='quiff', outfit='jacket', props='shades backpack selfie'),
    'Telefonash': dict(build=_B, palette=_p('6e6e7c', '50505e', '303e64'), hair='hood', outfit='jacket', props='phone'),
    'Penzioner': dict(build=(.93, .19, .19, .19, .6), palette=_p('826446', '5a4630', '3c3c48', hair='9a9a9a'), hair='flatcap', outfit='jacket', props='cane'),
    'Kafana Chicko': dict(build=(1.0, .23, .25, .22, .75), palette=_p('ecece2', '282832', '282834', hair='2a2a2a'), hair='short', outfit='vest', props='moustache',
                          held=((.05, .1, .05, 'c88228'),)),
    'Turist': dict(build=_B, palette=_p('e65a5a', 'f0f0e0', 'd2be8c', 'c8b898', '5a4a30'), hair='short', outfit='tee', hat=('brim', 'f0e8be'), props='shades',
                   boxes=((.19, 1.05, 0, .12, .1, .2, '18181c'),)),
    'Gastarbajter': dict(build=(1.02, .22, .19, .2, .8), palette=_p('28282c', 'e6be28', '1e1e28', '121212', '1e1810'), hair='short', outfit='jacket',
                         held=((.22, .62, .42, '82462a'),), held_l=((.22, .62, .42, 'aa2828'),)),
    'Majka so Kolichka': dict(build=(.96, .19, .15, .21, .85), palette=_p('c87ba0', 'e8a8c4', '303e64', hair='4a2c1c'), hair='long', outfit='jacket',
                              boxes=((.62, .30, 0, .6, .3, .5, 'e68cb4'), (.35, .86, 0, .04, .04, .56, '404048'), (.62, .0, .24, .26, .26, .04, '202022'), (.62, .0, -.24, .26, .26, .04, '202022'), (.36, .0, .24, .26, .26, .04, '202022'), (.36, .0, -.24, .26, .26, .04, '202022'))),
    'Partiski Aktivist': dict(build=_B, palette=_p('325ac8', 'd21e28', '24283c'), hair='short', outfit='jacket',
                              held=((.03, 1.5, .03, 'aa9678'),), boxes=((.02, 1.55, .2, .02, .3, .45, 'd21e28'),)),
    'Advokat': dict(build=(1.02, .21, .16, .17, .95), palette=_p('1e2028', 'ececec', '1e2028', '101010', '262626'), hair='short', outfit='jacket', props='tie',
                    held=((.1, .28, .42, 'bec0c6'),)),
    'Teretana Brat': dict(build=(1.04, .28, .22, .2, .8), palette=_p('e8e8ec', 'b8b8c0', '1e1e24', 'e0e0e0', '221a14'), hair='short', outfit='shorts', props='stubble',
                          held=((.1, .26, .1, '325ac8'),)),
    'Kiosk Chika': dict(build=(.96, .19, .15, .22, .8), palette=_p('b43c64', 'ffd0d8', '3c3c46', hair='3a2418'), hair='short', outfit='jacket', props='stubble',
                        boxes=((.34, .92, 0, .5, .05, .56, 'f0f0f0'), (.4, .97, .15, .2, .06, .2, 'd22828'))),
    'Ribar': dict(build=_B, palette=_p('6e825a', '8c8c5a', '6e6446', '3a3226', '8a8a8a'), hair='short', outfit='vest', hat=('brim', '968c5a'),
                  held_l=((.25, .3, .25, '325aa0'),)),
    'Golabar': dict(build=(.95, .2, .18, .19, .8), palette=_p('786e64', '4c463c', '46423c', hair='6a6a6a'), hair='flatcap', outfit='coat',
                    boxes=((.12, .7, .4, .2, .22, .14, 'e6dcbe'),)),
    'Komunalec': dict(build=_B, palette=_p('96b4dc', '2c3a60', '282c3a'), hair='short', outfit='jacket', hat=('flat', '1e2c50'),
                      held=((.2, .03, .26, 'c82828'),)),
    'Nevesta': dict(build=(.96, .18, .14, .22, .8), palette=_p('f8f8fa', 'ffffff', 'f8f8fa', 'e8e8e8', '3a2418'), hair='long', outfit='skirt',
                    held=((.12, .12, .12, 'f078a0'),)),
    'Jogger': dict(build=(1.0, .2, .15, .17, 1.3), palette=_p('3cdc78', '1c8c4c', '1e1e24', 'f0f0f0'), hair='short', outfit='tee', hat=('band', 'f0f0f0')),
    'Paramedik': dict(build=_B, palette=_p('c8202c', 'f0f0ec', '8c1822', '1a1a1c'), hair='short', outfit='jacket',
                      held=((.14, .22, .3, 'd8dad6'),)),                       # the defibrillator case
    'Vojnik': dict(build=(1.02, .24, .2, .2, .9), palette=_p('546038', '3a4228', '4c5636', '161616'), hair='short', outfit='uniform', hat=('helmet', '3e482c')),
    'Patar': dict(build=_B, palette=_p('c4e824', 'e8e8e4', 'e87018', '221e1a'), hair='short', outfit='vest', hat=('helmet', 'f0f0ec'),
                  held=((.1, .12, .1, 'f06e1e'),)),
    'Obezbeduvanje': dict(build=(1.05, .28, .22, .21, .85), palette=_p('181a20', '282c36', '14161a', '101012', '1e1814'),
                          hair='short', outfit='jacket', props='stubble'),
}

# Riders share the same skinned bodies as people on foot.
SPECS.update({
    'Velosipedist': dict(build=(1., .20, .16, .17, 1.), palette=_p('f0e628', 'ddd030', '1e1e24'), hair='short', outfit='shorts', hat=('helmet', '1e1e22')),
    'Dedo na Kolo': dict(build=(.95, .19, .19, .19, .65), palette=_p('786446', '604a30', '464038', hair='999999'), hair='short', outfit='jacket', hat=('flat', '6e665c')),
    'Moped Tomos': dict(build=_B, palette=_p('5a3c28', '604830', '283250'), hair='short', outfit='jacket'),
    'Glovo Skuter': dict(build=_B, palette=_p('ffd000', 'f0c000', '242832'), hair='short', outfit='jacket', hat=('helmet', 'f0f0f0')),
    'Trotinet Dete': dict(build=(.64, .19, .16, .16, 1.1), palette=_p('f05050', 'f0d050', '344268'), hair='short', outfit='tee', hat=('helmet', 'f07828')),
    'E-Trotinet Hipster': dict(build=_B, palette=_p('466e5a', '30483c', '1e1e22'), hair='short', outfit='jacket', hat=('beanie', '404042')),
    'Skejter': dict(build=_B, palette=_p('e6e628', 'd05050', '505a6e'), hair='short', outfit='tee', hat=('cap', '1e1e22')),
    'Rolerash': dict(build=_B, palette=_p('f07828', 'f0a040', '1e1e24'), hair='short', outfit='tee', hat=('helmet', '3c78dc')),
    'Kocija': dict(build=(.95, .20, .19, .19, .7), palette=_p('826446', '604830', '3c3832'), hair='short', outfit='jacket', hat=('brim', '968250')),
})

from street_cast import ROLES, SCALES
for key, role in ROLES.items():
    SPECS[key] = dict(build=(SCALES[key], .19, .16, .21, .68 + .23 * role.speed),
                      palette=_p(role.top, 'e4d59e', '30344a'), hair=role.hair,
                      outfit={'dress': 'skirt', 'sport': 'tee', 'coat': 'coat'}.get(role.outfit, 'jacket'),
                      props='backpack' if role.outfit == 'pack' else '')
