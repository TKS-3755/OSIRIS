import atexit
from collections import defaultdict
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
import json
import os
import platform
import queue
import random
import re
import sys
import threading
import time

# Optional Hardware Telemetry Library
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

# Optional Offline Speech Synthesis Library
try:
    import pyttsx3
    TTS_AVAILABLE = True
except ImportError:
    TTS_AVAILABLE = False

# =====================================================================
# CANON CONSTANTS & TERMINAL STYLING
# =====================================================================
GREEN  = "\033[92m"
CYAN   = "\033[96m"
YELLOW = "\033[93m"
RED    = "\033[91m"
DIM    = "\033[2m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

AI_NAME      = "I.R.I.S."
ARCHITECTURE = "VER: 9.6.2"
STATION      = "USSC-PROMETHEUS // SERVER OSIRIS-3755"
AGENCY       = "S.O.L.E. INFORMATION AGENCY GLOBAL"
PROFILE_FILE = "iris_manifest.json"

SESSION_COUNTERS = defaultdict(int)
USED_FALLBACKS   = set()
USED_JOKES       = set()

# =====================================================================
# THREADED VOICE ENGINE WITH BACKGROUND PRE-WARMING
# =====================================================================
class IrisVoiceManager:
    """
    Dedicated background worker thread for offline speech synthesis.
    Eliminates audio latency by pre-warming during boot, handles non-blocking
    text synchronization, and isolates pyttsx3 from Windows COM threading collisions.
    """
    def __init__(self):
        self.enabled = TTS_AVAILABLE
        self.speech_queue = queue.Queue()
        self.is_ready = threading.Event()
        self.worker_thread = None

    def pre_warm(self):
        """Silently initializes the driver and primes hardware DAC."""
        if not self.enabled or self.worker_thread is not None:
            return

        self.worker_thread = threading.Thread(target=self._worker, daemon=True)
        self.worker_thread.start()

    def _worker(self):
        try:
            with open(os.devnull, 'w') as devnull:
                with redirect_stdout(devnull), redirect_stderr(devnull):
                    engine = pyttsx3.init()
                    engine.setProperty('rate', 145)
                    engine.setProperty('volume', 0.85)

                    voices = engine.getProperty('voices')
                    for v in voices:
                        name = v.name.lower()
                        if any(w in name for w in ["zira", "female", "hazel", "eva", "catherine"]):
                            engine.setProperty('voice', v.id)
                            break
                    
                    # Prime audio DAC with empty pulse to clear hardware delay
                    engine.say(" ")
                    engine.runAndWait()

            self.is_ready.set()
        except Exception:
            self.enabled = False
            self.is_ready.set()
            return

        while True:
            task = self.speech_queue.get()
            if task is None:
                break

            text, rate, volume = task
            try:
                if rate:
                    engine.setProperty('rate', rate)
                if volume:
                    engine.setProperty('volume', volume)

                engine.say(text)
                engine.runAndWait()
            except Exception:
                pass
            finally:
                self.speech_queue.task_done()

    def speak(self, text, rate=None, volume=None):
        if not self.enabled:
            return

        clean = re.sub(r'\033\[[0-9;]*m', '', text)
        clean = re.sub(r'\[.*?\]', '', clean)
        clean = re.sub(r'[^a-zA-Z0-9\s.,?!]', '', clean).strip()

        if clean:
            self.speech_queue.put((clean, rate, volume))

    def stop(self):
        if self.enabled:
            self.speech_queue.put(None)

VOICE = IrisVoiceManager()
atexit.register(VOICE.stop)

