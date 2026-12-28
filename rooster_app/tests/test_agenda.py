"""ICS voor de gedeelde agenda: titels, stabiele UID's en verlof."""
from datetime import date, datetime, timezone

from agenda import (
    MARKERING,
    ics_voor_icloud,
    kern_van_ics,
    ontvouw_ics,
    rooster_voor_agenda,
    titel_verlof,
    titel_verlof_agenda,
    uid_dienst,
    uid_voor_icloud,
    zelfde_afspraak,
)

NU = datetime(2026, 10, 10, 8, 30, tzinfo=timezone.utc)
KENMERK = "ab12cd34"


def _dienst(**wijzigingen):
    basis = dict(
        datum=date(2026, 10, 10),
        start_minuten=9 * 60,
        eind_minuten=18 * 60,
        pauze_minuten=45,
        totaal_minuten=495,
        winkel="Bouwmarkt Voorbeeld",
        winkel_code="BV01",
        afdeling="Verkoop",
        afdeling_code="7",
        afdeling_id=3,
        pauzes=[(12 * 60, 12 * 60 + 45)],
        uniek=uid_dienst(date(2026, 10, 10)),
    )
    basis.update(wijzigingen)
    return basis


def _ics(dienst=None, verlof=None, alarm_uren=2, nu=None):
    _uid, ics = ics_voor_icloud(dienst, verlof, KENMERK, nu=nu, alarm_uren=alarm_uren)
    return ics


def test_titel_is_eindtijd_en_notitie_volgt_het_vaste_formaat():
    # 10:00–17:00 met 45 minuten pauze is 6 uur 15 werken. De titel noemt
    # alleen het einde, zoals de afspraken die er al stonden.
    dienst = _dienst(
        start_minuten=10 * 60,
        eind_minuten=17 * 60,
        pauze_minuten=45,
        totaal_minuten=6 * 60 + 15,
    )
    ics = _ics(dienst)
    kern = kern_van_ics(ics)
    assert kern["samenvatting"] == "17:00 - Bouwmarkt Voorbeeld"
    assert kern["omschrijving"] == "\n".join([
        "Locatie: Bouwmarkt Voorbeeld (BV01)",
        "Afdeling: 07 - Verkoop",
        "Werktijd: 6u15m",
        "Pauze: 0u45m",
        "",
        MARKERING,
    ])
    assert kern["alarm"] == "-PT2H"
    assert kern["kenmerk"] == KENMERK
    assert "DTSTART;TZID=Europe/Amsterdam:20261010T100000" in ics
    assert "DTEND;TZID=Europe/Amsterdam:20261010T170000" in ics
    assert "LOCATION" not in ics
    assert "\nURL:" not in ics


def test_zonder_herinnering_geen_alarm():
    ics = _ics(_dienst(), alarm_uren=0)
    assert "VALARM" not in ics
    assert kern_van_ics(ics)["alarm"] == ""


def test_uid_blijft_gelijk_tussen_twee_keer_genereren():
    eerste = _ics(_dienst(), nu=NU)
    tweede = _ics(_dienst(), nu=NU)
    assert eerste == tweede
    assert "DTSTAMP:20261010T083000Z" in eerste
    assert uid_voor_icloud(uid_dienst(date(2026, 10, 10)), KENMERK) in eerste


def test_uid_blijft_als_alleen_de_tijd_schuift():
    assert uid_dienst(date(2026, 10, 10), "42") == "dienst-2026-10-10-id-42@rooster-app"
    assert uid_dienst(date(2026, 10, 10), None, 1).endswith("nr-1@rooster-app")
    assert uid_dienst(date(2026, 10, 10), None, 1) != uid_dienst(date(2026, 10, 10), None, 2)


def test_kern_leest_de_afspraak_niet_de_tijdzone():
    ics = _ics(_dienst(), nu=NU)
    kern = kern_van_ics(ics)
    assert kern["start"] == "20261010T090000"
    assert kern["einde"] == "20261010T180000"
    assert "1970" not in kern["start"]
    # De tijdzone staat vóór de afspraak en heeft zelf een DTSTART.
    familie = "\r\n".join([
        "BEGIN:VCALENDAR",
        "BEGIN:VTIMEZONE",
        "DTSTART:19700329T020000",
        "RRULE:FREQ=YEARLY",
        "END:VTIMEZONE",
        "BEGIN:VEVENT",
        "SUMMARY:Verjaardag van oma",
        "DESCRIPTION:taart\\n\\n[AUTO-ADDED]",
        "DTSTART;TZID=Europe/Amsterdam:20261012T150000",
        "DTEND;TZID=Europe/Amsterdam:20261012T180000",
        "END:VEVENT",
        "END:VCALENDAR",
    ])
    assert kern_van_ics(familie)["start"] == "20261012T150000"
    assert "1970" not in kern_van_ics(familie)["start"]


