---
created: 2026-12-04
updated: 2026-12-04
tags:
  - tarot
  - mvp
  - pricing
  - mexico
type: research-note
status: draft
---

# Precios México — tarot y consulta online

Hoja de precios observados en México (diciembre 2026) + carta de precios recomendada para el MVP. Complementa [la investigación de mercado](./investigacion-mercado.md).

Tipo de cambio de referencia: **20,70 MXN/USD** (consenso Citi para cierre de 2026). Todo lo que sigue está en pesos con IVA incluido, que es como se publica al público en México.

---

## 1. El número en una línea

**Una consulta completa en México se cobra entre 200 y 600 MXN.** El núcleo del mercado está en **300–400 MXN por 30–60 minutos**, que son **3,5–6 MXN por minuto** (0,17–0,29 USD/min).

Eso es **5 a 20 veces más barato** que la plataforma más barata en inglés (AstroTalk US: 0,99 USD/min) y **20 a 50 veces** más barato que Keen o Purple Garden (4–5 USD/min). La diferencia no es de calidad: es de poder adquisitivo. Y es la razón por la que la diáspora mexicana en EE. UU. es el segmento más rentable del producto.

---

## 2. Precios observados (con fuente)

| Fuente | Formato | Precio |
|---|---|---|
| Tarotista en grupo de Facebook (MX) | consulta promocional | **100 MXN** |
| Tarotista en Instagram (ene 2026) | lectura general | **300 MXN** (promo 333) |
| Vocablo Café y Poesía, CDMX | lectura presencial | **400 MXN** |
| Tarot Querétaro | consulta online o presencial, con cita | **500 MXN** |
| Don Profe (MX) | sesión | **200–500 MXN** |
| Grupo de Facebook, servicios | 45 min / 1 h / 1 h 30 | **190 / 225 / 300 MXN** |
| Grupo de Facebook, servicios | 90 min / segunda consulta / audio 45 min | **399 / 599 / 250 MXN** |
| Aurora Tikun | lectura 7 cartas en PDF, entrega 24 h | **299 MXN** (antes 359) |
| Tarot México (web) | 10 min de entrada | **2 USD** |
| Etsy MX (vendedores internacionales) | 1 pregunta / PDF / vídeo 10 min | **59–76 / 118–390 / 796–875 MXN** |
| Etsy MX | 15 min vídeo / 30 min en vivo / 1 h chat | **1.072 / 1.518 / 1.744 MXN** |
| Tarotap (app, plan para lectores) | mensual / anual | **1.249,99 / 1.999,90 MXN** |

Dos avisos sobre la tabla:

- **Los precios de Etsy no son el mercado mexicano**: son listings en USD de vendedores internacionales, convertidos a pesos por la plataforma. Marcan el techo de lo que un comprador mexicano con tarjeta paga por una lectura extranjera, no lo que cobra un tarotista local.
- **El precio de 100 MXN de Facebook es el suelo real del mercado**, no una oferta aislada: en grupos y Marketplace hay un flujo constante de consultas a 100–200 MXN. Competir ahí es competir contra gente que cobra por debajo del coste de adquisición.

---

## 3. Precio por minuto derivado

| Servicio observado | MXN/min |
|---|---|
| 45 min a 190 MXN | 4,2 |
| 60 min a 225 MXN | 3,75 |
| 90 min a 300 MXN | 3,3 |
| 45 min de audio a 250 MXN | 5,6 |
| 90 min a 399 MXN | 4,4 |

Rango operativo: **3,3–5,6 MXN/min**. Por encima de 6 MXN/min solo se sostiene con marca personal o con un formato distinto (vídeo, PDF premium, urgencia).

Y el dato que importa para el modelo: **el minuto no escala**. A 4 MXN/min, una hora de conversación son 240 MXN menos comisión, IVA y coste de inferencia. El negocio no está en el minuto, está en el **paquete** y en la **recurrencia**.

