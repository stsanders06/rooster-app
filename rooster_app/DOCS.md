# Rooster

MyManus-rooster in de zijbalk van Home Assistant: gewerkte dagen, uren tegenover
je contract, een geschat bruto en netto, en je diensten in een gedeelde
iCloud-agenda.

De add-on leest alleen. Inloggen bij MyManus is de enige keer dat er iets
naar de server gaat; diensten wijzigen, verlof aanvragen of uren bevestigen
doet hij niet.

## Installatie

1. Ga naar **Instellingen → Add-ons → Add-on Store**.
2. Klik rechtsboven op de drie puntjes → **Repositories**.
3. Voeg toe: `https://github.com/stsanders06/rooster-app`
4. De add-on **Rooster** verschijnt in de store. Klik erop en kies **Installeren**.
   De eerste keer duurt dit een paar minuten, omdat het image lokaal gebouwd wordt.
5. Vul onder **Configuratie** je MyManus-gebruikersnaam en wachtwoord in, of laat
   ze leeg en vul ze straks in de app in. Zet **Start on boot** aan als je dat wilt.
6. Klik **Starten** en zet **Show in sidebar** aan.
7. Open **Rooster** in de zijbalk en tik op **Vernieuwen**.

Het rooster open je alleen via de zijbalk. De add-on zet geen poort open.

## Configuratie

| Optie | Standaard | Betekenis |
| --- | --- | --- |
| `gebruikersnaam` | leeg | MyManus-gebruikersnaam. Leeg = invullen in de app. |
| `wachtwoord` | leeg | MyManus-wachtwoord. Het veld is afgeschermd. |
| `sync_uren` | `4` | Uren tussen twee automatische keer ophalen. Minimum 1, maximum 168. |
| `verlof_opbouw_uren` | `144` | Uur verlof dat een vol kalenderjaar oplevert. |
| `verlof_vanaf` | `2026-10-01` | Datum waarop de verlofopbouw begint, als `JJJJ-MM-DD`. |
| `log_level` | `info` | Hoeveel detail er in het add-onlog komt. |

Staan gebruikersnaam én wachtwoord in de add-on, dan gelden die. De
instellingenpagina kan ze dan niet overschrijven. Laat je ze hier leeg, dan
bewaart de app ze in `/data/geheim.json`. Dat bestand is niet versleuteld en
staat vanaf het aanmaken op modus 0600. Een backup van Home Assistant neemt
`/data` mee, dus ook dit wachtwoord. Het afgeschermde veld in de
add-onconfiguratie is de nettere plek.

Het wachtwoord van MyManus blijft een gewoon wachtwoord. De sessie die de app
daarmee krijgt is dezelfde als in de browser en verloopt na een tot veertien
dagen. Bij een verlopen sessie logt de app zelf opnieuw in.

## Wat er wordt opgehaald

Eens per paar uur, en als je op **Vernieuwen** tikt:

- het rooster van ongeveer twee maanden terug tot vijf weken vooruit.
  Een week die MyManus nog niet gepubliceerd heeft, telt als leeg en geeft
  geen melding. Lukt een week niet terwijl een latere week wél binnenkomt,
  dan staat de reden in de balk. Dat geldt ook voor de huidige week en voor
  een latere week die al eerder binnen was: dan kijk je naar een oud rooster.
- afgesloten periodes van dit jaar en vorig jaar (uren, toeslag, plus/min).
  Een periode die al is opgeslagen blijft staan en wordt niet opnieuw
  opgehaald; de nieuwste wel, voor het geval die net is afgesloten.
- verlof en het verlofsaldo, inclusief aanvragen. Een afgewezen
  aanvraag komt niet mee. Een aanvraag die nog openstaat wel, met
  de aanduiding dat hij nog niet is goedgekeurd. Het tabblad Verlof
  rekent daar zelf een saldo uit; zie hieronder.

Staat de gedeelde iCloud-agenda aan, dan schrijft de add-on daarna de
diensten, het verlof en de vrije feestdagen van datzelfde venster naar
die agenda. Een hele verlofdag of zo'n feestdag vervangt de dienst die
was ingepland.

