# MultiPulseTrain

Un sintetizador TUI para generar sonidos mediante expresiones matemáticas, combinando técnicas de Pulse Train Waves y Bytebeat.

## Descripción

MultiPulseTrain genera sonidos electrónicos evaluando expresiones matemáticas en tiempo real. Las Pulse Train Waves son señales periódicas compuestas por pulsos repetidos, mientras que el bytebeat es una variante que opera con módulo de 256.

El bytebeat es una forma específica de síntesis de pulse train waves que opera en el dominio entero con un módulo de 256. La relación entre bytebeat y pulse train waves es que el bytebeat es una implementación particular de la síntesis de ondas de pulso, donde las expresiones matemáticas se evalúan en enteros y se ajustan a valores de byte (0-255). Esta conexión permite crear patrones rítmicos y tonales complejos con operaciones matemáticas simples.

## Características

* Múltiples osciladores: Ejecuta varias expresiones simultáneamente
* Dos modos de operación:
  * T Int: Para operaciones bit a bit (>>, <<, &, |, ^) que producen relaciones armónicas más características
  * T Float: Riqueza armónica más granular, funciones matematicas clasicas, no se implemento desplazamiento de bits.
* Secuencias programables: Define patrones para usar en expresiones. Debido a que eval no permite definir arrays por razones de seguridad, las secuencias se definen globalmente para luego importarlas usando la función get_seq().
* Visualización: Muestra la forma de onda en tiempo real con ASCII
* Configuración flexible: Ajusta tasa de muestreo y valor de módulo

## Instalación

```bash
pip install numpy sounddevice prompt_toolkit
```

## Uso

Ejecuta el sintetizador:

```bash
python MultiPulseTrain.py
```

## Comandos básicos

| Comando | Descripción | Ejemplo |
|---------|-------------|---------|
| ex [id] [expr] | Define expresión | ex 0 t>>6\|t |
| on/off [id] | Controla oscilador | on 0 |
| rate [val] | Tasa de muestreo | rate 22050 |
| mod [val] | Valor de módulo | mod 512 |
| type [int/float] | Modo de operación | type float |
| seq [acciones] | Gestiona secuencias | seq new kick 1,0,0,0 |
| save/load [archivo] | Guarda/carga estado | save estado.json |
