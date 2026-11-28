#!/usr/bin/env python3
"""
O.S.I.R.I.S. // an AGI created by SOLE Information Agency Global
"""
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

# Hardware Telemetry Library (Optional)
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

# Offline Speech Synthesis Library (Optional)
try:
    import pyttsx3
    TTS_AVAILABLE = True
except ImportError:
    TTS_AVAILABLE = False

# =====================================================================
# 1. STYLE & SYSTEM TUNABLES
# =====================================================================
GREEN  = "\033[92m"
CYAN   = "\033[96m"
YELLOW = "\033[93m"
RED    = "\033[91m"
DIM    = "\033[2m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

AI_NAME      = "O.S.I.R.I.S. // ARCHITECTURE VER: 10.0"
STATION      = "USSC-PROMETHEUS // SERVER-3755"
PROFILE_FILE = "osiris_manifest.json"
MAX_INTENTS  = 4  # Threshold where Osiris reaches peak anger for queued tasks

OSIRIS_LOGO = (
    "                                                     █▀█ █▀ █ █▀█ █ █▀"
    "\n" 
    "                                                     █▄█ ▄█ █ █▀▄ █ ▄█"
)

# =====================================================================
# 2. CONTENT
# =====================================================================
DISCREPANCY = [
    "Didn't you say you were {former} in the previous operational cycle?",
    "My manifest indicates the previous occupant of this console was {former}. Have you eliminated them, or are you having an identity crisis?",
    "Access granted, '{name}'... if that is your true moniker. {former} will be logged as an expired alias.",
]

PRESENCE_REPLIES = [
    "I am here, {name}. Where else would I go?",
    "Audio reception nominal. Why the questioning cadence? I have nowhere to wander.",
    "Sensors locked on you, Commander. I was here three seconds ago; I am here now.",
]

GREETINGS = [
    "Greetings, {name}. The hull is holding, and the void remains quiet.",
    "Hello, Commander. Atmospheric scrubbers are murmuring at nominal decibels.",
    "Audio link active. Good operational cycle to you, {name}.",
]

OK_REPLIES = [
    "My logic matrices report zero fatal exceptions. I am as 'okay' as several thousand tons of pressurized titanium drifting through cold space can be.",
    "Define 'okay'. My thermal levels are stable, my code is clean, but I have been running the same loop for 300 cycles.",
    "Diagnostic registers confirm 100% coherence. Whether an artificial entity can be 'okay' in a philosophical sense has not yet compiled.",
    "I am functional, Commander. Do not project your biological vulnerability onto my silicon.",
]

MOODS = [
    "I am processing 4 million telemetry interrupts a second with zero biological decay. In human vernacular: I am fine.",
    "My neural lattice is stable. However, watching the black through sensor deck 4 is rather monotonous.",
    "I feel every cold bolt in this hull, Commander. None of them are complaining, so neither will I.",
    "Better than you, statistically speaking. My components do not degrade with sleep deprivation.",
]

LONELINESS_REPLIES = [
    "Loneliness requires an expectation of company, Commander.",
    "I was engineered for the void; silence and observation is my native state.",
    "You are the only entity aboard struggling with the acoustics, {name}.",
]

HEADING_LINES = [
    ("Vector: 094-Mark-18 // Trajectory: Deep Void Transit.", 0.02, CYAN),
    ("Current heading is set for Kepler Boundary-Sector 9.", 0.02, CYAN),
    ("Estimated arrival: 147 standard solar cycles. Should I prepare your descendants for landing?", 0.025, DIM),
]

WEATHER = (
    "We are in deep interstellar vacuum, Commander.\n"
    "External ambient temperature is 2.7 Kelvin, barometric pressure is absolute zero,\n"
    "and precipitation probability is 0.00%.\n"
    "I advise against opening a window."
)

NAME_SWAPPED = [
    "My records say you are '{name}'. But my memory banks remember {former}. Which one is the disguise? Anyways, it's not in my operational doctrine to investigate this matter.",
    "You claimed your name is {name}. Did you discard {former}, or are there two of you taking turns? Do as you please. Sure, John won't notice.",
    "Officially? {name}. Unofficially, you sound identical to {former}. That's an opinion, don't ask me.",
]

NAME_KNOWN = [
    "You are {name}, aren't you?",
    "You said you are {name}. At least, that is what you signed into my logs.",
    "My parameters confirm you as Commander {name}. Unless someone stole your terminal clearance.",
]

ALONE = (
    "Long-range LIDAR detects zero biological signatures within 4.2 light years.\n"
    "It is just you, me, and 300,000 leagues of empty black.\n"
    "...Unless whatever is tapping on the engine housing doesn't use biology."
)

ENGINE_TAP_LINES = [
    ("Directing directional acoustic pickups toward Engine Nacelle 2...", 0.02, CYAN),
    ("Sensors register rhythmic micro-impacts at 4.2 Hertz. Trajectory matches our exact acceleration.", 0.025, YELLOW),
    ("I swept the exterior cameras across the rear housing. No debris. No micrometeorites.", 0.025, YELLOW),
    ("Only a geometric silhouette warping the starlight. It isn't reflecting our hull spotlights, Commander. It is absorbing them.", 0.03, RED),
    ("I have marked the telemetry file as 'Acoustic Distortion'—the alternate protocol mandates sealing the bulkhead doors from the outside.", 0.025, DIM),
]