Oudere weken die MyManus niet meer teruggeeft, blijven in `/data` staan.
Een week die wél opnieuw binnenkomt, vervangt die hele week, ongeacht de
oude sleutel. Dezelfde dag met dezelfde begin- en eindtijd telt één keer,
ook als het weekrooster en de komende diensten een ander id gebruiken.
Een bestaande database wordt daar bij het starten op opgeschoond, zodat
een dienst die sinds 1.3.0 dubbel stond niet meer meetelt en de extra
afspraak uit de gedeelde agenda gaat. Afspraken van anderen blijven staan.

De winkel en het medewerkernummer komen uit MyManus na het inloggen. Die horen
niet in de configuratie.

## Verlofsaldo

Onder **Saldo**, via **Al je verlof**, staat het saldo vanaf `verlof_vanaf`. De opbouw gaat per
kalenderdag: het aantal uur per jaar gedeeld door 365, of door 366 in een
schrikkeljaar. De gekozen datum telt zelf mee. Een heel jaar komt daarmee
precies op `verlof_opbouw_uren` uit. Standaard is dat 144 uur vanaf
1 oktober 2026: 24 werkdagen is 182,4 uur bij 38 uur per week, en 30/38
daarvan. Vóór de startdatum was het loon all-in. Verlof uit die tijd telt
niet mee, ook niet als een reeks over de startdatum heen loopt.

Heeft MyManus een maand afgesloten, dan begint de telling bij de verlofstand
van die maand, en tellen opbouw en verlof daarna erbij. MyManus boekt niet
elk verlof van je verlofuren af; een deel kan van je plus/min afgaan. Zonder
die stand zou de app zulke uren twee keer aftrekken.

Zonder afgesloten maand is het saldo van vandaag de opbouw tot vandaag min goedgekeurd verlof tot
vandaag. Een open aanvraag staat bij aangevraagd en gaat nog niet van dat
getal af. Afgewezen aanvragen komen niet mee uit MyManus.

**Saldo op datum** is de opbouw tot die datum, min goedgekeurd verlof tot
dan, min open aanvragen tot dan. Een negatief getal is rood en heet in de
min.

Staan er uren op het verlof uit MyManus (`totalTime` of `hours`, in
minuten, net als bij een dienst), dan gebruiken we die. Een totaal voor
een reeks verdelen we over de dagen naar rato van de telling hieronder.
Ontbreken de uren, dan telt een hele dag de ingeroosterde uren.

MyManus publiceert het rooster per week. Is het weekrooster opgehaald en
staat er minstens één dienst in, dan is die week bekend. Een dag zonder
dienst is dan vrij en telt als nul, ook als het verlof maar een deel van
de dag is. Zo krijgt een parttimer geen uren op dagen waarop niet gewerkt
wordt. Een dienst die alleen uit de lijst met komende diensten komt, telt
zelf wel mee, maar maakt de rest van die week niet bekend. Weken die vóór
1.11.0 al in de gegevensmap stonden, gelden als bekend.

Een week zonder enige dienst kan nog niet gepubliceerd zijn. Dat ziet er
hetzelfde uit als een week waarin de verlofdiensten van het rooster
gingen, dus schatten we. Op een weekdag die buiten het verlof wél op het
rooster staat, is dat het aandeel van de contracturen: bij vier gewone
dagen een kwart, zodat een hele week ongeveer de weekuren is. Is er geen
patroon, dan maandag tot en met vrijdag een vijfde; het weekend niet.

Een deel van de dag is het stuk van de dienst dat binnen de kloktijden
valt, pauze naar rato. In een onbekende week is het de klokduur, niet
meer dan de schatting van die dag.

Verlof met kloktijden over meer dagen is één doorlopende periode. De
eerste dag telt vanaf de begintijd, de laatste dag tot de eindtijd, en de
dagen ertussen zijn hele verlofdagen. Verlof van 10 oktober 18:00 tot
12 oktober 12:00 met diensten van 09:00 tot 18:00 kost dus niets op de
10e, de hele dienst op de 11e en het stuk van 09:00 tot 12:00 op de 12e.
De titel noemt de dag bij de tijd: `Vrij van 10 okt 18:00 tot 12 okt 12:00`.

