"""Who the people are: heroes after their avatar pictures (assets/likovi), street roles after src/npcart.py.
Numbers are explained in people.py; anything left out keeps its default."""
GREEN, BLUE, BROWN, HAZEL = '5a7a4a', '4a7a9c', '4a3424', '7a5a34'
CAST = {}

def person(key, hs, head, mats, scale=1., **k):
    CAST[key] = dict(head=dict(hs=hs, **head), mats=mats, scale=scale, **k)

FEM = dict(lash=1, brow=(-.05, .026, .46), chin=.20, jaw=.50, cheek=.21, ear=.28, nose=(.13, .12, .13), nosey=-.04, lid=(22, 32), eye=(.265, .24, .165))
def fem(**k): return {**FEM, **k}
WOMAN = dict(sh=.082, wa=.070, hi=.100, be=.058, ch=.060, back=.056, hipz=.066, bust=.026, butt=.012, ar=.028, th=.055, nk=.032, leg=.420, neck=.720, hand=.090, foot=.86, stance=.056)
def woman(**k): return {**WOMAN, **k}
KID = dict(leg=.300, neck=.640, sh=.100, wa=.092, hi=.094, be=.078, ch=.072, back=.072, ar=.040, th=.054, nk=.042, hand=.098, foot=1.08, stance=.068)
def kid(**k): return {**KID, **k}

# ------------------------------------------------------------------------------------------------------------ heroes
person('kumplung', .166, dict(w=.60, jaw=.64, double=1.05, nose=(.27, .24, .30), nosey=-.02, lips=(.30, -.46, -.02, .045), brow=(.7, .055, .40), lid=(26, 28), tilt=8, hair='bald', beard=('big',), ear=.44, iris='5a4a30'),
       dict(Skin='d99065', Hair='33251d', Top='6a5232', Legs='333847', Shoe='392b28', Trim='7c6240'), 1.01, sh=.135, wa=.142, hi=.128, be=.140, ch=.108, back=.092, ar=.056, th=.068, nk=.062, leg=.305, neck=.660, gloves=1, legs='trousers', belt='Top', wear=('hem', ('stand', 'Trim', .030)),
       rosy=.35, pose=dict(torso=(-2, 0, 0), head=(-6, 14, 0)))
person('mile', .160, dict(w=.60, jaw=.58, jawy=-.28, chin=.30, chiny=-.80, nose=(.24, .23, .42), nosey=-.06, lips=(.36, -.48, .12, .036), brow=(-.1, .052, .42), lid=(22, 26), tilt=-4, hair='short', beard=('stubble', 'stache'), iris='6a5030'),
       dict(Skin='db946b', Hair='322823', Top='292529', Under='292529', Legs='42434a', Shoe='352925', Beard='463830'), 1.0, sh=.122, wa=.116, hi=.110, be=.108, ch=.092, ar=.050, leg=.330, neck=.695, top='tee', wear=('hem', ('collar', 'Top', 34), ('chain', .30, .0075), ('watch', 1), ('bodypanel', 'Skin', .022, .80, .96)),
       pose=dict(head=(-4, 18, 6)), rosy=.35)
person('influenser', .150, dict(w=.60, jaw=.52, chin=.24, chiny=-.80, nose=(.17, .17, .24), lips=(.32, -.46, .14, .036), hair='quiff', face=(('shades',),), brow=(-.2, .044, .56), iris=BROWN),
       dict(Skin='e4a172', Hair='874823', Top='a8a29a', Under='c9b48c', Legs='484244', Shoe='d3d7db', ShoeTrim='2f5a86', Pack='26262c', Trim='98928a', Frame='18181c', Phone='22242a'), 1.02, sh=.108, wa=.092, hi=.096, be=.074, ch=.074, leg=.375, neck=.725, legs='loose', shoes='sneaker', belt='Top',
       wear=('hem', ('hoodback',), 'backpack', ('zip', 'Gold')), hold=dict(L=((.205, .640, .150), 'up', 'selfie')), pose=dict(head=(-6, 20, 4)))
person('influenserka', .152, fem(lips=(.25, -.43, .02, .098), hair='long', hl=1.7, face=(('shades', 'Frame', .25), 'hoops', 'ringlight'), w=.60, chin=.18),
       dict(Skin='dd9266', Hair='a8682f', Top='9ea697', Legs='353039', Shoe='dcc3b0', Lips=('d0606a', .3), Frame='141418', Phone='d9a9b4', Nails='c03040'), .98, **woman(bust=.046, butt=.030, hi=.120, wa=.058, th=.062), top='crop', legs='slim', shoes='sneaker', belt='Legs',
       wear=('tankstraps', ('chain', .22, .003), ('bangles', 1), ('bangles', -1)), hold=dict(L=((.150, .650, .150), 'up', 'phone'), R=((.120, .560, .130), 'fwd', 'cup')), pose=dict(pelvis=(0, 0, 5), torso=(2, 0, -8), head=(-6, 14, 4), thigh1=(-8, 0, 7), calf1=(14, 0, -5)))
person('tetkica', .160, dict(w=.60, jaw=.62, double=.95, chin=.22, cheek=.27, nose=(.18, .17, .20), lips=(.21, -.46, -.05, .046), brow=(-.9, .040, .46), lid=(38, 30), hair='scarf', iris='6a5a48', ear=.30),
       dict(Skin='dd9a68', Hair='573529', Kerchief='48506c', Flower='d8785c', Top='7f8ca6', Vest='64527a', Skirt='5a4468', Shoe='3e2e30', Wood='b9803c', Tights='7a5a48'), .91, sh=.122, wa=.128, hi=.142, be=.120, ch=.104, bust=.034, ar=.050, th=.064, nk=.052, leg=.340, neck=.680, legs='tights', shoes='slipper', sleeve='rolled',
       wear=(('open', 'Vest', .040, .010), ('skirt', .62, 1.18), ('cross', .26)), hold=dict(R=((.085, .455, .185), 'fwd', 'pin')), pose=dict(head=(-10, 16, 5)), rosy=.35)
person('baba', .158, dict(w=.56, jaw=.50, chin=.24, chiny=-.80, chinz=.44, cheek=.18, nose=(.17, .22, .30), nosey=-.14, lips=(.24, -.50, -.09, .028), brow=(.8, .042, .42), lid=(20, 28), tilt=6, hair='scarf', face=(('glasses', 'Frame', .22),), ear=.3, iris='54483a'),
       dict(Skin='c28865', Hair='b9b4a6', Kerchief='8a785f', Flower='5a7898', Top='494042', Trim='5a5052', Skirt='6a5238', Shoe='332c29', Frame='6a2c20', Wood='96673d', Bag='e4e2dc', Cross='2f9a5a', Tights='4a3c34', Glove='a98c3c'), .83, sh=.108, wa=.118, hi=.122, be=.104, ch=.088, back=.098, ar=.046, leg=.330, neck=.660, hunch=.050, legs='tights', shoes='slipper',
       wear=(('coat', .52), ('skirt', .74, 1.12), 'buttons', ('pockets', 'Trim', .16, .062, .022)), hold=dict(R=((.160, .400, .165), 'fwd', 'cane', .345), L=((.175, .330, .060), 'hang', 'bag', 'Bag', 'Cross')), pose=dict(torso=(16, 0, 0), head=(-16, 12, 0)))
