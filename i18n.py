"""Interface language: English (default), German, Spanish or Dutch.

Texts are written in English in the code and wrapped in T():
    T("Play a channel first.")
    T("Subtitle track {id} selected", id=3)
T() returns the translation for the current language (the English text when there is
none) and fills in the {placeholders}. The language is saved as "language" in
app_settings.json; the player rebuilds its window when it is changed in Settings.
"""
import json

SETTINGS_FILE = "app_settings.json"
LANGUAGES = {"en": "English", "de": "Deutsch", "es": "Español", "nl": "Nederlands"}
DEFAULT = "en"

# English text -> (German, Spanish, Dutch)
TEXTS = {
    # ---- start screen
    "PREMIUM PLAYER": ("PREMIUM-PLAYER", "REPRODUCTOR PREMIUM", "PREMIUM SPELER"),
    "Settings": ("Einstellungen", "Ajustes", "Instellingen"),
    "Exit": ("Beenden", "Salir", "Afsluiten"),
    "LIVE": ("LIVE", "EN DIRECTO", "LIVE"),
    "MOVIES": ("FILME", "PELÍCULAS", "FILMS"),
    "SERIES": ("SERIEN", "SERIES", "SERIES"),
    "FAVORITES ({count})": ("FAVORITEN ({count})", "FAVORITOS ({count})", "FAVORIETEN ({count})"),
    "RECORDINGS": ("AUFNAHMEN", "GRABACIONES", "OPNAMES"),
    "SCHEDULING": ("ZEITPLAN", "PROGRAMAR", "PLANNING"),
    "Subscription: checking…": ("Abonnement: wird geprüft…", "Suscripción: comprobando…", "Abonnement: controleren…"),
    "Subscription: unknown ({error})": ("Abonnement: unbekannt ({error})", "Suscripción: desconocida ({error})",
                                        "Abonnement: onbekend ({error})"),
    "Subscription {status} · no end date": ("Abonnement {status} · kein Enddatum", "Suscripción {status} · sin fecha de fin",
                                            "Abonnement {status} · geen einddatum"),
    "Subscription expired on {date}": ("Abonnement abgelaufen am {date}", "Suscripción caducada el {date}",
                                       "Abonnement verlopen op {date}"),
    "Trial subscription expired on {date}": ("Testabonnement abgelaufen am {date}", "Suscripción de prueba caducada el {date}",
                                             "Proefabonnement verlopen op {date}"),
    "Subscription {status} until {date} ({left})": ("Abonnement {status} bis {date} ({left})",
                                                    "Suscripción {status} hasta el {date} ({left})",
                                                    "Abonnement {status} tot {date} ({left})"),
    "Trial subscription {status} until {date} ({left})": ("Testabonnement {status} bis {date} ({left})",
                                                          "Suscripción de prueba {status} hasta el {date} ({left})",
                                                          "Proefabonnement {status} tot {date} ({left})"),
    "active": ("aktiv", "activa", "actief"),
    "expired": ("abgelaufen", "caducada", "verlopen"),
    "disabled": ("deaktiviert", "desactivada", "uitgeschakeld"),
    "banned": ("gesperrt", "bloqueada", "geblokkeerd"),
    "last day": ("letzter Tag", "último día", "laatste dag"),
    "1 day left": ("noch 1 Tag", "queda 1 día", "nog 1 dag"),
    "{days} days left": ("noch {days} Tage", "quedan {days} días", "nog {days} dagen"),

    # ---- player: top bar, lists, video area
    "Home": ("Start", "Inicio", "Start"),
    "Live": ("Live", "En directo", "Live"),
    "Movies": ("Filme", "Películas", "Films"),
    "Series": ("Serien", "Series", "Series"),
    "Search": ("Suche", "Buscar", "Zoeken"),
    "Search channels...": ("Kanäle suchen…", "Buscar canales…", "Kanalen zoeken…"),
    "Categories": ("Kategorien", "Categorías", "Categorieën"),
    "Channels": ("Kanäle", "Canales", "Kanalen"),
    "All": ("Alle", "Todo", "Alles"),
    "My list": ("Meine Liste", "Mi lista", "Mijn lijst"),
    "In my list": ("In meiner Liste", "En mi lista", "In mijn lijst"),
    "Add to my list": ("Zu meiner Liste", "Añadir a mi lista", "Aan mijn lijst toevoegen"),
    "Remove from my list": ("Aus meiner Liste entfernen", "Quitar de mi lista", "Uit mijn lijst verwijderen"),
    "Added to my list: {name}": ("Zu meiner Liste hinzugefügt: {name}", "Añadido a mi lista: {name}",
                                 "Toegevoegd aan mijn lijst: {name}"),
    "Removed from my list: {name}": ("Aus meiner Liste entfernt: {name}", "Quitado de mi lista: {name}",
                                     "Verwijderd uit mijn lijst: {name}"),
    "Mark as watched": ("Als gesehen markieren", "Marcar como visto", "Markeren als bekeken"),
    "Mark as unwatched": ("Als ungesehen markieren", "Marcar como no visto", "Markeren als niet bekeken"),
    "Mark season as watched": ("Staffel als gesehen markieren", "Marcar temporada como vista",
                               "Seizoen markeren als bekeken"),
    "Mark season as unwatched": ("Staffel als ungesehen markieren", "Marcar temporada como no vista",
                                 "Seizoen markeren als niet bekeken"),
    "Mark all episodes as watched": ("Alle Folgen als gesehen markieren", "Marcar todos los episodios como vistos",
                                     "Alle afleveringen markeren als bekeken"),
    "Mark all episodes as unwatched": ("Alle Folgen als ungesehen markieren",
                                       "Marcar todos los episodios como no vistos",
                                       "Alle afleveringen markeren als niet bekeken"),
    "all watched": ("alle gesehen", "todo visto", "alles bekeken"),
    "{watched} of {total} watched": ("{watched} von {total} gesehen", "{watched} de {total} vistos",
                                     "{watched} van {total} bekeken"),
    "Click an episode to play it · right-click to mark it watched": (
        "Folge anklicken zum Abspielen · Rechtsklick zum Markieren als gesehen",
        "Haz clic en un episodio para verlo · clic derecho para marcarlo como visto",
        "Klik op een aflevering om ze af te spelen · rechtsklik om ze als bekeken te markeren"),
    "Favorites": ("Favoriten", "Favoritos", "Favorieten"),
    "Select a channel to start watching": ("Wählen Sie einen Kanal zum Ansehen", "Elige un canal para empezar a ver",
                                           "Kies een kanaal om te beginnen kijken"),
    "Nothing playing yet": ("Noch keine Wiedergabe", "Nada en reproducción", "Er speelt nog niets"),
    "EPG loading…": ("EPG wird geladen…", "Cargando EPG…", "EPG wordt geladen…"),
    "Now": ("Jetzt", "Ahora", "Nu"),
    "Next": ("Danach", "Después", "Straks"),

    # ---- bottom bar and More menu
    "Stop": ("Stopp", "Detener", "Stop"),
    "Controls": ("Steuerung", "Controles", "Bediening"),
    "Show Controls": ("Steuerung zeigen", "Mostrar controles", "Bediening tonen"),
    "Hide Controls": ("Steuerung ausblenden", "Ocultar controles", "Bediening verbergen"),
    "Favorite": ("Favorit", "Favorito", "Favoriet"),
    "Record": ("Aufnehmen", "Grabar", "Opnemen"),
    "EPG": ("EPG", "EPG", "EPG"),
    "Fullscreen": ("Vollbild", "Pantalla completa", "Volledig scherm"),
    "More": ("Mehr", "Más", "Meer"),
    "Graph EPG": ("EPG-Zeitleiste", "EPG gráfica", "EPG-tijdlijn"),
    "Schedule recording": ("Aufnahme planen", "Programar grabación", "Opname plannen"),
    "Recordings folder": ("Aufnahmeordner", "Carpeta de grabaciones", "Map met opnames"),
    "Subtitles": ("Untertitel", "Subtítulos", "Ondertitels"),
    "Audio track": ("Tonspur", "Pista de audio", "Audiospoor"),
    "Copy stream URL": ("Stream-URL kopieren", "Copiar URL del stream", "Stream-URL kopiëren"),

    # ---- controls window
    "Rewind 10s": ("10 s zurück", "Retroceder 10 s", "10 s terug"),
    "Pause": ("Pause", "Pausa", "Pauze"),
    "Play": ("Abspielen", "Reproducir", "Afspelen"),
    "Forward 10s": ("10 s vor", "Avanzar 10 s", "10 s vooruit"),
    "Volume: {volume}%": ("Lautstärke: {volume}%", "Volumen: {volume}%", "Volume: {volume}%"),
    "Close Controls": ("Steuerung schließen", "Cerrar controles", "Bediening sluiten"),

    # ---- message titles
    "Error": ("Fehler", "Error", "Fout"),
    "Warning": ("Warnung", "Aviso", "Waarschuwing"),
    "Info": ("Info", "Información", "Info"),
    "Success": ("Erfolg", "Hecho", "Gelukt"),
    "Deleted": ("Gelöscht", "Eliminado", "Verwijderd"),
    "Copied": ("Kopiert", "Copiado", "Gekopieerd"),
    "Playlist missing": ("Wiedergabeliste fehlt", "Falta la lista", "Afspeellijst ontbreekt"),
    "Recording Started": ("Aufnahme gestartet", "Grabación iniciada", "Opname gestart"),
    "Recording Finished": ("Aufnahme beendet", "Grabación terminada", "Opname klaar"),
    "Recording Failed": ("Aufnahme fehlgeschlagen", "Grabación fallida", "Opname mislukt"),
    "Recording Interrupted": ("Aufnahme unterbrochen", "Grabación interrumpida", "Opname onderbroken"),
    "{channel}: the stream dropped. Retrying until {time}…": (
        "{channel}: Der Stream ist abgebrochen. Neuer Versuch bis {time}…",
        "{channel}: la transmisión se cortó. Reintentando hasta las {time}…",
        "{channel}: de stream viel weg. Opnieuw proberen tot {time}…"),
    "The stream dropped {count}×; those moments are missing.": (
        "Der Stream ist {count}× abgebrochen; diese Momente fehlen.",
        "La transmisión se cortó {count}×; faltan esos momentos.",
        "De stream viel {count}× weg; die momenten ontbreken."),
    "Updating Playlists": ("Wiedergabelisten werden aktualisiert", "Actualizando listas", "Afspeellijsten bijwerken"),
    "Playlists Updated": ("Wiedergabelisten aktualisiert", "Listas actualizadas", "Afspeellijsten bijgewerkt"),
    "Playlist Update Failed": ("Aktualisierung fehlgeschlagen", "Error al actualizar las listas",
                               "Bijwerken mislukt"),

    # ---- messages
    "File does not exist or is not a valid M3U file: {path}": (
        "Datei existiert nicht oder ist keine gültige M3U-Datei: {path}",
        "El archivo no existe o no es un M3U válido: {path}",
        "Bestand bestaat niet of is geen geldig M3U-bestand: {path}"),
    "Could not load file:\n{error}": ("Datei konnte nicht geladen werden:\n{error}", "No se pudo cargar el archivo:\n{error}",
                                      "Bestand kon niet geladen worden:\n{error}"),
    "Could not load playlist:\n{error}": ("Wiedergabeliste konnte nicht geladen werden:\n{error}",
                                          "No se pudo cargar la lista:\n{error}",
                                          "Afspeellijst kon niet geladen worden:\n{error}"),
    "{file} does not exist yet.\nIt is downloaded automatically; try again in a few minutes.": (
        "{file} existiert noch nicht.\nDie Datei wird automatisch heruntergeladen; versuchen Sie es in ein paar Minuten erneut.",
        "{file} aún no existe.\nSe descarga automáticamente; inténtalo de nuevo en unos minutos.",
        "{file} bestaat nog niet.\nHet wordt automatisch gedownload; probeer het over een paar minuten opnieuw."),
    "Play a channel first.": ("Spielen Sie zuerst einen Kanal ab.", "Reproduce primero un canal.", "Speel eerst een kanaal af."),
    "VLC executable not found.": ("VLC-Programm nicht gefunden.", "No se encontró el ejecutable de VLC.",
                                  "VLC-programma niet gevonden."),
    "Recording started!\nFile: {file}": ("Aufnahme gestartet!\nDatei: {file}", "¡Grabación iniciada!\nArchivo: {file}",
                                         "Opname gestart!\nBestand: {file}"),
    "Could not start recording:\n{error}": ("Aufnahme konnte nicht gestartet werden:\n{error}",
                                            "No se pudo iniciar la grabación:\n{error}",
                                            "Opname kon niet starten:\n{error}"),
    "Stream URL copied!": ("Stream-URL kopiert!", "¡URL del stream copiada!", "Stream-URL gekopieerd!"),
    "VLC setup failed:\n{error}": ("VLC-Einrichtung fehlgeschlagen:\n{error}", "Error al configurar VLC:\n{error}",
                                   "VLC instellen mislukt:\n{error}"),
    "Channel not found in {playlist}:\n{channel}": ("Kanal nicht gefunden in {playlist}:\n{channel}",
                                                    "Canal no encontrado en {playlist}:\n{channel}",
                                                    "Kanaal niet gevonden in {playlist}:\n{channel}"),
    "Could not start VLC:\n{error}": ("VLC konnte nicht gestartet werden:\n{error}", "No se pudo iniciar VLC:\n{error}",
                                      "VLC kon niet starten:\n{error}"),
    "📼 {channel}\nuntil {time}\n{file}": ("📼 {channel}\nbis {time}\n{file}", "📼 {channel}\nhasta las {time}\n{file}",
                                          "📼 {channel}\ntot {time}\n{file}"),
    "✅ Recording saved!\n{file}\nSize: {size} MB": ("✅ Aufnahme gespeichert!\n{file}\nGröße: {size} MB",
                                                   "✅ ¡Grabación guardada!\n{file}\nTamaño: {size} MB",
                                                   "✅ Opname bewaard!\n{file}\nGrootte: {size} MB"),
    "Details: {file}": ("Details: {file}", "Detalles: {file}", "Details: {file}"),
    "No provider login: enter it in Settings → 🔑 Provider login.": (
        "Keine Anbieter-Anmeldung: Gib sie unter Einstellungen → 🔑 Anbieter-Anmeldung ein.",
        "No hay inicio de sesión del proveedor: introdúcelo en Ajustes → 🔑 Inicio de sesión del proveedor.",
        "Geen providerlogin: vul hem in bij Instellingen → 🔑 Providerlogin."),
    "Provider login…": ("Anbieter-Anmeldung…", "Inicio de sesión del proveedor…", "Providerlogin…"),
    "Provider login": ("Anbieter-Anmeldung", "Inicio de sesión del proveedor", "Providerlogin"),
    "Stored encrypted in Windows Credential Manager, for your Windows account only.": (
        "Verschlüsselt in der Windows-Anmeldeinformationsverwaltung gespeichert, nur für dein Windows-Konto.",
        "Guardado cifrado en el Administrador de credenciales de Windows, solo para tu cuenta de Windows.",
        "Versleuteld bewaard in Windows Referentiebeheer, alleen voor je eigen Windows-account."),
    "Still in the plain-text file Provider.conf; Save moves it to Windows Credential Manager.": (
        "Noch in der Klartextdatei Provider.conf; Speichern verschiebt sie in die Windows-Anmeldeinformationsverwaltung.",
        "Aún en el archivo de texto plano Provider.conf; Guardar lo mueve al Administrador de credenciales de Windows.",
        "Staat nog in het onversleutelde bestand Provider.conf; Opslaan verplaatst hem naar Windows Referentiebeheer."),
    "Server": ("Server", "Servidor", "Server"),
    "Username": ("Benutzername", "Usuario", "Gebruikersnaam"),
    "Password": ("Passwort", "Contraseña", "Wachtwoord"),
    "Show password": ("Passwort anzeigen", "Mostrar contraseña", "Wachtwoord tonen"),
    "Fill in the server, username and password.": ("Server, Benutzername und Passwort ausfüllen.",
                                                    "Rellena el servidor, el usuario y la contraseña.",
                                                    "Vul de server, gebruikersnaam en wachtwoord in."),
    "Could not save the login ({error})": ("Anmeldung konnte nicht gespeichert werden ({error})",
                                           "No se pudo guardar el inicio de sesión ({error})",
                                           "Kon de login niet opslaan ({error})"),
    "Login saved. Downloading the playlists with it… (about 5 minutes; you can keep watching)": (
        "Anmeldung gespeichert. Die Wiedergabelisten werden damit heruntergeladen… (etwa 5 Minuten; du kannst weiterschauen)",
        "Inicio de sesión guardado. Descargando las listas con él… (unos 5 minutos; puedes seguir viendo)",
        "Login opgeslagen. De afspeellijsten worden ermee gedownload… (ongeveer 5 minuten; je kunt blijven kijken)"),
    "Error log": ("Fehlerprotokoll", "Registro de errores", "Foutenlogboek"),
    "File empty or missing:\n{file}": ("Datei leer oder nicht vorhanden:\n{file}", "Archivo vacío o inexistente:\n{file}",
                                       "Bestand leeg of niet gevonden:\n{file}"),
    "Downloading the provider playlist…": ("Wiedergabeliste des Anbieters wird heruntergeladen…",
                                           "Descargando la lista del proveedor…",
                                           "Afspeellijst van de provider wordt gedownload…"),
    "Live {live}, Movies {movies}, Series {series} in {time}.\nReopen Live / Movies / Series to see the new lists.": (
        "Live {live}, Filme {movies}, Serien {series} in {time}.\nÖffnen Sie Live / Filme / Serien erneut, um die neuen Listen zu sehen.",
        "En directo {live}, películas {movies}, series {series} en {time}.\nVuelve a abrir En directo / Películas / Series para ver las listas nuevas.",
        "Live {live}, films {movies}, series {series} in {time}.\nOpen Live / Films / Series opnieuw om de nieuwe lijsten te zien."),
    "{error}\nThe current playlists are kept.": ("{error}\nDie aktuellen Wiedergabelisten bleiben erhalten.",
                                                 "{error}\nSe mantienen las listas actuales.",
                                                 "{error}\nDe huidige afspeellijsten blijven behouden."),

    # ---- programme guide
    "The programme guide is still loading, try again in a moment.": (
        "Die Programmzeitschrift wird noch geladen, versuchen Sie es gleich noch einmal.",
        "La guía de programación aún se está cargando; inténtalo de nuevo en un momento.",
        "De programmagids wordt nog geladen, probeer het zo opnieuw."),
    "Programme guide could not be loaded:\n{error}": ("Programmzeitschrift konnte nicht geladen werden:\n{error}",
                                                      "No se pudo cargar la guía de programación:\n{error}",
                                                      "Programmagids kon niet geladen worden:\n{error}"),
    "No programme guide loaded (Settings → EPG).": ("Keine Programmzeitschrift geladen (Einstellungen → EPG).",
                                                    "No hay guía de programación cargada (Ajustes → EPG).",
                                                    "Geen programmagids geladen (Instellingen → EPG)."),
    "No programme guide for {channel}.": ("Keine Programmzeitschrift für {channel}.",
                                          "No hay guía de programación para {channel}.",
                                          "Geen programmagids voor {channel}."),
    "EPG - {channel}": ("EPG - {channel}", "EPG - {channel}", "EPG - {channel}"),
    "Graphical EPG - {channel}": ("EPG-Zeitleiste - {channel}", "EPG gráfica - {channel}", "EPG-tijdlijn - {channel}"),
    "Timeline EPG - {channel}": ("Zeitleiste - {channel}", "Línea de tiempo - {channel}", "Tijdlijn - {channel}"),
    "No EPG data available": ("Keine EPG-Daten verfügbar", "No hay datos de EPG", "Geen EPG-gegevens beschikbaar"),
    "NOW": ("JETZT", "AHORA", "NU"),

    # ---- subtitles and audio
    "Subtitle Track Selection": ("Untertitel auswählen", "Selección de subtítulos", "Ondertitels kiezen"),
    "Available Subtitle Tracks": ("Verfügbare Untertitel", "Subtítulos disponibles", "Beschikbare ondertitels"),
    "No subtitle tracks available": ("Keine Untertitel verfügbar", "No hay subtítulos disponibles",
                                     "Geen ondertitels beschikbaar"),
    "Subtitle track {id} selected": ("Untertitelspur {id} ausgewählt", "Pista de subtítulos {id} seleccionada",
                                     "Ondertitelspoor {id} gekozen"),
    "Select Subtitle Track": ("Untertitel wählen", "Elegir subtítulos", "Ondertitels kiezen"),
    "Error getting subtitle tracks:\n{error}": ("Fehler beim Lesen der Untertitel:\n{error}",
                                                "Error al obtener los subtítulos:\n{error}",
                                                "Fout bij het ophalen van de ondertitels:\n{error}"),
    "Audio Track Selection": ("Tonspur auswählen", "Selección de pista de audio", "Audiospoor kiezen"),
    "Available Audio Tracks": ("Verfügbare Tonspuren", "Pistas de audio disponibles", "Beschikbare audiosporen"),
    "No audio tracks available": ("Keine Tonspuren verfügbar", "No hay pistas de audio disponibles",
                                  "Geen audiosporen beschikbaar"),
    "Audio track {id} selected": ("Tonspur {id} ausgewählt", "Pista de audio {id} seleccionada", "Audiospoor {id} gekozen"),
    "Select Audio Track": ("Tonspur wählen", "Elegir pista de audio", "Audiospoor kiezen"),
    "Error getting audio tracks:\n{error}": ("Fehler beim Lesen der Tonspuren:\n{error}",
                                             "Error al obtener las pistas de audio:\n{error}",
                                             "Fout bij het ophalen van de audiosporen:\n{error}"),
    "Track {id}: {name}": ("Spur {id}: {name}", "Pista {id}: {name}", "Spoor {id}: {name}"),

    # ---- recording scheduler
    "Please load your playlist first!": ("Bitte laden Sie zuerst Ihre Wiedergabeliste!", "¡Carga primero tu lista!",
                                         "Laad eerst je afspeellijst!"),
    "Recording Scheduler": ("Aufnahmeplaner", "Programador de grabaciones", "Opnameplanner"),
    "Add New Scheduled Recording": ("Neue geplante Aufnahme", "Nueva grabación programada", "Nieuwe geplande opname"),
    "Channel:": ("Kanal:", "Canal:", "Kanaal:"),
    "Date (YYYY-MM-DD):": ("Datum (JJJJ-MM-TT):", "Fecha (AAAA-MM-DD):", "Datum (JJJJ-MM-DD):"),
    "Time (HH:MM):": ("Uhrzeit (HH:MM):", "Hora (HH:MM):", "Tijd (UU:MM):"),
    "Duration (minutes):": ("Dauer (Minuten):", "Duración (minutos):", "Duur (minuten):"),
    "Repeat daily (after this date)": ("Täglich wiederholen (ab diesem Datum)", "Repetir a diario (desde esta fecha)",
                                       "Dagelijks herhalen (vanaf deze datum)"),
    "Add Schedule": ("Aufnahme planen", "Añadir grabación", "Opname toevoegen"),
    "Scheduled Recordings (Double-click to delete)": ("Geplante Aufnahmen (Doppelklick zum Löschen)",
                                                      "Grabaciones programadas (doble clic para eliminar)",
                                                      "Geplande opnames (dubbelklik om te verwijderen)"),
    "Delete Selected": ("Auswahl löschen", "Eliminar selección", "Selectie verwijderen"),
    "Type to search channels…": ("Tippen, um Kanäle zu suchen…", "Escribe para buscar canales…",
                                 "Typ om kanalen te zoeken…"),
    "{count} channels": ("{count} Kanäle", "{count} canales", "{count} kanalen"),
    "{shown} of {count} channels: type more to narrow the list": (
        "{shown} von {count} Kanälen: weitertippen, um die Liste einzugrenzen",
        "{shown} de {count} canales: escribe más para acotar la lista",
        "{shown} van {count} kanalen: typ verder om de lijst te verkleinen"),
    "{date} {time} has already passed, so it would never be recorded.": (
        "{date} {time} ist bereits vorbei und würde nie aufgenommen.",
        "{date} {time} ya ha pasado, así que nunca se grabaría.",
        "{date} {time} is al voorbij en zou dus nooit opgenomen worden."),
    "Did you mean {time}? Times use the 24-hour clock.": (
        "Meinten Sie {time}? Zeiten im 24-Stunden-Format.",
        "¿Querías decir {time}? Las horas usan el formato de 24 horas.",
        "Bedoelde je {time}? Tijden gebruiken de 24-uursnotatie."),
    "● recording": ("● Aufnahme läuft", "● grabando", "● neemt op"),
    "(passed)": ("(vorbei)", "(pasado)", "(voorbij)"),
    "Choose a channel from the list": ("Wählen Sie einen Kanal aus der Liste", "Elige un canal de la lista",
                                       "Kies een kanaal uit de lijst"),
    "Duration must be a number": ("Die Dauer muss eine Zahl sein", "La duración debe ser un número",
                                  "De duur moet een getal zijn"),
    "Please fill all fields": ("Bitte alle Felder ausfüllen", "Rellena todos los campos", "Vul alle velden in"),
    "Use YYYY-MM-DD HH:MM": ("Format JJJJ-MM-TT HH:MM verwenden", "Usa AAAA-MM-DD HH:MM", "Gebruik JJJJ-MM-DD UU:MM"),
    "Scheduled {channel} on {date} at {time}": ("{channel} geplant am {date} um {time}",
                                                "{channel} programado el {date} a las {time}",
                                                "{channel} gepland op {date} om {time}"),
    "Removed schedule for {channel}": ("Aufnahme für {channel} entfernt", "Grabación de {channel} eliminada",
                                       "Planning voor {channel} verwijderd"),
    "Please select a schedule to delete": ("Bitte wählen Sie eine Aufnahme zum Löschen", "Elige una grabación para eliminar",
                                           "Kies een opname om te verwijderen"),
    "(daily)": ("(täglich)", "(a diario)", "(dagelijks)"),

    # ---- settings
    "Playlist & EPG Configuration": ("Wiedergabeliste & EPG", "Lista y EPG", "Afspeellijst & EPG"),
    "Playlist URL or Local M3U File:": ("URL der Wiedergabeliste oder lokale M3U-Datei:", "URL de la lista o archivo M3U local:",
                                        "URL van de afspeellijst of lokaal M3U-bestand:"),
    "EPG / XMLTV URL or Local File:": ("EPG/XMLTV-URL oder lokale Datei:", "URL de EPG/XMLTV o archivo local:",
                                       "EPG/XMLTV-URL of lokaal bestand:"),
    "Buffering (ms) - Lower = less delay (recommended 800)": (
        "Pufferung (ms) – niedriger = weniger Verzögerung (empfohlen 800)",
        "Búfer (ms): menos = menos retraso (recomendado 800)",
        "Buffer (ms) – lager = minder vertraging (aanbevolen 800)"),
    "Load Playlist & EPG Now": ("Wiedergabeliste & EPG jetzt laden", "Cargar lista y EPG ahora", "Afspeellijst & EPG nu laden"),
    "Close": ("Schließen", "Cerrar", "Sluiten"),
    "Language": ("Sprache", "Idioma", "Taal"),
    "Theme": ("Design", "Tema", "Thema"),
    "Dark": ("Dunkel", "Oscuro", "Donker"),
    "Light": ("Hell", "Claro", "Licht"),
    "Midnight": ("Mitternacht", "Medianoche", "Middernacht"),
    "Cinema": ("Kino", "Cine", "Bioscoop"),
    "Click a programme to record it": ("Klicken Sie auf eine Sendung, um sie aufzunehmen",
                                       "Haz clic en un programa para grabarlo", "Klik op een programma om het op te nemen"),
    'Record "{title}" ({times})': ('„{title}“ aufnehmen ({times})', 'Grabar «{title}» ({times})', '"{title}" opnemen ({times})'),
    'Cancel the recording of "{title}"': ('Aufnahme von „{title}“ abbrechen', 'Cancelar la grabación de «{title}»',
                                          'Opname van "{title}" annuleren'),
    "⏪ Catch-up: programmes of the last {days} days can be watched again (▶). Click a programme to watch or record it.": (
        "⏪ Catch-up: Sendungen der letzten {days} Tage kannst du nochmal ansehen (▶). Klicke eine Sendung an, um sie anzusehen oder aufzunehmen.",
        "⏪ A la carta: los programas de los últimos {days} días se pueden volver a ver (▶). Haz clic en un programa para verlo o grabarlo.",
        "⏪ Terugkijken: programma's van de laatste {days} dagen kun je opnieuw bekijken (▶). Klik op een programma om het te bekijken of op te nemen."),
    "Loading the programmes you can watch again…": ("Sendungen zum Nochmal-Ansehen werden geladen…",
                                                    "Cargando los programas que se pueden volver a ver…",
                                                    "Programma's om terug te kijken worden geladen…"),
    "The archive of this channel could not be loaded.": ("Das Archiv dieses Senders konnte nicht geladen werden.",
                                                         "No se pudo cargar el archivo de este canal.",
                                                         "Het archief van deze zender kon niet geladen worden."),
    "Watch \"{title}\" ({times})": ("\"{title}\" ansehen ({times})", "Ver \"{title}\" ({times})",
                                    "\"{title}\" bekijken ({times})"),
    "Watch \"{title}\" from the start": ("\"{title}\" von Anfang an ansehen", "Ver \"{title}\" desde el principio",
                                         "\"{title}\" bekijken vanaf het begin"),
    "Catch-up is not available: {error}": ("Catch-up ist nicht verfügbar: {error}", "La TV a la carta no está disponible: {error}",
                                           "Terugkijken is niet beschikbaar: {error}"),
    "Record all episodes of \"{title}\"": ("Alle Folgen von \"{title}\" aufnehmen", "Grabar todos los episodios de \"{title}\"",
                                            "Alle afleveringen van \"{title}\" opnemen"),
    "Stop recording all episodes of \"{title}\"": ("Nicht mehr alle Folgen von \"{title}\" aufnehmen",
                                                    "Dejar de grabar todos los episodios de \"{title}\"",
                                                    "Niet meer alle afleveringen van \"{title}\" opnemen"),
    "Every broadcast is recorded; {count} are in the guide now. New ones are added as the guide lists them.": (
        "Jede Ausstrahlung wird aufgenommen; {count} stehen jetzt im Programmführer. Neue kommen hinzu, sobald der Programmführer sie zeigt.",
        "Se graba cada emisión; ahora hay {count} en la guía. Las nuevas se añaden cuando la guía las muestra.",
        "Elke uitzending wordt opgenomen; er staan er nu {count} in de gids. Nieuwe komen erbij zodra de gids ze toont."),
    "No longer recording \"{title}\".": ("\"{title}\" wird nicht mehr aufgenommen.", "\"{title}\" ya no se graba.",
                                          "\"{title}\" wordt niet meer opgenomen."),
    "no broadcast in the guide now": ("zurzeit keine Ausstrahlung im Programmführer", "ahora ninguna emisión en la guía",
                                      "nu geen uitzending in de gids"),
    "next: {when}": ("nächste: {when}", "próxima: {when}", "volgende: {when}"),
    "All episodes": ("Alle Folgen", "Todos los episodios", "Alle afleveringen"),
    "Series recording": ("Serienaufnahme", "Grabación de serie", "Serie-opname"),
    "Stopping the recording…": ("Die Aufnahme wird beendet…", "Deteniendo la grabación…", "De opname wordt gestopt…"),
    "Only live channels can be recorded.": ("Nur Live-Sender können aufgenommen werden.", "Solo se pueden grabar canales en directo.",
                                            "Alleen livezenders kunnen opgenomen worden."),
    "Stop recording": ("Aufnahme stoppen", "Detener grabación", "Opname stoppen"),
    "Recording {channel} — click to stop": ("{channel} wird aufgenommen — zum Stoppen klicken",
                                            "Grabando {channel}: haz clic para detener",
                                            "{channel} wordt opgenomen — klik om te stoppen"),
    "📼 {channel}\nuntil you stop it (at the latest {time})\n{file}": (
        "📼 {channel}\nbis du sie stoppst (spätestens {time})\n{file}",
        "📼 {channel}\nhasta que la detengas (como muy tarde a las {time})\n{file}",
        "📼 {channel}\ntot je ze stopt (uiterlijk {time})\n{file}"),
    "Download the next episode automatically when you finish one": (
        "Die nächste Folge automatisch herunterladen, wenn du eine zu Ende geschaut hast",
        "Descargar automáticamente el siguiente episodio cuando termines uno",
        "De volgende aflevering automatisch downloaden als je er een uitgekeken hebt"),
    "Only download at night ({start}:00–{end}:00)": ("Nur nachts herunterladen ({start}:00–{end}:00)",
                                                     "Descargar solo de noche ({start}:00–{end}:00)",
                                                     "Alleen 's nachts downloaden ({start}:00–{end}:00)"),
    "After watching a download:": ("Nach dem Ansehen eines Downloads:", "Después de ver una descarga:",
                                   "Na het bekijken van een download:"),
    "Keep": ("Behalten", "Conservar", "Bewaren"),
    "Ask": ("Fragen", "Preguntar", "Vragen"),
    "Downloads wait for the night: they run between {start}:00 and {end}:00.": (
        "Downloads warten auf die Nacht: Sie laufen zwischen {start}:00 und {end}:00.",
        "Las descargas esperan a la noche: se hacen entre las {start}:00 y las {end}:00.",
        "Downloads wachten op de nacht: ze lopen tussen {start}:00 en {end}:00."),
    "Waiting for the night": ("Wartet auf die Nacht", "Esperando a la noche", "Wacht op de nacht"),
    "Delete the download?": ("Download löschen?", "¿Borrar la descarga?", "Download verwijderen?"),
    "You watched \"{title}\". Delete the copy on this PC ({size})?": (
        "Du hast \"{title}\" angesehen. Die Kopie auf diesem PC löschen ({size})?",
        "Has visto \"{title}\". ¿Borrar la copia de este PC ({size})?",
        "Je hebt \"{title}\" bekeken. De kopie op deze pc verwijderen ({size})?"),
    "Delete and play next": ("Löschen und weiter", "Borrar y seguir", "Verwijderen en verder"),
    "Deleted the watched download:\n{title}": ("Angesehener Download gelöscht:\n{title}",
                                               "Descarga vista borrada:\n{title}",
                                               "Bekeken download verwijderd:\n{title}"),
    "Downloading the next episode:\n{title}": ("Die nächste Folge wird heruntergeladen:\n{title}",
                                               "Descargando el siguiente episodio:\n{title}",
                                               "De volgende aflevering wordt gedownload:\n{title}"),
    'Dutch': ('Niederländisch', 'Neerlandés', 'Nederlands'),
    'German': ('Deutsch', 'Alemán', 'Duits'),
    'French': ('Französisch', 'Francés', 'Frans'),
    'Spanish': ('Spanisch', 'Español', 'Spaans'),
    'Italian': ('Italienisch', 'Italiano', 'Italiaans'),
    'Portuguese': ('Portugiesisch', 'Portugués', 'Portugees'),
    'Polish': ('Polnisch', 'Polaco', 'Pools'),
    'Turkish': ('Türkisch', 'Turco', 'Turks'),
    'Greek': ('Griechisch', 'Griego', 'Grieks'),
    'Swedish': ('Schwedisch', 'Sueco', 'Zweeds'),
    'Danish': ('Dänisch', 'Danés', 'Deens'),
    'Norwegian': ('Norwegisch', 'Noruego', 'Noors'),
    'Finnish': ('Finnisch', 'Finés', 'Fins'),
    'Hindi': ('Hindi', 'Hindi', 'Hindi'),
    'Japanese': ('Japanisch', 'Japonés', 'Japans'),
    'Chinese': ('Chinesisch', 'Chino', 'Chinees'),
    'Audio and subtitles': ('Ton und Untertitel', 'Audio y subtítulos', 'Audio en ondertitels'),
    'Preferred audio language:': ('Bevorzugte Tonsprache:', 'Idioma de audio preferido:', 'Voorkeurstaal audio:'),
    'Subtitles:': ('Untertitel:', 'Subtítulos:', 'Ondertitels:'),
    'As the stream sends it': ('Wie der Stream sie sendet', 'Como la envía la emisión', 'Zoals de stream ze stuurt'),
    'Off': ('Aus', 'Desactivados', 'Uit'),
    'Show subtitles only when the audio is in another language': ('Untertitel nur zeigen, wenn der Ton in einer anderen Sprache ist', 'Mostrar subtítulos solo cuando el audio está en otro idioma', 'Ondertitels alleen tonen als de audio in een andere taal is'),
    "Used when a movie, episode or channel has tracks in that language (most movies and series do); otherwise the stream's own choice plays. Applies from the next video you start. 🔊 Audio track and 📝 Subtitles in ⋯ More still switch tracks by hand.": ('Wird verwendet, wenn ein Film, eine Folge oder ein Sender Spuren in dieser Sprache hat (die meisten Filme und Serien); sonst spielt die Wahl des Streams. Gilt ab dem nächsten Video. 🔊 Tonspur und 📝 Untertitel unter ⋯ Mehr wechseln die Spuren weiterhin von Hand.', 'Se usa cuando una película, un episodio o un canal tiene pistas en ese idioma (la mayoría de películas y series); si no, suena la elección de la emisión. Se aplica desde el siguiente vídeo. 🔊 Pista de audio y 📝 Subtítulos en ⋯ Más siguen cambiando las pistas a mano.', 'Wordt gebruikt als een film, aflevering of zender sporen in die taal heeft (de meeste films en series); anders speelt de keuze van de stream. Geldt vanaf de volgende video. 🔊 Audiospoor en 📝 Ondertitels onder ⋯ Meer wisselen de sporen nog steeds met de hand.'),
    "Nothing found": ("Nichts gefunden", "No se encontró nada", "Niets gevonden"),
    "Loading…": ("Wird geladen…", "Cargando…", "Laden…"),
    "Starting on the PC…": ("Startet auf dem PC…", "Empezando en el PC…", "Start op de pc…"),
    "Already recorded by a scheduled recording": ("Wird bereits von einer geplanten Aufnahme aufgenommen",
                                                  "Ya lo graba una grabación programada",
                                                  "Wordt al opgenomen door een geplande opname"),
    "Already running: recording starts within half a minute.": (
        "Läuft bereits: Die Aufnahme beginnt innerhalb einer halben Minute.",
        "Ya ha empezado: la grabación comienza en menos de medio minuto.",
        "Is al bezig: de opname start binnen een halve minuut."),
    "Recorded from {before} min before until {after} min after.": (
        "Aufgenommen von {before} Min. vorher bis {after} Min. danach.",
        "Se graba desde {before} min antes hasta {after} min después.",
        "Opgenomen van {before} min ervoor tot {after} min erna."),
    "Recording scheduled": ("Aufnahme geplant", "Grabación programada", "Opname gepland"),
    "Continue watching?": ("Weiterschauen?", "¿Seguir viendo?", "Verder kijken?"),
    "You stopped at {time} of {length}.": ("Sie haben bei {time} von {length} aufgehört.",
                                           "Lo dejaste en {time} de {length}.", "Je bent gestopt op {time} van {length}."),
    "You stopped at {time}.": ("Sie haben bei {time} aufgehört.", "Lo dejaste en {time}.", "Je bent gestopt op {time}."),
    "Continue": ("Weiter", "Continuar", "Verder"),
    "From the start": ("Von vorne", "Desde el principio", "Vanaf het begin"),
    "▶ Continue ({time})": ("▶ Weiter ({time})", "▶ Continuar ({time})", "▶ Verder ({time})"),
    "Stopped at {time} of {length}": ("Angehalten bei {time} von {length}", "Detenido en {time} de {length}",
                                      "Gestopt op {time} van {length}"),
    "Watched": ("Gesehen", "Visto", "Bekeken"),
    "{minutes} min left": ("noch {minutes} Min.", "quedan {minutes} min", "nog {minutes} min"),
    "Season {season} · Episode {episode}": ("Staffel {season} · Folge {episode}", "Temporada {season} · Episodio {episode}",
                                            "Seizoen {season} · Aflevering {episode}"),
    "Continue watching": ("Weiterschauen", "Seguir viendo", "Verder kijken"),
    "Next episode": ("Nächste Folge", "Siguiente episodio", "Volgende aflevering"),
    "Play now": ("Jetzt abspielen", "Reproducir ahora", "Nu afspelen"),
    "Starts in {seconds} s": ("Beginnt in {seconds} s", "Empieza en {seconds} s", "Begint over {seconds} s"),
    "Background": ("Hintergrund", "Segundo plano", "Achtergrond"),
    "Keep running in the tray after closing, so scheduled recordings still happen": (
        "Nach dem Schließen im Infobereich weiterlaufen, damit geplante Aufnahmen stattfinden",
        "Seguir en la bandeja al cerrar, para que se hagan las grabaciones programadas",
        "Na sluiten in het systeemvak blijven draaien, zodat geplande opnames doorgaan"),
    "Start with Windows (in the tray)": ("Mit Windows starten (im Infobereich)", "Iniciar con Windows (en la bandeja)",
                                         "Met Windows starten (in het systeemvak)"),
    "Starts in the tray when you sign in to Windows. Recordings are saved in {folder}.": (
        "Startet beim Anmelden bei Windows im Infobereich. Aufnahmen werden in {folder} gespeichert.",
        "Se inicia en la bandeja al iniciar sesión en Windows. Las grabaciones se guardan en {folder}.",
        "Start in het systeemvak wanneer je je aanmeldt bij Windows. Opnames worden bewaard in {folder}."),
    "Closing the windows leaves the app in the tray (bottom right). Right-click its icon to exit.": (
        "Beim Schließen der Fenster bleibt die App im Infobereich (unten rechts). Zum Beenden mit der rechten Maustaste auf das Symbol klicken.",
        "Al cerrar las ventanas, la app sigue en la bandeja (abajo a la derecha). Haz clic derecho en su icono para salir.",
        "Na het sluiten van de vensters blijft de app in het systeemvak (rechtsonder). Klik met rechts op het pictogram om af te sluiten."),
    "Scheduled recordings only happen while the app is open.": (
        "Geplante Aufnahmen finden nur statt, solange die App geöffnet ist.",
        "Las grabaciones programadas solo se hacen mientras la app está abierta.",
        "Geplande opnames gebeuren alleen zolang de app open is."),
    "Could not change the Windows start-up entry ({error})": (
        "Der Windows-Autostart-Eintrag konnte nicht geändert werden ({error})",
        "No se pudo cambiar la entrada de inicio de Windows ({error})",
        "Kon de opstartvermelding van Windows niet wijzigen ({error})"),
    "Open {app}": ("{app} öffnen", "Abrir {app}", "{app} openen"),
    "Exit (stops the recording in progress)": ("Beenden (stoppt die laufende Aufnahme)",
                                               "Salir (detiene la grabación en curso)",
                                               "Afsluiten (stopt de lopende opname)"),
    "Still running in the tray, so scheduled recordings happen. Right-click the icon to exit.": (
        "Läuft im Infobereich weiter, damit geplante Aufnahmen stattfinden. Zum Beenden mit der rechten Maustaste auf das Symbol klicken.",
        "Sigue en la bandeja para que se hagan las grabaciones programadas. Haz clic derecho en el icono para salir.",
        "Draait verder in het systeemvak, zodat geplande opnames doorgaan. Klik met rechts op het pictogram om af te sluiten."),
    "Ctrl + ↑ / ↓ or Page Up / Down: channel   ·   Backspace: previous channel": (
        "Strg + ↑ / ↓ oder Bild auf / ab: Sender   ·   Rücktaste: vorheriger Sender",
        "Ctrl + ↑ / ↓ o Re Pág / Av Pág: canal   ·   Retroceso: canal anterior",
        "Ctrl + ↑ / ↓ of Page Up / Down: zender   ·   Backspace: vorige zender"),
    "Share to iPad / device": ("Auf iPad / Gerät teilen", "Compartir con iPad / dispositivo", "Delen met iPad / apparaat"),
    "Send the video playing here to an iPad, iPhone or other device with VLC, on your home network.": (
        "Das hier laufende Video an ein iPad, iPhone oder anderes Gerät mit VLC in Ihrem Heimnetz senden.",
        "Enviar el vídeo que se reproduce aquí a un iPad, iPhone u otro dispositivo con VLC en tu red doméstica.",
        "De video die hier speelt naar een iPad, iPhone of ander apparaat met VLC in je thuisnetwerk sturen."),
    "Start sharing": ("Teilen starten", "Empezar a compartir", "Delen starten"),
    "Stop sharing": ("Teilen beenden", "Dejar de compartir", "Delen stoppen"),
    "Sharing: the video playing here is also sent to your network.": (
        "Geteilt: Das hier laufende Video wird auch in Ihr Netzwerk gesendet.",
        "Compartiendo: el vídeo que se reproduce aquí también se envía a tu red.",
        "Delen: de video die hier speelt, wordt ook naar je netwerk gestuurd."),
    "Sharing is on: it starts with the next video you play.": (
        "Teilen ist an: Es beginnt mit dem nächsten Video, das Sie abspielen.",
        "Compartir está activado: empieza con el próximo vídeo que reproduzcas.",
        "Delen staat aan: het begint met de volgende video die je afspeelt."),
    # ---- remote control page (remote_control.py)
    "Remote control": ("Fernbedienung", "Mando a distancia", "Afstandsbediening"),
    "Nothing playing": ("Es läuft nichts", "No se reproduce nada", "Er speelt niets"),
    "Paused": ("Pausiert", "En pausa", "Gepauzeerd"),
    "Watch on this device in VLC": ("Auf diesem Gerät in VLC ansehen", "Ver en este dispositivo en VLC",
                                    "Op dit toestel bekijken in VLC"),
    "Sound on the PC": ("Ton am PC", "Sonido en el PC", "Geluid op de pc"),
    "Mute": ("Stumm", "Silenciar", "Dempen"),
    "Unmute": ("Ton an", "Activar sonido", "Geluid aan"),
    "Previous channel": ("Vorheriger Sender", "Canal anterior", "Vorige zender"),
    "No connection with the PC": ("Keine Verbindung zum PC", "Sin conexión con el PC", "Geen verbinding met de pc"),
    "Stream": ("Stream", "Stream", "Stream"),
    "Remote": ("Fernbedienung", "Mando", "Afstandsbediening"),
    "Scan to open the remote control in Safari": (
        "Scannen, um die Fernbedienung in Safari zu öffnen",
        "Escanea para abrir el mando a distancia en Safari",
        "Scan om de afstandsbediening in Safari te openen"),
    "Remote control: open the second address in Safari on the iPad to pause, seek or change channel on this PC (the iPad follows).": (
        "Fernbedienung: Öffnen Sie die zweite Adresse in Safari auf dem iPad, um an diesem PC zu pausieren, "
        "zu spulen oder den Sender zu wechseln (das iPad folgt).",
        "Mando a distancia: abre la segunda dirección en Safari en el iPad para pausar, avanzar o cambiar "
        "de canal en este PC (el iPad lo sigue).",
        "Afstandsbediening: open het tweede adres in Safari op de iPad om op deze pc te pauzeren, te spoelen "
        "of van zender te wisselen (de iPad volgt)."),
    "Scan with the iPad camera to open the stream in VLC": (
        "Mit der iPad-Kamera scannen, um den Stream in VLC zu öffnen",
        "Escanea con la cámara del iPad para abrir la emisión en VLC",
        "Scan met de iPad-camera om de stream in VLC te openen"),
    "Copy": ("Kopieren", "Copiar", "Kopiëren"),
    "Install VLC for iOS from the App Store.": (
        "VLC for iOS aus dem App Store installieren.",
        "Instala VLC for iOS desde la App Store.",
        "Installeer VLC for iOS uit de App Store."),
    "Connect the iPad to the same Wi-Fi network as this PC.": (
        "Das iPad mit demselben WLAN wie diesen PC verbinden.",
        "Conecta el iPad a la misma red Wi-Fi que este PC.",
        "Verbind de iPad met hetzelfde wifi-netwerk als deze pc."),
    "Scan the QR code, or in VLC tap Network → Open Network Stream and enter the address above.": (
        "Den QR-Code scannen oder in VLC auf Netzwerk → Netzwerkstream öffnen tippen und die Adresse oben eingeben.",
        "Escanea el código QR o, en VLC, toca Red → Abrir emisión de red e introduce la dirección de arriba.",
        "Scan de QR-code, of tik in VLC op Netwerk → Netwerkstream openen en vul het adres hierboven in."),
    "In VLC tap Network → Open Network Stream and enter the address above.": (
        "In VLC auf Netzwerk → Netzwerkstream öffnen tippen und die Adresse oben eingeben.",
        "En VLC, toca Red → Abrir emisión de red e introduce la dirección de arriba.",
        "Tik in VLC op Netwerk → Netwerkstream openen en vul het adres hierboven in."),
    "Change channels here as you like: the address stays the same and the iPad continues with the new channel after a short pause.": (
        "Wechsle hier beliebig den Sender: Die Adresse bleibt gleich und das iPad spielt nach einer kurzen Pause den neuen Sender.",
        "Cambia de canal aquí cuando quieras: la dirección no cambia y el iPad sigue con el nuevo canal tras una breve pausa.",
        "Wissel hier gerust van zender: het adres blijft hetzelfde en de iPad gaat na een korte pauze verder met de nieuwe zender."),
    "No device connected yet": ("Noch kein Gerät verbunden", "Ningún dispositivo conectado todavía",
                                "Nog geen apparaat verbonden"),
    "1 device watching": ("1 Gerät schaut zu", "1 dispositivo mirando", "1 apparaat kijkt mee"),
    "{count} devices watching": ("{count} Geräte schauen zu", "{count} dispositivos mirando",
                                 "{count} apparaten kijken mee"),
    "The first time, Windows may ask whether Python may accept network connections: allow it for private networks.": (
        "Beim ersten Mal fragt Windows eventuell, ob Python Netzwerkverbindungen annehmen darf: für private Netzwerke erlauben.",
        "La primera vez, Windows puede preguntar si Python puede aceptar conexiones de red: permítelo para redes privadas.",
        "De eerste keer vraagt Windows misschien of Python netwerkverbindingen mag aannemen: sta het toe voor privénetwerken."),
    "No free network port ({first}–{last}) for sharing.": (
        "Kein freier Netzwerkport ({first}–{last}) zum Teilen.",
        "No hay ningún puerto de red libre ({first}–{last}) para compartir.",
        "Geen vrije netwerkpoort ({first}–{last}) om te delen."),
    "Countries in the playlists": ("Länder in den Wiedergabelisten", "Países en las listas", "Landen in de afspeellijsten"),
    "Choose countries…": ("Länder auswählen…", "Elegir países…", "Landen kiezen…"),
    "Country selection": ("Länderauswahl", "Selección de países", "Landenkeuze"),
    "Loading the provider's countries…": ("Länder des Anbieters werden geladen…", "Cargando los países del proveedor…",
                                          "Landen van de provider worden geladen…"),
    "Apply & rebuild playlists": ("Übernehmen & Listen neu erstellen", "Aplicar y regenerar listas",
                                  "Toepassen & lijsten opnieuw maken"),
    "Rebuilding the playlists… (about 5 minutes)": ("Wiedergabelisten werden neu erstellt… (ca. 5 Minuten)",
                                                    "Regenerando las listas… (unos 5 minutos)",
                                                    "Afspeellijsten worden opnieuw gemaakt… (ongeveer 5 minuten)"),
    "Rebuilding the playlists… (about 5 minutes; you can keep watching)": (
        "Wiedergabelisten werden neu erstellt… (ca. 5 Minuten; Sie können weiterschauen)",
        "Regenerando las listas… (unos 5 minutos; puedes seguir viendo)",
        "Afspeellijsten worden opnieuw gemaakt… (ongeveer 5 minuten; je kunt blijven kijken)"),
    "Could not load the country list ({error}); only the chosen countries are shown.": (
        "Länderliste konnte nicht geladen werden ({error}); nur die gewählten Länder werden angezeigt.",
        "No se pudo cargar la lista de países ({error}); solo se muestran los elegidos.",
        "Landenlijst kon niet geladen worden ({error}); alleen de gekozen landen worden getoond."),
    "Active now: {countries}": ("Jetzt aktiv: {countries}", "Activos ahora: {countries}", "Nu actief: {countries}"),
    "(playlists built {when})": ("(Listen erstellt {when})", "(listas creadas {when})", "(lijsten gemaakt {when})"),
    "Chosen, not built yet: {countries}": ("Gewählt, noch nicht erstellt: {countries}", "Elegidos, aún sin crear: {countries}",
                                           "Gekozen, nog niet gemaakt: {countries}"),
    "Choose at least one country.": ("Wählen Sie mindestens ein Land.", "Elige al menos un país.", "Kies minstens één land."),
    "These countries are already active.": ("Diese Länder sind bereits aktiv.", "Estos países ya están activos.",
                                            "Deze landen zijn al actief."),
    "Done: Live {live}, Movies {movies}, Series {series}.": ("Fertig: Live {live}, Filme {movies}, Serien {series}.",
                                                             "Hecho: en directo {live}, películas {movies}, series {series}.",
                                                             "Klaar: live {live}, films {movies}, series {series}."),
    "Rebuild failed; the previous playlists are kept. It is retried at the next hourly check.": (
        "Neuerstellung fehlgeschlagen; die bisherigen Listen bleiben erhalten. Neuer Versuch bei der nächsten stündlichen Prüfung.",
        "Error al regenerar; se mantienen las listas anteriores. Se reintenta en la próxima comprobación horaria.",
        "Opnieuw maken mislukt; de vorige lijsten blijven behouden. Het wordt bij de volgende controle (elk uur) opnieuw geprobeerd."),
    "Bottom bar buttons": ("Schaltflächen unten", "Botones de la barra inferior", "Knoppen onderaan"),
    "Icons + text": ("Symbole + Text", "Iconos + texto", "Pictogrammen + tekst"),
    "Icons only": ("Nur Symbole", "Solo iconos", "Alleen pictogrammen"),
    "Text only": ("Nur Text", "Solo texto", "Alleen tekst"),

    # ---- poster grid and series page
    "◀ Prev": ("◀ Zurück", "◀ Anterior", "◀ Vorige"),
    "Next ▶": ("Weiter ▶", "Siguiente ▶", "Volgende ▶"),
    "Page {page} / {pages}": ("Seite {page} / {pages}", "Página {page} / {pages}", "Pagina {page} / {pages}"),
    "{count} movies": ("{count} Filme", "{count} películas", "{count} films"),
    "{count} series": ("{count} Serien", "{count} series", "{count} series"),
    "No movies match": ("Keine passenden Filme", "Ninguna película coincide", "Geen films gevonden"),
    "No series match": ("Keine passenden Serien", "Ninguna serie coincide", "Geen series gevonden"),
    "1 season": ("1 Staffel", "1 temporada", "1 seizoen"),
    "{count} seasons": ("{count} Staffeln", "{count} temporadas", "{count} seizoenen"),
    "{count} ep.": ("{count} Folgen", "{count} ep.", "{count} afl."),
    "{count} episodes": ("{count} Folgen", "{count} episodios", "{count} afleveringen"),
    "◀ All series": ("◀ Alle Serien", "◀ Todas las series", "◀ Alle series"),
    "Click an episode to play it": ("Klicken Sie auf eine Folge, um sie abzuspielen", "Haz clic en un episodio para verlo",
                                    "Klik op een aflevering om ze af te spelen"),
    "Season {number}": ("Staffel {number}", "Temporada {number}", "Seizoen {number}"),
    "Episodes": ("Folgen", "Episodios", "Afleveringen"),
    "Episode {number}": ("Folge {number}", "Episodio {number}", "Aflevering {number}"),
    "▶ Play": ("▶ Abspielen", "▶ Reproducir", "▶ Afspelen"),
    "● last played": ("● zuletzt gesehen", "● visto por última vez", "● laatst bekeken"),
    # movie page
    "◀ All movies": ("◀ Alle Filme", "◀ Todas las películas", "◀ Alle films"),
    "▶ Play again": ("▶ Erneut abspielen", "▶ Volver a reproducir", "▶ Opnieuw afspelen"),
    "Trailer": ("Trailer", "Tráiler", "Trailer"),
    "Loading details…": ("Details werden geladen…", "Cargando detalles…", "Details laden…"),
    "No details available": ("Keine Details verfügbar", "No hay detalles disponibles", "Geen details beschikbaar"),
    "Details could not be loaded ({error})": ("Details konnten nicht geladen werden ({error})",
                                              "No se pudieron cargar los detalles ({error})",
                                              "Details konden niet geladen worden ({error})"),
    "Director: {name}": ("Regie: {name}", "Director: {name}", "Regie: {name}"),
    "Cast: {names}": ("Besetzung: {names}", "Reparto: {names}", "Cast: {names}"),
    "{hours} h {minutes} min": ("{hours} Std. {minutes} Min.", "{hours} h {minutes} min", "{hours} u {minutes} min"),
    "{minutes} min": ("{minutes} Min.", "{minutes} min", "{minutes} min"),

    # ---- country names (country selector)
    "Africa": ("Afrika", "África", "Afrika"), "Albania": ("Albanien", "Albania", "Albanië"),
    "Arabic": ("Arabisch", "Árabe", "Arabisch"), "Austria": ("Österreich", "Austria", "Oostenrijk"),
    "Australia": ("Australien", "Australia", "Australië"), "Belgium": ("Belgien", "Bélgica", "België"),
    "Bulgaria": ("Bulgarien", "Bulgaria", "Bulgarije"), "Brazil": ("Brasilien", "Brasil", "Brazilië"),
    "Canada": ("Kanada", "Canadá", "Canada"), "Switzerland": ("Schweiz", "Suiza", "Zwitserland"),
    "Czechia": ("Tschechien", "Chequia", "Tsjechië"), "Germany": ("Deutschland", "Alemania", "Duitsland"),
    "Denmark": ("Dänemark", "Dinamarca", "Denemarken"), "English": ("Englisch", "Inglés", "Engels"),
    "Spain": ("Spanien", "España", "Spanje"), "Finland": ("Finnland", "Finlandia", "Finland"),
    "France": ("Frankreich", "Francia", "Frankrijk"), "Greece": ("Griechenland", "Grecia", "Griekenland"),
    "Croatia": ("Kroatien", "Croacia", "Kroatië"), "Hungary": ("Ungarn", "Hungría", "Hongarije"),
    "India": ("Indien", "India", "India"), "Iran": ("Iran", "Irán", "Iran"),
    "Iceland": ("Island", "Islandia", "IJsland"), "Italy": ("Italien", "Italia", "Italië"),
    "Japan": ("Japan", "Japón", "Japan"), "Latino": ("Lateinamerika", "Latino", "Latijns-Amerika"),
    "Netherlands": ("Niederlande", "Países Bajos", "Nederland"), "Norway": ("Norwegen", "Noruega", "Noorwegen"),
    "New Zealand": ("Neuseeland", "Nueva Zelanda", "Nieuw-Zeeland"), "Philippines": ("Philippinen", "Filipinas", "Filipijnen"),
    "Pakistan": ("Pakistan", "Pakistán", "Pakistan"), "Poland": ("Polen", "Polonia", "Polen"),
    "Portugal": ("Portugal", "Portugal", "Portugal"), "Québec": ("Québec", "Quebec", "Québec"),
    "Romania": ("Rumänien", "Rumanía", "Roemenië"), "Russia": ("Russland", "Rusia", "Rusland"),
    "Scandinavia": ("Skandinavien", "Escandinavia", "Scandinavië"), "Sweden": ("Schweden", "Suecia", "Zweden"),
    "Turkey": ("Türkei", "Turquía", "Turkije"), "United Kingdom": ("Vereinigtes Königreich", "Reino Unido", "Verenigd Koninkrijk"),
    "Ukraine": ("Ukraine", "Ucrania", "Oekraïne"), "United States": ("Vereinigte Staaten", "Estados Unidos", "Verenigde Staten"),
    "Multi-language": ("Mehrsprachig", "Multilingüe", "Meertalig"),
    # recordings library
    "Recordings": ("Aufnahmen", "Grabaciones", "Opnames"),
    "Back": ("Zurück", "Atrás", "Terug"),
    "Cancel": ("Abbrechen", "Cancelar", "Annuleren"),
    "Save": ("Speichern", "Guardar", "Opslaan"),
    "Open folder": ("Ordner öffnen", "Abrir carpeta", "Map openen"),
    "Programme": ("Sendung", "Programa", "Programma"),
    "Channel": ("Sender", "Canal", "Zender"),
    "Recorded": ("Aufgenommen", "Grabado", "Opgenomen"),
    "Size": ("Größe", "Tamaño", "Grootte"),
    "Rename": ("Umbenennen", "Renombrar", "Hernoemen"),
    "Delete": ("Löschen", "Eliminar", "Verwijderen"),
    "1 recording": ("1 Aufnahme", "1 grabación", "1 opname"),
    "{count} recordings": ("{count} Aufnahmen", "{count} grabaciones", "{count} opnames"),
    "{size} free": ("{size} frei", "{size} libres", "{size} vrij"),
    "recording": ("nimmt auf", "grabando", "neemt op"),
    "last played": ("zuletzt abgespielt", "última reproducida", "laatst afgespeeld"),
    "Double-click: play   ·   F2: rename   ·   Del: delete": (
        "Doppelklick: abspielen   ·   F2: umbenennen   ·   Entf: löschen",
        "Doble clic: reproducir   ·   F2: renombrar   ·   Supr: eliminar",
        "Dubbelklik: afspelen   ·   F2: hernoemen   ·   Del: verwijderen"),
    "No recordings yet. Record a programme from the guide, the scheduler or the ⏺ Record button.": (
        "Noch keine Aufnahmen. Nimm eine Sendung über den Programmführer, den Planer oder die ⏺ Aufnahme-Taste auf.",
        "Aún no hay grabaciones. Graba un programa desde la guía, el programador o el botón ⏺ Grabar.",
        "Nog geen opnames. Neem een programma op via de gids, de planner of de ⏺ Opnemen-knop."),
    "This recording is still in progress.": ("Diese Aufnahme läuft noch.", "Esta grabación sigue en curso.",
                                             "Deze opname is nog bezig."),
    "A recording with that name already exists.": ("Eine Aufnahme mit diesem Namen gibt es schon.",
                                                   "Ya existe una grabación con ese nombre.",
                                                   "Er bestaat al een opname met die naam."),
    "Could not rename it ({error}). Is it still playing or recording?": (
        "Umbenennen nicht möglich ({error}). Wird sie noch abgespielt oder aufgenommen?",
        "No se pudo renombrar ({error}). ¿Se está reproduciendo o grabando todavía?",
        "Hernoemen lukte niet ({error}). Wordt ze nog afgespeeld of opgenomen?"),
    "Could not delete it. Is it still playing or recording?": (
        "Löschen nicht möglich. Wird sie noch abgespielt oder aufgenommen?",
        "No se pudo eliminar. ¿Se está reproduciendo o grabando todavía?",
        "Verwijderen lukte niet. Wordt ze nog afgespeeld of opgenomen?"),
    "Delete recording?": ("Aufnahme löschen?", "¿Eliminar grabación?", "Opname verwijderen?"),
    "\"{title}\" ({size}) goes to the Recycle Bin.": (
        "„{title}“ ({size}) wird in den Papierkorb verschoben.",
        "«{title}» ({size}) irá a la papelera de reciclaje.",
        "\"{title}\" ({size}) gaat naar de prullenbak."),
    "New name:": ("Neuer Name:", "Nuevo nombre:", "Nieuwe naam:"),
    "Enter a name.": ("Gib einen Namen ein.", "Escribe un nombre.", "Vul een naam in."),
    "A name can't contain any of these: {chars}": ("Ein Name darf keines dieser Zeichen enthalten: {chars}",
                                                  "Un nombre no puede contener ninguno de estos: {chars}",
                                                  "Een naam mag geen van deze tekens bevatten: {chars}"),
    # search everything (start screen)
    "Search channels, movies and series…": ("Sender, Filme und Serien suchen…", "Buscar canales, películas y series…",
                                           "Zoek zenders, films en series…"),
    "Preparing the search…": ("Suche wird vorbereitet…", "Preparando la búsqueda…", "Zoeken wordt voorbereid…"),
    "Nothing found for \"{query}\".": ("Nichts gefunden für „{query}“.", "No se encontró nada para «{query}».",
                                       "Niets gevonden voor \"{query}\"."),
    "1 result": ("1 Treffer", "1 resultado", "1 resultaat"),
    "{count} results": ("{count} Treffer", "{count} resultados", "{count} resultaten"),
    "1 episode": ("1 Folge", "1 episodio", "1 aflevering"),
    "… {count} more: type more words to narrow it down": (
        "… {count} weitere: tippe weitere Wörter, um die Suche einzugrenzen",
        "… {count} más: escribe más palabras para acotar la búsqueda",
        "… nog {count}: typ meer woorden om verder te zoeken"),
    "\"{name}\" is no longer in the playlist.": ("„{name}“ ist nicht mehr in der Wiedergabeliste.",
                                                "«{name}» ya no está en la lista.",
                                                "\"{name}\" staat niet meer in de afspeellijst."),
    # reconnecting a live stream
    "The stream stopped": ("Der Stream ist abgebrochen", "La emisión se interrumpió", "De stream is gestopt"),
    "Reconnecting…": ("Verbindung wird wiederhergestellt…", "Reconectando…", "Opnieuw verbinden…"),
    "Reconnected": ("Wieder verbunden", "Reconectado", "Weer verbonden"),
    "Trying again in {seconds} s (attempt {attempt})": ("Neuer Versuch in {seconds} s (Versuch {attempt})",
                                                        "Nuevo intento en {seconds} s (intento {attempt})",
                                                        "Opnieuw over {seconds} s (poging {attempt})"),
    "Connecting again… (attempt {attempt})": ("Verbinde erneut… (Versuch {attempt})",
                                             "Conectando de nuevo… (intento {attempt})",
                                             "Opnieuw verbinden… (poging {attempt})"),
    "This happens with IPTV now and then; it reconnects by itself.": (
        "Das kommt bei IPTV ab und zu vor; die Verbindung wird automatisch wiederhergestellt.",
        "Pasa de vez en cuando con IPTV; se reconecta solo.",
        "Dat gebeurt af en toe bij IPTV; er wordt vanzelf opnieuw verbonden."),
    "Stop or choose another channel to cancel.": ("Zum Abbrechen Stopp drücken oder einen anderen Sender wählen.",
                                                  "Pulsa Detener o elige otro canal para cancelar.",
                                                  "Stop of kies een andere zender om te annuleren."),
    # help
    'Help': ('Hilfe', 'Ayuda', 'Help'),
    'Search the help…': ('Hilfe durchsuchen…', 'Buscar en la ayuda…', 'Zoeken in de help…'),
    # downloads
    'DOWNLOADS': ('DOWNLOADS', 'DESCARGAS', 'DOWNLOADS'),
    'Downloaded': ('Heruntergeladen', 'Descargado', 'Gedownload'),
    'Downloading': ('Wird heruntergeladen', 'Descargando', 'Bezig met downloaden'),
    'Waiting to download': ('Wartet auf Download', 'Esperando para descargar', 'Wacht op download'),
    'Download paused': ('Download pausiert', 'Descarga en pausa', 'Download gepauzeerd'),
    'Download failed: retry': ('Download fehlgeschlagen: erneut', 'Descarga fallida: reintentar', 'Download mislukt: opnieuw'),
    'Download': ('Herunterladen', 'Descargar', 'Downloaden'),
    'Download season': ('Staffel herunterladen', 'Descargar temporada', 'Seizoen downloaden'),
    'Download episode': ('Folge herunterladen', 'Descargar episodio', 'Aflevering downloaden'),
    'Download all episodes': ('Alle Folgen herunterladen', 'Descargar todos los episodios', 'Alle afleveringen downloaden'),
    'Download finished': ('Download fertig', 'Descarga terminada', 'Download klaar'),
    'Download failed': ('Download fehlgeschlagen', 'Descarga fallida', 'Download mislukt'),
    'Not enough disk space': ('Nicht genug Speicherplatz', 'No hay suficiente espacio en disco', 'Niet genoeg schijfruimte'),
    '{count} s left': ('noch {count} s', 'quedan {count} s', 'nog {count} s'),
    '{hours} h {minutes} min left': ('noch {hours} h {minutes} min', 'quedan {hours} h {minutes} min', 'nog {hours} u {minutes} min'),
    '1 download · {size} on disk': ('1 Download · {size} auf der Festplatte', '1 descarga · {size} en disco', '1 download · {size} op de schijf'),
    '{count} downloads · {size} on disk': ('{count} Downloads · {size} auf der Festplatte', '{count} descargas · {size} en disco', '{count} downloads · {size} op de schijf'),
    'Waiting while you watch or record: your subscription allows one connection at a time. Downloading continues when you stop.': ('Wartet, während du schaust oder aufnimmst: dein Abo erlaubt nur eine Verbindung gleichzeitig. Der Download geht weiter, sobald du aufhörst.', 'En espera mientras ves o grabas: tu suscripción permite una sola conexión a la vez. La descarga continúa cuando paras.', 'Wacht zolang je kijkt of opneemt: je abonnement staat één verbinding tegelijk toe. Het downloaden gaat verder zodra je stopt.'),
    'Nothing downloaded yet. Use ⬇ Download on a movie or series page to keep a copy on this PC.': ('Noch nichts heruntergeladen. Mit ⬇ Herunterladen auf der Seite eines Films oder einer Serie bewahrst du eine Kopie auf diesem PC auf.', 'Aún no hay descargas. Usa ⬇ Descargar en la página de una película o serie para guardar una copia en este PC.', 'Nog niets gedownload. Gebruik ⬇ Downloaden op de pagina van een film of serie om een kopie op deze pc te bewaren.'),
    'Waiting for the connection': ('Wartet auf die Verbindung', 'Esperando la conexión', 'Wacht op de verbinding'),
    'In the queue': ('In der Warteschlange', 'En la cola', 'In de wachtrij'),
    'retrying after an error': ('neuer Versuch nach einem Fehler', 'reintentando tras un error', 'nieuwe poging na een fout'),
    'Failed': ('Fehlgeschlagen', 'Fallido', 'Mislukt'),
    'not enough disk space': ('nicht genug Speicherplatz', 'no hay suficiente espacio en disco', 'niet genoeg schijfruimte'),
    'Resume': ('Fortsetzen', 'Reanudar', 'Hervatten'),
    'Cancel download?': ('Download abbrechen?', '¿Cancelar la descarga?', 'Download annuleren?'),
    'The part downloaded so far is deleted.': ('Der bisher heruntergeladene Teil wird gelöscht.', 'Se borra la parte descargada hasta ahora.', 'Het deel dat al gedownload is, wordt verwijderd.'),
    'Cancel download': ('Download abbrechen', 'Cancelar descarga', 'Download annuleren'),
    'Delete download?': ('Download löschen?', '¿Borrar la descarga?', 'Download verwijderen?'),
    'The file goes to the Recycle Bin.': ('Die Datei kommt in den Papierkorb.', 'El archivo va a la papelera de reciclaje.', 'Het bestand gaat naar de prullenbak.'),
    'Downloads': ('Downloads', 'Descargas', 'Downloads'),
    'Added to the downloads.': ('Zu den Downloads hinzugefügt.', 'Añadido a las descargas.', 'Toegevoegd aan de downloads.'),
    'Already in the downloads.': ('Schon in den Downloads.', 'Ya está en las descargas.', 'Staat al in de downloads.'),
    '{count} episodes added to the downloads.': ('{count} Folgen zu den Downloads hinzugefügt.', '{count} episodios añadidos a las descargas.', '{count} afleveringen toegevoegd aan de downloads.'),
    'Click an episode to play it · right-click to mark it watched or download it': ('Folge anklicken zum Abspielen · Rechtsklick zum Markieren als gesehen oder zum Herunterladen', 'Haz clic en un episodio para verlo · clic derecho para marcarlo como visto o descargarlo', 'Klik op een aflevering om ze af te spelen · rechtsklik om ze als bekeken te markeren of te downloaden'),
}