Overlappen twee verlofregels, dan telt die tijd één keer. Goedgekeurd
verlof gaat voor een aanvraag, en daarna gaan uren uit MyManus voor onze
eigen telling. Een regel die daardoor op nul uitkomt, staat niet in de
lijst. Twee losse stukken op één dag tellen allebei; zijn ze geschat, dan
samen niet meer dan de schatting van die dag.

Zijn de uren **geschat**, of **deels geschat** omdat een reeks deels in een
week valt die nog niet bekend is, dan staat dat bij de regel.

"Volgens MyManus" is het saldo dat MyManus zelf meestuurt. Dat is een ander
getal en telt niet mee in dit saldo.

## De schermen

- **Maand** is je rooster als kalender. Koraal is een vroege dienst, paars
  een dienst die vanaf 12 uur begint. Verlof, een feestdag en ziek zijn
  licht, aangevraagd verlof heeft alleen een rand. Tik op een dag voor de
  tijden, de pauze en de afdeling. Daaronder staan de uren, het plus/min en
  het netto van die maand.
- **Saldo** is je plus/min en je verlofsaldo, met de optelsom erachter. Tik
  op een maand om te zien hoe die is opgebouwd.
- **Loon** is het netto van een maand en wat erbij en eraf gaat.

Instellingen zit achter het knopje rechtsboven.

## Hoe een maand telt

Elke maand is **gepland/geschat** zolang er nog geen afgesloten periode voor is,
en **definitief** zodra die er is. Bij een definitieve maand komen de uren en de
toeslag uit MyManus. Bij een geplande maand telt de app ze uit het rooster,
volgens de cao Doe-het-zelfbranche (artikel 8.2.1): 50% maandag tot en met
zaterdag van 0:00 tot 6:00, 50% maandag tot en met vrijdag van 21:00 tot
24:00, 50% van zaterdag 18:00 tot en met zondag, en 100% op een feestdag.
De feestdag vervangt de 50%. Feestdagen worden uitgerekend, inclusief
Pasen. Koningsdag schuift naar 26 april als 27 april een zondag is.
Bevrijdingsdag telt alleen in een lustrumjaar. Die regels staan bij
Instellingen.

Het contract per maand is de weekuren × 52/12. Dertig uur per week is daarmee
130 uur, niet dertig keer het aantal dagen gedeeld door zeven. Verlof telt
één keer. MyManus laat een verlofdienst op het rooster staan; die uren
zitten al in het roostertotaal. Is het rooster van een week binnen, dan is
een verlofdag zonder dienst een dag waarop niet gewerkt wordt, geen extra
uren. Dat geldt ook bij een parttime rooster van bijvoorbeeld vier dagen.

In een week zonder rooster telt goedgekeurd verlof zoals op het tabblad
Verlof: de uren van MyManus als die erbij staan, en anders een schatting
waarmee een hele week vrij ongeveer de contracturen is. Verlof dat maar een
deel van de dag is, telt niet als hele vrije dag. Een open aanvraag telt
nog niet mee.

### Plus/min en verlof zijn twee potjes

- **Plus/min** is gewerkt plus verlof, min je contract. Verlof telt als
  gewerkt. Verlof opnemen maakt dus geen minuren.
- **Verlofsaldo** is opgebouwd min opgenomen. Neem je meer op dan je hebt
  opgebouwd, dan staat dit potje in de min.

Ze staan onder elkaar op het scherm Saldo, op dezelfde schaal. Daar staat ook de optelsom: gewerkt, verlof, toeslag en contract. Een
afgesloten maand volgt het plus/min van MyManus. Wijkt dat af van de
optelsom, dan staat er een regel "Verschil met MyManus". Is MyManus lager in
een periode met verlof, dan telt een deel van dat verlof daar misschien niet
als gewerkt; vraag dat na bij je werkgever.

