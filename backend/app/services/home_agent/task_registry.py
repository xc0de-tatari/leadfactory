"""Vordefinierte Joystick-Tasks — feste Schritte, keine offene KI-Fantasie."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional

from app.services.campaign_content_builder import SNIPPET_PACKS


StepType = Literal["message", "ask", "choice", "confirm", "execute"]


@dataclass
class StepField:
    key: str
    label: str
    input_type: str = "text"  # text | textarea | datetime | …
    placeholder: str = ""
    choices: Optional[List[str]] = None
    required: bool = True


@dataclass
class TaskStep:
    id: str
    type: StepType
    prompt: str
    fields: List[StepField] = field(default_factory=list)
    choices: List[str] = field(default_factory=list)
    hint: str = ""


@dataclass
class AgentTaskDef:
    id: str
    title: str
    description: str
    icon: str
    category: str
    estimated_minutes: int
    steps: List[TaskStep]
    navigate_on_complete: Optional[str] = None


TASKS: Dict[str, AgentTaskDef] = {
    "pulse_insights": AgentTaskDef(
        id="pulse_insights",
        title="Pulse-Überblick",
        description="Laufende Jobs, letzte Ergebnisse und was als Nächstes dran ist.",
        icon="activity",
        category="pulse",
        estimated_minutes=1,
        navigate_on_complete="jobs",
        steps=[
            TaskStep(
                id="intro",
                type="message",
                prompt=(
                    "Ich hole dir einen kompakten Pulse-Überblick: laufende Scans, "
                    "fertige Jobs und Fehler — alles aus deinem Mandanten."
                ),
            ),
            TaskStep(
                id="confirm",
                type="confirm",
                prompt="Pulse-Daten jetzt laden und zusammenfassen?",
            ),
            TaskStep(id="run", type="execute", prompt="Pulse wird ausgewertet …"),
        ],
    ),
    "sales_snapshot": AgentTaskDef(
        id="sales_snapshot",
        title="Sales Hub Analyse",
        description="Pipeline, offene Aufgaben, Gewartet-Antworten — Kurzdiagnose für heute.",
        icon="handshake",
        category="sales",
        estimated_minutes=1,
        navigate_on_complete="sales",
        steps=[
            TaskStep(
                id="intro",
                type="message",
                prompt="Ich analysiere deine Sales-Pipeline: Gewartet, Qualifiziert, Termine und überfällige Aufgaben.",
            ),
            TaskStep(id="confirm", type="confirm", prompt="Sales-Snapshot jetzt erstellen?"),
            TaskStep(id="run", type="execute", prompt="Sales-Daten werden geladen …"),
        ],
    ),
    "discovery_google": AgentTaskDef(
        id="discovery_google",
        title="Discovery starten",
        description="Google-Places-Scan Schritt für Schritt — Branche, Ort, Umfang.",
        icon="scan",
        category="discovery",
        estimated_minutes=5,
        navigate_on_complete="jobs",
        steps=[
            TaskStep(
                id="intro",
                type="message",
                prompt=(
                    "Discover-Lauf (Google + Impressum/E-Mail) — zuerst Start sofort oder geplant, "
                    "dann Branche und Region wie im Collect-Wizard."
                ),
            ),
            TaskStep(
                id="start_mode",
                type="choice",
                prompt="Wann soll der Discover-Lauf starten?",
                choices=[
                    "Sofort starten",
                    "Geplant — Datum & Uhrzeit",
                ],
            ),
            TaskStep(
                id="scheduled_at",
                type="ask",
                prompt="Start — Datum & Uhrzeit (Kalender)",
                fields=[
                    StepField(
                        key="scheduled_at",
                        label="Datum & Uhrzeit",
                        input_type="datetime",
                        required=True,
                    ),
                ],
                hint="Erscheint im Pulse-Kalender und startet automatisch zum gewählten Zeitpunkt.",
            ),
            TaskStep(
                id="query",
                type="ask",
                prompt="Welche Branche oder welches Suchwort?",
                fields=[
                    StepField(
                        key="query",
                        label="Branche / Suchbegriff",
                        placeholder="z. B. Logistik, Softwareunternehmen",
                    ),
                ],
            ),
            TaskStep(
                id="location",
                type="ask",
                prompt="In welcher Stadt oder Region?",
                fields=[
                    StepField(
                        key="location",
                        label="Ort",
                        placeholder="z. B. Kelsterbach, Frankfurt am Main",
                    ),
                ],
            ),
            TaskStep(
                id="max_results",
                type="choice",
                prompt="Wie viele Treffer maximal?",
                choices=["100", "200", "300"],
            ),
            TaskStep(
                id="confirm",
                type="confirm",
                prompt="Discover-Job mit diesen Angaben starten?",
            ),
            TaskStep(id="run", type="execute", prompt="Discover-Job wird gestartet …"),
        ],
    ),
    "lead_group_city": AgentTaskDef(
        id="lead_group_city",
        title="Leads gruppieren",
        description="Leads nach Stadt/Ort suchen und in einen neuen Ordner legen.",
        icon="folder",
        category="leads",
        estimated_minutes=3,
        navigate_on_complete="leads",
        steps=[
            TaskStep(
                id="intro",
                type="message",
                prompt=(
                    "Ich lege einen Lead-Ordner an und fülle ihn per gespeichertem Filter "
                    "(Stadt-Suche). Du kannst den Namen frei wählen."
                ),
            ),
            TaskStep(
                id="city",
                type="ask",
                prompt="Welche Stadt oder welcher Suchbegriff für die Leads?",
                fields=[
                    StepField(key="city", label="Stadt / Suche", placeholder="z. B. Kelsterbach"),
                ],
            ),
            TaskStep(
                id="group_name",
                type="ask",
                prompt="Wie soll der Ordner heißen?",
                fields=[
                    StepField(
                        key="group_name",
                        label="Ordnername",
                        placeholder="z. B. Kelsterbach · Logistik",
                    ),
                ],
            ),
            TaskStep(
                id="confirm",
                type="confirm",
                prompt="Ordner anlegen und passende Leads per Filter synchronisieren?",
            ),
            TaskStep(id="run", type="execute", prompt="Gruppe wird erstellt …"),
        ],
    ),
    "campaign_setup": AgentTaskDef(
        id="campaign_setup",
        title="Outreach-Kampagne planen",
        description=(
            "Playbook für deine erste Kampagne: Zielgruppe, bis zu 3 Schritte, Snippets & Logo — "
            "sofort oder mit Starttermin."
        ),
        icon="send",
        category="outreach",
        estimated_minutes=12,
        navigate_on_complete="campaigns",
        steps=[
            TaskStep(
                id="intro",
                type="message",
                prompt=(
                    "Ich führe dich durch deine Outreach-Kampagne — Sequenz, Snippets, Logo, Vorschau. "
                    "Zuerst entscheiden wir: sofort live oder geplanter Start."
                ),
            ),
            TaskStep(
                id="start_mode",
                type="choice",
                prompt="Wann soll die Kampagne starten?",
                choices=[
                    "Sofort starten (nach Anlegen)",
                    "Geplant — Datum & Uhrzeit (nächste Schritte)",
                ],
            ),
            TaskStep(
                id="scheduled_at",
                type="ask",
                prompt="Start der Kampagne — Datum & Uhrzeit (Kalender)",
                fields=[
                    StepField(
                        key="scheduled_at",
                        label="Datum & Uhrzeit",
                        input_type="datetime",
                        required=True,
                    ),
                ],
                hint="Die Kampagne erscheint im Outreach-Kalender und startet automatisch zu diesem Zeitpunkt.",
            ),
            TaskStep(
                id="name",
                type="ask",
                prompt="Wie soll die Kampagne heißen?",
                fields=[StepField(key="campaign_name", label="Kampagnenname")],
            ),
            TaskStep(
                id="audience",
                type="choice",
                prompt="Welche Leads sollen angeschrieben werden?",
                choices=[
                    "Alle mit E-Mail",
                    "Nur Stadt-Filter (nächster Schritt)",
                    "Später manuell in Outreach",
                ],
            ),
            TaskStep(
                id="city_filter",
                type="ask",
                prompt="Stadt für den Lead-Filter",
                fields=[
                    StepField(
                        key="filter_city",
                        label="Stadt",
                        placeholder="Kelsterbach",
                        required=True,
                    ),
                ],
            ),
            TaskStep(
                id="step_count",
                type="choice",
                prompt="Wie viele Sequenz-Schritte (E-Mails)?",
                choices=["1 Schritt", "2 Schritte", "3 Schritte"],
            ),
            TaskStep(
                id="subject",
                type="ask",
                prompt="Schritt 1 — Betreff",
                fields=[StepField(key="subject", label="Betreff Schritt 1")],
            ),
            TaskStep(
                id="body",
                type="ask",
                prompt="Schritt 1 — E-Mail-Inhalt (Plain oder HTML-Ausschnitt)",
                fields=[
                    StepField(
                        key="body_text",
                        label="Inhalt Schritt 1",
                        input_type="textarea",
                        placeholder="Kurzer Nutzen …",
                    ),
                ],
                hint="„Text verfeinern“ nutzt OpenAI. Snippets und Logo kommen in den nächsten Schritten.",
            ),
            TaskStep(
                id="snippet_pack",
                type="choice",
                prompt="Snippets einfügen (wie in der Composer-Toolbar)?",
                choices=list(SNIPPET_PACKS.keys()),
            ),
            TaskStep(
                id="logo_choice",
                type="choice",
                prompt="Logo in der Signatur (imgbox)?",
                choices=[
                    "Logo einfügen (URL im nächsten Schritt)",
                    "Kein Logo",
                ],
            ),
            TaskStep(
                id="logo_url",
                type="ask",
                prompt="Logo: imgbox-URL oder komplettes <img …>-Tag",
                fields=[
                    StepField(
                        key="logo_url",
                        label="Logo-URL / img-Tag",
                        input_type="textarea",
                        placeholder="https://thumbs2.imgbox.com/…/logo.png",
                        required=True,
                    ),
                ],
                hint="Wie im Editor: Bild bei imgbox hochladen, Direktlink oder <img src=\"…\"> einfügen.",
            ),
            TaskStep(
                id="subject_step2",
                type="ask",
                prompt="Schritt 2 — Betreff (Follow-up)",
                fields=[StepField(key="subject_step2", label="Betreff Schritt 2")],
            ),
            TaskStep(
                id="body_step2",
                type="ask",
                prompt="Schritt 2 — Inhalt",
                fields=[
                    StepField(
                        key="body_step2",
                        label="Inhalt Schritt 2",
                        input_type="textarea",
                        placeholder="Kurze Erinnerung …",
                        required=False,
                    ),
                ],
                hint="Standard-Verzögerung: 3 Tage nach Schritt 1.",
            ),
            TaskStep(
                id="subject_step3",
                type="ask",
                prompt="Schritt 3 — Betreff",
                fields=[StepField(key="subject_step3", label="Betreff Schritt 3")],
            ),
            TaskStep(
                id="body_step3",
                type="ask",
                prompt="Schritt 3 — Inhalt",
                fields=[
                    StepField(
                        key="body_step3",
                        label="Inhalt Schritt 3",
                        input_type="textarea",
                        required=False,
                    ),
                ],
                hint="Standard-Verzögerung: 3 Tage nach Schritt 2.",
            ),
            TaskStep(
                id="confirm",
                type="confirm",
                prompt="Kampagne anlegen und Start ausführen/planen?",
            ),
            TaskStep(id="run", type="execute", prompt="Kampagne wird erstellt …"),
        ],
    ),
    "lead_import_upload": AgentTaskDef(
        id="lead_import_upload",
        title="Eigene Leads hochladen",
        description=(
            "CSV oder Excel (.xlsx) — gleicher Import wie unter Leads: Spalten zuordnen, "
            "Status & Branche, in alle Leads oder einen Ordner legen."
        ),
        icon="upload",
        category="leads",
        estimated_minutes=5,
        navigate_on_complete="leads",
        steps=[
            TaskStep(
                id="intro",
                type="message",
                prompt=(
                    "Du lädst eine eigene Liste hoch — z. B. Messe-Kontakte oder eine Excel-Datei. "
                    "Der Ablauf ist identisch zum Import unter Leads."
                ),
            ),
            TaskStep(
                id="confirm",
                type="confirm",
                prompt="Import-Assistent öffnen (Datei wählen & Ordner)?",
            ),
            TaskStep(id="run", type="execute", prompt="Import wird vorbereitet …"),
        ],
    ),
}


def get_task(task_id: str) -> Optional[AgentTaskDef]:
    return TASKS.get(task_id)