person('dedo', .158, dict(w=.56, jaw=.50, jawy=-.28, chin=.24, chiny=-.86, chinz=.40, cheek=.16, nose=(.21, .24, .36), nosey=-.10, lips=(.25, -.54, -.05, .030), brow=(.9, .056, .42), lid=(28, 28), hair='flat', ear=.48, iris='8a7a3a'),
       dict(Skin='d09369', Hair='a8a294', Hat='6a5c4a', Brim='594c3c', Top='785339', Under='463c38', Legs='4e494a', Shoe='372c27', Trim='6a4830', White='d9d2c0'), .92, sh=.112, wa=.100, hi=.100, be=.084, ch=.078, back=.086, ar=.044, leg=.360, neck=.705, hunch=.026, wear=(('coat', .16, 'Top', 26), ('open', 'Top', .044, .016, 'Trim'), ('collar', 'White', 24)),
       hold=dict(R=((.140, .440, .110), 'tip', 'paper')), pose=dict(torso=(8, 0, 0), head=(-8, -14, 0)), rosy=.4)
person('pandur', .150, dict(w=.62, jaw=.66, double=1.0, chin=.34, cheek=.24, nose=(.21, .19, .24), lips=(.24, -.46, .02, .034), brow=(1., .056, .40), lid=(20, 26), hair='police', beard=('stubble',), face=('headphones',), iris='4a3424'),
       dict(Skin='d58b5c', Hair='342923', Hat='25446c', Top='25446c', Legs='22385a', Shoe='28272b', Trim='1c3252', Belt='1c1a1a', Book='7a2c2c', Black='222226'), 1.04, sh=.150, wa=.146, hi=.130, be=.130, ch=.112, back=.096, ar=.062, th=.070, nk=.066, leg=.320, neck=.680, sleeve='rolled', shoes='boot',
       wear=(('hem', .0), ('belt', 'Belt', 'Gold', 2), ('collar', 'Trim', 24), 'epaulettes', ('pockets', 'Trim'), ('badge',), ('buttons', 5, 'Gold')), hold=dict(L=((.110, .500, .195), 'fwd', 'book')), pose=dict(head=(0, 14, 0)))
person('doktor', .148, dict(w=.58, jaw=.50, jawy=-.28, chin=.30, chiny=-.86, chinz=.44, nose=(.15, .15, .24), lips=(.30, -.48, .09, .032), brow=(-.1, .048, .54), hair='quiff', face=(('shades', 'Frame', .22),), iris=BROWN),
       dict(Skin='e1a074', Hair='302723', HairSides='3e322c', Top='e6e3e8', Under='6a9a82', Tie='33302f', Legs='4b4442', Shoe='312c2c', Trim='d2ced6', Frame=('b9862f', .3), Black='303036'), 1.02, sh=.112, wa=.092, hi=.096, be=.076, ch=.076, leg=.375, neck=.725, wear=(('coat', .52), ('open', 'Top', .036, .014, 'Trim'), ('collar', 'Under', 20), 'tie', 'stethoscope', ('watch', 1)),
       hold=dict(R=((.120, .590, .150), 'fwd', 'keys')), pose=dict(head=(-10, 14, 3)))
person('mali', .182, dict(w=.60, top=.60, jaw=.56, chin=.20, chiny=-.66, cheek=.27, nose=(.12, .10, .13), lips=(.28, -.42, .09, .026), brow=(-.3, .036, .48), lid=(26, 32), eye=(.27, .16, .150), hair='fringe', ear=.40, iris=BLUE),
       dict(Skin='e7a67a', Hair='74452a', HairSides='a06a44', Top='306869', Under='526896', Legs='4a4234', Shoe='3a3a3e', ShoeTrim='e8e6e0', Trim='28585a'), .68, **kid(sh=.112, wa=.110, be=.092), legs='loose', shoes='sneaker', belt='Top',
       wear=(('hem', .03, 'Top', .016), ('open', 'Top', .024, .012), 'puffer', ('hoodback', 'Under')), rosy=.3, pose=dict(head=(-4, 14, 4)))
person('radnik', .150, dict(w=.60, jaw=.60, double=.8, jawy=-.28, chin=.30, chiny=-.80, nose=(.21, .24, .28), nosey=-.08, lips=(.25, -.52, -.11, .036), brow=(-.9, .054, .42), lid=(12, 30), tilt=-10, hair='helmet', beard=('stubble',), ear=.40, iris='5a4a38'),
       dict(Skin='cb8764', Hair='4a382c', Hat=('d9a231', .35), Brim=('e8b43a', .35), Top='8a7452', Legs='365572', Shoe='42322a', Belt='365572', Bottle=('1f6a34', .15)), 1.04, sh=.134, wa=.138, hi=.128, be=.134, ch=.104, back=.092, ar=.054, th=.070, nk=.058, leg=.320, neck=.685, legs='loose', shoes='boot', sleeve='rolled',
       wear=('overalls', ('collar', 'Top', 30)), hold=dict(L=((.180, .370, .100), 'low', 'bottle')), pose=dict(torso=(5, 0, 0), head=(2, -12, -4)), rosy=.4)
person('boza', .152, dict(w=.58, jaw=.60, jawy=-.28, chin=.28, chiny=-.82, nose=(.23, .22, .30), lips=(.28, -.48, .06, .038), brow=(-.4, .052, .42), lid=(16, 28), hair='baker', beard=('big',), ear=.44, iris='5a4634'),
       dict(Skin='d39163', Hair='4a3a30', Hat='ddd2c0', Top='c9bda4', Vest='332a28', Apron='e0d4bc', Legs='46403c', Shoe='4a3426', Copper=('a65a34', .3, .8), Drink=('f0e4bc', .2)), .96, sh=.124, wa=.126, hi=.118, be=.116, ch=.096, ar=.050, th=.064, leg=.325, neck=.690, sleeve='rolled', shoes='boot',
       wear=(('open', 'Vest', .052, .008), ('apron', 'Apron', .66), ('collar', 'Top', 30)), hold=dict(R=((.180, .650, .150), 'up', 'glass'), L=((.200, .430, .120), 'fwd', 'jug')), pose=dict(torso=(-4, 0, 0), head=(-10, -10, 0)), rosy=.4)