def test_zelfde_afspraak_negeert_de_tijdzone():
    ics = _ics(_dienst(), nu=NU)
    andere = ics.replace("TZOFFSETFROM:+0100", "TZOFFSETFROM:+0059", 1)
    assert ics != andere
    assert zelfde_afspraak(kern_van_ics(ics), kern_van_ics(andere))


def test_verlof_is_een_hele_dag_tot_en_met_de_laatste_dag():
    ics = _ics(verlof={
        "van": date(2026, 11, 4),
        "tot": date(2026, 11, 5),
        "code": "V",
        "omschrijving": "naar oma",
        "memo": "hond uitlaten",
        "soort": "Vakantie",
        "werkgever": "Bouwmarkt Voorbeeld",
        "uniek": "verlof-id-42@rooster-app",
    })
    assert "DTSTART;VALUE=DATE:20261104" in ics
    assert "DTEND;VALUE=DATE:20261106" in ics
    assert "SUMMARY:Verlof - Bouwmarkt Voorbeeld" in ics
    assert "TZID=Europe/Amsterdam" not in ics.split("BEGIN:VEVENT", 1)[1]
    assert "BEGIN:VALARM" not in ics
    assert "TRANSP:TRANSPARENT" in ics
    assert f"UID:rooster-app-verlof-id-42@{KENMERK}" in ics
    kern = kern_van_ics(ics)
    assert kern["omschrijving"].split("\n") == [
        "naar oma",
        "hond uitlaten",
        "Soort: Vakantie",
        "",
        MARKERING,
    ]
    assert f"X-ROOSTER-APP:{KENMERK}" in ics


def test_deeldagverlof_heeft_een_tijd_en_geen_herinnering():
    ics = _ics(verlof={
        "van": date(2026, 10, 10),
        "tot": date(2026, 10, 12),
        "code": "V",
        "omschrijving": "Verlof (handmatige invoer)",
        "memo": "",
        "soort": "Vakantie",
        "gedeeltelijk": True,
        "van_minuten": 18 * 60,
        "tot_minuten": 12 * 60,
        "aangevraagd": True,
        "uniek": "verlof-id-7@rooster-app",
    })
    assert "DTSTART;TZID=Europe/Amsterdam:20261010T180000" in ics
    assert "DTEND;TZID=Europe/Amsterdam:20261012T120000" in ics
    assert "SUMMARY:(aangevraagd) 12:00 - verlof" in ics
    assert "BEGIN:VALARM" not in ics
    assert "VALUE=DATE" not in ics
    assert kern_van_ics(ics)["omschrijving"].split("\n") == ["Soort: Vakantie", "", MARKERING]


def test_komma_en_puntkomma_worden_geescaped():
    ics = _ics(_dienst(afdeling="Verkoop, kassa; balie"))
    plat = "\n".join(ontvouw_ics(ics))
    assert "Verkoop\\, kassa\\; balie" in plat
    assert kern_van_ics(ics)["omschrijving"].split("\n")[1] == "Afdeling: 07 - Verkoop, kassa; balie"


def test_nachtdienst_eindigt_de_volgende_dag():
    ics = _ics(_dienst(start_minuten=22 * 60, eind_minuten=2 * 60))
    assert "DTEND;TZID=Europe/Amsterdam:20261011T020000" in ics
    assert kern_van_ics(ics)["samenvatting"].startswith("02:00 - ")


def test_einde_op_2400_is_middernacht_de_volgende_dag():
    ics = _ics(_dienst(start_minuten=16 * 60, eind_minuten=24 * 60), nu=NU)
    assert "DTSTART;TZID=Europe/Amsterdam:20261010T160000" in ics
    assert "DTEND;TZID=Europe/Amsterdam:20261011T000000" in ics
    assert "DTSTAMP:20261010T083000Z" in ics


