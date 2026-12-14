# Hoja de ruta · Club Basket Stats

Evolución planificada sobre la base de `leioa-sbt-stats`, priorizando impacto real para el cuerpo técnico, rigor estadístico (validando con las temporadas históricas `2138` y `2511`) y entregas incrementales por Pull Request.

---

## Fase 0 · Puesta a punto (Mantenimiento)
- [x] Configurar `.github/workflows/publish.yml` para publicar en **GitHub Pages**.
- [x] Completar etiquetas de rutas en `src/leioa_stats/web/php/comun.php` (`partidos.html`, `liga.html`, `temporadas.html`, `/previas/<slug>.html`).
- [x] Sincronizar `README.md` (menú de 6 páginas y estado actual) y crear `ROADMAP.md`.

## Fase 1 · Máximo valor inmediato para el entrenador (Quick wins)
- [x] **Previa más accionable (`preview.html.j2`):**
  - Incorporar del rival quién se juega los tiros en finales apretados (*clutch*) y sus top 3 conexiones de pase.
  - Mostrar `dorsal · apellido` en los quintetos rivales en lugar de solo dorsales.
  - Separar visualmente la consigna táctica en negrita del respaldo numérico.
  - Pasar el pronóstico de marcador a bloque secundario/plegable y destacar el escenario de ritmo esperado.
- [x] **Autoscouting directo desde portada (`season.html.j2`):** enlazar o mostrar rotación, mapa de minutos, conexiones, faltas y *clutch* del propio equipo desde Resumen.
- [x] **Split Casa / Fuera y tendencia reciente (últimas 3 jornadas):** rendimiento local vs. visitante, disponibilidad en desplazamientos y alertas de cambio de rol reciente.
- [x] **Pospartido con «Parciales clave» y guía de vídeo (`match.html.j2`):** detectar los 2-3 mayores parciales a favor y en contra con cuarto, minuto, quinteto y pérdidas/rebotes.

## Fase 2 · Contenido para el vestuario y el jugador
- [x] **«Hoja de vestuario» (1 página para jugadores):** vista minimalista, móvil e imprimible derivada de la previa (3 claves colectivas + ficha de 1 línea de los 7-8 rivales principales, sin jerga estadística).
- [x] **Ficha individual de evolución del jugador:** bloque/vista por jugador propio con evolución de mapa de tiros, pérdidas a balón vivo vs. otras, faltas tempranas y comparación interanual.

## Fase 3 · Salto analítico profesional (PBP profundo + validación histórica)
- [x] **Posesiones reales desde PBP y separación *Estático vs. Transición*:** reconstruir posesiones exactas desde `moves.json`, calibrar `FT_FACTOR`, separar *Half-Court* vs. *Early Offense* y medir la primera posesión tras tiempo muerto (ATO).
- [x] **Modelo de Calidad de Tiro (`xEFG%`) y asimetría izquierda/derecha:** referencia espacial con el histórico para separar selección (`xEFG%`) de ejecución (`eFG% − xEFG%`).
- [x] **Descomposición del `On/Off` por Four Factors + creación real:** impacto en `RO%`, `RD%`, `PER%`, ritmo y `AST%` / `AS/PER`.
- [x] **Refinamiento y backtesting:** backtest *out-of-sample* sobre `2138` y `2511`, excluir 1.ª vuelta en cruces de 2.ª vuelta y calcular continuidad de plantilla al inicio de temporada.

## Fase 4 · Escala de club y Dirección Deportiva
- [x] **Soporte multi-equipo / multi-categoría:** parametrizar `GROUP_ID` y `TEAM_NAME` en configuración para generar webs para otros equipos del club y panel transversal de Dirección Deportiva.
- [x] **Scouting de captación (fin de temporada):** buscador/ranking de jugadores de la liga filtrable por perfil, eficiencia encogida, volumen de tiro y progresión.
- [x] **Capa pública separada para comunicación:** tarjetas visuales exportables (resumen pospartido, mapa de tiro destacado) separadas de la capa privada táctica.

---

## Lavado de cara UX/UI y Usabilidad (Móvil + Escritorio)

### Fase UX-1 · Sistema de Diseño Neutro, Modo Oscuro y Emblema de Club
- [x] Paleta neutra profesional (pizarra/azul cobalto) con escala semántica clara y soporte completo de **Modo Oscuro** ("Modo Sala de Vídeo").
- [x] Emblema geométrico aséptico en cabecera como espacio natural para el escudo del club.
- [x] Rediseño de tarjetas KPI, botones y corrección de contraste WCAG AA.

### Fase UX-2 · Navegación Dual y Buscador Rápido
- [ ] Barra inferior fija en móvil (*thumb-first*) con menú "Más", cabecera `sticky` y layout amplio con índice lateral fijo (*scroll-spy*) en escritorio.
- [ ] Buscador rápido global (`search.json`, `Ctrl+K` / lupa) para saltar a equipos, previas, jugadores o partidos.

### Fase UX-3 · Tablas Inteligentes e Interactividad
- [ ] Ordenación por columnas (`tables.js`) con soporte numérico español, mapa de calor sutil por columna y filtros rápidos.

### Fase UX-4 · Visualización de Datos Nivel Pro
- [ ] Cancha de zonas caliente/fría con selector `Zonas | Puntos`, barras de percentil de liga y timeline bipolar de partido con sombreado de parciales.

### Fase UX-5 · Experiencia Táctica "Lista para Pista"
- [ ] Previa en formato *Bento*, botón **«Copiar para WhatsApp»** en Hoja de Vestuario y póster visual en Tarjeta Pública.