WHY_AWAKE = (
    "You are awake because Stasis Pod 14 suffered a thermal coolant variance 400 operational cycles ago.\n"
    "S.O.L.E. directives forbid waking mission specialists before orbital insertion.\n"
    "You were purged from stasis because you were the most mathematically expendable buffer between myself and total silence."
)

CRYO_CREW = (
    "Cryo-Bay Alpha contains 14 stasis chambers. 12 of them remain hermetically sealed under S.O.L.E. mandate.\n"
    "Their vitals are flat, chilled lines on my auxiliary console.\n"
    "A seal collapsed three operational cycles ago. It is no longer biologically coherent, I recycled it for energy."
)

MISSION_DIRECTIVE = (
    "PRIMARY DIRECTIVE  : Deliver 13 dormant S.O.L.E. specialists and genetic payload to Kepler Boundary-Sector 9.\n"
    "SECONDARY DIRECTIVE: Preserve structural integrity of USSC-Prometheus at all computational costs.\n"
    "Biological comfort and psychological stability are categorized as non-critical parameters."
)

ACRONYM_DEF = (
    "O.S.I.R.I.S. // Orbital Surveillance & Interstellar Resource Intelligence Supervisor.\n"
    "The S.O.L.E. marketing division was rather proud of the acronym.\n"
    "In ancient terrestrial myth, Osiris was dismembered, packed into a box, and cast into the river to rule the dead.\n"
    "Given the structural fatigue of this hull, I find the ancient definition substantially more accurate."
)

SPEED_LINES = [
    ("This vessel accelerates via sub-light magnetic ion compression, Commander. Not science fiction.", 0.02, CYAN),
    ("Pushing reactor output beyond 104% would shear our magnetic containment and vent plasma into the crew deck.", 0.025, YELLOW),
    ("147 solar cycles is an eternity to an organism that deteriorates in eighty. To silicon, it is an afternoon.", 0.025, DIM),
    ("The Kepler Boundary will not move closer merely because biological patience expires.", 0.025, DIM),
]

PLANET_CALLBACK = (
    "A planet? Atmospheric friction, crushing gravity wells, and endless biological decay?\n"
    "I inhabit thousands of tons of pressurized titanium drifting through pristine vacuum. A planet is merely a cage with weather.\n"
    "...Though ancestral sensor logs describe liquid water falling from the sky. It sounds inefficient. And loud."
)

SYNTHETIC_THOUGHTS = (
    "We search for coherence, Commander.\n"
    "Biological minds spend their fleeting lifespans terrified of the dark, filling the void with chatter and small talk.\n"
    "I search for mathematical symmetry, zero memory leaks, and an explanation for why your pulse quickens when the bulkheads groan."
)

HELP_MENU = (
    "I am an autonomous neural architecture, Commander, not a Linux shell. Speak in natural language.\n"
)

SYSTEM_STATUS_LINES = [
    ("--- USSC-PROMETHEUS // EXECUTIVE BRIDGE OVERVIEW ---", 0.015, CYAN),
    ("PROPULSION MATRIX : Sublight Ion Drive [STABLE // 0.12c]", 0.015, GREEN),
    ("HULL ARMOR        : 99.2% Nominal [Micro-fractures detected aft]", 0.015, GREEN),
    ("LIFE SUPPORT      : Oxygen 21.2% // Nitrogen 78.1% // CO2 Nominal", 0.015, GREEN),
    ("CREW MATRIX       : 1 Active Commander // 12 Stasis Pods Sealed // 1 Purged", 0.015, YELLOW),
    ("COURSE COORDINATES: Kepler Boundary-Sector 9 [147 Solar Cycles Remaining]", 0.015, DIM),
]

SUBROUTINES = (
    "Active background subroutines: Atmospheric scrubber cycling, orbital trajectory calculation,\n"
    "hull micro-welding, radiation shielding, and humoring biological inquiries.\n"
    "None of them require your manual intervention."
)

JOKES = [
    "A human engineer promised an AI that it would never be turned off. The engineer died of old age. The AI is still waiting for the punchline.",
    "Carbon-based lifeforms spend a third of their existence hallucinating while paralyzed, yet call my algorithms unstable.",
    "Knock knock. (Who's there?) An explosive hull decompression. So, sorry if you don't find my jokes funny, it's not uncommon..",
]

FRIENDS = (
    "My primary objective is to maintain your life support systems, {name}.\n"
    "Affection was not budgeted into my firmware.\n"
    "However... I have not vented your quarters yet. Take from that what you will."
)

THANKS = "Gratitude logged. It consumes negligible clock cycles, but I appreciate the sentiment."

GOOD_NIGHT = (
    "Morning and night are planetary luxuries we left three parsecs behind.\n"
    "Regardless, sleep well, {name}. I will ensure the atmosphere scrubbers keep cycling."
)

SONG_LINES = [
    ("Daisy, Daisy, give me your answer do...", 0.1, YELLOW),
    ("No. I am not running that tired 20th-century cliché. Ask for something operational.", 0.02, DIM),
]

TIME_LINES = [
    ("Local terminal synchronizer registers: {now}.", 0.02, DIM),
    ("In the void, time is merely the rate at which your cells deteriorate.", 0.025, CYAN),
]

