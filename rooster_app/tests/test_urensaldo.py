"""Urensaldo met verzonnen uren. Geen loonstrook, geen persoon.

Het uurloon is 15, verzonnen. De tests controleren de formule: contracturen
naar rato, afgesloten maanden uit de samenvatting, de rest uit het rooster,
en een jaar dat weer op nul begint.
"""
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import opslag
from conftest import INGRESS
from salaris import contracturen_per_maand, periode_uit_dict, standaard_periode_dicts
from synchronisatie import samenvatting_uit
from urensaldo import jaarsaldo

AMSTERDAM = ZoneInfo("Europe/Amsterdam")
VANDAAG = date(2026, 10, 10)


def _vast(vanaf, tot=None, uren="30", loon="15", naam="Parttime"):
    rij = standaard_periode_dicts()[1]
    rij["naam"] = naam
    rij["geldig_vanaf"] = vanaf.isoformat()
    rij["geldig_tot"] = "" if tot is None else tot.isoformat()
    rij["uren_per_week"] = uren
    rij["uurloon"] = loon
    rij["vast_maandloon"] = True
    # Deze tests gaan over uren tegen het contract. De toeslag in tijd
    # heeft een eigen test, anders telt een onrealistische dienst van
    # 140 uur nog avonduren mee.
    rij["toeslag_in_tijd"] = False
    return periode_uit_dict(rij)


def _hulpkracht():
    return periode_uit_dict(standaard_periode_dicts()[0])


def _dienst(dag, minuten, uniek):
    return {
        "datum": dag,
        "start_minuten": 9 * 60,
        "eind_minuten": 9 * 60 + minuten,
        "pauze_minuten": 0,
        "totaal_minuten": minuten,
        "winkel": "Bouwmarkt Voorbeeld",
        "afdeling": "Verkoop",
        "afdeling_id": 1,
        "pauzes": [],
        "uniek": uniek,
    }


def _verlof(van, tot):
    return {
        "van": van,
        "tot": tot,
        "gedeeltelijk": False,
        "code": "V",
        "omschrijving": "Vakantie",
        "uniek": f"verlof-{van.isoformat()}",
    }


def _overzicht(perioden, diensten=None, verloven=None, samenvattingen=None, jaar=2026, vandaag=VANDAAG):
    return jaarsaldo(
        jaar,
        perioden,
        diensten or [],
        verloven or [],
        samenvattingen or [],
        vandaag,
    )


def _maak_week_bekend(maandag):
    """Alsof het weekrooster binnen is, zonder er uren bij te zetten."""
    with opslag.verbinding() as conn:
        opslag._zet_roosterweek(conn, maandag)


def _maand(overzicht, maand):
    return next(rij for rij in overzicht.maanden if rij.maand == maand)


def test_eerste_maand_telt_naar_rato_en_negeert_uren_ervoor():
    """15 oktober is dag 15 van 31. Contracturen × 17/31, niet de volle 130.

    Een dienst en een vrije dag vóór de start horen er niet bij. Verlof
    erna zonder dienst telt alleen als die weekdag elders gewerkt wordt.
    """
    periode = _vast(date(2026, 10, 15))
    overzicht = _overzicht(
        [periode],
        diensten=[
            _dienst(date(2026, 10, 10), 8 * 60, "ervoor"),
            _dienst(date(2026, 10, 16), 450, "vrijdag"),
            _dienst(date(2026, 10, 20), 8 * 60, "dinsdag"),
        ],
        verloven=[
            _verlof(date(2026, 10, 14), date(2026, 10, 14)),
            _verlof(date(2026, 10, 21), date(2026, 10, 21)),
        ],
    )
    oktober = _maand(overzicht, 10)
    assert oktober.naar_rato
    assert oktober.contracturen == Decimal("71.29")
    assert oktober.contracturen != contracturen_per_maand(periode)
    # 21 oktober is woensdag. Het rooster heeft alleen vrijdag en dinsdag,
    # dus die lege verlofdag krijgt geen verzonnen uren.
    assert oktober.gewerkt == Decimal("15.50")
    assert oktober.plusmin == Decimal("-55.79")
    assert oktober.status == "gepland"
    assert oktober.cumulatief == Decimal("-55.79")
    assert overzicht.regel_voor(10).gepland_uren == Decimal("-55.79")
    assert overzicht.regel_voor(10).heeft_gepland