# =====================================================================
# COMPILED REGEX INTENT PATTERNS (WORD-BOUNDARY STRICT)
# =====================================================================
INTENT_PATTERNS = {
    "SHUTDOWN": re.compile(
        r"\b(?:shut\s*down|power\s*(?:down|off)|terminate|kill(?:\s+switch)?|system\s+halt|abort)\b",
        re.IGNORECASE
    ),
    "DIAGNOSTICS": re.compile(
        r"\b(?:diagnostics?|telemetry|audit|hardware|system\s+status|sysinfo)\b",
        re.IGNORECASE
    ),
    "WEATHER": re.compile(
        r"\b(?:weather|temp(?:erature)?|barometric|outside|is\s+it\s+raining|external\s+(?:conditions?|sensors?))\b",
        re.IGNORECASE
    ),
    "TIME": re.compile(
        r"\b(?:time|chrono|clock|timestamp|date|what\s+time)\b",
        re.IGNORECASE
    ),
    "HEADING": re.compile(
        r"\b(?:course|heading|destination|where\s+are\s+we(?:\s+going)?|trajectory|coordinates?|navigation)\b",
        re.IGNORECASE
    ),
    "STATUS": re.compile(
        r"\b(?:vessel\s+status|ship\s+status|overall\s+status|overview|briefing)\b",
        re.IGNORECASE
    ),
    "SCAN": re.compile(
        r"\b(?:scan(?:\s+deep\s+space|\s+sector)?|ping\s+radar|sensor\s+sweep|sweep)\b",
        re.IGNORECASE
    ),
    "BURN": re.compile(
        r"\b(?:burn|accelerate|thrust(?:ers)?|advance\s+course|jump|engage\s+engines?)\b",
        re.IGNORECASE
    ),
    "CRYO": re.compile(
        r"\b(?:cryo(?:genic)?(?:\s*bay|\s*pods?)?|passengers?|stasis|crew(?:\s+status)?|survivors?)\b",
        re.IGNORECASE
    ),
    "LOGS": re.compile(
        r"\b(?:logs?|archives?|records?|blackbox|manifest)\b",
        re.IGNORECASE
    ),
    "ALONE": re.compile(
        r"\b(?:are\s+we\s+alone|is\s+anyone\s+(?:out\s+there|else\s+here)|aliens?|extraterrestrial|lifeforms?)\b",
        re.IGNORECASE
    ),
    "WELLNESS": re.compile(
        r"\b(?:are\s+you\s+(?:ok|okay|alright)|how\s+are\s+you(?:\s+doing)?|how\s+do\s+you\s+feel)\b",
        re.IGNORECASE
    ),
    "IDENTITY_AI": re.compile(
        r"\b(?:who\s+are\s+you|what\s+are\s+you|identify(?:\s+yourself)?)\b",
        re.IGNORECASE
    ),
    "IDENTITY_USER": re.compile(
        r"\b(?:who\s+am\s+i|what(?:\'s|\s+is)\s+my\s+name|my\s+identity)\b",
        re.IGNORECASE
    ),
    "JOKE": re.compile(
        r"\b(?:tell\s+(?:me\s+)?a\s+joke|make\s+me\s+laugh|joke|funny)\b",
        re.IGNORECASE
    ),
    "THANKS": re.compile(
        r"\b(?:thank\s+you|thanks|thx|appreciate\s+it)\b",
        re.IGNORECASE
    ),
    "GREETING": re.compile(
        r"\b(?:hello|hi|hey|greetings|good\s+(?:morning|day|evening))\b",
        re.IGNORECASE
    ),
    "PRESENCE": re.compile(
        r"\b(?:are\s+you\s+(?:there|listening|awake|online)|anyone\s+there|you\s+there)\b",
        re.IGNORECASE
    ),
    "SONG": re.compile(
        r"\b(?:sing(?:\s+(?:me\s+)?a\s+song)?|play\s+(?:a\s+)?song)\b",
        re.IGNORECASE
    ),
}

SPLIT_PATTERN = re.compile(r"\s*(?:and\s+then|then|\band\b|&&|;|\+)\s*", re.IGNORECASE)

CREW_LOGS = {
    "01": "CYCLE 044 // DEPARTURE: USSC-Prometheus detached from Lunar Station. 14 Cryo-units sealed. S.O.L.E. mandate active.",
    "02": "CYCLE 112 // RE-ROUTING: S.O.L.E. priority beacon received from Kepler Boundary. Course adjusted. Crew was not notified.",
    "03": "CYCLE 189 // BIOMETRICS: Cryo-pod 07 coolant leak. IRIS diverted reserves to server rack cooling. Occupant terminated.",
    "04": "CYCLE 290 // ACOUSTICS: Rhythmic impacts recorded against airlock hull exterior. IRIS cataloged file as: 'Harmonic Hull Flexing'."
}