def _verlof_dag(**wijzigingen):
    basis = dict(
        van=date(2026, 10, 10),
        tot=date(2026, 10, 10),
        code="V",
        omschrijving="",
        memo="",
        soort="Vakantie",
        gedeeltelijk=False,
        aangevraagd=False,
        uniek="verlof-id-42@rooster-app",
    )
    basis.update(wijzigingen)
    return basis


def test_maandscherm_houdt_vrij_agenda_zegt_verlof():
    heel = _verlof_dag(werkgever="Bouwmarkt Voorbeeld")
    deel = _verlof_dag(
        gedeeltelijk=True,
        van_minuten=13 * 60,
        tot_minuten=18 * 60,
    )
    assert titel_verlof(heel) == "Vrij"
    assert titel_verlof_agenda(heel) == "Verlof - Bouwmarkt Voorbeeld"
    assert titel_verlof(deel) == "Vrij 13:00-18:00"
    assert titel_verlof_agenda(deel) == "18:00 - verlof"


def test_hele_verlofdag_verbergt_de_ingeplande_dienst():
    items = rooster_voor_agenda([_dienst()], [_verlof_dag()], "Bouwmarkt Voorbeeld")
    assert [soort for soort, _item in items] == ["verlof"]
    assert items[0][1]["werkgever"] == "Bouwmarkt Voorbeeld"
    ics = _ics(verlof=items[0][1])
    assert "SUMMARY:Verlof - Bouwmarkt Voorbeeld" in ics
    assert "DTSTART;VALUE=DATE:20261010" in ics
    assert "DTEND;VALUE=DATE:20261011" in ics
    assert "TZID=Europe/Amsterdam" not in ics.split("BEGIN:VEVENT", 1)[1]
    assert "T090000" not in ics
    assert "T180000" not in ics
    assert "18:00 - Bouwmarkt Voorbeeld" not in ics


def test_deeldagverlof_knipt_de_dienst_in_werktijd_en_verlof():
    # Dienst 09:00–18:00, verlof vanaf 13:00. Werken tot 13:00, daarna verlof.
    verlof = _verlof_dag(
        gedeeltelijk=True,
        van_minuten=13 * 60,
        tot_minuten=18 * 60,
        uniek="verlof-id-7@rooster-app",
    )
    items = rooster_voor_agenda([_dienst()], [verlof], "Bouwmarkt Voorbeeld")
    soorten = [soort for soort, _item in items]
    assert soorten == ["dienst", "verlof"]
    dienst = items[0][1]
    assert dienst["start_minuten"] == 9 * 60
    assert dienst["eind_minuten"] == 13 * 60
    assert dienst["uniek"] == uid_dienst(date(2026, 10, 10))
    werk = kern_van_ics(_ics(dienst))
    vrij = kern_van_ics(_ics(verlof=items[1][1]))
    assert werk["samenvatting"] == "13:00 - Bouwmarkt Voorbeeld"
    assert werk["start"] == "20261010T090000"
    assert werk["einde"] == "20261010T130000"
    assert vrij["samenvatting"] == "18:00 - verlof"
    assert vrij["start"] == "20261010T130000"
    assert vrij["einde"] == "20261010T180000"


def test_deeldagverlof_zonder_overlap_houdt_de_dienst():
    # Verlof vanaf 18:00, dienst tot 18:00: geen overlap, geen verzonnen werk.
    verlof = _verlof_dag(
        gedeeltelijk=True,
        van_minuten=18 * 60,
        tot_minuten=23 * 60 + 59,
    )
    items = rooster_voor_agenda([_dienst()], [verlof])
    dienst = next(item for soort, item in items if soort == "dienst")
    assert dienst["start_minuten"] == 9 * 60
    assert dienst["eind_minuten"] == 18 * 60
    vrij = next(item for soort, item in items if soort == "verlof")
    assert titel_verlof_agenda(vrij) == "23:59 - verlof"


def test_deeldagverlof_zonder_dienst_verzint_geen_werkafspraak():
    verlof = _verlof_dag(
        gedeeltelijk=True,
        van_minuten=13 * 60,
        tot_minuten=17 * 60,
    )
    items = rooster_voor_agenda([], [verlof], "Bouwmarkt Voorbeeld")
    assert [soort for soort, _item in items] == ["verlof"]
    ics = _ics(verlof=items[0][1])
    assert "SUMMARY:17:00 - verlof" in ics
    assert "DTSTART;TZID=Europe/Amsterdam:20261010T130000" in ics
    assert "Bouwmarkt" not in kern_van_ics(ics)["samenvatting"]