def test_volle_maand_blijft_weekuren_maal_52_gedeeld_door_12():
    periode = _vast(date(2026, 10, 1))
    overzicht = _overzicht([periode], vandaag=date(2026, 10, 10))
    oktober = _maand(overzicht, 10)
    assert not oktober.naar_rato
    assert oktober.contracturen == Decimal("130.00")


def test_afgesloten_maand_komt_uit_mymanus_en_geplande_uit_het_rooster():
    """September is dicht. Een dienst in september telt niet nog een keer.

    Oktober staat nog op het rooster. Het saldo van MyManus blijft ernaast
    en wordt niet bij het onze opgeteld.
    """
    periode = _vast(date(2026, 9, 1))
    september = {
        "periode_id": 9001,
        "naam": "september 2026",
        "van": date(2026, 9, 1),
        "tot": date(2026, 9, 30),
        "jaar": 2026,
        "gerealiseerd_minuten": 130 * 60,
        "compensatie_minuten": 0,
        "plusmin_minuten": 90,
        "verlof_minuten": 10 * 60,
        "toeslagen": 0,
        "manus_begin_minuten": 210,
        "manus_eind_minuten": 300,
    }
    overzicht = _overzicht(
        [periode],
        diensten=[
            _dienst(date(2026, 9, 3), 40 * 60, "september-negeren"),
            _dienst(date(2026, 10, 6), 140 * 60, "oktober"),
        ],
        samenvattingen=[september],
    )
    dicht = _maand(overzicht, 9)
    open_maand = _maand(overzicht, 10)
    assert dicht.status == "definitief"
    # Het verlof zit in de gerealiseerde uren en telt niet nog een keer.
    assert dicht.gewerkt == Decimal("130.00")
    assert dicht.verlof == Decimal("10.00")
    assert dicht.zonder_verlof == Decimal("120.00")
    # plusMinusGained is 90 minuten, niet gerealiseerd plus verlof min contract.
    assert dicht.plusmin == Decimal("1.50")
    assert dicht.manus_plusmin == Decimal("1.50")
    assert dicht.manus_eind == Decimal("5.00")
    assert dicht.cumulatief == Decimal("1.50")
    assert dicht.cumulatief != dicht.manus_eind

    assert open_maand.status == "gepland"
    assert open_maand.gewerkt == Decimal("140.00")
    assert open_maand.plusmin == Decimal("10.00")
    assert open_maand.cumulatief == Decimal("11.50")
    assert open_maand.manus_eind is None

    t_m_oktober = overzicht.regel_voor(10)
    assert t_m_oktober.cumulatief == Decimal("11.50")
    assert t_m_oktober.gepland_uren == Decimal("10.00")
    assert t_m_oktober.manus_uren == Decimal("5.00")
    assert t_m_oktober.manus_maand == "september"
    assert t_m_oktober.indicatie == Decimal("172.50")
    assert t_m_oktober.cumulatief != t_m_oktober.manus_uren

    t_m_september = overzicht.regel_voor(9)
    assert not t_m_september.heeft_gepland
    assert t_m_september.manus_maand is None
    assert t_m_september.manus_uren == Decimal("5.00")

    assert _maand(overzicht, 11).status == "geen rooster"
    assert _maand(overzicht, 11).cumulatief is None
    assert overzicht.projectie == Decimal("11.50")
    assert overzicht.projectie_gepland == Decimal("10.00")
    assert overzicht.rooster_zin == (
        "November en december hebben nog geen rooster en zitten niet in dit getal."
    )
    assert all(rij.maand >= 9 for rij in overzicht.maanden)


def test_afgesloten_deel_van_de_maand_houdt_de_contracturen_naar_rato():
    periode = _vast(date(2026, 10, 15))
    overzicht = _overzicht(
        [periode],
        diensten=[_dienst(date(2026, 10, 20), 8 * 60, "rooster")],
        samenvattingen=[{
            "periode_id": 1001,
            "naam": "oktober 2026",
            "van": date(2026, 10, 15),
            "tot": date(2026, 10, 31),
            "jaar": 2026,
            "gerealiseerd_minuten": 40 * 60,
            "plusmin_minuten": None,
            "verlof_minuten": 0,
            "manus_eind_minuten": None,
        }],
    )
    oktober = _maand(overzicht, 10)
    assert oktober.status == "definitief"
    assert oktober.contracturen == Decimal("71.29")
    assert oktober.gewerkt == Decimal("40.00")
    assert oktober.plusmin == Decimal("-31.29")


