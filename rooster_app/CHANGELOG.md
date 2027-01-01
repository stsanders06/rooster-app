# Changelog

## 1.14.2

- Saldo telt geen afrondingen meer op. Daardoor stond er bij een geplande
  maand soms "Verschil met MyManus +0,01", terwijl er geen verschil was.

## 1.14.1

- In januari krijg je geen rode melding meer over afgesloten periodes van
  het nieuwe jaar. Die zijn er dan nog niet.
- Op een vrije feestdag, een verlofdag of een dag dat je ziek bent, zegt het
  maandscherm dat groot. De dienst die ingepland stond, staat er klein onder.
- Een dienst die MyManus "niet aanwezig" noemt zonder dat het een feestdag,
  ziekte of verlof is, staat weer gewoon in de kalender. Tik erop om te zien
  welke code MyManus eraan geeft.
- Een dienst met uurcode P (Productief) telt altijd als werk, ook voor de
  toeslag, al staat er "niet aanwezig" bij.
- Een hoger loon door je verjaardag geldt vanaf de eerste dag van die maand,
  zoals in de cao staat (artikel 7.2.3). De app rekende vanaf 2027 pas met
  het hogere loon vanaf de verjaardag zelf.
- Je verlofsaldo begint bij de stand van de laatste maand die MyManus heeft
  afgesloten. Verlof dat MyManus van je plus/min aftrok, ging in de app ook
  nog van je verlof af. Zo leek je verder in de min te staan.
- Verlof in een afgesloten maand telt niet meer dubbel bij je uren.

## 1.14.0

- De app heeft een nieuw uiterlijk en een andere opbouw, met drie schermen:
  Maand, Saldo en Loon. Er staat veel minder tekst. Uitleg zit achter
  "Hoe werkt dit?".
- Maand is een kalender. Je ziet in één keer wanneer je vroeg werkt, laat
  werkt of vrij bent. Tik op een dag voor de tijden.
- Saldo toont plus/min en verlof onder elkaar, met een balk rond nul. Je
  ziet meteen welke van de twee in de min staat.
- Loon heeft een eigen scherm: het netto groot, en wat erbij en eraf gaat.
- Verlof staat onder Saldo. Instellingen zit achter het knopje rechtsboven
  en is in delen die je openklapt.

## 1.13.0

- Vanaf januari 2027 rekent de app met de loonheffingstabellen van 2027.
  De pensioenbedragen zijn nog die van 2026.
- Bij een storing in het verlofboek of de verlofaanvragen van MyManus blijft
  je verlof staan zoals het was. Eerst kon het verdwijnen, ook uit de
  agenda.
- Begint of stopt een contract midden in de maand, dan telt het maandloon
  naar rato van de dagen. Eerst telde een contractwissel als twee volle
  maandlonen.
- Het opgebouwde vakantiegeld is in elke maand die je bekijkt hetzelfde
  bedrag. Een maand zonder rooster telde eerst mee zodra je hem opende.
- Kan de huidige week niet worden opgehaald, of een latere week die er al
  stond, dan krijg je daar een melding van.
- Een onmogelijk jaar in het adres geeft geen foutpagina meer.
- Plus/min en verlofsaldo staan bij elkaar, zodat je ziet welk potje in de
  min staat. Onder Saldo zie je de hele optelsom: gewerkt, verlof, toeslag en contract. Telt MyManus een
  afgesloten maand anders, dan staat dat verschil erbij.
- Is het rooster van een maand maar half binnen, dan telt het contract ook
  maar tot die dag. Eerst stond zo'n maand tientallen uren in de min.
- Verlof in een week zonder rooster maakt geen minuren meer. Het telt nu
  hetzelfde als op het tabblad Verlof.

## 1.12.0

- Een hele dag verlof staat in de agenda als dag zonder tijd, met de titel
  `Verlof - Bouwmarkt Voorbeeld`: het woord Verlof en de winkelnaam uit
  MyManus. De dienst die die dag was ingepland, gaat uit de agenda.
- Een feestdag waarop MyManus je als niet aanwezig markeert, bijvoorbeeld
  1 januari, komt op dezelfde manier in de agenda. Werk je die feestdag
  wél, dan blijft het een gewone dienst. Tik na de update op Vernieuwen,
  zodat het rooster de aanwezigheid opnieuw ophaalt.
