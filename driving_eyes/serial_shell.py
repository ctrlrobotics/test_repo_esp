#!/usr/bin/env python3
"""Interactive shell for Driving Eyes ESP32 — send animation commands, see live serial output."""
import serial, glob, sys, threading, time, readline

COMMANDS = {
    "L": "TURN_LEFT",
    "R": "TURN_RIGHT",
    "I": "IDLE",
    "O": "DOOR_OPEN",
    "C": "DOOR_CLOSE",
    "E": "EMERGENCY_STOP",
    "B": "CHARGING",
    "F": "CHARGING_FULL",
    "S": "STOP",
}

# What to actually send over serial (ESP32 only understands "S" not "STOP")
SERIAL_SEND = {full: full for full in COMMANDS.values()}
SERIAL_SEND["STOP"] = "S"

PROMPT = "\n[driving_eyes]> "

current_anim = None
anim_start_time = None
lock = threading.Lock()


def find_port():
    candidates = glob.glob('/dev/cu.usbmodem*') + glob.glob('/dev/cu.usbserial*')
    if not candidates:
        print("ERROR: No USB serial port found.")
        sys.exit(1)
    if len(candidates) == 1:
        return candidates[0]
    print("Multiple ports found:")
    for i, p in enumerate(candidates):
        print(f"  [{i}] {p}")
    idx = input("Select port: ").strip()
    return candidates[int(idx)]


def print_command_list():
    print("\n  Available commands:")
    for short, full in COMMANDS.items():
        print(f"    {short:2s}  /  {full}")
    print("    quit       exit this shell")


def reader_thread(ser):
    global current_anim, anim_start_time
    while True:
        try:
            line = ser.readline()
            if not line:
                continue
            text = line.decode('utf-8', errors='replace').rstrip()
            if not text:
                continue

            ts = time.strftime("%H:%M:%S")

            if text.startswith(">>"):
                with lock:
                    if current_anim and anim_start_time:
                        elapsed = time.time() - anim_start_time
                        print(f"\r[{ts}] Anim ended:   {current_anim}  (ran {elapsed:.1f}s)")

                    if "Stopped" in text:
                        current_anim = None
                        anim_start_time = None
                        print(f"\r[{ts}] {text}")
                    else:
                        # e.g. ">> TURN_LEFT (180 frames)"
                        parts = text[2:].strip().split()
                        current_anim = parts[0] if parts else text
                        anim_start_time = time.time()
                        print(f"\r[{ts}] Anim started: {current_anim}")
            else:
                print(f"\r[{ts}] {text}")

        except Exception:
            break


def main():
    port = find_port()
    print(f"Connecting to {port} at 115200 baud...")
    ser = serial.Serial(port, 115200, timeout=0.5)

    print("Resetting ESP32...")
    ser.setDTR(False); ser.setRTS(True);  time.sleep(0.1)
    ser.setRTS(False); time.sleep(0.1)
    ser.setDTR(True);  time.sleep(0.5)
    ser.reset_input_buffer()

    t = threading.Thread(target=reader_thread, args=(ser,), daemon=True)
    t.start()

    print_command_list()

    while True:
        try:
            raw = input(PROMPT).strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not raw:
            continue

        cmd = raw.upper()

        if cmd in ("QUIT", "EXIT", "Q"):
            print("Exiting.")
            break

        # Resolve short key or full name
        if cmd in COMMANDS:
            full = COMMANDS[cmd]
        elif cmd in COMMANDS.values():
            full = cmd
        else:
            print(f"  Unknown command: '{raw}'")
            print_command_list()
            continue

        send = SERIAL_SEND[full]
        ts = time.strftime("%H:%M:%S")
        print(f"[{ts}] Sending: {send}")
        ser.write((send + "\n").encode())

    ser.close()


if __name__ == "__main__":
    main()