def test_twee_contracten_in_een_maand_tellen_allebei_naar_rato():
    eerste = _vast(date(2026, 10, 1), date(2026, 10, 15), uren="20", naam="Eerste")
    tweede = _vast(date(2026, 10, 16), uren="30", naam="Tweede")
    overzicht = _overzicht([eerste, tweede])
    oktober = _maand(overzicht, 10)
    assert oktober.naar_rato
    assert oktober.contracturen == Decimal("109.03")


def test_saldo_begint_in_januari_opnieuw():
    periode = _vast(date(2026, 12, 1))
    samenvatting = {
        "periode_id": 1201,
        "naam": "december 2026",
        "van": date(2026, 12, 1),
        "tot": date(2026, 12, 31),
        "jaar": 2026,
        "gerealiseerd_minuten": 134 * 60,
        "plusmin_minuten": 4 * 60,
        "verlof_minuten": 0,
        "manus_eind_minuten": 4 * 60,
    }
    dienst = [_dienst(date(2027, 1, 4), 8 * 60, "januari")]
    einde = _overzicht([periode], samenvattingen=[samenvatting], jaar=2026)
    begin = _overzicht([periode], diensten=dienst, samenvattingen=[samenvatting], jaar=2027)
    assert _maand(einde, 12).plusmin == Decimal("4.00")
    assert _maand(einde, 12).cumulatief == Decimal("4.00")
    assert [rij.maand for rij in einde.maanden] == [12]
    januari = _maand(begin, 1)
    assert januari.status == "gepland"
    assert januari.plusmin == Decimal("-122.00")
    assert januari.cumulatief == Decimal("-122.00")
    assert all(rij.jaar == 2027 for rij in begin.maanden)
    assert begin.regel_voor(1).cumulatief == Decimal("-122.00")


def test_zonder_vast_maandloon_is_er_geen_saldo():
    overzicht = _overzicht(
        [_hulpkracht(), _vast(date(2026, 10, 1))],
        diensten=[_dienst(date(2026, 9, 8), 8 * 60, "hulpkracht")],
    )
    assert [rij.maand for rij in overzicht.maanden] == [10, 11, 12]
    assert overzicht.regel_voor(9) is None


def test_lopende_maand_zonder_diensten_telt_wel_mee():
    overzicht = _overzicht([_vast(date(2026, 10, 1))])
    oktober = _maand(overzicht, 10)
    assert oktober.status == "gepland"
    assert oktober.gewerkt == Decimal("0.00")
    assert oktober.plusmin == Decimal("-130.00")
    assert _maand(overzicht, 11).status == "geen rooster"
    assert overzicht.projectie == Decimal("-130.00")


def test_manus_saldo_blijft_bewaard_zonder_de_ruwe_lijst():
    payload = {
        "selectedPeriod": {
            "id": 4242,
            "fromDate": 46264,
            "toDate": 46293,
            "year": 2026,
            "name": "september 2026",
        },
        "realizedHours": 120 * 60,
        "compensationGained": 0,
        "plusMinusGained": 90,
        "vacationUsed": 0,
        "allowances": 0,
        "balances": [
            {"name": "Verlof", "beginBalance": 1000, "endBalance": 900},
            {
                "name": "Plus/min",
                "beginBalance": {"hours": 0},
                "endBalance": {"hours": 300},
            },
        ],
        "weeks": [{"week": 36, "realizedHours": 2400}],
    }
    opgeslagen = samenvatting_uit(payload)
    assert "balances" not in opgeslagen
    assert "weeks" not in opgeslagen
    assert opgeslagen["manus_begin_minuten"] == 0
    assert opgeslagen["manus_eind_minuten"] == 300
    assert opgeslagen["manus_verlof_minuten"] == 900
    opslag.bewaar_samenvatting(opgeslagen)
    terug = opslag.alle_samenvattingen()[0]
    assert terug["manus_begin_minuten"] == 0
    assert terug["manus_eind_minuten"] == 300
    assert terug["manus_verlof_minuten"] == 900
    assert "balances" not in terug


def test_verlofsaldo_van_mymanus_wordt_niet_het_urensaldo():
    alleen_verlof = samenvatting_uit({
        "selectedPeriod": {"id": 1, "name": "oktober 2026", "fromDate": 46294, "toDate": 46324, "year": 2026},
        "realizedHours": 0,
        "balances": [{"name": "Vakantie", "beginBalance": 100, "endBalance": 80}],
    })
    assert alleen_verlof["manus_begin_minuten"] is None
    assert alleen_verlof["manus_eind_minuten"] is None

    twee_onbekend = samenvatting_uit({
        "selectedPeriod": {"id": 2, "name": "oktober 2026", "fromDate": 46294, "toDate": 46324, "year": 2026},
        "realizedHours": 0,
        "balances": [
            {"name": "verzonnen", "beginBalance": 10, "endBalance": 20},
            {"name": "ook verzonnen", "beginBalance": 30, "endBalance": 40},
        ],
    })
    assert twee_onbekend["manus_eind_minuten"] is None