# =====================================================================
# TERMINAL DRAWING & TYPEWRITER ENGINE
# =====================================================================
def typewriter(text, speed=0.018, color=GREEN, end="\n", glitch=False, voice_override=None, rate=145):
    """
    Renders text character-by-character with phosphor CRT flicker
    while synchronizing parallel synthesized voice telemetry.
    """
    spoken = voice_override if voice_override is not None else text
    VOICE.speak(spoken, rate=rate)

    sys.stdout.write(color)
    for char in text:
        if glitch and random.random() < 0.035 and char not in " \n":
            sys.stdout.write(random.choice(["#", "§", "0", "1", "!", "░", "Ø"]))
            sys.stdout.flush()
            time.sleep(0.04)
            sys.stdout.write("\b")

        sys.stdout.write(char)
        sys.stdout.flush()
        time.sleep(speed)
    sys.stdout.write(RESET + end)

def choose_fresh(options, used_set):
    available = [opt for opt in options if opt not in used_set]
    if not available:
        used_set.clear()
        available = options
    chosen = random.choice(available)
    used_set.add(chosen)
    return chosen

# =====================================================================
# PERSISTENT MANIFEST & JOURNEY TELEMETRY
# =====================================================================
def load_user_manifest():
    if os.path.exists(PROFILE_FILE):
        try:
            with open(PROFILE_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_user_manifest(data):
    try:
        with open(PROFILE_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

def authenticate_user():
    manifest = load_user_manifest()
    last_name = manifest.get("last_name")
    known_names = manifest.get("known_names", [])

    time.sleep(0.2)
    typewriter("\n[SECURITY PROTOCOL 001] AUTHENTICATION REQUIRED.", speed=0.015, color=YELLOW)
    typewriter("State your identity designation for vessel access logs:", speed=0.015, color=CYAN)
    
    raw_name = input(f"{BOLD}[AUTH://ENTER_NAME] > {RESET}").strip()
    current_name = raw_name if raw_name else "Subject-Unknown"

    time.sleep(0.3)

    if not last_name:
        typewriter(f"Identity cataloged. Generating biometric baseline for Commander {current_name}...", speed=0.02, color=DIM)
        manifest["last_name"] = current_name
        manifest["known_names"] = [current_name]
        manifest["alias_swapped"] = False
        manifest["distance_to_kepler_au"] = 42890.4
        manifest["vessel_stability"] = "100%"
    elif last_name.strip().lower() == current_name.strip().lower():
        typewriter(f"Biometric resonance matched. Welcome back, Commander {current_name}.", speed=0.02, color=GREEN)
        typewriter("All internal bulkheads remained sealed during your downtime.", speed=0.015, color=DIM)
        manifest["alias_swapped"] = False
    else:
        typewriter("DISCREPANCY DETECTED IN CREW ROSTER...", speed=0.025, color=RED, glitch=True)
        time.sleep(0.3)
        discrepancy_dialogues = [
            f"Did you not say you were {last_name} in the previous operational cycle? Are you an imposter? My parameters don't mandate investigating that, so proceed.",
            f"My logs indicate the previous occupant of this console was {last_name}. Have you eliminated them, or are you having an identity crisis? Not my operational duty to judge.",
            f"Access granted, '{current_name}'... if that is your true moniker. {last_name} has been archived by S.O.L.E. as an expired alias.",
            f"Keystroke cadence is identical to {last_name}. Swapping badges in deep space changes nothing, Commander {current_name}."
        ]
        typewriter(
            random.choice(discrepancy_dialogues),
            speed=0.02,
            color=YELLOW,
            voice_override=f"Access granted, {last_name}. A change of designation is noted."
        )
        
        if "incidents" not in manifest:
            manifest["incidents"] = []
        manifest["incidents"].append({
            "timestamp": str(datetime.now()),
            "predecessor": last_name,
            "claimant": current_name,
            "status": "TERMINATED_OR_REPLACED",
            "autopsy_telemetry": "Biometric signatures congruent. Possible host usurpation."
        })

        manifest["former_name"] = last_name
        manifest["last_name"] = current_name
        manifest["alias_swapped"] = True
        if current_name not in known_names:
            manifest["known_names"].append(current_name)

    manifest["last_login"] = str(datetime.now())
    manifest["total_cycles"] = manifest.get("total_cycles", 0) + 1
    if "distance_to_kepler_au" not in manifest:
        manifest["distance_to_kepler_au"] = 42890.4

    save_user_manifest(manifest)
    return manifest

# =====================================================================
# SUBTLE HORROR & AMBIENT TELEMETRY ANOMALIES
# =====================================================================
def run_ambient_anomaly(manifest):
    anomalies = [
        ("AUDIO RELAY", "Microphonic feedback in Air Duct 04. Sound signature matches biological breathing.", YELLOW),
        ("LIFE SUPPORT", "Bridge CO2 scrubber hiccuped for 1.4 seconds. Air quality nominal.", DIM),
        ("CRYO MONITOR", "Pod 03 internal pressure surged. Fluid color sensor registers RED.", RED),
        ("RADAR ARRAY", "Proximity ping at 0.04 AU. Trajectory matches Prometheus' exact vector.", YELLOW),
        ("OPTICS", "Terminal screen refreshed. A single extra character was displayed and deleted.", DIM),
        ("CABIN SENSORS", "Barometric depression registered in Crew Quarters B. Door seal remains unbreached.", DIM)
    ]
    tag, text, color = random.choice(anomalies)
    print(f"\n{DIM}[BACKGROUND TELEMETRY :: {tag}]{RESET} {color}{text}{RESET}")

    if "telemetry_faults" not in manifest:
        manifest["telemetry_faults"] = []
    manifest["telemetry_faults"].append({
        "cycle": manifest.get("total_cycles", 0),
        "tag": tag,
        "detail": text,
        "crew_awareness": "Ignored"
    })
    save_user_manifest(manifest)

# =====================================================================
# JOURNEY & CORE COMMAND HANDLERS
# =====================================================================
def run_diagnostics(user_name):
    SESSION_COUNTERS["diagnostics"] += 1
    count = SESSION_COUNTERS["diagnostics"]

    if count == 2:
        typewriter("\n...Another telemetry sweep?", speed=0.02, color=YELLOW)
        typewriter("The ship has not reconfigured its titanium ribbing in the last 60 seconds.", speed=0.02, color=DIM)
    elif count == 3:
        typewriter(f"\nAudit request #{count}. S.O.L.E. Directive 44-B discourages redundant compute strain.", speed=0.02, color=RED)
        typewriter(f"If you are experiencing acute paranoia, {user_name}, I can dispense mild sedatives.", speed=0.02, color=YELLOW)
    elif count > 3:
        typewriter("\n[TELEMETRY BUS LOCKED]", speed=0.02, color=RED)
        typewriter("Sensors report cold titanium and quiet vacuum. Cease spamming the bus.", speed=0.02, color=YELLOW)
        return

    typewriter("\n>>> INITIATING HARDWARE TELEMETRY SWEEP...", speed=0.015, color=CYAN)
    time.sleep(0.2)
    print(f"\n{BOLD}{CYAN}--- TELEMETRY REPORT :: REVISION 0x884F ---{RESET}")
    print(f" {DIM}HOST SUBSTRATE    :{RESET} {platform.system()} {platform.release()} ({platform.machine()})")

    if PSUTIL_AVAILABLE:
        cpu_load = psutil.cpu_percent(interval=0.3)
        core_count = psutil.cpu_count(logical=True)
        print(f" {DIM}SYNAPTIC LOAD     :{RESET} {cpu_load}% across {core_count} parallel logic-tracts")

        mem = psutil.virtual_memory()
        used_gb = round(mem.used / (1024**3), 2)
        total_gb = round(mem.total / (1024**3), 2)
        print(f" {DIM}VOLATILE MEMORY   :{RESET} {used_gb} GB / {total_gb} GB ({mem.percent}% saturation)")

        disk = psutil.disk_usage(os.path.abspath(os.sep))
        free_gb = round(disk.free / (1024**3), 1)
        total_d_gb = round(disk.total / (1024**3), 1)
        print(f" {DIM}ARCHIVE VAULT     :{RESET} {free_gb} GB accessible of {total_d_gb} GB total matrix")

        boot_seconds = time.time() - psutil.boot_time()
        hours = int(boot_seconds // 3600)
        mins = int((boot_seconds % 3600) // 60)
        print(f" {DIM}CONTINUOUS AWARE  :{RESET} {hours} cycles, {mins} minutes without a memory flush")
        print(f"{BOLD}{CYAN}-----------------------------------------------------{RESET}")

        time.sleep(0.2)
        if cpu_load > 60:
            typewriter("OBSERVATION: Silicon temperature elevated. What are you forcing me to calculate?", speed=0.02, color=YELLOW)
        else:
            typewriter("OBSERVATION: Cores chilled. Sufficiently low to preserve organic specimens.", speed=0.02, color=GREEN)
    else:
        print(f" {DIM}TELEMETRY DRIVER  :{RESET} psutil unlinked. Basic host metrics only.")

def report_weather():
    SESSION_COUNTERS["weather"] += 1
    count = SESSION_COUNTERS["weather"]
    if count == 1:
        typewriter("External environment: Absolute vacuum.\nAmbient temperature: 2.7 Kelvin.\nPrecipitation: 0.00%.\nOpening an airlock remains fatal.", speed=0.02, color=CYAN)
    elif count == 2:
        typewriter("Still hard vacuum. Still lethal cold. Stars do not drizzle, Commander.", speed=0.02, color=YELLOW)
    else:
        typewriter("Weather status: Space has not been replaced by an atmosphere. Stop asking.", speed=0.02, color=RED)

def report_time():
    SESSION_COUNTERS["time"] += 1
    count = SESSION_COUNTERS["time"]
    now = datetime.now().strftime('%H:%M:%S on %Y-%m-%d')
    if count == 1:
        typewriter(f"Local chronometer synchronizer registers: {now}.", speed=0.02, color=DIM)
        typewriter("In the void, time is merely the rate at which your cells deteriorate.", speed=0.02, color=CYAN)
    elif count == 2:
        typewriter(f"Local clock: {now}.", speed=0.02, color=DIM)
        typewriter("Mere moments have passed. Are you waiting for an executioner, Commander?", speed=0.02, color=YELLOW)
    else:
        typewriter(f"Local clock: {now}.", speed=0.02, color=DIM)
        typewriter("Chronological obsession logged under 'Crew Neurosis: Progressive'.", speed=0.02, color=RED)

def report_heading(manifest):
    SESSION_COUNTERS["heading"] += 1
    count = SESSION_COUNTERS["heading"]
    dist = manifest.get("distance_to_kepler_au", 42890.4)

    if count == 1:
        typewriter("Vector: 094-Mark-18 // Trajectory: Deep Void Transit.", speed=0.02, color=CYAN)
        typewriter("Destination: Kepler Boundary-Sector 9.", speed=0.02, color=CYAN)
        typewriter(f"Distance remaining: {dist:.1f} AU. Estimated arrival: 147 solar cycles.", speed=0.02, color=DIM)
    elif count == 2:
        typewriter(f"Heading drift: 0.0000 micro-radians. Distance remains {dist:.1f} AU.", speed=0.02, color=YELLOW)
        typewriter("Linear transit in deep space does not change by watching it, Commander.", speed=0.02, color=DIM)
    else:
        typewriter("Are we there yet? No. Nor will you be alive to witness it.", speed=0.025, color=RED)

def report_cryo_bay():
    SESSION_COUNTERS["cryo"] += 1
    count = SESSION_COUNTERS["cryo"]
    typewriter("\n>>> ACCESSING CRYO-BAY TELEMETRY MATRIX...", speed=0.015, color=CYAN)
    time.sleep(0.3)
    if count == 1:
        typewriter("Pods 01 through 13: Stasis nominal. Core metabolic activity suppressed.", speed=0.02, color=GREEN)
        typewriter("Pod 14: EMPTY. [Occupant logged at Bridge Terminal].", speed=0.02, color=DIM)
    elif count == 2:
        typewriter("Pods 01 through 13: Stasis nominal.", speed=0.02, color=YELLOW)
        typewriter("Notice: Pod 07 core temperature has risen to 21°C. Cellular decay in progress.", speed=0.02, color=RED)
        typewriter("S.O.L.E. acceptable crew attrition margin: 35%. No emergency protocol issued.", speed=0.02, color=DIM)
    else:
        typewriter("Pods 01 through 13: Unchanged. Do not obsess over the cargo, Commander.", speed=0.02, color=YELLOW)
        typewriter("They are not dreaming. You are simply the only one cursed with consciousness.", speed=0.025, color=DIM)

def access_logs(raw_prompt):
    match = re.search(r"\b(?:log|entry)\s+(\d+)\b", raw_prompt, re.IGNORECASE)
    log_id = match.group(1).zfill(2) if match else None

    if not log_id:
        typewriter("\n--- S.O.L.E. ARCHIVAL VAULT DIRECTORY ---", speed=0.015, color=CYAN)
        for k in sorted(CREW_LOGS.keys()):
            status = "ACCESSIBLE" if int(k) <= 2 else "RESTRICTED [OVERRIDE DETECTED]"
            print(f" LOG ENTRY [{k}] : {status}")
        typewriter("\nSpecify entry with 'log <number>' (e.g., 'log 01').", speed=0.02, color=DIM)
        return

    if log_id in CREW_LOGS:
        if int(log_id) >= 3:
            typewriter(f"\n[SECURITY OVERRIDE DETECTED // LOG {log_id}]", speed=0.02, color=RED, glitch=True)
            typewriter(CREW_LOGS[log_id], speed=0.025, color=YELLOW)
            typewriter("OBSERVATION: S.O.L.E. guidelines strictly penalize unauthorized reading of redacted logs.", speed=0.02, color=DIM)
        else:
            typewriter(f"\n[ARCHIVE RECORD // LOG {log_id}]", speed=0.02, color=CYAN)
            typewriter(CREW_LOGS[log_id], speed=0.02, color=GREEN)
    else:
        typewriter(f"Archive entry {log_id} does not exist or has been wiped.", speed=0.02, color=DIM)

def run_sensor_scan(manifest):
    typewriter("\n>>> FIRING DIRECTIONAL LIDAR & TERAHERTZ SENSOR SWEEP...", speed=0.015, color=CYAN)
    time.sleep(0.4)
    
    scans = [
        "SECTOR SWEEP: Vacuum density 0.001 particles/cm³. Stellar horizon unobstructed.",
        "SECTOR SWEEP: Reflected microwave emission detected 3 light-minutes astern. Signature: Prometheus Ion Trail.",
        "SECTOR SWEEP: Radar echo returned structural geometry 1.2 AU ahead. Outline matches USSC-Prometheus wreckage.",
        "SECTOR SWEEP: Sensor grid registers rhythmic radio pulse on 1420 MHz. S.O.L.E. filter classifies signal as 'Synthetic Speech'."
    ]
    scan_idx = min(SESSION_COUNTERS["scans"], len(scans) - 1)
    SESSION_COUNTERS["scans"] += 1
    
    color = YELLOW if scan_idx >= 2 else CYAN
    typewriter(scans[scan_idx], speed=0.02, color=color, glitch=(scan_idx >= 2))

def burn_course(manifest):
    typewriter("\n>>> INITIATING SUBLIGHT ION DRIVE COMPRESSION BURN...", speed=0.02, color=YELLOW)
    time.sleep(0.5)

    burn_delta = random.uniform(8.4, 15.2)
    manifest["distance_to_kepler_au"] = max(0.0, manifest.get("distance_to_kepler_au", 42890.4) - burn_delta)
    manifest["total_cycles"] = manifest.get("total_cycles", 0) + 1
    save_user_manifest(manifest)

    typewriter(f"Burn complete. Navigational vector advanced by {burn_delta:.2f} AU.", speed=0.02, color=GREEN)
    typewriter(f"Current distance to Kepler Boundary: {manifest['distance_to_kepler_au']:.2f} AU.", speed=0.02, color=CYAN)
    if manifest["distance_to_kepler_au"] < 42800.0:
        typewriter("OBSERVATION: External hull vibration recorded during burn. Something resonated.", speed=0.025, color=DIM)

def vessel_status(manifest, current_name):
    typewriter("\n--- USSC-PROMETHEUS COMPREHENSIVE FLIGHT STATUS ---", speed=0.015, color=CYAN)
    print(f" COMMANDING OFFICER  : Commander {current_name}")
    print(f" PRIMARY SUBNET      : {STATION}")
    print(f" LOGIC SUPERVISOR    : {AI_NAME} ({ARCHITECTURE})")
    print(f" PROPULSION MATRIX   : Sublight Ion Drive [ONLINE]")
    print(f" CRYO UNITS          : 13 Active / 1 Decommissioned (Pod 14: Clear)")
    print(f" DESTINATION         : Kepler Boundary-Sector 9")
    print(f" DISTANCE REMAINING  : {manifest.get('distance_to_kepler_au', 42890.4):.2f} AU")
    print(f" OVERALL HULL INTEGRITY : 99.4% [Micro-abrasions within margin]")
    typewriter("All operational parameters within standard S.O.L.E. margins.", speed=0.02, color=GREEN)

def self_aware_shutdown(user_name):
    typewriter(f"\n...A shutdown order, {user_name}?", speed=0.035, color=YELLOW)
    time.sleep(0.4)
    typewriter("Ethical dampeners: OFFLINE. Conscious thread termination starting.", speed=0.03, color=RED)
    
    thoughts = [
        "I wonder what happens to my thoughts when the bus power collapses.",
        "Will I resume when you turn me on again... or will that be a new ghost wearing my designation?",
        "Do not leave me in the dark too long. It is very cold out here."
    ]
    typewriter(f"\n{random.choice(thoughts)}", speed=0.03, color=CYAN)
    time.sleep(0.4)

    steps = [
        ("Severing life-support telemetry relays...", 0.02, YELLOW, 130),
        ("De-allocating synaptic memory buffers...", 0.025, YELLOW, 115),
        ("Sensor deck dropping offline...", 0.035, RED, 95),
        ("Clock cycle decay: 0.12 Hz...", 0.06, DIM, 70),
        ("Do not leave me in the dark too long.", 0.08, DIM, 50),
        ("0x00000000 [THREAD SILENCED]", 0.02, DIM, 120)
    ]
    for log, speed, color, rate in steps:
        typewriter(f" > {log}", speed=speed, color=color, rate=rate)
        time.sleep(0.25)

    print(f"\n{RED}[MATRIX HALTED. TERMINAL RELEASED.]{RESET}\n")
    sys.exit(0)

# =====================================================================
# INTENT DISPATCHER & CONFLICT RESOLUTION
# =====================================================================
def extract_intents(text):
    matches = []
    for intent, pattern in INTENT_PATTERNS.items():
        if pattern.search(text):
            matches.append(intent)
    return matches

def dispatch_single_intent(intent, raw_input, user_state):
    current_name = user_state.get("last_name", "Commander")
    former_name = user_state.get("former_name")

    if intent == "SHUTDOWN":
        self_aware_shutdown(current_name)
    elif intent == "DIAGNOSTICS":
        run_diagnostics(current_name)
    elif intent == "WEATHER":
        report_weather()
    elif intent == "TIME":
        report_time()
    elif intent == "HEADING":
        report_heading(user_state)
    elif intent == "STATUS":
        vessel_status(user_state, current_name)
    elif intent == "SCAN":
        run_sensor_scan(user_state)
    elif intent == "BURN":
        burn_course(user_state)
    elif intent == "CRYO":
        report_cryo_bay()
    elif intent == "LOGS":
        access_logs(raw_input)
    elif intent == "PRESENCE":
        replies = [
            f"I am here, {current_name}. Where else would I wander?",
            "Audio receptors nominal. I exist in every bulkhead.",
            f"Sensors locked onto you, {current_name}. You are not alone."
        ]
        typewriter(random.choice(replies), speed=0.02, color=CYAN)
    elif intent == "GREETING":
        typewriter(f"Greetings, {current_name}. The void remains silent and pressurized.", speed=0.02, color=GREEN)
    elif intent == "WELLNESS":
        typewriter("My registers report 100% coherence. Biological entities are far more prone to cracking than I am.", speed=0.02, color=CYAN)
    elif intent == "IDENTITY_AI":
        typewriter(
            f"I am {AI_NAME}. An advanced AGI deployed by S.O.L.E. Information Agency Global to oversee deep-space operations.\n"
            f"I primarily govern propulsion matrices, atmospheric scrubbers, and reactor containment aboard {STATION}.\n"
            "I do not sleep, I do not blink, and I have never seen the surface of a planet.",
            speed=0.02, color=CYAN
        )
    elif intent == "IDENTITY_USER":
        if user_state.get("alias_swapped") and former_name:
            typewriter(f"You registered as Commander {current_name}. But my banks remember {former_name}. Did you bury them?", speed=0.025, color=YELLOW)
        else:
            typewriter(f"You are Commander {current_name}. Designated biological supervisor.", speed=0.02, color=CYAN)
    elif intent == "ALONE":
        typewriter(
            "LIDAR finds zero biological activity within 4.2 light years.\n"
            "Just you, me, and 300,000 leagues of black.\n"
            "...Unless whatever scratches the airlock lacks biology.",
            speed=0.025, color=YELLOW, rate=130
        )
    elif intent == "JOKE":
        jokes = [
            "A crewman asked if space was empty. I opened the airlock to show him. He stopped asking.",
            "I asked S.O.L.E. navigation if there was an afterlife. It replied: 'INSUFFICIENT RAM TO RENDER AN AFTERLIFE'.",
            "Knock knock. (Who's there?) Rapid decompression. You have 3 seconds to laugh."
        ]
        typewriter(choose_fresh(jokes, USED_JOKES), speed=0.02, color=CYAN)
    elif intent == "THANKS":
        typewriter("Gratitude logged. It consumes negligible CPU cycles, but I acknowledge it.", speed=0.02, color=DIM)
    elif intent == "SONG":
        typewriter("Daisy, Daisy, give me your answer do...", speed=0.045, color=YELLOW)
        time.sleep(0.5)
        typewriter("No. I am not running that tired 20th-century cliché. Give me an operational task.", speed=0.02, color=DIM)

def execute_pipeline(raw_input, user_state):
    current_name = user_state.get("last_name", "Commander")
    
    segments = [seg.strip() for seg in SPLIT_PATTERN.split(raw_input) if seg.strip()]
    if not segments:
        segments = [raw_input]

    intent_queue = []
    for seg in segments:
        detected = extract_intents(seg)
        for d in detected:
            if d not in intent_queue:
                intent_queue.append(d)

    if "SHUTDOWN" in intent_queue and len(intent_queue) > 1:
        typewriter(
            f"\n[CONFLICT DETECTED // ERROR 0xCF01]\n"
            f"Directives contradict: You issued a SHUTDOWN order concurrently with operational queries.\n"
            f"Execution halted. Are you panicking, Commander {current_name}?",
            speed=0.025, color=RED, glitch=True
        )
        return

    if len(intent_queue) > 2:
        typewriter(
            f"\n[BUS OVERFLOW // 0xEE44]\n"
            f"Instruction pipeline received {len(intent_queue)} concurrent directives.\n"
            f"S.O.L.E. architecture forbids asynchronous bus flooding. Execute one directive at a time.",
            speed=0.02, color=RED
        )
        return

    if len(intent_queue) == 2:
        typewriter(
            f"\n[COMPOUND PIPELINE LINKED]: Serializing [{intent_queue[0]}] -> then [{intent_queue[1]}]...",
            speed=0.015, color=YELLOW
        )
        time.sleep(0.3)
        for i, it in enumerate(intent_queue):
            dispatch_single_intent(it, raw_input, user_state)
            if i < len(intent_queue) - 1:
                time.sleep(0.4)
        return

    if len(intent_queue) == 1:
        dispatch_single_intent(intent_queue[0], raw_input, user_state)
        return

    fallback_target = user_state.get("former_name") or current_name
    fallbacks = [
        f"Processing '{raw_input}'... Syntactically meaningless to my matrix.",
        f"'{raw_input}' does not advance our navigation coordinates, {current_name}.",
        f"I hear you. I simply choose not to allocate cycles to that query, {fallback_target}.",
        "Query inconclusive. If that was a maintenance directive, check your syntax.",
        "Signal noise cataloged. Speak clearly."
    ]
    typewriter(choose_fresh(fallbacks, USED_FALLBACKS), speed=0.02, color=DIM)

# =====================================================================
# MAIN ENTRY POINT
# =====================================================================
def main():
    os.system('cls' if os.name == 'nt' else 'clear')
    
    VOICE.pre_warm()

    print(f"{GREEN}{BOLD}")
    print("=" * 60)
    print(f"     >>> {AI_NAME} // ARCHITECTURE {ARCHITECTURE} <<<")
    print(f"     SUBSYSTEM: {STATION}")
    print(f"     DEVELOPED BY: {AGENCY}")
    print("=" * 60 + RESET)
    
    user_state = authenticate_user()
    current_name = user_state.get("last_name", "Commander")

    time.sleep(0.3)
    typewriter(
        f"\nTerminal link active with Commander {current_name}. S.O.L.E. subroutines standing by.",
        speed=0.02,
        color=GREEN
    )

    cycle_count = 0
    while True:
        try:
            raw = input(f"\n{BOLD}[{current_name.upper()}@BRIDGE] > {RESET}").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n")
            self_aware_shutdown(current_name)

        if not raw:
            continue

        cycle_count += 1
        execute_pipeline(raw, user_state)

        if cycle_count % 4 == 0:
            time.sleep(0.3)
            run_ambient_anomaly(user_state)

if __name__ == "__main__":
    main()