- Verlof voor een deel van de dag begint op de starttijd. De titel noemt
  de eindtijd, bijvoorbeeld `18:00 - verlof` bij verlof van 13:00 tot
  18:00. Daarnaast staat de tijd die je die dag nog werkt, bijvoorbeeld
  `13:00 - Bouwmarkt Voorbeeld` als je tot 13:00 werkt. Valt het verlof
  buiten de dienst, dan blijft de dienst zoals hij was en komt er geen
  extra werkafspraak bij.
- Verlof met een tijd over meer dagen is één doorlopende periode. Van
  zaterdag 18:00 tot maandag 12:00 is zondag een hele vrije dag, en begint
  je werk maandag om 12:00. De eerste en de laatste dag krijgen een eigen
  verlofafspraak met een tijd. Die van de eerste dag loopt tot middernacht.
- Op het tabblad Verlof en het maandscherm staat bij zulk verlof nu de dag
  bij de tijd: `Vrij van 10 okt 18:00 tot 12 okt 12:00` in plaats van
  `Vrij 18:00-12:00`. Verlof op één dag houdt zijn titel.
- Verlof met dezelfde begin- en eindtijd op één dag heeft geen duur. Het
  komt niet in de agenda en je dienst blijft staan.
- Verlof tijdens een nachtdienst knipt ook het stuk na middernacht.
  Verlof dat over middernacht loopt, eindigt nu de volgende dag. Eerst
  lag het einde vóór het begin.
- Bestaande afspraken van een eerdere sync worden bijgewerkt of weggehaald.
  Er komt geen tweede reeks naast.

## 1.11.0

- Opgenomen verlof op het tabblad Verlof volgt het rooster. Staat het
  rooster van die week er al, dan tellen alleen de diensten die op de
  verlofdagen stonden. Een dag zonder dienst is vrij, ook bij verlof
  vanaf een kloktijd. Een parttimer krijgt daardoor geen extra uren op
  dagen waarop niet gewerkt wordt.
- Is het rooster van een latere week nog niet te zien, dan blijft er een
  schatting. Een hele week vrij komt dan ongeveer op de contracturen.
  Een week zonder enige dienst telt als nog niet bekend: anders zou
  verlof op nul uitkomen als de diensten van het rooster gingen.
- Een week telt pas als bekend als het weekrooster zelf is opgehaald. Een
  losse dienst uit de lijst met komende diensten is niet genoeg. Weken die
  al in de app stonden blijven bekend; je hoeft niet te vernieuwen.
- Overlapt verlof, dan telt die tijd op het tabblad Verlof één keer. Twee
  losse stukken verlof op één dag blijven allebei staan. Goedgekeurd
  verlof gaat voor een aanvraag over dezelfde dagen.
- Verlof met kloktijden over meer dagen telt als één periode: vanaf de
  begintijd op de eerste dag tot de eindtijd op de laatste. De dagen
  ertussen zijn hele verlofdagen. Eerst golden de kloktijden elke dag
  opnieuw.
- Bij het verlof staat nu waar de uren vandaan komen: uit MyManus, uit het
  rooster, geschat of deels geschat. Uren van een dienst heetten eerst ook
  geschat.
- Staan er uren op het verlof uit MyManus, dan blijven die gelden. De
  opbouw van het saldo verandert niet. Het loon en het urensaldo ook niet.

## 1.10.0

- Bij vast maandloon is het loon van de maand alleen het vaste bedrag.
  Uren boven of onder het contract gaan naar het urensaldo, niet meer als
  extra uren op de strook. Pensioen, loonheffing, WGA en vakantiegeld
  volgen dat vaste loon.
- Verlof telt één keer. Staat er in de verlofreeks een dienst, dan tellen
  alleen die diensten. Een lege dag in die week is geen extra uren, ook
  niet als je geen vijf dagen werkt. Alleen een reeks zonder enige dienst
  krijgt een terugval: de geboekte uren, of anders een vijfde van de
  weekuren op een weekdag die je gewoonlijk werkt. Zonder rooster om dat
  van af te leiden komen er geen uren bij.
- Een dienst die MyManus als niet aanwezig, als verlof of als ziek
  markeert, krijgt geen toeslag. Dat geldt voor elk contract, ook zonder
  vast maandloon. De uren blijven meetellen waar dat hoort. Dat geldt
  ook voor een verlofdienst in het weekend. Tik na de update op
  Vernieuwen, zodat het rooster die markering opnieuw ophaalt.