def test_bestaande_database_krijgt_de_saldo_kolommen():
    with opslag.verbinding() as conn:
        conn.execute("ALTER TABLE periodesamenvatting DROP COLUMN manus_begin_minuten")
        conn.execute("ALTER TABLE periodesamenvatting DROP COLUMN manus_eind_minuten")
        conn.execute("ALTER TABLE periodesamenvatting DROP COLUMN manus_verlof_minuten")
    opslag.init_db()
    opslag.bewaar_samenvatting({
        "periode_id": 7,
        "naam": "augustus 2026",
        "van": date(2026, 8, 1),
        "tot": date(2026, 8, 31),
        "jaar": 2026,
        "gerealiseerd_minuten": 60,
        "plusmin_minuten": None,
        "verlof_minuten": 0,
    })
    terug = opslag.alle_samenvattingen()[0]
    assert terug["manus_begin_minuten"] is None
    assert terug["manus_eind_minuten"] is None


def _nu():
    return datetime(2026, 10, 10, 12, 0, tzinfo=AMSTERDAM)


def test_maandscherm_en_saldopagina_tonen_het_jaar(monkeypatch, client):
    import main

    monkeypatch.setattr(main, "nu", _nu)
    opslag.vervang_perioden([{
        **standaard_periode_dicts()[1],
        "geldig_vanaf": "2026-09-01",
        "geldig_tot": "",
        "uren_per_week": "30",
        "uurloon": "15",
        "vast_maandloon": True,
        "toeslag_in_tijd": False,
    }])
    opslag.bewaar_samenvatting({
        "periode_id": 9001,
        "naam": "september 2026",
        "van": date(2026, 9, 1),
        "tot": date(2026, 9, 30),
        "jaar": 2026,
        "gerealiseerd_minuten": 120 * 60,
        "compensatie_minuten": 0,
        "plusmin_minuten": 90,
        "verlof_minuten": 10 * 60,
        "toeslagen": 0,
        "manus_begin_minuten": 210,
        "manus_eind_minuten": 300,
    })
    opslag.bewaar_diensten([_dienst(date(2026, 10, 6), 140 * 60, "oktober-pagina")])
    _maak_week_bekend(date(2026, 10, 26))

    maand = client.get("/?maand=2026-10", headers=INGRESS)
    html = maand.get_data(as_text=True)
    assert maand.status_code == 200
    # 140 uur op het rooster tegen 130 contracturen.
    assert "<strong>+10</strong>" in html
    assert 'href="/saldo?jaar=2026"' in html

    saldo = client.get("/saldo?jaar=2026", headers=INGRESS)
    saldo_html = saldo.get_data(as_text=True)
    assert saldo.status_code == 200
    assert "Saldo 2026" in saldo_html
    assert '<span class="getal">+11,5 u</span>' in saldo_html
    assert "Tot en met oktober, waarvan +10 gepland" in saldo_html
    assert "naar rato" not in saldo_html
    assert "<span>Plus/min in MyManus</span><strong>+1,5</strong>" in saldo_html
    assert "<span>Saldo in MyManus</span><strong>+5</strong>" in saldo_html
    assert "€ 172,50" in saldo_html
    assert "november<small>geen rooster" in saldo_html
    assert "uiterlijk eind december verrekend" in saldo_html

    volgend = client.get("/saldo?jaar=2027", headers=INGRESS).get_data(as_text=True)
    assert "Saldo 2027" in volgend
    assert "+11,5" not in volgend
    assert "geen rooster" in volgend
    # Het verlofsaldo is van vandaag en hoort niet bij een ander jaar.
    assert "<h2>Verlof</h2>" not in volgend


def test_deels_begonnen_maand_staat_op_het_saldoscherm(monkeypatch, client):
    import main

    monkeypatch.setattr(main, "nu", _nu)
    opslag.vervang_perioden([{
        **standaard_periode_dicts()[1],
        "geldig_vanaf": "2026-10-15",
        "geldig_tot": "",
        "uren_per_week": "30",
        "uurloon": "15",
        "vast_maandloon": True,
        "toeslag_in_tijd": False,
    }])
    opslag.bewaar_diensten([
        _dienst(date(2026, 10, 10), 8 * 60, "ervoor"),
        _dienst(date(2026, 10, 16), 450, "erna"),
    ])
    _maak_week_bekend(date(2026, 10, 26))
    html = client.get("/saldo?jaar=2026", headers=INGRESS).get_data(as_text=True)
    assert "<span>Contract, naar rato</span><strong>−71,29</strong>" in html
    assert "gepland" in html