person('fitka', .150, fem(lips=(.24, -.43, .02, .094), hair='pony', face=(('hoops', .10),), w=.60, chin=.18, iris='3a7a8a', lash=2, lid=(16, 30)),
       dict(Skin='d8926b', Hair='3a2620', HairBand='22242c', Top='d94a82', Legs='383245', Shoe='e8d9d7', ShoeTrim='d94a82', Lips=('d05a6a', .3), Phone='2a2a30', Shaker='33323a', Pack='22222a'), .99, **woman(bust=.044, butt=.034, hi=.124, wa=.060, th=.070, ar=.031), top='crop', legs='slim', shoes='sneaker', belt='Legs', muscle=1.1,
       wear=('tankstraps', ('sidebag', 'Pack', 1, -.02, .062, .042), ('chain', .18, .0025), ('watch', 1, 'Black')), hold=dict(L=((.150, .640, .155), 'up', 'phone'), R=((.150, .480, .130), 'fwd', 'shaker')), pose=dict(pelvis=(0, 0, 4), torso=(2, 0, -5), head=(-6, 16, 0)))
person('shmizla', .152, fem(lips=(.24, -.43, .02, .090), hair='bunlong', face=('topshades', ('hoops', .16)), w=.60, chin=.18, iris=BLUE, lash=2.4, lid=(18, 30)),
       dict(Skin='e9a379', Hair='e4bd76', Top='d65b84', Legs='476e8d', Shoe='c07461', Belt='c04468', Lips=('de6a80', .3), Bag='806046', Frame='d87aa0', Lens='5a3a4c'), .98, **woman(bust=.040, butt=.020, hi=.106, wa=.056, ar=.025), top='crop', legs='flare', shoes='heel',
       wear=('tankstraps', ('chain', .22, .003), ('bangles', -1), ('bangles', 1)), hold=dict(R=((.150, .540, .100), 'low', 'handbag')), pose=dict(pelvis=(0, 0, -5), torso=(0, 0, 8), head=(-4, 14, -4), thigh1=(-6, 0, 8), arm1=(18, 0, 34), fore1=(-10, 0, -78)))
person('palavko', .180, dict(w=.60, top=.60, jaw=.56, chin=.20, chiny=-.68, cheek=.27, nose=(.13, .11, .15), lips=(.33, -.42, .15, .030), brow=(-.3, .038, .48), lid=(26, 28), eye=(.27, .16, .150), hair='backcap', ear=.42, iris=HAZEL),
       dict(Skin='e5a87a', Hair='a85a2c', Hat='4875ab', Brim='3a5f8e', Top='3b669c', Legs='6e5236', Shoe='3f5f8c', ShoeTrim='c03c3c', Red=('a8202c', .25), Leaf='4a7a34'), .71, **kid(), top='tee', legs='shorts', shoes='sneaker', belt='Legs',
       wear=('hem', ('stand', 'Top', .012)), hold=dict(L=((.190, .600, .120), 'up', 'cherries'), R=((.165, .420, .130), 'fwd', 'cherries')), rosy=.35, pose=dict(head=(-4, 12, 5)))
person('srednoskolec', .160, dict(w=.58, jaw=.50, chin=.24, chiny=-.76, nose=(.15, .15, .22), lips=(.29, -.44, .09, .030), brow=(.1, .044, .40), lid=(16, 28), hair='hood', iris='5a4630'),
       dict(Skin='dda077', Hair='593a29', Top='858088', Hood='7a757e', Legs='333b4a', Shoe='c3bdb1', ShoeTrim='38404e', Pack='272a36', Trim='716c76', Phone='1c1d22'), .91, sh=.106, wa=.096, hi=.096, be=.080, ch=.074, leg=.355, neck=.700, legs='loose', shoes='sneaker', belt='Top',
       wear=('hem', 'backpack', 'stripes', ('patch', 'Trim', .046, .022, .28)), hold=dict(R=((.090, .540, .170), 'up', 'phone')), pose=dict(torso=(5, 0, 0), head=(10, -8, 0)))
person('vojnik', .146, dict(w=.56, jaw=.50, jawy=-.28, chin=.26, chiny=-.84, nose=(.19, .18, .30), lips=(.33, -.46, .13, .032), brow=(-.5, .044, .46), lid=(34, 30), hair='beret', ear=.44, iris='4a5a40'),
       dict(Skin='d4976a', Hair='493b2c', Hat='535f32', Top='6d7150', Legs='686747', Camo1='4a4a30', Camo2='8a8258', Shoe='45362a', Pack='565634', Belt='3a3626', Trim='7a7a54', Petal='f0eee8', Petal2='8a6ab8', Leaf='4a7a3a'), 1.02, sh=.122, wa=.098, hi=.102, be=.080, ch=.084, leg=.365, neck=.725, legs='loose', shoes='boot', sleeve='rolled',
       wear=('camo', ('hem', .03), ('belt',), ('collar', 'Top', 26), ('pockets', 'Trim'), ('backpack', 'Pack', 1.35)), hold=dict(L=((.130, .530, .160), 'fwd', 'flowers')), pose=dict(head=(-6, 14, 5)), rosy=.35)
person('navivac', .154, dict(w=.62, jaw=.60, nose=(.26, .23, .34), nosey=.0, lips=(.26, -.44, .0, .034), brow=(1.1, .058, .42), lid=(30, 28), hair='beanie', face=('mask',), ear=.42, iris='5a3a28'),
       dict(Skin='dc9370', Hair='352824', Hat='28262b', Brim='343139', Top='343139', Legs='41404a', Shoe='bbb2aa', ShoeTrim='2c2a30', Mask='bc2f3b', MaskStripe='e6dfd8', Pack='26262a', Red=('c02a30', .4), Flame='ff9a5a'), 1.0, sh=.128, wa=.116, hi=.112, be=.104, ch=.092, leg=.325, neck=.690, legs='loose', shoes='sneaker', belt='Top',
       wear=('hem', ('hoodback',), ('zip',), 'scarf', ('sidebag', 'Pack', 1, .02, .045, .045), ('cross', .34)), hold=dict(L=((.215, .700, .120), 'up', 'flare')), pose=dict(torso=(2, 0, 0), head=(-2, 12, 0)), rosy=.4)
person('administratorka', .154, fem(lash=.4, w=.58, jaw=.54, double=.75, nose=(.16, .16, .20), lips=(.20, -.45, -.05, .044), brow=(-.3, .034, .50), lid=(14, 30), hair='bun', face=(('glasses', 'Frame', .21), 'studs'), iris=BLUE),
       dict(Skin='dda179', Hair='6a4630', Top='4f4143', Under='e4cabc', Skirt='534653', Shoe='493738', Frame='22242a', Stamp='9a2c2c', Tights='6a5248', Trim='5c4c50'), .93, **woman(sh=.098, wa=.098, hi=.116, be=.088, ch=.082, back=.074, bust=.030, ar=.038, th=.056, nk=.040, leg=.375, neck=.700), legs='tights', shoes='slipper',
       wear=(('skirt', .56, 1.1, 'Skirt', 0), ('coat', .14, 'Top', 26, 1.08), ('open', 'Top', .040, .014), 'pearls', ('watch', 1)), hold=dict(L=((.115, .690, .080), 'high', 'handset'), R=((.150, .480, .165), 'fwd', 'stamp')), pose=dict(head=(-4, 8, 8)))