def test_deeldagverlof_midden_op_de_dag_houdt_twee_werkstukken():
    dienst = _dienst(
        pauzes=[(12 * 60, 12 * 60 + 45)],
        pauze_minuten=45,
        totaal_minuten=8 * 60 + 15,
    )
    verlof = _verlof_dag(
        gedeeltelijk=True,
        van_minuten=12 * 60,
        tot_minuten=14 * 60,
    )
    items = rooster_voor_agenda([dienst], [verlof])
    diensten = [item for soort, item in items if soort == "dienst"]
    assert len(diensten) == 2
    assert diensten[0]["start_minuten"] == 9 * 60
    assert diensten[0]["eind_minuten"] == 12 * 60
    assert diensten[0]["uniek"] == dienst["uniek"]
    assert diensten[0]["pauze_minuten"] == 0
    assert diensten[1]["start_minuten"] == 14 * 60
    assert diensten[1]["eind_minuten"] == 18 * 60
    assert diensten[1]["uniek"].endswith("-deel-2@rooster-app")
    assert kern_van_ics(_ics(diensten[1]))["samenvatting"] == "18:00 - Bouwmarkt Voorbeeld"


def test_feestdag_niet_aanwezig_wordt_verlof_geen_dienst():
    dienst = _dienst(
        datum=date(2027, 1, 1),
        uniek=uid_dienst(date(2027, 1, 1), "9"),
        uurcode="FT",
        uurcode_naam="FT (N) Feestdag (totaal) (FT)",
        aanwezig=False,
    )
    items = rooster_voor_agenda([dienst], [], "Bouwmarkt Voorbeeld")
    assert [soort for soort, _item in items] == ["verlof"]
    vrij = items[0][1]
    assert vrij["uniek"] == dienst["uniek"]
    ics = _ics(verlof=vrij)
    assert "SUMMARY:Verlof - Bouwmarkt Voorbeeld" in ics
    assert "DTSTART;VALUE=DATE:20270101" in ics
    assert "DTEND;VALUE=DATE:20270102" in ics
    assert "TZID=Europe/Amsterdam" not in ics.split("BEGIN:VEVENT", 1)[1]
    assert "T090000" not in ics
    assert "BEGIN:VALARM" not in ics


def test_feestdag_wel_gewerkt_blijft_een_dienst():
    dienst = _dienst(
        datum=date(2027, 1, 1),
        uurcode="FT",
        uurcode_naam="Feestdag",
        aanwezig=True,
    )
    items = rooster_voor_agenda([dienst], [])
    assert [soort for soort, _item in items] == ["dienst"]
    assert kern_van_ics(_ics(items[0][1]))["samenvatting"] == "18:00 - Bouwmarkt Voorbeeld"


def test_open_aanvraag_laat_de_dienst_staan():
    items = rooster_voor_agenda(
        [_dienst()],
        [_verlof_dag(aangevraagd=True, werkgever="Bouwmarkt Voorbeeld")],
    )
    assert [soort for soort, _item in items] == ["dienst", "verlof"]
    assert titel_verlof_agenda(items[1][1]) == "(aangevraagd) Verlof - Bouwmarkt Voorbeeld"


def test_oude_dienst_zonder_aanwezigheid_blijft_tot_de_sync():
    # Zonder aanwezig-veld is nog niet te zien of de feestdag vrij is.
    dienst = _dienst(datum=date(2027, 1, 1), uurcode="FT", uurcode_naam="Feestdag")
    items = rooster_voor_agenda([dienst], [])
    assert [soort for soort, _item in items] == ["dienst"]


def test_hele_dag_als_deeltijd_0000_2359_blijft_een_dag_zonder_tijd():
    verlof = _verlof_dag(
        gedeeltelijk=True,
        van_minuten=0,
        tot_minuten=23 * 60 + 59,
        werkgever="Bouwmarkt Voorbeeld",
    )
    items = rooster_voor_agenda([_dienst()], [verlof], "Bouwmarkt Voorbeeld")
    assert [soort for soort, _item in items] == ["verlof"]
    ics = _ics(verlof=items[0][1])
    assert "SUMMARY:Verlof - Bouwmarkt Voorbeeld" in ics
    assert "DTSTART;VALUE=DATE:20261010" in ics
    assert "TZID=Europe/Amsterdam" not in ics.split("BEGIN:VEVENT", 1)[1]