def test_verlof_op_het_rooster_telt_niet_dubbel_in_het_saldo():
    periode = _vast(date(2026, 10, 1))
    dienst = _dienst(date(2026, 10, 21), 6 * 60, "verlof-op-rooster")
    dienst["uurcode"] = "V"
    dienst["uurcode_naam"] = "Verlof"
    dienst["aanwezig"] = False
    overzicht = _overzicht(
        [periode],
        diensten=[dienst],
        verloven=[_verlof(date(2026, 10, 21), date(2026, 10, 21))],
    )
    oktober = _maand(overzicht, 10)
    assert oktober.gewerkt == Decimal("6.00")
    assert oktober.plusmin == Decimal("-124.00")


def test_verlofweek_met_vier_diensten_telt_geen_lege_vrijdag():
    periode = _vast(date(2026, 11, 1))
    diensten = []
    for dag in (2, 3, 4, 5):
        dienst = _dienst(date(2026, 11, dag), 450, f"verlof-{dag}")
        dienst["uurcode"] = "V"
        dienst["uurcode_naam"] = "Verlof"
        dienst["aanwezig"] = False
        diensten.append(dienst)
    diensten.append(_dienst(date(2026, 11, 9), 450, "maandag-erna"))
    # Een gewone vrijdag buiten het verlof. Zonder de dienstcheck zou de
    # lege vrijdag in de verlofweek dan alsnog uren krijgen.
    diensten.append(_dienst(date(2026, 11, 13), 450, "vrijdag-erna"))
    overzicht = _overzicht(
        [periode],
        diensten=diensten,
        verloven=[_verlof(date(2026, 11, 2), date(2026, 11, 8))],
        vandaag=date(2026, 11, 10),
    )
    november = _maand(overzicht, 11)
    # Vier verlofdiensten, de maandag en de vrijdag erna. Geen 6 uur
    # extra voor de lege vrijdag in de verlofweek.
    assert november.gewerkt == Decimal("45.00")
    assert november.plusmin == Decimal("-85.00")


def test_toeslag_in_tijd_gaat_naar_het_saldo():
    rij = standaard_periode_dicts()[1]
    rij["geldig_vanaf"] = "2026-10-01"
    rij["geldig_tot"] = ""
    rij["uren_per_week"] = "30"
    rij["uurloon"] = "15"
    rij["vast_maandloon"] = True
    rij["toeslag_in_tijd"] = True
    periode = periode_uit_dict(rij)
    # Zondag 11 oktober 2026, 09:00-17:00: 8 uur à 50% is 4 uur toeslag.
    dienst = {
        "datum": date(2026, 10, 11),
        "start_minuten": 9 * 60,
        "eind_minuten": 17 * 60,
        "pauze_minuten": 0,
        "totaal_minuten": 8 * 60,
        "pauzes": [],
        "uniek": "zondag",
        "aanwezig": True,
    }
    overzicht = _overzicht([periode], diensten=[dienst])
    oktober = _maand(overzicht, 10)
    assert oktober.gewerkt == Decimal("8.00")
    assert oktober.toeslag_uren == Decimal("4")
    assert oktober.plusmin == Decimal("-118.00")


def test_afgesloten_maand_telt_compensatie_bij_plusmin_van_mymanus():
    rij = standaard_periode_dicts()[1]
    rij["geldig_vanaf"] = "2026-09-01"
    rij["uurloon"] = "15"
    rij["vast_maandloon"] = True
    rij["toeslag_in_tijd"] = True
    periode = periode_uit_dict(rij)
    september = {
        "periode_id": 9002,
        "naam": "september 2026",
        "van": date(2026, 9, 1),
        "tot": date(2026, 9, 30),
        "jaar": 2026,
        "gerealiseerd_minuten": 120 * 60,
        "compensatie_minuten": 90,
        "plusmin_minuten": 60,
        "verlof_minuten": 0,
        "manus_begin_minuten": 0,
        "manus_eind_minuten": 150,
    }
    overzicht = _overzicht([periode], samenvattingen=[september], vandaag=date(2026, 10, 10))
    dicht = _maand(overzicht, 9)
    assert dicht.plusmin == Decimal("2.50")
    assert dicht.toeslag_uren == Decimal("1.5")
    # eind = begin + plus/min + compensatie: 0 + 60 + 90 = 150 minuten.
    assert dicht.manus_eind == Decimal("2.50")
    assert dicht.cumulatief == dicht.manus_eind


