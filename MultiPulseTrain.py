import os
import time
import numpy as np
import sounddevice as sd
from threading import Thread, Lock, Event
from prompt_toolkit import prompt
import shutil
import json
import math
import traceback

# Enhanced global state
sample_rate = 44100
modulo = 256
running = True
signal_type = "int"
osciladores = [{"id": 0, "expr": "t>>6|t", "active": True}]
draw_chars = "▁▂▃▄▅▆▇█"
error_messages = []
state_lock = Lock()
sequences = {}
audio_restart = Event()  # Evento para reiniciar audio

# Robust safe eval with advanced math functions
def safe_eval(expr, t):
    try:
        if signal_type == "int":
            t_eval = t.astype(np.uint32)
        else:
            t_eval = t.astype(np.float32)

        # Función vectorizada para acceder a secuencias
        def get_seq(seq_name, indices):
            if seq_name in sequences:
                seq = sequences[seq_name]
                if len(seq) == 0:
                    return np.zeros_like(indices, dtype=np.float32)
                
                # Convertir índices a enteros y aplicar módulo
                indices_int = indices.astype(np.int32)
                valid_indices = indices_int % len(seq)
                
                # Crear array de valores de secuencia usando indexación vectorizada
                seq_arr = np.array(seq, dtype=np.float32)
                return seq_arr[valid_indices]
            return np.zeros_like(indices, dtype=np.float32)

        # Funciones avanzadas para modo float
        def sawtooth(x):
            return 2 * (x - np.floor(0.5 + x))
        
        def square(x, duty=0.5):
            return np.where((x % 1) < duty, 1, -1)
        
        def pulse(x, width=0.1):
            return np.where((x % 1) < width, 1, -1)
        
        local_vars = {
            "t": t_eval,
            "sin": np.sin, "cos": np.cos, "tan": np.tan,
            "asin": np.arcsin, "acos": np.arccos, "atan": np.arctan,
            "atan2": np.arctan2,
            "sinh": np.sinh, "cosh": np.cosh, "tanh": np.tanh,
            "asinh": np.arcsinh, "acosh": np.arccosh, "atanh": np.arctanh,
            "log": np.log, "log10": np.log10, "log2": np.log2, "log1p": np.log1p,
            "exp": np.exp, "expm1": np.expm1, "sqrt": np.sqrt,
            "ceil": np.ceil, "floor": np.floor, "trunc": np.trunc,
            "round": np.round, "sign": np.sign,
            "pi": np.pi, "e": np.e, "tau": 2 * np.pi,
            "radians": np.radians, "degrees": np.degrees,
            "abs": abs,
            "mod": lambda x, y: x % y,
            "random": np.random.rand,
            "get_seq": get_seq,  # Función vectorizada
            "sawtooth": sawtooth,
            "square": square,
            "pulse": pulse,
            "clamp": lambda x, a, b: np.clip(x, a, b),
            "freq": lambda note: 440 * 2**((note - 69) / 12),
            "note": lambda name: {
                'C': 60, 'C#': 61, 'Db': 61, 'D': 62, 'D#': 63, 'Eb': 63,
                'E': 64, 'F': 65, 'F#': 66, 'Gb': 66, 'G': 67, 'G#': 68,
                'Ab': 68, 'A': 69, 'A#': 70, 'Bb': 70, 'B': 71
            }.get(name, 60),
            "pow": np.power  # Añadido para resolver el error
        }

        result = eval(expr, {"__builtins__": {}}, local_vars)
        
        if isinstance(result, (int, float)):
            result = np.full_like(t, result, dtype=np.float32)
        else:
            result = result.astype(np.float32)
        
        result = np.nan_to_num(result)
        result = (result % modulo) / (modulo / 2.0) - 1.0
        return np.clip(result, -1.0, 1.0)
    
    except Exception as e:
        error_msg = f"Eval error in '{expr}': {str(e)}"
        error_messages.append(error_msg)
        return np.zeros_like(t, dtype=np.float32)