---

## 4. Cómo se segmenta el mercado mexicano

| Segmento | Precio | Quién compra | Qué implica |
|---|---|---|---|
| **Cola baja** | 100–200 MXN | Grupos de Facebook, Marketplace, TikTok | Sin margen, sin marca, sin recurrencia. No entrar |
| **Profesional local** | 300–500 MXN | Tarotista con Instagram y reseñas | El núcleo. Aquí compite el MVP |
| **Premium local** | 600–1.500 MXN | Marca personal, presencial en CDMX/Monterrey, "consultas exclusivas" | Requiere cara, nombre e historial: variante A del producto |
| **Importado (Etsy/US)** | 800–1.750 MXN | Comprador con tarjeta y angloparlante o bilingüe | Es el techo del mercado digital; se alcanza vendiendo en inglés |
| **Suscripción de app** | 150–300 MXN/mes | Usuario de app, no de lectura | Techo bajo: un mes de app vale menos que **una sola sesión** |

Esa última fila es la conclusión estratégica del archivo: **en México no se vende suscripción, se venden sesiones.** La app de tarot más establecida cobra ~167 MXN/mes en su plan anual; una consulta de 30 minutos se cobra a 345. La suscripción solo funciona como capa de retención **después** de la primera sesión, y por debajo de 295 MXN/mes.

---

## 5. Carta de precios recomendada

Cuatro SKU, con el de 60 min visible primero para anclar. Todos los precios propios terminan en 5; la escalera oficial vigente del producto es 45/125/195/295/395 (ver el plan de arquitectura), y esta carta queda como referencia de formato en vivo:

| # | SKU | Qué incluye | Precio | Por qué |
|---|---|---|---|---|
| 1 | **Primera consulta** | 10 min, una pregunta, por WhatsApp | **95 MXN** | Sustituye al "gratis" sin regalar margen y filtra curiosos |
| 2 | **Tirada exprés** | 1 pregunta, audio de 5–8 min, entrega < 24 h | **145 MXN** | Producto asíncrono: se produce una vez y se vende muchas |
| 3 | **Sesión 30 min** | Chat o audio en vivo, 2–3 preguntas | **345 MXN** | El núcleo del mercado; misma banda que el profesional local |
| 4 | **Sesión 60 min** | Voz o vídeo, lectura completa | **595 MXN** | Ancla. Existe en el mercado (599 MXN observado) y hace que 345 parezca barato |
| 5 | **Acompañamiento** | 4 sesiones de 30 min al mes | **995 MXN** | ≈245 MXN por sesión: descuento del 28 % y recurrencia predecible |

Reglas de la carta:

- **Nunca quitar el de 595.** Sin ancla, 345 se evalúa solo y parece caro.
- **El de 95 no se anuncia como "gratis"**: el gratis atrae al peor cliente y no deja dato de pago. 95 MXN ya es una barrera.
- **El exprés de 145 es el que más importa a largo plazo**: es el único que no consume tiempo en vivo y el que permite escalar sin contratar.
- **No competir con los 100 MXN de Facebook.** Ese cliente no repite y no paga el CAC.

---

## 5.1 Formato solo texto (WhatsApp escrito, sin audio ni foto)

**Respuesta corta: 195 MXN por una lectura escrita de 3 cartas. Rango defendible: 145–295.**

> **Actualizado tras el trabajo de campo en Facebook (05/12/2026):** el número correcto es **245 MXN**, no 195. El mercado ya cobra 260 MXN por "lectura general + 3 preguntas" y 30 MXN por pregunta suelta. Datos del recorrido en [Precios en Facebook](./precios-facebook-mexico.md).

El mercado descuenta el texto de forma consistente. Astroideal publica chat a 0,80–1 €/min frente a voz a 1–1,80 €/min; Wengo cobra el chat desde 1 USD/10 min; y lo escrito por pregunta, en Etsy y Fiverr, vive entre 5 y 15 USD. En México, una tarotista de Facebook anunciaba "lectura completa 300 MXN" y, aparte, "lectura por preguntas nomás, por escrito" a precio inferior. El texto se cobra, en todas partes, **entre el 50 % y el 70 % de la voz**.

