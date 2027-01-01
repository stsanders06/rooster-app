"""Verlofopbouw en saldo op een datum, met verzonnen uren.

144 uur per jaar en 1 oktober 2026 zijn de standaard van de add-on, niet
een loonstrook. De tests controleren de formule: per kalenderdag, en
opgenomen min aangevraagd tot de gekozen datum.
"""
import json
import pathlib
from datetime import date, datetime, timedelta
from decimal import Decimal

import opslag
from conftest import INGRESS
from main import _uren_kort
from salaris import periode_uit_dict, rond_uren, standaard_periode_dicts
from verlofopbouw import laatste_manus_stand, opbouw_uren, verlofstand

START = date(2026, 10, 1)
JAARUREN = Decimal(144)


def _perioden():
    return [periode_uit_dict(rij) for rij in standaard_periode_dicts()]


def _vrij(van, tot=None, *, aangevraagd=False, minuten=None, gedeeltelijk=False, van_minuten=None, tot_minuten=None):
    return {
        "van": van,
        "tot": tot or van,
        "titel": "Vrij",
        "aangevraagd": aangevraagd,
        "uren_minuten": minuten,
        "gedeeltelijk": gedeeltelijk,
        "van_minuten": van_minuten,
        "tot_minuten": tot_minuten,
    }


def _dienst(dag, start, eind, totaal, uniek=None):
    return {
        "datum": dag,
        "start_minuten": start,
        "eind_minuten": eind,
        "totaal_minuten": totaal,
        "pauze_minuten": 0,
        "uniek": uniek or f"dienst-{dag.isoformat()}-{start}-{eind}@rooster-app",
    }


def _maandagen(*dagen):
    # Via het weeknummer, niet via maandag_van: anders schuift een fout in de
    # weekgrens hier net zo hard mee en ziet geen test hem.
    return {date.fromisocalendar(*dag.isocalendar()[:2], 1) for dag in dagen}


def _werkweek(maandag, weekdagen=(0, 1, 2, 3)):
    """Diensten van 7,5 uur, standaard maandag tot en met donderdag."""
    return [
        _dienst(maandag + timedelta(days=weekdag), 9 * 60, 16 * 60 + 30, 450)
        for weekdag in weekdagen
    ]


def _stand(peildatum, verloven=None, diensten=None, perioden=None, start=START, uren=JAARUREN, bekend=None, manus_stand=None):
    """Zonder bekend geldt elke week met een dienst als opgehaald weekrooster."""
    if bekend is None:
        bekend = _maandagen(*(dienst["datum"] for dienst in diensten or []))
    return verlofstand(
        peildatum,
        start=start,
        uren_per_jaar=uren,
        verloven=verloven or [],
        diensten=diensten or [],
        bekende_weken=bekend,
        perioden=perioden if perioden is not None else _perioden(),
        manus_stand=manus_stand,
    )


def test_een_heel_jaar_levert_precies_de_jaaruren_ook_in_een_schrikkeljaar():
    assert opbouw_uren(date(2027, 1, 1), date(2027, 12, 31), JAARUREN) == JAARUREN
    assert opbouw_uren(date(2028, 1, 1), date(2028, 12, 31), JAARUREN) == JAARUREN
    # 1 oktober tot en met 30 september is eveneens één jaar, over de jaargrens.
    assert opbouw_uren(START, date(2027, 9, 30), JAARUREN) == JAARUREN


def test_opbouw_gaat_per_dag_en_een_schrikkeldag_telt_minder():
    assert opbouw_uren(START, date(2026, 9, 30), JAARUREN) == Decimal(0)
    assert opbouw_uren(START, START, JAARUREN) == JAARUREN / Decimal(365)
    # Oktober tot en met december 2026 is 92 dagen.
    assert opbouw_uren(START, date(2026, 12, 31), JAARUREN) == JAARUREN * 92 / Decimal(365)
    schrikkel = opbouw_uren(date(2028, 2, 29), date(2028, 2, 29), JAARUREN)
    gewoon = opbouw_uren(date(2027, 3, 1), date(2027, 3, 1), JAARUREN)
    assert schrikkel == JAARUREN / Decimal(366)
    assert gewoon == JAARUREN / Decimal(365)
    assert schrikkel < gewoon


def test_saldo_op_datum_trekt_goedgekeurd_en_aangevraagd_af():
    """Vandaag trekt alleen opgenomen verlof af. De aanvraag telt pas mee
    op een datum waarop dat verlof valt.
    """
    verloven = [
        _vrij(date(2026, 10, 5), minuten=360),
        _vrij(date(2026, 12, 21), date(2026, 12, 24), aangevraagd=True),
    ]
    vandaag = _stand(date(2026, 10, 12), verloven)
    assert vandaag.opgebouwd == rond_uren(JAARUREN * 12 / Decimal(365))
    assert vandaag.opgenomen == Decimal("6.00")
    assert vandaag.aangevraagd == Decimal("0.00")
    assert vandaag.openstaand == Decimal("24.00")
    assert vandaag.saldo == rond_uren(vandaag.opgebouwd - Decimal("6.00"))
    assert vandaag.saldo < 0
    assert vandaag.verwacht == vandaag.saldo

    einde = _stand(date(2026, 12, 31), verloven)
    assert einde.opgebouwd == rond_uren(JAARUREN * 92 / Decimal(365))
    assert einde.opgenomen == Decimal("6.00")
    assert einde.aangevraagd == Decimal("24.00")
    assert einde.verwacht == rond_uren(einde.opgebouwd - Decimal("6") - Decimal("24"))
    assert einde.verwacht > 0


