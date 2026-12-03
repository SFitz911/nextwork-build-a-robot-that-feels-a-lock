# Build a Robot That Feels a Lock

> 📚 **NextWork learning project.** This is a practice project I built while working through NextWork's [Build a Robot That Feels a Lock](https://nextwork.ai/projects/96d96b53-ced0-4139-a432-a6749da2f716) guide. It is part of my **Learning** portfolio and is fully separate from my production projects.

**Category:** Learning › Creative & Real-World AI Builds  
**Status:** 🟡 Partial

## Overview

A probe on a load cell pushes one pin of a clear practice lock. The point is layered control: the firmware owns the hard limits, local Python logic can veto, and the AI supervisor only *requests* PUSH, HOLD, or BACKOFF about once every 1.2 s.

## Summary

The software side is built and tested against a simulated touch rig. It has ESP32 firmware with hard safety limits (force stop, travel envelope, command timeout, disconnect park), a rig simulator speaking the same protocol, monitor-only mode, and the supervised PUSH/HOLD/BACKOFF loop with a local safety veto and CSV evidence. The secret mission's blind first-contact detection is within 2° over three hidden trials. No hardware was built.

The checks behind this are in [`docs/verification.txt`](docs/verification.txt).

## Skills & tools

Embedded C++ (ESP32), Control loops, Safety engineering, Python, Simulation, LLM supervision

## What I built

- `firmware/TouchRobot/TouchRobot.ino`: XIAO ESP32-C3 firmware with an HX711 load cell, a servo, and a TCP JSON stream. It enforces the force stop (latching fault), the angle envelope, the command timeout back-off, park on disconnect, and monitor-only mode.
- `rig_sim.py`: a simulated rig with the same protocol and rules. A spring model of the pin gives the force, which drops once the pin sets, plus HX711 noise and drift.
- `robot_touch.py`: monitor-only mode (commands ignored, servo parked) and supervised mode. A supervisor (`rule` baseline or `ollama` LLM) proposes an action from a force summary, `local_safety` can veto it, and the firmware rules still apply. Each run writes `force.csv` and `decisions.csv`.
- `first_contact()`: the secret mission. It finds first contact from the force signature alone (baseline + 6σ, sustained), and the test checks it against three hidden contact points.
- `test_robot.py`: 6 tests (parked monitor mode, contact under the cap, latching force stop, timeout back-off, local veto, blind contact detection).

## How to run

```bash
python robot_touch.py --sim --mode monitor --seconds 10
python robot_touch.py --sim --seconds 45 --out run1                       # rule supervisor
MODEL=qwen2.5:3b python robot_touch.py --sim --supervisor ollama --out run2   # LLM supervisor (local)
```
Flash the firmware with the Arduino IDE (board: XIAO ESP32C3; libraries: Adafruit HX711, ESP32Servo) after setting Wi-Fi locally.

## Verification

I ran the verification command on 2026-12-02. The full output is in [`docs/verification.txt`](docs/verification.txt).

```bash
mkdir -p docs && /workspace/nextwork-portfolio/.venv/bin/python robot_touch.py --sim --mode monitor --seconds 10 --out docs/monitor-run | tee docs/monitor-run.txt && /workspace/nextwork-portfolio/.venv/bin/python robot_touch.py --sim --seconds 45 --out docs/supervised-run | tee docs/supervised-run.txt && /workspace/nextwork-portfolio/.venv/bin/python -m pytest -q -p no:cacheprovider test_robot.py
```

## Notes

The guide's supervisor is the Anthropic Claude API (paid key). `robot_touch.py` has an `ollama` supervisor using the same JSON action contract with a local model. The verified runs use the deterministic rule baseline, because a CPU-only local model can't keep up with a 1.2 s decision cadence.

## What isn't done, and why

There's no hardware: no ESP32, load cell, servo, or practice lock, so the firmware wasn't compiled or flashed, there was no 100 g calibration, and there's no video evidence run. The verified supervised runs use the rule baseline rather than an LLM (Claude API in the guide, a local model as an option here). To finish, build the rig, calibrate it, and run `robot_touch.py` against the board's IP with an LLM supervisor.

---

Original project: <https://nextwork.ai/projects/96d96b53-ced0-4139-a432-a6749da2f716> · Part of my NextWork Learning portfolio ([hub](https://github.com/SFitz911/nextwork-portfolio)).
