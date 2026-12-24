import struct
import wave
from pathlib import Path

expected = {
    "short-tail.wav": (100, 500, 200),
    "long-tail.wav": (450, 500, 200),
    "no-correction.wav": (100, None, None),
}
for name, target in expected.items():
    with wave.open(str(Path(__file__).with_name(name))) as recording:
        assert recording.getparams()[:4] == (2, 2, 16000, 32000)
        rate = recording.getframerate()
        frames = list(struct.iter_unpack("<hh", recording.readframes(recording.getnframes())))
    start = next(i for i, (left, _) in enumerate(frames) if left)
    end = max(i for i, (left, _) in enumerate(frames) if left) + 1
    old_end = max(i for i, (_, right) in enumerate(frames) if abs(right) == 1500) + 1
    new = next((i for i, (_, right) in enumerate(frames) if abs(right) == 3000), None)
    def ms(frames_elapsed):
        return frames_elapsed * 1000 / rate
    result = (ms(old_end - start), ms(new - start) if new is not None else None,
              ms(new - end) if new is not None else None)
    print(name, result)
    assert result == target

