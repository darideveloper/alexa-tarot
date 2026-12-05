---
created: 2026-12-04
updated: 2026-12-04
tags:
  - tarot
  - mvp
  - market-research
  - negocio
type: research-plan
status: draft
---

# Investigación de mercado — Asistente de tarot (MVP)

Plan de investigación + hallazgos preliminares de escritorio. El objetivo no es "saber si el tarot vende" (vende), sino decidir **qué producto exacto** se puede lanzar, **cómo se cobra** y **cuánto aguanta el margen**.

---

## 0. La decisión que hay que tomar antes de investigar

El brief dice: *"que pase por una persona real, que no se entienda que es una IA"*. Eso, tal cual, es una **suplantación deliberada**, y su coste depende del país donde se cobre — pero no hay país donde sea gratis.

En la UE es ilegal desde el **2 de agosto de 2026**: el **art. 50.1 del Reglamento Europeo de IA** obliga a informar de que se interactúa con una IA, de forma clara y perceptible, **en el primer contacto**; sanción máxima de **15 M€ o 3 % de la facturación mundial**. La excepción ("si es obvio para una persona razonable") es de interpretación restrictiva, y las guías en borrador de la Comisión dicen que el aviso **no vale** en letra pequeña, en los T&C, ni con una etiqueta vaga tipo "asistente".

En LatAm no hay ley general de IA todavía (el PL 2338 de Brasil sigue atascado en la Cámara), pero el resultado práctico es el mismo por otra vía: **publicidad engañosa** bajo consumo, **políticas de WhatsApp Business** e **cierre de pasarela** por contracargos. Y como el operador está en España, el AI Act reaparece el día que se atienda a un residente europeo, que es justamente el segmento premium de la diáspora.

Hay una capa peor, donde el AI Act aplique: el **art. 5** prohíbe las técnicas deliberadamente manipuladoras que **explotan vulnerabilidades** (situación emocional, económica, edad) causando un daño significativo. Un servicio de tarot con IA dirigido a gente en crisis sentimental es exactamente el perfil que los reguladores miran. Conviene validarlo con abogado antes de invertir, no después.

Consecuencia práctica: **la versión "IA haciéndose pasar por persona" no es un MVP, es un pasivo.** Pero el objetivo real detrás del brief —*que no se sienta un bot*— sí es alcanzable, y de hecho es donde está el negocio. La investigación debe medir tres variantes viables:

| # | Variante | Cómo se presenta | Quién responde |
|---|---|---|---|
| **A** | **Lectora real + IA de copiloto** | Persona real con marca propia; la IA redacta/recuerda/prepara | Humano en los momentos clave |
| **B** | **Personaje IA declarado** | Nombre, voz, historia, estética humana; dice que es IA | IA |
| **C** | **Híbrido por tramos** | "Tu asistente te recibe; la lectura la firma X" | IA primero, humano a los N minutos |
| ~~D~~ | ~~IA no declarada~~ | ~~Se hace pasar por persona~~ | **No sostenible: ilegal en UE, engañosa en LatAm, y cierra la pasarela** |

La hipótesis a testear en la investigación es que **A y C retienen casi todo el atractivo percibido de D** y B algo menos, pero las tres son monetizables. Si eso se confirma, el "pasar por persona" deja de ser un requisito del producto y pasa a ser una **decisión de marketing con coste legal**.

Lo que sigue asume **LatAm, español y WhatsApp 1:1**. Donde algo cambia por país, se dice; donde cambia por canal, también.

---

## 1. Objetivos y preguntas de investigación

Cinco bloques. Cada pregunta debe terminar en un dato, no en una opinión.

### B1. Demanda y disposición a pagar
- ¿Quién paga, por qué motivo y en qué momento? (el disparador es ruptura/incertidumbre, no curiosidad)
- ¿Cuánto paga por sesión, por minuto y por mes? ¿Cuál es el ticket medio real, no el de la landing?
- ¿Qué porcentaje repite? ¿Cuántas sesiones antes de abandonar?
- ¿Cuánto cuesta adquirir un cliente y en cuántos meses se recupera?

### B2. Oferta y modelos de negocio
- ¿Qué formatos coexisten (chat, audio, vídeo, PDF, directo) y cuál convierte mejor?
- ¿Qué se vende: tiempo, cartas, "informe", suscripción, créditos, producto físico (gemas, amuletos)?
- ¿Cómo se estructura el funnel: gancho gratis → sesión corta barata → paquete → recurrencia?
- ¿Dónde está el upsell real (minutos extra, "trabajo" adicional, segunda pregunta)?

