# Play Console: Datensicherheit für Version 1.3.0 (Chart Guesser Quiz)

Das Formular erst beim Upload von 1.3.0 ändern, nicht vorher (die laufende Prüfung von 1.2.1 nicht stören).

## Datenerhebung und Weitergabe
- Erhebt die App Nutzerdaten? **Ja**
- Wird verschlüsselt übertragen? **Ja** (HTTPS)
- Können Nutzer die Löschung verlangen? **Ja**, per Knopf "Profil löschen" in der App (Ansicht Rangliste) und per Nachricht an github.com/Rattenlord/chart-raten/issues
- Datenschutzerklärung: https://rattenlord.github.io/chart-raten/datenschutz.html

## Datentypen
| Datentyp (Play-Kategorie) | Erhoben | Geteilt | Zweck | Optional |
|---|---|---|---|---|
| Personenbezogene Daten: Name (Spitzname) | Ja | Nein | App-Funktionen (Rangliste) | Nein, nur für die Rangliste nötig |
| Standort: Ungefährer Standort (Land, Region, Stadt als Text, kein GPS) | Ja | Nein | App-Funktionen (Ranglisten nach Region) | Region und Stadt: ja; Land: vorbelegt, änderbar |
| App-Aktivität: Sonstige Aktionen in der App (Challenge-Ergebnisse, Punkte, Freunde) | Ja | Nein | App-Funktionen | Ja |
| Geräte- oder andere IDs (anonyme Firebase-Nutzer-ID) | Ja | Nein | App-Funktionen, Kontoverwaltung | Nein, bei Profilnutzung |

"Geteilt" steht auf Nein: Google ist hier Auftragsverarbeiter (Firebase) und zählt nach der Play-Definition nicht als Weitergabe an Dritte.

## Nicht erhoben
Genauer Standort, E-Mail, Telefon, Kontakte, Fotos, Zahlungsdaten, Gesundheit, Werbe-ID, Absturzberichte, Analysen.

## Sicherheitspraktiken
- Daten werden bei der Übertragung verschlüsselt: Ja
- Nutzer können die Löschung der Daten verlangen: Ja
- Entspricht der Familienrichtlinie: nein (nicht für Kinder konzipiert, wie bisher)