| SKU | Entrega | Extensión | Precio |
|---|---|---|---|
| Pregunta única | < 24 h | 150–200 palabras | 95 MXN |
| **Lectura 3 cartas** | < 24 h | 450–600 palabras | **195 MXN** |
| Lectura 7 cartas | 48 h | 800–1.000 palabras | 295 MXN |
| Chat en vivo 30 min (solo texto) | con cita | — | 245 MXN |
| Plan 4 lecturas/mes | semanal | 4 × 500 palabras | 645 MXN |

Por qué 195 y no otro número:

- **300–500 MXN** es la sesión en vivo local. Lo escrito no puede costar lo mismo: no hay cara, no hay voz y no hay prueba de la tirada.
- **100–150 MXN** es la cola de Facebook. Ahí no hay marca, ni repetición, ni margen.
- **195 MXN** es el punto donde el cliente siente que compró una lectura (no una pregunta suelta) y el lector cobra una tarifa por hora razonable.

### El problema real del texto: el tiempo

Escribir cuesta más que hablar. 500 palabras cuidadas son **25–35 minutos** de trabajo; 30 minutos de voz producen 1.500–2.000 palabras. Por eso el texto se cobra menos por minuto pero consume más minutos por peso cobrado.

| Precio | Mano de obra | Caja tras IVA y comisiones | Caja por hora |
|---|---|---|---|
| 95 MXN | 12 min | ~71 MXN | ~355 MXN/h |
| **195 MXN** | 28 min | **~153 MXN** | **~328 MXN/h** |
| 295 MXN | 40 min | ~234 MXN | ~351 MXN/h |

La conclusión incómoda: **el precio no cambia el ingreso por hora.** Con trabajo manual, cualquier SKU de texto rinde ~330–370 MXN/hora de caja, frente a ~550 MXN/hora de una sesión de voz de 30 min a 345. El texto solo gana si el borrador lo escribe la IA y la persona edita y firma: **7–10 minutos por lectura suben el rendimiento a 900–1.300 MXN/hora**. Ese es el argumento económico del formato texto, no el precio.

### Lo que esto implica para captar clientes

Con 153 MXN de caja por lectura de 195, el CAC máximo en la primera compra es 153. Con CPL de 20–60 MXN y cierre del 5–12 %, el CAC real cae entre 170 y 1.200: **el texto de 195 no se puede comprar con anuncios en la primera venta.** Tiene que entrar por orgánico (TikTok/Instagram), por la pregunta de 95, o venderse como segunda compra a quien ya pagó una sesión de voz.

### Cómo compensar que no haya foto ni audio

La foto de la tirada es la prueba de que hubo lectura; el audio es la prueba de que hay una persona. Sin ninguna de las dos, el texto tiene que sustituirlas:

1. **Nombra las cartas y su posición** en el propio texto: "Pasado: Nueve de Espadas invertida. Presente: El Ermitaño. Consejo: Seis de Copas." Eso reemplaza la foto.
2. **Anuncia la estructura antes de cobrar** (situación / obstáculo / consejo) y cúmplela. La previsibilidad vende más que la sorpresa.
3. **Entrega en 2 o 3 mensajes separados 1–2 minutos.** Un solo bloque de 600 palabras se lee como copiado; tres mensajes se leen como alguien escribiendo.
4. **Promete hora, no "24 h"**: "mañana antes de las 11:00". Es la única prueba de humanidad que queda.
5. **Incluye un seguimiento escrito**, no ilimitado: una réplica con una pregunta más, y fin.
6. **Pon el disclaimer** (+18, entretenimiento) en el primer mensaje, no en la bio.

### Trampas del formato