# ------------------------------------------------------------------------------------------------------------ street
OLD = dict(w=.56, jaw=.50, chin=.24, chiny=-.80, chinz=.40, cheek=.17, nose=(.18, .20, .28), nosey=-.10, lips=(.25, -.48, -.04, .028), brow=(.2, .046, .42), lid=(18, 28), ear=.36)
def old(**k): return {**OLD, **k}
REFL = 'e8e8dc'
person('Baba', .156, old(hair='scarf', nose=(.16, .18, .22), lips=(.22, -.48, .02, .030), cheek=.25, jaw=.56, brow=(-.4, .034, .44)),
       dict(Skin='d49b7b', Hair='c2beb4', Kerchief='6e5064', Flower='c9a66a', Top='52445b', Trim='70546a', Skirt='41384e', Shoe='282431', Bag='caae83', Tights='4a3f48'), .87, sh=.112, wa=.122, hi=.128, be=.112, ch=.094, bust=.022, ar=.048, leg=.335, neck=.670, hunch=.034, legs='tights', shoes='slipper',
       wear=(('coat', .20, 'Top', 12), ('skirt', .72, 1.15), 'buttons'), hold=dict(L=((.180, .330, .050), 'hang', 'bag')), pose=dict(torso=(10, 0, 0), head=(-10, 0, 0)))
person('Biznismen', .142, dict(hair='short', chin=.28, jaw=.54, brow=(.3, .046, .40), lips=(.26, -.44, .04, .030), iris=BLUE), dict(Skin='dda283', Hair='3a282a', Top='253b55', Under='e5e6da', Tie='a63850', Legs='24354a', Shoe='25212b', Trim='314961', Case='794b3b', White='e5e6da'), 1.02,
       sh=.122, wa=.096, hi=.100, be=.080, leg=.380, neck=.735, wear=(('coat', .12, 'Top', 24, 1.05), ('open', 'Top', .036, .014, 'Trim'), ('collar', 'White', 18), 'tie', ('watch', -1)), hold=dict(L=((.150, .340, .030), 'hang', 'case', 'Case')))
person('Navivach', .150, dict(hair='beanie', beard=('stubble',), nose=(.20, .19, .24), brow=(.6, .054, .40), lips=(.30, -.44, .06, .036), jaw=.58), dict(Skin='da9574', Hair='49302a', Hat='242731', Brim='bd3e49', Top='222632', Mask='bd3e49', MaskStripe='e6dfd8', Legs='33394a', Shoe='dedad5'), 1.0,
       sh=.126, wa=.110, hi=.108, be=.096, leg=.345, neck=.705, legs='jeans', shoes='sneaker', belt='Top', wear=('hem', ('zip',), 'scarf', ('stand', 'Top')))
person('Buregdzija', .150, dict(hair='baker', beard=('stache',), jaw=.60, double=.95, cheek=.26, nose=(.22, .20, .24), lips=(.30, -.46, .09, .036)), dict(Skin='dca27a', Hair='3a2b27', Hat='fcf0d6', Top='e3d7c4', Apron='f4ead8', Legs='524340', Shoe='342a29'), .97,
       sh=.128, wa=.132, hi=.124, be=.126, ch=.100, ar=.050, th=.066, leg=.320, neck=.680, top='tee', wear=(('apron', 'Apron', .62), ('collar', 'Top', 24)), rosy=.35)
person('Dostavuvach', .148, dict(hair='cap', lips=(.28, -.43, .09, .032), nose=(.17, .16, .20)), dict(Skin='a66d53', Hair='282a30', Hat='228582', Top='228582', Legs='233b46', Shoe='d3e0d9', ShoeTrim='f6af52', Pack='f6af52', Trim='d67a3c', Strap='344e53'), 1.0,
       sh=.108, wa=.090, hi=.096, be=.074, leg=.370, neck=.725, shoes='sneaker', belt='Top', wear=('hem', ('box', 'Pack', 'Trim'), ('zip', 'Trim'), ('stand', 'Top')))
person('Chichko', .150, dict(hair='bald', beard=('stache',), jaw=.58, nose=(.21, .19, .24), lips=(.28, -.46, .03, .034)), dict(Top='c83c3c', Under='e0e0e0', Legs='344268', Shoe='2e2624'), 1.0,
       sh=.116, wa=.112, hi=.106, be=.104, leg=.345, neck=.705, wear=(('coat', .08, 'Top', 24, 1.04), ('open', 'Top', .036, .012), ('stand', 'Top')))
person('Student', .150, dict(hair='messy', face=(('glasses', 'Frame', .20),), nose=(.15, .15, .20), lips=(.26, -.43, .05, .030)), dict(Top='505a78', Under='c8ccd4', Legs='3c4664', Shoe='d0ccc4', Pack='7a3c34', Trim='3c4860'), .97,
       sh=.104, wa=.088, hi=.094, be=.072, leg=.370, neck=.720, legs='jeans', shoes='sneaker', wear=(('hem', .03), ('open', 'Top', .030, .010), ('hoodback',), 'backpack'))
person('Dete', .184, dict(w=.60, top=.60, chin=.20, chiny=-.66, cheek=.27, nose=(.12, .10, .13), lips=(.28, -.42, .11, .028), eye=(.27, .16, .150), hair='fringe', brow=(-.3, .036, .48), iris=BROWN), dict(Hair='5a3a22', Top='f0c828', Legs='3c4a70', Shoe='c83c3c', Trim='3ca0dc'), .68, **kid(), top='tee', legs='shorts', shoes='sneaker', belt='Legs', wear=('hem', ('stand', 'Trim', .012), ('patch', 'Trim', .03, .02, .60)))
person('Rabotnik', .148, dict(hair='helmet', beard=('stubble',), nose=(.20, .19, .24), jaw=.58, brow=(.2, .052, .40)), dict(Hat=('f2c22a', .35), Brim=('f2c22a', .35), Top='f07814', Reflect=REFL, Legs='464854', Shoe='3a2e28'), 1.0,
       sh=.120, wa=.108, hi=.106, be=.096, leg=.350, neck=.710, shoes='boot', legs='loose', belt='Top', wear=('hem', ('bands', (.30, .56), 'Reflect', .006), ('stand', 'Top'), ('zip', 'Metal')))