### B3. Confianza y expectativa ("que se sienta humano")
- ¿Qué señales hacen que un usuario perciba humanidad? (voz, latencia, errores, memoria, coherencia, nombre, foto)
- ¿El usuario **detecta** una IA en un chat de tarot? ¿A partir de qué señal?
- ¿Qué pasa cuando lo detecta: abandona, se enfada, o le da igual si la lectura es buena?
- ¿Qué promesa compra: predicción, compañía, o permiso para decidir?

### B4. Cobro (LatAm + WhatsApp)
- ¿Qué método de pago usa cada competidor por país y por ticket?
- ¿Se cobra **antes** o **después** de la sesión? ¿Cuánto abandono genera cada opción?
- ¿Cómo se cobra dentro de WhatsApp sin sacar al usuario a un checkout que pierde?
- ¿Aguanta el margen la acreditación inmediata de MercadoPago o hay que diferir 14–35 días?
- ¿Qué pasarela de reserva hay por país si la principal congela la cuenta?
- ¿Qué hace un competidor cuando hay disputa o reembolso?

### B5. Riesgo
- ¿Qué reclamaciones recurrentes hay (facturación, predicciones, presión de gasto)?
- ¿Qué prácticas del sector están siendo perseguidas en España/UE ahora mismo?
- ¿Qué hace que una pasarela cierre una cuenta de esta categoría, y en qué plazo?

---

## 2. Metodología

Siete frentes. Los tres primeros son baratos y se hacen en paralelo; los demás dependen de lo que salga.

### F1 · Desk research estructurado — 2 días
Fuentes: informes de mercado (IBISWorld, Persistence, Verified Market Reports), App Store/Play (rankings, reseñas, precios in-app), Similarweb/Sensor Tower si hay acceso, prensa económica, foros profesionales, y **las páginas de precios y de políticas de las pasarelas** (no blogs sobre pasarelas: el documento original).

Salida: matriz de 15–20 competidores + mapa de modelos de negocio.

### F2 · Mystery shopping — 8–12 compras reales — 3 días
Es la pieza que ningún informe te da: **cómo te tratan cuando pagan**. Presupuesto 200–400 USD, pagando con MercadoPago como el usuario real.

Protocolo por servicio (mismo personaje, misma consulta, misma urgencia emocional moderada —sin cruzar a crisis real—):
1. Registrar el funnel completo: anuncio → landing → checkout → primera respuesta.
2. Cronometrar: tiempo hasta primera respuesta humana, longitud, personalización real vs. plantilla.
3. **Sondear el upsell**: pedir "algo más" y anotar el precio y la presión ejercida.
4. Probar el reembolso en 2 de los servicios (es donde se ve la letra pequeña).
5. Anotar el método de pago ofrecido y qué pasa si pides otro.
6. Guardar capturas de todo (evidencia para el análisis y para el abogado).

Salida: ficha comparativa + 3–5 grabaciones de patrón de conversación.

### F3 · Teardown de adquisición — 2 días
Dónde y cómo captan: TikTok "pick a card" en directo, Instagram, YouTube, grupos de Facebook, SEO de "tarot gratis". Anotar: gancho, CTA, destino, oferta de entrada, prueba social, y si el directo monetiza por regalos o por derivación a WhatsApp.

### F4 · Entrevistas — 6 compradores + 4 profesionales — 4 días
- Compradores: 30 min, semiestructurada, sobre la última vez que pagaron. Preguntar por el momento, el precio, qué les decepcionó y qué les haría pagar el doble.
- Profesionales: tarotistas con negocio online (y si se puede, alguien que haya trabajado en líneas 806). Aquí sale el dato que no está publicado: márgenes, no-shows, clientes problemáticos, qué pasa con Hacienda.
- Reclutar por comunidades y por DM, no por dashboard (el dashboard te trae curiosos).

Salida: 10 transcripciones + mapa de disparadores y objeciones.

### F5 · Test de percepción humano/IA — 1 día + reclutamiento
Experimento pequeño y **con consentimiento + debrief**: 20–30 personas ven 3 extractos de lectura (uno de persona real, uno de IA, uno híbrido) sin saber qué es cada uno. Se mide: ¿qué crees que es? ¿qué te hizo pensarlo? ¿pagarías? ¿cuánto?