def test_goedgekeurd_verlof_na_vandaag_gaat_er_nog_niet_af():
    verloven = [_vrij(date(2026, 12, 14))]
    vandaag = _stand(date(2026, 10, 12), verloven)
    assert vandaag.opgenomen == Decimal("0.00")
    assert vandaag.goedgekeurd_later == Decimal("6.00")
    einde = _stand(date(2026, 12, 31), verloven)
    assert einde.opgenomen == Decimal("6.00")
    assert einde.goedgekeurd_later == Decimal("0.00")


def test_verlof_voor_de_startdatum_telt_niet_mee():
    # 30 september valt nog in de all-in periode. Alleen 1 en 2 oktober tellen.
    stand = _stand(date(2026, 10, 2), [_vrij(date(2026, 9, 30), date(2026, 10, 2))])
    assert stand.opgenomen == Decimal("12.00")


def test_uren_uit_mymanus_gaan_voor_de_schatting_en_splitsen_over_de_reeks():
    # Drie gelijke werkdagen, peildatum op de tweede. 18 uur uit MyManus.
    stand = _stand(
        date(2026, 10, 6),
        [_vrij(date(2026, 10, 5), date(2026, 10, 7), minuten=18 * 60)],
    )
    assert stand.opgenomen == Decimal("12.00")
    assert stand.regels[0].uren == Decimal("18.00")
    assert stand.regels[0].meegeteld == Decimal("12.00")
    assert stand.regels[0].herkomst == "uit MyManus"


def test_mymanus_uren_over_de_startdatum_alleen_het_deel_erna():
    # 2,4 + 6 + 6 = 14,4. Het aandeel van oktober is 12 uur.
    stand = _stand(
        date(2026, 10, 2),
        [_vrij(date(2026, 9, 30), date(2026, 10, 2), minuten=Decimal("864"))],
    )
    assert stand.opgenomen == Decimal("12.00")


def test_zonder_uren_geldt_de_dienst_en_zonder_rooster_een_schatting():
    dag = date(2026, 10, 6)
    met_dienst = _stand(dag, [_vrij(dag)], [_dienst(dag, 13 * 60, 21 * 60, 450)])
    assert met_dienst.opgenomen == Decimal("7.50")

    # Dezelfde kloktijd twee keer is één dienst. Anders wordt het verlof het dubbele.
    dubbel = _stand(dag, [_vrij(dag)], [
        _dienst(dag, 13 * 60, 21 * 60, 450, uniek="dienst-oud@rooster-app"),
        _dienst(dag, 13 * 60, 21 * 60, 450, uniek="dienst-id-9@rooster-app"),
    ])
    assert dubbel.opgenomen == Decimal("7.50")

    zonder = _stand(dag, [_vrij(dag)])
    assert zonder.opgenomen == Decimal("6.00")
    assert zonder.regels[0].herkomst == "geschat"


def test_bekende_week_telt_lege_dagen_niet_als_verlof():
    """Parttimer: maandag tot en met donderdag op het rooster, vrijdag vrij.

    Een verlofreeks over die week mag de vrije dagen niet alsnog als
    een vijfde van de contracturen rekenen.
    """
    diensten = [
        _dienst(date(2026, 11, 2), 9 * 60, 16 * 60 + 30, 450),
        _dienst(date(2026, 11, 3), 9 * 60, 16 * 60 + 30, 450),
        _dienst(date(2026, 11, 4), 9 * 60, 16 * 60 + 30, 450),
        _dienst(date(2026, 11, 5), 9 * 60, 16 * 60 + 30, 450),
    ]
    week = _stand(
        date(2026, 11, 8),
        [_vrij(date(2026, 11, 2), date(2026, 11, 8))],
        diensten,
    )
    assert week.opgenomen == Decimal("30.00")

    vrijdag = _stand(date(2026, 11, 6), [_vrij(date(2026, 11, 6))], diensten)
    assert vrijdag.opgenomen == Decimal("0.00")
    assert vrijdag.regels == ()


def test_deeldag_zonder_dienst_in_bekende_week_is_nul():
    """Op een gewone werkdag, zodat een schatting niet toevallig ook nul is."""
    donderdag = date(2026, 11, 12)
    diensten = _werkweek(date(2026, 11, 2)) + _werkweek(date(2026, 11, 9), (0, 1, 2))
    avond = _vrij(donderdag, gedeeltelijk=True, van_minuten=18 * 60, tot_minuten=23 * 60 + 59)
    stand = _stand(donderdag, [avond], diensten)
    assert stand.opgenomen == Decimal("0.00")
    assert stand.regels == ()

    # Dezelfde avond zonder weekrooster kost wel uren: de nul hierboven komt
    # van de bekende week, niet van de weekdag.
    zonder_week = _stand(donderdag, [avond], diensten, bekend=_maandagen(date(2026, 11, 2)))
    assert zonder_week.opgenomen == Decimal("5.98")


