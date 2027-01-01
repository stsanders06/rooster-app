"""Urensaldo bij vast maandloon, per kalenderjaar.

Het maandloon staat vast. Het verschil tussen de uren die meetellen en de
contracturen loopt daarom op, en wordt volgens de cao uiterlijk aan het eind
van het kalenderjaar verrekend. Een nieuw jaar begint weer op nul.

Alleen dagen die onder een periode met vast maandloon vallen tellen mee.
De eerste of laatste maand van zo'n periode is naar rato van de kalenderdagen:
contracturen van een volle maand maal dagen in de periode gedeeld door de
dagen van de maand. Verlof telt als gewerkt, dezelfde regel als de plus/min
op het maandscherm. Op een verlofdag met een dienst telt die dienst; in
een week zonder rooster schatten we de uren zoals op het tabblad Verlof.

Een afgesloten maand komt uit de periodesamenvatting van MyManus. Daar
is plusMinusGained het plus/min van die maand, en compensationGained de
toeslag in minuten. Het lopende saldo van MyManus is begin + plus/min +
compensatie. De lopende maand en de maanden erna komen uit het rooster
en heten gepland. Een latere maand zonder diensten en zonder verlof
laten we uit het totaal: anders wordt een nog leeg rooster een grote min,
terwijl er gewoon nog niets gepland is. Om dezelfde reden telt een maand
waarvan het rooster maar half binnen is tot en met de laatste bekende week:
contract, diensten en verlof stoppen alle drie op die dag.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from datums import dagen_in_maand, maandnaam
from salaris import (
    Periode,
    contracturen_per_maand,
    geld,
    periode_op,
    rond_uren,
    uurloon_voor_maand,
)

_KORT = (
    "",
    "jan",
    "feb",
    "mrt",
    "apr",
    "mei",
    "jun",
    "jul",
    "aug",
    "sep",
    "okt",
    "nov",
    "dec",
)


@dataclass(frozen=True)
class Maandregel:
    jaar: int
    maand: int
    naam: str
    kort: str
    contracturen: Decimal
    naar_rato: bool
    gewerkt: Decimal | None
    plusmin: Decimal | None
    cumulatief: Decimal | None
    status: str
    uurloon: Decimal | None
    toeslag_uren: Decimal | None
    manus_plusmin: Decimal | None
    manus_begin: Decimal | None
    manus_eind: Decimal | None
    # Deel van gewerkt dat verlof is, en de dag tot waar een half
    # gepubliceerde maand telt.
    verlof: Decimal = Decimal(0)
    rooster_tot: date | None = None

    @property
    def meegenomen(self) -> bool:
        return self.plusmin is not None

    @property
    def zonder_verlof(self) -> Decimal | None:
        return None if self.gewerkt is None else self.gewerkt - self.verlof

    @property
    def manus_verschil(self) -> Decimal:
        """Wat MyManus anders telt dan gewerkt plus verlof min contract."""
        # Een geplande maand rekenen we zelf uit, dus daar is geen verschil.
        if self.plusmin is None or self.status != "definitief":
            return Decimal(0)
        eigen = self.gewerkt - self.contracturen + (self.toeslag_uren or Decimal(0))
        return rond_uren(self.plusmin - eigen)


@dataclass(frozen=True)
class Opbouw:
    """De optelsom achter het jaarsaldo, over de maanden die meetellen."""

    gewerkt: Decimal
    verlof: Decimal
    contract: Decimal
    toeslag: Decimal
    manus_verschil: Decimal
    saldo: Decimal


@dataclass(frozen=True)
class Saldoregel:
    """Het lopende saldo t/m een maand, voor onder de plus/min van die maand."""

    maandnaam: str
    deze_maand: str
    telt_mee: bool
    cumulatief: Decimal | None
    gepland_uren: Decimal
    heeft_gepland: bool
    indicatie: Decimal | None
    uurloon: Decimal | None
    manus_uren: Decimal | None
    manus_maand: str | None


@dataclass(frozen=True)
class Jaarsaldo:
    jaar: int
    maanden: tuple[Maandregel, ...]
    projectie: Decimal | None
    projectie_gepland: Decimal
    projectie_heeft_gepland: bool
    projectie_indicatie: Decimal | None
    projectie_uurloon: Decimal | None
    rooster_zin: str

    @property
    def vorig_jaar(self) -> int:
        return self.jaar - 1

    @property
    def volgend_jaar(self) -> int:
        return self.jaar + 1

    @property
    def opbouw(self) -> Opbouw | None:
        mee = [rij for rij in self.maanden if rij.meegenomen]
        if not mee:
            return None

        def som(waarden) -> Decimal:
            return rond_uren(sum(waarden, Decimal(0)))

        gewerkt = som(rij.zonder_verlof for rij in mee)
        verlof = som(rij.verlof for rij in mee)
        contract = som(rij.contracturen for rij in mee)
        toeslag = som(rij.toeslag_uren or Decimal(0) for rij in mee)
        saldo = mee[-1].cumulatief
        # Als restpost, zodat de regels op het scherm precies optellen.
        verschil = rond_uren(saldo - (gewerkt + verlof - contract + toeslag))
        return Opbouw(gewerkt, verlof, contract, toeslag, verschil, saldo)

    def regel_voor(self, maand: int) -> Saldoregel | None:
        """Saldo t/m deze maand. None als de maand niet onder vast maandloon valt."""
        deze = next((rij for rij in self.maanden if rij.maand == maand), None)
        if deze is None:
            return None
        mee = [rij for rij in self.maanden if rij.maand <= maand and rij.meegenomen]
        if not mee:
            return Saldoregel(
                maandnaam=deze.naam,
                deze_maand=deze.naam,
                telt_mee=False,
                cumulatief=None,
                gepland_uren=Decimal(0),
                heeft_gepland=False,
                indicatie=None,
                uurloon=None,
                manus_uren=None,
                manus_maand=None,
            )
        laatste = mee[-1]
        gepland = [rij for rij in mee if rij.status == "gepland"]
        gepland_uren = rond_uren(sum((rij.plusmin for rij in gepland), Decimal(0)))
        manus, manus_maand = _manus_t_m(self, laatste.maand)
        return Saldoregel(
            maandnaam=laatste.naam,
            deze_maand=deze.naam,
            telt_mee=deze.meegenomen,
            cumulatief=laatste.cumulatief,
            gepland_uren=gepland_uren,
            heeft_gepland=bool(gepland),
            indicatie=_indicatie(laatste.cumulatief, laatste.uurloon),
            uurloon=laatste.uurloon,
            manus_uren=manus,
            manus_maand=manus_maand,
        )


def jaarsaldo(
    jaar: int,
    perioden: list[Periode],
    diensten: list[dict],
    verloven: list[dict],
    samenvattingen: list[dict],
    vandaag: date,
    *,
    geboortedatum: date | None = None,
    loonschaal: str = "",
    bekende_weken: set[date] | None = None,
) -> Jaarsaldo:
    """bekende_weken zijn de maandagen van de weken met een weekrooster.

    Daarmee weten we tot welke dag er gerekend kan worden. Zonder die
    weken telt elke maand met een dienst of verlof als heel.
    """
    diensten = _diensten_ontdubbeld(diensten)
    grens = None
    if bekende_weken is not None:
        grens = max([vandaag] + [maandag + timedelta(days=6) for maandag in bekende_weken])
    ruw: list[Maandregel] = []
    for maand in range(1, 13):
        dekking = _dekking(perioden, jaar, maand)
        if dekking is None:
            continue
        contracturen, naar_rato = dekking
        samenvatting = _samenvatting_voor(jaar, maand, samenvattingen)
        verlof = Decimal(0)
        tot = None
        if samenvatting is not None:
            gewerkt = _gewerkt_uit_samenvatting(samenvatting)
            status = "definitief"
            verlof = _verlof_uit_samenvatting(samenvatting, jaar, maand, perioden, diensten, verloven)
        elif _telt_mee(jaar, maand, vandaag, grens, perioden, diensten, verloven):
            if grens is not None and grens < date(jaar, maand, dagen_in_maand(jaar, maand)):
                tot = grens
                begrensd = _dekking(perioden, jaar, maand, tot)
                # Het vaste contract kan pas na de grens ingaan.
                contracturen = begrensd[0] if begrensd else Decimal(0)
            gewerkt, verlof = _gewerkt_uit_rooster(
                jaar, maand, perioden, diensten, verloven, tot, bekende_weken
            )
            status = "gepland"
        else:
            gewerkt = None
            status = "geen rooster"
        toeslag = None if gewerkt is None else _toeslag_in_tijd(
            jaar, maand, perioden, diensten, verloven, samenvatting, tot
        )
        plusmin = None if gewerkt is None else _plusmin_van_maand(
            gewerkt, contracturen, toeslag or Decimal(0), samenvatting
        )
        ruw.append(
            Maandregel(
                jaar=jaar,
                maand=maand,
                naam=maandnaam(jaar, maand).split()[0],
                kort=_KORT[maand],
                contracturen=contracturen,
                naar_rato=naar_rato,
                gewerkt=gewerkt,
                plusmin=plusmin,
                cumulatief=None,
                status=status,
                uurloon=_uurloon(perioden, jaar, maand, geboortedatum, loonschaal),
                toeslag_uren=toeslag,
                manus_plusmin=_uren_of_niets(samenvatting.get("plusmin_minuten") if samenvatting else None),
                manus_begin=_uren_of_niets(samenvatting.get("manus_begin_minuten") if samenvatting else None),
                manus_eind=_uren_of_niets(samenvatting.get("manus_eind_minuten") if samenvatting else None),
                verlof=verlof,
                rooster_tot=tot,
            )
        )

    lopend = Decimal(0)
    maanden: list[Maandregel] = []
    for rij in ruw:
        cumulatief = None
        if rij.plusmin is not None:
            lopend += rij.plusmin
            cumulatief = lopend
        maanden.append(replace(rij, cumulatief=cumulatief))

    mee = [rij for rij in maanden if rij.meegenomen]
    gepland = [rij for rij in mee if rij.status == "gepland"]
    if mee:
        projectie = mee[-1].cumulatief
        projectie_gepland = rond_uren(sum((rij.plusmin for rij in gepland), Decimal(0)))
        loon = mee[-1].uurloon
        indicatie = _indicatie(projectie, loon)
    else:
        projectie = None
        projectie_gepland = Decimal(0)
        loon = None
        indicatie = None

    return Jaarsaldo(
        jaar=jaar,
        maanden=tuple(maanden),
        projectie=projectie,
        projectie_gepland=projectie_gepland,
        projectie_heeft_gepland=bool(gepland),
        projectie_indicatie=indicatie,
        projectie_uurloon=loon,
        rooster_zin=_rooster_zin([rij.naam for rij in maanden if rij.status == "geen rooster"]),
    )


def _manus_t_m(overzicht: Jaarsaldo, maand: int) -> tuple[Decimal | None, str | None]:
    """Het eindsaldo van MyManus, naast het onze. Nooit erbij opgeteld.

    Ontbreekt het op deze maand, dan het laatste dat we wel hebben. De
    maandnaam erbij maakt dat het niet dezelfde peildatum lijkt.
    """
    gekozen = None
    for rij in overzicht.maanden:
        if rij.maand > maand:
            break
        if rij.manus_eind is not None:
            gekozen = rij
    if gekozen is None:
        return None, None
    if gekozen.maand == maand:
        return gekozen.manus_eind, None
    return gekozen.manus_eind, gekozen.naam


def _indicatie(uren: Decimal | None, uurloon: Decimal | None) -> Decimal | None:
    if uren is None or uurloon is None:
        return None
    return geld(uren * uurloon)


def _uurloon(
    perioden: list[Periode],
    jaar: int,
    maand: int,
    geboortedatum: date | None,
    loonschaal: str,
) -> Decimal | None:
    periode = None
    for nummer in range(dagen_in_maand(jaar, maand), 0, -1):
        kandidaat = periode_op(perioden, date(jaar, maand, nummer))
        if kandidaat is not None and kandidaat.vast_maandloon:
            periode = kandidaat
            break
    if periode is None:
        return None
    loon, _bron = uurloon_voor_maand(perioden, periode, jaar, maand, geboortedatum, loonschaal)
    return loon


def _dekking(perioden: list[Periode], jaar: int, maand: int, tot: date | None = None) -> tuple[Decimal, bool] | None:
    """Contracturen van de dagen met vast maandloon, of None als het er geen zijn.

    Per dag geldt de periode die het laatst inging, net als bij het loon.
    Een deel van de maand is de volle contracturen maal dat deel.
    """
    dagen = dagen_in_maand(jaar, maand)
    per_periode: dict[int, list] = {}
    for nummer in range(1, dagen + 1):
        dag = date(jaar, maand, nummer)
        periode = periode_op(perioden, dag)
        if periode is None or not periode.vast_maandloon or (tot is not None and dag > tot):
            continue
        emmer = per_periode.setdefault(id(periode), [periode, 0])
        emmer[1] += 1
    if not per_periode:
        return None
    totaal = Decimal(0)
    # Een volle maand van één periode is geen naar-rato. Een maand die
    # halverwege ingaat, of die over twee contracten is verdeeld, wel.
    deel = False
    for periode, aantal in per_periode.values():
        if aantal != dagen:
            deel = True
        totaal += contracturen_per_maand(periode) * Decimal(aantal) / Decimal(dagen)
    return rond_uren(totaal), deel


def _is_toekomst(jaar: int, maand: int, vandaag: date) -> bool:
    return (jaar, maand) > (vandaag.year, vandaag.month)


def _telt_mee(jaar, maand, vandaag, grens, perioden, diensten, verloven) -> bool:
    if grens is not None:
        # Verlof ná het laatste rooster wacht: het contract van die dagen
        # telt ook nog niet, dus het is neutraal en geen plus.
        if date(jaar, maand, 1) > grens:
            return False
        # De laatste bekende week kan net een zondag van de volgende maand
        # raken. Zonder dienst of verlof is dat geen begonnen maand.
        diensten = [dienst for dienst in diensten if dienst["datum"] <= grens]
        verloven = [verlof for verlof in verloven if verlof["van"] <= grens]
    return not _is_toekomst(jaar, maand, vandaag) or _heeft_inzet(
        jaar, maand, perioden, diensten, verloven
    )


def _heeft_inzet(jaar: int, maand: int, perioden, diensten, verloven) -> bool:
    for dienst in diensten:
        dag = dienst["datum"]
        if dag.year != jaar or dag.month != maand:
            continue
        periode = periode_op(perioden, dag)
        if periode is not None and periode.vast_maandloon:
            return True
    dagen = dagen_in_maand(jaar, maand)
    for nummer in range(1, dagen + 1):
        dag = date(jaar, maand, nummer)
        if not _is_vrije_dag(verloven, dag):
            continue
        periode = periode_op(perioden, dag)
        if periode is not None and periode.vast_maandloon:
            return True
    return False


def _gewerkt_uit_samenvatting(samenvatting: dict) -> Decimal:
    """De gerealiseerde uren. Verlof dat MyManus afboekt zit daar al in.

    vacationUsed zegt alleen welk deel verlof was. Erbij optellen telt een
    verlofdag dubbel.
    """
    minuten = Decimal(str(samenvatting.get("gerealiseerd_minuten") or 0))
    return rond_uren(minuten / Decimal(60))


def _verlof_uit_samenvatting(samenvatting, jaar, maand, perioden, diensten, verloven) -> Decimal:
    """Het verlof in een afgesloten maand, alleen om te laten zien.

    Is vacationUsed 0, dan komt het uit de diensten die op de verlofdagen stonden, en
    nooit meer dan er in totaal meetelt.
    """
    from overzicht import dienst_is_opgenomen_verlof

    apart = _uren_of_niets(samenvatting.get("verlof_minuten")) or Decimal(0)
    if apart > 0:
        return min(apart, _gewerkt_uit_samenvatting(samenvatting))
    minuten = 0
    for dienst in diensten:
        dag = dienst["datum"]
        periode = periode_op(perioden, dag)
        if (dag.year, dag.month) != (jaar, maand) or periode is None or not periode.vast_maandloon:
            continue
        if dienst_is_opgenomen_verlof(dienst, verloven):
            minuten += int(dienst.get("totaal_minuten") or 0)
    return min(rond_uren(Decimal(minuten) / Decimal(60)), _gewerkt_uit_samenvatting(samenvatting))


def _gewerkt_uit_rooster(
    jaar, maand, perioden, diensten, verloven, tot=None, bekende_weken=None
) -> tuple[Decimal, Decimal]:
    """(alle uren die meetellen, het deel daarvan dat verlof is)."""
    from overzicht import dienst_is_opgenomen_verlof, verlofuren_in_maand

    minuten = 0
    verlof_minuten = 0
    dagen_mee = None if tot is None else {
        date(jaar, maand, nummer) for nummer in range(1, dagen_in_maand(jaar, maand) + 1)
        if date(jaar, maand, nummer) <= tot
    }
    for dienst in diensten:
        dag = dienst["datum"]
        if dag.year != jaar or dag.month != maand:
            continue
        periode = periode_op(perioden, dag)
        if periode is None or not periode.vast_maandloon:
            continue
        if tot is not None and dag > tot:
            continue
        minuten += int(dienst.get("totaal_minuten") or 0)
        if dienst_is_opgenomen_verlof(dienst, verloven):
            verlof_minuten += int(dienst.get("totaal_minuten") or 0)
    uren = Decimal(minuten) / Decimal(60)
    verlof = Decimal(verlof_minuten) / Decimal(60)
    gezien: set[int] = set()
    dagen = dagen_in_maand(jaar, maand)
    for nummer in range(1, dagen + 1):
        dag = date(jaar, maand, nummer)
        periode = periode_op(perioden, dag)
        if periode is None or not periode.vast_maandloon:
            continue
        if id(periode) in gezien:
            continue
        gezien.add(id(periode))
        # Alle diensten, niet alleen deze maand: daaruit blijkt op welke
        # weekdagen er gewoonlijk gewerkt wordt.
        zonder_dienst = verlofuren_in_maand(
            verloven, jaar, maand, periode, diensten,
            alleen_dagen=dagen_mee, bekende_weken=bekende_weken,
        )
        uren += zonder_dienst
        verlof += zonder_dienst
    return rond_uren(uren), rond_uren(verlof)


def _is_vrije_dag(verloven: list[dict], dag: date) -> bool:
    if dag.weekday() >= 5:
        return False
    for verlof in verloven:
        if verlof.get("gedeeltelijk") or verlof.get("aangevraagd"):
            continue
        if verlof["van"] <= dag <= verlof["tot"]:
            return True
    return False


def _plusmin_van_maand(gewerkt, contracturen, toeslag, samenvatting) -> Decimal:
    """Plus/min van de maand, inclusief toeslag in tijd.

    Bij een afgesloten maand wint plusMinusGained van MyManus, als dat
    veld er is. Dat cijfer is niet altijd gewerkt min contract. Ontbreekt
    het, dan rekenen we zelf. De toeslag komt erbij als hij naar het
    saldo gaat.
    """
    if samenvatting is not None and samenvatting.get("plusmin_minuten") is not None:
        basis = Decimal(str(samenvatting["plusmin_minuten"])) / Decimal(60)
    else:
        basis = gewerkt - contracturen
    # Niet afronden: dat gebeurt op het scherm. Anders telt het jaarsaldo de
    # afrondingen van elke maand op en lijkt er een verschil te zijn.
    return basis + toeslag


def _toeslag_naar_saldo(perioden, jaar, maand) -> bool:
    dagen = dagen_in_maand(jaar, maand)
    for nummer in range(1, dagen + 1):
        periode = periode_op(perioden, date(jaar, maand, nummer))
        if periode is not None and periode.vast_maandloon and periode.toeslag_in_tijd:
            return True
    return False


def _toeslag_in_tijd(jaar, maand, perioden, diensten, verloven, samenvatting, tot=None) -> Decimal:
    """Toeslag omgezet in tijd, in uren. Nul als hij wordt uitbetaald."""
    if not _toeslag_naar_saldo(perioden, jaar, maand):
        return Decimal(0)
    if samenvatting is not None:
        minuten = Decimal(str(samenvatting.get("compensatie_minuten") or 0))
        return minuten / Decimal(60)
    from overzicht import dienst_krijgt_geen_toeslag, ontdubbel_diensten
    from salaris import toeslag_specificatie

    verdiend = Decimal(0)
    for dienst in ontdubbel_diensten(diensten):
        dag = dienst["datum"]
        if dag.year != jaar or dag.month != maand or (tot is not None and dag > tot):
            continue
        periode = periode_op(perioden, dag)
        if periode is None or not periode.vast_maandloon or not periode.toeslag_in_tijd:
            continue
        if dienst_krijgt_geen_toeslag(dienst, verloven):
            continue
        for uren, percentage in toeslag_specificatie(
            dag,
            dienst["start_minuten"],
            dienst["eind_minuten"],
            dienst.get("pauzes") or [],
            periode,
        ):
            verdiend += uren * percentage / Decimal(100)
    return verdiend


def _samenvatting_voor(jaar: int, maand: int, samenvattingen: list[dict]) -> dict | None:
    from overzicht import samenvatting_voor

    return samenvatting_voor(jaar, maand, samenvattingen)


def _diensten_ontdubbeld(diensten: list[dict]) -> list[dict]:
    from overzicht import ontdubbel_diensten

    return ontdubbel_diensten(diensten)


def _uren_of_niets(minuten) -> Decimal | None:
    if minuten is None or minuten == "":
        return None
    return rond_uren(Decimal(str(minuten)) / Decimal(60))


def _rooster_zin(namen: list[str]) -> str:
    if not namen:
        return ""
    if len(namen) == 1:
        return f"{namen[0].capitalize()} heeft nog geen rooster en zit niet in dit getal."
    return f"{_opsomming(namen).capitalize()} hebben nog geen rooster en zitten niet in dit getal."


def _opsomming(namen: list[str]) -> str:
    if len(namen) == 2:
        return f"{namen[0]} en {namen[1]}"
    return ", ".join(namen[:-1]) + " en " + namen[-1]