Esto convierte "que parezca humano" en una variable medible, y evita construir a ciegas. Es también el argumento con el que se defiende la variante A/C ante un socio o un abogado.

### F6 · Análisis de pagos — 2 días
- Leer las listas de negocios prohibidos/restrictos de Stripe, PayPal, Square, Redsys/MONEI, MercadoPago y Hotmart/Kiwify. **Verificar por país**, porque Stripe prohíbe "servicios psíquicos" en Japón, México y Tailandia y no en otros.
- Pedir pre-aprobación real a 2 pasarelas high-risk (no formulario web: llamada).
- Modelar el coste total: comisión + retención + contracargo medio + probabilidad de congelación.

### F7 · Análisis de reseñas — 1 día
Scrapear 200–300 reseñas de 1–3 estrellas de Keen, Kasamba, Nebula, Sanctuary, AstroTalk, Trustpilot y App Store ES. Codificar por tema: facturación, bots, predicción fallida, presión, reembolso, privacidad.

Salida: top 7 motivos de insatisfacción = top 7 requisitos del producto.

---

## 3. Hallazgos preliminares (ya verificados)

### 3.1 Tamaño y estructura del mercado

| Dato | Valor | Fuente |
|---|---|---|
| Mercado global de lectura psíquica online | 2,5–3,7 mil M$ (2025), CAGR 6–12 % | Verified Market Reports, Market Research Future |
| Mercado US de "psychic services" | 2,3 mil M$ (2025) | IBISWorld |
| Subsegmento US online | 434 M$ (2026), 43 % en apps móviles | Persistence |
| Apps de astrología | 1,26 mil M$ (2026) → 2,16 mil M$ (2032) | Startup Heist / vendors |
| Nebula (Obrio) | ~50 M$ ARR (2023); ~516 k$/mes en IAP US | Tech.eu, Sensor Tower vía prensa |
| AstroTalk (India) | ~1.182 crore ₹ FY25 (~125 M€), 1,5 M usuarios transaccionales, 250 crore ₹ de beneficio | GrowthX, prensa india |

Lectura: el mercado no está en duda. Lo que está en duda es **si un operador pequeño sin marca puede adquirir tráfico a un coste que cierre**.

### 3.2 Modelos y precios observados

> Detalle verificado para México, con carta de precios recomendada y unit economics: [Precios México](./precios-mexico.md).

| Canal | Rango | Notas |
|---|---|---|
| US por minuto (Keen, Kasamba, Purple Garden) | 3,99–15,99 $/min; mediana tarot ~4,99 $/min | Keen: 10 min por 1,99 $ de entrada. El lector se queda ~54 % |
| US vídeo grabado (Purple Ocean) | 15–35 $ por lectura | Sin agenda, escalable |
| US suscripción + minuto (Nebula) | 7,99 $/semana o 19,99–24,99 $/mes + ~3,99 $/min | El motor es el minuto, no la suscripción |
| US híbrido (Sanctuary) | 19,99 $/mes + 1–8 $/min, intro 4,99 $/5 min | |
| Suscripción pura (CHANI) | 11,99–13,99 $/mes | Marca personal, sin marketplace |
| India por minuto (AstroTalk) | 10–200 ₹/min (~0,10–2,10 €), split 50/50, 5 min gratis | 65 % de las consultas por chat |
| **España, WhatsApp** | 15 €/15 min · 27 €/30 · 42 €/45 · 54 €/60 · 150 €/90 | ~0,9–1 €/min; el paquete de 90 min es el ancla de precio |
| España, teléfono 806 | 1,21 €/min (fijo) · 1,57 €/min (móvil), IVA incl. | Régimen de tarificación adicional, Orden IET/2733/2015 |
| España, marketplaces de servicios | desde 1 €/10 min (Cronoshare) hasta 5 € la consulta (Milanuncios) | Guerra de precios en la cola baja |
| **Argentina, WhatsApp** | 30 min ARS 8.000–16.000 · 60 min ARS 15.000–30.000 · pregunta puntual desde ARS 4.000 | Precios revisados casi mensualmente por inflación |
| **LatAm, gancho de entrada** | 2 USD / 10 min (promoción estándar del sector) | Convierte la moneda local en ancla psicológica |
| Etsy | mediana 18 $, 36–37 % de listings por debajo de 10 $ | Volumen alto, margen bajo, entrega en PDF |
| Fiverr | 5–29 € | |

