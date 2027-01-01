"""ICS voor de gedeelde iCloud-agenda.

De UID hangt af van de datum en het id uit MyManus, of van de volgorde op
die dag. Een verschoven tijd is dezelfde afspraak. Anders vult de agenda
zich met een verwijderde en een nieuwe dienst.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from datums import MAANDNAMEN, feestdagen, minuten_naar_klok

# Dezelfde slotregel als de afspraken die er al stonden. Eigen afspraken
# herkennen we aan de UID en aan X-ROOSTER-APP, niet aan deze tekst.
MARKERING = "[AUTO-ADDED]"


def _escape(tekst: str) -> str:
    return (
        tekst.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


def _vouw(regel: str) -> str:
    """Regels langer dan 75 tekens vouwen, zoals RFC 5545 vraagt."""
    stukken = []
    while len(regel.encode("utf-8")) > 75:
        # Op tekens knippen is hier genoeg: de velden zijn kort en ASCII-zwaar.
        geknipt = regel[:70]
        stukken.append(geknipt)
        regel = " " + regel[70:]
    stukken.append(regel)
    return "\r\n".join(stukken)


def uid_dienst(datum: date, bron_id: str | None = None, volgorde: int = 1) -> str:
    """Zelfde dienst blijft dezelfde UID als alleen de tijd schuift.

    Het id uit MyManus hoort bij de regel, niet bij het tijdstip. Zonder id
    is de volgorde op die dag de tweede keus: de eerste dienst van de dag
    blijft de eerste, ook als hij een uur opschuift.
    """
    if bron_id:
        deel = f"id-{bron_id}"
    else:
        deel = f"nr-{int(volgorde)}"
    return f"dienst-{datum.isoformat()}-{deel}@rooster-app"


# 23:59 is het einde van de dag als MyManus geen toTime meestuurt.
EINDE_VAN_DE_DAG = 23 * 60 + 59
_GENERIEK_VERLOF = "Verlof (handmatige invoer)"


def uid_verlof(van: date, tot: date, code: str, bron_id: str | None = None) -> str:
    """Zelfde verlof blijft dezelfde UID als alleen de tijd of de tekst schuift.

    Het id uit MyManus hoort bij de aanvraag. Zonder id blijft de oude
    sleutel van begin, eind en code, zodat een heel-dag-verlof zonder id
    nog steeds dezelfde afspraak is.
    """
    if bron_id:
        return f"verlof-id-{bron_id}@rooster-app"
    return f"verlof-{van.isoformat()}-{tot.isoformat()}-{(code or 'v').lower()}@rooster-app"


def _dag_kort(dag: date) -> str:
    return f"{dag.day} {MAANDNAMEN[dag.month][:3]}"


def titel_verlof(verlof: dict) -> str:
    """Vrij, of vrij vanaf/tot/van-tot als het maar een deel van de dag is.

    Over meer dagen staat de datum bij de tijd. `Vrij 18:00-12:00` leest
    anders als iets wat elke dag opnieuw geldt.
    """
    if verlof.get("gedeeltelijk"):
        start = verlof.get("van_minuten")
        eind = verlof.get("tot_minuten")
        start_heel = start in (None, 0)
        eind_heel = eind in (None, EINDE_VAN_DE_DAG)
        meer_dagen = verlof["van"] != verlof["tot"]
        van = "" if start_heel else minuten_naar_klok(int(start))
        tot = "" if eind_heel else minuten_naar_klok(int(eind))
        if meer_dagen:
            van = van and f"{_dag_kort(verlof['van'])} {van}"
            tot = tot and f"{_dag_kort(verlof['tot'])} {tot}"
        if start_heel and eind_heel:
            kern = "Vrij"
        elif start_heel:
            kern = f"Vrij tot {tot}"
        elif eind_heel:
            kern = f"Vrij vanaf {van}"
        elif meer_dagen:
            kern = f"Vrij van {van} tot {tot}"
        else:
            kern = f"Vrij {van}-{tot}"
    else:
        kern = "Vrij"
    if verlof.get("aangevraagd"):
        return f"(aangevraagd) {kern}"
    return kern


def werkgever_naam(*bronnen) -> str:
    """Winkelnaam uit het rooster of uit een dienst. Leeg als niets bekend is."""
    for bron in bronnen:
        if isinstance(bron, str):
            naam = bron.strip()
            if naam:
                return naam
            continue
        if isinstance(bron, dict):
            naam = (bron.get("werkgever") or bron.get("winkel") or "").strip()
            if naam:
                return naam
            continue
        if isinstance(bron, (list, tuple)):
            naam = werkgever_naam(*bron)
            if naam:
                return naam
    return ""


def _met_aanvraag(kern: str, verlof: dict) -> str:
    if verlof.get("aangevraagd"):
        return f"(aangevraagd) {kern}"
    return kern


def verlof_is_hele_dag(verlof: dict) -> bool:
    """Een hele dag, ook als MyManus 00:00–23:59 als deeltijd meestuurt."""
    if not verlof.get("gedeeltelijk"):
        return True
    start = verlof.get("van_minuten")
    eind = verlof.get("tot_minuten")
    return start in (None, 0) and eind in (None, EINDE_VAN_DE_DAG)


def titel_verlof_agenda(verlof: dict) -> str:
    """Titel in de gedeelde agenda. Het maandscherm houdt `Vrij`.

    Een hele dag noemt de winkel, zodat de gezinsagenda ziet waar je
    niet bent. Deeltijdverlof begint op de starttijd; de titel noemt
    het einde, net als bij een dienst.
    """
    if verlof_is_hele_dag(verlof):
        naam = werkgever_naam(verlof)
        kern = f"Verlof - {naam}" if naam else "Verlof"
        return _met_aanvraag(kern, verlof)
    eind = verlof.get("tot_minuten")
    if eind is None:
        eind = EINDE_VAN_DE_DAG
    return _met_aanvraag(f"{minuten_naar_klok(int(eind))} - verlof", verlof)


def dienst_is_afwezig(dienst: dict) -> bool:
    """MyManus zegt 'niet aanwezig' en de uurcode spreekt dat niet tegen.

    MyManus zet dat veld soms ook uit bij een gewone dienst met uurcode P
    (Productief). Dat is werk: een vrije dag heeft een eigen code, zoals FT.
    """
    waarde = dienst.get("aanwezig")
    if waarde is None or waarde:
        return False
    code = (dienst.get("uurcode") or "").strip().upper()
    return code != "P" and "productief" not in (dienst.get("uurcode_naam") or "").lower()


def dienst_feestdag_vrij(dienst: dict) -> bool:
    """Feestdag waarop MyManus 'niet aanwezig' zette. Werken blijft een dienst.

    Zonder aanwezigheidsveld, tot de volgende sync, blijft de oude dienst
    staan. De uurcode of de cao-datum herkent de feestdag.
    """
    if not dienst_is_afwezig(dienst):
        return False
    tekst = f"{dienst.get('uurcode') or ''} {dienst.get('uurcode_naam') or ''}".lower()
    if "feestdag" in tekst or (dienst.get("uurcode") or "").strip().upper() == "FT":
        return True
    dag = dienst["datum"]
    return dag in feestdagen(dag.year)


def uid_dienst_stuk(uniek: str, volgorde: int) -> str:
    """Eerste stuk houdt de bestaande UID. Een tweede stuk krijgt een eigen."""
    if volgorde <= 1:
        return uniek
    kern, _, rest = (uniek or "dienst").partition("@")
    return f"{kern}-deel-{int(volgorde)}@{rest or 'rooster-app'}"


_DAG = 24 * 60


def _abs_eind(start: int, eind: int) -> int:
    """Einde op een doorlopende as. 22:00–06:00 loopt tot 30:00.

    Hetzelfde begin en einde is geen etmaal maar niets, zoals ook het
    verlofsaldo het telt.
    """
    start = int(start)
    eind = int(eind)
    if eind < start:
        return eind + _DAG
    return eind


def _as(dag: date, minuten: int) -> int:
    """Minuten op één doorlopende as, zodat dagen niet los geteld worden."""
    return dag.toordinal() * _DAG + int(minuten)


def _dienst_periode(dienst: dict) -> tuple[int, int]:
    start = int(dienst["start_minuten"])
    dag = dienst["datum"]
    return _as(dag, start), _as(dag, _abs_eind(start, dienst["eind_minuten"]))


def _verlof_periode(verlof: dict) -> tuple[int, int]:
    """Eén aaneengesloten periode, van begindatum met tijd tot einddatum met tijd.

    23:59 is bij MyManus het einde van de dag. Als 24:00 rekenen, anders
    blijft er van een dienst tot middernacht een minuut werk over.
    """
    if not verlof.get("gedeeltelijk"):
        return _as(verlof["van"], 0), _as(verlof["tot"], _DAG)
    start = int(verlof.get("van_minuten") or 0)
    eind = verlof.get("tot_minuten")
    eind = _DAG if eind in (None, EINDE_VAN_DE_DAG) else int(eind)
    if verlof["van"] == verlof["tot"]:
        eind = _abs_eind(start, eind)
    return _as(verlof["van"], start), _as(verlof["tot"], eind)


def _heeft_duur(verlof: dict) -> bool:
    begin, eind = _verlof_periode(verlof)
    return eind > begin


def _bij_nachtdienst(verlof: dict, diensten: list[dict]) -> dict:
    """Verlof 02:00–04:00 op de begindatum van een nachtdienst hoort bij die nacht.

    Letterlijk ligt het vóór de dienst. Alleen als het op die datum geen
    enkele dienst raakt en in zijn geheel in het stuk na middernacht past,
    schuift het een dag op. De afspraak schuift mee, anders staat het
    verlof een nacht te vroeg in de agenda.
    """
    if verlof_is_hele_dag(verlof) or verlof["van"] != verlof["tot"]:
        return verlof
    begin, eind = _verlof_periode(verlof)
    perioden = [(dienst["datum"], *_dienst_periode(dienst)) for dienst in diensten]
    if any(begin < tot and eind > van for _dag, van, tot in perioden):
        return verlof
    for dag, _van, tot in perioden:
        middernacht = _as(dag, _DAG)
        if dag == verlof["van"] and middernacht <= begin + _DAG and eind + _DAG <= tot:
            morgen = dag + timedelta(days=1)
            return {**verlof, "van": morgen, "tot": morgen}
    return verlof


def _uid_verlof_deel(uniek: str, deel: str) -> str:
    kern, _, rest = uniek.partition("@")
    return f"{kern}-{deel}@{rest or 'rooster-app'}"


def _verlof_delen(verlof: dict) -> list[dict]:
    """Verlof over meer dagen: eerste dag, hele dagen ertussen, laatste dag.

    Het eerste deel houdt de bestaande UID, zodat de doorlopende afspraak
    van een vorige sync wordt bijgewerkt. De andere delen heten naar hun
    rol en niet naar hun datum: een verschoven einde blijft dan dezelfde
    afspraak.
    """
    if verlof_is_hele_dag(verlof):
        return [verlof]
    if verlof["van"] == verlof["tot"]:
        return [verlof]
    begin, eind = _verlof_periode(verlof)
    eerste, start = divmod(begin, _DAG)
    laatste, rest = divmod(eind, _DAG)

    def klok(dag: int, van_minuten: int, tot_minuten: int) -> dict:
        datum = date.fromordinal(dag)
        return {
            **verlof, "van": datum, "tot": datum,
            "van_minuten": van_minuten, "tot_minuten": tot_minuten,
        }

    delen = []
    heel_van = eerste
    if start:
        # 24:00 en niet 23:59: het verlof loopt door, dus er hoort geen
        # minuut tussen dit deel en het volgende te zitten.
        delen.append(("begin", klok(eerste, start, _DAG)))
        heel_van += 1
    if heel_van < laatste:
        delen.append(("heel", {
            **verlof,
            "van": date.fromordinal(heel_van),
            "tot": date.fromordinal(laatste - 1),
            "gedeeltelijk": False,
            "van_minuten": None,
            "tot_minuten": None,
        }))
    if rest:
        delen.append(("eind", klok(laatste, 0, rest)))
    basis = verlof.get("uniek") or uid_verlof(
        verlof["van"], verlof["tot"], verlof.get("code") or "", verlof.get("bron_id")
    )
    return [
        {**deel, "uniek": basis if index == 0 else _uid_verlof_deel(basis, rol)}
        for index, (rol, deel) in enumerate(delen)
    ]


def _trek_af(werk: tuple[int, int], vrij: tuple[int, int]) -> list[tuple[int, int]]:
    werk0, werk1 = werk
    vrij0, vrij1 = vrij
    if vrij1 <= werk0 or vrij0 >= werk1:
        return [werk]
    uit = []
    if vrij0 > werk0:
        uit.append((werk0, min(vrij0, werk1)))
    if vrij1 < werk1:
        uit.append((max(vrij1, werk0), werk1))
    return [(begin, eind) for begin, eind in uit if eind > begin]


def _pauze_abs(dienst: dict, begin: int, eind: int) -> tuple[int, int]:
    start = int(dienst["start_minuten"])
    dienst_eind = _abs_eind(start, dienst["eind_minuten"])
    p0 = int(begin)
    p1 = int(eind) if int(eind) > int(begin) else int(eind) + _DAG
    # Een pauze na middernacht hoort bij een nachtdienst, niet bij 00:xx.
    if p0 < start and dienst_eind > _DAG:
        p0 += _DAG
        p1 += _DAG
    return p0, p1


def _knip_dienst(dienst: dict, abs_start: int, abs_eind: int, uniek: str) -> dict:
    """Dienst terugbrengen tot het stuk dat nog gewerkt wordt."""
    dagen, start = divmod(int(abs_start), _DAG)
    eind = int(abs_eind) - dagen * _DAG
    nieuw = dict(dienst)
    nieuw["datum"] = dienst["datum"] + timedelta(days=dagen)
    nieuw["start_minuten"] = start
    nieuw["eind_minuten"] = eind
    nieuw["uniek"] = uniek
    pauzes = []
    pauze_minuten = 0
    for paar in dienst.get("pauzes") or []:
        if not isinstance(paar, (list, tuple)) or len(paar) < 2:
            continue
        p0, p1 = _pauze_abs(dienst, paar[0], paar[1])
        knip0 = max(p0, abs_start)
        knip1 = min(p1, abs_eind)
        if knip1 <= knip0:
            continue
        # Terug naar klokminuten van de (eventueel verschoven) dienstdatum.
        pauzes.append((knip0 - dagen * _DAG, knip1 - dagen * _DAG))
        pauze_minuten += knip1 - knip0
    nieuw["pauzes"] = pauzes
    nieuw["pauze_minuten"] = pauze_minuten
    nieuw["totaal_minuten"] = max(0, int(abs_eind) - int(abs_start) - pauze_minuten)
    return nieuw


def _hele_dag_dekt(verloven: list[dict], dag: date) -> bool:
    return any(
        verlof_is_hele_dag(verlof) and verlof["van"] <= dag <= verlof["tot"]
        for verlof in verloven
    )


def _feestdag_als_verlof(dienst: dict, werkgever: str) -> dict:
    """Zelfde UID als de dienst, zodat de oude werkafspraak wordt bijgewerkt."""
    naam = werkgever_naam(dienst, werkgever)
    return {
        "van": dienst["datum"],
        "tot": dienst["datum"],
        "code": dienst.get("uurcode") or "FT",
        "omschrijving": "",
        "memo": "",
        "soort": (dienst.get("uurcode_naam") or "Feestdag").strip() or "Feestdag",
        "gedeeltelijk": False,
        "aangevraagd": False,
        "uniek": dienst.get("uniek") or uid_dienst(dienst["datum"]),
        "werkgever": naam,
    }


def rooster_voor_agenda(
    diensten: list[dict],
    verloven: list[dict],
    werkgever: str = "",
) -> list[tuple[str, dict]]:
    """Diensten en verlof zoals ze in de agenda horen.

    Een hele verlofdag of een feestdag met 'niet aanwezig' wordt één
    vrije dag. De ingeplande dienst gaat eraf. Deeltijdverlof is één
    doorlopende periode en knipt de dienst in het stuk dat je nog werkt.
    Zonder overlap blijft de dienst zoals hij was: een verlof naast een
    vrije avond is geen extra werk. Een open aanvraag laat de dienst staan.
    Verlof zonder duur, zoals 09:00–09:00 op één dag, komt er niet in: het
    zegt niet hoe lang je weg bent, en een dienst weghalen op een gok is
    erger dan hem laten staan.
    """
    verloven = [
        _bij_nachtdienst(verlof, diensten)
        for verlof in verloven
        if _heeft_duur(verlof)
    ]
    goedgekeurd = [verlof for verlof in verloven if not verlof.get("aangevraagd")]
    deeltijd = [_verlof_periode(v) for v in goedgekeurd if not verlof_is_hele_dag(v)]
    vrije_delen = [deel for verlof in goedgekeurd for deel in _verlof_delen(verlof)]
    naam = werkgever_naam(werkgever, diensten)
    uit: list[tuple[str, dict]] = []
    gezien_feestdag: set[date] = set()

    for dienst in diensten:
        dag = dienst["datum"]
        if _hele_dag_dekt(goedgekeurd, dag):
            continue
        if dienst_feestdag_vrij(dienst):
            # Een vrije dag midden in deeltijdverlof staat er al als hele dag.
            if dag in gezien_feestdag or _hele_dag_dekt(vrije_delen, dag):
                continue
            gezien_feestdag.add(dag)
            uit.append(("verlof", _feestdag_als_verlof(dienst, naam)))
            continue
        origineel = _dienst_periode(dienst)
        rest = [origineel]
        for periode in deeltijd:
            rest = [deel for stuk in rest for deel in _trek_af(stuk, periode)]
        if rest == [origineel]:
            uit.append(("dienst", dienst))
            continue
        basis = dienst.get("uniek") or uid_dienst(
            dag, dienst.get("bron_id") or None, int(dienst.get("volgorde") or 1)
        )
        nul = _as(dag, 0)
        for index, (stuk0, stuk1) in enumerate(rest, start=1):
            uniek = uid_dienst_stuk(basis, index)
            uit.append(("dienst", _knip_dienst(dienst, stuk0 - nul, stuk1 - nul, uniek)))

    for verlof in verloven:
        kopie = dict(verlof)
        if not werkgever_naam(kopie):
            # Alleen de winkel van een dienst op deze verlofdagen. Een andere
            # dag in het venster mag de titel niet laten meeschuiven.
            eigen = ""
            dag = verlof["van"]
            while dag <= verlof["tot"] and not eigen:
                for dienst in diensten:
                    if dienst["datum"] == dag:
                        eigen = werkgever_naam(dienst)
                        if eigen:
                            break
                dag += timedelta(days=1)
            kopie["werkgever"] = eigen or werkgever_naam(werkgever)
        uit.extend(("verlof", deel) for deel in _verlof_delen(kopie))
    return uit


def omschrijving_verlof(verlof: dict) -> str:
    """Eigen tekst, dan de memo, dan de soort. Onderaan de markering.

    'Verlof (handmatige invoer)' is de standaardzin van MyManus, geen tekst
    die de gebruiker zelf heeft geschreven.
    """
    regels = []
    eigen = (verlof.get("omschrijving") or "").strip()
    if eigen and eigen != _GENERIEK_VERLOF:
        regels.append(eigen)
    memo = (verlof.get("memo") or "").strip()
    if memo:
        regels.append(memo)
    soort = (verlof.get("soort") or "").strip()
    if soort:
        regels.append(f"Soort: {soort}")
    regels.append("")
    regels.append(MARKERING)
    return "\n".join(regels)


def uid_voor_icloud(basis_uid: str, kenmerk: str) -> str:
    """UID voor de gedeelde agenda, herkenbaar als van deze installatie.

    Het kale dienst-id is in een gezinsagenda niet genoeg: alleen een UID
    met dit voorvoegsel én het kenmerk van deze add-on mag worden gewijzigd
    of verwijderd.
    """
    kern = (basis_uid or "afspraak").split("@", 1)[0]
    return f"rooster-app-{kern}@{kenmerk}"


def titel_dienst(eind: int, winkel: str) -> str:
    """Eindtijd en winkelnaam, zoals de afspraken die er al stonden.

    De begintijd staat niet in de titel. Wie de agenda openslaat ziet
    wanneer de dienst afloopt, niet wanneer hij begint.
    """
    naam = winkel.strip() if winkel else "Dienst"
    return f"{minuten_naar_klok(eind)} - {naam}"


def afdelingscode(waarde) -> str:
    """Code uit MyManus, met een voorloopnul als het één cijfer is.

    De notitie schrijft `03 - Voorbeeld`. Een losse 3 uit het rooster wordt
    zo dezelfde tekst. Een code die al twee tekens heeft blijft staan.
    """
    if waarde is None:
        return ""
    tekst = str(waarde).strip()
    if tekst.isdigit() and len(tekst) == 1:
        return tekst.zfill(2)
    return tekst


def _duur(minuten: int) -> str:
    """Netto of pauze als `6u15m`. Uren zonder voorloopnul, minuten met."""
    totaal = max(0, int(minuten))
    uren, rest = divmod(totaal, 60)
    return f"{uren}u{rest:02d}m"


def omschrijving_dienst(dienst: dict) -> str:
    """De notitie, in dezelfde volgorde als de afspraken die er al stonden.

    Geen locatieveld en geen URL: die horen niet in die afspraken.
    De laatste regel is de markering, ook bij onze eigen afspraken.
    """
    winkel = (dienst.get("winkel") or "").strip()
    winkel_code = (dienst.get("winkel_code") or "").strip()
    if winkel and winkel_code:
        locatie = f"Locatie: {winkel} ({winkel_code})"
    elif winkel:
        locatie = f"Locatie: {winkel}"
    elif winkel_code:
        locatie = f"Locatie: ({winkel_code})"
    else:
        locatie = "Locatie:"
    code = afdelingscode(dienst.get("afdeling_code"))
    afdeling = (dienst.get("afdeling") or "").strip()
    if code and afdeling:
        afdeling_regel = f"Afdeling: {code} - {afdeling}"
    elif code:
        afdeling_regel = f"Afdeling: {code}"
    elif afdeling:
        afdeling_regel = f"Afdeling: {afdeling}"
    else:
        afdeling_regel = "Afdeling:"
    return "\n".join([
        locatie,
        afdeling_regel,
        f"Werktijd: {_duur(dienst.get('totaal_minuten') or 0)}",
        f"Pauze: {_duur(dienst.get('pauze_minuten') or 0)}",
        "",
        MARKERING,
    ])


def _alarm(uren: int) -> list[str]:
    """Eén herinnering voor de dienst begint. 0 uur betekent geen alarm."""
    if uren <= 0:
        return []
    return [
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        "DESCRIPTION:Herinnering",
        f"TRIGGER:-PT{int(uren)}H",
        "END:VALARM",
    ]


def _tijdzone() -> str:
    # Een vaste VTIMEZONE, zodat de iPhone de tijden als Amsterdam leest en
    # niet als zwevende kloktijden die bij een reis verschuiven.
    return "\r\n".join([
        "BEGIN:VTIMEZONE",
        "TZID:Europe/Amsterdam",
        "BEGIN:DAYLIGHT",
        "DTSTART:19700329T020000",
        "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU",
        "TZOFFSETFROM:+0100",
        "TZOFFSETTO:+0200",
        "TZNAME:CEST",
        "END:DAYLIGHT",
        "BEGIN:STANDARD",
        "DTSTART:19701025T030000",
        "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU",
        "TZOFFSETFROM:+0200",
        "TZOFFSETTO:+0100",
        "TZNAME:CET",
        "END:STANDARD",
        "END:VTIMEZONE",
    ])


def _stamp(dag: date, minuten: int) -> str:
    return f"{dag.strftime('%Y%m%d')}T{minuten_naar_klok(minuten).replace(':', '')}00"


def _einde(datum: date, start: int, eind: int) -> tuple[date, int]:
    """DTEND hoort op een kloktijd. 24:00 (1440) is 00:00 de volgende dag."""
    if eind >= 24 * 60:
        dagen, rest = divmod(int(eind), 24 * 60)
        return datum + timedelta(days=dagen), rest
    if eind < start:
        return datum + timedelta(days=1), eind
    return datum, eind


def _dtstamp(nu: datetime | None) -> str:
    moment = nu or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    else:
        moment = moment.astimezone(timezone.utc)
    return moment.strftime("%Y%m%dT%H%M%SZ")


def ics_voor_icloud(
    dienst: dict | None,
    verlof: dict | None,
    kenmerk: str,
    nu: datetime | None = None,
    alarm_uren: int = 2,
) -> tuple[str, str]:
    """Eén VEVENT in een VCALENDAR, met de titel en de notitie voor de agenda.

    De VTIMEZONE zit erbij omdat een losse PUT anders zwevende kloktijden
    wordt. Het kenmerk staat in de UID én in X-ROOSTER-APP: allebei moeten
    kloppen voor we een bestaande afspraak aanraken.
    """
    if dienst is not None:
        basis = dienst.get("uniek") or uid_dienst(
            dienst["datum"],
            dienst.get("bron_id") or None,
            int(dienst.get("volgorde") or 1),
        )
        uid = uid_voor_icloud(basis, kenmerk)
        start = int(dienst["start_minuten"])
        eind = int(dienst["eind_minuten"])
        eind_datum, eind_klok = _einde(dienst["datum"], start, eind)
        titel = titel_dienst(eind, dienst.get("winkel") or "")
        tekst = omschrijving_dienst(dienst)
        blok = [
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{_dtstamp(nu)}",
            f"DTSTART;TZID=Europe/Amsterdam:{_stamp(dienst['datum'], start)}",
            f"DTEND;TZID=Europe/Amsterdam:{_stamp(eind_datum, eind_klok)}",
            f"SUMMARY:{_escape(titel)}",
            f"DESCRIPTION:{_escape(tekst)}",
            f"X-ROOSTER-APP:{kenmerk}",
        ]
        blok.extend(_alarm(alarm_uren))
        blok.append("END:VEVENT")
    elif verlof is not None:
        basis = verlof.get("uniek") or uid_verlof(
            verlof["van"],
            verlof["tot"],
            verlof.get("code") or "",
            verlof.get("bron_id"),
        )
        uid = uid_voor_icloud(basis, kenmerk)
        titel = titel_verlof_agenda(verlof)
        tekst = omschrijving_verlof(verlof)
        # Een deeltijdverlof heeft een kloktijd. Een hele dag blijft een
        # datum zonder tijd, en krijgt geen herinnering: het is geen dienst.
        if verlof.get("gedeeltelijk") and not verlof_is_hele_dag(verlof):
            start = int(verlof.get("van_minuten") or 0)
            eind = int(verlof["tot_minuten"]) if verlof.get("tot_minuten") is not None else EINDE_VAN_DE_DAG
            eind_datum, eind_klok = verlof["tot"], eind
            if verlof["van"] == verlof["tot"]:
                # 22:00–06:00 op één datum loopt door in de volgende dag.
                eind_datum, eind_klok = _einde(verlof["tot"], start, eind)
            begin = [
                f"DTSTART;TZID=Europe/Amsterdam:{_stamp(verlof['van'], start)}",
                f"DTEND;TZID=Europe/Amsterdam:{_stamp(eind_datum, eind_klok)}",
            ]
        else:
            einde = verlof["tot"] + timedelta(days=1)
            begin = [
                f"DTSTART;VALUE=DATE:{verlof['van'].strftime('%Y%m%d')}",
                f"DTEND;VALUE=DATE:{einde.strftime('%Y%m%d')}",
            ]
        blok = [
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{_dtstamp(nu)}",
            *begin,
            f"SUMMARY:{_escape(titel)}",
            f"DESCRIPTION:{_escape(tekst)}",
            "TRANSP:TRANSPARENT",
            f"X-ROOSTER-APP:{kenmerk}",
            "END:VEVENT",
        ]
    else:
        raise ValueError("geen dienst of verlof")
    regels = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Rooster App//NL",
        "CALSCALE:GREGORIAN",
        _tijdzone(),
    ]
    regels.extend(_vouw(regel) for regel in blok)
    regels.append("END:VCALENDAR")
    return uid, "\r\n".join(regels) + "\r\n"


def ontvouw_ics(ics: str) -> list[str]:
    tekst = ics.replace("\r\n", "\n").replace("\r", "\n")
    regels = []
    for regel in tekst.split("\n"):
        if regel[:1] in (" ", "\t") and regels:
            regels[-1] += regel[1:]
        elif regel:
            regels.append(regel)
    return regels


def _ics_unescape(tekst: str) -> str:
    uit = []
    index = 0
    while index < len(tekst):
        if tekst[index] == "\\" and index + 1 < len(tekst):
            teken = tekst[index + 1]
            if teken in ("n", "N"):
                uit.append("\n")
            else:
                uit.append(teken)
            index += 2
            continue
        uit.append(tekst[index])
        index += 1
    return "".join(uit)


def kern_van_ics(ics: str) -> dict:
    """Velden van de VEVENT. De VTIMEZONE telt niet mee.

    Die staat vóór de afspraak en heeft zelf een DTSTART en een RRULE.
    Wie de eerste de beste regel pakt, ziet 1970 en een reeks, en het
    venster of het voorbeeld klopt niet meer. Apple mag de tijdzone
    herschrijven zonder dat wij de afspraak opnieuw zetten.
    """
    velden: dict[str, str] = {}
    alarm = ""
    stapel: list[str] = []
    for regel in ontvouw_ics(ics):
        boven = regel.upper()
        if boven.startswith("BEGIN:"):
            stapel.append(boven.split(":", 1)[1].strip())
            continue
        if boven.startswith("END:"):
            if stapel:
                stapel.pop()
            continue
        if "VEVENT" not in stapel or ":" not in regel:
            continue
        naam, waarde = regel.split(":", 1)
        sleutel = naam.split(";", 1)[0].upper()
        # De herinnering zit in de afspraak. Zijn tekst is geen notitie.
        if stapel[-1] == "VALARM":
            if sleutel == "TRIGGER" and not alarm:
                alarm = waarde
            continue
        if stapel[-1] != "VEVENT":
            continue
        velden.setdefault(sleutel, waarde)
    return {
        "uid": velden.get("UID", ""),
        "samenvatting": _ics_unescape(velden.get("SUMMARY", "")),
        "omschrijving": _ics_unescape(velden.get("DESCRIPTION", "")),
        "url": _ics_unescape(velden.get("URL", "")),
        "start": velden.get("DTSTART", ""),
        "einde": velden.get("DTEND", ""),
        "kenmerk": velden.get("X-ROOSTER-APP", ""),
        "transparant": velden.get("TRANSP", ""),
        "status": velden.get("STATUS", ""),
        "alarm": alarm,
    }


def zelfde_afspraak(gewenst: dict, bestaand: dict) -> bool:
    """Alleen de afspraak zelf. Een andere VTIMEZONE is geen wijziging.

    STATUS:CANCELLED is een verwijdering die de agenda-app verbergt. Dezelfde
    titel en tijd betekenen dan niet dat de afspraak er nog staat.
    """
    if (bestaand.get("status") or "").upper() == "CANCELLED":
        return False
    for sleutel in ("samenvatting", "omschrijving", "start", "einde", "alarm"):
        if gewenst.get(sleutel, "") != bestaand.get(sleutel, ""):
            return False
    return True

