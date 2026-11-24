"""Rebuild original synthesized ambience; no external sound recordings are used."""

import math
import random
import struct
import wave
from pathlib import Path


def main() -> None:
    output = Path(__file__).resolve().parents[1] / "game/assets/audio"
    output.mkdir(exist_ok=True)
    rng = random.Random(402)
    for name, seconds in (("footstep", 0.18), ("coast", 8.0), ("roomtone", 8.0)):
        samples = []
        smooth = 0.0
        for index in range(int(22050 * seconds)):
            time = index / 22050
            noise = rng.uniform(-1, 1)
            smooth = smooth * 0.95 + noise * 0.05
            if name == "footstep":
                amplitude = noise * 0.12 + math.sin(2 * math.pi * 110 * time) * 0.32
                amplitude *= math.exp(-time * 32) * min(1, time * 400)
            else:
                edge = min(1, time / 0.3, (seconds - time) / 0.3)
                amplitude = smooth * (0.6 if name == "coast" else 0.12)
                amplitude *= (0.65 + 0.35 * math.sin(time * math.pi / 4) ** 2) * edge
            samples.append(struct.pack("<h", int(max(-1, min(1, amplitude)) * 32767)))
        with wave.open(str(output / (name + ".wav")), "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(22050)
            audio.writeframes(b"".join(samples))


if __name__ == "__main__":
    main()