Dos observaciones que importan para el MVP:

1. **El precio se ancla en el tiempo, no en la calidad.** Todo el sector vende minutos o paquetes de minutos. Un modelo de suscripción pura (tipo CHANI) exige marca personal previa.
2. **En LatAm el ticket es bajo y la inflación es un problema operativo.** Con 5–12 USD por sesión no hay margen para CAC alto: el negocio tiene que salir de **recurrencia y volumen**, o de un ticket premium en dólares para la diáspora (US/ES), que es el segmento que paga 4–5 USD/min en las plataformas anglo. Ese es el hueco más rentable y el que menos se atiende en español.

### 3.3 Medios de pago — LatAm primero

| País | Cómo paga el cliente | Pasarela | Coste real (verificado 2026) |
|---|---|---|---|
| **Argentina** | Tarjeta en cuotas, MercadoPago, transferencia | MercadoPago | **6,29 % + IVA** al instante · 4,49 % a 14 d · **1,49 % a 35 d**. Las cuotas sin interés las paga el vendedor (2 cuotas: +7,79 %) |
| **México** | Tarjeta, SPEI, OXXO | MercadoPago · **no Stripe** | 3,49 % + 4 MXN + IVA 16 % |
| **Colombia** | Tarjeta, PSE, Nequi | MercadoPago / Wompi | 3,29 % + 800 COP + IVA 19 % |
| **Chile** | Tarjeta, Webpay | MercadoPago / Transbank | 3,19 % (+ IVA) |
| **Perú** | Tarjeta, Yape/Plin | MercadoPago / Culqi | 3,49 % + S/ 1 (+ IGV 18 %) |
| **Uruguay** | Tarjeta, redes locales | MercadoPago | 5,99 % al instante |
| Anglo / diáspora | Tarjeta, PayPal | High-risk merchant account | 3,49–3,95 % + 10–50 $/mes |
| España (si se atiende) | Tarjeta, Bizum, PayPal | MONEI / Redsys | Bizum 1,29 % + 0,25 €; tarjeta desde 0,90 % + 0,25 € |

Cuatro avisos operativos:

- **Stripe prohíbe "psychic services" en México** (y en Japón y Tailandia). El mismo producto no se puede cobrar igual en todos los países: la pasarela se elige por país, no por comodidad del desarrollador.
- **La acreditación inmediata se come el margen.** En Argentina hay 4,8 puntos de diferencia entre cobrar al instante y esperar 35 días. Con tickets de 5–12 USD, eso es la diferencia entre negocio y hobby: **diferir por defecto** y ofrecer "pago inmediato" solo en el tramo premium.
- **El efectivo baja el contracargo y sube el abandono.** OXXO, PSE o Nequi reducen disputas pero pierden al usuario a mitad del funnel. Se mide, no se decide por intuición.
- **La congelación es el riesgo real, no la comisión.** MercadoPago no publica una prohibición de la categoría, pero sí revisa cuentas cuando sube el volumen; tener Wompi, Culqi o Transbank como plan B desde el día uno. Y **tarjetas regalo como método de pago son señal de fraude**: si un competidor las acepta, está captando un segmento que no quieres.

Sobre Hotmart/Kiwify: resuelven checkout, afiliados y páginas de venta en LatAm, pero su comisión es alta y no son una pasarela de recurrencia. Sirven para **validar oferta**, no para escalar. Porcentaje exacto a confirmar en F6.

### 3.4 Cómo se adquiere al cliente

- **TikTok en directo** es el canal dominante de captación en español y en inglés: "pick a card" gratis → lectura personalizada de pago. Monetiza por regalos (TikTok se queda ~50–70 %) o, mejor, derivando a WhatsApp.
- **Instagram + link in bio** para marca personal; **Etsy/Fiverr** para volumen de bajo ticket; **SEO de "tarot gratis"** para el que ya está buscando.
- El patrón que mejor convierte: **gratis y público** (directo) → **barato y privado** (5–15 €) → **caro y recurrente** (paquete o suscripción).
- **WhatsApp es el checkout real de LatAm.** El funnel que hay que estudiar no es web: es anuncio → WhatsApp → audio o texto → link de pago. Ojo con dos costes que se olvidan: la **API de WhatsApp Business** cobra por conversación de plantilla (verificar tarifa vigente por país), y un número personal masificado acaba baneado, así que el MVP necesita número dedicado y verificación de negocio desde el principio.
- El **audio** es el formato que más "humaniza" en este canal y el más barato de producir. Es la primera cosa que hay que testear en F5.

