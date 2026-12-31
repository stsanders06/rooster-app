"""Van opgeslagen diensten naar wat het maandscherm laat zien.

Elke maand toont het loon van de uren die in díe maand zijn gewerkt.
De loonheffing hoort bij die maand alleen. Opgebouwd vakantiegeld blijft
een reservering en telt niet mee in het netto.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from datums import (
    dagen_in_maand,
    maand_uit_periodenaam,
    maandnaam,
    minuten_naar_klok,
    verschuif_maand,
    WEEKDAGEN,
)
from salaris import (
    Deel,
    deel_uit_uren,
    mei_waarin_vakantiegeld_valt,
    overwerk_uit_diensten,
    periode_op,
    periode_uit_dict,
    rond_uren,
    toeslag_specificatie,
    uurloon_voor_dag,
    voeg_toeslagen_samen,
)
from urensaldo import jaarsaldo


def perioden_uit_rijen(rijen: list[dict]):
    return [periode_uit_dict(rij) for rij in rijen]


def _minuten_naar_uren(minuten) -> Decimal:
    return rond_uren(Decimal(str(minuten)) / Decimal(60))


def samenvatting_voor(jaar: int, maand: int, samenvattingen: list[dict]) -> dict | None:
    kandidaten = []
    for samenvatting in samenvattingen:
        if maand_uit_periodenaam(samenvatting.get("naam"), samenvatting.get("van"), samenvatting.get("tot")) == (jaar, maand):
            kandidaten.append(samenvatting)
    if not kandidaten:
        return None
    # Meerdere antwoorden voor dezelfde maand: de laatste periode-id is het
    # nieuwste overzicht dat we hebben zien langskomen.
    return max(kandidaten, key=lambda s: s.get("periode_id") or 0)


def _tekst_van_dienst(dienst: dict) -> str:
    return " ".join([
        str(dienst.get("uurcode") or ""),
        str(dienst.get("uurcode_naam") or ""),
        str(dienst.get("afdeling") or ""),
    ]).lower()


def dienst_is_verlof(dienst: dict) -> bool:
    tekst = _tekst_van_dienst(dienst)
    return any(
        stuk in tekst
        for stuk in ("verlof", "vakant", "vacation", "leave", "ziek", "sick")
    )


def dienst_is_afwezig(dienst: dict) -> bool:
    aanwezig = dienst.get("aanwezig")
    return aanwezig is False or aanwezig == 0


def _hele_verlofdag(verloven: list[dict], dag: date) -> bool:
    """Een goedgekeurde hele verlofdag, ook in het weekend.

    Een zaterdag- of zondagdienst op zo'n dag is ook verlof. De oude
    terugval sloeg het weekend over, en dan kreeg die dienst nog toeslag.
    """
    for verlof in verloven:
        if verlof.get("gedeeltelijk") or verlof.get("aangevraagd"):
            continue
        if verlof["van"] <= dag <= verlof["tot"]:
            return True
    return False


def dienst_krijgt_geen_toeslag(dienst: dict, verloven: list[dict] | None = None) -> bool:
    """Afwezig of verlof: de uren kunnen meetellen, de toeslag niet.

    MyManus zet isPresence en de uurcode op de dienst. Ontbreken die velden
    nog, bijvoorbeeld tot de volgende sync, dan geldt een hele verlofdag
    uit het verlofboek als terugval. Een feestdag met 'Niet aanwezig' heeft
    geen verlofregel; zonder het aanwezigheidsveld blijft die toeslag dan
    staan tot het rooster opnieuw is opgehaald.
    """
    if dienst_is_afwezig(dienst) or dienst_is_verlof(dienst):
        return True
    if dienst.get("aanwezig") is None and verloven and _hele_verlofdag(verloven, dienst["datum"]):
        return True
    return False


def dienst_telt_voor_overwerk(dienst: dict, verloven: list[dict] | None = None) -> bool:
    return not dienst_krijgt_geen_toeslag(dienst, verloven)


def _dagen_met_dienst(diensten: list[dict]) -> set[date]:
    return {dienst["datum"] for dienst in diensten}


def _reeks_heeft_dienst(verlof: dict, bezet: set[date]) -> bool:
    dag = verlof["van"]
    while dag <= verlof["tot"]:
        if dag in bezet:
            return True
        dag += timedelta(days=1)
    return False


def _gewone_weekdagen(diensten: list[dict], verloven: list[dict]) -> set[int]:
    """Weekdagen waarop buiten het verlof een dienst staat.

    Een parttimer werkt geen vijf dagen. Een lege dag in een verlof
    zonder rooster telt alleen mee als die weekdag elders wél gewerkt
    wordt. Is er geen rooster om dat van af te leiden, dan liever geen
    uren verzinnen.
    """
    vrij = set()
    for verlof in verloven:
        if verlof.get("gedeeltelijk") or verlof.get("aangevraagd"):
            continue
        dag = verlof["van"]
        while dag <= verlof["tot"]:
            vrij.add(dag)
            dag += timedelta(days=1)
    return {dienst["datum"].weekday() for dienst in diensten if dienst["datum"] not in vrij}


def _geboekte_uren(verlof: dict) -> Decimal | None:
    minuten = verlof.get("uren_minuten")
    if minuten in (None, ""):
        return None
    try:
        totaal = Decimal(str(minuten)) / Decimal(60)
    except (ArithmeticError, ValueError):
        return None
    if totaal < 0:
        return None
    return totaal


def _dagen_van_reeks(verlof: dict) -> list[date]:
    dagen = []
    dag = verlof["van"]
    while dag <= verlof["tot"]:
        dagen.append(dag)
        dag += timedelta(days=1)
    return dagen


def verlofuren_in_maand(
    verloven: list[dict],
    jaar: int,
    maand: int,
    periode,
    diensten: list[dict] | None = None,
    alleen_dagen: set[date] | None = None,
) -> Decimal:
    """Verlof telt één keer.

    Staat er in de verlofreeks ook maar één dienst, dan zijn die diensten
    de hele telling. Lege dagen in die reeks zijn dagen waarop niet
    gewerkt wordt, geen extra uren. Alleen een reeks zonder enige dienst
    krijgt een terugval: de geboekte uren als MyManus ze meestuurt,
    anders een vijfde van de weekuren op een weekdag die buiten het
    verlof wél op het rooster staat. Zonder zo'n roosterpatroon komen er
    geen uren bij. Een deeltijdverlof en een open aanvraag tellen hier
    niet als hele vrije dag.
    """
    if periode.uren_per_week <= 0:
        return Decimal(0)
    diensten = diensten or []
    bezet = _dagen_met_dienst(diensten)
    gewone = _gewone_weekdagen(diensten, verloven)
    eerste = date(jaar, maand, 1)
    laatste = date(jaar, maand, dagen_in_maand(jaar, maand))
    uren = Decimal(0)
    # Een dag telt hoogstens één keer, ook als twee verlofrecords
    # dezelfde dagen of een overlap hebben.
    gezien: set[date] = set()
    for verlof in verloven:
        if verlof.get("gedeeltelijk") or verlof.get("aangevraagd"):
            continue
        if _reeks_heeft_dienst(verlof, bezet):
            continue
        dagen = [
            dag for dag in _dagen_van_reeks(verlof)
            if eerste <= dag <= laatste
            and periode.dekt(dag)
            and dag not in gezien
            and (alleen_dagen is None or dag in alleen_dagen)
        ]
        if not dagen:
            continue
        geboekt = _geboekte_uren(verlof)
        if geboekt is not None:
            alle = _dagen_van_reeks(verlof)
            if alle:
                uren += geboekt * Decimal(len(dagen)) / Decimal(len(alle))
            gezien.update(dagen)
            continue
        if not gewone:
            continue
        per_dag = periode.uren_per_week / Decimal(5)
        for dag in dagen:
            if dag.weekday() in gewone:
                uren += per_dag
                gezien.add(dag)
    return rond_uren(uren)


def ontdubbel_diensten(diensten: list[dict]) -> list[dict]:
    """Zelfde dag en dezelfde begin- en eindtijd is één dienst.

    Tot 1.3.0 was de sleutel datum, tijden en afdeling. Sindsdien is het
    datum plus het id uit MyManus. Het weekrooster en de komende diensten
    geven niet altijd hetzelfde id. Twee rijen met dezelfde kloktijd zijn
    dan één dienst. De uren, de dagen en het overwerk tellen hem één keer.
    """
    gekozen: dict[tuple, dict] = {}
    for dienst in diensten:
        sleutel = (dienst["datum"], int(dienst["start_minuten"]), int(dienst["eind_minuten"]))
        huidig = gekozen.get(sleutel)
        if huidig is None or _dienst_wint(dienst, huidig):
            gekozen[sleutel] = dienst
    return sorted(gekozen.values(), key=lambda dienst: (dienst["datum"], int(dienst["start_minuten"])))


def _soort_sleutel(uniek: str) -> int:
    tekst = uniek or ""
    if "-id-" in tekst:
        return 2
    if "-nr-" in tekst:
        return 1
    return 0


def _dienst_wint(nieuw: dict, oud: dict) -> bool:
    # Bij een gelijke sleutel wint de latere in de lijst: die is net opgehaald.
    return _soort_sleutel(nieuw.get("uniek") or "") >= _soort_sleutel(oud.get("uniek") or "")


def _loon_op_dag(perioden, periode, dag, geboortedatum, loonschaal):
    loon, _bron = uurloon_voor_dag(perioden, periode, dag, geboortedatum, loonschaal)
    return loon


def _tariefstukken(jaar, maand, periode, perioden, geboortedatum, loonschaal) -> list[dict]:
    """Aaneengesloten dagen van dit contract met hetzelfde uurloon."""
    stukken: list[dict] = []
    for nummer in range(1, dagen_in_maand(jaar, maand) + 1):
        dag = date(jaar, maand, nummer)
        if not periode.dekt(dag) or periode_op(perioden, dag) is not periode:
            continue
        loon = _loon_op_dag(perioden, periode, dag, geboortedatum, loonschaal)
        if stukken and stukken[-1]["uurloon"] == loon and stukken[-1]["tot"] == dag - timedelta(days=1):
            stukken[-1]["tot"] = dag
            stukken[-1]["dagen"] += 1
            stukken[-1]["dagen_set"].add(dag)
            continue
        stukken.append({
            "vanaf": dag,
            "tot": dag,
            "uurloon": loon,
            "dagen": 1,
            "dagen_set": {dag},
            "uren": Decimal(0),
            "verlof_uren": Decimal(0),
            "toeslagen": [],
            "overwerk_uren": (Decimal(0), Decimal(0)),
        })
    return stukken


def _uren_per_dag(diensten: list[dict]) -> dict[date, int]:
    per_dag: dict[date, int] = {}
    for dienst in diensten:
        per_dag[dienst["datum"]] = per_dag.get(dienst["datum"], 0) + int(dienst["totaal_minuten"])
    return per_dag


def _verdeel_naar_gewicht(totaal: Decimal, gewichten: list[Decimal]) -> list[Decimal]:
    """Verdeel een maandtotaal. Het laatste stuk krijgt het afrondingsverschil."""
    if not gewichten:
        return []
    som = sum(gewichten, Decimal(0))
    if som <= 0:
        gelijk = [Decimal(1)] * len(gewichten)
        return _verdeel_naar_gewicht(totaal, gelijk)
    uit = []
    rest = totaal
    for index, gewicht in enumerate(gewichten):
        if index == len(gewichten) - 1:
            uit.append(rond_uren(rest))
            break
        deel = rond_uren(totaal * gewicht / som)
        uit.append(deel)
        rest -= deel
    return uit


def _stukken_met_uren(
    stukken: list[dict],
    diensten: list[dict],
    verloven: list[dict],
    periode,
    *,
    uren_totaal: Decimal | None = None,
    verlof_totaal: Decimal | None = None,
    toeslag_totaal: list[tuple[Decimal, Decimal]] | None = None,
) -> list[dict]:
    uren_dag = _uren_per_dag(diensten)
    rooster_uren = []
    for stuk in stukken:
        minuten = sum(uren_dag.get(dag, 0) for dag in stuk["dagen_set"])
        stuk["uren"] = _minuten_naar_uren(minuten)
        stuk["verlof_uren"] = _verlofuren_op_dagen(verloven, stuk["dagen_set"], periode, diensten)
        groepen = [
            toeslag_specificatie(
                dienst["datum"],
                dienst["start_minuten"],
                dienst["eind_minuten"],
                dienst.get("pauzes") or [],
                periode,
            )
            for dienst in diensten
            if dienst["datum"] in stuk["dagen_set"] and not dienst_krijgt_geen_toeslag(dienst, verloven)
        ]
        stuk["toeslagen"] = voeg_toeslagen_samen(groepen)
        rooster_uren.append(stuk["uren"])
    if uren_totaal is not None:
        gewicht = rooster_uren if sum(rooster_uren, Decimal(0)) > 0 else [
            Decimal(stuk["dagen"]) for stuk in stukken
        ]
        verdeeld = _verdeel_naar_gewicht(uren_totaal, gewicht)
        for stuk, uren in zip(stukken, verdeeld):
            stuk["uren"] = uren
    if verlof_totaal is not None:
        gewicht = [stuk["verlof_uren"] for stuk in stukken]
        if sum(gewicht, Decimal(0)) <= 0:
            gewicht = [Decimal(stuk["dagen"]) for stuk in stukken]
        for stuk, uren in zip(stukken, _verdeel_naar_gewicht(verlof_totaal, gewicht)):
            stuk["verlof_uren"] = uren
    if toeslag_totaal is not None:
        gewicht = [stuk["uren"] for stuk in stukken]
        uren_toeslag = toeslag_totaal[0][0] if toeslag_totaal else Decimal(0)
        percentage = toeslag_totaal[0][1] if toeslag_totaal else Decimal(0)
        verdeeld = _verdeel_naar_gewicht(uren_toeslag, gewicht)
        for stuk, uren in zip(stukken, verdeeld):
            stuk["toeslagen"] = [(uren, percentage)] if uren > 0 else []
    return stukken


def _verlofuren_op_dagen(
    verloven: list[dict],
    dagen: set[date],
    periode,
    diensten: list[dict] | None = None,
) -> Decimal:
    if not dagen:
        return Decimal(0)
    maand = next(iter(dagen))
    # Alle diensten, niet alleen dit tariefstuk: een dienst elders in
    # dezelfde verlofreeks betekent dat de reeks al op het rooster staat.
    return verlofuren_in_maand(
        verloven,
        maand.year,
        maand.month,
        periode,
        diensten or [],
        alleen_dagen=dagen,
    )


def _gemengd(stukken: list[dict]) -> bool:
    lonen = {stuk["uurloon"] for stuk in stukken if stuk["uurloon"] is not None}
    return len(stukken) > 1 and len(lonen) > 1


def delen_van_maand(
    jaar: int,
    maand: int,
    diensten: list[dict],
    samenvattingen: list[dict],
    perioden: list,
    verloven: list[dict] | None = None,
    *,
    lege_meenemen: bool = False,
    geboortedatum: date | None = None,
    loonschaal: str = "",
) -> list[Deel]:
    verloven = verloven or []
    diensten = ontdubbel_diensten(diensten)
    van_deze_maand = [d for d in diensten if d["datum"].year == jaar and d["datum"].month == maand]
    samenvatting = samenvatting_voor(jaar, maand, samenvattingen)
    if samenvatting is not None:
        anker = samenvatting.get("tot") or date(jaar, maand, min(15, dagen_in_maand(jaar, maand)))
        periode = periode_op(perioden, anker) or periode_op(perioden, date(jaar, maand, 1))
        if periode is None:
            return []
        # MyManus geeft één totaal voor de hele maand, zonder splitsing per
        # contract. Alleen als er maar één contract was, is een halve maand
        # ook echt een half maandloon. Bij twee contracten blijft het de maand.
        geldend = [
            gevonden for nummer in range(1, dagen_in_maand(jaar, maand) + 1)
            if (gevonden := periode_op(perioden, date(jaar, maand, nummer))) is not None
        ]
        een_contract = bool(geldend) and all(gevonden is periode for gevonden in geldend)
        dagen = len(geldend) if een_contract else dagen_in_maand(jaar, maand)
        # compensationGained is de toeslag zélf, in minuten, niet de uren
        # waarover hij berekend is. Bij 50% is 300 minuten de helft van 10 uur.
        percentage = periode.avond_percentage if periode.avond_percentage > 0 else Decimal(50)
        # Pas op het eind afronden. 562,5 minuten is 9,375 uur; eerst
        # afronden gaf 9,38 en daarmee 18,76 in plaats van 18,75 (18:45).
        minuten = Decimal(str(samenvatting.get("compensatie_minuten") or 0))
        toeslag_uren = rond_uren(minuten / Decimal(60) / (percentage / Decimal(100)))
        toeslagen = [(toeslag_uren, percentage)] if toeslag_uren > 0 else []
        plusmin = samenvatting.get("plusmin_minuten")
        stukken = _tariefstukken(jaar, maand, periode, perioden, geboortedatum, loonschaal)
        loonstukken = None
        if _gemengd(stukken):
            loonstukken = _stukken_met_uren(
                stukken,
                van_deze_maand,
                verloven,
                periode,
                uren_totaal=_minuten_naar_uren(samenvatting.get("gerealiseerd_minuten") or 0),
                verlof_totaal=_minuten_naar_uren(samenvatting.get("verlof_minuten") or 0),
                toeslag_totaal=toeslagen,
            )
        return [
            deel_uit_uren(
                jaar,
                maand,
                _minuten_naar_uren(samenvatting.get("gerealiseerd_minuten") or 0),
                toeslagen,
                periode,
                perioden,
                dagen=dagen,
                gewerkte_dagen=len({d["datum"] for d in van_deze_maand}),
                verlof_uren=_minuten_naar_uren(samenvatting.get("verlof_minuten") or 0),
                definitief=True,
                plusmin_manus=_minuten_naar_uren(plusmin) if plusmin is not None else None,
                geboortedatum=geboortedatum,
                loonschaal=loonschaal,
                loonstukken=loonstukken,
            )
        ]

    emmers: dict[int, dict] = {}
    for nummer in range(1, dagen_in_maand(jaar, maand) + 1):
        dag = date(jaar, maand, nummer)
        periode = periode_op(perioden, dag)
        if periode is None:
            continue
        emmer = emmers.setdefault(id(periode), {"periode": periode, "dagen": 0, "diensten": []})
        emmer["dagen"] += 1
    for dienst in van_deze_maand:
        periode = periode_op(perioden, dienst["datum"])
        if periode is None:
            continue
        emmers.setdefault(id(periode), {"periode": periode, "dagen": 0, "diensten": []})["diensten"].append(dienst)

    delen = []
    for emmer in emmers.values():
        if not emmer["diensten"] and not lege_meenemen:
            continue
        groepen = [
            toeslag_specificatie(
                dienst["datum"],
                dienst["start_minuten"],
                dienst["eind_minuten"],
                dienst.get("pauzes") or [],
                emmer["periode"],
            )
            for dienst in emmer["diensten"]
            if not dienst_krijgt_geen_toeslag(dienst, verloven)
        ]
        totaal = sum(int(dienst["totaal_minuten"]) for dienst in emmer["diensten"])
        # Overwerk kijkt ook naar de weken rond deze maand. Alleen diensten
        # van ditzelfde contract tellen mee; dat filter zit in de functie.
        # Verlof en afwezigheid zijn geen gewerkte uren voor die grens.
        voor_overwerk = [dienst for dienst in diensten if dienst_telt_voor_overwerk(dienst, verloven)]
        stukken = _tariefstukken(jaar, maand, emmer["periode"], perioden, geboortedatum, loonschaal)
        loonstukken = None
        if _gemengd(stukken):
            loonstukken = _stukken_met_uren(
                stukken, emmer["diensten"], verloven, emmer["periode"]
            )
            for stuk in loonstukken:
                stuk["overwerk_uren"] = overwerk_uit_diensten(
                    voor_overwerk, emmer["periode"], jaar, maand, alleen_dagen=stuk["dagen_set"]
                )
            overwerk = (
                rond_uren(sum((stuk["overwerk_uren"][0] for stuk in loonstukken), Decimal(0))),
                rond_uren(sum((stuk["overwerk_uren"][1] for stuk in loonstukken), Decimal(0))),
            )
        else:
            overwerk = overwerk_uit_diensten(voor_overwerk, emmer["periode"], jaar, maand)
        delen.append(
            deel_uit_uren(
                jaar,
                maand,
                _minuten_naar_uren(totaal),
                voeg_toeslagen_samen(groepen),
                emmer["periode"],
                perioden,
                dagen=emmer["dagen"],
                gewerkte_dagen=len({dienst["datum"] for dienst in emmer["diensten"]}),
                verlof_uren=verlofuren_in_maand(
                    verloven, jaar, maand, emmer["periode"], diensten
                ),
                definitief=False,
                overwerk_uren=overwerk,
                geboortedatum=geboortedatum,
                loonschaal=loonschaal,
                loonstukken=loonstukken,
            )
        )
    return delen


def _maanden(diensten, samenvattingen, extra: set[tuple[int, int]]) -> set[tuple[int, int]]:
    maanden = set(extra)
    for dienst in diensten:
        maanden.add((dienst["datum"].year, dienst["datum"].month))
    for samenvatting in samenvattingen:
        gevonden = maand_uit_periodenaam(
            samenvatting.get("naam"), samenvatting.get("van"), samenvatting.get("tot")
        )
        if gevonden:
            maanden.add(gevonden)
    return maanden


def alle_delen(
    diensten,
    samenvattingen,
    perioden,
    middelpunt: tuple[int, int],
    verloven=None,
    *,
    geboortedatum: date | None = None,
    loonschaal: str = "",
) -> list[Deel]:
    # Alle maanden met rooster of een afsluiting, plus de maand op het scherm.
    # De oudere maanden zijn nodig voor de reservering vakantiegeld, niet
    # omdat hun loon bij deze maand hoort.
    maanden = _maanden(diensten, samenvattingen, {middelpunt})
    uit = []
    for jaar, maand in sorted(maanden):
        uit.extend(
            delen_van_maand(
                jaar,
                maand,
                diensten,
                samenvattingen,
                perioden,
                verloven,
                # Ook een contractstuk zonder dienst bouwt vakantiegeld op.
                # Alleen de maand op het scherm meenemen liet de reservering
                # afhangen van welke maand je bekijkt.
                lege_meenemen=True,
                geboortedatum=geboortedatum,
                loonschaal=loonschaal,
            )
        )
    return uit


def vakantiegeld_open(delen: list[Deel], vandaag: date) -> Decimal:
    """Opbouw die nog niet bij een mei hoort die al geweest is.

    Het bedrag is een reservering. Het wordt niet bij het netto van mei
    opgeteld.
    """
    totaal = Decimal(0)
    for deel in delen:
        mei = mei_waarin_vakantiegeld_valt(deel.werk_jaar, deel.werk_maand)
        if mei > (vandaag.year, vandaag.month):
            totaal += deel.vakantiegeld_opbouw
    return _geld(totaal)


def _geld(bedrag: Decimal) -> Decimal:
    from salaris import geld
    return geld(bedrag)


def _badge(werk: list[Deel]) -> tuple[str, str]:
    if werk and all(deel.definitief for deel in werk):
        return "definitief", "definitief"
    if werk and any(deel.definitief for deel in werk):
        return "deels definitief", "gemengd"
    return "gepland/geschat", "geschat"


def bouw_maand(
    jaar: int,
    maand: int,
    diensten: list[dict],
    verloven: list[dict],
    periode_rijen: list[dict],
    samenvattingen: list[dict],
    saldo: dict | None,
    vandaag: date,
    nu_minuten: int,
    *,
    geboortedatum: date | None = None,
    loonschaal: str = "",
) -> dict:
    perioden = perioden_uit_rijen(periode_rijen)
    delen = alle_delen(
        diensten,
        samenvattingen,
        perioden,
        (jaar, maand),
        verloven,
        geboortedatum=geboortedatum,
        loonschaal=loonschaal,
    )
    werk = [deel for deel in delen if (deel.werk_jaar, deel.werk_maand) == (jaar, maand)]
    # De maand op het scherm telt alleen mee in de reservering als hij dat
    # ook doet terwijl je een andere maand bekijkt.
    bekend = _maanden(diensten, samenvattingen, set())
    opbouwdelen = [deel for deel in delen if (deel.werk_jaar, deel.werk_maand) in bekend]
    badge, badge_klasse = _badge(werk)
    vorige = verschuif_maand(jaar, maand, -1)
    volgende = verschuif_maand(jaar, maand, 1)

    def _dienst_kaart(dienst: dict) -> dict:
        return {
            "datum": dienst["datum"],
            "weekdag": WEEKDAGEN[dienst["datum"].weekday()],
            "van": minuten_naar_klok(dienst["start_minuten"]),
            "tot": minuten_naar_klok(dienst["eind_minuten"]),
            "winkel": dienst.get("winkel") or "",
            "afdeling": dienst.get("afdeling") or "",
            "pauze": int(dienst.get("pauze_minuten") or 0),
            "uren": _minuten_naar_uren(dienst.get("totaal_minuten") or 0),
            "vandaag": dienst["datum"] == vandaag,
            "uurcode": dienst.get("uurcode") or "",
            "uurcode_naam": dienst.get("uurcode_naam") or "",
            "afwezig": dienst_is_afwezig(dienst),
            "verlof": dienst_is_verlof(dienst),
        }

    komende = []
    for dienst in diensten:
        if dienst["datum"] < vandaag:
            continue
        if dienst["datum"] == vandaag and dienst["eind_minuten"] <= nu_minuten and dienst["eind_minuten"] >= dienst["start_minuten"]:
            continue
        komende.append(dienst)
    komende.sort(key=lambda d: (d["datum"], d["start_minuten"]))

    vrije = [v for v in verloven if v["tot"] >= vandaag]
    vrije.sort(key=lambda v: v["van"])

    def _verlof_uren(sleutel):
        if not saldo or saldo.get(sleutel) is None:
            return None
        return _minuten_naar_uren(saldo[sleutel])

    return {
        "jaar": jaar,
        "maand": maand,
        "titel": maandnaam(jaar, maand),
        "badge": badge,
        "badge_klasse": badge_klasse,
        "vorige": f"{vorige[0]:04d}-{vorige[1]:02d}",
        "volgende": f"{volgende[0]:04d}-{volgende[1]:02d}",
        "werk": werk,
        "onvolledig": any(deel.onvolledig for deel in werk),
        "diensten": [_dienst_kaart(d) for d in van_maand(diensten, jaar, maand)],
        "eerstvolgende": [_dienst_kaart(d) for d in komende[:4]],
        "verlof_komt": vrije[:3],
        "verlof_nu": _verlof_uren("nu_minuten"),
        "verlof_einde": _verlof_uren("einde_minuten"),
        "vakantiegeld_open": vakantiegeld_open(opbouwdelen, vandaag),
        "heeft_perioden": bool(perioden),
        "saldoregel": jaarsaldo(
            jaar,
            perioden,
            diensten,
            verloven,
            samenvattingen,
            vandaag,
            geboortedatum=geboortedatum,
            loonschaal=loonschaal,
        ).regel_voor(maand),
    }


def van_maand(diensten, jaar, maand):
    return sorted(
        (d for d in diensten if d["datum"].year == jaar and d["datum"].month == maand),
        key=lambda d: (d["datum"], d["start_minuten"]),
    )