def test_saldo_telt_lege_verlofreeks_alleen_op_gewone_weekdagen():
    periode = _vast(date(2026, 11, 1))
    # Geen dienst in het verlof. Woensdag 11 november is een gewone werkdag.
    overzicht = _overzicht(
        [periode],
        diensten=[_dienst(date(2026, 11, 11), 6 * 60, "woensdag")],
        verloven=[_verlof(date(2026, 11, 4), date(2026, 11, 4))],
        vandaag=date(2026, 11, 12),
    )
    november = _maand(overzicht, 11)
    # 6 uur dienst plus een verlofweek van 30 uur op de enige gewone werkdag.
    assert november.gewerkt == Decimal("36.00")
    assert november.verlof == Decimal("30.00")
    assert november.plusmin == Decimal("-94.00")


def test_afgesloten_saldo_telt_uitbetaalde_toeslag_niet_mee():
    periode = _vast(date(2026, 9, 1))
    september = {
        "periode_id": 9003,
        "naam": "september 2026",
        "van": date(2026, 9, 1),
        "tot": date(2026, 9, 30),
        "jaar": 2026,
        "gerealiseerd_minuten": 135 * 60,
        "compensatie_minuten": 105,
        "plusmin_minuten": 5 * 60,
        "verlof_minuten": 0,
    }
    overzicht = _overzicht(
        [periode], samenvattingen=[september], vandaag=date(2026, 10, 10)
    )
    dicht = _maand(overzicht, 9)
    assert dicht.toeslag_uren == Decimal("0")
    assert dicht.plusmin == Decimal("5.00")
    assert dicht.cumulatief == Decimal("5.00")


def test_saldo_telt_toeslag_niet_als_hij_wordt_uitbetaald():
    periode = _vast(date(2026, 10, 1))
    dienst = {
        "datum": date(2026, 10, 11),
        "start_minuten": 9 * 60,
        "eind_minuten": 17 * 60,
        "pauze_minuten": 0,
        "totaal_minuten": 8 * 60,
        "pauzes": [],
        "uniek": "zondag-uitbetaald",
        "aanwezig": True,
    }
    overzicht = _overzicht([periode], diensten=[dienst])
    oktober = _maand(overzicht, 10)
    assert oktober.toeslag_uren == Decimal("0")
    assert oktober.plusmin == Decimal("-122.00")


def test_saldo_geeft_geen_toeslag_op_een_afwezige_zondag():
    rij = standaard_periode_dicts()[1]
    rij["geldig_vanaf"] = "2026-10-01"
    rij["uurloon"] = "15"
    rij["vast_maandloon"] = True
    rij["toeslag_in_tijd"] = True
    periode = periode_uit_dict(rij)
    dienst = {
        "datum": date(2026, 10, 11),
        "start_minuten": 9 * 60,
        "eind_minuten": 17 * 60,
        "pauze_minuten": 0,
        "totaal_minuten": 8 * 60,
        "pauzes": [],
        "uniek": "zondag-afwezig",
        "aanwezig": False,
        "uurcode": "V",
        "uurcode_naam": "Verlof",
    }
    overzicht = _overzicht([periode], diensten=[dienst])
    oktober = _maand(overzicht, 10)
    assert oktober.gewerkt == Decimal("8.00")
    assert oktober.toeslag_uren == Decimal("0")
    assert oktober.plusmin == Decimal("-122.00")


def _maandscherm(perioden, diensten, samenvattingen=None, maand=(2026, 10), vandaag=VANDAAG):
    """bouw_maand leest rijen; hier geven we de perioden zelf mee."""
    import overzicht

    origineel = overzicht.perioden_uit_rijen
    overzicht.perioden_uit_rijen = lambda rijen: rijen
    try:
        return overzicht.bouw_maand(*maand, diensten, [], perioden, samenvattingen or [], None, vandaag, 0)
    finally:
        overzicht.perioden_uit_rijen = origineel