WEEKDAYS = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "de": ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
    "nl": ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"],
}
MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
           "Oktober", "November", "Dezember"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
           "octubre", "noviembre", "diciembre"],
    "nl": ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september",
           "oktober", "november", "december"],
}

_COLUMN = {"de": 0, "es": 1, "nl": 2}
_current = DEFAULT


def _read_settings():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def load_language():
    """Set the language saved in app_settings.json (English when none)."""
    set_language(_read_settings().get("language", DEFAULT))
    return _current


def current_language():
    return _current


def save_language(code):
    set_language(code)
    data = _read_settings()
    data["language"] = _current
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def set_language(code):
    global _current
    _current = code if code in LANGUAGES else DEFAULT


def get_language():
    return _current


def T(text, **values):
    """The text in the current language, with {placeholders} filled in."""
    column = _COLUMN.get(_current)
    if column is not None:
        text = TEXTS.get(text, (text,) * 3)[column]
    return text.format(**values) if values else text


def format_date(dt, style="long"):
    """Dates with weekday/month names in the current language.
    long:  'Tuesday, 08 December 2026'   day: 'Tuesday 08 December'   short: '8 Dec 2026'"""
    weekday = WEEKDAYS[_current][dt.weekday()]
    month = MONTHS[_current][dt.month - 1]
    if style == "short":
        return f"{dt.day} {month[:3]} {dt.year}"
    if style == "day":
        return f"{weekday} {dt.day:02d} {month}"
    if _current == "en":
        return f"{weekday}, {dt.day:02d} {month} {dt.year}"
    if _current == "es":
        return f"{weekday}, {dt.day} de {month} de {dt.year}"
    if _current == "de":
        return f"{weekday}, {dt.day}. {month} {dt.year}"
    return f"{weekday} {dt.day} {month} {dt.year}"
