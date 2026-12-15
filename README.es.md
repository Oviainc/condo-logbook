# Condo Logbook: Carnet de Copropriété Tenu

![Condo Logbook](docs/banner.svg)

Un registro de libro de mantenimiento de condominios,
estudio del fondo de reserva y atestación de venta para
sindicatos de copropiedad y sus administradores (idea
n.º 51 del programa de ideas de ingresos de OVIA). La
memoria oficial de un sindicato, el libro de
mantenimiento, el estudio periódico del fondo de reserva
y la atestación de la que depende cada venta de una
unidad, se conserva hoy, cuando se conserva, en
carpetas, en las bandejas de entrada de los miembros del
consejo y en la hoja de cálculo de un administrador,
reconstruida a mano cada vez que un comprador o un
notario la pide. El registro conserva cada trabajo, cada
movimiento de fondos y cada dato del estudio en un solo
expediente vivo por edificio y produce los dos artefactos
que el trabajo necesita: un **libro fechado** por
edificio (los trabajos en orden de fecha con sus
facturas, contratistas y garantías, el reloj del estudio,
las posiciones de los fondos probadas en la fecha del
registro) y una **atestación de venta** ensamblada desde
ese registro en minutos (saldos de los fondos, trabajos
mayores previstos, contribuciones especiales votadas,
posición en litigios y atrasos, vigencia del libro), con
cada vacío nombrado en el propio documento.

Solo biblioteca estándar de Python. Solo local: entran
archivos, salen archivos, nada se envía a ninguna parte y
no se llama a ninguna plataforma de administración.

## Qué calcula

| Salida | Regla |
|---|---|
| Libro | Los trabajos reconocidos del edificio, fechados, en orden de fecha, generados desde el registro; totales por categoría (mantenimiento, inspección, reparación, mayor) |
| Reloj del estudio | Próximo estudio vencido en la fecha del último estudio más los años del ciclo tomados de la configuración; cuenta regresiva por bandas a 90, 30 y 7 días, solo la banda más ajustada; una fecha de vencimiento pasada está atrasada y se nombra con sus días |
| Estado del estudio desconocido | Sin fecha de estudio en el expediente, o una fecha sin ciclo: el registro dice desconocido y nunca adivina una fecha |
| Posición de los fondos | Por fondo (reserva, contingencia): contribuciones menos gastos sobre los expedientes conservados, probada en la fecha del registro |
| Sin expedientes | Un fondo sin expedientes se lee sin expedientes y su saldo permanece desconocido; una actividad cero nunca se presenta como prueba |
| Seguimiento de contribuciones | Cuotas del fondo de reserva fechadas dentro del período de estudio en curso, contadas contra las cuotas que el reloj espera a esta fecha (años completos transcurridos en el período, con tope en la duración del ciclo); un faltante se señala con ambos números |
| Atestación de venta | Saldos de los fondos, trabajos mayores previstos, contribuciones especiales votadas, posición en litigios y atrasos, vigencia del libro, ensamblados por edificio como documento fechado |
| Vacíos nombrados | Cada sección de la atestación que el registro no puede probar se enumera bajo Vacíos nombrados en la propia atestación |

Disciplina, documentada en `condo_logbook/model.py`: un
trabajo cuya categoría queda fuera de los cuatro valores
documentados, y un movimiento cuyo tipo de fondo o clase
queda fuera de los valores documentados, se mantienen
fuera del libro y de cada total y se nombran como no
reconocidos, de modo que un error tipográfico en la
fuente nunca puede convertirse en silencio en un acto de
mantenimiento o en un movimiento de fondos. Los montos y
las fechas que la fuente deja en blanco permanecen
desconocidos: el expediente se registra y se cuenta, se
excluye de los totales en dólares, y el conteo de
expedientes con monto desconocido se imprime para que el
vacío permanezca visible. Las contribuciones especiales
y las notas de litigio se reproducen tal como están
escritas y el registro nunca las analiza ni las resume.

## Formato de entrada

CSV de edificios con una fila de encabezado. Columnas
requeridas:

```
building_id, syndicate_name, units, manager
```

CSV de trabajos con una fila de encabezado. Columnas
requeridas:

```
work_id, building_id, date, category, description, cost,
contractor, invoice_ref, warranty_expiry
```

- `category`: `maintenance`, `inspection`, `repair` o
  `major`
- `date`, `warranty_expiry`: AAAA-MM-DD; en blanco donde
  la fuente no tiene ninguno