- **"Preguntas ilimitadas por texto"**: el cliente escribe 40 mensajes y la lectura de 195 se convierte en una sesión de 50 minutos.
- **Cobrar por minuto en texto**: el cliente cronometra y tú escribes lento. Siempre paquete cerrado por palabras o por preguntas.
- **95 MXN sin límite de extensión**: se convierte en la lectura de 295 sin cobrarla.
- **Prometer "tirada completa"**: sin foto, el cliente espera una imagen. Di "lectura escrita", no "tirada".
- **Asumir que el límite técnico es de WhatsApp**: la Cloud API sí admite imagen, audio y documento; si tu integración no puede enviarlos, es una limitación de la herramienta, no del canal. Merece la pena confirmarlo antes de renunciar al audio, que es la palanca de humanización más barata.

---

## 6. Lo que se come el precio

| Concepto | Coste sobre una venta de 345 MXN |
|---|---|
| **IVA 16 %** (si factura entidad mexicana) | 47,41 MXN — **no es coste**, es caja ajena que se entera |
| **MercadoPago** (3,49 % + 4 MXN + IVA sobre comisión) | 18,61 MXN (5,4 % del bruto) |
| **WhatsApp Business API** (mensajes de servicio a 0,1565 MXN, 1.000 gratis/mes) | ~2,4 MXN por 15 mensajes |
| **Plantilla de marketing** para reactivar (0,0397 USD ≈ 0,82 MXN) | 0,82 MXN por envío |
| **Inferencia del modelo** (chat de 30 min) | 2–4 MXN |
| **Coste variable real** | **~25 MXN** |
| **Margen de contribución** | **~320 MXN (93 %)** |
| **Caja disponible** tras apartar el IVA | **~272 MXN** |

Tres detalles que cambian el cálculo:

1. **El IVA no es un coste si se factura con RFC**, pero sí es caja que no es tuya. Presupuestar sobre el neto (300,86 MXN), no sobre el bruto, y no confundir margen con dinero disponible.
2. **El coste de WhatsApp subió el 1 de octubre de 2026**: Meta empezó a cobrar las respuestas de texto libre que antes eran gratis, y la plantilla de marketing pasó de 0,0305 a 0,0397 USD (+30 %). Con volumen deja de ser calderilla: 50.000 mensajes de servicio al mes son ~7.800 MXN.
3. **OXXO y efectivo no sirven para el SKU de 95 MXN** (y mucho menos para el de $45). El 23 % de los compradores online mexicanos paga en efectivo, pero la comisión fija por referencia se come un ticket de 95. OXXO a partir de 345, tarjeta y SPEI para todo lo demás.

---

## 7. Punto de equilibrio y CAC

Con **272 MXN de caja por sesión** (después de apartar IVA y costes variables):

| Si el cliente compra… | CAC máximo para no perder dinero |
|---|---|
| 1 sesión | **272 MXN** |
| 2 sesiones | **544 MXN** |
| 1 paquete mensual | **1.088 MXN** |

Sobre contribución antes de IVA serían 320 / 640 / 1.280, pero el CAC se paga con caja, no con margen contable: usar la columna conservadora.

**El CAC es la única variable que puede matar el negocio en México.** En nichos de espiritualidad en Meta, el coste por lead suele moverse entre 20 y 60 MXN y el cierre entre el 5 % y el 12 %, lo que da un CAC estimado de **170–1.200 MXN**: el rango cruza el punto de equilibrio. Por eso el plan incluye el test de precio con tráfico real (F5) y no solo entrevistas. Es el dato que hay que medir antes de escalar, no después.

Palancas si el CAC sale alto:
- Subir el ticket medio con el paquete de 995 (no con más anuncios).
- Vender el exprés de 145 como producto de entrada asíncrono, que no consume tiempo.
- Captar en TikTok en directo (coste marginal casi cero) en vez de comprar todo el tráfico.
- Vender en inglés a la diáspora a 4–5 USD/min, donde el mismo CAC se paga con una sola sesión.

