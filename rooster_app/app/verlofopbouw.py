"""Verlofsaldo vanaf de startdatum van het contract.

Vóór die datum was het loon all-in: de verlofuren werden uitbetaald en er
is geen saldo. Vanaf de startdatum bouwt elke kalenderdag een deel van de
jaaruren op. Een gewoon jaar deelt door 365, een schrikkeljaar door 366,
zodat een heel jaar precies op het ingestelde aantal uitkomt. De peildatum
zelf telt mee: anders mist 1 januari tot en met 31 december een dag, en
zou verlof op die dag nog niet van het saldo af gaan.

Goedgekeurd verlof is opgenomen. Een aanvraag die nog openstaat blijft
apart en gaat alleen van het verwachte saldo af. Afgewezen aanvragen
zitten niet in deze lijst; de sync laat ze al weg.

Staan er uren op het verlof, dan zijn dat minuten uit MyManus, hetzelfde
als totalTime op een dienst. Eén totaal voor een reeks verdelen we over
de dagen naar rato van de telling hieronder, zodat dagen vóór de
startdatum en ná de peildatum niet meetellen.

Ontbreken de uren, dan geldt de ingeroosterde dienst. Is het weekrooster
van die ISO-week binnen, dan is een lege dag een vrije dag en telt hij als
nul, ook bij deeltijdverlof. Is het weekrooster er niet, dan schatten we:
op een weekdag die buiten het verlof wél gewerkt wordt een gelijk deel van
de contracturen, zodat een hele week ongeveer de weekuren is. Is er geen
patroon, dan maandag tot en met vrijdag een vijfde.

Een deel van de dag is het overlappende stuk van de dienst, pauze naar
rato. Bij een schatting is het de klokduur, niet meer dan de schatting van
die dag. Kloktijden op een reeks zijn één periode, van de begintijd op de
eerste dag tot de eindtijd op de laatste. De dagen ertussen zijn hele
verlofdagen. Zo staat het ook in de agenda.

Heeft MyManus een maand afgesloten, dan begint de telling bij de verlofstand
van die maand. MyManus boekt niet elk verlof af: een deel gaat soms van de
plus- en minuren. Zelf alles vanaf de start tellen trekt die uren dan nog
een keer van het verlof af.

Dezelfde tijd telt één keer, ook als er twee verlofregels voor zijn. Twee
losse stukken op één dag tellen allebei.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from datums import maandag_van
from overzicht import ontdubbel_diensten
from salaris import Periode, periode_op, rond_uren

_HELE_DAG = frozenset(range(24 * 60))
_LAATSTE_MINUUT = 23 * 60 + 59

UIT_MYMANUS = "uit MyManus"
UIT_ROOSTER = "uit het rooster"
GESCHAT = "geschat"
DEELS_GESCHAT = "deels geschat"


@dataclass(frozen=True)
class Verlofregel:
    titel: str
    van: date
    tot: date
    uren: Decimal
    meegeteld: Decimal
    aangevraagd: bool
    herkomst: str


@dataclass(frozen=True)
class Verlofstand:
    peildatum: date
    start: date
    uren_per_jaar: Decimal
    opgebouwd: Decimal
    opgenomen: Decimal
    aangevraagd: Decimal
    openstaand: Decimal
    goedgekeurd_later: Decimal
    saldo: Decimal
    verwacht: Decimal
    regels: tuple[Verlofregel, ...]
    # De stand van MyManus waar de telling begint. Opgebouwd en opgenomen
    # gaan dan over de tijd daarna.
    begin_dag: date | None = None
    begin_uren: Decimal = Decimal(0)


@dataclass(frozen=True)
class _Roosterbeeld:
    """Wat we van het rooster weten: de diensten, de weken en het patroon."""

    per_dag: dict[date, list[dict]]
    bekende_weken: frozenset[date]
    gewone_weekdagen: frozenset[int]


@dataclass(frozen=True)
class _Verdeling:
    van: date
    tot: date
    per_dag: dict[date, Decimal]
    herkomst: str


def opbouw_uren(start: date, peildatum: date, uren_per_jaar: Decimal) -> Decimal:
    """Opgebouwde uren van start tot en met peildatum, nog niet afgerond."""
    if peildatum < start or uren_per_jaar <= 0:
        return Decimal(0)
    totaal = Decimal(0)
    jaar = start.year
    while jaar <= peildatum.year:
        dagen_jaar = 366 if calendar.isleap(jaar) else 365
        eerste = start if jaar == start.year else date(jaar, 1, 1)
        laatste = peildatum if jaar == peildatum.year else date(jaar, 12, 31)
        aantal = (laatste - eerste).days + 1
        totaal += uren_per_jaar * Decimal(aantal) / Decimal(dagen_jaar)
        jaar += 1
    return totaal


def laatste_manus_stand(samenvattingen: list[dict]) -> tuple[date, Decimal] | None:
    """Het einde van de nieuwste afgesloten periode en het verlof op die dag."""
    standen = [
        (samenvatting["tot"], samenvatting["manus_verlof_minuten"])
        for samenvatting in samenvattingen
        if samenvatting.get("tot") and samenvatting.get("manus_verlof_minuten") is not None
    ]
    if not standen:
        return None
    dag, minuten = max(standen)
    return dag, rond_uren(Decimal(str(minuten)) / Decimal(60))


def verlofstand(
    peildatum: date,
    *,
    start: date,
    uren_per_jaar: Decimal,
    verloven: list[dict],
    diensten: list[dict],
    bekende_weken: set[date],
    perioden: list[Periode],
    manus_stand: tuple[date, Decimal] | None = None,
) -> Verlofstand:
    """bekende_weken zijn de maandagen van de weken waarvan het weekrooster
    binnen is. Een dienst alleen zegt dat niet: die kan uit de lijst met
    komende diensten komen, en dan weten we niets over de rest van de week.
    """
    if not isinstance(uren_per_jaar, Decimal):
        uren_per_jaar = Decimal(str(uren_per_jaar))
    if uren_per_jaar < 0:
        uren_per_jaar = Decimal(0)

    # Een stand van vóór de start hoort bij het all-in contract, en een stand
    # van na de peildatum zegt niets over die dag.
    if manus_stand is not None and not start <= manus_stand[0] <= peildatum:
        manus_stand = None
    begin_dag, begin_uren = manus_stand or (None, Decimal(0))

    diensten = ontdubbel_diensten(diensten)
    rooster = roosterbeeld(diensten, verloven, bekende_weken)

    exact_opgenomen = Decimal(0)
    exact_aangevraagd = Decimal(0)
    exact_openstaand = Decimal(0)
    exact_later = Decimal(0)
    regels: list[Verlofregel] = []
    for verlof, verdeling in _verdeel_verlof(verloven, start, perioden, rooster):
        heel = Decimal(0)
        mee = Decimal(0)
        verrekend = Decimal(0)
        for dag, uren_dag in verdeling.per_dag.items():
            heel += uren_dag
            if dag <= peildatum:
                mee += uren_dag
            if begin_dag is not None and dag <= begin_dag:
                verrekend += uren_dag
        aangevraagd = bool(verlof.get("aangevraagd"))
        if aangevraagd:
            exact_aangevraagd += mee
            exact_openstaand += heel
        else:
            exact_opgenomen += mee - verrekend
            exact_later += heel - mee
        uren = rond_uren(heel)
        meegeteld = rond_uren(mee)
        if uren == 0 and meegeteld == 0:
            continue
        regels.append(
            Verlofregel(
                titel=(verlof.get("titel") or "Vrij").strip() or "Vrij",
                van=verdeling.van,
                tot=verdeling.tot,
                uren=uren,
                meegeteld=meegeteld,
                aangevraagd=aangevraagd,
                herkomst=verdeling.herkomst,
            )
        )

    opbouw_start = start if begin_dag is None else begin_dag + timedelta(days=1)
    opgebouwd = rond_uren(opbouw_uren(opbouw_start, peildatum, uren_per_jaar))
    opgenomen = rond_uren(exact_opgenomen)
    aangevraagd = rond_uren(exact_aangevraagd)
    saldo = rond_uren(begin_uren + opgebouwd - opgenomen)
    return Verlofstand(
        peildatum=peildatum,
        start=start,
        uren_per_jaar=uren_per_jaar,
        opgebouwd=opgebouwd,
        opgenomen=opgenomen,
        aangevraagd=aangevraagd,
        openstaand=rond_uren(exact_openstaand),
        goedgekeurd_later=rond_uren(exact_later),
        saldo=saldo,
        verwacht=rond_uren(saldo - aangevraagd),
        regels=tuple(regels),
        begin_dag=begin_dag,
        begin_uren=begin_uren,
    )


def roosterbeeld(diensten: list[dict], verloven: list[dict], bekende_weken: set[date]) -> _Roosterbeeld:
    per_dag: dict[date, list[dict]] = {}
    for dienst in diensten:
        per_dag.setdefault(dienst["datum"], []).append(dienst)
    return _Roosterbeeld(
        per_dag,
        frozenset(bekende_weken),
        frozenset(_gewone_weekdagen(diensten, verloven)),
    )


def uren_per_dag(verloven, perioden, rooster) -> list[dict[date, Decimal]]:
    """Per verlofregel de uren per dag. Het urensaldo telt zo hetzelfde."""
    return [verdeling.per_dag for _verlof, verdeling in _verdeel_verlof(verloven, date.min, perioden, rooster)]


def _gewone_weekdagen(diensten: list[dict], verloven: list[dict]) -> set[int]:
    """Weekdagen waarop buiten het verlof een dienst staat.

    Een parttimer werkt geen vijf dagen. Bij een week zonder rooster
    telt een lege dag alleen mee als die weekdag elders wél gewerkt
    wordt. Is er geen rooster om dat van af te leiden, dan blijft de
    oude terugval: maandag tot en met vrijdag.
    """
    vrij = set()
    for verlof in verloven:
        if verlof.get("aangevraagd"):
            continue
        reeks = _reeks(verlof)
        if reeks is not None:
            vrij.update(dag for dag in _dagen(*reeks) if _tijd_op(verlof, dag) == _HELE_DAG)
    return {dienst["datum"].weekday() for dienst in diensten if dienst["datum"] not in vrij}


def _verdeel_verlof(verloven, start, perioden, rooster) -> list[tuple[dict, _Verdeling]]:
    """Uren per dag voor elke verlofregel, zonder tijd dubbel te tellen.

    Bij overlap houdt de eerste regel de tijd. Goedgekeurd gaat voor een
    aanvraag: dat verlof staat al vast. Daarna gaan uren uit MyManus voor
    onze eigen telling, en een hele dag voor een deel ervan.
    """
    geldig = [verlof for verlof in verloven if _reeks(verlof) is not None]
    geldig.sort(key=_reeks)
    voorrang = sorted(
        range(len(geldig)),
        key=lambda index: (
            bool(geldig[index].get("aangevraagd")),
            _minuten_uit_verlof(geldig[index]) is None,
            _heeft_kloktijd(geldig[index]),
        ),
    )
    gedekt: dict[date, frozenset[int]] = {}
    uit = {index: _verdeling(geldig[index], start, perioden, rooster, gedekt) for index in voorrang}
    return [(verlof, uit[index]) for index, verlof in enumerate(geldig)]


def _reeks(verlof) -> tuple[date, date] | None:
    van = verlof.get("van")
    tot = verlof.get("tot")
    if not isinstance(van, date) or not isinstance(tot, date):
        return None
    return (tot, van) if tot < van else (van, tot)


def _verdeling(verlof, start, perioden, rooster, gedekt) -> _Verdeling:
    """Verdeel één regel, en zet zijn tijd in gedekt voor de volgende.

    Dagen vóór de start vallen pas na het verdelen weg: ze krijgen wel hun
    deel van een MyManus-totaal, maar bepalen niet of een regel geschat is.
    """
    van, tot = _reeks(verlof)
    dagen = list(_dagen(van, tot))
    tijden = [_tijd_op(verlof, dag) for dag in dagen]
    minuten = _minuten_uit_verlof(verlof)
    geboekt = None
    if minuten is not None:
        gewichten = [_uren_in_tijd(dag, tijd, perioden, rooster) for dag, tijd in zip(dagen, tijden)]
        geboekt = _naar_rato(minuten / Decimal(60), gewichten, len(dagen))

    per_dag: dict[date, Decimal] = {}
    uit_rooster = False
    schatting = False
    for index, (dag, tijd) in enumerate(zip(dagen, tijden)):
        if dag < start:
            continue
        eerder = gedekt.get(dag, frozenset())
        if geboekt is not None:
            vrij_deel = 1 - _deel_gedekt(dag, tijd, eerder, perioden, rooster)
            per_dag[dag] = geboekt[index] * vrij_deel
        else:
            # Het verschil met wat er al lag. Zo blijven twee losse stukken
            # op een geschatte dag samen ook binnen die ene dag.
            per_dag[dag] = (
                _uren_in_tijd(dag, eerder | tijd, perioden, rooster)
                - _uren_in_tijd(dag, eerder, perioden, rooster)
            )
            if per_dag[dag] > 0:
                if dag in rooster.per_dag:
                    uit_rooster = True
                else:
                    schatting = True
        gedekt[dag] = eerder | tijd

    if geboekt is not None:
        herkomst = UIT_MYMANUS
    elif not schatting:
        herkomst = UIT_ROOSTER
    else:
        herkomst = DEELS_GESCHAT if uit_rooster else GESCHAT
    return _Verdeling(van, tot, per_dag, herkomst)


def _deel_gedekt(dag, tijd, eerder, perioden, rooster) -> Decimal:
    """Welk deel van dit verlof een eerdere regel al telde, van 0 tot 1."""
    dubbel = tijd & eerder
    if not dubbel:
        return Decimal(0)
    uren = _uren_in_tijd(dag, tijd, perioden, rooster)
    if uren > 0:
        return _uren_in_tijd(dag, dubbel, perioden, rooster) / uren
    return Decimal(len(dubbel)) / Decimal(len(tijd))


def _minuten_uit_verlof(verlof) -> Decimal | None:
    ruw = verlof.get("uren_minuten")
    if ruw is None or ruw == "":
        return None
    try:
        minuten = Decimal(str(ruw))
    except (InvalidOperation, ValueError):
        return None
    if minuten < 0:
        return None
    return minuten


def _naar_rato(totaal: Decimal, gewichten: list[Decimal], aantal_dagen: int) -> list[Decimal]:
    """Het MyManus-totaal verdelen. Dagen zonder schatting blijven nul.

    Zijn alle schattingen nul, dan toch gelijk over de kalenderdagen: anders
    verdwijnt een totaal dat we wél hebben, bijvoorbeeld verlof in het weekend
    zonder dienst.
    """
    som = sum(gewichten, Decimal(0))
    if som > 0:
        return [totaal * gewicht / som for gewicht in gewichten]
    if aantal_dagen <= 0:
        return []
    deel = totaal / Decimal(aantal_dagen)
    return [deel for _ in gewichten]


def _dagen(van: date, tot: date):
    dag = van
    while dag <= tot:
        yield dag
        dag += timedelta(days=1)


def _heeft_kloktijd(verlof: dict) -> bool:
    return bool(verlof.get("gedeeltelijk")) and verlof.get("van_minuten") is not None


def _tijd_op(verlof: dict, dag: date) -> frozenset[int]:
    """De minuten van deze dag waarop het verlof geldt."""
    if not _heeft_kloktijd(verlof):
        return _HELE_DAG
    eerste, laatste = _reeks(verlof)
    van = int(verlof["van_minuten"])
    tot = _LAATSTE_MINUUT if verlof.get("tot_minuten") is None else int(verlof["tot_minuten"])
    if eerste == laatste:
        return _minuten_tussen(van, tot)
    if dag == eerste:
        return _minuten_tussen(van, 24 * 60)
    # 23:59 is hoe MyManus het eind van de dag schrijft. Dan is ook de
    # laatste dag heel.
    if dag == laatste and tot < _LAATSTE_MINUUT:
        return _minuten_tussen(0, tot)
    return _HELE_DAG


def _uren_in_tijd(dag: date, tijd: frozenset[int], perioden: list[Periode], rooster: _Roosterbeeld) -> Decimal:
    """Uren die verlof op deze minuten van de dag kost."""
    if not tijd:
        return Decimal(0)
    diensten = rooster.per_dag.get(dag)
    if diensten:
        if tijd == _HELE_DAG:
            return _diensturen(diensten)
        return sum((_overlap_met_dienst(tijd, dienst) for dienst in diensten), Decimal(0)) / Decimal(60)
    if maandag_van(dag) in rooster.bekende_weken:
        return Decimal(0)
    schatting = _schatting_zonder_dienst(dag, periode_op(perioden, dag), rooster)
    if tijd == _HELE_DAG:
        return schatting
    return min(Decimal(len(tijd)) / Decimal(60), schatting)


def _diensturen(diensten: list[dict]) -> Decimal:
    minuten = sum((Decimal(int(dienst.get("totaal_minuten") or 0)) for dienst in diensten), Decimal(0))
    return minuten / Decimal(60)


def _schatting_zonder_dienst(dag: date, periode: Periode | None, rooster: _Roosterbeeld) -> Decimal:
    """Uren voor een dag waarvan het rooster van die week nog niet te zien is."""
    if periode is None or periode.uren_per_week <= 0:
        return Decimal(0)
    gewone = rooster.gewone_weekdagen
    if gewone:
        if dag.weekday() not in gewone:
            return Decimal(0)
        # Delen door de gewone dagen, niet door vijf: anders komt een
        # parttime week onder de contracturen uit.
        return periode.uren_per_week / Decimal(len(gewone))
    if dag.weekday() >= 5:
        return Decimal(0)
    return periode.uren_per_week / Decimal(5)


def _overlap_met_dienst(tijd: frozenset[int], dienst: dict) -> Decimal:
    """Minuten van de dienst die in het verlof vallen, pauze naar rato.

    totaal_minuten is de dienst ná de pauze. Het overlappende deel van de
    kloktijd krijgt hetzelfde deel van die netto uren.
    """
    bruto = _minuten_tussen(int(dienst["start_minuten"]), int(dienst["eind_minuten"]))
    if not bruto:
        return Decimal(0)
    totaal = Decimal(int(dienst.get("totaal_minuten") or 0))
    return totaal * Decimal(len(bruto & tijd)) / Decimal(len(bruto))


def _minuten_tussen(van: int, tot: int) -> frozenset[int]:
    if tot >= van:
        return frozenset(range(van, tot))
    return frozenset(range(van, 24 * 60)) | frozenset(range(0, tot))
