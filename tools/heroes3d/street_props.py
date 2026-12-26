"""Handheld street equipment in sculpt units, centred on the fist."""
import math


def pieces(person, key, box, lathe, tube):
    def b(x,y,z,w,h,d,m,a=0):
        return box((x,y,z),(w/2,h/2,d/2),m,a=(0,0,a) if a else None)

    def p(lo,hi,r,m):
        return lathe([(lo,r),(hi,r)],10,m,None)

    def wire(points,r,m):
        return tube([(*x,r) for x in points],6,m,None,up=(0,0,1))

    def ring(y,r,m):
        return wire([(r*math.cos(i*math.pi/8),y+r*math.sin(i*math.pi/8),.012) for i in range(17)],.006,m)

    def sheet(m,n):
        return [b(.032,.044,0,.115,.155,.012,m), b(.032,.044,.008,.101,.141,.006,'Paper')] + [
            b(.032,.08-i*.019,.012,.075,.004,.002,'Ink') for i in range(n)]

    if key == 'Influenserka':
        return [p(-.055,.234,.007,'Chrome'),p(-.065,.04,.011,'Plum'),ring(.24,.066,'White'),
                b(0,.24,0,.093,.045,.012,'Black'), b(0,.24,-.007,.084,.037,.004,'Blue')]
    if key == 'Studentka':
        return sheet('Blue',4)+[b(-.019,.044,.012,.008,.153,.012,'Coral'),b(.083,.064,.016,.006,.112,.006,'Lemon')]
    if key == 'Lekarka':
        return [wire([(-.047,.118,0),(-.035,.13,0),(-.042,.059,0),(0,0,0),(.042,.059,0),(.035,.13,0),(.047,.118,0)],.005,'Chrome'),
                wire([(0,0,0),(0,-.116,0),(.035,-.148,0),(.064,-.09,0)],.007,'Blue'),
                p(-.01,.01,.021,'Chrome').moved((.064,-.09,0),1.,(90,0,0))]
    if key == 'Pekarka':
        return person.prop_pin()+[p(.17,.18,.027,'Coral'),p(.015,.025,.027,'Coral')]
    if key == 'Planinarka':
        return [p(-.295,.10,.006,'Chrome'),p(-.045,.086,.011,'Ink'),p(-.263,-.257,.024,'Black'),p(-.20,-.12,.007,'Coral')]
    if key == 'Bibliotekarka':
        return [b(.031,.029,0,.126,.159,.035,'Green'),b(.034,.029,.001,.114,.145,.036,'Paper'),
                b(.029,.029,.021,.126,.159,.005,'Green'),b(.029,.065,.025,.082,.022,.005,'Gold'),b(.053,-.048,0,.012,.049,.004,'Coral')]
    if key == 'Mehanicharka':
        return [p(-.09,.115,.012,'Chrome'),p(-.067,.048,.014,'Blue'),
                wire([(-.029,.15,0),(-.029,.119,0),(0,.105,0),(.029,.119,0),(.029,.15,0)],.012,'Chrome')]
    if key == 'Cvekarka':
        out=[p(-.077,.059,.014,'Green'),p(.016,.038,.019,'Lemon')]
        for x,y,z,col in [(-.042,.118,0,'Coral'),(.038,.125,.006,'White'),(0,.154,-.02,'Plum'),(0,.115,.038,'Lemon')]:
            out += [wire([(0,.027,0),(x,y,z)],.004,'Green'),lathe([(-.03,.008),(.004,.032),(.02,.022)],7,col,None).moved((x,y,z),1.)]
        return out
    if key == 'Fotografka':
        return [b(.02,.025,0,.118,.074,.043,'Ink'),b(.022,.069,0,.042,.022,.032,'Black'),
                p(0,.052,.034,'Black').moved((.026,.028,.02),1.,(90,0,0)),p(0,.006,.026,'Blue').moved((.026,.028,.072),1.,(90,0,0))]
    if key == 'Volonterka':
        return person.prop_case('Coral',.056,.067,.10)+[b(-.059,-.097,0,.006,.09,.024,'White'),b(-.06,-.097,0,.006,.024,.09,'White')]
    if key == 'Trenerka':
        return [wire([(-.015,.043,0),(0,-.089,0),(.015,.043,0)],.004,'Black'),b(0,-.113,0,.049,.045,.023,'Lemon'),
                b(0,-.11,.013,.036,.022,.004,'Ink'),b(.016,-.085,0,.014,.011,.014,'Coral')]
    if key == 'Novinarka':
        return [p(-.052,.11,.012,'Black'),b(0,.077,0,.055,.042,.049,'Coral'),lathe([(.097,.014),(.109,.026),(.138,.027),(.15,.012)],10,'Ink',None)]
    if key == 'Arhitektka':
        return [p(-.147,.18,.023,'Paper'),p(-.016,.031,.024,'Blue'),p(.173,.182,.018,'Ink')]
    if key == 'Muzicharka':
        return [lathe([(-.24,.048),(-.212,.092),(-.15,.095),(-.11,.063),(-.066,.077),(-.03,.055)],12,'Wood',None),
                b(0,.073,0,.035,.23,.023,'Ink'),b(0,.205,0,.047,.061,.022,'Wood'),
                p(0,.008,.032,'Black').moved((0,-.129,.085),1.,(90,0,0)),b(0,-.188,.094,.069,.012,.006,'Black')]+[
                wire([(x,-.188,.10),(x,-.055,.084),(x,.217,.015)],.0015,'Paper') for x in (-.011,0,.011)]
    if key == 'Penzionerka':
        return person.prop_bag('Green')+[b(0,-.063,z,.046,.09,.037,c) for z,c in [(-.036,'Lemon'),(.025,'Coral')]]
    if key == 'Programerka':
        return person.prop_case('Ink',.024,.084,.12)+[b(-.029,-.102,0,.006,.039,.045,'Blue'),b(-.03,-.11,.05,.007,.018,.02,'Lemon')]
    if key == 'Krojacka':
        return [p(-.043,.078,.025,'Plum'),p(-.048,-.041,.033,'Paper'),p(.077,.085,.033,'Paper'),
                wire([(.021,.055,0),(.062,.04,0),(.075,-.062,0),(.05,-.095,0)],.003,'Lemon')]
    if key == 'Vodichka':
        return [p(-.075,.345,.007,'Chrome'),b(.077,.284,0,.15,.096,.006,'Lemon'),b(.075,.284,.005,.046,.045,.006,'Coral')]
    if key == 'Maratonka':
        return person.prop_bottle('Blue',.092)+[p(-.02,.024,.025,'White'),p(.13,.14,.012,'Coral')]
    if key == 'KafeGazdarica':
        return [p(.018,.026,.113,'Chrome')]+[p(0,.055,.026,'Paper').moved((x,.026,0),1.) for x in (-.055,.036)]+[
            p(0,.005,.023,'Wood').moved((x,.081,0),1.) for x in (-.055,.036)]
    if key == 'Ogovaracka':
        return [b(0,.022,0,.049,.113,.012,'Plum'),b(0,.022,-.007,.043,.097,.004,'Blue'),
                b(.013,.062,.009,.017,.024,.008,'Black'),b(0,-.051,0,.013,.035,.009,'Gold')]
    if key == 'Redarka':
        return sheet('Coral',6)+[b(.032,.114,.013,.062,.023,.012,'Chrome')]
    if key == 'Shminkerka':
        return [p(-.073,.076,.008,'Plum'),p(.065,.098,.012,'Gold'),lathe([(.096,.012),(.131,.029),(.144,.021)],10,'SkinGold',None)]
    if key == 'Preprodavachka':
        return [b(i*.024,.04,.004*i,.046,.119,.004,c,-i*23) for i,c in [(-1,'Coral'),(0,'Lemon'),(1,'Blue')]]+[b(0,.069,.005,.036,.013,.005,'Ink')]
    if key == 'Direktorka':
        return [b(.047,.027,0,.162,.116,.012,'Ink'),b(.047,.027,.008,.146,.10,.004,'Blue'),
                b(.03,.055,.012,.081,.008,.004,'White'),b(.095,.006,.012,.024,.045,.004,'Green')]
    if key == 'Sosedka':
        return sheet('Wood',0)+[b(.03,.06,.015,.08,.047,.006,'Lemon'),b(.032,.05,.019,.055,.008,.005,'Coral'),b(.03,-.004,.016,.076,.043,.006,'Blue')]
    if key == 'Kockarka':
        return [b(.01,.048,0,.055,.055,.055,'Coral'),b(-.02,.036,0,.006,.01,.01,'White'),b(.01,.048,.029,.012,.012,.004,'White'),
                b(.064,.037,0,.049,.049,.049,'Ink'),b(.055,.027,.026,.01,.01,.004,'White'),b(.073,.046,.026,.01,.01,.004,'White')]
    if key == 'Navivachka':
        return [b(0,.01,0,.059,.37,.012,'Coral'),b(.036,-.074,.013,.054,.23,.012,'Black',12)]+[
            b(0,y,.009,.06,.022,.01,'Black') for y in (-.15,-.095,.108,.164)]
    if key == 'Blogerka':
        return [b(0,.038,0,.087,.107,.056,'Paper'),b(0,.102,0,.077,.064,.043,'SkinGold'),
                b(0,.123,0,.079,.011,.045,'Wood',-12),b(0,.047,.03,.063,.017,.005,'Coral')]
    if key == 'Agentka':
        return [ring(0,.033,'Chrome'),b(.019,-.059,0,.01,.08,.009,'Gold'),b(.026,-.09,0,.022,.012,.009,'Gold'),b(-.019,-.061,0,.031,.062,.012,'Blue')]
    if key == 'TetkaVrski':
        return [b(.04,.04,0,.149,.112,.014,'Coral'),b(.04,.055,.009,.137,.103,.005,'Paper'),
                b(.04,.015,.016,.149,.085,.006,'Wood'),b(.04,.035,.022,.068,.018,.004,'Paper')]
    if key == 'Trendseterka':
        return [b(0,-.132,0,.077,.163,.148,'Plum'),b(-.04,-.134,0,.006,.052,.055,'Gold')]+[
                tube([(x,-.055,-.042,.004),(x,.008,0,.004),(x,-.055,.042,.004)],5,'Gold',None,up=(1,0,0)) for x in (-.021,.021)]
    if key == 'Organizatorka':
        return sheet('Plum',0)+[b(.031,.057,.015,.061,.061,.007,'Gold',45),b(.032,.057,.02,.042,.042,.005,'Paper',45),b(.032,-.01,.016,.10,.014,.007,'Coral')]
    raise KeyError(key)