def test_week_met_alleen_een_komende_dienst_is_niet_bekend():
    maandag = date(2026, 11, 9)
    diensten = _werkweek(date(2026, 11, 2)) + _werkweek(maandag, (0,))
    week = _vrij(maandag, maandag + timedelta(days=6))
    alleen_komend = _stand(date(2026, 11, 15), [week], diensten, bekend=_maandagen(date(2026, 11, 2)))
    # De maandag van het rooster, en dinsdag tot en met donderdag geschat.
    assert alleen_komend.opgenomen == Decimal("30.00")
    assert alleen_komend.regels[0].herkomst == "deels geschat"

    weekrooster = _stand(date(2026, 11, 15), [week], diensten)
    assert weekrooster.opgenomen == Decimal("7.50")
    assert weekrooster.regels[0].herkomst == "uit het rooster"


def test_roosterweek_loopt_van_maandag_tot_en_met_zondag():
    # Zondag hoort bij het patroon, dus een schatting zou daar uren geven.
    patroon = _werkweek(date(2026, 10, 12), (0, 6))
    diensten = patroon + _werkweek(date(2026, 11, 2), (0,))
    zondag_erin = _stand(date(2026, 11, 8), [_vrij(date(2026, 11, 8))], diensten)
    assert zondag_erin.opgenomen == Decimal("0.00")
    zondag_ervoor = _stand(date(2026, 11, 1), [_vrij(date(2026, 11, 1))], diensten)
    assert zondag_ervoor.opgenomen == Decimal("15.00")


def test_zelfde_weeknummer_in_een_ander_jaar_is_een_andere_week():
    # 11 januari 2027 en 10 januari 2028 zijn allebei de maandag van week 2.
    diensten = _werkweek(date(2027, 1, 11))
    assert date(2027, 1, 11).isocalendar().week == date(2028, 1, 10).isocalendar().week
    # Alleen een week die we niet kennen geeft op een lege dinsdag uren.
    ander_jaar = _stand(date(2028, 1, 11), [_vrij(date(2028, 1, 11))], diensten)
    assert ander_jaar.opgenomen == Decimal("7.50")
    assert ander_jaar.regels[0].herkomst == "geschat"


def test_week_over_de_jaargrens_is_een_week():
    """Week 53 van 2026 loopt van 28 december tot en met 3 januari 2027."""
    diensten = _werkweek(date(2026, 12, 14), (0, 4)) + _werkweek(date(2026, 12, 28), (0,))
    nieuwjaar = _stand(date(2027, 1, 1), [_vrij(date(2027, 1, 1))], diensten)
    assert nieuwjaar.opgenomen == Decimal("0.00")
    # Een week later, week 1 van 2027, kennen we nog niet.
    week_erna = _stand(date(2027, 1, 8), [_vrij(date(2027, 1, 8))], diensten)
    assert week_erna.opgenomen == Decimal("15.00")


def test_ongepubliceerde_week_schat_ongeveer_de_contracturen():
    """Latere week zonder dienst: het rooster is nog niet te zien.

    Het patroon komt van eerdere weken. Een hele week vrij komt dan
    ongeveer op de weekuren, niet op vijf keer een vijfde.
    """
    diensten = [
        _dienst(date(2026, 11, 2), 9 * 60, 16 * 60 + 30, 450),
        _dienst(date(2026, 11, 3), 9 * 60, 16 * 60 + 30, 450),
        _dienst(date(2026, 11, 4), 9 * 60, 16 * 60 + 30, 450),
        _dienst(date(2026, 11, 5), 9 * 60, 16 * 60 + 30, 450),
    ]
    week = _stand(
        date(2026, 12, 20),
        [_vrij(date(2026, 12, 14), date(2026, 12, 20))],
        diensten,
    )
    assert week.opgenomen == Decimal("30.00")
    assert week.regels[0].herkomst == "geschat"

    vrijdag = _stand(date(2026, 12, 18), [_vrij(date(2026, 12, 18))], diensten)
    assert vrijdag.opgenomen == Decimal("0.00")

    maandag = _stand(date(2026, 12, 14), [_vrij(date(2026, 12, 14))], diensten)
    assert maandag.opgenomen == Decimal("7.50")


def test_schatting_deelt_de_contracturen_over_de_gewone_weekdagen():
    # Dinsdag, donderdag en zaterdag: 30 uur in drieën, ook op zaterdag.
    diensten = _werkweek(date(2026, 11, 2), (1, 3, 5))
    maandag = date(2026, 12, 14)
    uren = [
        _stand(date(2026, 12, 20), [_vrij(maandag + timedelta(days=dag))], diensten).opgenomen
        for dag in range(7)
    ]
    assert uren == [Decimal(getal) for getal in ("0", "10", "0", "10", "0", "10", "0")]

    # Een weekdag telt één keer, hoe vaak hij ook op het rooster staat.
    vaker = diensten + _werkweek(date(2026, 11, 9), (1, 3)) + _werkweek(date(2026, 11, 16), (1,))
    week = _stand(date(2026, 12, 20), [_vrij(maandag, date(2026, 12, 20))], vaker)
    assert week.opgenomen == Decimal("30.00")


