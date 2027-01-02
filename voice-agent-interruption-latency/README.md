# Interruption latency test recordings

Companion code for the StackNoted guide "How to measure interruption latency in a full-duplex voice agent".

`make_trials.py` writes three two-second stereo WAV files. The left channel is the caller and the right channel is the agent. Tones stand in for speech. `verify_trials.py` reads the files back and checks the timings quoted in the guide.

Python 3.10 or later, standard library only.

```sh
python make_trials.py
python verify_trials.py
```

No live model, microphone or speaker is involved.

Read the full guide: https://stacknoted.com/blog/voice-agent-interruption-latency/