- `cost`: el costo facturado; en blanco donde no está en
  el expediente

CSV de fondos con una fila de encabezado. Columnas
requeridas:

```
building_id, fund_type, date, kind, amount
```

- `fund_type`: `reserve` o `contingency`
- `kind`: `contribution` o `expenditure`

Configuración de estudios, en CSV o en JSON, una entrada
por edificio:

```
building_id, last_study_date, study_cycle_years,
planned_works, special_contributions, litigation_note,
arrears_total
```

- `planned_works`: entradas separadas por `;`, cada
  entrada `descripción | año previsto | costo estimado`,
  con el año y el costo opcionales por entrada. En JSON,
  una lista de objetos con las claves `description`,
  `expected_year` y `estimated_cost`, o una lista de
  cadenas en la misma forma de entrada.
- La forma JSON acepta una lista de objetos con las
  claves de configuración, un objeto con una lista
  `studies`, o un objeto que asigna cada building_id a su
  configuración.
- Un edificio sin entrada de estudio, o con una fecha de
  estudio en blanco, se lee estado del estudio
  desconocido.

Las filas de los archivos de trabajos y de fondos se
agrupan por building_id, de modo que un solo juego de
archivos lleva todo el portafolio de un administrador.
Las filas que nombran un building_id sin entrada en el
archivo de edificios son huérfanas: la ejecución nombra
su conteo y no entran en ningún libro.

## Ejecución

```
python -m condo_logbook samples/buildings-sample.csv samples/works-sample.csv samples/funds-sample.csv --studies samples/studies-sample.csv --out out --today 2026-12-13
python -m unittest discover -s tests -v
```

`--today` fija la fecha contra la que se miden las
cuentas regresivas del estudio y las posiciones de los
fondos (por defecto: la fecha real actual). `--studies`
puede omitirse, en cuyo caso el estado del estudio de
cada edificio se lee desconocido. Por edificio, la
ejecución escribe `logbook-<syndicate>-<date>.md`,
`logbook-<syndicate>-<date>.json` y
`attestation-<syndicate>-<date>.md` en el directorio de
salida, e imprime una línea de resumen por edificio.

El portafolio de ejemplo es ficticio de principio a fin:
tres sindicatos construidos para ejercer cada regla (un
portafolio completamente vigente, un portafolio cuyo
estudio está atrasado con un faltante de contribuciones
detrás, y un edificio pequeño autogestionado sin estudio
y sin expedientes de fondos en el archivo, cada vacío
nombrado).

## Límites honestos

- Entrada en CSV solamente. No hay conectores de
  plataforma de administración, ni flujos contables, ni
  lectura automática de documentos en esta versión: el
  portafolio llega como exportaciones u hojas de cálculo
  guardadas como CSV, y los datos del estudio llegan como
  configuración.
- El registro lee el portafolio que se le entrega. Un
  trabajo o un movimiento de fondos ausente de la
  exportación está ausente del libro; una categoría o una
  fecha equivocada en la fuente pasa tal cual, salvo que
  una categoría, un tipo de fondo o una clase no
  reconocidos se mantienen fuera y se nombran en lugar de
  adivinarse.
- El registro ensambla la atestación y un administrador
  solo la firma. La atestación reporta el registro tal
  como está en su fecha; no es una opinión legal, y si
  satisface una venta dada corresponde juzgarlo al
  administrador y al notario.
- Las posiciones de los fondos prueban una sola cosa: la
  aritmética de los expedientes conservados en la fecha
  del registro. El registro no concilia contra estados
  bancarios, y un fondo sin expedientes en el archivo se
  reporta exactamente como eso, nunca como un cero
  probado.
- El seguimiento de contribuciones cuenta cuotas contra
  el reloj del estudio, una cuota esperada por año del
  ciclo. Un estudio que supone un calendario distinto es
  una capa posterior; el seguimiento enuncia su regla en
  su propia cara.
- El consejo, la votación y cada decisión de gasto
  permanecen con los directores del sindicato, nunca con
  el registro. El registro conserva el expediente, cuenta
  los días y ensambla el papel, y no toma ninguna
  decisión por cuenta propia.
- Un juego de archivos, una ejecución, una fecha de
  registro. La actualización continua, las vistas por
  administrador y los conectores de plataforma son capas
  posteriores, nombradas aquí para que el límite de esta
  versión quede claro.