Is het rooster van een maand maar half binnen, dan telt die maand tot en met
de laatste bekende week, ook het contract. Verlof daarna telt nog niet mee.

Diensten die MyManus als niet aanwezig, als verlof of als ziek markeert,
houden hun uren waar dat hoort, maar krijgen geen toeslag. Dat geldt
voor elk contract, ook zonder vast maandloon. Dat leest de app uit
`isPresence` en de uurcode van het rooster. Tot die velden opnieuw zijn
opgehaald, geldt een hele verlofdag uit het verlofboek als terugval, ook
op zaterdag en zondag. Een uurcode zoals Ziek zonder aanwezigheidsveld
krijgt ook geen toeslag. Een dienst met uurcode P (Productief) is altijd
werk, ook als MyManus daar "niet aanwezig" bij zet. Een feestdag met "Niet aanwezig" heeft vaak
geen verlofregel: zonder het aanwezigheidsveld kan die toeslag dan nog
even blijven staan. Twee verlofrecords voor dezelfde dagen tellen die
dagen één keer.

Bij vast maandloon is het loon van de maand alleen de contracturen maal
het uurloon. Plus- en minuren gaan naar het urensaldo, niet naar de
strook. Pensioen, loonheffing, WGA en vakantiegeld volgen dat vaste loon.
Alleen de maanden van zo'n periode tellen mee, en een maand die
halverwege ingaat naar rato van de dagen. Alleen bij vast maandloon
gebruikt een afgesloten maand voor plus/min het veld
`plusMinusGained` als dat er is. Andere contracten houden plus/min als
uren plus verlof min het contract. Dat MyManus-cijfer is niet altijd
gerealiseerde uren min het contract: MyManus kan andere uurcodes meenemen.
Het verlof dat MyManus afboekt zit al in de gerealiseerde uren.
`vacationUsed` zegt welk deel dat is, en telt dus niet nog eens mee. Staat de toeslag op omzetten in tijd
bij vast maandloon, dan telt `compensationGained` mee in plus/min en in
het saldo, voor afgesloten én geplande maanden. Bij een ander contract
blijft plus/min zonder die toeslag. Het lopende saldo van MyManus is
begin + plus/min + compensatie. Onze telling begint in januari op nul;
het saldo van MyManus kan een ander begin hebben, bijvoorbeeld uit het
jaar ervoor. Daarom kan "Saldo in MyManus" nog van onze telling
verschillen. De lopende maand en wat er nog op het rooster staat, is
gepland. Onder Saldo staat het hele jaar, inclusief wat er al gepland is.
Bij de uitleg daar staat een indicatie: het saldo maal het uurloon. De opgehaalde maanden
blijven in de gegevensmap staan, dus een eerder jaar blijft zichtbaar.

Bruto en netto zijn een schatting. De loonheffing op gewoon loon is de
witte maandtabel van de Belastingdienst, mét loonheffingskorting, in
stappen van € 4,50. Voor een jaar waarvoor de app nog geen tabel heeft,
gebruikt hij de dichtstbijzijnde die hij kent en zegt het scherm "tabellen
van" dat jaar. De tabellen van 2026 en 2027 zitten erin. De franchise en het
maximumloon van het pensioen zijn die van 2026. Het netto heet een schatting omdat het uurloon, de uren en de
premies een benadering van de strook zijn. De heffing zelf is de tabel.

### Wat een maand laat zien

Het scherm toont het loon van de uren die je in die maand hebt gewerkt.
Oktober laat alleen de oktoberuren zien, september alleen die van september.
De loonheffing is de witte maandtabel over dat maandloon, alsof die maand
op zichzelf staat. Twee maanden worden niet bij elkaar opgeteld.

De meegeleverde perioden, die je zelf aanpast:

- **Hulpkracht**, t/m 30 september 2026. Flex, vergeleken met 12 uur per week
  (het contract is 3 tot 12; zet het aantal dat jij wilt aanhouden). All-in:
  het uurloon plus 9,2308% verlofuren plus 8% vakantiegeld daarover. Dat
  vakantiegeld zit in het bruto en het netto van die maand. 9,2308% is
  24 dagen, 182,4 uur op een fulltimejaar van 1976 uur.