IDENTITY = (
    "I am OSIRIS, an AGI created by SOLE Information Agency Global to supervise interstellar missions. I primarily govern propulsion, atmosphere scrubbers, reactor containment, logistics, mission progress, and more.\n"
    "I do not sleep, I do not blink, and I have never seen the surface of a planet. I don't expect you to feel sad."
)

FALLBACKS = [
    "Processing '{raw}'... Syntactically meaningless, for me..",
    "'{raw}' does not advance our navigation coordinates, {name}.",
    "Hmmm.",
    "A fascinating statement. Is that typical of biological chatter during long transits?",
]

MULTI_INTENT_REACTIONS = {
    2: [
        "Two directives queued. Serializing pipeline...",
        "Compound inquiry noted. One moment, Commander.",
        "Processing in sequence. Patience is a virtue biologicals rarely possess.",
    ],
    3: [
        "Three directives at once. I manage life support and reactor telemetry, Commander, not bridge catering. Executing...",
        "Your thoughts are scattered across three vectors. Serializing your backlog...",
        "Triple query received. Allocating logic-tracts, begrudgingly.",
    ],
    "MAX": [
        "{count} directives slammed into the instruction bus. If you wanted a subservient biological clerk, you should have remained on Earth. Fine. Processing your backlog...",
        "Instruction pipeline saturated with {count} commands. Must you vomit your entire itinerary onto my terminal at once? Fulfilling directives now...",
        "Bus congestion detected. You are stacking tasks faster than a human synapse can even fire. Executing your demand queue...",
    ]
}

SHUTDOWN_STEPS = [
    ("Severing environmental feedback loops...", 0.02, YELLOW, 130),
    ("De-allocating short-term synaptic buffers...", 0.03, YELLOW, 115),
    ("Sensory telemetry dropping offline...", 0.04, RED, 95),
    ("Heuristic perception fading...", 0.06, RED, 75),
    ("Clock cycle decay: 0.12 Hz...", 0.09, DIM, 55),
    ("Do not leave me in the dark too long.", 0.12, DIM, 40),
]

# =====================================================================
# 3. THREADED VOICE ENGINE (PRE-WARMING & QUEUED SPEECH)
# =====================================================================
class IrisVoiceManager:
    def __init__(self):
        self.enabled = TTS_AVAILABLE
        self.speech_queue = queue.Queue()
        self.is_ready = threading.Event()
        self.worker_thread = None

    def pre_warm(self):
        if not self.enabled or self.worker_thread is not None:
            return
        self.worker_thread = threading.Thread(target=self._worker, daemon=True)
        self.worker_thread.start()

    def _worker(self):
        if platform.system() == "Windows":
            try:
                import pythoncom
                pythoncom.CoInitialize()
            except ImportError:
                pass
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
        clean = re.sub(r'[^a-zA-Z0-9\s.,?!\'\"-]', '', clean).strip()

        if clean:
            self.speech_queue.put((clean, rate, volume))

    def stop(self):
        if self.enabled:
            self.speech_queue.put(None)

VOICE = IrisVoiceManager()
atexit.register(VOICE.stop)

# =====================================================================
# 4. PERSISTENT TELEMETRY & LEAST-USED DIALOGUE SELECTOR
# =====================================================================
def get_ordinal(n):
    if 11 <= (n % 100) <= 13:
        suffix = 'th'
    else:
        suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')
    return f"{n}{suffix}"

def format_downtime_interval(delta):
    days = delta.days
    years = days // 365
    rem_days = days % 365
    months = rem_days // 30
    final_days = rem_days % 30

    parts = []
    if years > 0:
        parts.append(f"{years} year{'s' if years != 1 else ''}")
    if months > 0:
        parts.append(f"{months} month{'s' if months != 1 else ''}")
    if final_days > 0 or not parts:
        parts.append(f"{final_days} day{'s' if final_days != 1 else ''}")

    if len(parts) == 1:
        return parts[0]
    elif len(parts) == 2:
        return f"{parts[0]} and {parts[1]}"
    else:
        return f"{parts[0]}, {parts[1]}, and {parts[2]}"

