"""Gera o som de conclusão (WAV 16 bits, 44,1 kHz, mono) a partir de tons senoidais.

Uso: python tools/make_sounds.py
"""
import math
import os
import struct
import wave

RATE = 44100
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "addon", "globalPlugins", "terminalViewNVDA", "sounds")

# nome: lista de (frequência Hz, duração ms); 0 Hz = pausa
SOUNDS = {
	"complete": [(660, 90), (0, 30), (990, 140)],  # dois toques subindo: resposta pronta
}


def tone(freq, ms, volume=0.35):
	n = int(RATE * ms / 1000)
	fade = max(1, int(RATE * 0.008))
	for i in range(n):
		if freq == 0:
			yield 0
			continue
		env = min(1.0, i / fade, (n - i) / fade)
		yield int(32767 * volume * env * math.sin(2 * math.pi * freq * i / RATE))


def write(name, parts):
	os.makedirs(OUT, exist_ok=True)
	path = os.path.join(OUT, name + ".wav")
	with wave.open(path, "wb") as w:
		w.setnchannels(1)
		w.setsampwidth(2)
		w.setframerate(RATE)
		w.writeframes(b"".join(struct.pack("<h", s) for f, ms in parts for s in tone(f, ms)))
	return path


if __name__ == "__main__":
	for name, parts in SOUNDS.items():
		print(write(name, parts))