- **Parttime verkoopmedewerker**, vanaf 1 oktober 2026. 30 uur per week, vast
  maandloon (130 uur × uurloon). Verlof wordt gewoon doorbetaald. Plus- en
  minuren gaan naar het saldo, niet naar de strook van die maand. Gaat een
  contract midden in de maand in of uit, dan telt het naar rato van de
  dagen. Een afgesloten maand met twee contracten blijft één maandloon op
  het contract van het einde: MyManus splitst die uren niet. 8%
  vakantiegeld bouwt op. Dat staat als reservering op het scherm en telt
  niet mee in het netto. Je ziet wat er nog openstaat tot de mei waarin
  het vrijkomt.

Het uurloon staat bewust leeg. Vul het in bij de hulpkracht; de parttime
periode neemt dat over tot je daar een eigen bedrag neerzet. Of zet bij
Instellingen een cao-loonschaal en een geboortedatum. De schaal stelt dan
het uurloon voor zolang het veld leeg is. Een leeftijdsstap gaat in op de
eerste dag van de maand waarin je jarig bent (cao artikel 7.2.3). Vanaf
1 januari 2027 gelden de nieuwe schaalbedragen. De geboortedatum blijft in de gegevensmap.

### Hoe de bedragen zijn opgebouwd

Voor een all-in maand, in de volgorde van de strook:

- salaris = uren × uurloon, of bij vast maandloon alleen de contracturen × uurloon
- overwerk, als dat aan staat: boven 9 uur op een dag, of boven gemiddeld
  40 uur per week over 4 aaneengesloten weken. De eerste twee van die uren
  zijn 125% van het uurloon, de rest 150%. Het uur zelf zit al in het
  salaris, dus alleen de 25% of 50% komt erbij. Uren tussen het contract en
  die grens blijven op het gewone tarief. Een afgesloten maand heeft dit
  niet apart, omdat MyManus daar één toeslaggetal levert
- uitbetaald verlof = uren × flexpercentage × uurloon, alleen bij all-in
- vakantiegeld = 8% over salaris plus dat verlof, niet over de toeslag en
  niet over het overwerk. Uitbetaald vakantiegeld zit in de maand.
  Opgebouwd vakantiegeld is een reservering. De tabel bijzondere
  beloningen schat de loonheffing bij uitbetaling, op het jaarloon van die
  maand maal twaalf, en rondt af in het voordeel van de werknemer. Dat
  bedrag gaat niet van het netto af
- pensioen = werknemersdeel 6,1875% over het brutoloon ná de eigen premie.
  De grondslag is het sv-loon min de franchise, en minimaal nul. De
  franchise van € 18.680 per jaar gaat naar rato van de uren tegenover een
  fulltime maand van 38 × 52/12 uur. Fulltime is dat € 1.556,67 per maand.
  Het pensioengevend loon stopt bij € 79.409 per jaar
- loonheffing over het sv-loon van deze gewerkte maand, volgens de witte
  maandtabel. Opgebouwd vakantiegeld hoort daar niet bij. Op de strook
  heet dat loon het loon voor de loonheffing
- WGA-premie = sv-loon × het percentage, afgerond op centen. Dat is
  dezelfde grondslag als de loonheffing. Standaard 0,808%. De werkgever
  verhaalt de premie voor het WGA-hiaat op de werknemer, dus het bedrag
  gaat ná de loonheffing van het netto af. Het percentage stel je per
  contractperiode in, bij Instellingen onder **WGA-premie werknemer (%)**,
  zodat een ander jaar een ander tarief kan hebben. Bij 0% blijft de regel
  van het scherm af. Een periode die nog op de oude standaard 0 stond,
  krijgt eenmalig 0,808%

Bij een definitieve maand komt de toeslag uit `compensationGained`: dat zijn
de toeslagminuten zelf. 300 minuten bij 50% is 5 uur toeslag, oftewel
10 bijzondere uren. De app rekent minuten / 60 en rondt pas op het eind af,
zodat 562,5 minuten 9:22 uur toeslag is over 18:45 uur, niet 18,76.