person('Devojka', .154, fem(hair='long', hl=1.2, lips=(.21, -.42, .05, .046), iris=GREEN), dict(Hair='4a3020', Top='dc5a8c', Skirt='dc5a8c', Shoe='c05878', Lips=('c84a62', .35), Trim='f0a0c0', Bag='f0a0c0'), .96, **woman(), top='tank', legs='heels', shoes='heel', wear=('tankstraps', ('skirt', .34, 1.35, 'Skirt', .03), ('belt', 'Trim', 'Gold')))
person('Ti', .148, dict(hair='cap', lips=(.28, -.43, .07, .032), beard=('stubble',)), dict(Hat='2e6a2e', Top='3c823c', Legs='2e344e', Shoe='d0ccc4', Trim='2f5f2f'), 1.0, sh=.114, wa=.096, hi=.100, be=.080, leg=.360, neck=.720, top='tee', legs='jeans', shoes='sneaker', wear=('hem', ('stand', 'Trim', .012)))
person('Pandur', .146, dict(hair='police', beard=('stache',), jaw=.60, chin=.30, nose=(.20, .18, .24), brow=(.7, .052, .40), lips=(.26, -.46, -.02, .032)), dict(Hat='2b3f60', Top='344f73', Trim='536b88', Legs='26364f', Shoe='141a22', Belt='1c1c20', Tie='1c2638'), 1.04,
       sh=.140, wa=.126, hi=.118, be=.110, ch=.100, ar=.052, th=.066, nk=.056, leg=.345, neck=.705, shoes='boot', wear=(('hem', .0), ('belt', 'Belt', 'Gold', 2), ('collar', 'Top', 22), 'tie', 'epaulettes', ('pockets', 'Trim'), 'badge', 'radio'), hold=dict(R=((.165, .430, .120), 'low', 'baton')))
person('Parkingar', .148, dict(hair='cap', nose=(.19, .18, .22), brow=(.3, .048, .40), lips=(.24, -.45, -.05, .030)), dict(Hat='fadc28', Top='3c3c48', Vest='ff9600', Reflect='f0f070', Legs='3c3c48', Shoe='1e1c1c', Bag='3a2c26', Wood='b08a5a'), 1.0,
       sh=.114, wa=.106, hi=.104, be=.094, leg=.352, neck=.712, wear=(('open', 'Vest', .010, .012), ('hem', .02, 'Vest', .014), ('bands', (.24, .48), 'Reflect', .017), ('collar', 'Top', 24), ('sidebag', 'Bag', 1, .0, .032, .036)), hold=dict(R=((.120, .500, .165), 'fwd', 'clip')))
person('Pop', .150, old(hair='tall', beard=('priest',), brow=(.0, .052, .42), jaw=.54), dict(Hair='4a4644', Beard='c8c8c4', Hat='16161a', Top='1c1c21', Skirt='1c1c21', Legs='1c1c21', Shoe='141416', Trim='26262c', Smoke='d6b032'), 1.0,
       sh=.118, wa=.118, hi=.114, be=.112, leg=.350, neck=.712, belt='Top', wear=(('skirt', .97, 1.22, 'Skirt', .03), ('stand', 'Top'), ('cross', .46)), hold=dict(R=((.150, .520, .160), 'fwd', 'censer')))
person('Hipster', .150, dict(hair='beanie', beard=('full',), face=(('glasses', 'Frame', .20),), nose=(.17, .17, .22), lips=(.24, -.43, .03, .030)), dict(Hair='5a3a26', Hat='505052', Brim='404042', Top='c8643c', Under='e0d8c8', Legs='1e1e22', Shoe='6a4630', Pack='82592f', Camo1='703c28', Camo2='3a2c2a'), 1.0,
       sh=.106, wa=.088, hi=.094, be=.072, leg=.375, neck=.725, legs='slim', shoes='boot', camotop=1, wear=('camo', ('hem', .04, 'Top', .008), ('buttons', 5), ('collar', 'Top', 26), ('sidebag', 'Pack', 1, -.02, .062, .050)))
person('Influenser', .150, dict(hair='quiff', face=(('shades',),), lips=(.28, -.44, .12, .034), nose=(.15, .15, .19)), dict(Hair='c89a52', HairSides='9a7444', Top='e878ac', Under='f0f0f0', Legs='f0f0f0', Shoe='f0f0f0', ShoeTrim='e878ac', Pack='f0d678', Phone='1c1c20'), 1.0,
       sh=.102, wa=.086, hi=.092, be=.070, leg=.380, neck=.725, legs='slim', shoes='sneaker', wear=(('hem', .03), ('open', 'Top', .036, .010), ('stand', 'Top'), ('chain', .26, .004)), hold=dict(L=((.205, .640, .150), 'up', 'selfie')))
person('Telefonash', .150, dict(hair='hood', lid=(12, 28), lips=(.24, -.44, .0, .030), nose=(.17, .16, .21)), dict(Top='6e6e7c', Hood='62626f', Legs='303e64', Shoe='c8c4bc', Trim='50505e', Phone='16171c'), 1.0,
       sh=.110, wa=.098, hi=.100, be=.082, leg=.355, neck=.708, legs='jeans', shoes='sneaker', belt='Top', wear=('hem', ('patch', 'Trim', .046, .022, .28)), hold=dict(R=((.080, .540, .170), 'up', 'phone')), pose=dict(head=(16, -4, 0), torso=(4, 0, 0)))
person('Penzioner', .152, old(hair='flat', face=(('glasses', 'Frame', .20),), beard=('stache',)), dict(Hair='b4b0a8', Hat='5a4e42', Top='826446', Under='c8c0a8', Vest='5a4630', Legs='3c3c48', Shoe='2a2422', Trim='6e5438', Wood='7a5230', Frame='4a4038'), .93,
       sh=.108, wa=.106, hi=.102, be=.096, leg=.352, neck=.700, hunch=.024, wear=(('coat', .14, 'Top', 24, 1.05), ('open', 'Top', .038, .014, 'Trim'), ('collar', 'Under', 22), ('buttons', 4, 'Vest', .3, .75)), hold=dict(R=((.150, .400, .160), 'fwd', 'cane', .345)), pose=dict(torso=(9, 0, 0), head=(-8, 0, 0)))
person('Kafana Chicko', .152, dict(hair='grey', beard=('big',), jaw=.62, double=1., cheek=.26, nose=(.25, .22, .28), lips=(.28, -.47, .07, .036), lid=(12, 28)), dict(Hair='2a2a2a', Top='ecece2', Vest='282832', Legs='282834', Shoe='1e1c1c', Bottle=('c88228', .2)), 1.0,
       sh=.126, wa=.142, hi=.126, be=.142, ch=.104, ar=.050, th=.064, nk=.056, leg=.325, neck=.685, sleeve='rolled', wear=(('open', 'Vest', .058, .008), ('collar', 'Top', 30), ('chain', .24, .004)), hold=dict(R=((.170, .520, .150), 'fwd', 'bottle')), rosy=.5)
person('Turist', .150, dict(hair='brim', face=(('shades',),), lips=(.32, -.44, .12, .034), nose=(.18, .16, .20), jaw=.56), dict(Skin='e09a80', Hair='c09a5a', Hat='f0e8be', Brim='8a5a3a', Top='e65a5a', Camo1='f0d8a0', Camo2='3a8a7a', Legs='d2be8c', Shoe='8a6a48', Sock='f0f0ec', Pack='4a6a5a'), 1.0,
       sh=.114, wa=.114, hi=.108, be=.108, leg=.350, neck=.710, top='tee', legs='shorts', shoes='slipper', belt='Legs', camotop=1, wear=(('hem', .02), 'camo', ('collar', 'Top', 28), 'camera', ('backpack', 'Pack', .9)), rosy=.4)
