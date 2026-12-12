"""Dutch manual (see help_content.py for the markup)."""

NL = [
    ("start", "Aan de slag", """
GloPaSaSe IPTV-Player speelt de livezenders, films en series van je IPTV-abonnement af. Alles gebeurt in één venster: het startscherm, de speler en pagina's zoals Instellingen of deze help.

## De eerste keer
- Bij de eerste start vraagt een welkomstpagina om de login van je provider: de server, gebruikersnaam en het wachtwoord, of de M3U-link die je kreeg. Controleren en verder vraagt de provider of die klopt; daarna wordt hij versleuteld bewaard in Windows Referentiebeheer, alleen voor jouw Windows-account. Met de taalknoppen bovenaan kies je de taal van het programma.
- Kies daarna de landen waarvan je de zenders, films en series wilt (die van je taal staan al aangeduid) en klik op Mijn afspeellijsten maken. Downloaden en sorteren duurt ongeveer 5 minuten; de pagina toont de voortgang en je kunt ze intussen sluiten. Later slaat het welkom over; het komt terug bij de volgende start. Instellingen → Providerlogin… en Landen kiezen… wijzigen beide achteraf.
- Daarna werken de lijsten zichzelf bij: livezenders elke week, films en series elke dag.

## Het startscherm
- LIVE, FILMS en SERIES openen de speler in dat onderdeel.
- FAVORIETEN opent je favoriete livezenders, OPNAMES je opgenomen programma's, DOWNLOADS je gedownloade films en afleveringen, PLANNING de geplande opnames.
- Het zoekvak zoekt tegelijk in livezenders, films en series. Typ een paar letters van een naam; met ↓ ga je naar de resultaten, Enter of dubbelklikken opent er een, Esc gaat terug.
- Onderaan: tot wanneer je abonnement loopt, de versie en de klok.
- Afsluiten sluit het venster. Staat de achtergrondmodus aan (zie Instellingen), dan blijft de app in het systeemvak draaien zodat geplande opnames doorgaan.

## Pagina's en de minivideo
Instellingen, de programmagids, de opnameplanner, de downloads en deze help openen als pagina's over de speler. ← Terug of Esc sluit een pagina. Speelt er een video, dan speelt die door als klein beeld rechtsonder; klik erop om de pagina's te sluiten en weer groot te kijken.

🏠 Start (linksboven in de speler) stopt wat speelt, onthoudt waar je in een film of aflevering was en gaat terug naar het startscherm.
"""),
    ("live", "Live-tv", """
## Een zender kiezen
Links staan de categorieën (Alles, Favorieten, dan de groepen van de provider), ernaast de zenders van de gekozen categorie. Dubbelklik op een zender om hem af te spelen. Het zoekveld boven de lijsten filtert de zenders terwijl je typt.

## Zappen
Page Down / Page Up :: volgende / vorige zender in de getoonde categorie
Ctrl+↓ / Ctrl+↑ :: hetzelfde, voor toetsenborden zonder Page-toetsen
Backspace :: terug naar de vorige zender (nog eens drukken wisselt terug)

Zap je snel, dan start de zender pas als je even niet drukt. Een balk linksboven toont het nummer, de naam en wat er nu en straks is; hij verschijnt als een zender start, en opnieuw als je op het beeld klikt.

## Favorieten
⭐ Favoriet in de onderste balk zet de spelende zender bij Favorieten, of haalt hem eraf. Favorieten is een categorie in de lijst en een tegel op het startscherm.

## Radio
📻 Radio (een tegel op het startscherm en een knop bovenaan) toont de radiozenders van je afspeellijst per categorie, zoals Live; Live toont dan alleen tv-zenders. Zappen, favorieten, opnemen, de gids en de afstandsbediening werken hetzelfde. De meeste zenders sturen alleen geluid: het videovlak toont dan het logo en de naam van de zender. Een zender telt als radio als de provider hem als radio markeert, zijn categorienaam RADIO bevat of zijn naam RADIO, FM of QMUSIC bevat.

Radio op de achtergrond: staat "Na sluiten in het systeemvak blijven draaien" aan (Instellingen), dan speelt een zender die speelt als je het venster sluit gewoon door. Klik met rechts op het pictogram in het systeemvak voor ⏹ Radio stoppen, ▶ Radio afspelen (de laatste zender) en Favoriete radiozenders. 🏠 Start laat een radiozender verder spelen: het startscherm toont hem met ⏹ Stop, en Afsluiten of ✕ daar geeft hem ook door aan het systeemvak. Open je het venster, dan speelt de zender daar verder. Bij een abonnement met één verbinding stopt een geplande opname de radio, want die heeft de verbinding nodig; downloads wachten zolang de radio speelt.

## Zenderbeheer
Klik met rechts op een zender in Live of Radio, of op een categorie, voor deze keuzes. Verborgen items verdwijnen uit de lijsten, uit Alle en bij het zappen; zoeken vindt ze nog wel.
- Deze zender verbergen, of zijn hele categorie.
- Aan je favorieten toevoegen of eruit verwijderen.
- In Favorieten: een favoriet omhoog, omlaag of bovenaan zetten. De nummers ervoor zijn hun plaats.
- Typ het nummer van een favoriet (1, 2, 12…) om ernaar te schakelen, zoals met een tv-afstandsbediening.
- Instellingen → Zenderbeheer → Verborgen items tonen… toont alles wat verborgen is, met Weer tonen.

## Als een stream wegvalt
Valt een livestream weg, dan maakt de speler zelf opnieuw verbinding: na 2, 4, 8, 15 en 30 seconden, daarna elke 30 seconden, met een aftelling in de balk en de onderste balk. Zodra het beeld terug is verschijnt "✓ Weer verbonden". Een andere zender kiezen of Stop breekt het af.

## Slaaptimer
🌙 Slaaptimer onder ⋯ Meer stopt het afspelen na 15, 30, 45, 60, 90 of 120 minuten, of aan het einde van het programma (live, als de gids het kent) of van de film of aflevering. Een minuut vooraf biedt een melding +15 minuten, Nu stoppen of Uitschakelen; daarna wordt het geluid zachter tot stil en komt het startscherm terug (de positie van een film blijft bewaard). Het menu toont wanneer hij stopt, en Uitschakelen heft hem op. De timer stopt als het programma sluit.

## De onderste balk
- ⏹ Stop stopt de video.
- 🎛 Bediening opent een klein paneel met terug, pauze, vooruit en stop.
- ⭐ Favoriet: favoriete zender (live), of Mijn lijst (film of serie).
- ⏺ Opnemen neemt de zender nu op, op de achtergrond; de knop toont dan ⏹ Opname stoppen met de tijd, klik erop om te stoppen.
- 📅 EPG toont de programmagids van de zender.
- ⛶ Volledig scherm; Esc of dubbelklikken op het beeld verlaat het.
- ⋯ Meer: de EPG-tijdlijn, opname plannen, opnames, downloads, ondertitels, audiospoor, het streamadres kopiëren en delen met een iPad.

De tekst naast de knoppen toont de spelende zender en de beeldgrootte (bijvoorbeeld 1920×1080 FHD). Instellingen → Knoppen onderaan kiest pictogrammen met tekst, alleen pictogrammen of alleen tekst.
"""),
    ("movies", "Films en series", """
## Bladeren
Bij Films en Series toont het videovlak posters, 48 per pagina (◀ Vorige / Volgende ▶). De categorieën links werken zoals bij Live; "Mijn lijst" bevat wat je voor later bewaarde. Een klik op een poster, of op een naam in de lijst, opent de pagina ervan.

## De pagina van een film
- ▶ Afspelen, of ▶ Verder (tijd) als je halverwege stopte; ⟲ Vanaf het begin speelt hem van voren af.
- 🎬 Trailer opent de trailer op YouTube in je browser.
- ☆ Aan mijn lijst toevoegen / ★ In mijn lijst.
- ✓ Markeren als bekeken / Markeren als niet bekeken.
- ⬇ Downloaden bewaart een kopie op deze pc (zie Downloads).
De pagina toont ook het jaar, genre, de score, duur, beeldgrootte, regie, cast en het verhaal, opgehaald bij je provider.

## De pagina van een serie
Kies bovenaan een seizoen en klik op een aflevering om ze af te spelen. Stopte je halverwege een aflevering, dan wordt gevraagd of je verder wilt kijken of opnieuw beginnen. Rechtsklik op een aflevering om ze (of het hele seizoen) als bekeken of niet bekeken te markeren, of om ze te downloaden. ⬇ Seizoen downloaden downloadt alle afleveringen van het getoonde seizoen.

## Tijdens het kijken
Klik op het beeld om de afspeelbalk te tonen: ⏪ 10 s terug, ⏸ pauze, 10 s ⏩ vooruit, volledig scherm, 🔊 Geluid en 💬 Ondertitels (een menu met de sporen van de video; grijs als er niets te kiezen is) en een voortgangsbalk die je kunt verslepen. Hij verdwijnt na 4 seconden. ← en → springen ook 10 seconden, de spatiebalk pauzeert.

Aan het einde van een aflevering biedt een aftelling van 10 seconden de volgende aan (ook over seizoenen heen). Stop gaat terug naar de pagina van de film of serie.

## Verder kijken
Het startscherm toont onder de tegels de laatste films en afleveringen die je halverwege gestopt hebt, de nieuwste eerst, met de resterende tijd en een voortgangsbalk; van een serie alleen de laatste aflevering. Is een aflevering afgelopen, dan wordt daar de volgende aangeboden als "Volgende aflevering". Klik op een kaart om verder te kijken waar je gebleven was (de pagina ervan opent eronder). ✕ of een rechtermuisklik haalt een kaart weg; de positie blijft bewaard, en ze komt terug als je ze opnieuw bekijkt.

## Bekeken-markeringen
✓ betekent bekeken, ◐ begonnen. Ze staan voor namen in de lijst, op posters (een groen ✓ of een voortgangsstreep) en bij afleveringen. Een film wordt onthouden vanaf 1 minuut; is er minder dan 5% over, dan telt hij als bekeken. Rechtsklik op een poster om markeringen of Mijn lijst te wijzigen of om te downloaden.
"""),
    ("guide", "Programmagids", """
## De gids van een zender
📅 EPG in de onderste balk toont wat er op de spelende (of gekozen) livezender is vandaag en de komende dagen, met het huidige programma gemarkeerd.

## De tijdlijn
⋯ Meer → EPG-tijdlijn toont veel zenders tegelijk op een tijdlijn, met een lijn op het huidige uur.

## Opnemen vanuit de gids
Klik in een van beide gidsen op een programma en kies ⏺ Opnemen. De opname begint 2 minuten voor en stopt 5 minuten na de vermelde tijden, zodat een programma dat iets vroeger begint of later eindigt volledig is. Geplande programma's krijgen ⏺ (of een rode rand in de tijdlijn). Klik er nog eens op om te annuleren. Een programma dat nu bezig is, wordt vanaf nu opgenomen.

## Een serie opnemen
Klik in de gids op een programma en kies ⏺⏺ Alle afleveringen opnemen: elke uitzending met die titel op die zender wordt opgenomen, nu en later, zodra de gids ze toont (de gids kijkt ongeveer 2 tot 3 dagen vooruit en wordt elke 6 uur vernieuwd). Afleveringen die direct op elkaar volgen, worden één opname. Ze krijgen een ⏺ in de gids, en de planningspagina toont de serie als "Alle afleveringen" met de volgende uitzending. Om te stoppen klik je op een aflevering en kies je ✕ Niet meer alle afleveringen opnemen, of verwijder je ze in de planning. Zoals andere geplande opnames werkt dit alleen terwijl de app draait (in het systeemvak is genoeg).

## Terugkijken (catch-up)
Zo'n 450 zenders (vooral UK, US, NL en BE) bewaren de laatste 1 tot 3 dagen. In de gids van zo'n zender (📅 EPG) staan de voorbije programma's boven die van vandaag, met ▶ ervoor. Klik er een aan en kies ▶ Bekijken: het speelt als een film, met pauze, 10 s terug/vooruit en de voortgangsbalk om te springen. Een programma dat nu bezig is, kun je van het begin bekijken: klik erop en kies ⏮ Bekijken vanaf het begin. Aan het einde van het programma stopt het afspelen. Welke zenders een archief hebben, wordt eens per dag bij de provider opgevraagd.

## De gids doorzoeken
🔎 Gids doorzoeken (in ⋯ Meer, op de gidspagina van een zender of met Ctrl+G) vindt programma's op titel op al je zenders voor de komende dagen: typ een paar woorden, bijvoorbeeld een sport of de naam van een serie. Programma's die nu bezig zijn staan bovenaan, daarna de rest op begintijd. Op het startscherm doorzoekt de laatste regel van de zoekresultaten de gids op dezelfde woorden.
- Dubbelklik of klik met rechts op een programma voor het menu: ▶ Kijken (als het nu bezig is), opnemen, alle afleveringen opnemen of een herinnering.
- Verborgen en vergrendelde zenders worden weggelaten. Als meerdere versies van een zender (HD, 4K…) hetzelfde programma hebben, staat er één, een favoriet eerst.

## Herinneringen
🔔 Herinner me 5 minuten voor het begint, in het menu van een programma dat nog moet komen (in de gids of de zoekfunctie), geeft 5 minuten voor het begin een melding met ▶ Kijken om naar de zender te gaan. Met het venster gesloten naar het systeemvak is het een Windows-melding. Programma's met een herinnering tonen 🔔 in de gids en de zoekfunctie; 🔕 Herinnering annuleren haalt ze weg.

## Over de gidsgegevens
De gids combineert meerdere bronnen: de eigen gids van je provider, een online gids en de open-epg.com-gidsen van je gekozen landen (België, Nederland, het VK en de VS). De eerste twee worden bij het starten gehaald en elke 6 uur vernieuwd; de open-epg-gidsen worden hoogstens één keer per dag gehaald en bewaard in de map EPG van je gegevensmap. Samen dekken ze de gewone tv-zenders van de meeste landen; betaal-evenementen, 24/7-filmlussen en radio hebben meestal geen gegevens en tonen dus geen programma's. In Instellingen kun je een ander online bestand of adres opgeven.
"""),
    ("recordings", "Opnemen en de opnames", """
## Nu opnemen
⏺ Opnemen in de onderste balk neemt de spelende livezender op de achtergrond op, zonder venster, terwijl je verder kijkt. De knop wordt ⏹ Opname stoppen met de lopende tijd; klik erop om te stoppen. Je kunt intussen naar een andere zender of naar het startscherm gaan: de opname loopt tot je ze stopt (uiterlijk na 6 uur), ook als het venster naar het systeemvak gesloten is. De app afsluiten stopt ze. Valt de stream weg, dan start de opname vanzelf opnieuw, zoals een geplande. Het programma dat nu loopt (uit de gids) geeft het bestand zijn naam.

## Een opname plannen
PLANNING op het startscherm, of ⋯ Meer → Opname plannen:
- Zender: typ een paar letters en kies de zender uit de lijst (▾ toont alles).
- Datum: klik op het veld of op 📅 voor een kalender. Tijd: 24-uursnotatie, ingevuld met de volgende 5 minuten.
- Duur in minuten, en "Dagelijks herhalen" als je het elke dag wilt. Klik daarna op Opname toevoegen.
De lijst toont de geplande opnames; "● neemt op" markeert een lopende en "(voorbij)" een afgelopen opname. Dubbelklik op een regel, of selecteer hem en klik op Selectie verwijderen, om hem te verwijderen.

Geplande opnames gebeuren alleen zolang de app draait. Zet de achtergrondmodus aan in Instellingen, zodat de app na het sluiten van het venster in het systeemvak blijft. Valt de stream weg tijdens een opname, dan start de opname vanzelf opnieuw en worden de delen tot één bestand samengevoegd.

## De opnames
OPNAMES op het startscherm, of ⋯ Meer → Opnames, toont de opnames met programma, zender, datum en grootte, plus de vrije schijfruimte.
Enter of ▶ Afspelen :: de gekozen opname afspelen
F2 :: hernoemen (alleen de titel; zender en datum blijven)
Delete :: naar de prullenbak verplaatsen
De bestanden staan in de map Recordings van je gegevensmap. Een opname die nog geschreven wordt, kan niet hernoemd of verwijderd worden.
"""),
    ("downloads", "Downloads", """
## Downloaden
Bewaar een kopie van een film of aflevering op deze pc, om te kijken zonder bufferen, zonder internet of als de provider problemen heeft:
- Pagina van een film: ⬇ Downloaden.
- Pagina van een serie: ⬇ Seizoen downloaden, of rechtsklik op een aflevering → Aflevering downloaden / Seizoen downloaden / Alle afleveringen downloaden.
- Rechtsklik op een poster → Downloaden.
Downloads lopen één voor één op de achtergrond, ook op het startscherm en in het systeemvak. De knop toont de voortgang; gedownloade titels krijgen een ⬇ in de lijst, op de poster en bij de aflevering.

## De pagina Downloads
DOWNLOADS op het startscherm of ⋯ Meer → Downloads toont de wachtrij met voortgang, snelheid en resterende tijd. ⏸ Pauze / ▶ Hervatten en ✕ Annuleren werken per download; klare downloads hebben ▶ Afspelen en 🗑 Verwijderen (naar de prullenbak). 📂 Map openen toont de bestanden in Verkenner.

## Downloadopties
Bovenaan de pagina Downloads:
- De volgende aflevering automatisch downloaden: als je een aflevering uitkijkt (tot het einde, of gestopt tijdens de aftiteling), wordt de volgende gedownload, zodat ze klaarstaat.
- Alleen 's nachts downloaden: downloads wachten tot 01:00 en stoppen om 07:00, en gaan de volgende nacht verder.
- Na het bekijken van een download: Bewaren, Vragen (na het einde van een gedownloade film of aflevering wordt gevraagd of ze weg mag; met een volgende aflevering 🗑 Verwijderen en verder) of automatisch Verwijderen (naar de Prullenbak).
De categorie Gedownload bij Films en Series toont wat op deze pc staat, het nieuwste eerst, om zonder internet te kijken.

## Goed om te weten
- Een onderbroken download (app gesloten, verbinding weg, gepauzeerd) gaat verder waar hij stopte.
- Laat je abonnement maar één verbinding tegelijk toe, dan wacht een download terwijl je iets van de provider bekijkt of een geplande opname loopt, en gaat daarna verder. Een gedownloade titel bekijken gebruikt de verbinding niet.
- Een download start alleen als er minstens 1 GB vrij blijft op de schijf.
- De bestanden komen in Downloads\\Movies en Downloads\\Series\\<serie> in je gegevensmap. Een gedownloade titel speelt af vanaf dat bestand; waar je stopte en de bekeken-markeringen werken zoals gewoonlijk.
- Kijk de voorwaarden van je provider na: sommige staan downloaden niet toe.
"""),
    ("ipad", "Kijken op een iPad of ander apparaat", """
## De video delen
⋯ Meer → Delen met iPad / apparaat stuurt wat op de pc speelt naar een apparaat in je thuisnetwerk. De pagina toont het adres en een QR-code.
- Installeer op de iPad VLC for iOS. Scan de QR-code met de camera, of kies in VLC Netwerk → Netwerkstream openen en typ het adres.
- Delen blijft aan als je van zender wisselt; de iPad volgt binnen een paar seconden.
- De provider ziet één verbinding, en je login blijft op de pc.
- De eerste keer vraagt Windows of Python / GloPaSaSe verbindingen mag aannemen: sta het toe voor privénetwerken.
Delen starten of stoppen herstart de video even; een film gaat verder waar hij was.

## De afstandsbediening
Terwijl je deelt, toont de pagina ook een tweede adres met QR-code: een afstandsbediening die in Safari op de iPad opent. Ze heeft afspelen/pauze, 10 seconden terug en vooruit, een voortgangsbalk, het volume van de pc en dempen, en bij live-tv zender op/neer, de vorige zender en je favorieten. Bewaar ze als bladwijzer; het adres blijft hetzelfde.
Het zoekvak doorzoekt livezenders, films en series tegelijk: tik op een resultaat en het start op de pc (een film waar je gebleven was, een serie met de aflevering die je aan het kijken was of de volgende). Daaronder toont Verder kijken wat je halverwege stopte, om met één tik verder te gaan.

## Als de iPad "Playback Failed!" toont
iOS moet VLC het lokale netwerk laten gebruiken: open op de iPad Instellingen → Privacy en beveiliging → Lokaal netwerk en zet VLC aan. Kijk ook na of de iPad en de pc op hetzelfde netwerk zitten.
"""),
    ("settings", "Instellingen", """
## Provider en afspeellijsten
- Providerlogin…: de server, gebruikersnaam en het wachtwoord, of de M3U-link. Een gewijzigde login maakt de lijsten opnieuw.
- De abonnementsregel toont tot wanneer je abonnement loopt.
- Afspeellijst en EPG: een eigen adres of bestand voor de lijst of de gids; Afspeellijst & EPG nu laden laadt ze.
- Buffer: hoeveel de speler buffert (in milliseconden). Lager geeft minder vertraging; zet hem hoger als streams haperen. 800 wordt aanbevolen.
- Landen in de afspeellijsten → Landen kiezen…: welke landen met hun zenders, films en series in de lijsten staan.

## Audio en ondertitels
- Voorkeurstaal audio (standaard Engels): het audiospoor in die taal speelt als de video er een heeft; "Zoals de stream ze stuurt" laat de keuze aan de stream.
- Ondertitels (standaard Engels): ondertitels in die taal worden getoond als de video ze heeft; Uit toont er geen.
- Ondertitelgrootte: Extra klein, Klein, Normaal, Groot of Extra groot. Wijzigen opent het venster opnieuw (een spelende video stopt; zijn positie blijft bewaard, ▶ Verder gaat daar verder). Ze geldt voor ondertitels die als tekst binnenkomen, zoals bij de meeste films en series; ondertitels die als beeld binnenkomen, zoals bij sommige livezenders, houden hun grootte.
- Ondertitels alleen tonen als de audio in een andere taal is: geen Engelse ondertitels bij een Engelse film, wel bij een film in een andere taal.
- Gelijk volume tussen zenders (standaard aan): luide zenders gaan zachter en zachte iets luider, zodat je niet schrikt bij het zappen. De speler meet elke zender tijdens het afspelen (de eerste seconden van een nieuwe zender passen snel aan), verandert daarna langzaam zodat een stille scène niet wordt opgepompt, en onthoudt het niveau van elke livezender voor de volgende keer. Je volume-instelling blijft gelijk; het werkt meteen.
De meeste films en series geven de taal van hun sporen aan; livezenders zelden. Een spoor zonder taal speelt zoals de stream het stuurt. De keuze geldt vanaf de volgende video; ⋯ Meer → Audiospoor en Ondertitels wisselen nog steeds met de hand.

## Uiterlijk
- Knoppen onderaan: pictogrammen + tekst, alleen pictogrammen of alleen tekst.
- Taal: English, Deutsch, Español, Nederlands.
- Thema: Donker, Licht, Middernacht (echt zwart) of Bioscoop (warm bruin).
Een andere taal of een ander thema opent het venster opnieuw, met Instellingen open.

## Achtergrond
- Na sluiten in het systeemvak blijven draaien: het venster sluiten laat de app in het systeemvak (rechtsonder in de taakbalk), zodat geplande opnames en downloads doorgaan. Het menu van het pictogram heeft Openen, de radio (zie Radio), Map met opnames en Afsluiten.
- Met Windows starten: start de app in het systeemvak als je aanmeldt (zet ook het systeemvak aan).

## Kinderslot
Instellingen → Kinderslot → Pincode instellen… (4 tot 8 cijfers), dan Categorieën kiezen… en vink de live-, film- en seriecategorieën aan die de pincode vragen. Hun categorieën krijgen 🔒 in de lijst; hun zenders, films en series verschijnen niet meer in Alle, Favorieten, Mijn lijst, de zoekresultaten, Verder kijken of op de afstandsbediening, en openen of afspelen vraagt de pincode.
Eén juiste pincode ontgrendelt alles (🔓) tot je naar 🏠 Home gaat of het programma sluit. Na vijf foute pogingen wacht je 30 seconden. Categorieën of pincode wijzigen, of Uitschakelen, vraagt ook de pincode. Opnames die al gemaakt zijn, zijn niet vergrendeld.

## Back-up en herstellen
Instellingen → Back-up en herstellen → Back-up opslaan… schrijft je live-favorieten, Mijn lijst, kijkgeschiedenis, geplande en serie-opnames, gekozen landen en instellingen naar één bestand (GloPaSaSe-backup-<datum>.json; standaard in Documenten). Bewaar het op een usb-stick of in de cloud.
Op een nieuwe pc of na een herinstallatie: installeer GloPaSaSe, vul de providerlogin in, dan Back-up terugzetten… en kies het bestand. Het vervangt die gegevens, nadat wat er was in de map Backups is bewaard, en opent het programma opnieuw. Zijn de landen anders, dan worden de afspeellijsten opnieuw gedownload (ongeveer 5 minuten).
De providerlogin zit niet in de back-up, net als streamadressen (die bevatten de login), downloads en opnames.

## Updates
Eén keer per dag kijkt het programma op GitHub of er een nieuwere versie is. Dan toont het startscherm onderaan "⬆ Versie x beschikbaar"; klik erop om te zien wat er nieuw is en kies Nu installeren (de setup wordt gedownload en gestart; die sluit het programma en houdt je gegevens), Later of Deze versie overslaan. Onder Instellingen → Updates staan de schakelaar voor de dagelijkse controle en Nu controleren.

## Foutenlogboek
📄 Foutenlogboek opent de map met errors.log. Het is leeg als er niets misging. Je login is erin afgeschermd, dus je kunt het sturen naar iemand die je helpt.
"""),
    ("keys", "Toetsenbord en muis", """
## Afspelen
Spatiebalk :: pauze / afspelen
← / → :: 10 seconden terug / vooruit (films en afleveringen)
↑ / ↓ :: volume hoger / lager
Esc :: de bovenste pagina of vraag sluiten; volledig scherm verlaten
F1 :: deze help, bij het onderdeel van wat op het scherm staat
Ctrl+G :: de programmagids doorzoeken

## Live-tv
Page Down / Page Up :: volgende / vorige zender
Ctrl+↓ / Ctrl+↑ :: volgende / vorige zender
Backspace :: vorige zender

## Muis
Klik op livebeeld :: zenderbalk tonen
Klik op een film of aflevering :: afspeelbalk tonen
Dubbelklik op het beeld :: volledig scherm aan / uit
Klik op de minivideo :: pagina's sluiten, terug naar groot
Rechtsklik op een poster of aflevering :: markeringen, Mijn lijst, downloaden

## Lijsten en pagina's
Dubbelklik op een livezender :: afspelen
Klik op een film of serie :: de pagina ervan openen
Enter :: het gemarkeerde antwoord van een vraag kiezen; de gekozen opname afspelen
F2 / Delete :: een opname hernoemen / verwijderen (bij de opnames)
"""),
    ("trouble", "Problemen oplossen", """
## Een zender start niet of valt steeds weg
De speler maakt zelf opnieuw verbinding. Lukt het blijvend niet, dan ligt de zender misschien plat bij de provider: probeer een andere. Een hogere Buffer in Instellingen helpt tegen haperen.

## Geen zenders, films of series
Kijk de Providerlogin in Instellingen na, en of er minstens één land gekozen is. Na een wijziging duurt het maken van de lijsten ongeveer 5 minuten.

## Geen programmagids voor een zender
De gids dekt de gewone tv-zenders; betaal-evenementen, 24/7-zenders en radio hebben meestal geen gegevens. Dat is geen fout.

## "Playback Failed!" op de iPad
Zet Lokaal netwerk aan voor VLC op de iPad (Instellingen → Privacy en beveiliging → Lokaal netwerk), en sta het programma toe als de Windows-firewall het vraagt.

## Een geplande opname is niet gebeurd
De app moet op dat moment draaien: zet "Na sluiten in het systeemvak blijven draaien" aan in Instellingen. Kijk de geplande tijd na in de opnameplanner (24-uursnotatie).

## VLC
De speler heeft VLC media player (64-bit) nodig, geïnstalleerd van videolan.org.

## Iets anders
Instellingen → 📄 Foutenlogboek toont wat er misging; de login erin is afgeschermd.
"""),
]