def test_patroon_slaat_alleen_diensten_op_hele_goedgekeurde_verlofdagen_over():
    # Vrijdag 6 november is een eenmalige dienst, naast maandag en dinsdag.
    vrijdag = date(2026, 11, 6)
    diensten = _werkweek(date(2026, 11, 2), (0, 1, 4))
    maandag = date(2026, 12, 14)

    def _geschat_op_maandag(extra):
        stand = _stand(date(2026, 12, 20), [extra, _vrij(maandag)], diensten)
        return next(regel.uren for regel in stand.regels if regel.van == maandag)

    # Een hele verlofdag valt uit het patroon: 30 uur over twee dagen.
    assert _geschat_op_maandag(_vrij(vrijdag)) == Decimal("15.00")
    # Een aanvraag of een deel van de dag niet: 30 uur over drie dagen.
    assert _geschat_op_maandag(_vrij(vrijdag, aangevraagd=True)) == Decimal("10.00")
    assert _geschat_op_maandag(
        _vrij(vrijdag, gedeeltelijk=True, van_minuten=15 * 60, tot_minuten=16 * 60)
    ) == Decimal("10.00")


def test_zonder_patroon_blijft_een_vijfde_op_maandag_tot_en_met_vrijdag():
    # Alle bekende diensten vallen in het verlof zelf, dus er is geen patroon.
    diensten = _werkweek(date(2026, 11, 2), (0, 1))
    verlofweek = _vrij(date(2026, 11, 2), date(2026, 11, 8))
    later = _vrij(date(2026, 12, 14), date(2026, 12, 20))
    stand = _stand(date(2026, 12, 20), [verlofweek, later], diensten)
    assert [regel.uren for regel in stand.regels] == [Decimal("15.00"), Decimal("30.00")]
    vrijdag = _stand(date(2026, 12, 18), [verlofweek, _vrij(date(2026, 12, 18))], diensten)
    assert vrijdag.regels[1].uren == Decimal("6.00")


def test_schatting_van_een_deeldag_is_niet_meer_dan_de_dag():
    diensten = _werkweek(date(2026, 11, 2))
    maandag = date(2026, 12, 14)
    kort = _vrij(maandag, gedeeltelijk=True, van_minuten=9 * 60, tot_minuten=12 * 60)
    lang = _vrij(maandag, gedeeltelijk=True, van_minuten=8 * 60, tot_minuten=20 * 60)
    assert _stand(maandag, [kort], diensten).opgenomen == Decimal("3.00")
    assert _stand(maandag, [lang], diensten).opgenomen == Decimal("7.50")


def _deel(dag, van_uur, tot_uur, **extra):
    return _vrij(dag, gedeeltelijk=True, van_minuten=van_uur * 60, tot_minuten=tot_uur * 60, **extra)


def test_dubbel_of_overlappend_verlof_telt_een_keer():
    diensten = _werkweek(date(2026, 11, 2))
    dubbel = _vrij(date(2026, 11, 2), date(2026, 11, 4))
    zelfde = _stand(date(2026, 11, 8), [dubbel, dict(dubbel)], diensten)
    assert zelfde.opgenomen == Decimal("22.50")
    assert len(zelfde.regels) == 1

    # Maandag t/m woensdag en woensdag t/m donderdag delen de woensdag.
    reeksen = _stand(
        date(2026, 11, 8), [dubbel, _vrij(date(2026, 11, 4), date(2026, 11, 5))], diensten,
    )
    assert [regel.uren for regel in reeksen.regels] == [Decimal("22.50"), Decimal("7.50")]
    assert reeksen.opgenomen == Decimal("30.00")

    # Ook zonder rooster, waar de dag geschat is.
    geschat = _stand(date(2026, 11, 8), [dubbel, dict(dubbel)])
    assert geschat.opgenomen == Decimal("18.00")


def test_deeldag_binnen_een_hele_dag_telt_niet_nog_een_keer():
    maandag = date(2026, 11, 2)
    diensten = _werkweek(maandag)
    # De volgorde in de lijst mag niet uitmaken.
    for verloven in ([_vrij(maandag), _deel(maandag, 12, 15)], [_deel(maandag, 12, 15), _vrij(maandag)]):
        assert _stand(maandag, verloven, diensten).opgenomen == Decimal("7.50")


def test_overlappende_deeldagen_tellen_de_gedeelde_tijd_een_keer():
    maandag = date(2026, 11, 2)
    # 9 tot 13 en 11 tot 15 is samen 9 tot 15: zes uur van de dienst.
    stand = _stand(maandag, [_deel(maandag, 9, 13), _deel(maandag, 11, 15)], _werkweek(maandag))
    assert stand.opgenomen == Decimal("6.00")