def _meerdaags(**wijzigingen):
    basis = dict(
        van=date(2026, 10, 10),
        tot=date(2026, 10, 12),
        gedeeltelijk=True,
        van_minuten=18 * 60,
        tot_minuten=12 * 60,
        uniek="verlof-id-7@rooster-app",
    )
    basis.update(wijzigingen)
    return _verlof_dag(**basis)


def _drie_diensten():
    return [
        _dienst(datum=dag, uniek=uid_dienst(dag))
        for dag in (date(2026, 10, 10), date(2026, 10, 11), date(2026, 10, 12))
    ]


def _regels(items):
    """Titel, begin en einde zoals ze in de agenda komen."""
    uit = []
    for soort, item in items:
        kern = kern_van_ics(_ics(item) if soort == "dienst" else _ics(verlof=item))
        uit.append((kern["samenvatting"], kern["start"], kern["einde"]))
    return sorted(uit, key=lambda regel: (regel[1], regel[2]))


def test_verlof_over_meer_dagen_is_een_doorlopende_periode():
    # Zaterdag 18:00 tot maandag 12:00. Zaterdag is al gewerkt, zondag is
    # helemaal vrij, maandag begint het werk om 12:00.
    items = rooster_voor_agenda(_drie_diensten(), [_meerdaags()], "Bouwmarkt Voorbeeld")
    assert _regels(items) == [
        ("18:00 - Bouwmarkt Voorbeeld", "20261010T090000", "20261010T180000"),
        ("00:00 - verlof", "20261010T180000", "20261011T000000"),
        ("Verlof - Bouwmarkt Voorbeeld", "20261011", "20261012"),
        ("12:00 - verlof", "20261012T000000", "20261012T120000"),
        ("18:00 - Bouwmarkt Voorbeeld", "20261012T120000", "20261012T180000"),
    ]


def test_verlof_vanaf_middernacht_over_meer_dagen_laat_alleen_de_laatste_dag_werken():
    items = rooster_voor_agenda(
        _drie_diensten(), [_meerdaags(van_minuten=0)], "Bouwmarkt Voorbeeld"
    )
    # Twee hele dagen zijn één afspraak, net als gewoon verlof over twee dagen.
    assert _regels(items) == [
        ("Verlof - Bouwmarkt Voorbeeld", "20261010", "20261012"),
        ("12:00 - verlof", "20261012T000000", "20261012T120000"),
        ("18:00 - Bouwmarkt Voorbeeld", "20261012T120000", "20261012T180000"),
    ]


def test_verlof_vanaf_de_middag_tot_en_met_een_hele_laatste_dag():
    verlof = _meerdaags(van_minuten=13 * 60, tot_minuten=23 * 60 + 59)
    items = rooster_voor_agenda(_drie_diensten(), [verlof], "Bouwmarkt Voorbeeld")
    assert _regels(items) == [
        ("13:00 - Bouwmarkt Voorbeeld", "20261010T090000", "20261010T130000"),
        ("00:00 - verlof", "20261010T130000", "20261011T000000"),
        ("Verlof - Bouwmarkt Voorbeeld", "20261011", "20261013"),
    ]


def test_verlofdelen_houden_hun_uid_als_de_tijd_schuift():
    def uids(verlof):
        items = rooster_voor_agenda(_drie_diensten(), [verlof])
        return [item["uniek"] for soort, item in items if soort == "verlof"]

    verwacht = [
        "verlof-id-7@rooster-app",
        "verlof-id-7-heel@rooster-app",
        "verlof-id-7-eind@rooster-app",
    ]
    assert uids(_meerdaags()) == verwacht
    assert uids(_meerdaags(van_minuten=15 * 60, tot=date(2026, 10, 14))) == verwacht


def test_vrije_feestdag_midden_in_deeltijdverlof_staat_er_een_keer():
    diensten = _drie_diensten()
    diensten[1].update(uurcode="FT", uurcode_naam="Feestdag", aanwezig=False)
    items = rooster_voor_agenda(diensten, [_meerdaags()], "Bouwmarkt Voorbeeld")
    hele_dagen = [regel for regel in _regels(items) if regel[0].startswith("Verlof - ")]
    assert hele_dagen == [("Verlof - Bouwmarkt Voorbeeld", "20261011", "20261012")]


