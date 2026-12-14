# Club Basket Stats

Plataforma de análisis estadístico, *scouting* y comunicación para clubes de baloncesto a partir de los datos públicos de la Federación Vasca de Baloncesto en [basketbasko.com](https://basketbasko.com) (configurada actualmente sobre el **Leioa SBT**, senior masculino).

## Competición

- **Liga:** Primera División Masculina del País Vasco — "1ª Mas-Liga Regular - Único" (14 equipos, 26 jornadas).
- **Ámbito:** autonómico (pendiente de confirmar con el entrenador).
- **Grupo:** <https://basketbasko.com/es/group/?id=2876&round=1>

## Objetivo

Averiguar qué métricas se pueden obtener de los datos públicos de cada partido y hasta qué punto son fiables para que el cuerpo técnico tome decisiones:

- **Básicas:** puntos, tiros de campo y libres, rebotes, asistencias, pérdidas, recuperaciones, faltas, valoración.
- **Avanzadas:** posesiones, ritmo, eficiencia ofensiva y defensiva, Four Factors, TS%, eFG%, porcentaje de uso.
- **De jugada a jugada:** quintetos en pista, +/- por jugador y por quinteto, rachas de anotación y mapa de tiros.

## Fuentes de datos

Cada partido publica un resumen por equipo y por cuartos, el box score por jugador, el mapa de tiros y el jugada a jugada con los cambios. La web obtiene esos datos en formato JSON de los servicios de Optimal Way Consulting (ficha del partido, jugada a jugada y estadísticas con las coordenadas de cada tiro).

Partido de ejemplo: [Leioa SBT 76-70 Easo Basket](https://basketbasko.com/es/match/?id=99138&tab=1).

## Limitaciones conocidas

- Los datos se anotan a mano en la mesa de anotación, así que puede haber errores.
- Se creía que los tapones no se registraban, pero en el primer partido revisado (99138) sí aparecen. Queda pendiente confirmarlo con más partidos.
- Parte de los rebotes, pérdidas y recuperaciones se anotan "de equipo", sin jugador: el total del equipo es mayor que la suma de sus jugadores.
- En los 14 partidos de las dos primeras jornadas de la liga no hay errores en los datos, solo 12 avisos de anotación (cambios sin anotar, faltas técnicas que no aparecen en el jugada a jugada).
- La muestra es pequeña (26 jornadas por temporada), por lo que muchas métricas tendrán mucha variabilidad.

## Puesta en marcha

Hace falta tener instalado [uv](https://docs.astral.sh/uv/). Para crear el entorno con todas las dependencias:

```bash
uv sync
```

Para comprobar que todo funciona:

```bash
uv run python -m pytest
```

## Descargar los partidos

Descarga las estadísticas y el jugada a jugada de todos los partidos ya jugados **de la liga** (para el scouting de rivales) en `data/raw/`, y los próximos partidos del Leioa SBT en `data/raw/upcoming.json`. Los partidos que ya están descargados no se vuelven a pedir, así que basta con ejecutarlo después de cada jornada:

```bash
uv run python -m leioa_stats.download
```

También admite otros grupos o equipos mediante `--group <id>`, `--team "<nombre>"` y `--raw-dir <ruta>` (y configuración multi-equipo opcional vía `club.json` en `club.py`).

## Validar los datos

Comprueba, partido a partido, si el jugada a jugada cuadra con el box score: marcador, totales de cada estadística, tapones, minutos, mapa de tiros y quintetos en pista. Cada incidencia se clasifica como **error** (los datos se contradicen), **aviso** (probable error de anotación en la mesa) o **info** (diferencia esperada, como los rebotes de equipo):

```bash
uv run python -m leioa_stats.validate
```

## Métricas básicas y de tiro

Muestra las métricas de la temporada del equipo (frente a sus rivales), de cada jugador y por zonas de tiro, y guarda las tablas en `data/processed/` (CSV):

```bash
uv run python -m leioa_stats.metrics
```

- **Tiro:** TC%, T2%, T3%, T1%, eFG% = (TCM + 0,5 × T3M) / TCA y TS% = PTS / (2 × (TCA + 0,44 × T1A)).
- **Producción:** medias por partido y por 40 minutos.
- **Zonas:** cerca del aro (< 3 m), media distancia, triple de esquina y triple frontal, calculadas a partir de las coordenadas del mapa de tiros.
- **Avanzadas** (estimaciones; fórmulas en `metrics/advanced.py`):
  - Posesiones = TCA + 0,44 × T1A - RO + PER, con la media de los dos equipos.
  - Ritmo = posesiones por 40 minutos.
  - Eficiencia ofensiva y defensiva = puntos anotados y recibidos por 100 posesiones.
  - Four Factors = eFG%, PER%, RO% y TL/TC, del equipo y de sus rivales.
  - % de uso de cada jugador.
- **Quintetos y +/-** (reconstruidos con el jugada a jugada; detalle en `metrics/lineups.py`): minutos, +/- y eficiencia de cada quinteto, y +/- y on/off de cada jugador (diferencia por 100 posesiones con él en pista y en el banquillo). El +/- coincide con el que calcula la federación.
- **Por cuartos** (`metrics/quarters.py`): puntos anotados y encajados, acierto de 2, de 3 y cerca del aro, pérdidas propias y forzadas, y faltas de cada cuarto. Sale del box score de cada cuarto, que suma lo mismo que el del partido.
- **Origen de los puntos** (estimación con el jugada a jugada; detalle en `metrics/origins.py`): puntos de 2ª oportunidad (tras rebote ofensivo), tras pérdida del rival y de contraataque (en los 8 segundos siguientes a un rebote defensivo o un robo), a favor y en contra, y puntos por rebote ofensivo.
- **Confianza** (`metrics/confidence.py`): cada conclusión dice cuánto se aleja de la media de la liga en errores estándar. Alta con 2 o más, media entre 1,5 y 2; por debajo no se muestra. Los porcentajes de tiro de los jugadores se encogen hacia la media de la liga (o hacia su historial, si hay temporadas pasadas descargadas) antes de aplicar los umbrales. Quintetos, parejas y on/off solo dan eficiencia con 100 posesiones o más.
- **Rotación y disponibilidad** (`metrics/rotation.py`): minutos de cada jugador por jornada, mapa de en qué minutos juega cada uno, titulares y quién cierra los partidos.
- **Balón y pase** (`metrics/turnovers.py`, `metrics/assists.py`, `metrics/fouls.py`): pérdidas con robo, por falta en ataque y otras; conexiones de pase y % de canastas asistidas; problemas de faltas por jugador y minutos en bonus por cuarto.
- **Ajuste por rival y pista, forma y pronóstico** (`metrics/adjusted.py`): neto ajustado por la calidad de los rivales y por jugar en casa o fuera, flecha de forma de los 3 últimos partidos y pronóstico orientativo con probabilidad de victoria.
- **Splits Casa/Fuera y cambios de rol** (`metrics/splits.py`): rendimiento local vs. visitante, habituales que suelen faltar fuera de casa y alertas de cambios de rol en las últimas 3 jornadas.
- **Posesiones reales desde PBP y ATO** (`metrics/possessions.py`): reconstrucción de posesiones desde `moves.json` separando ataque estático frente a transición (≤ 8 s), primera posesión tras tiempo muerto (ATO) y calibración empírica de `FT_FACTOR`.
- **Calidad de tiro (`xEFG%`) y asimetría** (`metrics/shots.py`): acierto esperable por zona y distancia (`xEFG%`) frente a ejecución (`eFG% − xEFG%`) y reparto derecha/centro/izquierda.
- **Parciales clave para vídeo** (`metrics/runs.py`): detección de los mayores parciales a favor y en contra con cuarto, reloj, pérdidas, rebotes ofensivos y quinteto en pista.
- **Parejas, tríos, minutos de la basura, finales apretados y tiempos muertos** (`metrics/lineups.py`, `metrics/clutch.py`) más impacto `on/off` en ritmo, pérdidas y rebote ofensivo (`player_on_off_factors`).
- **Jugadores parecidos y captación** (`metrics/similarity.py`, `metrics/scouting.py`): comparación por papel en el equipo y explorador unificado de toda la liga filtrable por perfil.

## Web

Genera una web estática en `site/`, pensada para verse tanto en **móvil** (barra inferior fija con menú *"Más"* y tablas adaptadas) como en **escritorio** (layout amplio con índice lateral fijo *scroll-spy* y botón *"Expandir/Plegar todo"*). Incluye paleta neutra con **Modo Oscuro** ("Modo Sala de Vídeo"), emblema geométrico en cabecera y **buscador rápido** (`Ctrl+K` / lupa sobre `search.json`).

El menú principal tiene seis páginas —**Resumen**, **Previa**, **Jugadores**, **Partidos**, **Temporadas** y **Liga**— y enlaces directos a **Comparativa**, **Captación** (`captacion.html`), **Hoja de vestuario** (`previas/<slug>-vestuario.html`) y **Tarjeta pública** (`comunicacion/ultimo-partido.html`). Todas las tablas (`tables.js`) son ordenables al clic y muestran mapa de calor por columna; las fuentes (Barlow, licencia SIL OFL, en `static/fonts/`) y `plotly.min.js` se sirven desde el propio sitio sin peticiones externas.

- **Previa y Hoja de vestuario** (`preview.html.j2`, `locker.html.j2`): formato *Bento* con 3 claves, escenario de ritmo esperado, top 3 conexiones, *clutch*, quintetos con `dorsal · apellido`, consignas separadas de los números y pronóstico plegable; además de una **Hoja de vestuario** de 1 página sin jerga estadística con botón **«Copiar para WhatsApp»**.
- **Partido y Tarjeta pública** (`match.html.j2`, `public_card.html.j2`): timeline bipolar con sombreado de parciales clave, guía de vídeo, revisión de la previa frente a lo que pasó y una **Tarjeta pública** tipo póster para compartir con familias y redes.
- **Scouting y Captación** (`team.html.j2`, `scouting.html.j2`): barras de percentil de liga, cancha SVG de zonas caliente/fría con selector `Zonas | Tiros individuales`, splits Casa/Fuera y explorador de jugadores de toda la liga filtrable por perfil y texto.
- **Evolución de jugadores** (`players.html.j2`): pérdidas por partido, faltas tempranas, comparación 1.ª vs. 2.ª vuelta e historial entre temporadas.

La página **Comparativa** pone al Leioa frente a cualquier equipo de la liga (por defecto, el próximo rival; se cambia con un desplegable) con el acumulado de la temporada: ritmo, eficiencia, diferencia de puntos en cada cuarto, tiro, rebote, balón, origen de los puntos y lo que permite cada defensa, con la media de la liga y el puesto de cada equipo en cada cifra.

Cada término técnico lleva un botón **?** con su explicación (se toca en el móvil o se pasa el ratón en el ordenador), y cada página incluye **conclusiones automáticas**: estilo de juego, fortalezas, puntos débiles, jugadores clave, ideas para el partido y claves de cada partido. Las conclusiones salen de reglas fijas con umbrales explícitos (`metrics/insights.py`), no de un modelo de lenguaje, así que cada frase se puede comprobar con los números de la página.

Hoja del cuerpo técnico (opcional, `staff.py`): posición, altura y disponibilidad de los jugadores en `data/plantilla.csv`. No se versiona porque el repositorio es público; en la publicación se escribe desde el secreto `PLANTILLA_CSV`. Solo guarda "disponible: sí/no", nunca el motivo.

Resumen redactado (opcional, `ai_report.py`): en la publicación, GitHub Models (gratuito, con el `GITHUB_TOKEN` del propio workflow y el permiso `models: read`) redacta la previa del próximo rival a partir de sus frases. Se comprueba automáticamente que cada número y cada jugador que cita están en esas frases; si no, no se publica.

Para generarla:

```bash
uv run python -m leioa_stats.web
```

Para verla en local, sírvela con:

```bash
uv run python -m http.server 8000 --directory site
```

Después abre <http://localhost:8000>.

## Temporadas pasadas y prueba retrospectiva

Las temporadas pasadas de la misma liga (1ª Mas-Liga Regular - Único) están en `HISTORY_GROUPS` de `history.py`: 2511 (2025-26) y 2138 (2024-25). Para descargarlas (la publicación lo hace sola):

```bash
uv run python -m leioa_stats.history
```

Para otra temporada, con el número de su grupo en basketbasko.com (`group/?id=<número>`):

```bash
uv run python -m leioa_stats.history <número del grupo>
```

Se guardan en `data/raw/history/<número>/`. Los jugadores se unen entre temporadas por el uuid del acta. Para comprobar si las conclusiones de las primeras jornadas se mantienen al final (y si los umbrales de confianza están bien puestos):

```bash
uv run python -m leioa_stats.backtest data/raw/history/<número> 4
```

Resultado con las dos temporadas pasadas (conclusiones de equipo que siguen del mismo lado de la media de la liga en la jornada 26):

| Corte | Confianza alta | Confianza media | Sin conclusión (no se muestran) |
|---|---|---|---|
| Jornada 4 | 27 de 30 (90 %) | 37 de 45 (82 %) | 72 % |
| Jornada 8 | 36 de 37 (97 %) | 40 de 43 (93 %) | 79 % |

Las de confianza alta aguantan casi siempre; las de confianza media de la jornada 4 fallan en 1 de cada 5. Lo que no se muestra se mantiene bastante menos.

## Publicación

GitHub Actions (`.github/workflows/publish.yml`) descarga los partidos nuevos, las temporadas pasadas, genera la web y la publica automáticamente en **GitHub Pages**:

**<https://cknyt.github.io/club-basket-stats/>**

Se ejecuta automáticamente en cada `push` a `main`, cada lunes a las 10:00 (hora de Madrid) y manualmente desde *Actions* > *Publicar web* > *Run workflow*. La web no se indexa en buscadores (`noindex`).

- **Caché de partidos:** `data/raw` se guarda entre ejecuciones con `actions/cache@v4` para no volver a pedir partidos ya descargados.
- **Hoja del cuerpo técnico (opcional):** si existe el secreto `PLANTILLA_CSV`, se escribe en `data/plantilla.csv` antes de generar la web.
- **Hosting PHP alternativo:** los archivos en `src/leioa_stats/web/php/` (`registrar.php`, `informe.php`, `comun.php`) siguen incluidos y validados en CI (`php -l` y `tests/test_visits.py`) por si se despliega la web estática en un hosting PHP tradicional con diario de visitas y avisos por Telegram.

## Estado

Todas las fases de producto y diseño UX/UI recogidas en [ROADMAP.md](ROADMAP.md) están implementadas, validadas en CI y desplegadas en GitHub Pages.
