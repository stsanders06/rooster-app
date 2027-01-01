"""De maand als kalender: per dag één soort, en de gegevens voor het dagpaneel.

Het maandscherm laat per dag maar één ding zien. Daarom staat hier de
volgorde: wie vrij heeft, ziet verlof en niet de dienst die er nog onder ligt.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from agenda import dienst_feestdag_vrij, titel_verlof
from datums import WEEKDAGEN, dagen_in_maand, minuten_naar_klok
from overzicht import (
    _minuten_naar_uren,
    dienst_is_afwezig,
    dienst_is_opgenomen_verlof,
    dienst_is_verlof,
    ontdubbel_diensten,
)

# Een dienst die vanaf twaalf uur begint heet laat. Alleen voor de kleur.
LAAT_VANAF = 12 * 60


def _dienst(dienst: dict) -> dict:
    return {
        "van": minuten_naar_klok(dienst["start_minuten"]),
        "tot": minuten_naar_klok(dienst["eind_minuten"]),
        "uren": _minuten_naar_uren(dienst.get("totaal_minuten") or 0),
        "pauze": int(dienst.get("pauze_minuten") or 0),
        "plek": " · ".join(stuk for stuk in (dienst.get("afdeling"), dienst.get("winkel")) if stuk),
        "code": dienst.get("uurcode_naam") or "",
        "afwezig": dienst_is_afwezig(dienst),
    }


def _soort(diensten: list[dict], verloven: list[dict]) -> tuple[str, str]:
    """De kleur en het woord in het vakje."""
    hele = [v for v in verloven if not v.get("gedeeltelijk")]
    if any(not v.get("aangevraagd") for v in hele):
        return "verlof", "verlof"
    if diensten:
        if all(dienst_feestdag_vrij(d) for d in diensten):
            return "verlof", "feest"
        if all(dienst_is_opgenomen_verlof(d, []) for d in diensten):
            return "verlof", "verlof"
        if all(dienst_is_verlof(d) for d in diensten):
            return "weg", "ziek"
    # Een aanvraag is nog geen vrije dag: de dienst blijft dan zichtbaar.
    # "Niet aanwezig" alleen is geen reden om een dienst weg te halen: MyManus
    # zet dat ook op dagen waarop je wel werkt. Een dienst missen is erger dan
    # er een te veel zien. De agenda laat hem om dezelfde reden staan.
    werk = [d for d in diensten if not dienst_feestdag_vrij(d) and not dienst_is_verlof(d)]
    if diensten and not werk:
        return "weg", "afwezig"
    if werk:
        eerste = werk[0]
        soort = "laat" if eerste["start_minuten"] >= LAAT_VANAF else "vroeg"
        return soort, minuten_naar_klok(eerste["start_minuten"]).removeprefix("0")
    if hele:
        return "aanvraag", "verlof"
    return "vrij", ""


def _vrij_om(soort: str, label: str, verloven: list[dict]) -> str:
    """De kop van het paneel op een dag waarop je niet werkt.

    De dienst blijft in MyManus staan. Groot in beeld lijkt die op werk.
    """
    if soort == "aanvraag":
        return "Verlof aangevraagd"
    if soort == "verlof":
        heel = next((v for v in verloven if not v.get("gedeeltelijk") and not v.get("aangevraagd")), None)
        return titel_verlof(heel) if heel else {"feest": "Feestdag, vrij"}.get(label, "Verlof")
    if soort == "weg":
        return label.capitalize()
    return ""


def _volgende(diensten: list[dict], verloven: list[dict], vandaag: date, nu_minuten: int) -> dict | None:
    for dienst in diensten:
        if dienst["datum"] < vandaag:
            continue
        nachtdienst = dienst["eind_minuten"] < dienst["start_minuten"]
        if dienst["datum"] == vandaag and dienst["eind_minuten"] <= nu_minuten and not nachtdienst:
            continue
        vrij = [v for v in verloven if v["van"] <= dienst["datum"] <= v["tot"]]
        if _soort([dienst], vrij)[0] in ("vroeg", "laat"):
            return {"datum": dienst["datum"], **_dienst(dienst)}
    return None


def bouw_kalender(
    jaar: int,
    maand: int,
    diensten: list[dict],
    verloven: list[dict],
    bekende_weken: set[date],
    vandaag: date,
    nu_minuten: int,
) -> dict:
    diensten = ontdubbel_diensten(diensten)
    eerste = date(jaar, maand, 1)
    laatste = date(jaar, maand, dagen_in_maand(jaar, maand))
    dagen = []
    for nummer in range(1, laatste.day + 1):
        dag = date(jaar, maand, nummer)
        van_dag = [d for d in diensten if d["datum"] == dag]
        vrij = [v for v in verloven if v["van"] <= dag <= v["tot"]]
        soort, label = _soort(van_dag, vrij)
        dagen.append({
            "datum": dag,
            "nummer": nummer,
            "weekdag": WEEKDAGEN[dag.weekday()],
            "soort": soort,
            "label": label,
            "vrij_om": _vrij_om(soort, label, vrij),
            "vandaag": dag == vandaag,
            "diensten": [_dienst(d) for d in van_dag],
            "uren": sum((_minuten_naar_uren(d.get("totaal_minuten") or 0) for d in van_dag), Decimal(0)),
            "verlof": [titel_verlof(v) for v in vrij],
        })
    # In de lopende maand gaat het om vandaag. In een andere maand is de
    # eerste dag waarop iets staat het nuttigst.
    gekozen = next((d for d in dagen if d["vandaag"]), None) or next(
        (d for d in dagen if d["soort"] != "vrij"), None
    )
    bekend = [maandag + timedelta(days=6) for maandag in bekende_weken]
    bekend += [d["datum"] for d in diensten]
    tot = max(bekend, default=None)
    if laatste < vandaag or (tot is not None and tot >= laatste):
        rooster = "heel"
    elif tot is None or tot < eerste:
        rooster = "geen"
    else:
        rooster = "deels"
    return {
        "leeg": eerste.weekday(),
        "dagen": dagen,
        "gekozen": gekozen["nummer"] if gekozen else None,
        "rooster": rooster,
        "rooster_tot": tot,
        "volgende": _volgende(diensten, verloven, vandaag, nu_minuten),
    }
