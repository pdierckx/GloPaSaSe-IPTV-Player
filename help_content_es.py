"""Spanish manual (see help_content.py for the markup)."""

ES = [
    ("start", "Primeros pasos", """
GloPaSaSe IPTV-Player reproduce los canales en directo, películas y series de tu suscripción IPTV. Todo ocurre en una sola ventana: la pantalla de inicio, el reproductor y páginas como Ajustes o esta ayuda.

## La primera vez
- En el primer inicio, una página de bienvenida pide el acceso de tu proveedor: el servidor, el usuario y la contraseña, o el enlace M3U que te dieron. Comprobar y continuar pregunta al proveedor si es correcto; después se guarda cifrado en el Administrador de credenciales de Windows, solo para tu cuenta de Windows. Los botones de idioma de arriba cambian el idioma de la interfaz.
- Luego marca los países cuyos canales, películas y series quieres (los de tu idioma ya están marcados) y haz clic en Crear mis listas. Descargar y ordenar tarda unos 5 minutos; la página muestra el progreso y puedes cerrarla mientras tanto. Más tarde omite la bienvenida; vuelve en el siguiente inicio. Ajustes → Inicio de sesión del proveedor… y Elegir países… cambian ambos después.
- Después, las listas se actualizan solas: los canales en directo cada semana, las películas y series cada día.

## La pantalla de inicio
- EN DIRECTO, PELÍCULAS y SERIES abren el reproductor en esa sección.
- FAVORITOS abre tus canales favoritos, GRABACIONES tus programas grabados, DESCARGAS tus películas y episodios descargados, PROGRAMAR las grabaciones programadas.
- El cuadro de búsqueda busca a la vez en canales, películas y series. Escribe unas letras de un nombre; con ↓ entras en los resultados, Intro o un doble clic abre uno, Esc vuelve atrás.
- Abajo: hasta cuándo dura tu suscripción, la versión y el reloj.
- Salir cierra la ventana. Si el modo en segundo plano está activado (ver Ajustes), la aplicación sigue en la bandeja para que se hagan las grabaciones programadas.

## Páginas y el vídeo pequeño
Ajustes, la guía de programas, el programador, las descargas y esta ayuda se abren como páginas sobre el reproductor. ← Atrás o Esc cierra una página. Si se está reproduciendo un vídeo, sigue en una imagen pequeña abajo a la derecha; haz clic en ella para cerrar las páginas y verlo de nuevo en grande.

🏠 Inicio (arriba a la izquierda en el reproductor) detiene lo que se reproduce, recuerda dónde ibas en una película o episodio y vuelve a la pantalla de inicio.
"""),
    ("live", "TV en directo", """
## Elegir un canal
A la izquierda están las categorías (Todo, Favoritos y luego los grupos del proveedor), al lado los canales de la categoría elegida. Haz doble clic en un canal para verlo. El campo de búsqueda encima de las listas filtra los canales mientras escribes.

## Cambiar de canal (zapping)
Av Pág / Re Pág :: canal siguiente / anterior de la categoría mostrada
Ctrl+↓ / Ctrl+↑ :: lo mismo, para teclados sin teclas de página
Retroceso :: volver al canal anterior (pulsa otra vez para volver)

Si cambias rápido, el canal solo empieza cuando dejas de pulsar un momento. Un rótulo arriba a la izquierda muestra el número, el nombre y qué se emite ahora y después; aparece al empezar un canal y otra vez al hacer clic en la imagen.

## Favoritos
⭐ Favorito en la barra inferior añade el canal que se ve a Favoritos, o lo quita. Favoritos es una categoría de la lista y un mosaico de la pantalla de inicio.

## Radio
📻 Radio (una tesela en la pantalla de inicio y un botón arriba) muestra las emisoras de radio de tu lista por categorías, como Directo; Directo muestra entonces solo canales de televisión. El zapping, los favoritos, la grabación, la guía y el mando funcionan igual. La mayoría de las emisoras solo envían sonido: el área de vídeo muestra entonces el logotipo y el nombre de la emisora. Una emisora cuenta como radio cuando el proveedor la marca como radio, el nombre de su categoría contiene RADIO o su nombre contiene RADIO, FM o QMUSIC.

Radio en segundo plano: con «Seguir en la bandeja al cerrar» activado (Ajustes), una emisora que suena al cerrar la ventana sigue sonando. Haz clic derecho en el icono de la bandeja para ⏹ Detener la radio, ▶ Reproducir la radio (la última emisora) y Radios favoritas (tus emisoras favoritas). 🏠 Inicio deja sonar una emisora de radio: la pantalla de inicio la muestra con ⏹ Detener, y Salir o ✕ allí también la pasan a la bandeja. Al abrir la ventana, la emisora sigue allí. Con una suscripción de una conexión, una grabación programada detiene la radio, porque necesita la conexión; las descargas esperan mientras suena la radio.

## Gestión de canales
Haz clic derecho en un canal de Directo o Radio, o en una categoría, para estas opciones. Lo oculto desaparece de las listas, de Todo y del zapping; la búsqueda lo sigue encontrando.
- Ocultar este canal, u ocultar toda su categoría.
- Añadir a tus favoritos o quitar de ellos.
- En Favoritos: subir un favorito, bajarlo o moverlo al principio. Los números delante son su posición.
- Escribe el número de un favorito (1, 2, 12…) para cambiar a él, como con un mando de TV.
- Ajustes → Gestión de canales → Mostrar ocultos… lista todo lo oculto, con Mostrar de nuevo.

## Cuando se corta una emisión
Si una emisión en directo se corta, el reproductor vuelve a conectar solo: lo intenta tras 2, 4, 8, 15 y 30 segundos, luego cada 30 segundos, con una cuenta atrás en el rótulo y en la barra inferior. Cuando vuelve la imagen aparece «✓ Reconectado». Elegir otro canal o Detener lo cancela.

## Temporizador de apagado
🌙 Temporizador de apagado en ⋯ Más detiene la reproducción tras 15, 30, 45, 60, 90 o 120 minutos, o al final del programa (en directo, si la guía lo conoce) o de la película o el episodio. Un minuto antes, un mensaje ofrece +15 minutos, Detener ahora o Desactivar; luego el sonido se apaga poco a poco y vuelve la pantalla de inicio (la posición de una película se guarda). El menú muestra cuándo se detiene y Desactivar lo cancela. El temporizador termina al cerrar el programa.

## La barra inferior
- ⏹ Detener para el vídeo.
- 🎛 Controles abre un pequeño panel con retroceder, pausa, avanzar y detener.
- ⭐ Favorito: canal favorito (en directo) o Mi lista (película o serie).
- ⏺ Grabar graba el canal ahora, en segundo plano; el botón muestra entonces ⏹ Detener grabación con el tiempo, haz clic en él para parar.
- 📅 EPG muestra la guía de programas del canal.
- ⛶ Pantalla completa; Esc o un doble clic en la imagen la cierra.
- ⋯ Más: la EPG gráfica, programar grabación, grabaciones, descargas, subtítulos, pista de audio, copiar la dirección del stream y compartir con un iPad.

El texto junto a los botones muestra el canal y el tamaño de la imagen (por ejemplo 1920×1080 FHD). Ajustes → Botones de la barra inferior elige iconos con texto, solo iconos o solo texto.
"""),
    ("movies", "Películas y series", """
## Explorar
En Películas y Series la zona de vídeo muestra carteles, 48 por página (◀ Anterior / Siguiente ▶). Las categorías de la izquierda funcionan como en directo; «Mi lista» guarda lo que apartaste para más tarde. Un clic en un cartel, o en un nombre de la lista, abre su página.

## La página de una película
- ▶ Reproducir, o ▶ Continuar (tiempo) si la dejaste a medias; ⟲ Desde el principio la pone desde el inicio.
- 🎬 Tráiler abre el tráiler en YouTube en tu navegador.
- ☆ Añadir a mi lista / ★ En mi lista.
- ✓ Marcar como visto / Marcar como no visto.
- ⬇ Descargar guarda una copia en este PC (ver Descargas).
La página muestra también el año, género, valoración, duración, tamaño de imagen, director, reparto y argumento, obtenidos de tu proveedor.

## La página de una serie
Elige una temporada con los botones de arriba y haz clic en un episodio para verlo. Si dejaste un episodio a medias, se te pregunta si quieres continuar o empezar desde el principio. Con clic derecho en un episodio lo marcas (o toda la temporada) como visto o no visto, o lo descargas. ⬇ Descargar temporada descarga todos los episodios de la temporada mostrada.

## Mientras ves
Haz clic en la imagen para ver la barra de reproducción: ⏪ 10 s atrás, ⏸ pausa, 10 s ⏩ adelante, pantalla completa, 🔊 Audio y 💬 Subtítulos (un menú con las pistas del vídeo; en gris si no hay nada que elegir) y una barra de progreso que puedes arrastrar. Se oculta tras 4 segundos. ← y → también saltan 10 segundos y la barra espaciadora pausa.

Al final de un episodio, una cuenta atrás de 10 segundos ofrece el siguiente (también entre temporadas). Detener vuelve a la página de la película o serie.

## Seguir viendo
La pantalla de inicio muestra, debajo de los botones, las últimas películas y episodios que dejaste a medias, los más recientes primero, con el tiempo que falta y una barra de progreso; de una serie solo el último episodio. Cuando termina un episodio, ahí se ofrece el siguiente como «Siguiente episodio». Haz clic en una tarjeta para seguir donde lo dejaste (debajo se abre su página). ✕ o un clic derecho quita una tarjeta; la posición se guarda y vuelve a aparecer cuando lo veas otra vez.

## Marcas de visto
✓ significa visto, ◐ empezado. Aparecen delante de los nombres de la lista, en los carteles (un ✓ verde o una franja de progreso) y en los episodios. Una película se recuerda a partir de 1 minuto; si queda menos del 5 %, cuenta como vista. Con clic derecho en un cartel cambias las marcas, Mi lista o la descargas.
"""),
    ("guide", "Guía de programas", """
## La guía de un canal
📅 EPG en la barra inferior muestra lo que emite el canal en directo actual (o elegido) hoy y los próximos días, con el programa actual marcado.

## La guía gráfica
⋯ Más → EPG gráfica muestra muchos canales a la vez en una línea de tiempo, con una línea en la hora actual.

## Grabar desde la guía
Haz clic en un programa en cualquiera de las dos guías y elige ⏺ Grabar. La grabación empieza 2 minutos antes y termina 5 minutos después de las horas indicadas, para que un programa que empieza algo antes o termina tarde quede completo. Los programas programados llevan ⏺ (o un borde rojo en la guía gráfica). Haz clic otra vez para cancelar. Un programa que se emite ahora se graba desde ahora.

## Grabar una serie
Haz clic en un programa de la guía y elige ⏺⏺ Grabar todos los episodios: se graba cada emisión con ese título en ese canal, ahora y en el futuro, en cuanto la guía la muestra (la guía abarca unos 2 o 3 días y se actualiza cada 6 horas). Los episodios seguidos se convierten en una sola grabación. Aparecen marcados con ⏺ en la guía, y la página de programación muestra la serie como «Todos los episodios» con su próxima emisión. Para parar, haz clic en un episodio y elige ✕ Dejar de grabar todos los episodios, o bórrala en la programación. Como las demás grabaciones programadas, solo funciona mientras la aplicación está abierta (en la bandeja basta).

## TV a la carta (volver a ver)
Unos 450 canales (sobre todo de UK, US, NL y BE) guardan los últimos 1 a 3 días. En la guía de esos canales (📅 EPG) los programas pasados aparecen encima de los de hoy, marcados con ▶. Haz clic en uno y elige ▶ Ver: se reproduce como una película, con pausa, 10 s atrás/adelante y la barra de progreso para saltar. Un programa que se emite ahora se puede ver desde el principio: haz clic en él y elige ⏮ Ver desde el principio. Al final del programa la reproducción se detiene. Qué canales tienen archivo se consulta al proveedor una vez al día.

## Buscar en la guía
🔎 Buscar en la guía (en ⋯ Más, en la página de guía de un canal o con Ctrl+G) encuentra programas por título en todos tus canales para los próximos días: escribe unas palabras, por ejemplo un deporte o el nombre de una serie. Primero salen los programas en emisión, luego el resto por hora de inicio. En la pantalla de inicio, la última línea de los resultados busca las mismas palabras en la guía.
- Doble clic o clic derecho en un programa abre su menú: ▶ Ver (si está en emisión), grabarlo, grabar todos los episodios o un recordatorio.
- Los canales ocultos y bloqueados no aparecen. Si varias versiones de un canal (HD, 4K…) emiten el mismo programa, se muestra una, primero un favorito.

## Recordatorios
🔔 Recordármelo 5 minutos antes de empezar, en el menú de un programa que aún no ha empezado (en la guía o en la búsqueda), muestra un mensaje 5 minutos antes con ▶ Ver para cambiar al canal. Con la ventana cerrada en la bandeja es una notificación de Windows. Los programas con recordatorio muestran 🔔 en la guía y en la búsqueda; 🔕 Quitar el recordatorio lo elimina.

## Sobre los datos de la guía
La guía combina varias fuentes: la guía propia de tu proveedor, una guía en línea y las guías de open-epg.com de los países elegidos (Bélgica, Países Bajos, Reino Unido y Estados Unidos). Las dos primeras se descargan al iniciar la aplicación y se actualizan cada 6 horas; las de open-epg se descargan como mucho una vez al día y se guardan en la carpeta EPG de tu carpeta de datos. Juntas cubren los canales de televisión normales de la mayoría de los países; los canales de eventos de pago, los bucles de películas 24/7 y la radio no suelen tener datos, así que no muestran programas. En Ajustes puedes indicar otro archivo o dirección en línea.
"""),
    ("recordings", "Grabar y las grabaciones", """
## Grabar ahora
⏺ Grabar en la barra inferior graba el canal en directo en segundo plano, sin ventana, mientras sigues viendo. El botón pasa a ⏹ Detener grabación con el tiempo transcurrido; haz clic en él para parar. Mientras tanto puedes cambiar de canal o volver a la pantalla de inicio: la grabación sigue hasta que la detengas (como mucho 6 horas), también con la ventana cerrada en la bandeja. Salir de la aplicación la detiene. Si se corta la emisión, la grabación vuelve a empezar sola, como una programada. El programa que se emite (según la guía) da nombre al archivo.

## Programar una grabación
PROGRAMAR en la pantalla de inicio, o ⋯ Más → Programar grabación:
- Canal: escribe unas letras y elige el canal de la lista (▾ muestra todos).
- Fecha: haz clic en el campo o en 📅 para ver un calendario. Hora: formato de 24 horas, rellenada con los próximos 5 minutos.
- Duración en minutos, y «Repetir a diario» si lo quieres cada día. Después haz clic en Añadir grabación.
La lista muestra las grabaciones previstas; «● grabando» marca la que está en curso y «(pasado)» una que ya terminó. Haz doble clic en una entrada, o selecciónala y haz clic en Eliminar selección, para borrarla.

Las grabaciones programadas solo se hacen mientras la aplicación está abierta. Activa el modo en segundo plano en Ajustes para que la aplicación siga en la bandeja al cerrar la ventana. Si la emisión se corta durante una grabación, la grabación vuelve a empezar sola y une las partes en un solo archivo.

## Las grabaciones
GRABACIONES en la pantalla de inicio, o ⋯ Más → Grabaciones, lista las grabaciones con programa, canal, fecha y tamaño, además del espacio libre en disco.
Intro o ▶ Reproducir :: reproducir la grabación elegida
F2 :: cambiarle el nombre (solo el título; el canal y la fecha se mantienen)
Supr :: moverla a la papelera de reciclaje
Los archivos están en la carpeta Recordings de tu carpeta de datos. Una grabación que todavía se está escribiendo no se puede renombrar ni borrar.
"""),
    ("downloads", "Descargas", """
## Descargar
Guarda una copia de una película o episodio en este PC para verlo sin esperas, sin internet o cuando el proveedor tenga problemas:
- Página de una película: ⬇ Descargar.
- Página de una serie: ⬇ Descargar temporada, o clic derecho en un episodio → Descargar episodio / Descargar temporada / Descargar todos los episodios.
- Clic derecho en un cartel → Descargar.
Las descargas se hacen de una en una en segundo plano, también en la pantalla de inicio y en la bandeja. El botón muestra el progreso; lo descargado lleva una marca ⬇ en la lista, en el cartel y en el episodio.

## La página Descargas
DESCARGAS en la pantalla de inicio o ⋯ Más → Descargas muestra la cola con progreso, velocidad y tiempo restante. ⏸ Pausa / ▶ Reanudar y ✕ Cancelar funcionan por descarga; las terminadas tienen ▶ Reproducir y 🗑 Eliminar (a la papelera). 📂 Abrir carpeta muestra los archivos en el Explorador.

## Opciones de descarga
Arriba en la página Descargas:
- Descargar automáticamente el siguiente episodio: cuando terminas un episodio (hasta el final, o parado en los créditos), se descarga el siguiente para que esté listo.
- Descargar solo de noche: las descargas esperan hasta la 01:00 y paran a las 07:00; siguen la noche siguiente.
- Después de ver una descarga: Conservar, Preguntar (al terminar una película o un episodio descargado se te pregunta si borrarlo; con un siguiente episodio, 🗑 Borrar y seguir) o Borrar automáticamente (a la Papelera).
La categoría Descargado en Películas y Series muestra lo que está en este PC, lo más reciente primero, para verlo sin internet.

## Conviene saber
- Una descarga interrumpida (aplicación cerrada, conexión perdida, en pausa) continúa donde se quedó.
- Si tu suscripción solo permite una conexión a la vez, la descarga espera mientras ves algo del proveedor o mientras se hace una grabación programada, y luego continúa. Ver algo descargado no usa la conexión.
- Una descarga solo empieza si quedan al menos 1 GB libres en el disco.
- Los archivos van a Downloads\\Movies y Downloads\\Series\\<serie> en tu carpeta de datos. Lo descargado se reproduce desde ese archivo; dónde lo dejaste y las marcas de visto funcionan igual.
- Revisa las condiciones de tu proveedor: algunos no permiten descargar.
"""),
    ("ipad", "Ver en un iPad u otro dispositivo", """
## Compartir el vídeo
⋯ Más → Compartir con iPad / dispositivo envía lo que se ve en el PC a un dispositivo de tu red doméstica. La página muestra la dirección y un código QR.
- En el iPad, instala VLC for iOS. Escanea el código QR con la cámara, o en VLC elige Red → Abrir stream de red y escribe la dirección.
- Al cambiar de canal se sigue compartiendo; el iPad lo sigue en unos segundos.
- El proveedor ve una sola conexión y tus datos de acceso se quedan en el PC.
- La primera vez Windows pregunta si Python / GloPaSaSe puede aceptar conexiones: permítelo para redes privadas.
Empezar o dejar de compartir reinicia el vídeo un momento; una película sigue donde estaba.

## El mando a distancia
Mientras compartes, la página muestra también una segunda dirección con código QR: un mando a distancia que se abre en Safari en el iPad. Tiene reproducir/pausa, 10 segundos atrás y adelante, una barra de progreso, el volumen del PC y silencio, y en directo canal arriba/abajo, el canal anterior y tus favoritos. Guárdalo como marcador; la dirección no cambia.
Su cuadro de búsqueda busca a la vez canales en directo, películas y series: toca un resultado y empieza en el PC (una película donde la dejaste, una serie con el episodio que estabas viendo o el siguiente). Debajo, Seguir viendo muestra lo que dejaste a medias, para retomarlo con un toque.

## Si el iPad muestra «Playback Failed!»
iOS tiene que permitir a VLC usar la red local: en el iPad abre Ajustes → Privacidad y seguridad → Red local y activa VLC. Comprueba también que el iPad y el PC están en la misma red.
"""),
    ("settings", "Ajustes", """
## Proveedor y listas
- Inicio de sesión del proveedor…: el servidor, el usuario y la contraseña, o el enlace M3U. Si cambian, las listas se vuelven a crear.
- La línea de la suscripción muestra hasta cuándo dura.
- Lista y EPG: una dirección o archivo propio para la lista o la guía; Cargar lista y EPG ahora los carga.
- Búfer: cuánto almacena el reproductor (en milisegundos). Menos da menos retraso; súbelo si la imagen se entrecorta. Se recomienda 800.
- Países en las listas → Elegir países…: qué países, con sus canales, películas y series, aparecen en las listas.

## Audio y subtítulos
- Idioma de audio preferido (por defecto inglés): suena la pista en ese idioma si el vídeo la tiene; «Como la envía la emisión» deja la elección a la emisión.
- Subtítulos (por defecto inglés): se muestran los subtítulos en ese idioma si el vídeo los tiene; Desactivados no muestra ninguno.
- Tamaño de subtítulos: Muy pequeño, Pequeño, Normal, Grande o Muy grande. Cambiarlo vuelve a abrir la ventana (un vídeo en curso se detiene; su posición se guarda y ▶ Continuar sigue desde ahí). Se aplica a los subtítulos que llegan como texto, como en la mayoría de películas y series; los que llegan como imágenes, como en algunos canales en directo, mantienen su tamaño.
- Mostrar subtítulos solo cuando el audio está en otro idioma: sin subtítulos en inglés en una película en inglés, pero sí en una película en otro idioma.
- Volumen uniforme entre canales (activado por defecto): los canales fuertes bajan y los suaves suben un poco, para que cambiar de canal no te sobresalte. El reproductor mide cada canal mientras suena (los primeros segundos de un canal nuevo se ajustan rápido), después cambia despacio para no subir una escena tranquila, y recuerda el nivel de cada canal en directo para la próxima vez. Tu volumen no cambia; se aplica al instante.
La mayoría de películas y series indican el idioma de sus pistas; los canales en directo pocas veces. Una pista sin idioma suena como la envía la emisión. La elección se aplica desde el siguiente vídeo; ⋯ Más → Pista de audio y Subtítulos siguen cambiando a mano.

## Aspecto
- Botones de la barra inferior: iconos + texto, solo iconos o solo texto.
- Idioma: English, Deutsch, Español, Nederlands.
- Tema: Oscuro, Claro, Medianoche (negro puro) o Cine (marrón cálido).
Al cambiar el idioma o el tema, la ventana se vuelve a abrir con Ajustes abierto.

## Segundo plano
- Seguir en la bandeja al cerrar: al cerrar la ventana la aplicación sigue en la bandeja (abajo a la derecha de la barra de tareas), para que continúen las grabaciones programadas y las descargas. El menú del icono tiene Abrir, la radio (ver Radio), Carpeta de grabaciones y Salir.
- Iniciar con Windows: inicia la aplicación en la bandeja al entrar en Windows (también activa la bandeja).

## Control parental
Ajustes → Control parental → Establecer PIN… (4 a 8 cifras), luego Elegir categorías… y marca las categorías de directo, películas y series que necesitan el PIN. Sus categorías llevan 🔒 en la lista; sus canales, películas y series ya no aparecen en Todos, Favoritos, Mi lista, la búsqueda, Seguir viendo ni en el mando, y abrir o reproducir uno pide el PIN.
Un PIN correcto lo desbloquea todo (🔓) hasta que vas a 🏠 Inicio o cierras el programa. Tras cinco intentos fallidos esperas 30 segundos. Cambiar las categorías o el PIN, o Desactivar, también pide el PIN. Las grabaciones ya hechas no se bloquean.

## Copia de seguridad y restauración
Ajustes → Copia de seguridad y restauración → Guardar copia… escribe tus favoritos en directo, Mi lista, el historial, las grabaciones programadas y de series, los países elegidos y los ajustes en un solo archivo (GloPaSaSe-backup-<fecha>.json; en Documentos por defecto). Guárdalo en una memoria USB o en la nube.
En un PC nuevo o tras reinstalar: instala GloPaSaSe, introduce el inicio de sesión del proveedor, luego Restaurar copia… y elige el archivo. Sustituye esos datos, tras guardar lo que había en la carpeta Backups, y vuelve a abrir el programa. Si los países son distintos, las listas se descargan de nuevo (unos 5 minutos).
El inicio de sesión del proveedor no está en la copia, ni las direcciones de las emisiones (contienen el inicio de sesión), las descargas o las grabaciones.

## Actualizaciones
Una vez al día el programa comprueba en GitHub si hay una versión más nueva. Si la hay, la pantalla de inicio muestra abajo «⬆ Versión x disponible»; haz clic para ver qué hay de nuevo y elige Instalar ahora (se descarga y arranca el instalador; cierra el programa y conserva tus datos), Más tarde u Omitir esta versión. En Ajustes → Actualizaciones están el interruptor de la comprobación diaria y Comprobar ahora.

## Registro de errores
📄 Registro de errores abre la carpeta con errors.log. Está vacío si nada falló. Tus datos de acceso aparecen ocultos, así que puedes enviarlo a quien te ayude.
"""),
    ("keys", "Teclado y ratón", """
## Reproducción
Barra espaciadora :: pausa / reproducir
← / → :: 10 segundos atrás / adelante (películas y episodios)
↑ / ↓ :: subir / bajar el volumen
Esc :: cerrar la página o pregunta de encima; salir de pantalla completa
F1 :: esta ayuda, en la sección de lo que hay en pantalla
Ctrl+G :: buscar en la guía de programas

## TV en directo
Av Pág / Re Pág :: canal siguiente / anterior
Ctrl+↓ / Ctrl+↑ :: canal siguiente / anterior
Retroceso :: canal anterior

## Ratón
Clic en la imagen en directo :: mostrar el rótulo del canal
Clic en una película o episodio :: mostrar la barra de reproducción
Doble clic en la imagen :: pantalla completa sí / no
Clic en el vídeo pequeño :: cerrar las páginas, volver a tamaño grande
Clic derecho en un cartel o episodio :: marcas, Mi lista, descargar

## Listas y páginas
Doble clic en un canal en directo :: verlo
Clic en una película o serie :: abrir su página
Intro :: elegir la respuesta resaltada de una pregunta; reproducir la grabación elegida
F2 / Supr :: renombrar / borrar una grabación (en las grabaciones)
"""),
    ("trouble", "Solución de problemas", """
## Un canal no empieza o se corta una y otra vez
El reproductor vuelve a conectar solo. Si sigue fallando, puede que el canal no funcione en el proveedor: prueba otro. Subir el Búfer en Ajustes ayuda si la imagen se entrecorta.

## No hay canales, películas ni series
Revisa el inicio de sesión del proveedor en Ajustes y que haya al menos un país elegido. Crear las listas tras un cambio tarda unos 5 minutos.

## No hay guía para un canal
La guía cubre los canales de televisión normales; los eventos de pago, los canales 24/7 y la radio no suelen tener datos. No es un fallo.

## «Playback Failed!» en el iPad
Activa Red local para VLC en el iPad (Ajustes → Privacidad y seguridad → Red local) y permite el programa cuando pregunte el firewall de Windows.

## Una grabación programada no se hizo
La aplicación tiene que estar abierta a esa hora: activa «Seguir en la bandeja al cerrar» en Ajustes. Comprueba la hora prevista en el programador (formato de 24 horas).

## VLC
El reproductor necesita VLC media player (64 bits), instalado desde videolan.org.

## Otra cosa
Ajustes → 📄 Registro de errores muestra qué falló; los datos de acceso aparecen ocultos.
"""),
]