person('Gastarbajter', .150, dict(hair='messy', beard=('stache',), jaw=.58, nose=(.21, .19, .24), lips=(.28, -.45, .05, .034)), dict(Hair='1e1810', Top=('28282c', .4), Under='c8a45a', Legs='1e1e28', Shoe='3a2a22', Case='82462a', Case2='aa2828'), 1.02,
       sh=.120, wa=.110, hi=.106, be=.100, leg=.352, neck=.710, wear=(('hem', .04), ('open', 'Top', .036, .012, 'Top'), ('chain', .26, .006)), hold=dict(L=((.180, .355, .020), 'hang', 'case', 'Case2', .040, .085, .115), R=((.180, .355, .020), 'hang', 'case', 'Case', .040, .085, .115)))
person('Majka so Kolichka', .152, fem(hair='pony', lash=.7, lips=(.21, -.43, .06, .040), iris=BROWN), dict(Hair='4a2c1c', Top='c87ba0', Under='f0e4e8', Legs='303e64', Shoe='e8e4e0', Trim='e8a8c4', Pram='e68cb4', Pram2='d06a98', Lips='c06068'), .96, **woman(sh=.090, wa=.080, be=.066, ar=.032), legs='jeans', shoes='sneaker', belt='Top',
       wear=(('hem', .03), ('open', 'Top', .028, .010), ('stand', 'Trim'), 'pram'), hold=dict(L=((.130, .505, .190), 'fwd', None), R=((.130, .505, .190), 'fwd', None)))
person('Partiski Aktivist', .148, dict(hair='short', lips=(.32, -.44, .12, .034), nose=(.18, .17, .22), brow=(-.1, .046, .44)), dict(Top='325ac8', Under='f0f0ec', Tie='d21e28', Legs='24283c', Shoe='1e1c1c', Flag='d21e28', Wood='aa9678', Trim='2a4aa8', Badge='f0d040'), 1.0,
       sh=.114, wa=.106, hi=.102, be=.094, leg=.358, neck=.716, wear=(('coat', .1, 'Top', 24, 1.04), ('open', 'Top', .036, .012, 'Trim'), ('collar', 'Under', 20), 'tie', ('badge', 'Badge')), hold=dict(R=((.140, .520, .160), 'fwd', 'flagpole')))
person('Advokat', .144, dict(hair='short', face=(('glasses', 'Frame', .19),), chin=.26, nose=(.16, .17, .24), brow=(.5, .042, .40), lips=(.22, -.45, -.02, .026)), dict(Hair='262626', Top='1e2028', Under='ececec', Tie='7a2a3a', Legs='1e2028', Shoe='101010', Trim='2c2f3a', Case='bec0c6', Frame='1a1a1e'), 1.02,
       sh=.114, wa=.090, hi=.096, be=.074, leg=.380, neck=.735, wear=(('coat', .14, 'Top', 22, 1.05), ('open', 'Top', .032, .013, 'Trim'), ('collar', 'Under', 18), 'tie', ('watch', 1)), hold=dict(R=((.150, .345, .030), 'hang', 'case', 'Case', .026, .062, .092)))
person('Teretana Brat', .128, dict(hair='crew', beard=('stubble',), jaw=.70, chin=.34, nose=(.19, .17, .20), lips=(.27, -.43, .03, .040), brow=(.7, .054, .38), lid=(14, 26)), dict(Hair='221a14', Top='e8e8ec', Legs='1e1e24', Shoe='e0e0e0', ShoeTrim='325ac8', Shaker='325ac8', Sock='f0f0f0'), 1.04,
       sh=.146, wa=.104, hi=.112, be=.084, ch=.098, pecs=.026, ar=.058, muscle=1.16, th=.072, nk=.070, leg=.345, neck=.755, top='tank', legs='shorts', shoes='sneaker', belt='Legs', wear=('hem', ('tankstraps', .016), ('chain', .16, .004)), hold=dict(R=((.190, .430, .120), 'low', 'shaker')))
person('Kiosk Chika', .154, dict(hair='short', beard=('stubble',), jaw=.56, cheek=.25, lips=(.23, -.44, .05, .042), iris=BROWN), dict(Hat='685644', Brim='413328', Legs='353341', Hair='3a2418', Top='b43c64', Under='ffd0d8', Shoe='1e1c1c', Trim='c85a7e', Red='d22828', White='f0f0f0', Tights='5a4848', Skirt='3c3c46'), .96,
       sh=.115, wa=.107, hi=.105, be=.094, leg=.36, neck=.70, legs='jeans', wear=(('open', 'Top', .035, .012), 'tray'), hold=dict(L=((.120, .490, .180), 'fwd', None), R=((.120, .490, .180), 'fwd', None)))
person('Ribar', .150, old(hair='brim', beard=('full',), nose=(.20, .20, .26), lid=(20, 28)), dict(Hair='8a8a8a', Hat='968c5a', Brim='6a6240', Top='8c8c5a', Vest='5e7048', Legs='6e6446', Shoe=('2e4a34', .4), Trim='7a8c5e', Bucket='325aa0', Wood='4a3626'), 1.0,
       sh=.116, wa=.114, hi=.108, be=.104, leg=.345, neck=.705, legs='boots', shoes='boot', wear=(('open', 'Vest', .034, .010), ('pockets', 'Trim', .42, .060, .014), ('collar', 'Top', 26)), hold=dict(L=((.180, .340, .040), 'hang', 'bucket'), R=((.150, .480, .150), 'fwd', 'rod')))
person('Golabar', .152, old(hair='flat', nose=(.17, .18, .22), lips=(.22, -.48, .04, .030), brow=(-.5, .036, .44), cheek=.22), dict(Hat='685644', Brim='413328', Legs='353341', Hair='9a9a9a', Kerchief='964658', Flower='d8b070', Top='786e64', Trim='4c463c', Skirt='46423c', Shoe='1e1c1c', Bag='d8c48c', Basket='a8824e', Tights='46403c'), .95,
       sh=.115, wa=.107, hi=.105, be=.094, leg=.36, neck=.70, legs='jeans', wear=(('open', 'Top', .035, .012), 'basket'), hold=dict(R=((.140, .470, .165), 'fwd', 'beans')), pose=dict(torso=(8, 0, 0), head=(-6, 0, 0)))
person('Komunalec', .146, dict(hair='cap', beard=('stache',), nose=(.18, .17, .22), brow=(.6, .046, .40), lips=(.23, -.46, -.05, .028)), dict(Hat='1e2c50', Top='96b4dc', Trim='2c3a60', Legs='282c3a', Shoe='1e1c1c', Tie='2c3a60', Wood='c82828'), 1.0,
       sh=.114, wa=.108, hi=.104, be=.096, leg=.355, neck=.714, wear=(('hem', .0), ('belt',), ('collar', 'Top', 22), 'tie', 'epaulettes', ('pockets', 'Top'), 'badge'), hold=dict(L=((.120, .500, .165), 'fwd', 'clip')))