def test_losse_stukken_verlof_op_een_dag_blijven_allebei_staan():
    maandag = date(2026, 11, 2)
    los = [_deel(maandag, 9, 11), _deel(maandag, 14, 16)]
    rooster = _stand(maandag, los, _werkweek(maandag))
    assert [regel.uren for regel in rooster.regels] == [Decimal("2.00"), Decimal("2.00")]
    geschat = _stand(maandag, los)
    assert [regel.uren for regel in geschat.regels] == [Decimal("2.00"), Decimal("2.00")]
    # Twee stukken die elkaar net raken overlappen niet.
    aansluitend = _stand(maandag, [_deel(maandag, 9, 11), _deel(maandag, 11, 13)], _werkweek(maandag))
    assert aansluitend.opgenomen == Decimal("4.00")
    # Uren uit MyManus blijven per stuk zoals ze zijn, ook boven een contractdag.
    mymanus = _stand(maandag, [_deel(maandag, 8, 13, minuten=300), _deel(maandag, 14, 18, minuten=240)])
    assert mymanus.opgenomen == Decimal("9.00")


def test_mymanus_uren_winnen_bij_dubbel_verlof():
    maandag = date(2026, 11, 2)
    diensten = _werkweek(maandag)
    stand = _stand(maandag, [_vrij(maandag), _vrij(maandag, minuten=300)], diensten)
    assert stand.opgenomen == Decimal("5.00")
    assert [regel.herkomst for regel in stand.regels] == ["uit MyManus"]

    twee_keer = _stand(maandag, [_vrij(maandag, minuten=300), _vrij(maandag, minuten=300)], diensten)
    assert twee_keer.opgenomen == Decimal("5.00")

    # Twee reeksen van drie dagen à 6 uur die de woensdag delen.
    reeksen = _stand(date(2026, 11, 6), [
        _vrij(maandag, date(2026, 11, 4), minuten=18 * 60),
        _vrij(date(2026, 11, 4), date(2026, 11, 6), minuten=18 * 60),
    ])
    assert reeksen.opgenomen == Decimal("30.00")


def test_aanvraag_over_goedgekeurd_verlof_vraagt_geen_uren_extra():
    maandag = date(2026, 11, 2)
    diensten = _werkweek(maandag)
    # Uren op de aanvraag maken hem niet belangrijker dan wat al vaststaat.
    for aanvraag in (_vrij(maandag, date(2026, 11, 3), aangevraagd=True),
                     _vrij(maandag, date(2026, 11, 3), aangevraagd=True, minuten=900)):
        stand = _stand(date(2026, 11, 8), [aanvraag, _vrij(maandag)], diensten)
        assert stand.opgenomen == Decimal("7.50")
        assert stand.openstaand == Decimal("7.50")


def test_herkomst_noemt_alleen_een_schatting_geschat():
    diensten = _werkweek(date(2026, 11, 2))
    rooster = _vrij(date(2026, 11, 2), date(2026, 11, 8))
    over_twee_weken = _vrij(date(2026, 11, 5), date(2026, 11, 10))
    onbekend = _vrij(date(2026, 12, 14))
    assert _stand(date(2026, 11, 8), [rooster], diensten).regels[0].herkomst == "uit het rooster"
    assert _stand(date(2026, 11, 8), [over_twee_weken], diensten).regels[0].herkomst == "deels geschat"
    assert _stand(date(2026, 11, 8), [onbekend], diensten).regels[0].herkomst == "geschat"


def test_dagen_voor_de_startdatum_bepalen_de_herkomst_niet():
    # De eerste week is geschat en valt vóór de start; alleen de tweede telt.
    diensten = _werkweek(date(2026, 11, 9))
    over_de_start = _vrij(date(2026, 11, 2), date(2026, 11, 15))
    stand = _stand(date(2026, 11, 15), [over_de_start], diensten, start=date(2026, 11, 9))
    assert stand.opgenomen == Decimal("30.00")
    assert stand.regels[0].herkomst == "uit het rooster"


def test_lege_week_na_een_bekende_week_blijft_een_schatting():
    """Een week zonder dienst is niet hetzelfde als een vrije dag.

    Of MyManus die week nog niet heeft, of de diensten van het rooster
    haalde, is niet te zien. Daarom geen nul, maar de schatting.
    """
    diensten = [_dienst(date(2026, 11, 2), 9 * 60, 16 * 60 + 30, 450)]
    stand = _stand(
        date(2026, 11, 13),
        [_vrij(date(2026, 11, 9), date(2026, 11, 13))],
        diensten,
    )
    assert stand.opgenomen == Decimal("30.00")


def test_deel_van_de_dag_is_het_overlappende_stuk_van_de_dienst():
    dag = date(2026, 10, 6)
    # 18:00 tot het eind van de dienst om 21:00, pauze naar rato van 450/480.
    stand = _stand(
        dag,
        [_vrij(dag, gedeeltelijk=True, van_minuten=18 * 60, tot_minuten=23 * 60 + 59)],
        [_dienst(dag, 13 * 60, 21 * 60, 450)],
    )
    assert stand.opgenomen == rond_uren(Decimal(450) * Decimal(180) / Decimal(480) / Decimal(60))

    # Zonder rooster blijft het de klokduur, niet meer dan een contractdag.
    kaal = _stand(
        dag,
        [_vrij(dag, gedeeltelijk=True, van_minuten=18 * 60, tot_minuten=23 * 60 + 59)],
    )
    assert kaal.opgenomen == rond_uren(Decimal(359) / Decimal(60))


def _reeks_met_tijd(van, tot, van_minuten, tot_minuten, **extra):
    return _vrij(van, tot, gedeeltelijk=True, van_minuten=van_minuten, tot_minuten=tot_minuten, **extra)