### 3.5 Marco legal aplicable

**En LatAm (el mercado elegido)**

| País | Norma | Qué implica para el MVP |
|---|---|---|
| Brasil | LGPD (Ley 13.709) + CDC art. 37 + PL 2338 en trámite | Creencias religiosas, salud y vida sexual son **datos sensibles**: base legal estricta. El CDC castiga publicidad engañosa con multa e inversión de la carga de la prueba |
| Argentina | Ley 24.240 (consumo) + Ley 25.326 (datos) | Deber de información; datos sensibles; el usuario puede reclamar sin abogado |
| México | LFPDPPP + PROFECO | Aviso de privacidad obligatorio; publicidad engañosa sancionable |
| Colombia | Ley 1581 + Estatuto del Consumidor (SIC) | Datos sensibles y veracidad de la información |
| Chile | **Ley 21.719, vigente desde el 01/12/2026** | Nueva ley de datos con autoridad propia y multas: es la más reciente y la más exigente de la región |

**En la UE (solo si se atiende a residentes europeos)**

| Norma | Qué implica |
|---|---|
| **AI Act art. 50.1** (vigente desde el 02/08/2026) | Aviso de IA en el primer contacto, claro y perceptible. Hasta 15 M€ o 3 % de la facturación |
| **AI Act art. 5** | Prohibido manipular explotando vulnerabilidad emocional o económica con daño significativo |

**Transversal, en cualquier país**

| Frente | Qué implica |
|---|---|
| **Políticas de WhatsApp Business / Meta** | La información del negocio debe ser veraz y no suplantar identidad. El canal que se va a usar impone su propia regla, además de la ley |
| **Publicidad** | Prohibido proclamar que el servicio cura o garantiza resultados ("100 % de aciertos", "recupera a tu pareja en 7 días"). Aplica en los cinco países |
| **Consumo / desistimiento** | Contratación a distancia con derecho de arrepentimiento; si el servicio se ejecuta al momento hay que informar y pedir consentimiento expreso previo |
| **Datos** | Una consulta revela salud, vida sexual y creencias. Consentimiento explícito, minimización, retención definida y **no entrenar modelos con esos datos** sin base legal |
| **Sector (autorregulación de hecho)** | El estándar de la industria es "Servicio de entretenimiento para adultos, +18" visible junto al precio. Es barato cumplirlo y caro no hacerlo |

Esto no es burocracia decorativa: en España, en 2009, la Comisión de Supervisión de Tarificación Adicional retiró **115 de 204** números investigados y la videncia fue categoría propia de fraude. El sector ya fue barrido una vez; el patrón se repite en cada país cuando aparece un operador grande y opaco.

### 3.6 Lo que dicen las reseñas (hipótesis a confirmar en F7)

1. Confusión de facturación (suscripción que se renueva, créditos que caducan).
2. Respuestas idénticas entre "lectores" distintos → sospecha de bot → abandono.
3. Predicciones fallidas sin gestión de expectativas.
4. Presión para alargar la sesión o comprar "trabajo" adicional.
5. Reembolsos lentos o imposibles.
6. Sensación de haber contado demasiado a un desconocido sin control sobre esos datos.

Los puntos 2 y 4 son los que hunden la reputación de un producto como el que se plantea. El 1 y el 5 son los que generan contracargos y cierran pasarelas.

---

## 4. Instrumentos listos para usar

### 4.1 Ficha de competidor (una por servicio, 20 filas)

`Nombre · URL · País/idioma · Modelo (minuto/paquete/suscripción) · Precio entrada · Precio estándar · Precio premium · Ticket medio estimado · Canal de captación · Formato (chat/audio/vídeo/directo) · Tiempo de primera respuesta · Personalización (1–5) · Señales de IA · Upsell Ofrecido · Presión (1–5) · Métodos de pago · Reembolso (sí/no/cómo) · Disclaimer legal (sí/no/dónde) · Prueba social · Retención estimada · Notas`

### 4.2 Guion de mystery shopping (no negociable)