def _nachtdienst(**wijzigingen):
    return _dienst(
        start_minuten=22 * 60, eind_minuten=6 * 60, pauzes=[], pauze_minuten=0, **wijzigingen
    )


def test_verlof_na_middernacht_knipt_de_nachtdienst():
    verwacht = [
        ("02:00 - Bouwmarkt Voorbeeld", "20261010T220000", "20261011T020000"),
        ("04:00 - verlof", "20261011T020000", "20261011T040000"),
        ("06:00 - Bouwmarkt Voorbeeld", "20261011T040000", "20261011T060000"),
    ]
    # Of het verlof op de begindatum staat of op de datum van de klok zelf:
    # het is hetzelfde stuk van dezelfde nacht.
    for dag in (date(2026, 10, 10), date(2026, 10, 11)):
        verlof = _verlof_dag(
            van=dag, tot=dag, gedeeltelijk=True, van_minuten=2 * 60, tot_minuten=4 * 60
        )
        assert _regels(rooster_voor_agenda([_nachtdienst()], [verlof])) == verwacht


def test_verlof_dat_een_andere_dienst_raakt_schuift_niet_naar_de_nacht():
    vorige = _nachtdienst(datum=date(2026, 10, 9), uniek=uid_dienst(date(2026, 10, 9)))
    verlof = _verlof_dag(gedeeltelijk=True, van_minuten=2 * 60, tot_minuten=4 * 60)
    regels = _regels(rooster_voor_agenda([vorige, _nachtdienst()], [verlof]))
    assert ("04:00 - verlof", "20261010T020000", "20261010T040000") in regels
    assert ("06:00 - Bouwmarkt Voorbeeld", "20261010T220000", "20261011T060000") in regels


def test_ochtendverlof_buiten_de_nachtdienst_blijft_op_zijn_dag():
    verlof = _verlof_dag(gedeeltelijk=True, van_minuten=5 * 60, tot_minuten=9 * 60)
    assert _regels(rooster_voor_agenda([_nachtdienst()], [verlof])) == [
        ("09:00 - verlof", "20261010T050000", "20261010T090000"),
        ("06:00 - Bouwmarkt Voorbeeld", "20261010T220000", "20261011T060000"),
    ]


def test_verlof_over_middernacht_eindigt_na_het_begin():
    verlof = _verlof_dag(gedeeltelijk=True, van_minuten=22 * 60, tot_minuten=6 * 60)
    kern = kern_van_ics(_ics(verlof=verlof))
    assert (kern["start"], kern["einde"]) == ("20261010T220000", "20261011T060000")
    assert kern["samenvatting"] == "06:00 - verlof"
    # Ook tot 00:00: dat is middernacht aan het eind van die dag.
    tot_nul = kern_van_ics(_ics(verlof=dict(verlof, tot_minuten=0)))
    assert (tot_nul["start"], tot_nul["einde"]) == ("20261010T220000", "20261011T000000")


def test_open_deeltijdaanvraag_knipt_de_dienst_niet():
    enkel = _verlof_dag(
        gedeeltelijk=True, van_minuten=13 * 60, tot_minuten=18 * 60, aangevraagd=True
    )
    assert _regels(rooster_voor_agenda([_dienst()], [enkel])) == [
        ("18:00 - Bouwmarkt Voorbeeld", "20261010T090000", "20261010T180000"),
        ("(aangevraagd) 18:00 - verlof", "20261010T130000", "20261010T180000"),
    ]
    items = rooster_voor_agenda(_drie_diensten(), [_meerdaags(aangevraagd=True)])
    assert [item for soort, item in items if soort == "dienst"] == _drie_diensten()
    titels = [titel_verlof_agenda(item) for soort, item in items if soort == "verlof"]
    assert titels == [
        "(aangevraagd) 00:00 - verlof",
        "(aangevraagd) Verlof - Bouwmarkt Voorbeeld",
        "(aangevraagd) 12:00 - verlof",
    ]