def _dagdiensten(*dagen):
    """09:00 tot 18:00 met een uur pauze: acht uur."""
    return [_dienst(dag, 9 * 60, 18 * 60, 480) for dag in dagen]


ZATERDAG, ZONDAG, MAANDAG = date(2026, 10, 10), date(2026, 10, 11), date(2026, 10, 12)


def test_verlof_met_kloktijden_over_dagen_is_een_doorlopende_periode():
    diensten = _dagdiensten(ZATERDAG, ZONDAG, MAANDAG)
    # Maandag van 9 tot 12 is drie van de negen klokuren.
    ochtend = Decimal(8) * 3 / Decimal(9)

    # Zaterdag om 18:00 is de dienst al klaar; zondag is een hele dag.
    vanaf_avond = _stand(MAANDAG, [_reeks_met_tijd(ZATERDAG, MAANDAG, 18 * 60, 12 * 60)], diensten)
    assert vanaf_avond.opgenomen == rond_uren(8 + ochtend)
    assert vanaf_avond.regels[0].herkomst == "uit het rooster"

    # Vanaf 00:00 is ook de zaterdag heel.
    vanaf_begin = _stand(MAANDAG, [_reeks_met_tijd(ZATERDAG, MAANDAG, 0, 12 * 60)], diensten)
    assert vanaf_begin.opgenomen == rond_uren(16 + ochtend)

    # Een eindtijd later dan de begintijd is geen venster dat elke dag terugkomt.
    overdag = _stand(MAANDAG, [_reeks_met_tijd(ZATERDAG, MAANDAG, 12 * 60, 15 * 60)], diensten)
    assert overdag.opgenomen == rond_uren(Decimal(8) * 6 / 9 + 8 + Decimal(8) * 6 / 9)


def test_periode_van_twee_dagen_heeft_geen_hele_dag_ertussen():
    diensten = _dagdiensten(ZONDAG, MAANDAG)
    stand = _stand(MAANDAG, [_reeks_met_tijd(ZONDAG, MAANDAG, 15 * 60, 12 * 60)], diensten)
    assert stand.opgenomen == rond_uren(Decimal(8) * 3 / 9 + Decimal(8) * 3 / 9)


def test_eind_van_de_periode_op_middernacht():
    # Een dienst tot 24:00, zodat ook de laatste minuut van de dag telt.
    diensten = [_dienst(dag, 16 * 60, 24 * 60, 480) for dag in (ZONDAG, MAANDAG)]
    for eind in (None, 23 * 60 + 59):
        hele_laatste_dag = _stand(MAANDAG, [_reeks_met_tijd(ZONDAG, MAANDAG, 20 * 60, eind)], diensten)
        assert hele_laatste_dag.opgenomen == Decimal("12.00")
    # Tot 00:00 op maandag: van die dag is niets verlof.
    tot_middernacht = _stand(MAANDAG, [_reeks_met_tijd(ZONDAG, MAANDAG, 20 * 60, 0)], diensten)
    assert tot_middernacht.opgenomen == Decimal("4.00")


def test_periode_met_kloktijden_telt_tot_de_peildatum():
    diensten = _dagdiensten(ZATERDAG, ZONDAG, MAANDAG)
    stand = _stand(ZONDAG, [_reeks_met_tijd(ZATERDAG, MAANDAG, 18 * 60, 12 * 60)], diensten)
    assert stand.opgenomen == Decimal("8.00")
    assert stand.goedgekeurd_later == rond_uren(Decimal(8) * 3 / 9)


def test_periode_met_kloktijden_zonder_rooster_schat_per_dag():
    # Dinsdag vanaf 20:00 vier uur, woensdag een contractdag van zes, donderdag tot 05:00.
    dinsdag, donderdag = date(2026, 11, 3), date(2026, 11, 5)
    stand = _stand(donderdag, [_reeks_met_tijd(dinsdag, donderdag, 20 * 60, 5 * 60)])
    assert stand.opgenomen == Decimal("15.00")
    assert stand.regels[0].herkomst == "geschat"


def test_mymanus_uren_winnen_van_een_periode_met_kloktijden():
    diensten = _dagdiensten(ZATERDAG, ZONDAG, MAANDAG)
    verlof = _reeks_met_tijd(ZATERDAG, MAANDAG, 18 * 60, 12 * 60, minuten=600)
    assert _stand(MAANDAG, [verlof], diensten).opgenomen == Decimal("10.00")
    assert _stand(MAANDAG, [verlof], diensten).regels[0].herkomst == "uit MyManus"
    # Zondag weegt acht uur en de maandagochtend acht derde: drie kwart op zondag.
    assert _stand(ZONDAG, [verlof], diensten).opgenomen == Decimal("7.50")


def test_hele_dagen_binnen_een_periode_met_kloktijden_horen_niet_bij_het_patroon():
    # Woensdag is de enige hele dag; de dienst daar zegt niets over gewone weken.
    dinsdag, woensdag, donderdag = date(2026, 11, 3), date(2026, 11, 4), date(2026, 11, 5)
    diensten = _dagdiensten(dinsdag, woensdag, donderdag)
    verlof = _reeks_met_tijd(dinsdag, donderdag, 15 * 60, 12 * 60)
    # De week erna is nog niet bekend: de dinsdag krijgt een schatting, de woensdag niet.
    erna = [_vrij(date(2026, 11, 10)), _vrij(date(2026, 11, 11))]
    stand = _stand(date(2026, 11, 15), [verlof, *erna], diensten)
    assert [regel.van for regel in stand.regels] == [dinsdag, date(2026, 11, 10)]