person('Nevesta', .154, fem(hair='veil', hl=.9, lips=(.21, -.42, .06, .048), iris=BLUE, face=('studs',)), dict(Hair='3a2418', Top='f8f8fa', Skirt='f4f4f8', Veil='fafafc', Shoe='e8e8e8', Lips=('c8485e', .35), Petal='f078a0', Petal2='f8d0dc', Leaf='5a8a4a', Trim='ffffff'), .96, **woman(bust=.028), top='tank', legs='heels', shoes='heel', belt='Top',
       wear=('tankstraps', ('skirt', .93, 1.95, 'Skirt', .03), 'pearls'), hold=dict(L=((.055, .530, .150), 'fwd', 'flowers'), R=((.060, .515, .150), 'fwd', None)))
person('Jogger', .144, dict(hair='band', nose=(.16, .15, .19), lips=(.26, -.43, .05, .030), jaw=.50, cheek=.17), dict(Hat='f0f0f0', Top='3cdc78', Legs='1e1e24', Shoe='f0f0f0', ShoeTrim='3cdc78', Trim='1c8c4c'), 1.0, sh=.106, wa=.082, hi=.090, be=.064, leg=.390, neck=.735, ar=.038, th=.054, top='tee', legs='shorts', shoes='sneaker', belt='Legs', wear=('hem', ('patch', 'Trim', .05, .012, .52), ('stand', 'Trim', .012), ('watch', 1, 'Black')))
person('Paramedik', .146, dict(hair='short', nose=(.16, .16, .20), lips=(.25, -.43, .04, .030)), dict(Top='c8202c', Reflect='f0f0ec', Legs='8c1822', Shoe='1a1a1c', Trim='a81824', White='f0f0ec', Red='c8202c'), 1.0, sh=.114, wa=.096, hi=.100, be=.080, leg=.365, neck=.722, legs='loose', shoes='boot', belt='Top',
       wear=('hem', ('bands', (.30, .54), 'Reflect', .006, False), ('stand', 'Top'), 'zip', ('patch', 'White', .020, .020, .76, .052, 'Red'), 'radio', ('backpatch', 'White', .055, .040)), hold=dict(R=((.170, .350, .030), 'hang', 'aed')))
person('Vojnik', .144, dict(hair='army', jaw=.58, chin=.30, nose=(.18, .17, .21), brow=(.4, .048, .40), lips=(.25, -.45, -.02, .030)), dict(Hat='3e482c', Brim='343d24', Top='546038', Legs='4c5636', Camo1='3a4228', Camo2='76805a', Armor='3a4228', Shoe='161616', Belt='2a2c20', Wood='3c2c1e'), 1.02,
       sh=.124, wa=.106, hi=.106, be=.090, leg=.355, neck=.718, legs='loose', shoes='boot', wear=('camo', 'armor', ('hem', .02), ('belt', 'Belt', 'Black', 1), 'kneepads', 'rifle', ('stand', 'Top')))
person('Patar', .148, dict(hair='helmet', beard=('stubble', 'stache'), nose=(.20, .19, .24), jaw=.58), dict(Hat='f0f0ec', Brim='f0f0ec', Top='3a4a6a', Vest='c4e824', Reflect=REFL, Legs='e87018', Shoe='3a2c24', Cone='f06e1e'), 1.0, sh=.118, wa=.112, hi=.106, be=.104, leg=.345, neck=.705, legs='loose', shoes='boot',
       wear=(('open', 'Vest', .010, .012), ('hem', .02, 'Vest', .014), ('bands', (.24, .48), 'Reflect', .017)), hold=dict(R=((.170, .430, .130), 'low', 'cone')))
person('Obezbeduvanje', .136, dict(hair='crew', beard=('goatee',), face=('earbuds', ('shades',)), jaw=.70, chin=.36, double=.8, nose=(.19, .17, .20), brow=(1., .054, .38), lips=(.24, -.45, -.03, .034)), dict(Hair='1e1814', Top='181a20', Under='282c36', Legs='14161a', Shoe='101012', Trim='262a34', Frame='101014'), 1.05,
       sh=.148, wa=.122, hi=.116, be=.104, ch=.104, ar=.058, th=.068, nk=.070, leg=.352, neck=.735, wear=(('coat', .12, 'Top', 22, 1.04), ('open', 'Top', .034, .014, 'Trim'), ('stand', 'Under', .024)), pose={'arm1': (6, 0, 14), 'fore1': (-34, 0, -52), 'arm-1': (6, 0, -14), 'fore-1': (-34, 0, 52)})