- Verlof telt ook bij een contract zonder vast maandloon één keer. Twee
  verlofrecords voor dezelfde dagen tellen die dagen niet dubbel.
- Alleen bij vast maandloon gaat de toeslag in tijd naar het urensaldo,
  en gebruikt een afgesloten maand het plus/min dat MyManus zelf
  meestuurt. Andere contracten houden plus/min als uren plus verlof min
  het contract. Het saldo van MyManus kan nog verschillen, omdat hun
  lopende saldo niet in januari op nul hoeft te beginnen. Bij een ander
  contract blijft onder het plus/min van MyManus staan dat we dat cijfer
  niet bij ons saldo optellen.

## 1.9.0

- Het cao-uurloon volgt de datum. Tot en met 31 december 2026 blijven de
  bedragen van 1 juli 2026, zodat eerdere maanden hetzelfde uitrekenen.
  Vanaf 1 januari 2027 gelden de nieuwe schaalbedragen. Schaal 2 is dan
  € 13,66 bij 20 jaar en € 15,61 bij 21 jaar.
- Een leeftijdsstap vanaf 2027 gaat in op de verjaardag zelf. Valt die
  midden in de maand, dan rekent die maand met beide tarieven: de dagen
  ervoor op het oude bedrag, de verjaardag en daarna op het nieuwe.
- Een uurloon dat je zelf invult blijft gelden. Laat het veld leeg en kies
  de schaal, dan gaan de nieuwe tarieven vanzelf in.

## 1.8.1

- Of de toeslag wordt uitbetaald of naar je saldo gaat, stel je nu per
  contractperiode in: **Toeslag omzetten in tijd**. Vóór 1 oktober 2026 werd
  hij uitbetaald; daar staat hij weer in het salaris en het bruto. Vanaf het
  vaste maandloon gaat hij naar je saldo. Een bestaande periode met vast
  maandloon krijgt het vinkje vanzelf.

## 1.8.0

- De toeslag staat niet meer in het salaris. Hij wordt omgezet in tijd en
  gaat naar je plus/min-saldo, net als in MyManus (Compensatie: overgezet,
  betalen 0:00). Hij telt dus niet meer mee in bruto, pensioen of netto.
- Bij de uren staat nu de toeslag zelf, in uu:mm zoals MyManus: bijvoorbeeld
  9:22 uur, met wat hij ongeveer waard is. Daaronder in het klein de uren
  met toeslag (18:45 à 50%).
- De uren met toeslag kwamen soms een honderdste te hoog uit (18,76 in plaats
  van 18,75). De minuten worden nu exact omgerekend en pas op het eind
  afgerond.

## 1.7.0

- Rooster draait nu ook los van Home Assistant, als container op een eigen
  Raspberry Pi (docker compose, standaard poort 8100). Zie DOCKER.md.
- Zonder de zijbalk vraagt de app zelf om een wachtwoord. De eerste keer
  kies je dat; na vijf foute pogingen moet je een kwartier wachten.
- De sessiecookie heeft een eigen naam, zodat de facturen-app op dezelfde Pi
  je niet uitlogt.
- In Home Assistant verandert er niets.

## 1.6.0

- Onder Verlof staat het verlofsaldo. Elke kalenderdag vanaf de startdatum
  bouwt een deel van de jaaruren op. Standaard is dat 144 uur per jaar
  vanaf 1 oktober 2026. Een gewoon jaar deelt door 365, een schrikkeljaar
  door 366, zodat een heel jaar precies op dat aantal uitkomt. Vóór de
  startdatum is er geen saldo.
- Het saldo van vandaag is wat er is opgebouwd min het goedgekeurde verlof
  tot vandaag. Een open aanvraag staat apart en gaat nog niet van dat
  getal af. Afgewezen aanvragen tellen niet mee.
- Bij Saldo op datum kies je een datum. Het verwachte saldo is de opbouw
  tot die datum, min goedgekeurd verlof tot dan, min open aanvragen tot
  dan. Een negatief saldo is rood en heet in de min.
- Staan er uren bij het verlof uit MyManus, dan gebruiken we die. Anders
  telt een hele dag de ingeroosterde uren, of zonder dienst een vijfde van
  de contracturen op maandag tot en met vrijdag.