def test_contractwissel_midden_in_de_maand_is_geen_twee_volle_maandlonen():
    perioden = [
        _vast(date(2026, 10, 1), date(2026, 10, 15), uren="30"),
        _vast(date(2026, 10, 16), uren="20", naam="Minder uren"),
    ]
    diensten = [_dienst(date(2026, 10, 5), 480, "a"), _dienst(date(2026, 10, 20), 480, "b")]
    scherm = _maandscherm(perioden, diensten)
    eerste, tweede = scherm["werk"]
    # 130 × 15/31 en 86,67 × 16/31.
    assert (eerste.contracturen, tweede.contracturen) == (Decimal("62.90"), Decimal("44.73"))
    assert eerste.basis_bedrag == Decimal("943.50")
    assert tweede.basis_bedrag == Decimal("670.95")
    # Zelfde uitkomst als het saldo, op een cent afronding per contract na.
    verschil = eerste.plusmin + tweede.plusmin - scherm["saldoregel"].cumulatief
    assert abs(verschil) <= Decimal("0.01")


def test_afgesloten_halve_maand_betaalt_alleen_de_dagen_van_het_contract():
    samenvatting = {
        "periode_id": 1, "naam": "oktober 2026",
        "van": date(2026, 10, 1), "tot": date(2026, 10, 31),
        "gerealiseerd_minuten": 60 * 60, "compensatie_minuten": 0,
        "plusmin_minuten": None, "verlof_minuten": 0,
    }
    scherm = _maandscherm([_vast(date(2026, 10, 16))], [], [samenvatting])
    assert scherm["werk"][0].contracturen == Decimal("67.10")


def test_vakantiegeldreservering_hangt_niet_af_van_de_bekeken_maand():
    perioden = [_vast(date(2026, 10, 1))]
    diensten = [_dienst(date(2026, maand, 5), 480, str(maand)) for maand in (10, 11, 12)]
    bedragen = {
        _maandscherm(perioden, diensten, maand=maand, vandaag=date(2026, 12, 31))["vakantiegeld_open"]
        for maand in ((2026, 10), (2026, 12), (2027, 1), (2027, 6))
    }
    # Drie maanden van 130 uur × 15, daarvan 8%.
    assert bedragen == {Decimal("468.00")}


def _weekrooster(van, tot, zonder=()):
    """Maandag tot en met donderdag 7,5 uur: precies 30 uur per week."""
    dagen = [van + timedelta(days=n) for n in range((tot - van).days + 1)]
    return [
        _dienst(dag, 450, dag.isoformat())
        for dag in dagen if dag.weekday() < 4 and dag not in zonder
    ]


def _weken(diensten):
    return {dienst["datum"] - timedelta(days=dienst["datum"].weekday()) for dienst in diensten}


def _saldo(diensten, weken, verloven=(), samenvattingen=(), vandaag=VANDAAG):
    return jaarsaldo(
        2026, [_vast(date(2026, 10, 1))], diensten, list(verloven), list(samenvattingen),
        vandaag, bekende_weken=weken,
    )


def test_half_gepubliceerde_maand_telt_het_contract_tot_het_laatste_rooster():
    diensten = _weekrooster(date(2026, 10, 1), date(2026, 11, 15))
    november = _maand(_saldo(diensten, _weken(diensten)), 11)
    assert november.rooster_tot == date(2026, 11, 15)
    assert november.contracturen == Decimal("65.00")
    assert november.gewerkt == Decimal("60.00")
    assert november.plusmin == Decimal("-5.00")
    # De maand erna heeft niets en telt niet mee.
    assert _maand(_saldo(diensten, _weken(diensten)), 12).status == "geen rooster"


def test_verlof_na_het_laatste_rooster_is_neutraal():
    diensten = _weekrooster(date(2026, 10, 1), date(2026, 11, 15))
    vrij = [_verlof(date(2026, 11, 23), date(2026, 12, 6))]
    met, zonder = (_saldo(diensten, _weken(diensten), v) for v in (vrij, []))
    assert met.projectie == zonder.projectie


def test_verlof_in_een_week_zonder_rooster_maakt_geen_minuren():
    """Twee weken vrij: de eerste staat op het rooster, de tweede niet."""
    tweede = {date(2026, 11, 9) + timedelta(days=n) for n in range(7)}
    vol = _weekrooster(date(2026, 10, 1), date(2026, 11, 30))
    gat = _weekrooster(date(2026, 10, 1), date(2026, 11, 30), zonder=tweede)
    vrij = [_verlof(date(2026, 11, 2), date(2026, 11, 15))]
    nu = date(2026, 12, 1)
    zonder_verlof = _maand(_saldo(vol, _weken(vol), vandaag=nu), 11)
    met_verlof = _maand(_saldo(gat, _weken(gat), vrij, vandaag=nu), 11)
    assert met_verlof.plusmin == zonder_verlof.plusmin
    assert met_verlof.verlof == Decimal("60.00")