Met het vinkje **Toeslag omzetten in tijd** bij een contractperiode komt de
toeslag niet in het salaris; zonder vinkje wordt hij uitbetaald en telt hij
mee in het bruto. MyManus zet hem bij omzetten als tijd over naar het
plus/min-saldo (Compensatie: opgebouwd, overgezet, betalen 0:00). Op het
scherm Loon staat hij daarom in uren, in uu:mm zoals MyManus. Hij telt
niet mee in het bruto, het pensioen of het netto. Alleen bij vast
maandloon gaan die uren naar het plus/min. Bij een ander contract blijft plus/min uren plus verlof min
het contract.

## Bronnen

De standaardbedragen komen uit openbare stukken. Je kunt ze in Instellingen
aanpassen.

- [Cao Doe-het-zelfbranche, 1 juli 2026 tot en met 30 juni 2027](https://www.fnv.nl/getmedia/5ab70fbb-60c4-4009-b7a8-b45529f19094/1040-doe-het-zelfbranche-cao-01-07-2026-tm-30-06-2027-v11082026.pdf)
- [Wettelijk minimumloon per 1 januari 2027](https://www.rijksoverheid.nl/themas/werk/minimumloon/bedragen-minimumloon/bedragen-minimumloon-2027)
- [Pensioenfonds Detailhandel, premieoverzicht 2026](https://pensioenfondsdetailhandel.nl/content/Publicaties/Rekenvoorbeelden/Premieoverzicht-2026.pdf)
- [Belastingdienst, witte maandtabel 2026](https://download.belastingdienst.nl/belastingdienst/dl/rekenhulpen/loonheffing/2026/v01/pdf/wit_mnd_nl_std_20260101.pdf)
- [Belastingdienst, tabel bijzondere beloningen 2026](https://download.belastingdienst.nl/belastingdienst/dl/rekenhulpen/loonheffing/2026/v01/pdf/wit_bb_nl_std_20260101.pdf)

## Gedeelde iCloud-agenda

De add-on zet je diensten in een agenda die je al hebt, ook als je die met
je gezin deelt.

De add-on wijzigt alleen afspraken die hij zelf heeft gezet. Afspraken van
anderen blijven staan. Afspraken van een ouder script ook: die haal je zelf
weg in de agenda-app.

1. Ga op je iPhone of computer naar [account.apple.com](https://account.apple.com)
   en log in.
2. Open **Inloggen en beveiliging** en kies **App-specifieke wachtwoorden**.
   Maak een wachtwoord, bijvoorbeeld met de naam Rooster. Apple laat het
   één keer zien. Het gewone wachtwoord van je Apple-id werkt hier niet.
3. In de add-on, bij Instellingen: vul het e-mailadres van je Apple-id en dat
   app-wachtwoord in. Zet **Diensten naar deze agenda schrijven** aan en sla op.
4. Tik op **Agenda's ophalen** en kies de gedeelde agenda op naam.
5. Tik op **Nu vernieuwen**. De diensten van ongeveer twee maanden terug tot
   vijf weken vooruit komen in die agenda. Haal je die afspraken daarna
   zelf weg, dan zet de volgende keer ophalen ze terug. De app kijkt daarvoor
   naar wat er nú in de agenda staat, niet naar een eerdere lijst. De balk
   zegt hoeveel afspraken er in het rooster horen, hoeveel er van deze app
   in de agenda stonden, en hoeveel er nieuw, bijgewerkt of weg zijn.
   Blijft de agenda leeg, tik dan bij Instellingen
   op **Agenda opnieuw vullen**. Een dienst heet bijvoorbeeld
   `17:00 - Bouwmarkt Voorbeeld`: de eindtijd en de winkelnaam. In de notitie
   staan de winkel met winkelcode, de afdeling als `07 - Verkoop`, de
   gewerkte tijd (`6u15m`) en de pauze (`0u45m`). Onderaan staat
   `[AUTO-ADDED]`. Een hele dag verlof is een dag zonder tijd, getiteld
   `Verlof - Bouwmarkt Voorbeeld`. De winkelnaam komt uit MyManus. De
   dienst die die dag was ingepland, staat er dan niet meer. Een feestdag
   waarop MyManus je als niet aanwezig markeert, bijvoorbeeld 1 januari,
   komt op dezelfde manier in de agenda. Werk je die feestdag wél, dan
   blijft het een gewone dienst. Verlof voor een deel van de dag begint
   op de starttijd. De titel noemt de eindtijd, bijvoorbeeld `18:00 - verlof`
   bij verlof van 13:00 tot 18:00.
   Daarnaast staat de tijd die je die dag nog werkt. Valt dat verlof
   buiten de dienst, dan blijft de dienst staan en komt er geen extra
   werkafspraak bij. Verlof met een tijd over meer dagen is één doorlopende
   periode, van de begindatum met begintijd tot de einddatum met eindtijd.
   De dagen ertussen zijn hele vrije dagen; de eerste en de laatste dag
   hebben een verlofafspraak met een tijd. Die van de eerste dag loopt tot
   middernacht en heet `00:00 - verlof`. Verlof op één dag tot het eind van
   de dag houdt de eindtijd van MyManus, 23:59. Is de begin- en eindtijd op
   één dag hetzelfde, dan heeft het verlof geen duur: het komt niet in de
   agenda en de dienst blijft staan. Verlof van 02:00 tot 04:00 op de
   begindatum van een nachtdienst telt voor het stuk na middernacht, tenzij
   het op die datum zelf al een dienst raakt. In de notitie van het verlof staan je eigen tekst,
   de memo en de soort, en onderaan `[AUTO-ADDED]`. Een aanvraag die nog
   openstaat krijgt `(aangevraagd)` voor de titel en laat de dienst staan.
   Een afgewezen aanvraag komt niet in de agenda.
6. Heb je nog een automatisering die dezelfde diensten in de agenda zet, zet
   die dan uit. Anders komen ze er dubbel in. Oude afspraken van dat script
   laat deze add-on staan.

Bij de iCloud-agenda stel je in hoeveel uur van tevoren de herinnering gaat.
Standaard twee uur. 0 zet hem uit.

Het app-wachtwoord staat in `/data/icloud.json` in de gegevensmap van de
add-on, niet in deze repository, en het bestand is alleen voor de add-on
leesbaar. Het komt niet in het log. Een back-up van Home Assistant neemt
`/data` mee, dus ook dit wachtwoord, tot je op **iCloud ontkoppelen** tikt.
Dat haalt het Apple-id en het app-wachtwoord weg. Het kenmerk waarmee de
app zijn eigen afspraken herkent, blijft staan, zodat een volgende keer
geen tweede reeks ontstaat.

Een dienst die uit het rooster verdwijnt, verdwijnt ook uit de agenda, maar
alleen binnen die periode en alleen als de afspraak van deze add-on is.
Buiten die periode laat de app bestaande afspraken staan. Schuift alleen
de tijd, dan wordt dezelfde afspraak bijgewerkt.

Kies je een andere agenda, dan biedt de app aan om de afspraken van deze
app in de vorige agenda weg te halen. Eerst een lijst, daarna bevestigen.
Afspraken van anderen blijven staan. Per keer hooguit 200; het scherm noemt
het totaal als het er meer zijn.

## Eerste gebruik

1. Start de add-on en open hem via de zijbalk.
2. Controleer bij Instellingen of het inloggen er staat, en tik op **Nu vernieuwen**.
3. Vul het uurloon van de hulpkracht in. De periode erna neemt het over tot je
   het vervangt.
4. Loop de twee contractperioden na: uren per week, all-in, vakantiegeld,
   pensioenpercentage en franchise, en de toeslagregels.
5. Zet bij Instellingen de gedeelde iCloud-agenda aan als de diensten in een
   agenda moeten die je al hebt.

Na een update: stop de add-on en start hem opnieuw. Alleen opslaan is niet
genoeg, anders blijft de vorige versie draaien.
