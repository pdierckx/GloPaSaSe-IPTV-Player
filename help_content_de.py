"""German manual (see help_content.py for the markup)."""

DE = [
    ("start", "Erste Schritte", """
GloPaSaSe IPTV-Player spielt die Live-Sender, Filme und Serien deines IPTV-Abos ab. Alles geschieht in einem Fenster: der Startbildschirm, der Player und Seiten wie die Einstellungen oder diese Hilfe.

## Beim ersten Mal
- Beim ersten Start fragt eine Willkommensseite nach der Anmeldung deines Anbieters: Server, Benutzername und Passwort, oder den M3U-Link, den du bekommen hast. Prüfen und weiter fragt den Anbieter, ob sie stimmt; dann wird sie verschlüsselt in der Windows-Anmeldeinformationsverwaltung gespeichert, nur für dein Windows-Konto. Die Sprachknöpfe oben wechseln die Sprache der Oberfläche.
- Danach hakst du die Länder an, deren Sender, Filme und Serien du möchtest (die deiner Sprache sind schon angehakt), und klickst auf Meine Playlists erstellen. Herunterladen und Sortieren dauert etwa 5 Minuten; die Seite zeigt den Fortschritt, und du kannst sie inzwischen schließen. Später überspringt die Begrüßung; sie kommt beim nächsten Start wieder. Einstellungen → Anbieter-Anmeldung… und Länder auswählen… ändern beides später.
- Danach aktualisieren sich die Listen von selbst: Live-Sender jede Woche, Filme und Serien jeden Tag.

## Der Startbildschirm
- LIVE, FILME und SERIEN öffnen den Player in diesem Bereich.
- FAVORITEN öffnet deine Lieblingssender, AUFNAHMEN deine aufgenommenen Sendungen, DOWNLOADS deine heruntergeladenen Filme und Folgen, ZEITPLAN die geplanten Aufnahmen.
- Das Suchfeld durchsucht Live-Sender, Filme und Serien gleichzeitig. Tippe ein paar Buchstaben eines Namens; mit ↓ gehst du in die Ergebnisse, Enter oder ein Doppelklick öffnet eines, Esc geht zurück.
- Unten: wie lange dein Abo noch läuft, die Version und die Uhr.
- Beenden schließt das Fenster. Ist der Hintergrundmodus an (siehe Einstellungen), läuft die App im Infobereich weiter, damit geplante Aufnahmen stattfinden.

## Seiten und das Mini-Video
Einstellungen, Programmführer, Aufnahmeplaner, Downloads und diese Hilfe öffnen sich als Seiten über dem Player. ← Zurück oder Esc schließt eine Seite. Läuft ein Video, spielt es als kleines Bild unten rechts weiter; klicke darauf, um die Seiten zu schließen und wieder groß zu schauen.

🏠 Start (oben links im Player) stoppt die Wiedergabe, merkt sich die Stelle eines Films oder einer Folge und kehrt zum Startbildschirm zurück.
"""),
    ("live", "Live-TV", """
## Einen Sender wählen
Links stehen die Kategorien (Alle, Favoriten, dann die Gruppen des Anbieters), daneben die Sender der gewählten Kategorie. Doppelklicke einen Sender, um ihn abzuspielen. Das Suchfeld über den Listen filtert die Sender beim Tippen.

## Umschalten (Zappen)
Bild↓ / Bild↑ :: nächster / vorheriger Sender in der angezeigten Kategorie
Strg+↓ / Strg+↑ :: dasselbe, für Tastaturen ohne Bild-Tasten
Rücktaste :: zurück zum vorherigen Sender (nochmal drücken wechselt zurück)

Wenn du schnell umschaltest, startet der Sender erst, wenn du kurz nicht drückst. Ein Banner oben links zeigt Nummer, Name und was jetzt und danach läuft; es erscheint beim Start eines Senders und wieder, wenn du auf das Bild klickst.

## Favoriten
⭐ Favorit in der unteren Leiste nimmt den laufenden Sender in die Favoriten auf oder entfernt ihn. Favoriten ist eine Kategorie in der Liste und eine Kachel auf dem Startbildschirm.

## Radio
📻 Radio (eine Kachel auf dem Startbildschirm und eine Schaltfläche oben) listet die Radiosender deiner Wiedergabeliste nach Kategorien, wie Live; Live zeigt dann nur Fernsehsender. Zappen, Favoriten, Aufnehmen, der Programmführer und die Fernbedienung funktionieren gleich. Die meisten Sender senden nur Ton: Der Videobereich zeigt dann Logo und Namen des Senders. Ein Sender gilt als Radio, wenn der Anbieter ihn als Radio kennzeichnet, sein Kategoriename RADIO enthält oder sein Name RADIO, FM oder QMUSIC enthält.

Radio im Hintergrund: Ist „Nach dem Schließen im Infobereich weiterlaufen“ an (Einstellungen), spielt ein Sender, der beim Schließen des Fensters läuft, weiter. Ein Rechtsklick auf das Symbol im Infobereich bietet ⏹ Radio stoppen, ▶ Radio abspielen (der letzte Sender) und Radio-Favoriten (deine Lieblingssender). 🏠 Start lässt einen Radiosender weiterspielen: Der Startbildschirm zeigt ihn mit ⏹ Stopp, und Beenden oder ✕ dort übergibt ihn ebenfalls an den Infobereich. Öffnest du das Fenster, spielt der Sender dort weiter. Bei einem Abo mit einer Verbindung stoppt eine geplante Aufnahme das Radio, da sie die Verbindung braucht; Downloads warten, solange das Radio spielt.

## Senderverwaltung
Ein Rechtsklick auf einen Sender in Live oder Radio oder auf eine Kategorie bietet diese Möglichkeiten. Ausgeblendetes verschwindet aus den Listen, aus Alle und beim Zappen; die Suche findet es weiterhin.
- Diesen Sender oder seine ganze Kategorie ausblenden.
- Zu den Favoriten hinzufügen oder daraus entfernen.
- In Favoriten: einen Favoriten nach oben, nach unten oder ganz nach oben schieben. Die Nummern davor sind ihr Platz.
- Die Nummer eines Favoriten eintippen (1, 2, 12…) schaltet zu ihm, wie bei einer TV-Fernbedienung.
- Einstellungen → Senderverwaltung → Ausgeblendete anzeigen… listet alles Ausgeblendete, mit Wieder anzeigen.

## Wenn ein Stream abbricht
Bricht ein Live-Stream ab, verbindet der Player sich selbst neu: nach 2, 4, 8, 15 und 30 Sekunden, danach alle 30 Sekunden, mit einem Countdown im Banner und in der unteren Leiste. Sobald das Bild zurück ist, erscheint „✓ Wieder verbunden“. Ein anderer Sender oder Stopp bricht das ab.

## Sleep-Timer
🌙 Sleep-Timer unter ⋯ Mehr beendet die Wiedergabe nach 15, 30, 45, 60, 90 oder 120 Minuten, oder am Ende der Sendung (live, wenn der Programmführer sie kennt) bzw. des Films oder der Folge. Eine Minute vorher bietet eine Meldung +15 Minuten, Jetzt stoppen oder Ausschalten; danach wird der Ton ausgeblendet und der Startbildschirm erscheint (die Position eines Films bleibt erhalten). Das Menü zeigt, wann er stoppt, und Ausschalten hebt ihn auf. Der Timer endet, wenn das Programm geschlossen wird.

## Die untere Leiste
- ⏹ Stopp beendet das Video.
- 🎛 Steuerung öffnet ein kleines Feld mit Zurück, Pause, Vor und Stopp.
- ⭐ Favorit: Lieblingssender (Live) oder Meine Liste (Film oder Serie).
- ⏺ Aufnehmen nimmt den Sender jetzt im Hintergrund auf; die Taste zeigt dann ⏹ Aufnahme stoppen mit der Zeit, ein Klick darauf beendet sie.
- 📅 EPG zeigt den Programmführer des Senders.
- ⛶ Vollbild; Esc oder ein Doppelklick auf das Bild beendet es.
- ⋯ Mehr: EPG-Zeitleiste, Aufnahme planen, Aufnahmen, Downloads, Untertitel, Tonspur, Stream-URL kopieren und Teilen mit einem iPad.

Der Text neben den Schaltflächen zeigt den laufenden Sender und die Bildgröße (zum Beispiel 1920×1080 FHD). Einstellungen → Schaltflächen unten wählt Symbole mit Text, nur Symbole oder nur Text.
"""),
    ("movies", "Filme und Serien", """
## Stöbern
Bei Filmen und Serien zeigt der Videobereich Poster, 48 pro Seite (◀ Zurück / Weiter ▶). Die Kategorien links funktionieren wie bei Live; „Meine Liste“ enthält, was du für später gespeichert hast. Ein Klick auf ein Poster oder einen Namen in der Liste öffnet seine Seite.

## Die Seite eines Films
- ▶ Abspielen, oder ▶ Weiter (Zeit), wenn du mittendrin aufgehört hast; ⟲ Von vorne spielt ihn vom Anfang.
- 🎬 Trailer öffnet den Trailer auf YouTube in deinem Browser.
- ☆ Zu meiner Liste / ★ In meiner Liste.
- ✓ Als gesehen markieren / Als ungesehen markieren.
- ⬇ Herunterladen speichert eine Kopie auf diesem PC (siehe Downloads).
Die Seite zeigt außerdem Jahr, Genre, Bewertung, Dauer, Bildgröße, Regie, Besetzung und Handlung, von deinem Anbieter geladen.

## Die Seite einer Serie
Wähle oben eine Staffel und klicke eine Folge an, um sie abzuspielen. Hast du eine Folge mittendrin beendet, wirst du gefragt, ob du weiterschauen oder von vorne beginnen willst. Rechtsklick auf eine Folge markiert sie (oder die ganze Staffel) als gesehen oder ungesehen oder lädt sie herunter. ⬇ Staffel herunterladen lädt alle Folgen der angezeigten Staffel.

## Beim Schauen
Klicke auf das Bild, um die Wiedergabeleiste zu zeigen: ⏪ 10 s zurück, ⏸ Pause, 10 s ⏩ vor, Vollbild, 🔊 Ton und 💬 Untertitel (ein Menü mit den Spuren des Videos; grau, wenn es nichts zu wählen gibt) und ein Fortschrittsbalken zum Ziehen. Sie verschwindet nach 4 Sekunden. ← und → springen ebenfalls 10 Sekunden, die Leertaste pausiert.

Am Ende einer Folge bietet ein 10-Sekunden-Countdown die nächste an (auch über Staffeln hinweg). Stopp kehrt zur Seite des Films oder der Serie zurück.

## Weiterschauen
Der Startbildschirm zeigt unter den Kacheln die letzten Filme und Folgen, die du mittendrin beendet hast, die neuesten zuerst, mit der Restzeit und einem Fortschrittsbalken; bei einer Serie nur die letzte Folge. Ist eine Folge zu Ende, wird dort die nächste als „Nächste Folge“ angeboten. Klicke eine Karte an, um dort weiterzuschauen, wo du aufgehört hast (darunter öffnet sich ihre Seite). ✕ oder ein Rechtsklick entfernt eine Karte; die Position bleibt erhalten, und sie kommt zurück, wenn du sie wieder schaust.

## Gesehen-Markierungen
✓ heißt gesehen, ◐ angefangen. Sie stehen vor Namen in der Liste, auf Postern (ein grünes ✓ oder ein Fortschrittsstreifen) und bei Folgen. Ein Film wird ab 1 Minute gemerkt; fehlen weniger als 5 %, gilt er als gesehen. Rechtsklick auf ein Poster ändert Markierungen, Meine Liste oder lädt herunter.
"""),
    ("guide", "Programmführer", """
## Der Programmführer eines Senders
📅 EPG in der unteren Leiste zeigt, was auf dem laufenden (oder gewählten) Live-Sender heute und in den nächsten Tagen kommt; die laufende Sendung ist markiert.

## Die Zeitleiste
⋯ Mehr → EPG-Zeitleiste zeigt viele Sender auf einmal auf einer Zeitachse, mit einer Linie bei der aktuellen Uhrzeit.

## Aus dem Programmführer aufnehmen
Klicke in einer der beiden Ansichten auf eine Sendung und wähle ⏺ Aufnehmen. Die Aufnahme beginnt 2 Minuten vor und endet 5 Minuten nach den angegebenen Zeiten, damit eine Sendung, die etwas früher beginnt oder später endet, vollständig ist. Geplante Sendungen sind mit ⏺ markiert (in der Zeitleiste rot umrandet). Klicke erneut, um abzubrechen. Eine laufende Sendung wird ab jetzt aufgenommen.

## Eine Serie aufnehmen
Klicke im Programmführer eine Sendung an und wähle ⏺⏺ Alle Folgen aufnehmen: Jede Ausstrahlung mit diesem Titel auf diesem Sender wird aufgenommen, jetzt und künftig, sobald der Programmführer sie zeigt (er reicht etwa 2 bis 3 Tage voraus und wird alle 6 Stunden erneuert). Folgen, die direkt aufeinander folgen, werden eine Aufnahme. Sie sind im Programmführer mit ⏺ markiert, und die Planungsseite zeigt die Serie als „Alle Folgen“ mit der nächsten Ausstrahlung. Zum Beenden eine Folge anklicken und ✕ Nicht mehr alle Folgen aufnehmen wählen, oder sie in der Planung löschen. Wie andere geplante Aufnahmen funktioniert das nur, während die App läuft (im Infobereich genügt).

## Catch-up-TV (nochmal ansehen)
Etwa 450 Sender (vor allem UK, US, NL und BE) speichern die letzten 1 bis 3 Tage. Im Programmführer eines solchen Senders (📅 EPG) stehen die vergangenen Sendungen über denen von heute, mit ▶ markiert. Klicke eine an und wähle ▶ Ansehen: Sie läuft wie ein Film, mit Pause, 10 s zurück/vor und dem Fortschrittsbalken zum Springen. Eine Sendung, die gerade läuft, kannst du von Anfang an sehen: anklicken und ⏮ Von Anfang an ansehen wählen. Am Ende der Sendung stoppt die Wiedergabe. Welche Sender ein Archiv haben, wird einmal täglich beim Anbieter abgefragt.

## Den Programmführer durchsuchen
🔎 Programmführer durchsuchen (unter ⋯ Mehr, auf der Programmseite eines Senders oder mit Strg+G) findet Sendungen nach Titel auf allen deinen Sendern für die nächsten Tage: Tippe ein paar Wörter, zum Beispiel eine Sportart oder den Namen einer Serie. Laufende Sendungen stehen oben, danach der Rest nach Beginn. Auf dem Startbildschirm durchsucht die letzte Zeile der Suchergebnisse den Programmführer nach denselben Wörtern.
- Doppel- oder Rechtsklick auf eine Sendung öffnet ihr Menü: ▶ Ansehen (wenn sie gerade läuft), aufnehmen, alle Folgen aufnehmen oder eine Erinnerung.
- Ausgeblendete und gesperrte Sender werden weggelassen. Zeigen mehrere Versionen eines Senders (HD, 4K…) dieselbe Sendung, erscheint eine davon, ein Favorit zuerst.

## Erinnerungen
🔔 5 Minuten vor Beginn erinnern, im Menü einer kommenden Sendung (im Programmführer oder in der Suche), zeigt 5 Minuten vor Beginn eine Meldung mit ▶ Ansehen, um zum Sender zu wechseln. Ist das Fenster in den Infobereich geschlossen, kommt stattdessen eine Windows-Benachrichtigung. Sendungen mit Erinnerung zeigen 🔔 im Programmführer und in der Suche; 🔕 Erinnerung entfernen löscht sie.

## Über die Programmdaten
Der Programmführer kombiniert mehrere Quellen: den eigenen Programmführer deines Anbieters, einen Online-Programmführer und die open-epg.com-Programmführer deiner gewählten Länder (Belgien, Niederlande, Großbritannien und USA). Die ersten beiden werden beim Start geladen und alle 6 Stunden erneuert; die open-epg-Programmführer werden höchstens einmal am Tag geladen und im Ordner EPG deines Datenordners aufbewahrt. Zusammen decken sie die normalen Fernsehsender der meisten Länder ab; Pay-per-View-Event-Sender, 24/7-Filmschleifen und Radio haben meist keine Daten und zeigen keine Sendungen. In den Einstellungen kannst du eine andere Online-Datei oder Adresse angeben.
"""),
    ("recordings", "Aufnehmen und die Aufnahmen", """
## Jetzt aufnehmen
⏺ Aufnehmen in der unteren Leiste nimmt den laufenden Live-Sender im Hintergrund auf, ohne Fenster, während du weiterschaust. Die Taste wird zu ⏹ Aufnahme stoppen mit der laufenden Zeit; ein Klick darauf beendet die Aufnahme. Du kannst inzwischen umschalten oder zum Startbildschirm gehen: Die Aufnahme läuft, bis du sie stoppst (spätestens nach 6 Stunden), auch wenn das Fenster in den Infobereich geschlossen ist. Beenden der App stoppt sie. Bricht der Stream ab, startet die Aufnahme von selbst neu, wie eine geplante. Die gerade laufende Sendung (aus dem Programmführer) gibt der Datei ihren Namen.

## Eine Aufnahme planen
ZEITPLAN auf dem Startbildschirm, oder ⋯ Mehr → Aufnahme planen:
- Sender: tippe ein paar Buchstaben und wähle den Sender aus der Liste (▾ zeigt alle).
- Datum: klicke auf das Feld oder 📅 für einen Kalender. Uhrzeit: 24-Stunden-Format, vorausgefüllt mit den nächsten 5 Minuten.
- Dauer in Minuten, und „Täglich wiederholen“, wenn du es jeden Tag möchtest. Dann klicke auf Aufnahme planen.
Die Liste zeigt die geplanten Aufnahmen; „● Aufnahme läuft“ markiert eine laufende, „(vorbei)“ eine vergangene. Doppelklicke einen Eintrag, oder wähle ihn und klicke auf Auswahl löschen, um ihn zu löschen.

Geplante Aufnahmen finden nur statt, solange die App läuft. Schalte in den Einstellungen den Hintergrundmodus ein, damit die App nach dem Schließen im Infobereich bleibt. Bricht der Stream während einer Aufnahme ab, startet die Aufnahme von selbst neu und fügt die Teile zu einer Datei zusammen.

## Die Aufnahmen
AUFNAHMEN auf dem Startbildschirm, oder ⋯ Mehr → Aufnahmen, listet die Aufnahmen mit Sendung, Sender, Datum und Größe, dazu den freien Speicherplatz.
Enter oder ▶ Abspielen :: die gewählte Aufnahme abspielen
F2 :: umbenennen (nur den Titel; Sender und Datum bleiben)
Entf :: in den Papierkorb verschieben
Die Dateien liegen im Ordner Recordings deines Datenordners. Eine Aufnahme, die noch geschrieben wird, kann nicht umbenannt oder gelöscht werden.
"""),
    ("downloads", "Downloads", """
## Herunterladen
Speichere eine Kopie eines Films oder einer Folge auf diesem PC, um sie ohne Puffern, ohne Internet oder bei Problemen des Anbieters zu schauen:
- Seite eines Films: ⬇ Herunterladen.
- Seite einer Serie: ⬇ Staffel herunterladen, oder Rechtsklick auf eine Folge → Folge herunterladen / Staffel herunterladen / Alle Folgen herunterladen.
- Rechtsklick auf ein Poster → Herunterladen.
Downloads laufen nacheinander im Hintergrund, auch auf dem Startbildschirm und im Infobereich. Die Schaltfläche zeigt den Fortschritt; heruntergeladene Titel bekommen ein ⬇ in der Liste, auf dem Poster und bei der Folge.

## Die Seite Downloads
DOWNLOADS auf dem Startbildschirm oder ⋯ Mehr → Downloads zeigt die Warteschlange mit Fortschritt, Geschwindigkeit und Restzeit. ⏸ Pause / ▶ Fortsetzen und ✕ Abbrechen gelten pro Download; fertige Downloads haben ▶ Abspielen und 🗑 Löschen (in den Papierkorb). 📂 Ordner öffnen zeigt die Dateien im Explorer.

## Download-Optionen
Oben auf der Seite Downloads:
- Die nächste Folge automatisch herunterladen: Wenn du eine Folge zu Ende schaust (bis zum Schluss, oder im Abspann gestoppt), wird die nächste heruntergeladen, damit sie bereitsteht.
- Nur nachts herunterladen: Downloads warten bis 01:00 und halten um 07:00 an, dann geht es in der nächsten Nacht weiter.
- Nach dem Ansehen eines Downloads: Behalten, Fragen (nach dem Ende eines heruntergeladenen Films oder einer Folge wirst du gefragt, ob er gelöscht werden soll; mit einer nächsten Folge 🗑 Löschen und weiter) oder automatisch Löschen (in den Papierkorb).
Die Kategorie Heruntergeladen bei Filme und Serien zeigt, was auf diesem PC ist, das Neueste zuerst, zum Schauen ohne Internet.

## Gut zu wissen
- Ein unterbrochener Download (App geschlossen, Verbindung weg, pausiert) macht dort weiter, wo er aufgehört hat.
- Erlaubt dein Abo nur eine Verbindung gleichzeitig, wartet ein Download, während du etwas vom Anbieter schaust oder eine geplante Aufnahme läuft, und macht danach weiter. Einen heruntergeladenen Titel zu schauen braucht keine Verbindung.
- Ein Download startet nur, wenn mindestens 1 GB auf dem Laufwerk frei bleibt.
- Die Dateien kommen nach Downloads\\Movies und Downloads\\Series\\<Serie> in deinem Datenordner. Ein heruntergeladener Titel spielt von dieser Datei; die gemerkte Stelle und die Gesehen-Markierungen funktionieren wie gewohnt.
- Prüfe die Bedingungen deines Anbieters: manche erlauben das Herunterladen nicht.
"""),
    ("ipad", "Auf einem iPad oder anderen Gerät schauen", """
## Das Video teilen
⋯ Mehr → Auf iPad / Gerät teilen schickt, was auf dem PC läuft, an ein Gerät in deinem Heimnetz. Die Seite zeigt die Adresse und einen QR-Code.
- Installiere auf dem iPad VLC for iOS. Scanne den QR-Code mit der Kamera, oder wähle in VLC Netzwerk → Netzwerkstream öffnen und tippe die Adresse ein.
- Das Teilen bleibt an, wenn du den Sender wechselst; das iPad folgt nach ein paar Sekunden.
- Der Anbieter sieht eine Verbindung, und deine Anmeldung bleibt auf dem PC.
- Beim ersten Mal fragt Windows, ob Python / GloPaSaSe Verbindungen annehmen darf: erlaube es für private Netzwerke.
Teilen starten oder beenden startet das Video kurz neu; ein Film läuft an derselben Stelle weiter.

## Die Fernbedienung
Während du teilst, zeigt die Seite eine zweite Adresse mit QR-Code: eine Fernbedienung, die sich in Safari auf dem iPad öffnet. Sie hat Abspielen/Pause, 10 Sekunden zurück und vor, einen Fortschrittsbalken, die Lautstärke des PCs und Stumm, und bei Live-TV Sender hoch/runter, den vorherigen Sender und deine Favoriten. Speichere sie als Lesezeichen; die Adresse bleibt gleich.
Ihr Suchfeld durchsucht Live-Sender, Filme und Serien zugleich: Tippe auf ein Ergebnis und es startet auf dem PC (ein Film dort, wo du aufgehört hast, eine Serie mit der Folge, die du gerade schaust, oder der nächsten). Darunter zeigt Weiterschauen, was du mittendrin beendet hast, zum Fortsetzen mit einem Tipp.

## Wenn das iPad „Playback Failed!“ zeigt
iOS muss VLC das lokale Netzwerk erlauben: öffne auf dem iPad Einstellungen → Datenschutz & Sicherheit → Lokales Netzwerk und schalte VLC ein. Prüfe auch, dass iPad und PC im selben Netzwerk sind.
"""),
    ("settings", "Einstellungen", """
## Anbieter und Wiedergabelisten
- Anbieter-Anmeldung…: Server, Benutzername und Passwort, oder der M3U-Link. Eine geänderte Anmeldung erstellt die Listen neu.
- Die Abo-Zeile zeigt, bis wann dein Abo läuft.
- Wiedergabeliste und EPG: eine eigene Adresse oder Datei für die Liste oder den Programmführer; Wiedergabeliste & EPG jetzt laden lädt sie.
- Pufferung: wie viel der Player puffert (in Millisekunden). Weniger ergibt weniger Verzögerung; erhöhe sie, wenn Streams ruckeln. Empfohlen ist 800.
- Länder in den Wiedergabelisten → Länder auswählen…: welche Länder mit ihren Sendern, Filmen und Serien in den Listen stehen.

## Ton und Untertitel
- Bevorzugte Tonsprache (Standard Englisch): Die Tonspur in dieser Sprache spielt, wenn das Video eine hat; „Wie der Stream sie sendet“ überlässt die Wahl dem Stream.
- Untertitel (Standard Englisch): Untertitel in dieser Sprache werden gezeigt, wenn das Video welche hat; Aus zeigt keine.
- Untertitelgröße: Sehr klein, Klein, Normal, Groß oder Sehr groß. Eine Änderung öffnet das Fenster neu (ein laufendes Video stoppt; seine Position bleibt erhalten, ▶ Weiter macht dort weiter). Sie gilt für Untertitel, die als Text kommen, wie bei den meisten Filmen und Serien; Untertitel, die als Bilder kommen, wie bei manchen Live-Sendern, behalten ihre Größe.
- Untertitel nur zeigen, wenn der Ton in einer anderen Sprache ist: keine englischen Untertitel bei einem englischen Film, aber schon bei einem Film in einer anderen Sprache.
- Gleichmäßige Lautstärke zwischen Sendern (standardmäßig an): Laute Sender werden leiser und leise etwas lauter, damit ein Senderwechsel nicht erschreckt. Der Player misst jeden Sender beim Abspielen (die ersten Sekunden eines neuen Senders gleichen schnell aus), ändert danach langsam, damit eine leise Szene nicht hochgepumpt wird, und merkt sich den Pegel jedes Live-Senders für das nächste Mal. Deine Lautstärkeeinstellung bleibt gleich; es gilt sofort.
Die meisten Filme und Serien geben die Sprache ihrer Spuren an; Live-Sender selten. Eine Spur ohne Sprachangabe spielt, wie der Stream sie sendet. Die Wahl gilt ab dem nächsten Video; ⋯ Mehr → Tonspur und Untertitel wechseln weiterhin von Hand.

## Aussehen
- Schaltflächen unten: Symbole + Text, nur Symbole oder nur Text.
- Sprache: English, Deutsch, Español, Nederlands.
- Design: Dunkel, Hell, Mitternacht (echtes Schwarz) oder Kino (warmes Braun).
Eine andere Sprache oder ein anderes Design öffnet das Fenster neu, mit geöffneten Einstellungen.

## Hintergrund
- Nach dem Schließen im Infobereich weiterlaufen: Schließen des Fensters lässt die App im Infobereich (unten rechts in der Taskleiste), damit geplante Aufnahmen und Downloads weiterlaufen. Das Menü des Symbols hat Öffnen, das Radio (siehe Radio), Aufnahmeordner und Beenden.
- Mit Windows starten: startet die App beim Anmelden im Infobereich (schaltet den Infobereich auch ein).

## Kindersicherung
Einstellungen → Kindersicherung → PIN festlegen… (4 bis 8 Ziffern), dann Kategorien wählen… und die Live-, Film- und Serienkategorien anhaken, die die PIN brauchen. Ihre Kategorien bekommen 🔒 in der Liste; ihre Sender, Filme und Serien erscheinen nicht mehr unter Alle, Favoriten, Meine Liste, in der Suche, bei Weiterschauen oder auf der Fernbedienung, und Öffnen oder Abspielen fragt die PIN.
Eine richtige PIN entsperrt alles (🔓), bis du zu 🏠 Start gehst oder das Programm schließt. Nach fünf falschen Versuchen wartest du 30 Sekunden. Kategorien oder PIN ändern oder Ausschalten braucht ebenfalls die PIN. Bereits gemachte Aufnahmen sind nicht gesperrt.

## Sichern und wiederherstellen
Einstellungen → Sichern und wiederherstellen → Sicherung speichern… schreibt deine Live-Favoriten, Meine Liste, den Verlauf, geplante und Serienaufnahmen, die gewählten Länder und die Einstellungen in eine Datei (GloPaSaSe-backup-<Datum>.json; standardmäßig in Dokumente). Bewahre sie auf einem USB-Stick oder in der Cloud auf.
Auf einem neuen PC oder nach einer Neuinstallation: GloPaSaSe installieren, die Anbieter-Anmeldung eingeben, dann Sicherung wiederherstellen… und die Datei wählen. Das ersetzt diese Daten, nachdem das Vorhandene im Ordner Backups gesichert wurde, und öffnet das Programm neu. Sind die Länder anders, werden die Wiedergabelisten neu heruntergeladen (etwa 5 Minuten).
Die Anbieter-Anmeldung ist nicht in der Sicherung, ebenso wenig Stream-Adressen (sie enthalten die Anmeldung), Downloads oder Aufnahmen.

## Updates
Einmal täglich prüft das Programm auf GitHub, ob es eine neuere Version gibt. Dann zeigt der Startbildschirm unten „⬆ Version x verfügbar“; klicke darauf, um zu sehen, was neu ist, und wähle Jetzt installieren (das Setup wird heruntergeladen und gestartet; es schließt das Programm und behält deine Daten), Später oder Diese Version überspringen. Unter Einstellungen → Updates findest du den Schalter für die tägliche Prüfung und Jetzt prüfen.

## Fehlerprotokoll
📄 Fehlerprotokoll öffnet den Ordner mit errors.log. Die Datei ist leer, wenn nichts schiefging. Deine Anmeldung ist darin unkenntlich gemacht, du kannst sie also jemandem schicken, der dir hilft.
"""),
    ("keys", "Tastatur und Maus", """
## Wiedergabe
Leertaste :: Pause / Abspielen
← / → :: 10 Sekunden zurück / vor (Filme und Folgen)
↑ / ↓ :: lauter / leiser
Esc :: die oberste Seite oder Frage schließen; Vollbild beenden
F1 :: diese Hilfe, beim Abschnitt zu dem, was gerade zu sehen ist
Strg+G :: den Programmführer durchsuchen

## Live-TV
Bild↓ / Bild↑ :: nächster / vorheriger Sender
Strg+↓ / Strg+↑ :: nächster / vorheriger Sender
Rücktaste :: vorheriger Sender

## Maus
Klick auf Live-Bild :: Senderbanner zeigen
Klick auf einen Film oder eine Folge :: Wiedergabeleiste zeigen
Doppelklick auf das Bild :: Vollbild an / aus
Klick auf das Mini-Video :: Seiten schließen, wieder groß
Rechtsklick auf Poster oder Folge :: Markierungen, Meine Liste, Herunterladen

## Listen und Seiten
Doppelklick auf einen Live-Sender :: abspielen
Klick auf einen Film oder eine Serie :: seine Seite öffnen
Enter :: die hervorgehobene Antwort einer Frage wählen; die gewählte Aufnahme abspielen
F2 / Entf :: Aufnahme umbenennen / löschen (in den Aufnahmen)
"""),
    ("trouble", "Probleme lösen", """
## Ein Sender startet nicht oder bricht immer wieder ab
Der Player verbindet sich selbst neu. Klappt es weiterhin nicht, ist der Sender beim Anbieter vielleicht gestört: probiere einen anderen. Mehr Pufferung in den Einstellungen hilft gegen Ruckeln.

## Keine Sender, Filme oder Serien
Prüfe die Anbieter-Anmeldung in den Einstellungen und dass mindestens ein Land gewählt ist. Nach einer Änderung dauert das Erstellen der Listen etwa 5 Minuten.

## Kein Programmführer für einen Sender
Der Programmführer deckt die normalen Fernsehsender ab; Pay-per-View-Events, 24/7-Sender und Radio haben meist keine Daten. Das ist kein Fehler.

## „Playback Failed!“ auf dem iPad
Schalte auf dem iPad Lokales Netzwerk für VLC ein (Einstellungen → Datenschutz & Sicherheit → Lokales Netzwerk), und erlaube das Programm bei der Frage der Windows-Firewall.

## Eine geplante Aufnahme fand nicht statt
Die App muss zu dieser Zeit laufen: schalte in den Einstellungen „Im Infobereich weiterlaufen“ ein. Prüfe die geplante Zeit im Aufnahmeplaner (24-Stunden-Format).

## VLC
Der Player braucht den VLC media player (64 Bit), installiert von videolan.org.

## Etwas anderes
Einstellungen → 📄 Fehlerprotokoll zeigt, was schiefging; die Anmeldung darin ist unkenntlich gemacht.
"""),
]
