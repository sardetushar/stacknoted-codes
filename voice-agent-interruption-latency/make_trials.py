import struct
import wave

RATE = 16000  # frames per second, two channels per frame


def tone(frame, half_period, amplitude):
    if (frame // half_period) % 2 == 0:
        return amplitude
    return -amplitude


def write_trial(path, old_end_ms, recovery_ms):
    audio = bytearray()
    for frame in range(2 * RATE):
        ms = frame * 1000 // RATE
        caller = 0
        agent = 0
        if 500 <= ms < 800:
            caller = tone(frame, 32, 2000)
        if 100 <= ms < old_end_ms:
            agent = tone(frame, 40, 1500)
        elif recovery_ms is not None and recovery_ms <= ms < 1600:
            agent = tone(frame, 16, 3000)
        audio.extend(struct.pack("<hh", caller, agent))

    with wave.open(path, "wb") as recording:
        recording.setparams((2, 2, RATE, 0, "NONE", "uncompressed"))
        recording.writeframes(audio)


write_trial("short-tail.wav", 600, 1000)
write_trial("long-tail.wav", 950, 1000)
write_trial("no-correction.wav", 600, None)