def test_mymanus_uren_gaan_voor_ook_als_het_rooster_bekend_is():
    dag = date(2026, 11, 6)
    stand = _stand(
        dag,
        [_vrij(dag, minuten=120)],
        [_dienst(date(2026, 11, 2), 9 * 60, 16 * 60 + 30, 450)],
    )
    assert stand.opgenomen == Decimal("2.00")
    assert stand.regels[0].herkomst == "uit MyManus"


def test_weekend_zonder_dienst_telt_niet():
    stand = _stand(date(2026, 10, 12), [_vrij(date(2026, 10, 10), date(2026, 10, 11))])
    assert stand.opgenomen == Decimal("0.00")
    assert stand.regels == ()


def test_zonder_contract_en_zonder_dienst_is_een_dag_nul():
    stand = _stand(date(2026, 10, 5), [_vrij(date(2026, 10, 5))], perioden=[])
    assert stand.opgenomen == Decimal("0.00")


def test_opties_vervangen_de_standaard_en_ongeldig_valt_terug():
    assert opslag.verlof_opbouw_uren() == Decimal("144")
    assert opslag.verlof_vanaf() == START
    pad = pathlib.Path(opslag.DATA_DIR) / "options.json"
    pad.write_text(json.dumps({"verlof_opbouw_uren": "100,5", "verlof_vanaf": "2027-03-01"}), encoding="utf-8")
    assert opslag.verlof_opbouw_uren() == Decimal("100.5")
    assert opslag.verlof_vanaf() == date(2027, 3, 1)
    pad.write_text(json.dumps({"verlof_opbouw_uren": "geen", "verlof_vanaf": "morgen"}), encoding="utf-8")
    assert opslag.verlof_opbouw_uren() == Decimal("144")
    assert opslag.verlof_vanaf() == START
    pad.write_text(json.dumps({"verlof_opbouw_uren": -5}), encoding="utf-8")
    assert opslag.verlof_opbouw_uren() == Decimal("144")


def test_bestaande_verloftabel_krijgt_een_kolom_voor_de_uren():
    with opslag.verbinding() as conn:
        conn.execute("ALTER TABLE verlof DROP COLUMN uren_minuten")
    try:
        opslag.init_db()
        with opslag.verbinding() as conn:
            kolommen = {rij[1] for rij in conn.execute("PRAGMA table_info(verlof)")}
        assert "uren_minuten" in kolommen
    finally:
        opslag.init_db()


def test_configuratie_noemt_de_verlofopties_en_de_versie():
    tekst = pathlib.Path(__file__).resolve().parents[2].joinpath("rooster_app", "config.yaml").read_text(encoding="utf-8")
    assert 'verlof_opbouw_uren: 144.0' in tekst
    assert 'verlof_vanaf: "2026-10-01"' in tekst
    assert "float(0,1000)" in tekst


def _pagina(client, query=""):
    return client.get(f"/verlof{query}", headers=INGRESS).get_data(as_text=True)


def test_verlofpagina_toont_negatief_saldo_en_saldo_op_datum(client, monkeypatch):
    monkeypatch.setattr("main.vandaag", lambda: date(2026, 10, 12))
    # Beide klokken vast: anders klopt deze test alleen in 2026.
    monkeypatch.setattr("main.nu", lambda: datetime(2026, 10, 12, 12, 0))
    opslag.vervang_verlof_van_jaren([2026], [
        {
            "van": date(2026, 10, 5),
            "tot": date(2026, 10, 5),
            "code": "V",
            "omschrijving": "",
            "uniek": "verlof-id-5@rooster-app",
            "aangevraagd": False,
            "uren_minuten": 360,
        },
        {
            "van": date(2026, 12, 21),
            "tot": date(2026, 12, 24),
            "code": "V",
            "omschrijving": "",
            "uniek": "verlof-id-21@rooster-app",
            "aangevraagd": True,
        },
    ])
    nu = _stand(date(2026, 10, 12), [
        _vrij(date(2026, 10, 5), minuten=360),
        _vrij(date(2026, 12, 21), date(2026, 12, 24), aangevraagd=True),
    ])
    html = _pagina(client)
    assert "Saldo op datum" in html
    assert 'name="op"' in html
    assert "In de min" in html
    assert "negatief" in html
    assert _uren_kort(nu.saldo) in html
    assert "geschat" in html
    assert "telt nog niet mee" in html

    einde = _stand(date(2026, 12, 31), [
        _vrij(date(2026, 10, 5), minuten=360),
        _vrij(date(2026, 12, 21), date(2026, 12, 24), aangevraagd=True),
    ])
    later = _pagina(client, "?op=2026-12-31")
    assert f"{_uren_kort(einde.verwacht)} uur" in later
    assert "telt nog niet mee" not in later
    assert "Verwacht op do 31 dec" in later

    saldo = client.get("/saldo", headers=INGRESS).get_data(as_text=True)
    assert 'href="/verlof"' in saldo


