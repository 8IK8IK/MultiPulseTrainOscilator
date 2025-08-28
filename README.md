# MultiPulseTrain

A TUI synthesizer for generating sounds through mathematical expressions, combining Pulse Train Waves and Bytebeat techniques.

## Description

MultiPulseTrain generates electronic sounds by evaluating mathematical expressions in real-time. Pulse Train Waves are periodic signals composed of repeated pulses, while bytebeat is a variant that operates with a module of 256.

Bytebeat is a specific form of pulse train wave synthesis that operates in the integer domain with a module of 256. The relationship between bytebeat and pulse train waves is that bytebeat is a particular implementation of pulse wave synthesis, where mathematical expressions are evaluated in integers and adjusted to byte values (0-255). This connection allows for creating complex rhythmic and tonal patterns with simple mathematical operations.

## Features

* Multiple oscillators: Run several expressions simultaneously
* Two operation modes:
  * Int Mode: For bitwise operations (>>, <<, &, |, ^) that produce more characteristic harmonic relationships
  * Float Mode: More granular harmonic richness, classic mathematical functions, bitwise shifting not implemented
* Programmable sequences: Define patterns to use in expressions. Since eval doesn't allow defining arrays for security reasons, sequences are defined globally and then imported using the get_seq() function
* Visualization: Shows the waveform in real-time with ASCII
* Flexible configuration: Adjust sample rate and modulo value

## Installation

```bash
pip install numpy sounddevice prompt_toolkit
```

## Usage

Run the synthesizer:

```bash
python MultiPulseTrain.py
```

## Basic Commands

| Command | Description | Example |
|---------|-------------|---------|
| ex [id] [expr] | Define expression | ex 0 t>>6\|t |
| on/off [id] | Control oscillator | on 0 |
| rate [val] | Sample rate | rate 22050 |
| mod [val] | Module value | mod 512 |
| type [int/float] | Operation mode | type float |
| seq [actions] | Manage sequences | seq new kick 1,0,0,0 |
| save/load [file] | Save/load state | save state.json |