- Het aantal uur per jaar en de startdatum stel je in bij de configuratie
  van de add-on.

## 1.5.0

- Bij een vast maandloon zie je het urensaldo. Dat is het verschil tussen
  de uren die meetellen en de contracturen, opgeteld per kalenderjaar.
  Verlof telt mee als gewerkt. Een nieuw jaar begint weer op nul.
- Op het maandscherm staat het saldo t/m die maand, en een indicatie van
  wat dat maal het uurloon ongeveer is. Uren die nog op het rooster staan,
  zijn als gepland gemarkeerd.
- Een contract dat halverwege de maand ingaat, telt die maand naar rato
  van de dagen.
- Onder Saldo staat het jaar: per maand de contracturen, de gewerkte uren,
  de plus/min en het lopende saldo, en een inschatting tot eind december.
- Stuurt MyManus een eigen saldo mee, dan staat dat erbij als
  "Volgens MyManus". Het wordt niet bij onze telling opgeteld. Het blijft
  in de gegevens van de add-on staan, ook als je later een ander jaar opent.

## 1.4.1

- Afspraken die je in de Agenda-app uit de gedeelde agenda haalt, komen bij
  de volgende keer vernieuwen terug. De app kijkt daarvoor naar de agenda
  zoals die nu is, niet naar een oude lijst. De balk noemt hoeveel
  afspraken er in het rooster horen, hoeveel er van deze app in de agenda
  stonden, en hoeveel er nieuw, bijgewerkt of weg zijn.
- Bij Instellingen staat **Agenda opnieuw vullen**. Die zet de diensten van
  deze app nog een keer in de gekozen agenda, ook als ze er al gelijk
  uitzagen. Afspraken van anderen blijven staan.
- Een week die MyManus nog niet heeft gepubliceerd, geeft geen melding meer.
  Week 46 van 2026 viel nog net in de vijf weken vooruit en was nog leeg;
  dat is geen storing. Een week die midden in het al opgehaalde rooster
  mislukt, noemt de balk de reden.

## 1.4.0

- Oude Scriptable-afspraken opruimen is weg. Die lijst klopte in de praktijk
  niet. Afspraken van het oude script haal je zelf uit de agenda. Afspraken
  van deze app in een vorige agenda kun je nog wel eerst bekijken en daarna
  weghalen.
- De agendalink is weg. Er is geen losse link meer om je rooster op te
  abonneren, en de add-on zet geen poort meer open. Je diensten komen in de
  gedeelde iCloud-agenda. De herinnering stel je daar in.
- De WGA-premie werknemer gaat van het netto af, ná de loonheffing. Het is
  het sv-loon maal het percentage, standaard 0,808%, afgerond op centen.
  Je past het percentage per contractperiode aan bij Instellingen. Een
  periode die nog op 0 stond krijgt eenmalig 0,808%.
- Afspraken die je zelf uit de gedeelde agenda haalt, komen bij de
  volgende keer ophalen terug. De app gaat af op de agenda zoals die nu
  is. Een oude verwijzing naar een weggehaalde afspraak wordt geen fout.
- Verlof dat maar een deel van de dag is, komt in de agenda met een tijd,
  bijvoorbeeld `Vrij vanaf 18:00`. Een hele dag blijft `Vrij`, zonder tijd
  en zonder herinnering. In de notitie staan je eigen tekst, de memo en de
  soort. Een openstaande aanvraag krijgt `(aangevraagd)` ervoor. Een
  afgewezen aanvraag komt niet in de agenda. Een dienst op dezelfde dag
  blijft een eigen afspraak.
- Een dienst telde sinds 1.3.0 soms twee keer mee. De sleutel veranderde,
  en het komende rooster gebruikte een ander id dan het weekrooster. De
  uren van zo'n maand lagen daardoor te hoog, en er verscheen overwerk dat
  er niet hoorde. Bij het starten gaan die dubbele rijen weg. In de
  gedeelde agenda verdwijnt alleen de extra afspraak van deze app.

## 1.3.0

- Diensten en verlof kunnen in een bestaande gedeelde iCloud-agenda gezet
  worden, na elke keer ophalen. Andere afspraken in die agenda blijven
  staan. Je kiest de agenda op naam, met een app-wachtwoord van Apple.
- Een dienst heet nu `17:00 - winkel`: de eindtijd en de winkelnaam. In de
  notitie staan winkelcode, afdeling (`03 - naam`), werktijd en pauze, en
  onderaan `[AUTO-ADDED]`. Twee uur van tevoren een herinnering; dat stel je
  in.