def _verlofrij(van, tot, uniek):
    return {"van": van, "tot": tot, "code": "V", "omschrijving": "", "uniek": f"{uniek}@rooster-app", "aangevraagd": False}


def test_verlofpagina_telt_vrije_dagen_in_een_bekende_week_niet_mee(client, monkeypatch):
    monkeypatch.setattr("main.vandaag", lambda: date(2026, 11, 8))
    maandag = date(2026, 11, 2)
    opslag.vervang_week(maandag, date(2026, 11, 8), _werkweek(maandag))
    opslag.vervang_verlof_van_jaren([2026], [_verlofrij(maandag, date(2026, 11, 8), "verlof-id-week")])
    html = _pagina(client)
    assert "<strong>30 u</strong>" in html
    assert "· geschat" not in html


def test_verlofpagina_schat_een_week_met_alleen_een_komende_dienst(client, monkeypatch):
    monkeypatch.setattr("main.vandaag", lambda: date(2026, 11, 15))
    opslag.vervang_week(date(2026, 11, 2), date(2026, 11, 8), _werkweek(date(2026, 11, 2)))
    opslag.bewaar_diensten(_werkweek(date(2026, 11, 9), (0,)))
    opslag.vervang_verlof_van_jaren([2026], [_verlofrij(date(2026, 11, 9), date(2026, 11, 15), "verlof-id-week")])
    html = _pagina(client)
    assert "<strong>30 u</strong>" in html
    assert "· deels geschat" in html


def test_verlofpagina_gebruikt_de_add_on_opties(client, monkeypatch):
    monkeypatch.setattr("main.vandaag", lambda: date(2027, 4, 1))
    pad = pathlib.Path(opslag.DATA_DIR) / "options.json"
    pad.write_text(
        json.dumps({"verlof_opbouw_uren": 100, "verlof_vanaf": "2027-03-01"}),
        encoding="utf-8",
    )
    html = _pagina(client)
    assert "Je bouwt 100 uur per jaar op, vanaf 1 maart 2027." in html


def test_verlof_zonder_ingress_blijft_dicht(client):
    assert client.get("/verlof").status_code == 403


def test_saldo_begint_bij_de_verlofstand_van_de_afgesloten_maand():
    """Verlof dat MyManus van het plus/min aftrok, gaat niet nog eens van het verlof."""
    verloven = [
        _vrij(date(2026, 11, 10), minuten=480),
        # Een reeks over de maandgrens: alleen het deel daarna telt nog.
        _vrij(date(2026, 11, 30), date(2026, 12, 1), minuten=960),
    ]
    gewoon = _stand(date(2026, 12, 31), verloven)
    vanaf = _stand(date(2026, 12, 31), verloven, manus_stand=(date(2026, 11, 30), Decimal("20")))
    opbouw = rond_uren(opbouw_uren(date(2026, 12, 1), date(2026, 12, 31), JAARUREN))
    assert gewoon.opgenomen == Decimal("24.00")
    assert vanaf.begin_dag == date(2026, 11, 30)
    assert vanaf.opgebouwd == opbouw
    assert vanaf.opgenomen == Decimal("8.00")
    assert vanaf.saldo == Decimal("20") + opbouw - Decimal("8.00")
    # De lijst blijft heel: ouder verlof is opgenomen, niet "telt nog niet mee".
    assert [regel.meegeteld for regel in vanaf.regels] == [Decimal("8.00"), Decimal("16.00")]


def test_een_verlofstand_buiten_de_telling_doet_niet_mee():
    verloven = [_vrij(date(2026, 10, 5), minuten=360)]
    gewoon = _stand(date(2026, 10, 20), verloven)
    voor_de_start = _stand(date(2026, 10, 20), verloven, manus_stand=(date(2026, 9, 30), Decimal("50")))
    na_de_peildatum = _stand(date(2026, 10, 20), verloven, manus_stand=(date(2026, 10, 31), Decimal("50")))
    assert voor_de_start == gewoon
    assert na_de_peildatum == gewoon


def test_laatste_manus_stand_neemt_de_nieuwste_periode_met_een_stand():
    assert laatste_manus_stand([]) is None
    assert laatste_manus_stand([
        {"tot": date(2026, 10, 31), "manus_verlof_minuten": 600},
        {"tot": date(2026, 11, 30), "manus_verlof_minuten": 0},
        {"tot": date(2026, 12, 31), "manus_verlof_minuten": None},
    ]) == (date(2026, 11, 30), Decimal("0.00"))


def test_verlofpagina_toont_de_stand_van_mymanus(client, monkeypatch):
    monkeypatch.setattr("main.vandaag", lambda: date(2026, 11, 20))
    opslag.bewaar_samenvatting({
        "periode_id": 1001, "naam": "oktober 2026",
        "van": date(2026, 10, 1), "tot": date(2026, 10, 31), "jaar": 2026,
        "gerealiseerd_minuten": 7200, "manus_verlof_minuten": 20 * 60,
    })
    html = _pagina(client)
    assert "Stand in MyManus, za 31 okt" in html
    assert "Opgebouwd daarna" in html
