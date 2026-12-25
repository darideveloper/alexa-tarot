# Precios terminados en 5 y Una pregunta pagada

Decided: 2026-12-25

Because: una sola regla de precio (termina en 5) hace el catálogo
reconocible y auditable en cualquier superficie, y un producto de
entrada pagado ($45) filtra curiosos y deja dato de pago desde la
primera compra, en vez de regalar la muestra.

Alternatives: escalera redondeando hacia arriba; mantener la muestra
gratis una vez por número como Spread `is_sample`; precios abiertos
editables sin regla.

Consequence: la escalera oficial es 45/125/195/295/395, sembrada por
`seed_products` desde `PRODUCT_CATALOG`; `Product.clean()` rechaza
precios no terminados en 5, los prompts nunca llevan montos (test
guard) y no existe el concepto muestra en modelos ni en datos.
