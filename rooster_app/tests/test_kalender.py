"""De maandkalender: één soort per dag, en wat er in het paneel staat."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

import opslag
from agenda import dienst_feestdag_vrij, dienst_is_afwezig
from overzicht import dienst_krijgt_geen_toeslag
from kalender import bouw_kalender
from main import AMSTERDAM

from conftest import INGRESS

MAANDAG = date(2026, 10, 5)


def _dienst(datum, start=540, eind=1020, **extra):
    return {
        "datum": datum,
        "start_minuten": start,
        "eind_minuten": eind,
        "totaal_minuten": eind - start,
        "pauze_minuten": 0,
        "pauzes": [],
        "winkel": "Bouwmarkt Voorbeeld",
        "afdeling": "Verkoop",
        "aanwezig": True,
        "uniek": f"{datum}-{start}",
        **extra,
    }


def _verlof(van, tot, **extra):
    return {"van": van, "tot": tot, "code": "V", "omschrijving": "", "uniek": f"v-{van}", **extra}


def _kalender(diensten=(), verloven=(), weken=(MAANDAG,), vandaag=date(2026, 10, 7), nu=600, maand=10):
    return bouw_kalender(2026, maand, list(diensten), list(verloven), set(weken), vandaag, nu)


def _soort(kalender, dag):
    gevonden = kalender["dagen"][dag - 1]
    return gevonden["soort"], gevonden["label"]


def test_vroege_en_late_dienst_hebben_een_eigen_soort():
    kalender = _kalender([_dienst(date(2026, 10, 5)), _dienst(date(2026, 10, 6), 780, 1290)])
    assert _soort(kalender, 5) == ("vroeg", "9:00")
    assert _soort(kalender, 6) == ("laat", "13:00")
    assert _soort(kalender, 7) == ("vrij", "")
    # 1 oktober 2026 is een donderdag: drie lege vakjes ervoor.
    assert kalender["leeg"] == 3
    assert len(kalender["dagen"]) == 31


def test_goedgekeurd_verlof_gaat_voor_de_dienst_een_aanvraag_niet():
    diensten = [_dienst(date(2026, 10, 5)), _dienst(date(2026, 10, 6))]
    verloven = [
        _verlof(date(2026, 10, 5), date(2026, 10, 5)),
        _verlof(date(2026, 10, 6), date(2026, 10, 7), aangevraagd=True),
    ]
    kalender = _kalender(diensten, verloven)
    assert _soort(kalender, 5) == ("verlof", "verlof")
    assert _soort(kalender, 6) == ("vroeg", "9:00")
    assert _soort(kalender, 7) == ("aanvraag", "verlof")


def test_verlof_voor_een_deel_van_de_dag_laat_de_dienst_staan():
    kalender = _kalender([_dienst(date(2026, 10, 5))], [_verlof(date(2026, 10, 5), date(2026, 10, 5), gedeeltelijk=True)])
    assert _soort(kalender, 5) == ("vroeg", "9:00")
    assert kalender["dagen"][4]["verlof"]


def test_ziek_is_geen_werkdag_maar_alleen_niet_aanwezig_wel():
    kalender = _kalender([
        _dienst(date(2026, 10, 5), uurcode_naam="Ziek"),
        _dienst(date(2026, 10, 6), aanwezig=False),
        # Samen op één dag, elk met een andere reden.
        _dienst(date(2026, 10, 8), 540, 720, uurcode_naam="Ziek"),
        _dienst(date(2026, 10, 8), 780, 1020, aanwezig=False),
    ])
    assert _soort(kalender, 5) == ("weg", "ziek")
    assert _soort(kalender, 6) == ("vroeg", "9:00")
    assert _soort(kalender, 8) == ("laat", "13:00")


def test_volgende_dienst_slaat_voorbij_en_verlof_over():
    diensten = [_dienst(date(2026, 10, 7), 300, 540), _dienst(date(2026, 10, 8)), _dienst(date(2026, 10, 9))]
    kalender = _kalender(diensten, [_verlof(date(2026, 10, 8), date(2026, 10, 8))])
    assert kalender["volgende"]["datum"] == date(2026, 10, 9)
    # Vandaag is gekozen, ook al begint de maand eerder met een dienst.
    assert kalender["gekozen"] == 7


def test_andere_maand_kiest_de_eerste_dag_met_iets():
    kalender = _kalender([_dienst(date(2026, 11, 3))], maand=11)
    assert kalender["gekozen"] == 3
    assert _kalender(maand=12)["gekozen"] is None


def test_kalender_zegt_tot_waar_het_rooster_bekend_is():
    deels = _kalender([_dienst(MAANDAG)])
    assert (deels["rooster"], deels["rooster_tot"]) == ("deels", date(2026, 10, 11))
    assert _kalender(maand=11)["rooster"] == "geen"
    assert _kalender(maand=9)["rooster"] == "heel"
    assert _kalender(weken=[MAANDAG + timedelta(weeks=n) for n in range(4)])["rooster"] == "heel"


def test_maandscherm_heeft_een_paneel_per_dag(client, monkeypatch):
    monkeypatch.setattr("main.nu", lambda: datetime(2026, 10, 7, 10, 0, tzinfo=AMSTERDAM))
    opslag.vervang_week(MAANDAG, MAANDAG + timedelta(days=6), [_dienst(MAANDAG)])
    html = client.get("/?maand=2026-10", headers=INGRESS).get_data(as_text=True)
    assert html.count('class="paneel"') == 31
    assert "09:00–17:00" in html
    assert "Verkoop · Bouwmarkt Voorbeeld" in html
    assert "Rooster bekend tot en met zo 11 okt" in html


def test_menu_heeft_drie_tabs_en_houdt_de_maand_vast(client):
    html = client.get("/loon?maand=2026-09", headers=INGRESS).get_data(as_text=True)
    menu = html[html.index('class="tabs"'):]
    assert 'href="/?maand=2026-09"' in menu
    assert 'href="/saldo"' in menu
    assert menu.count("aria-current") == 1


def test_lettertype_komt_uit_de_app_zelf(client):
    html = client.get("/", headers=INGRESS).get_data(as_text=True)
    assert "/static/figtree.woff2" in html
    assert "googleapis" not in html
    assert client.get("/static/figtree.woff2", headers=INGRESS).status_code == 200


def test_korte_uren_en_ronde_euros():
    import main

    filters = main.app.jinja_env.filters
    assert filters["uren_kort"](Decimal("130.00")) == "130"
    assert filters["uren_kort"](Decimal("-7.50"), True) == "−7,5"
    assert filters["uren_kort"](Decimal("0")) == "0"
    assert filters["euro_rond"](Decimal("1852.90")) == "€ 1.853"
    assert filters["euro_rond"](Decimal("-0.60")) == "−€ 1"


def test_vrije_feestdag_toont_geen_dienst_als_werk(client, monkeypatch):
    monkeypatch.setattr("main.nu", lambda: datetime(2027, 1, 1, 10, 0, tzinfo=AMSTERDAM))
    feestdag = date(2027, 1, 1)
    maandag = date(2026, 12, 28)
    opslag.vervang_week(maandag, maandag + timedelta(days=6), [
        _dienst(feestdag, 780, 1260, aanwezig=False, uurcode="FT", uurcode_naam="Feestdag"),
        _dienst(date(2027, 1, 2), aanwezig=False, uurcode_naam="Anders"),
    ])
    html = client.get("/", headers=INGRESS).get_data(as_text=True)
    assert '<p class="groot">Feestdag, vrij</p>' in html
    assert "Stond ingepland 13:00–21:00 · Feestdag" in html
    assert '<p class="groot">13:00–21:00</p>' not in html
    # Geen feestdag, ziekte of verlof: dan blijft het een dienst.
    assert '<p class="groot">09:00–17:00</p>' in html
    assert "In MyManus: niet aanwezig, Anders" in html


def test_productieve_dienst_is_werk_ook_als_mymanus_niet_aanwezig_zegt():
    zaterdag = date(2027, 1, 2)
    dienst = _dienst(zaterdag, aanwezig=False, uurcode="P", uurcode_naam="P (N) Productief")
    assert not dienst_is_afwezig(dienst)
    assert not dienst_krijgt_geen_toeslag(dienst, [])
    # Onder een hele verlofdag blijft dezelfde dienst verlof.
    assert dienst_krijgt_geen_toeslag(dienst, [_verlof(zaterdag, zaterdag)])
    # Een andere code met 'niet aanwezig' houdt geen recht op toeslag.
    vrij = _dienst(zaterdag, aanwezig=False, uurcode="FT", uurcode_naam="Feestdag")
    assert dienst_krijgt_geen_toeslag(vrij, [])


def test_productieve_dienst_op_een_feestdag_is_geen_vrije_dag():
    feestdag = date(2027, 1, 1)
    assert not dienst_feestdag_vrij(_dienst(feestdag, aanwezig=False, uurcode="P"))
    assert dienst_feestdag_vrij(_dienst(feestdag, aanwezig=False, uurcode="FT"))