# Waveform visualization
def waveform_to_ascii(waveform, width=50):
    if len(waveform) == 0:
        return ""
    
    step = max(1, len(waveform) // width)
    segment = waveform[::step]
    if len(segment) == 0:
        return ""
    
    scaled = np.clip(((segment + 1) / 2) * (len(draw_chars) - 1), 0, len(draw_chars) - 1)
    return "".join(draw_chars[int(i)] for i in scaled)

# Audio processing thread
def play_audio():
    global running
    blocksize = 1024
    t_global = 0
    current_sample_rate = sample_rate
    
    def callback(outdata, frames, time_info, status):
        nonlocal t_global
        try:
            t = np.arange(t_global, t_global + frames, dtype=np.float32)
            signal = np.zeros(frames, dtype=np.float32)
            active_count = 0
            
            with state_lock:
                for osc in osciladores:
                    if osc.get("active", True):
                        signal += safe_eval(osc["expr"], t)
                        active_count += 1
            
            if active_count > 0:
                signal = signal / active_count
            outdata[:] = np.clip(signal, -1, 1).reshape(-1, 1)
            t_global += frames
        except Exception as e:
            error_messages.append(f"Audio callback error: {str(e)}")
            outdata[:] = np.zeros((frames, 1), dtype=np.float32)
    
    try:
        print("Iniciando motor de audio...")
        
        # Crear stream sin contexto "with" para poder reiniciarlo
        stream = sd.OutputStream(
            channels=1, 
            callback=callback, 
            samplerate=current_sample_rate, 
            blocksize=blocksize,
            dtype='float32'
        )
        stream.start()
        print(f"Audio iniciado correctamente a {current_sample_rate}Hz")
        
        while running:
            # Verificar si necesitamos reiniciar el audio
            if audio_restart.is_set():
                with state_lock:
                    new_sample_rate = sample_rate
                
                if new_sample_rate != current_sample_rate:
                    print(f"Reiniciando audio a {new_sample_rate}Hz...")
                    stream.stop()
                    stream.close()
                    
                    # Crear nuevo stream con nueva tasa de muestreo
                    stream = sd.OutputStream(
                        channels=1, 
                        callback=callback, 
                        samplerate=new_sample_rate, 
                        blocksize=blocksize,
                        dtype='float32'
                    )
                    stream.start()
                    current_sample_rate = new_sample_rate
                    print(f"Audio reiniciado a {new_sample_rate}Hz")
                
                audio_restart.clear()
            
            time.sleep(0.1)
            
    except Exception as e:
        error_messages.append(f"Audio init error: {str(e)}")
        print(f"Error crítico en audio: {e}")
        running = False
    finally:
        if 'stream' in locals() and stream.active:
            stream.stop()
            stream.close()

# Interactive UI with sequence editing
def live_ui():
    global running, sample_rate, modulo, signal_type
    try:
        width = shutil.get_terminal_size((80, 20)).columns - 25
    except:
        width = 50
    t_graph = np.arange(0, min(2048, sample_rate//2), dtype=np.float32)

    if not sequences:
        sequences["kick"] = [1, 0, 0, 0, 1, 0, 0, 0]
        sequences["melody"] = [0, 2, 4, 5, 7, 5, 4, 2]

    while running:
        try:
            os.system('cls' if os.name == 'nt' else 'clear')
            print("\033[1;36m🎛️  Bytebeat Synth - PulseTrainMultiOscilator\033[0m")
            print(f"🎚 \033[33mSample Rate:\033[0m {sample_rate} | \033[33mModulo:\033[0m {modulo} | \033[33mType:\033[0m {signal_type}")
            print(f"🎚 \033[33mActive Oscs:\033[0m {sum(osc.get('active', True) for osc in osciladores)}/{len(osciladores)}\n")
            
            print("\033[1;35m🎵 Oscillators:\033[0m")
            mix = np.zeros_like(t_graph)
            
            with state_lock:
                for osc in osciladores:
                    active = "✓" if osc.get("active", True) else "✗"
                    color = "\033[32m" if osc.get("active", True) else "\033[31m"
                    waveform = safe_eval(osc["expr"], t_graph)
                    mix += waveform
                    print(f"{color}[{osc['id']}{active}]\033[0m {osc['expr']}")
                    print("    " + waveform_to_ascii(waveform, width) + "\n")

            print("\033[1;34m🎶 Master Mix:\033[0m")
            print("    " + waveform_to_ascii(mix / max(1, len(osciladores)), width) + "\n")
            
            if sequences:
                print("\033[1;33m🎼 Sequences:\033[0m")
                for name, values in list(sequences.items())[:3]:
                    print(f"  {name}: {values}")
                if len(sequences) > 3:
                    print(f"  ... and {len(sequences)-3} more")
                print()
            
            if error_messages:
                print("\033[1;31m❌ Errors:\033[0m")
                for msg in error_messages[-3:]:
                    print(f" • {msg}")
                print()
            
            print("\033[1;33mCommands:\033[0m")
            print(" ex [id] [expr] | on/off [id] | del [id] | rate [val]")
            print(" mod [val] | type [int|float] | save [file] | load [file]")
            print(" seq [new, edit, del, list] ... | quit")
            print("Ejemplos válidos:")
            print(" ex 0 (t * pow(2, get_seq('melody', (t>>12)%8)) / 12.0) & 128")  # Expresión corregida
            print(" ex 1 (t>>7 | t>>9) * get_seq('rhythm', (t>>14)%8) & 64")
            
            try:
                cmd = prompt("\033[1;37m>\033[0m ")
            except (EOFError, KeyboardInterrupt):
                running = False
                break

            try:
                parts = cmd.split()
                if not parts:
                    continue
                    
                if parts[0] == "ex" and len(parts) >= 3:
                    idx = int(parts[1])
                    expr = " ".join(parts[2:])
                    with state_lock:
                        found = False
                        for osc in osciladores:
                            if osc["id"] == idx:
                                osc["expr"] = expr
                                found = True
                                break
                        if not found:
                            osciladores.append({"id": idx, "expr": expr, "active": True})
                
                elif parts[0] in ("on", "off") and len(parts) >= 2:
                    idx = int(parts[1])
                    state = parts[0] == "on"
                    with state_lock:
                        for osc in osciladores:
                            if osc["id"] == idx:
                                osc["active"] = state
                                break
                
                elif parts[0] == "rate" and len(parts) >= 2:
                    new_rate = max(400, min(192000, int(parts[1])))
                    with state_lock:
                        sample_rate = new_rate
                    audio_restart.set()  # Solicitar reinicio de audio
                    error_messages.append(f"Sample rate cambiado a {new_rate}. Reiniciando audio...")
                
                elif parts[0] == "mod" and len(parts) >= 2:
                    modulo = max(1, float(parts[1]))
                
                elif parts[0] == "del" and len(parts) >= 2:
                    del_id = int(parts[1])
                    with state_lock:
                        osciladores[:] = [osc for osc in osciladores if osc["id"] != del_id]
                
                elif parts[0] == "type" and len(parts) >= 2:
                    new_type = parts[1].lower()
                    if new_type in ("int", "float"):
                        signal_type = new_type
                    else:
                        error_messages.append("Type must be 'int' or 'float'")
                
                elif parts[0] == "save" and len(parts) >= 2:
                    with open(parts[1], "w") as f:
                        data = {
                            "osciladores": osciladores,
                            "sequences": sequences,
                            "sample_rate": sample_rate,
                            "modulo": modulo,
                            "signal_type": signal_type
                        }
                        json.dump(data, f, indent=2)
                    error_messages.append(f"Saved state to {parts[1]}")
                
                elif parts[0] == "load" and len(parts) >= 2:
                    try:
                        with open(parts[1], "r") as f:
                            data = json.load(f)
                        with state_lock:
                            osciladores[:] = data["osciladores"]
                            sequences.clear()
                            sequences.update(data["sequences"])
                            sample_rate = data["sample_rate"]
                            modulo = data["modulo"]
                            signal_type = data["signal_type"]
                        audio_restart.set()  # Solicitar reinicio de audio
                        error_messages.append(f"Loaded state from {parts[1]}. Reiniciando audio...")
                    except Exception as e:
                        error_messages.append(f"Load error: {str(e)}")
                
                elif parts[0] == "seq":
                    if len(parts) < 2:
                        error_messages.append("Comandos: seq new <name> <val1,val2,...> | seq edit <name> <index> <value> | seq del <name> | seq list")
                        continue

                    subcmd = parts[1]
                    if subcmd == "new" and len(parts) >= 4:
                        name = parts[2]
                        try:
                            values = list(map(float, parts[3:]))
                            sequences[name] = values
                            error_messages.append(f"Sequence '{name}' created: {values}")
                        except Exception as e:
                            error_messages.append(f"Error creating sequence: {str(e)}")

                    elif subcmd == "edit" and len(parts) == 5:
                        name = parts[2]
                        try:
                            idx = int(parts[3])
                            value = float(parts[4])
                            if name in sequences:
                                if idx < len(sequences[name]):
                                    sequences[name][idx] = value
                                    error_messages.append(f"Edited sequence '{name}': index {idx} = {value}")
                                else:
                                    error_messages.append(f"Index {idx} out of range. Sequence has {len(sequences[name])} values.")
                            else:
                                error_messages.append(f"Sequence '{name}' not found.")
                        except Exception as e:
                            error_messages.append(f"Edit error: {str(e)}")

                    elif subcmd == "del" and len(parts) == 3:
                        name = parts[2]
                        if name in sequences:
                            del sequences[name]
                            error_messages.append(f"Sequence '{name}' deleted")
                        else:
                            error_messages.append(f"Sequence '{name}' not found.")

                    elif subcmd == "list":
                        if sequences:
                            error_messages.append("Sequences:")
                            for name, values in sequences.items():
                                error_messages.append(f"  {name}: {values}")
                        else:
                            error_messages.append("No sequences defined")
                
                elif parts[0] == "quit":
                    running = False
                
                else:
                    error_messages.append(f"Unknown command: {cmd}")
                    
            except Exception as e:
                error_messages.append(f"Command error: {str(e)}")
        
        except Exception as e:
            error_messages.append(f"UI error: {str(e)}")
            time.sleep(1)

# Launch the application
if __name__ == "__main__":
    print("Iniciando sintetizador Bytebeat...")
    
    try:
        default_device = sd.default.device
        print(f"Dispositivo de audio: {sd.query_devices(default_device[1])['name']}")
    except:
        print("Usando dispositivo de audio por defecto del sistema")
    
    audio_thread = Thread(target=play_audio, daemon=True)
    audio_thread.start()
    
    time.sleep(0.5)
    
    print("Iniciando interfaz de usuario...")
    live_ui()
    
    running = False
    audio_restart.set()  # Asegurar que el hilo de audio se detenga
    audio_thread.join()
    print("Saliendo del sintetizador.")