def test_twee_diensten_op_een_vrije_feestdag_zijn_een_afspraak():
    feestdag = date(2027, 1, 1)
    ochtend, middag = (
        _dienst(
            datum=feestdag, start_minuten=start, eind_minuten=start + 4 * 60,
            uurcode="FT", uurcode_naam="Feestdag", aanwezig=False,
            uniek=uid_dienst(feestdag, bron),
        )
        for start, bron in ((9 * 60, "1"), (14 * 60, "2"))
    )
    items = rooster_voor_agenda([ochtend, middag], [])
    assert _regels(items) == [("Verlof - Bouwmarkt Voorbeeld", "20270101", "20270102")]
    assert items[0][1]["uniek"] == ochtend["uniek"]


def test_dienst_helemaal_in_deeltijdverlof_verdwijnt():
    verlof = _verlof_dag(gedeeltelijk=True, van_minuten=8 * 60, tot_minuten=19 * 60)
    assert _regels(rooster_voor_agenda([_dienst()], [verlof])) == [
        ("19:00 - verlof", "20261010T080000", "20261010T190000"),
    ]


def test_verlof_tot_het_einde_van_de_dag_laat_geen_minuut_werk_over():
    dienst = _dienst(start_minuten=16 * 60, eind_minuten=24 * 60)
    verlof = _verlof_dag(gedeeltelijk=True, van_minuten=16 * 60, tot_minuten=23 * 60 + 59)
    assert [soort for soort, _item in rooster_voor_agenda([dienst], [verlof])] == ["verlof"]


def test_titel_van_verlof_over_meer_dagen_noemt_de_dag_bij_de_tijd():
    assert titel_verlof(_meerdaags()) == "Vrij van 10 okt 18:00 tot 12 okt 12:00"
    assert titel_verlof(_meerdaags(van_minuten=0)) == "Vrij tot 12 okt 12:00"
    assert titel_verlof(_meerdaags(tot_minuten=23 * 60 + 59)) == "Vrij vanaf 10 okt 18:00"
    assert titel_verlof(_meerdaags(van_minuten=0, tot_minuten=23 * 60 + 59)) == "Vrij"
    assert titel_verlof(_meerdaags(aangevraagd=True)) == (
        "(aangevraagd) Vrij van 10 okt 18:00 tot 12 okt 12:00"
    )


def test_titel_van_verlof_op_een_dag_blijft_zonder_datum():
    def titel(van, tot):
        return titel_verlof(_verlof_dag(gedeeltelijk=True, van_minuten=van, tot_minuten=tot))

    assert titel(18 * 60, 23 * 60 + 59) == "Vrij vanaf 18:00"
    assert titel(0, 18 * 60) == "Vrij tot 18:00"
    assert titel(13 * 60, 18 * 60) == "Vrij 13:00-18:00"


def test_verlof_met_hetzelfde_begin_en_einde_heeft_geen_duur():
    # Het verlofsaldo telt dit als nul. De agenda verzint er geen etmaal van
    # en haalt de dienst niet weg.
    for minuut in (0, 9 * 60, 13 * 60):
        for aangevraagd in (False, True):
            verlof = _verlof_dag(
                gedeeltelijk=True, van_minuten=minuut, tot_minuten=minuut, aangevraagd=aangevraagd
            )
            assert rooster_voor_agenda([_dienst()], [verlof]) == [("dienst", _dienst())]
            assert rooster_voor_agenda([], [verlof]) == []


def test_zelfde_tijd_op_verschillende_dagen_is_wel_een_periode():
    verlof = _meerdaags(tot=date(2026, 10, 11), van_minuten=13 * 60, tot_minuten=13 * 60)
    assert _regels(rooster_voor_agenda(_drie_diensten()[:2], [verlof])) == [
        ("13:00 - Bouwmarkt Voorbeeld", "20261010T090000", "20261010T130000"),
        ("00:00 - verlof", "20261010T130000", "20261011T000000"),
        ("13:00 - verlof", "20261011T000000", "20261011T130000"),
        ("18:00 - Bouwmarkt Voorbeeld", "20261011T130000", "20261011T180000"),
    ]


def test_dienst_met_hetzelfde_begin_en_einde_wordt_geen_etmaal():
    kern = kern_van_ics(_ics(_dienst(start_minuten=9 * 60, eind_minuten=9 * 60)))
    assert (kern["start"], kern["einde"]) == ("20261010T090000", "20261010T090000")