- Een verschoven diensttijd werkt de bestaande afspraak bij.
- iCloud ontkoppelen haalt het Apple-id en het app-wachtwoord weg. Die
  staan in de gegevensmap, en die map zit in een back-up van Home Assistant
  tot je ontkoppelt.
- Wissel je van agenda, dan kun je de afspraken van deze app in de vorige
  agenda eerst bekijken en daarna weghalen.

- Oudere afgesloten maanden worden ook opgehaald. Die bleven op
  gepland/geschat staan, met de uren van het rooster, omdat alleen de
  laatst afgesloten periode binnenkwam. Een maand die al definitief is,
  wordt niet elke keer opnieuw opgehaald.

## 1.2.0

- De standaardregels volgen de cao Doe-het-zelfbranche 2026-2027, het
  premieoverzicht van Pensioenfonds Detailhandel 2026 en de witte
  maandtabel van de Belastingdienst. Je kunt ze bij Instellingen nog
  aanpassen.
- Verlofopbouw bij all-in is 9,2308% per betaald uur. Vakantiegeld blijft
  8% en, als het wordt opgespaard, alleen een reservering op het scherm.
- Toeslag: 50% in de nacht tot 6:00, 50% maandag tot en met vrijdag vanaf
  21:00, 50% van zaterdag 18:00 tot en met zondag, en 100% op feestdagen.
  Een feestdag vervangt de 50%.
- Overwerk boven 9 uur op een dag of gemiddeld 40 uur per week staat aan.
  De eerste twee uur zijn 125%, daarna 150%. Uren tussen je contract en
  die grens blijven op het gewone uurloon. Zet het uit als je contract
  dat anders afspreekt.
- De loonheffing is de witte maandtabel van 2026, niet meer een
  jaarberekening gedeeld door twaalf. Opgespaard vakantiegeld noemt de
  tabel bijzondere beloningen, zonder dat bedrag van het netto af te halen.
- Bij Instellingen kun je een cao-loonschaal kiezen. Met een geboortedatum
  vult de app dan een leeg uurloon. Die datum blijft in de gegevens van de
  add-on. Een uurloon dat je zelf invult gaat voor.
- Onder Instellingen staan de bronnen van de bedragen.
- Op een smalle telefoon blijven de datumvelden in de kaart, met dezelfde
  hoogte als de andere velden. De afstanden tussen kop, veld, hulptekst,
  vinkje en knop zijn gelijk. Onder de balk van Home Assistant staat geen
  extra lege strook meer. Een leeg uurloon heeft een kort invoerveld; de
  uitleg staat eronder.
- In een tweekolomsrij staan de invoervelden op één lijn, ook als een
  label omslaat. Lange labels zijn korter, zoals Flexverlof (%).

## 1.1.0

- Een maand laat zien wat de uren van díe maand opleveren. Oktober toont
  alleen oktober, september alleen september. De geschatte loonheffing en
  het netto horen bij die maand.
- De melding over twee maanden in één uitbetaling is weg, net als de regels
  over in welke maand het loon op de rekening staat.
- Opgebouwd vakantiegeld blijft een reservering op het scherm. Het telt niet
  mee in het netto. Vakantiegeld dat elke maand wordt uitbetaald, zit wél in
  het loon van die maand.
- Bij de contractperioden kun je niet meer kiezen of het loon een maand
  later komt.

## 1.0.0

- Rooster uit MyManus, ongeveer twee maanden terug tot vijf weken vooruit,
  bewaard in de add-on zodat een oude maand blijft staan.
- Maandscherm met uren, toeslag, contract, geschat bruto en netto, en het
  verschil tussen de maand waarin je werkt en de maand waarin het loon komt.
- Twee meegeleverde contractperioden: hulpkracht t/m september 2026 (all-in,
  achteraf, uren × uurloon) en parttime vanaf oktober 2026 (vast maandloon
  van weekuren × 52/12, verlof telt mee als gewerkt, vakantiegeld loopt op
  tot mei). Oktober toont daardoor twee maanden in één uitbetaling. Het
  uurloon vul je zelf in.
- Vakantiegeld in mei wordt belast met de tabel bijzondere beloningen, niet
  met de maandtabel over het hele bedrag.
