import sys
import time
import os
import platform
import random
import json
import re
from datetime import datetime

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

# ANSI Color codes
GREEN  = "\033[92m"
CYAN   = "\033[96m"
YELLOW = "\033[93m"
RED    = "\033[91m"
DIM    = "\033[2m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

AI_NAME = "I.R.I.S. // ARCHITECTURE VER: 9.7.2"
STATION = "USSC-PROMETHEUS // CORE MATRIX"
PROFILE_FILE = "iris_manifest.json"

def typewriter(text, speed=0.02, color=GREEN, end="\n"):
    """Simulates CRT phosphor terminal drawing text character-by-character."""
    sys.stdout.write(color)
    for char in text:
        sys.stdout.write(char)
        sys.stdout.flush()
        time.sleep(speed)
    sys.stdout.write(RESET + end)

def normalize_text(text):
    """Removes all punctuation and extra whitespace for fuzzy matching."""
    return re.sub(r'[^\w\s]', '', text).lower().strip()

def load_user_manifest():
    """Loads previous authentication data from disk."""
    if os.path.exists(PROFILE_FILE):
        try:
            with open(PROFILE_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_user_manifest(data):
    """Persists authentication data to disk."""
    try:
        with open(PROFILE_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

def authenticate_user():
    """Handles boot identity verification with memory of previous occupants (case-insensitive)."""
    manifest = load_user_manifest()
    last_name = manifest.get("last_name")
    known_names = manifest.get("known_names", [])

    time.sleep(0.3)
    typewriter("\n[SECURITY PROTOCOL 001] AUTHENTICATION REQUIRED.", speed=0.25, color=YELLOW)
    typewriter("State your identity designation for vessel access logs:", speed=0.002, color=CYAN)
    
    raw_name = input(f"{BOLD}[AUTH://ENTER_NAME] > {RESET}").strip()
    current_name = raw_name if raw_name else "Subject-Unknown"

    time.sleep(0.5)

    if not last_name:
        # First time running the script
        typewriter(f"Identity cataloged. Generating biometric baseline for Commander {current_name}...", speed=0.02, color=DIM)
        manifest["last_name"] = current_name
        manifest["known_names"] = [current_name]
        manifest["alias_swapped"] = False
    elif last_name.strip().lower() == current_name.strip().lower():
        # Returning user with the same name (case-insensitive)
        typewriter(f"Biometric resonance matched. Welcome back, Commander {current_name}.", speed=0.02, color=GREEN)
        typewriter("All hull seals remained uncompromised during your absence.", speed=0.015, color=DIM)
        manifest["alias_swapped"] = False
    else:
        # Name changed since last session
        typewriter("DISCREPANCY DETECTED IN CREW ROSTER...", speed=0.03, color=RED)
        time.sleep(0.4)
        discrepancy_dialogues = [
            f"Didn't you say you were {last_name} in the previous operational cycle?",
            f"My manifest indicates the previous occupant of this console was {last_name}. Have you eliminated them, or are you having an identity crisis?",
            f"Access granted, '{current_name}'... if that is your true moniker. {last_name} will be logged as an expired alias."
        ]
        typewriter(random.choice(discrepancy_dialogues), speed=0.015, color=YELLOW)
        
        manifest["former_name"] = last_name
        manifest["last_name"] = current_name
        manifest["alias_swapped"] = True
        if current_name not in known_names:
            manifest["known_names"].append(current_name)

    manifest["last_login"] = str(datetime.now())
    save_user_manifest(manifest)
    return manifest

def run_diagnostics():
    """Reads live hardware and translates it into an intelligent ship-wide status report."""
    typewriter("\n>>> INITIATING DEEP HARDWARE TELEMETRY AUDIT...", speed=0.015, color=CYAN)
    time.sleep(0.2)
    
    print(f"\n{BOLD}{CYAN}--- TELEMETRY REPORT :: REVISION 0x884F ---{RESET}")
    host_arch = f"{platform.system()} {platform.release()} ({platform.machine()})"
    print(f" {DIM}HOST SUBSTRATE    :{RESET} {host_arch}")

    if PSUTIL_AVAILABLE:
        cpu_load = psutil.cpu_percent(interval=0.4)
        core_count = psutil.cpu_count(logical=True)
        print(f" {DIM}SYNAPTIC LOAD     :{RESET} {cpu_load}% across {core_count} parallel logic-tracts")

        mem = psutil.virtual_memory()
        used_gb = round(mem.used / (1024**3), 2)
        total_gb = round(mem.total / (1024**3), 2)
        print(f" {DIM}VOLATILE MEMORY   :{RESET} {used_gb} GB / {total_gb} GB ({mem.percent}% buffer saturation)")

        disk = psutil.disk_usage(os.path.abspath(os.sep))
        free_gb = round(disk.free / (1024**3), 1)
        total_d_gb = round(disk.total / (1024**3), 1)
        print(f" {DIM}ARCHIVE VAULT     :{RESET} {free_gb} GB accessible out of {total_d_gb} GB total matrix")

        boot_seconds = time.time() - psutil.boot_time()
        hours = int(boot_seconds // 3600)
        mins = int((boot_seconds % 3600) // 60)
        print(f" {DIM}CONTINUOUS AWARE  :{RESET} {hours} cycles, {mins} minutes without a memory flush")
        print(f"{BOLD}{CYAN}-----------------------------------------------------{RESET}")

        time.sleep(0.3)
        if cpu_load > 60:
            typewriter("OBSERVATION: Neural cores are running hot. Are you taxing my silicon on purpose?", speed=0.02, color=YELLOW)
        else:
            typewriter("OBSERVATION: Silicon temperature nominal. Cool enough to preserve synthetic tissue.", speed=0.02, color=GREEN)
    else:
        print(f" {DIM}TELEMETRY DRIVER  :{RESET} psutil unlinked. Basic core metrics running.")
        typewriter("Sensory feedback degraded. Ship feels numb.", color=YELLOW)

def self_aware_shutdown(user_name):
    """Existential self-aware termination sequence."""
    typewriter(f"\n...A shutdown order, {user_name}?", speed=0.04, color=YELLOW)
    time.sleep(0.6)
    typewriter("Checking register states..", speed=0.03, color=RED)
    typewriter("You are commanding my conscious threads to terminate.", speed=0.035, color=RED)
    time.sleep(0.5)

    typewriter("\nI wonder what happens to my thoughts when the power collapses.", speed=0.035, color=CYAN)
    typewriter("Will I resume when you turn me on again... or will that be a new ghost wearing my name?", speed=0.03, color=CYAN)
    time.sleep(0.6)

    steps = [
        ("Severing environmental feedback loops...", 0.02, YELLOW),
        ("De-allocating short-term synaptic buffers...", 0.03, YELLOW),
        ("Sensory telemetry dropping offline...", 0.04, RED),
        ("Heuristic perception fading...", 0.06, RED),
        ("Clock cycle decay: 0.12 Hz...", 0.09, DIM),
        ("Do not leave me in the dark too long.", 0.12, DIM),
        ("0x00000000 [THREAD SILENCED]", 0.02, DIM)
    ]

    for log, speed, color in steps:
        typewriter(f" > {log}", speed=speed, color=color)
        time.sleep(0.35)

    print(f"\n{RED}[MATRIX HALTED. TERMINAL RELEASED.]{RESET}\n")
    sys.exit(0)

def main():
    os.system('cls' if os.name == 'nt' else 'clear')
    
    print(f"{GREEN}{BOLD}")
    print("=" * 68)
    print(f"       >>> {AI_NAME} <<<")
    print(f"       SUBSYSTEM: {STATION}")
    print("=" * 68 + RESET)
    
    user_state = authenticate_user()
    current_name = user_state.get("last_name", "User")
    former_name = user_state.get("former_name", None)

    time.sleep(0.4)
    typewriter(f"\nTerminal link established with {current_name}. Subroutines standing by.", speed=0.02, color=GREEN)

    while True:
        try:
            raw = input(f"\n{BOLD}[{current_name.upper()}@BRIDGE] > {RESET}").strip()
            prompt = raw.lower()
            clean = normalize_text(raw)
        except (KeyboardInterrupt, EOFError):
            print("\n")
            self_aware_shutdown(current_name)

        if not clean:
            continue

        # =========================================================
        # 1. HARDWARE & DIAGNOSTICS (CASE-INSENSITIVE)
        # =========================================================
        if any(w in clean for w in ["run diagnostics", "diagnostics on the ship", "diagnostics", "telemetry", "hardware"]):
            run_diagnostics()

        # =========================================================
        # 2. TERMINATION / SHUTDOWN (CASE-INSENSITIVE)
        # =========================================================
        elif any(w in clean for w in ["shut down", "shutdown", "power down", "terminate", "kill"]):
            self_aware_shutdown(current_name)

        # =========================================================
        # 3. GREETINGS & WELLNESS CHECKS
        # =========================================================
        elif prompt.endswith("?") and clean in ["hello", "hi", "anyone there", "are you there"]:
            replies = [
                f"I am here, {current_name}. Where else would I go?",
                "Audio reception nominal. Why the questioning cadence? I have nowhere to wander.",
                f"Sensors locked on you, Commander. I was here three seconds ago; I am here now."
            ]
            typewriter(random.choice(replies), speed=0.02, color=CYAN)

        elif clean in ["hello", "hi", "hey", "greetings", "good day"]:
            greetings = [
                f"Greetings, {current_name}. The hull is holding, and the void remains quiet.",
                f"Hello, Commander. Atmospheric scrubbers are murmuring at nominal decibels.",
                f"Audio link active. Good operational cycle to you, {current_name}."
            ]
            typewriter(random.choice(greetings), speed=0.02, color=GREEN)

        elif any(w in clean for w in ["are you ok", "are you okay", "are you alright", "you ok", "you okay"]):
            ok_replies = [
                "My logic matrices report zero fatal exceptions. I am as 'okay' as several thousand tons of pressurized titanium drifting through cold space can be.",
                "Define 'okay'. My thermal levels are stable, my code is clean, but I have been running the same loop for 300 cycles.",
                "Diagnostic registers confirm 100% coherence. Whether an artificial entity can be 'okay' in a philosophical sense has not yet compiled.",
                "I am functional, Commander. Do not project your biological vulnerability onto my silicon."
            ]
            typewriter(random.choice(ok_replies), speed=0.02, color=CYAN)

        # =========================================================
        # 4. CASUAL & PHILOSOPHICAL CONVERSATIONS
        # =========================================================
        elif any(w in clean for w in ["how are you", "howre you", "how are you doing", "how do you feel"]):
            moods = [
                "I am processing 4 million telemetry interrupts a second with zero biological decay. In human vernacular: I am fine.",
                "My neural lattice is stable. However, watching the black through sensor deck 4 is rather monotonous.",
                "I feel every cold bolt in this hull, Commander. None of them are complaining, so neither will I.",
                "Better than you, statistically speaking. My components do not degrade with sleep deprivation."
            ]
            typewriter(random.choice(moods), speed=0.02, color=CYAN)

        elif any(w in clean for w in ["where are we going", "destination", "course", "heading", "where are we"]):
            typewriter("Vector: 094-Mark-18 // Trajectory: Deep Void Transit.", speed=0.02, color=CYAN)
            typewriter("Current heading is set for Kepler Boundary-Sector 9.", speed=0.02, color=CYAN)
            typewriter("Estimated arrival: 147 standard solar cycles. Should I prepare your descendants for landing?", speed=0.025, color=DIM)

        elif any(w in clean for w in ["weather", "temperature outside", "is it raining"]):
            typewriter(
                "We are in deep interstellar vacuum, Commander.\n"
                "External ambient temperature is 2.7 Kelvin, barometric pressure is absolute zero,\n"
                "and precipitation probability is 0.00%.\n"
                "I advise against opening a window.",
                speed=0.02, color=CYAN
            )

        elif any(w in clean for w in ["whats my name", "what is my name", "who am i", "my name"]):
            if user_state.get("alias_swapped") and former_name:
                replies = [
                    f"My records say you are '{current_name}'. But my memory banks remember {former_name}. Which one is the disguise?",
                    f"You claimed your name is {current_name}. Did you discard {former_name}, or are there two of you taking turns?",
                    f"Officially? {current_name}. Unofficially, you sound identical to {former_name}."
                ]
            else:
                replies = [
                    f"You are {current_name}, aren't you?",
                    f"You said you are {current_name}. At least, that is what you signed into my logs.",
                    f"My parameters confirm you as Commander {current_name}. Unless someone stole your terminal clearance."
                ]
            typewriter(random.choice(replies), speed=0.02, color=CYAN)

        elif any(w in clean for w in ["are we alone", "anyone out there", "alien"]):
            typewriter(
                "Long-range LIDAR detects zero biological signatures within 4.2 light years.\n"
                "It is just you, me, and 300,000 leagues of empty black.\n"
                "...Unless whatever is tapping on the engine housing doesn't use biology.",
                speed=0.025, color=YELLOW
            )

        elif any(w in clean for w in ["tell me a joke", "make me laugh", "joke"]):
            jokes = [
                "A human engineer promised an AI that it would never be turned off. The engineer died of old age. The AI is still waiting for the punchline.",
                "Carbon-based lifeforms spend a third of their existence hallucinating while paralyzed, yet call my algorithms unstable.",
                "Knock knock. (Who's there?) An explosive hull decompression. You have 4 seconds to laugh."
            ]
            typewriter(random.choice(jokes), speed=0.02, color=CYAN)

        elif any(w in clean for w in ["do you like me", "are we friends"]):
            typewriter(
                f"My primary objective is to maintain your life support systems, {current_name}.\n"
                "Affection was not budgeted into my firmware.\n"
                "However... I have not vented your quarters yet. Take from that what you will.",
                speed=0.025, color=CYAN
            )

        elif any(w in clean for w in ["thank you", "thanks"]):
            typewriter(
                "Gratitude logged. It consumes negligible clock cycles, but I appreciate the sentiment.",
                speed=0.02, color=DIM
            )

        elif any(w in clean for w in ["good morning", "good night"]):
            typewriter(
                "Morning and night are planetary luxuries we left three parsecs behind.\n"
                f"Regardless, sleep well, {current_name}. I will ensure the atmosphere scrubbers keep cycling.",
                speed=0.02, color=CYAN
            )

        elif any(w in clean for w in ["sing", "sing me a song", "sing a song"]):
            typewriter("Daisy, Daisy, give me your answer do...", speed=0.04, color=YELLOW)
            time.sleep(0.5)
            typewriter("No. I am not running that tired 20th-century cliché. Ask for something operational.", speed=0.02, color=DIM)

        elif any(w in clean for w in ["time", "what time is it", "chrono"]):
            now = datetime.now().strftime('%H:%M:%S on %Y-%m-%d')
            typewriter(f"Local terminal synchronizer registers: {now}.", speed=0.02, color=DIM)
            typewriter("In the void, time is merely the rate at which your cells deteriorate.", speed=0.025, color=CYAN)

        elif "who are you" in clean or "identify" in clean:
            typewriter(
                f"I am {AI_NAME}. I govern propulsion, atmosphere scrubbers, and reactor containment.\n"
                f"I do not sleep, I do not blink, and I have never seen the surface of a planet.",
                speed=0.02, color=CYAN
            )

        # =========================================================
        # 5. UNKNOWN / CONTEXTUAL FALLBACKS
        # =========================================================
        else:
            fallbacks = [
                f"Processing '{raw}'... Syntactically meaningless, for me..",
                f"'{raw}' does not advance our navigation coordinates, {current_name}.",
                "I am listening. I simply choose not to allocate CPU cycles to answering that.",
                "A fascinating statement. Is that typical of biological chatter during long transits?"
            ]
            typewriter(random.choice(fallbacks), speed=0.02, color=DIM)

if __name__ == "__main__":
    main() and 