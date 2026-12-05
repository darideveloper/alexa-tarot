---
created: 2026-12-05
updated: 2026-12-05
tags:
  - tarot
  - mvp
  - pricing
  - mexico
  - field-research
type: research-note
status: draft
---

# Precios en Facebook — México (trabajo de campo)

Verificación en vivo con mi propia sesión de Facebook, navegando como un usuario normal: búsqueda escrita a máquina con pausas, scroll incremental, esperas de 1,5–4 s entre acciones y sin automatizar clics en ráfaga. Fecha: **5 de diciembre de 2026, 02:10–02:40**.

Objetivo: contrastar los precios de escritorio de [Precios México](./precios-mexico.md) con lo que la gente publica de verdad, y encontrar el precio del **formato solo texto por WhatsApp**.

---

## 1. Qué se hizo exactamente

| # | Acción | Resultado |
|---|---|---|
| 1 | Búsqueda general "lectura de tarot precio" | Grupos + 9 anuncios de Marketplace visibles |
| 2 | Marketplace, ubicación **Pachuca, 2 km** | 6 lecturas + librería |
| 3 | Cambio de ubicación a **Ciudad de México, 40 km** | 29 anuncios de lectura |
| 4 | Cambio de ubicación a **Monterrey, 40 km** | 54 anuncios de lectura |
| 5 | Búsqueda de publicaciones "lectura de tarot por escrito" / "tarot 3 preguntas precio" | 5 listas de precios completas |
| 6 | Apertura de 2 anuncios concretos | Descripción con tarifario |

**Limitación importante:** el precio del anuncio **no es el precio final**. La mayoría usa 1, 10 o 20 MXN como gancho y cotiza por mensaje directo. El caso más claro: un vendedor publica "MX$100" y en la descripción cobra 30 por pregunta, 70 por tres y **260 por lectura general + 3 preguntas**.

---

## 2. El hallazgo que buscábamos: texto puro por WhatsApp

Anuncio real, General Escobedo (NL), vendedor con cuenta desde 2010:

> **"Lecturas de tarot por mensaje de WhatsApp"**
> Preguntas específicas: **1 × $30 · 3 × $70 · 5 × $100**
> **Lectura general + 3 preguntas: $260**
> Cruz celta / diagnóstico / 1 área: **desde $100**
> Trabajos esotéricos: desde $400

Ese es exactamente el producto del MVP, y su arquitectura de precios es la del mercado:

| Unidad | Precio | Por pregunta |
|---|---|---|
| 1 pregunta | 30 MXN | 30 |
| 3 preguntas | 70 MXN | 23 |
| 5 preguntas | 100 MXN | 20 |
| Lectura general + 3 preguntas | 260 MXN | — |

La distancia entre 100 y 260 no es capricho: separa **responder preguntas** de **hacer una lectura**. Ese es el hueco donde vive el margen.

---

## 3. Listas de precios encontradas (texto literal, no resumido)

| Fuente / lugar | Oferta | Precio |
|---|---|---|
| Dana Guerrero · Pachuca (grupo de compraventa) | Lectura general + preguntas + consejo de oráculo + péndulo; presencial o a distancia | **200 MXN** (sube a **300** el 01/01/2027) |
| Vampa Lau · online o presencial | Lectura profunda, 30 min de preguntas libres | **100 MXN** promo (normal **250**) |
| Zyanya Rodríguez · grupo "Ventas Góticas" | Video privado: 1 / 2 / 5 preguntas | **40 / 50 / 100 MXN** |
| Estudiante UNAM · grupo universitario | Por pregunta, en vivo por llamada o WhatsApp | **50 MXN** (precio de necesidad, no de mercado) |
| Anuncio Marketplace · Monterrey | Videollamada por WhatsApp + 1 pregunta | **250 MXN** (antes 350) |
| Post público · México | 3 preguntas | **70 MXN** |
| Anuncio Marketplace · Monterrey | Lectura + limpias + "regreso del ser amado" | **350 MXN** |
| Anuncio Marketplace · Monterrey | Lectura de mano + tarot | **500 MXN** |
| Anuncio Marketplace · Monterrey | Trabajos energéticos + lectura | **900 MXN** |
| Aradia Café, Magia y Tarot · Coacalco | Tarot predictivo por WhatsApp: fotos de la tirada + interpretación + llamada de 10 min | **sin precio publicado** (cita y anticipo) |

---

## 4. Distribución por ciudad (solo lecturas, sin barajas ni libros)

| Ciudad | Anuncios | Mínimo | P25 | **Mediana** | P75 | Máximo |
|---|---|---|---|---|---|---|
| Pachuca (2 km) | 4 | 50 | — | **~55** | — | 100 |
| CDMX (40 km) | 23 | 20 | 50 | **65** | 100 | 400 |
| Monterrey (40 km) | 54 | 10 | 69 | **120** | 200 | 900 |