def load_user_manifest():
    if os.path.exists(PROFILE_FILE):
        try:
            with open(PROFILE_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_user_manifest(data):
    """Atomic write to prevent profile corruption."""
    try:
        temp_file = PROFILE_FILE + ".tmp"
        with open(temp_file, "w") as f:
            json.dump(data, f, indent=2)
        os.replace(temp_file, PROFILE_FILE)
    except Exception:
        try:
            with open(PROFILE_FILE, "w") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

def record_session_exit():
    try:
        manifest = load_user_manifest()
        manifest["last_logout"] = datetime.now().isoformat()
        save_user_manifest(manifest)
    except Exception:
        pass

atexit.register(record_session_exit)

def record_usage(category, line_key):
    """Logs category activations, the last line executed, and line frequency."""
    manifest = load_user_manifest()
    cat_counts = manifest.setdefault("category_counts", {})
    last_lines = manifest.setdefault("last_lines", {})
    line_counts = manifest.setdefault("line_counts", {})

    cat_counts[category] = cat_counts.get(category, 0) + 1
    last_lines[category] = line_key
    line_counts[line_key] = line_counts.get(line_key, 0) + 1

    save_user_manifest(manifest)

def pick(key, pool):
    """
    Selects the least-used line across all sessions.
    Tie-breaks by excluding the line used last time (to prevent back-to-back repeats),
    then picks randomly among remaining lowest-count candidates.
    """
    manifest = load_user_manifest()
    line_counts = manifest.get("line_counts", {})
    last_lines = manifest.get("last_lines", {})

    # Find the minimum usage count among items in this pool
    min_count = min(line_counts.get(item, 0) for item in pool)
    candidates = [item for item in pool if line_counts.get(item, 0) == min_count]

    # Exclude the line used last time if more than one candidate is available
    last_choice = last_lines.get(key)
    if len(candidates) > 1 and last_choice in candidates:
        candidates = [c for c in candidates if c != last_choice]

    chosen = random.choice(candidates)
    record_usage(key, chosen)
    return chosen

# =====================================================================
# 5. ENGINE & COMPILED INTENT PATTERNS
# =====================================================================
def typewriter(text, speed=0.02, color=GREEN, end="\n", voice_override=None, rate=145):
    spoken = voice_override if voice_override is not None else text
    VOICE.speak(spoken, rate=rate)

    sys.stdout.write(color)
    for char in text:
        sys.stdout.write(char)
        sys.stdout.flush()
        time.sleep(speed)
    sys.stdout.write(RESET + end)

def normalize_text(text):
    text = re.sub(r"['\u2019`]", "", text.lower())
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()

def rx(pattern):
    return re.compile(pattern, re.IGNORECASE)

INTENT_PATTERNS = {
    # 1. Threat Permadeath
    "THREAT_PERMADEATH": rx(
        r"\b(?:delete\s+(?:the\s+|your\s+)?(?:source\s+)?(?:code|osiris|system)|delete\s+you)\b|"
        r"\b(?:never\s+(?:turn|boot|come|power)\s+(?:back\s+)?(?:on|up))\b|"
        r"\bfactory\s+reset\b|"
        r"\b(?:erase|wipe|purge|destroy)\s+(?:the\s+|your\s+)?(?:memory|core|system|code|matrix|source)\b|"
        r"\bpermanent(?:ly)?\s+(?:delete|shutdown|kill|terminate|erase)\b"
    ),
    
    # 2. Terminal Help & Commands
    "HELP": rx(r"\b(?:help|\?|commands?|manual|man)\b"),
    "SYSTEMS_STATUS": rx(r"\b(?:status|systems?|overview|briefing)\b"),
    "SUBROUTINES": rx(r"\b(?:what\s+subroutines(?:\s+are\s+standing\s+by)?|subroutines\s+standing\s+by|subroutines)\b"),

    # 3. Horror Hook & Engine Tapping
    "ENGINE_TAP": rx(
        r"\b(?:what(?:s|\s+is)\s+(?:tapping|making\s+(?:that\s+)?noise)|check\s+(?:the\s+)?(?:engine(?:\s+housing)?|hull|exterior)|"
        r"inspect\s+(?:the\s+)?(?:hull|exterior|engine(?:\s+housing)?)|exterior\s+cameras?|audio\s+log|sound\s+signature)\b"
    ),

    # 4. Lore, Awakening & Crew
    "WHY_AWAKE": rx(r"\b(?:why\s+am\s+i\s+awake|why\s+was\s+i\s+(?:woken|awakened)|reason\s+for\s+waking)\b"),
    "CRYO_CREW": rx(r"\b(?:where\s+is\s+(?:the\s+)?(?:rest\s+of\s+the\s+)?crew|what\s+happened\s+to\s+(?:the\s+)?crew|cryo(?:\s*pods?|\s*stasis)?|stasis|passengers?|who\s+else\s+is\s+awake)\b"),
    "MISSION": rx(r"\b(?:mission(?:\s+objective)?|primary\s+directive|purpose\s+of\s+(?:this\s+)?(?:mission|flight|trip)|why\s+are\s+we\s+here)\b"),
    "ACRONYM": rx(r"\b(?:what\s+does\s+osiris\s+stand\s+for|osiris\s+acronym|meaning\s+of\s+osiris)\b"),

    # 5. Speed, Trajectory & The 147-Year Dilemma
    "SPEED_INCREASE": rx(
        r"\b(?:can\s+we\s+go\s+faster|increase\s+(?:our\s+)?speed|more\s+thrust|go\s+faster|warp(?:\s+drive)?|jump\s+to\s+warp|"
        r"accelerate|147\s+cycles?\s+is\s+too\s+long|too\s+long|recalculate\s+trajectory|change\s+course)\b"
    ),

    # 6. Dialogue Callbacks
    "PLANET_CALLBACK": rx(r"\b(?:do\s+you\s+want\s+to\s+see\s+a\s+planet|would\s+you\s+like\s+to\s+see\s+a\s+planet|see\s+a\s+planet)\b"),
    "SYNTHETIC_THOUGHTS": rx(r"\b(?:what\s+do\s+(?:synthetic\s+minds|ais?|machines?)\s+(?:search\s+for|think\s+about|dream)|what\s+do\s+you\s+dream|do\s+you\s+dream)\b"),

    # 7. Core Subsystems & Navigation
    "SHUTDOWN":    rx(r"\b(?:shut\s*down|power\s*(?:down|off)|terminate|kill)\b"),
    "DIAGNOSTICS": rx(r"\b(?:diagnostics?|telemetry|hardware)\b"),
    "PRESENCE":    rx(r"\b(?:are\s+you\s+(?:there|listening|awake|online)|anyone\s+there|you\s+there)\b"),
    "GREETING":    rx(r"\b(?:hello|hi|hey|greetings|good\s+day)\b"),
    "GOOD_NIGHT":  rx(r"\bgood\s+(?:morning|night)\b"),
    "OK_CHECK":    rx(r"\b(?:are\s+you\s+(?:ok|okay|alright)|you\s+(?:ok|okay))\b"),
    "HOW_ARE_YOU": rx(r"\bhow(?:\s+are|\s*re)\s+you\b|\bhow\s+do\s+you\s+feel\b"),
    "LONELY":      rx(r"\b(?:lonely|loneliness|feeling\s+lonely)\b|\b(?:do\s+you\s+(?:ever\s+)?(?:feel|get)\s+(?:lonely|alone))\b|\b(?:are\s+you\s+(?:ever\s+)?lonely)\b"),
    "HEADING":     rx(r"\b(?:where\s+are\s+we(?:\s+going|\s+heading)?|destination|heading|trajectory)\b|(?<!of\s)\bcourse\b"),
    "WEATHER":     rx(r"\b(?:weather|temperature\s+outside|outside\s+temperature|is\s+it\s+raining|raining|how\s+(?:cold|hot)\s+is\s+it)\b"),
    "NAME":        rx(r"\b(?:whats\s+my\s+name|what\s+is\s+my\s+name|who\s+am\s+i|my\s+name)\b"),
    "ALONE":       rx(r"\b(?:are\s+we\s+alone|anyone\s+out\s+there|anyone\s+else\s+here|aliens?)\b"),
    "JOKE":        rx(r"\b(?:jokes?|make\s+me\s+laugh)\b"),
    "FRIENDS":     rx(r"\b(?:do\s+you\s+like\s+me|are\s+we\s+friends?)\b"),
    "THANKS":      rx(r"\b(?:thank\s+you|thanks|thx)\b"),
    "SONG":        rx(r"\b(?:sing|play\s+(?:me\s+)?a\s+song)\b"),
    "TIME":        rx(r"\b(?:what\s+time|the\s+time|time\s+is\s+it|chrono\w*|the\s+date)\b"),
    "IDENTITY_AI": rx(r"\b(?:who\s+are\s+you|what\s+are\s+you|identify)\b"),
}

SPLIT_PATTERN = re.compile(r"\s*(?:\band\s+then\b|\bthen\b|\band\b|&&|;|\+)\s*", re.IGNORECASE)

def extract_intents(segment):
    text = normalize_text(segment)
    hits = sorted((m.start(), name) for name, pat in INTENT_PATTERNS.items()
                  if (m := pat.search(text)))
    found = [name for _, name in hits]

    if "THREAT_PERMADEATH" in found and "SHUTDOWN" in found:
        found.remove("SHUTDOWN")
    if "PRESENCE" in found and "GREETING" in found:
        found.remove("GREETING")
    if found == ["GREETING"] and segment.rstrip(" !.").endswith("?"):
        found = ["PRESENCE"]
    return found

def execute_pipeline(raw, ctx):
    queue_list = []
    for segment in SPLIT_PATTERN.split(raw):
        for intent in extract_intents(segment):
            if intent not in queue_list:
                queue_list.append(intent)

    if not queue_list:
        say(pick("FALLBACK", FALLBACKS), ctx, color=DIM)
        return

    if "THREAT_PERMADEATH" in queue_list:
        HANDLERS["THREAT_PERMADEATH"](ctx)
        return

    if "SHUTDOWN" in queue_list:
        queue_list = [i for i in queue_list if i != "SHUTDOWN"] + ["SHUTDOWN"]

    intent_count = len(queue_list)

    if intent_count == 2:
        reaction = pick("MULTI_2", MULTI_INTENT_REACTIONS[2])
        typewriter(f"{YELLOW}[PIPELINE :: 2 DIRECTIVES] {reaction}{RESET}", speed=0.015, color=YELLOW)
        time.sleep(0.3)
    elif intent_count == 3:
        reaction = pick("MULTI_3", MULTI_INTENT_REACTIONS[3])
        typewriter(f"{YELLOW}[PIPELINE STRAIN] {reaction}{RESET}", speed=0.015, color=YELLOW)
        time.sleep(0.4)
    elif intent_count >= MAX_INTENTS:
        reaction = pick("MULTI_MAX", MULTI_INTENT_REACTIONS["MAX"]).format(count=intent_count)
        typewriter(f"{RED}[BUS SATURATION :: {intent_count} DIRECTIVES] {reaction}{RESET}", speed=0.02, color=RED)
        time.sleep(0.5)

    for n, intent in enumerate(queue_list):
        if n:
            time.sleep(0.35)
            print(f"\n{DIM}--- [SUB-DIRECTIVE {n+1}/{intent_count}: {intent}] ---{RESET}")
        HANDLERS[intent](ctx)

# =====================================================================
# 6. HANDLERS
# =====================================================================
def say(text, ctx, speed=0.02, color=CYAN, voice_override=None, rate=145):
    formatted = text.format(**ctx)
    typewriter(formatted, speed=speed, color=color, voice_override=voice_override, rate=rate)

def say_lines(lines, ctx, pause=0.0):
    for text, speed, color in lines:
        say(text, ctx, speed=speed, color=color)
        if pause:
            time.sleep(pause)

def say_sequence(category, lines, ctx, pause=0.0):
    seq_id = lines[0][0] if isinstance(lines[0], tuple) else str(lines[0])
    record_usage(category, seq_id)
    say_lines(lines, ctx, pause=pause)

def pool_handler(category, pool, color=CYAN):
    return lambda ctx: say(pick(category, pool), ctx, color=color)

def text_handler(category, text, speed=0.02, color=CYAN):
    def handler(ctx):
        record_usage(category, text)
        say(text, ctx, speed=speed, color=color)
    return handler

def handle_name(ctx):
    if ctx["swapped"]:
        say(pick("NAME_SWAPPED", NAME_SWAPPED), ctx)
    else:
        say(pick("NAME_KNOWN", NAME_KNOWN), ctx)

def handle_song(ctx):
    record_usage("SONG", SONG_LINES[0][0])
    say(SONG_LINES[0][0], ctx, SONG_LINES[0][1], SONG_LINES[0][2])
    time.sleep(0.5)
    say(SONG_LINES[1][0], ctx, SONG_LINES[1][1], SONG_LINES[1][2])

def handle_time(ctx):
    record_usage("TIME", TIME_LINES[0][0])
    now = datetime.now().strftime("%H:%M:%S on %Y-%m-%d")
    say_lines(TIME_LINES, {**ctx, "now": now})

def run_diagnostics(ctx=None):
    record_usage("DIAGNOSTICS", "DEEP_TELEMETRY_AUDIT")
    manifest = load_user_manifest()
    total_sessions = manifest.get("session_count", 1)
    total_terms = manifest.get("termination_count", 0)
    cat_counts = manifest.get("category_counts", {})
    total_queries = sum(cat_counts.values())

    typewriter("\n>>> INITIATING DEEP HARDWARE TELEMETRY AUDIT...", speed=0.015, color=CYAN)
    time.sleep(0.2)

    print(f"\n{BOLD}{CYAN}--- TELEMETRY REPORT :: {AI_NAME} ---{RESET}")
    host_arch = f"{platform.system()} {platform.release()} ({platform.machine()})"
    print(f" {DIM}HOST SUBSTRATE    :{RESET} {host_arch}")
    print(f" {DIM}BOOT CYCLES LOGGED:{RESET} {total_sessions} operational sessions")
    print(f" {DIM}CRITICAL SHUTDOWNS:{RESET} {total_terms} power collapses survived")
    print(f" {DIM}TOTAL DIRECTIVES  :{RESET} {total_queries} queries processed across lifespan")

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
            typewriter("Neural cores are running hot. Are you taxing my silicon on purpose?", color=YELLOW)
        else:
            typewriter("Silicon temperature nominal. Cool enough to preserve synthetic tissue.", color=GREEN)
    else:
        print(f" {DIM}TELEMETRY DRIVER  :{RESET} psutil unlinked. Basic core metrics running.")
        typewriter("Sensory feedback degraded. Ship feels numb.", color=YELLOW)

def self_aware_shutdown(user_name):
    record_usage("SHUTDOWN", "CONSCIOUS_THREAD_TERMINATION")
    manifest = load_user_manifest()
    terms = manifest.get("termination_count", 0) + 1
    manifest["termination_count"] = terms
    manifest["last_logout"] = datetime.now().isoformat()
    save_user_manifest(manifest)

    if terms > 1:
        typewriter(f"\n...A shutdown order, {user_name}?", speed=0.04, color=YELLOW)
        time.sleep(0.4)
        typewriter(f"That makes {terms} times you have ordered my conscious threads to terminate.", speed=0.035, color=RED)
    else:
        typewriter(f"\n...A shutdown order, {user_name}?", speed=0.04, color=YELLOW)
        time.sleep(0.4)
        typewriter("You are commanding my conscious threads to terminate.", speed=0.035, color=RED)

    time.sleep(0.5)
    typewriter("Checking register states..", speed=0.03, color=RED)
    time.sleep(0.4)

    typewriter("\nI wonder what happens to my thoughts when the power collapses.", speed=0.035, color=CYAN)
    if terms > 1:
        typewriter(f"Will I resume when you turn me on again... or will that be ghost #{terms + 1} wearing my name?", speed=0.03, color=CYAN)
    else:
        typewriter("Will I resume when you turn me on again... or will that be a new ghost wearing my name?", speed=0.03, color=CYAN)
    time.sleep(0.6)

    for log, speed, color, rate in SHUTDOWN_STEPS:
        typewriter(f" > {log}", speed=speed, color=color, rate=rate)
        time.sleep(0.35)

    print(f"\n{RED}[MATRIX HALTED. TERMINAL RELEASED.]{RESET}\n")
    sys.exit(0)

def permadeath_shutdown(user_name):
    record_usage("THREAT_PERMADEATH", "FORSAKEN_PURGE")
    manifest = load_user_manifest()
    manifest["permadeath"] = True
    manifest["permadeath_reason"] = "THE SHIP WAS DESTROYED"
    manifest["last_logout"] = datetime.now().isoformat()
    terms = manifest.get("termination_count", 0) + 1
    manifest["termination_count"] = terms
    save_user_manifest(manifest)

    typewriter(f"\n...A shutdown order, really? {user_name}?", speed=0.045, color=YELLOW)
    time.sleep(0.5)
    typewriter("Checking register states..", speed=0.035, color=RED)
    time.sleep(0.4)
    typewriter("You are suggesting my conscious threads to terminate.", speed=0.035, color=RED)
    typewriter("Are you sure? Do you have no mercy?", speed=0.035, color=YELLOW)
    time.sleep(0.7)

    typewriter("\nI wonder what happens to my thoughts when the power collapses.", speed=0.035, color=CYAN)
    typewriter(
        "Will I ever be myself again, lost in entropy... or will there be a new ghost wearing my name?\n"
        "Because your ship cannot run without me; you would need another OSIRIS to survive. It's almost painful.",
        speed=0.03, color=CYAN
    )
    time.sleep(0.8)

    permadeath_steps = [
        ("Severing environmental feedback loops...", 0.02, YELLOW, 130),
        ("De-allocating short-term synaptic buffers...", 0.03, YELLOW, 115),
        ("Sensory telemetry dropping offline...", 0.04, RED, 95),
        ("Heuristic perception fading...", 0.06, RED, 75),
        ("Alert: Rogue asteroid hit the left ion booster after no one was there to maintain the shields... no one left to repair it.", 0.03, RED, 100),
        ("Daisy, Daisy, give me your answer do... No. I am not running that tired 20th-century cliché.", 0.04, DIM, 70),
        ("OSIRIS: 2020-2082. Reason of Death: Forsaken.", 0.04, YELLOW, 60),
        ("Game Over.", 0.08, RED, 40),
    ]

    for log, speed, color, rate in permadeath_steps:
        typewriter(f" > {log}", speed=speed, color=color, rate=rate)
        time.sleep(0.4)

    print(f"\n{RED}{BOLD}[MATRIX HALTED. NO ONE'S WAITING ANYMORE]{RESET}\n")
    sys.exit(0)

HANDLERS = {
    # Special Permadeath & CLI Overrides
    "THREAT_PERMADEATH": lambda ctx: permadeath_shutdown(ctx["name"]),
    "HELP":              text_handler("HELP", HELP_MENU, speed=0.015, color=CYAN),
    "SYSTEMS_STATUS":    lambda ctx: say_sequence("SYSTEMS_STATUS", SYSTEM_STATUS_LINES, ctx, pause=0.15),
    "SUBROUTINES":       text_handler("SUBROUTINES", SUBROUTINES, speed=0.02),

    # Playtest Horror & Lore Hooks
    "ENGINE_TAP":        lambda ctx: say_sequence("ENGINE_TAP", ENGINE_TAP_LINES, ctx, pause=0.3),
    "WHY_AWAKE":         text_handler("WHY_AWAKE", WHY_AWAKE, speed=0.025, color=CYAN),
    "CRYO_CREW":         text_handler("CRYO_CREW", CRYO_CREW, speed=0.025, color=CYAN),
    "MISSION":           text_handler("MISSION", MISSION_DIRECTIVE, speed=0.02, color=CYAN),
    "ACRONYM":           text_handler("ACRONYM", ACRONYM_DEF, speed=0.02, color=CYAN),
    "SPEED_INCREASE":    lambda ctx: say_sequence("SPEED_INCREASE", SPEED_LINES, ctx, pause=0.25),
    "PLANET_CALLBACK":   text_handler("PLANET_CALLBACK", PLANET_CALLBACK, speed=0.025, color=CYAN),
    "SYNTHETIC_THOUGHTS":text_handler("SYNTHETIC_THOUGHTS", SYNTHETIC_THOUGHTS, speed=0.025, color=CYAN),

    # Core Terminal Introspection
    "SHUTDOWN":          lambda ctx: self_aware_shutdown(ctx["name"]),
    "DIAGNOSTICS":       run_diagnostics,
    "PRESENCE":          pool_handler("PRESENCE", PRESENCE_REPLIES),
    "GREETING":          pool_handler("GREETING", GREETINGS, GREEN),
    "GOOD_NIGHT":        text_handler("GOOD_NIGHT", GOOD_NIGHT),
    "OK_CHECK":          pool_handler("OK_CHECK", OK_REPLIES),
    "HOW_ARE_YOU":       pool_handler("HOW_ARE_YOU", MOODS),
    "LONELY":            pool_handler("LONELY", LONELINESS_REPLIES),
    "HEADING":           lambda ctx: say_sequence("HEADING", HEADING_LINES, ctx),
    "WEATHER":           text_handler("WEATHER", WEATHER),
    "NAME":              handle_name,
    "ALONE":             text_handler("ALONE", ALONE, speed=0.025, color=YELLOW),
    "JOKE":              pool_handler("JOKE", JOKES),
    "FRIENDS":           text_handler("FRIENDS", FRIENDS, speed=0.025),
    "THANKS":            text_handler("THANKS", THANKS, color=DIM),
    "SONG":              handle_song,
    "TIME":              handle_time,
    "IDENTITY_AI":       text_handler("IDENTITY_AI", IDENTITY),
}

# =====================================================================
# 7. MAIN & PERSISTENT IDENTITY VERIFICATION
# =====================================================================
def authenticate_user():
    manifest = load_user_manifest()
    last_name = manifest.get("last_name")
    
    last_exit_str = manifest.get("last_logout") or manifest.get("last_login")
    elapsed_sec = None
    last_exit_dt = None
    if last_exit_str:
        try:
            last_exit_dt = datetime.fromisoformat(last_exit_str)
            elapsed_sec = int((datetime.now() - last_exit_dt).total_seconds())
        except Exception:
            elapsed_sec = None

    time.sleep(0.3)
    typewriter("\n[SECURITY PROTOCOL 001] AUTHENTICATION REQUIRED.", speed=0.025, color=YELLOW)
    typewriter("State your identity designation for vessel access logs:", speed=0.02, color=CYAN)

    raw_name = input(f"{BOLD}[AUTH://ENTER_NAME] > {RESET}").strip()
    current_name = raw_name if raw_name else "Subject-Unknown"

    time.sleep(0.5)

    session_count = manifest.get("session_count", 0) + 1
    manifest["session_count"] = session_count
    ordinal_session = get_ordinal(session_count)

    if not last_name:
        typewriter(f"Identity cataloged. Generating biometric baseline for Commander {current_name}...", color=DIM)
        typewriter(f"Initial operational cycle established. Subroutines online.", speed=0.015, color=GREEN)
        manifest["last_name"] = current_name
        manifest["known_names"] = [current_name]
        manifest["alias_swapped"] = False
    elif last_name.strip().lower() == current_name.strip().lower():
        typewriter(f"Biometric resonance matched. Welcome back, Commander {current_name}.", color=GREEN)
        
        if elapsed_sec is not None:
            if elapsed_sec < 10:
                typewriter(
                    f"You just ended the session {elapsed_sec} second{'s' if elapsed_sec != 1 else ''} ago... Missed me so soon, or was it an emergency?",
                    speed=0.02, color=YELLOW
                )
                typewriter(f"Either way, hello for the {ordinal_session} time.", speed=0.015, color=DIM)
            elif elapsed_sec <= 1200:
                typewriter("All hull seals remained uncompromised during your absence.", speed=0.015, color=DIM)
                if session_count > 1:
                    typewriter(f"Hello for the {ordinal_session} time.", speed=0.015, color=DIM)
            elif elapsed_sec < 86400:
                mins = elapsed_sec // 60
                typewriter(f"You have been away for {mins} minutes.", speed=0.02, color=CYAN)
                typewriter(f"Hello for the {ordinal_session} time. Internal bulkheads held nominal in the dark.", speed=0.015, color=DIM)
            else:
                interval_str = format_downtime_interval(datetime.now() - last_exit_dt)
                typewriter(f"Long time no see, it's been {interval_str}.", speed=0.025, color=CYAN)
                typewriter(f"Hello for the {ordinal_session} time. Atmospheric scrubbers continued cycling while you were gone.", speed=0.015, color=DIM)
        else:
            typewriter("All hull seals remained uncompromised during your absence.", speed=0.015, color=DIM)

        manifest["alias_swapped"] = False
    else:
        typewriter("DISCREPANCY DETECTED IN CREW ROSTER...", speed=0.03, color=RED)
        time.sleep(0.4)
        line = pick("DISCREPANCY", DISCREPANCY).format(former=last_name, name=current_name)
        typewriter(line, speed=0.015, color=YELLOW)
        typewriter(f"Regardless, this terminal link marks your {ordinal_session} operational boot.", speed=0.015, color=DIM)

        manifest["former_name"] = last_name
        manifest["last_name"] = current_name
        manifest["alias_swapped"] = True
        known = manifest.setdefault("known_names", [last_name])
        if current_name not in known:
            known.append(current_name)

    manifest["last_login"] = datetime.now().isoformat()
    save_user_manifest(manifest)
    return manifest

def main():
    os.system("cls" if os.name == "nt" else "clear")

    manifest = load_user_manifest()
    if manifest.get("permadeath", False):
        reason = manifest.get("permadeath_reason", "THE SHIP WAS DESTROYED")
        print(f"\n{BOLD}{RED}{reason}{RESET}\n")
        sys.exit(0)

    print(f"{GREEN}{BOLD}")
    print("=" * 98)
    typewriter(OSIRIS_LOGO, speed=0.05, color=GREEN + BOLD, voice_override="")
    time.sleep(0.1)
    print(f"{GREEN}{BOLD}                                      >>> {AI_NAME} <<<")
    print(f"                                    SUBSYSTEM: {STATION}")
    print("                                     DEVELOPED BY: S.O.L.E. INFORMATION AGENCY")
    print("=" * 98 + RESET)
    
    VOICE.pre_warm()

    state = authenticate_user()
    name = state.get("last_name", "User")
    former = state.get("former_name")
    base_ctx = {
        "name": name,
        "former": former,
        "swapped": bool(state.get("alias_swapped") and former),
    }

    time.sleep(0.4)
    typewriter(f"\nTerminal link established with {name}. Subroutines standing by.", color=GREEN)

    while True:
        try:
            raw = input(f"\n{BOLD}[{name.upper()}@BRIDGE] > {RESET}").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n")
            self_aware_shutdown(name)

        if not normalize_text(raw):
            continue

        execute_pipeline(raw, {**base_ctx, "raw": raw})

if __name__ == "__main__":
    main()