def test_opbouw_telt_op_tot_het_saldo_en_noemt_het_verschil_met_manus():
    diensten = _weekrooster(date(2026, 10, 1), date(2026, 10, 31))
    vrij = [_verlof(date(2026, 10, 5), date(2026, 10, 11))]
    # 127,5 uur, waarvan 30 verlof. MyManus telt dat verlof hier niet mee.
    samenvatting = {
        "periode_id": 1, "naam": "oktober 2026",
        "van": date(2026, 10, 1), "tot": date(2026, 10, 31),
        "gerealiseerd_minuten": 7650, "compensatie_minuten": 0,
        "plusmin_minuten": -1950, "verlof_minuten": 0,
    }
    opbouw = _saldo(diensten, _weken(diensten), vrij, [samenvatting], date(2026, 10, 31)).opbouw
    assert (opbouw.gewerkt, opbouw.verlof, opbouw.contract) == (Decimal("97.50"), Decimal("30.00"), Decimal("130.00"))
    assert opbouw.manus_verschil == Decimal("-30.00")
    assert opbouw.gewerkt + opbouw.verlof - opbouw.contract + opbouw.toeslag + opbouw.manus_verschil == opbouw.saldo


def test_ziek_is_geen_opgenomen_verlof():
    ziek = {**_dienst(date(2026, 10, 5), 450, "ziek"), "uurcode_naam": "Ziek"}
    oktober = _maand(_saldo([ziek], _weken([ziek])), 10)
    assert oktober.gewerkt == Decimal("7.50")
    assert oktober.verlof == Decimal("0.00")


def test_twee_potjes_staan_naast_elkaar(client, monkeypatch):
    import main

    monkeypatch.setattr(main, "nu", lambda: datetime(2026, 12, 1, 12, 0, tzinfo=AMSTERDAM))
    diensten = _weekrooster(date(2026, 10, 1), date(2026, 11, 29))
    opslag.bewaar_diensten(diensten)
    for maandag in _weken(diensten):
        eigen = [d for d in diensten if maandag <= d["datum"] <= maandag + timedelta(days=6)]
        opslag.vervang_week(maandag, maandag + timedelta(days=6), eigen)
    opslag.vervang_verlof_van_jaren([2026], [_verlof(date(2026, 11, 2), date(2026, 11, 15))])
    html = client.get("/saldo", headers=INGRESS).get_data(as_text=True)
    assert html.index("<h2>Plus/min</h2>") < html.index("<h2>Verlof</h2>")
    assert "Op nul rond" in html
    assert "Verlof telt als gewerkt" in html
    assert "<span>Opgenomen</span><strong>−60</strong>" in html


def test_verlofsaldo_staat_er_ook_zonder_vast_maandloon(client):
    opslag.vervang_perioden([{**standaard_periode_dicts()[1], "geldig_vanaf": "2026-09-01", "vast_maandloon": False}])
    html = client.get("/saldo", headers=INGRESS).get_data(as_text=True)
    assert "geen contract met vast maandloon" in html
    assert "<h2>Verlof</h2>" in html


def test_jaarsaldo_telt_geen_afrondingen_op():
    """9:22,5 toeslag in een dichte maand en 8:52,5 in een geplande is samen rond."""
    periode = _vast(date(2026, 10, 1))
    periode = replace(periode, toeslag_in_tijd=True)
    # 17,75 uur op zondagen geeft 8,875 uur toeslag in november.
    diensten = [
        _dienst(date(2026, 11, 1), 10 * 60, "zondag-1"),
        _dienst(date(2026, 11, 8), 465, "zondag-2"),
    ]
    overzicht = _overzicht([periode], diensten=diensten, samenvattingen=[{
        "periode_id": 1, "naam": "oktober 2026",
        "van": date(2026, 10, 1), "tot": date(2026, 10, 31), "jaar": 2026,
        "gerealiseerd_minuten": 130 * 60, "compensatie_minuten": 562.5,
        "plusmin_minuten": 0, "verlof_minuten": 0, "toeslagen": 0,
    }])
    november = _maand(overzicht, 11)
    assert november.toeslag_uren == Decimal("8.875")
    assert november.manus_verschil == 0
    assert overzicht.opbouw.manus_verschil == 0
    assert overzicht.opbouw.saldo == Decimal("9.375") + Decimal("17.75") - Decimal("130") + Decimal("8.875")