---

## 8. Comparables de disposición a pagar

| Referencia | Precio | Lectura |
|---|---|---|
| Terapia psicológica online (Terapify, Terapi) | 350–900 MXN/sesión | El tarot tiene que quedar **por debajo**: 345 está justo en el límite inferior |
| AOV de ecommerce por WhatsApp en México | ~45 USD (~930 MXN) | El ticket de tarot (345) está muy por debajo: hay espacio para paquetes |
| Cine + palomitas en CDMX | ~250–350 MXN | Ancla cultural del gasto de ocio: 345 se percibe como "una salida" |
| App de tarot con IA | 167–250 MXN/mes | Techo de la suscripción pura |

La conclusión: **345 MXN es defendible** porque iguala una salida de ocio y queda por debajo de una terapia. Por encima de 500 hay que justificar con marca, vídeo o presencialidad.

---

## 9. Errores de pricing a evitar

1. **Publicar precios sin IVA.** En México el precio al público va con IVA incluido; si no, la queja llega en el checkout.
2. **Cobrar por minuto.** El mercado local ya lo hace (3,3–5,6 MXN/min) y es la forma más rápida de que el cliente vigile el reloj en vez de escuchar. Vender paquete cerrado.
3. **Regalar la primera consulta completa.** Regala 10 minutos o una pregunta, nunca la sesión de 30.
4. **Activar meses sin intereses en el SKU de 95.** El coste financiero lo paga el vendedor y se come el margen entero.
5. **Poner el paquete mensual a la venta desde el día uno.** Sin haber demostrado valor en una sesión, la suscripción se percibe como compromiso. Venderla como upgrade después de la segunda consulta.
6. **Asumir que el precio de Etsy es alcanzable.** Lo es solo vendiendo en inglés y con envío internacional.

---

## 10. Huecos que hay que cerrar en campo (F2)

- **Líneas telefónicas de tarot en México (800/900)**: existen, pero no encontré tarifas públicas verificables. Es el competidor que más se parece a un "servicio de guía" y el que hay que medir.
- **Precio real de los paquetes de 3 y 5 sesiones**: no aparecen publicados; hay que preguntarlos en el mystery shopping.
- **Descuento real que se concede al regatear**: en México el precio publicado no siempre es el precio pagado. En F2 se pide descuento en 3 de los 10 servicios y se anota.
- **Comisión exacta de OXXO Pay y de meses sin intereses de MercadoPago MX**: no publicada de forma estable; pedirla en la pre-aprobación de F6.
- **Tipo de cambio que aplica MercadoPago a cargos en USD**: afecta al margen del tramo diáspora.

---

## Fuentes

- Tarot Querétaro (tarot-queretaro.com), Vocablo Café (Facebook), Don Profe — precios presenciales MX
- Grupos de Facebook de tarotistas MX (posts de servicios, 2026)
- Instagram de tarotistas MX (ene 2026)
- Aurora Tikun — lectura 7 cartas en PDF, 299 MXN
- Etsy México — listings de lectura (2026)
- Tarotap — página de precios en MXN (2026)
- Tarot México (tarot-mexico.web.app) — 2 USD / 10 min de entrada
- AMVO, Estudio de Venta Online 2026 — métodos de pago (débito 69 %, crédito 54 %, efectivo 23 %, SPEI 20 %)
- Aurora Inbox — ecommerce por WhatsApp LatAm 2026 (adopción MX 71 %, AOV 45 USD)
- ContactShip, GoEva — tarifas de WhatsApp Business API en México desde el 01/10/2026
- MercadoPago — tarifas MX 3,49 % + 4 MXN, IVA sobre comisión
- Encuesta Citi de Expectativas — tipo de cambio 20,70 MXN/USD a cierre de 2026
- Terapify / Terapi — precios de terapia online en México
