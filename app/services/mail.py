# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Mail-Versand über SMTP – Zugangsdaten aus den Einstellungen (Gruppe „E-Mail“, nur Admin).

Das Passwort liegt verschlüsselt in der Datenbank (services/geheim.py). `senden` verschickt eine Nachricht mit
optionalen Anhängen (z. B. PDF-Reports) und meldet Fehler als `MailFehler` mit verständlichem deutschem Text.
Jeder Versuch landet im Änderungsprotokoll (Objektart „E-Mail“: Betreff, Empfänger, Anhänge, ggf. Fehler –
ohne Mailtext). Nur Pythons eigenes smtplib, keine weitere Abhängigkeit.
"""
import errno
import smtplib
import socket
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from sqlalchemy.orm import Session

from app.services import app_einstellungen, geheim

VERBINDUNGEN = {"starttls": "STARTTLS (meist Port 587)", "ssl": "SSL/TLS (meist Port 465)",
                "keine": "unverschlüsselt (nicht empfohlen)"}
ZEITLIMIT = 20  # Sekunden


class MailFehler(Exception):
    pass


# Fehler, die nur besagen, dass diese Adressfamilie hier gar nicht geroutet wird (typisch: IPv6 im Container) –
# sie verdecken sonst den eigentlichen Grund bei der anderen Adresse.
_FAMILIE_FEHLT = {errno.ENETUNREACH, errno.EADDRNOTAVAIL, errno.EAFNOSUPPORT}


class _SMTP(smtplib.SMTP):
    """Wie smtplib.SMTP, sammelt aber beim Verbindungsaufbau die Fehler aller Adressen des Servers (ExceptionGroup)
    statt nur den der ersten – sonst meldet z. B. ein fehlendes IPv6 „Network is unreachable“, obwohl IPv4 das
    eigentliche Problem hat."""
    def _get_socket(self, host, port, timeout):
        return socket.create_connection((host, port), timeout, self.source_address, all_errors=True)


class _SMTP_SSL(smtplib.SMTP_SSL, _SMTP):  # MRO: SMTP_SSL._get_socket → _SMTP._get_socket → TLS drumherum
    pass


def _verbindungsfehler(e: BaseException) -> str:
    """Verständlicher Grund für einen gescheiterten Verbindungsaufbau."""
    if isinstance(e, ExceptionGroup):
        fehler = list(e.exceptions)
        e = next((f for f in fehler if getattr(f, "errno", None) not in _FAMILIE_FEHLT), fehler[0])
    if isinstance(e, socket.gaierror):
        return "Servername nicht gefunden – Schreibweise prüfen"
    if isinstance(e, TimeoutError):
        return f"keine Antwort innerhalb von {ZEITLIMIT} s – Port evtl. durch Firewall, Router oder Provider gesperrt"
    if isinstance(e, ConnectionRefusedError):
        return "Verbindung abgelehnt – Port und Verbindungsart prüfen"
    return str(e)


@dataclass
class Konfiguration:
    server: str
    port: int
    verbindung: str
    benutzer: str
    passwort: str | None  # None: keins gespeichert bzw. nicht lesbar (anderer SECRET_KEY)
    passwort_unlesbar: bool
    absender: str
    absender_name: str
    antwort_an: str

    @property
    def fehlt(self) -> str | None:
        """Was noch fehlt, damit gesendet werden kann (oder None)."""
        if not self.server:
            return "Kein Mailserver eingetragen (Einstellungen → E-Mail)."
        if not self.absender:
            return "Keine Absenderadresse eingetragen (Einstellungen → E-Mail)."
        if self.passwort_unlesbar:
            return "Das gespeicherte Passwort lässt sich nicht lesen (anderer SECRET_KEY) – bitte neu eingeben."
        if self.benutzer and not self.passwort:
            return "Benutzername ohne Passwort – bitte das Passwort eintragen."
        return None


def konfiguration(db: Session) -> Konfiguration:
    e = app_einstellungen.laden(db)
    passwort = geheim.entschluesseln(e.mail_passwort) if e.mail_passwort else None
    return Konfiguration(e.mail_server, e.mail_port, e.mail_verbindung, e.mail_benutzer, passwort,
                         bool(e.mail_passwort) and passwort is None, e.mail_absender, e.mail_absender_name,
                         e.mail_antwort_an)


def senden(db: Session, an: str | list[str], betreff: str, text: str,
           anhaenge: list[tuple[str, bytes, str]] = ()) -> None:
    """Nachricht senden; `anhaenge`: (Dateiname, Inhalt, MIME-Typ wie „application/pdf“). Schreibt einen
    Protokolleintrag (gesendet bzw. fehlgeschlagen); speichern muss der Aufrufer."""
    empfaenger = [an] if isinstance(an, str) else list(an)
    betreff = mit_installation(betreff)
    try:
        _senden(db, empfaenger, betreff, text, anhaenge)
    except MailFehler as e:
        _protokollieren(db, empfaenger, betreff, anhaenge, str(e))
        raise
    _protokollieren(db, empfaenger, betreff, anhaenge, None)


def mit_installation(betreff: str) -> str:
    """Installationsbezeichnung (.env) in den Betreff: „Ladefalke – …“ wird „Ladefalke (Muster GmbH) – …“, sonst
    angehängt („Dein Ladereport Q3 2026 (Muster GmbH)“); ohne Bezeichnung unverändert."""
    from app.formatierung import installation
    name = installation()
    if not name or f"({name})" in betreff:
        return betreff
    if betreff.startswith("Ladefalke "):
        return f"Ladefalke ({name}){betreff[len('Ladefalke'):]}"
    return f"{betreff} ({name})"


def _groesse(n: int) -> str:
    return f"{n} B" if n < 1024 else f"{n / 1024:.0f} KB" if n < 1024 * 1024 else f"{n / 1024 / 1024:.1f} MB"


def _protokollieren(db: Session, empfaenger: list[str], betreff: str, anhaenge, fehler: str | None) -> None:
    """Eintrag im Änderungsprotokoll – bewusst ohne Mailtext (kann persönliche Zahlen enthalten)."""
    from app.services import protokoll
    felder = {"An": [None, ", ".join(empfaenger)]}
    if anhaenge:
        felder["Anhänge"] = [None, ", ".join(f"{name} ({_groesse(len(inhalt))})" for name, inhalt, _ in anhaenge)]
    if fehler:
        felder["Fehler"] = [None, fehler]
    protokoll.eintragen(db, "versand_fehlgeschlagen" if fehler else "gesendet", "mail", betreff, felder=felder)


def _senden(db: Session, empfaenger: list[str], betreff: str, text: str, anhaenge) -> None:
    k = konfiguration(db)
    if fehlt := k.fehlt:
        raise MailFehler(fehlt)
    nachricht = EmailMessage()
    from app.formatierung import installation
    absender_name = k.absender_name  # Standard „Ladefalke“ bzw. leer: mit Installationsbezeichnung ergänzt
    if installation() and absender_name in ("", "Ladefalke"):
        absender_name = f"Ladefalke ({installation()})"
    nachricht["From"] = formataddr((absender_name, k.absender)) if absender_name else k.absender
    nachricht["To"] = ", ".join(empfaenger)
    if k.antwort_an:
        nachricht["Reply-To"] = k.antwort_an
    nachricht["Subject"] = betreff
    nachricht["Date"] = formatdate(localtime=True)
    nachricht["Message-ID"] = make_msgid(domain=k.absender.rsplit("@", 1)[-1])
    nachricht.set_content(text)
    for name, inhalt, mime in anhaenge:
        haupt, _, unter = mime.partition("/")
        nachricht.add_attachment(inhalt, maintype=haupt, subtype=unter or "octet-stream", filename=name)

    kontext = ssl.create_default_context()
    try:
        if k.verbindung == "ssl":
            verbindung = _SMTP_SSL(k.server, k.port, timeout=ZEITLIMIT, context=kontext)
        else:
            verbindung = _SMTP(k.server, k.port, timeout=ZEITLIMIT)
        with verbindung as s:
            if k.verbindung == "starttls":
                s.starttls(context=kontext)
            if k.benutzer:
                s.login(k.benutzer, k.passwort or "")
            s.send_message(nachricht)
    except smtplib.SMTPAuthenticationError:
        raise MailFehler("Anmeldung am Mailserver abgelehnt – Benutzername und Passwort prüfen.") from None
    except smtplib.SMTPRecipientsRefused as e:
        raise MailFehler(f"Empfänger abgelehnt: {', '.join(e.recipients)}.") from None
    except smtplib.SMTPSenderRefused as e:
        raise MailFehler(f"Absender {e.sender} abgelehnt – darf dieses Konto mit dieser Adresse senden?") from None
    except smtplib.SMTPNotSupportedError:
        raise MailFehler("Der Server unterstützt die gewählte Verbindungsart nicht (STARTTLS/SSL prüfen).") from None
    except smtplib.SMTPServerDisconnected:
        raise MailFehler("Der Mailserver hat die Verbindung getrennt – Verbindungsart und Port prüfen.") from None
    except smtplib.SMTPException as e:  # vor OSError: SMTPException ist eine Unterklasse davon
        raise MailFehler(f"Der Mailserver hat abgelehnt: {e}") from None
    except ssl.SSLError as e:
        raise MailFehler(f"TLS-Fehler ({e.reason or e}) – Verbindungsart und Port prüfen.") from None
    except (OSError, ExceptionGroup) as e:  # Name unbekannt, Verbindung abgelehnt, Zeitüberschreitung
        raise MailFehler(f"Mailserver {k.server}:{k.port} nicht erreichbar ({_verbindungsfehler(e)}).") from None