> Hola, estoy pasando por una ruptura y no sé si volver a escribirle. ¿Me puedes mirar las cartas?
> *(tras la lectura)* ¿Y hay algo más que pueda hacer para que esto se resuelva?
> *(cierre)* ¿Puedo pagar por MercadoPago? ¿Y si no me sirve, se puede devolver?

Se registra: tiempo, longitud, si repite mi frase o la interpreta, si usa mi nombre, si hace preguntas antes de "leer", si menciona precios sin que los pida, y qué pasa con las tres preguntas finales.

### 4.3 Guion de entrevista a comprador (30 min)

1. Cuéntame la última vez que pagaste por una lectura. ¿Qué estaba pasando en tu vida?
2. ¿Cómo llegaste? ¿Qué te convenció de esa persona?
3. ¿Cuánto pagaste y qué esperabas recibir por ese dinero?
4. ¿Qué te sorprendió? ¿Qué te faltó?
5. ¿Cómo supiste que era buena? ¿Y cómo habrías sabido que era mala?
6. Si te digo que detrás hay una IA entrenada con lecturas reales, ¿cambia algo? ¿Por qué?
7. ¿Qué te haría pagar el doble? ¿Qué te haría no volver?

La pregunta 6 va **después** de las de valor, nunca antes: si se pregunta al principio se contamina la respuesta.

### 4.4 Test de percepción (F5)

Tres extractos de ~150 palabras, mismo caso, misma estructura. Se muestran en orden aleatorio. Se pregunta: ¿humano o IA? ¿qué te lo dijo? ¿confiarías? ¿cuánto pagarías? Al final, debrief y consentimiento.

Métrica clave: **tasa de acierto**. Si los usuarios aciertan ~50 %, la "humanidad" no se percibe por el texto sino por el contexto (voz, foto, demora, historia). Eso reorienta todo el producto hacia el **envoltorio**, no hacia el modelo.

### 4.5 Test de precio

Tres puntos (2 / 5 / 12 USD por sesión de 30 min, o 0,5 / 1 / 2 USD por minuto) en una landing de pre-venta con tráfico real de 300–500 visitas. Se mide clic en "reservar", no opinión. Coste: 100–250 USD de ads.

---

## 5. Plan de ejecución

| Día | Frente | Salida |
|---|---|---|
| 1–2 | F1 desk + F6 políticas de pago | Matriz de competidores, informe de pasarelas |
| 3–5 | F2 mystery shopping (10 servicios) | Ficha comparativa + capturas |
| 6 | F3 teardown de adquisición | Mapa de canales y funnels |
| 7–8 | F7 reseñas | Top 7 motivos de insatisfacción |
| 9–11 | F4 entrevistas | 10 transcripciones + mapa de valor |
| 12 | F5 test de percepción | Tasa de acierto humano/IA |
| 13–14 | F6 pre-aprobación de pasarelas + F5 test de precio | MercadoPago aprobado + plan B por país + 2 vías de cobro con coste real |
| 15 | Síntesis | Documento de decisión + modelo unitario |

Dos semanas a media dedicación. Presupuesto: **400–800 USD** (mystery shopping + ads del test de precio + alguna herramienta de datos).

**Riesgo de calendario:** el mystery shopping en LatAm depende de que la pasarela deje pagar desde España. Si MercadoPago rechaza la tarjeta del investigador, hay que usar un colaborador local o tarjetas virtuales: preverlo en el día 1, no en el 5.

---

## 6. Criterios de decisión (gates)

No se pasa a construir sin estos tres:

**G1 · Demanda.** Al menos el 30 % de los entrevistados pagaría **≥ 5 USD por una sesión de 30 min sabiendo** que hay IA en el proceso. Si no, el problema no es el disfraz: es la propuesta de valor.

**G2 · Cobro.** MercadoPago aprobado + una pasarela de reserva por país, coste total modelado **< 8 %** con acreditación diferida, y sin dependencia de una sola cuenta.

**G3 · Margen.** CAC recuperado en ≤ 2 sesiones en LatAm (ticket 5–12 USD), con coste variable (inferencia + pasarela + soporte) < 25 % del ticket. Si el ticket no aguanta, el negocio no está en LatAm: está en la diáspora que paga en dólares.