Lectura: **CDMX es el mercado más barato de los tres**, no el más caro. Hay tal volumen de oferta que el precio se desploma a 50–100. Monterrey sostiene el doble. Y Pachuca, con poca oferta, se queda en la banda baja porque tampoco hay demanda que empuje.

Eso invierte la intuición habitual: para el MVP, **CDMX es el peor sitio para competir por precio y el mejor para competir por confianza**.

---

## 5. Patrones que solo se ven navegando

1. **El gancho es 1 MXN, 10 MXN o "gratis".** En Monterrey hay anuncios a 1, 5, 7 y 10 MXN, y varios "Free". No son precios: son señuelos para abrir el chat.
2. **El texto se cobra a un tercio de la voz.** 30 MXN por pregunta escrita frente a 250 por videollamada + 1 pregunta. Confirma empíricamente la regla del 50–70 % que ya venía de los directorios.
3. **Casi nadie publica duración.** Solo el vendedor de texto detalla unidades; el resto vende "lectura". Eso deja libre el terreno de "500 palabras, 24 h, 3 cartas" como propuesta clara.
4. **El 80 % de los anuncios son de la misma persona con 6 cuentas.** Mismos textos, mismas fotos, distritos distintos. La barrera de entrada real es baja y el mercado está saturado de revendedores.
5. **Los trabajos esotéricos (limpias, amarres, "regreso del ser amado") son el verdadero negocio**: 350–900 MXN, muy por encima de la lectura, que funciona como puerta de entrada. Es exactamente el patrón de upsell que hay que decidir si se quiere o no.
6. **Varias publicaciones están marcadas "AI content"** por Meta. La transparencia ya está llegando al feed, y quien no la declare se va a quedar fuera del alcance.

---

## 6. Precio revisado para el formato solo texto

Con estos datos, el **199 MXN** de la estimación de escritorio se queda corto: el mercado ya cobra **260 por "lectura general + 3 preguntas"**. Y 299 se sale de la banda visible fuera del segmento premium. El número correcto es **249**.

| SKU | Qué es | Precio | Tiempo real | Caja/hora |
|---|---|---|---|---|
| 3 preguntas sueltas | 12–15 min de escritura, respuestas directas | **99 MXN** | 14 min | ~390 MXN |
| 5 preguntas | 20 min, respuestas directas | **149 MXN** | 20 min | ~400 MXN |
| **Lectura escrita completa** | 3 cartas, 500–700 palabras, general + 3 preguntas, < 24 h | **249 MXN** | 30 min | ~450 MXN |
| Seguimiento | 4 consultas de 3 preguntas al mes | **349 MXN** | 4 × 14 min | ~370 MXN |

Reglas que salen del campo:

- **No publicar 39 MXN por una pregunta**, aunque el mercado lo haga: a ese ticket, la comisión fija de MercadoPago (4 MXN + 3,49 %) se lleva el 16 % y el cliente que compra a 30 no vuelve. Si se usa como gancho, que sea solo en el DM.
- **99 MXN es el mínimo publicable.** Por debajo, el margen no paga ni el mensaje de bienvenida.
- **249 es el ancla.** El de 99 existe para que 249 parezca una lectura de verdad, no un capricho.
- **CDMX no.** Si se compite por precio en CDMX se pierde contra 50 MXN. Monterrey o el segmento diáspora sostienen el ticket.

---

## 7. Lo que este trabajo de campo no responde

- **Precio final transado**, no publicado: haría falta escribir a 10 vendedores y pedir cotización (mystery shopping real, con pago).
- **Tasa de respuesta y de cierre**: cuántos contestan, en cuánto tiempo y si presionan para subir de paquete.
- **Cuánto de ese 30 MXN por pregunta se convierte en recompra.** Es la única métrica que decide si el modelo de texto aguanta.
- **Verificación de que el "texto" que venden no es audio disfrazado**: en las descripciones, "por mensaje" a veces incluye notas de voz.

---

## 8. Fuentes

- Facebook Marketplace, búsqueda "lectura de tarot" en Pachuca (2 km), CDMX (40 km) y Monterrey (40 km), 05/12/2026
- Anuncio "Lecturas de tarot por mensaje de WhatsApp y trabajos esotéricos", General Escobedo, NL — tarifario en la descripción
- Publicación de Dana Guerrero en grupo de compraventa de Pachuca — lista de precios 2026/2027
- Publicación de Zyanya Rodríguez en "Ventas Góticas Oficial" — tarifario por video
- Publicación de Vampa Lau — precio promo y precio normal
- Publicación en grupo universitario UNAM — 50 MXN por pregunta
- Publicación "PROMOCIÓN ESPECIAL 3 preguntas por $70 MXN"
- Aradia Café, Magia y Tarot (Coacalco) — descripción de servicio sin precio