# riders: the vehicle is the game's own, the pose follows it
person('Velosipedist', .144, dict(hair='bike', face=(('shades',),), lips=(.24, -.44, .02, .028), cheek=.17), dict(Hat='1e1e22', Brim='f0e628', Top='f0e628', Trim='1e1e24', Legs='1e1e24', Shoe='e8e8e8', Black='1a1a1e'), 1.0, sh=.108, wa=.084, hi=.092, be=.068, leg=.385, neck=.730, ar=.038, top='tee', legs='shorts', shoes='sneaker', belt='Legs', wear=('hem', ('stand', 'Trim', .016), ('patch', 'Trim', .05, .012, .5), ('backpatch', 'Trim')))
person('Dedo na Kolo', .152, old(hair='flat', beard=('stache',)), dict(Hair='a8a8a4', Hat='6e665c', Top='786446', Under='b8b098', Legs='464038', Shoe='1e1c1c', Trim='604a30'), .95, sh=.110, wa=.108, hi=.102, be=.098, leg=.350, neck=.700, hunch=.020, wear=(('coat', .10, 'Top', 24, 1.04), ('open', 'Top', .036, .012, 'Trim'), ('collar', 'Under', 22)))
person('Moped Tomos', .148, dict(hair='messy', beard=('stache',), nose=(.20, .18, .24), face=(('shades',),), lips=(.28, -.45, .04, .032)), dict(Top=('5a3c28', .45), Under='d8d0c0', Legs='283250', Shoe='3a2a22', Trim='604830'), 1.0, sh=.116, wa=.106, hi=.102, be=.094, leg=.355, neck=.712, legs='jeans', wear=(('hem', .03), ('open', 'Top', .030, .012, 'Trim')))
person('Glovo Skuter', .148, dict(hair='moto', nose=(.17, .16, .20), lips=(.26, -.43, .06, .030)), dict(Hat=('f0f0f0', .3), Brim='242832', Top='ffd000', Legs='242832', Shoe='1e1c1c', Pack='ffd000', Trim='00a082', Reflect='00a082'), 1.0, sh=.112, wa=.096, hi=.100, be=.080, leg=.362, neck=.718, legs='jeans', shoes='sneaker', belt='Top', wear=('hem', ('zip', 'Trim'), ('stand', 'Trim'), ('box', 'Pack', 'Trim')))
person('Trotinet Dete', .188, dict(w=.60, top=.60, chin=.20, chiny=-.66, cheek=.27, nose=(.12, .10, .13), lips=(.28, -.42, .10, .028), eye=(.27, .16, .150), hair='bike', brow=(-.3, .036, .44), iris=BLUE), dict(Hat='f07828', Brim='f0d050', Top='f05050', Trim='f0d050', Legs='344268', Shoe='4a7ac0'), .64, **kid(), top='tee', legs='shorts', shoes='sneaker', belt='Legs', wear=('hem', ('stand', 'Trim', .012), 'kneepads'))
person('E-Trotinet Hipster', .150, dict(hair='beanie', beard=('full',), nose=(.17, .17, .22), lips=(.24, -.43, .03, .030), face=('earbuds',)), dict(Hair='6a4028', Hat='505052', Brim='404042', Top='466e5a', Under='d8d4c8', Legs='1e1e22', Shoe='d8d4cc', Trim='30483c', Pack='30302e'), 1.0, sh=.108, wa=.090, hi=.096, be=.074, leg=.370, neck=.722, legs='slim', shoes='sneaker', wear=(('hem', .03), ('open', 'Top', .030, .010), ('hoodback', 'Trim'), 'backpack'))
person('Skejter', .150, dict(hair='backcap', nose=(.16, .15, .19), lips=(.28, -.43, .10, .030), chin=.22), dict(Hair='8a5a30', Hat='1e1e22', Top='e6e628', Trim='d05050', Legs='505a6e', Shoe='d05050'), 1.0, sh=.106, wa=.090, hi=.096, be=.074, leg=.360, neck=.715, top='tee', legs='loose', shoes='sneaker', belt='Top', wear=(('hem', .06, 'Top', .014), ('stand', 'Trim', .012), ('patch', 'Trim', .04, .024, .56)))
person('Rolerash', .146, dict(hair='bike', nose=(.16, .15, .19), lips=(.28, -.43, .09, .030)), dict(Hat='3c78dc', Brim='f0f0f0', Top='f07828', Trim='f0a040', Legs='1e1e24', Shoe='3a3a44', Laces='f07828'), 1.0, sh=.108, wa=.086, hi=.094, be=.070, leg=.375, neck=.725, top='tee', legs='shorts', shoes='skate', belt='Legs', wear=('hem', ('stand', 'Trim', .012), 'kneepads'))
person('Kocija', .152, old(hair='brim', beard=('big',), nose=(.21, .20, .28)), dict(Hair='4a3c32', Hat='968250', Brim='5a4630', Top='c8bc9c', Vest='6a4c34', Legs='3c3832', Shoe='2e2622'), .95, sh=.114, wa=.114, hi=.108, be=.108, leg=.345, neck=.700, legs='boots', shoes='boot', sleeve='rolled', wear=(('open', 'Vest', .040, .010), ('collar', 'Top', 28)))


from street_cast import ROLES, SCALES

OUTFITS = {
    'pack': ('hem', ('open', 'Top', .030, .010), 'backpack'),
    'formal': (('open', 'Top', .032, .011), ('collar', 'Top', 26), 'buttons'),
    'trend': ('hem', ('open', 'Top', .034, .012), 'pearls'),
    'work': (('pockets', 'Trim', .42, .060, .014), ('stand', 'Trim', .012), 'hem'),
    'sport': ('hem', ('stand', 'Trim', .012), ('patch', 'Trim', .03, .02, .60)),
    'coat': (('coat', .17, 'Top', 24, 1.06), ('open', 'Top', .036, .013), 'buttons'),
    'dress': (('skirt', .52, 1.12, 'Skirt', 0), 'pearls'),
}
for i, (key, role) in enumerate(ROLES.items()):
    hair = 'a09891' if role.routine == 'elder' else ('332620','703923','c89156','241c21','5d4434')[i % 5]
    legs = ('30344a','4c4149','22202b','335575')[i % 4]
    face = (('glasses', 'Frame', .20),) if key in ('Programerka','Bibliotekarka','Arhitektka','Redarka') else ()
    person(key, .146 + .002*(i%5), fem(hair=role.hair, face=face, jaw=.48+.02*(i%6),
           iris=(BROWN, GREEN, HAZEL, BLUE)[i%4], lips=(.24,-.44,.02*(i%5),.034)),
           dict(Skin=('db9977','bd805b','edb58e','d8976e','ae714e')[i%5], Hair=hair, Hat=role.top,
                Brim=legs, HairBand=legs, Top=role.top, Trim='e4d59e', Under='f2eade', Legs=legs,
                Skirt=legs, Pack='473b34', Shoe=legs, ShoeTrim=role.top, Frame='251b20', Hood=role.top),
           SCALES[key], **woman(wa=.067+.004*(i%6), hi=.097+.004*(i%5), sh=.082+.003*(i%4)),
           top='tee' if role.outfit=='sport' else 'shirt', legs='tights' if role.outfit=='dress' else 'jeans',
           shoes='sneaker' if role.outfit in ('sport','pack','trend') else 'slipper', wear=OUTFITS[role.outfit])

    prop_colors = dict(Wood='ac693b', Paper='fff4cf', Ink='213142', Coral='ef5145', Blue='42aadb',
                       Green='479644', Lemon='ffd947', Plum='843161', Chrome='c4cdd3', SkinGold='eda957', Strap='714939')
    CAST[key]['mats'].update(prop_colors)
    grip = ((.154, .508, .185), 'fwd')
    if key in ('Programerka', 'Penzionerka', 'Volonterka', 'Trendseterka'):
        grip = ((.182, .36, .056), 'hang')
    elif key in ('Influenserka', 'Vodichka', 'Navivachka'):
        grip = ((.183, .607, .218), 'up')
    CAST[key]['hold'] = dict(R=(*grip, 'street', key))

# Keep both hands available on vehicles and for the worker's scripted tools.
HAND_TOOLS = ('Chichko', 'Student', 'Navivach', 'Dete', 'Devojka', 'Buregdzija',
              'Hipster', 'Turist', 'Dostavuvach', 'Jogger', 'Obezbeduvanje')
WORN_TOOLS = ('Rabotnik', 'Vojnik', 'Velosipedist', 'Dedo na Kolo', 'Moped Tomos',
              'Glovo Skuter', 'Trotinet Dete', 'E-Trotinet Hipster', 'Skejter', 'Rolerash', 'Kocija')
for key in HAND_TOOLS + WORN_TOOLS:
    spec = CAST[key]
    spec['mats'].update(WoodKit='92573d', Gear='33404a', Signal='f8bf39', Label='fff1cc', Accent='ce4139', Aqua='43b7b0')
    if key in HAND_TOOLS:
        spec['hold'] = dict(R=((.165, .50 if key != 'Dete' else .43, .185), 'fwd', 'street', key))
    else:
        spec['wear'] = (*spec.get('wear', ()), ('kit', key))