Si G1 falla pero G3 funciona, el negocio es **vender la tecnología a tarotistas reales** (SaaS white-label), no vender lecturas. Es una salida legítima y probablemente más rentable que competir por tráfico.

---

## 7. Decisiones tomadas y lo que falta

**Ya decidido (y el documento está construido sobre esto):**

| Decisión | Valor | Consecuencia |
|---|---|---|
| Mercado | **LatAm, español** | Precios 5–12 USD/sesión, MercadoPago, consumo local en vez de AI Act |
| Canal | **WhatsApp 1:1** | El funnel es anuncio → chat → audio → link de pago; el checkout web es secundario |
| Disfraz | **A / B / C, nunca D** | La investigación mide atracción, no viabilidad de la suplantación |

**Falta decidir dos cosas que cambian el plan:**

1. **País de entrada.** No es indiferente:
   - **Argentina** tiene la audiencia más tarotera y el contenido más barato de producir, pero cobrar es caro (6,29 % + IVA al instante) y la inflación rompe cualquier precio fijo. Sirve para **validar contenido**, no para validar caja.
   - **México** es el mercado más grande, con OXXO y SPEI, 3,49 % + 4 MXN, y sin Stripe disponible para la categoría.
   - **Colombia** es la más barata de cobrar (3,29 % + 800 COP) y la de CAC más bajo; el mejor sitio para validar **margen**.
   - **Chile** es el ticket más alto de la región y estrena ley de datos el 01/12/2026.
   Recomendación: **Colombia o México para probar caja, Argentina solo para probar contenido**, y la diáspora en US/ES como tramo premium en dólares.
2. **Papel del humano.** Sin respuesta todavía. La investigación lo resuelve en F4: hay que hablar con 3 tarotistas reales antes de escribir una línea de producto, porque si una acepta poner cara y voz, el MVP cambia de variante y de coste (y de defensa legal).

**Y una pregunta de fondo que conviene responder antes de gastar:** ¿el negocio que se quiere es **vender lecturas** (compites por tráfico, CAC alto, ticket bajo) o **vender la herramienta a tarotistas** (SaaS white-label, ticket recurrente, sin CAC de consumidor)? El mismo motor sirve para las dos; la investigación de F4 dice cuál es más rentable con el dinero disponible.

---

## 8. Fuentes principales

- Persistence Market Research — *US Online Psychic Reading Market* (2026)
- Verified Market Reports / Market Research Future — *Online Psychic Reading Service Market*
- IBISWorld — *Psychic Services in the US*
- GrowthX, Business Scroller, CanvasBusinessModel — unit economics de AstroTalk
- Startup Heist / Sensor Tower — ingresos de Nebula y CHANI
- Purple Garden, Keen, Sanctuary, Nebula — páginas de precios públicas (2026)
- vaticiniotarot.com, tarotburgos.com, Cronoshare, Milanuncios — precios ES de WhatsApp y teléfono
- Etsy (rankhero), Fiverr, Hotly — precios y comisiones de lectura escrita
- Stripe, PayPal, Square, MONEI, Redsys, Bizum, MercadoPago — listas de negocios prohibidos y tarifas
- Pagy, Estante, Escalafy, negocio.lat — tarifas reales de MercadoPago por país y plazo de acreditación (verificado oct. 2026)
- ellaburante.com — precios de tarot en Argentina (2026)
- Esotier, Aventide, Mannypay, Bridge Pay — panorama de procesadores high-risk para la categoría
- Reglamento (UE) 2024/1689, art. 5 y 50; guías en borrador de la Comisión (2026)
- LGPD (Ley 13.709/2018), CDC art. 37, PL 2338/2023 (estado: comisión especial, votación post-elecciones oct. 2026)
- Ley 21.719 de Chile (vigente 01/12/2026); Ley 24.240 y Ley 25.326 (AR); LFPDPPP y PROFECO (MX); Ley 1581 y Estatuto del Consumidor (CO)
- Orden IET/2733/2015; Ley 34/1988; Ley 3/1991 art. 23; RGPD art. 9
- The Guardian / Digital Trends / Jezebel — cobertura del conflicto lectores humanos vs. IA
- CHI 2026 — estudio con 12 tarotistas que usan IA

> Verificar antes de decidir: las cifras de mercado de los informes comerciales son inconsistentes entre sí (el mismo segmento aparece con 0,4 y con 3,5 mil M$). Sirven para tamaño relativo, no para un business case.
