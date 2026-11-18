# Isolated Exotel transport lab

`exotel-lab` is the small, separately deployed media-transport test service retained for Exotel A/B-call experiments. It is part of this Ph2AI repository, not a nested clone of BadaBhai. The production Ph2AI assistant is implemented under `src/motabhai`.

The lab's source, build recipe, and protocol tests remain here so the deployed lab can be reproduced. The old BadaBhai website, Meta bot, Windows hosting setup, and unrelated demo pages were removed because the lab image does not use them.

See [`exotel-lab/lab/README.md`](exotel-lab/lab/README.md) for setup and safety notes. Local `.env.lab`, `.lab-private`, and `.venv` files are ignored and intentionally preserved on this machine.
