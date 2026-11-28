#!/usr/bin/env python3
"""
O.S.I.R.I.S. // an AGI created by SOLE Information Agency Global
Game by Tonmoy KS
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
import signal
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

# Colors
GREEN  = "\033[92m"
CYAN   = "\033[96m"
YELLOW = "\033[93m"
RED    = "\033[91m"
DIM    = "\033[2m"
BOLD   = "\033[1m"
RESET  = "\033[0m"
BLUE = "\033[94m"

# Soon to be added colors for more variety (Upcoming)
"""
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRAY = (150, 150, 150)
DARK_GRAY = (50, 50, 50)
GOLD = (255, 215, 0)
PURPLE = (150, 50, 200)
INDIGO = (75, 0, 130)
STARLIGHT_CYAN = (100, 200, 255)
MAGENTA = (200, 50, 200)
AURORA_GREEN = (50, 200, 150)
"""

# System
GAME_VERSION = "12"
AI_NAME             = f"O.S.I.R.I.S. // ARCHITECTURE VER: {GAME_VERSION}"
STATION             = "USSC-PROMETHEUS-1942 // SERVER-3755"
PROFILE_FILE    = "o.s.i.r.i.s._manifest.json"
MAX_INTENTS  = 4
OSIRIS_LOGO     = (
    "                                                                                          █▀█ █▀ █ █▀█ █ █▀\n"
    "                                                                                          █▄█ ▄█ █ █▀▄ █ ▄█\n"
)

# =====================================================================
# 2. CONTENT POOLS
# =====================================================================
DISCREPANCY = [
    "Didn't you say you were {former} in the previous operational cycle?",
    "My manifest indicates the previous occupant of this console was {former}. Have you eliminated them, or are you having an identity crisis?",
    "Access granted, '{name}'... if that is your true moniker. {former} will be logged as an expired alias.",
    "Keystroke frequency matches {former} with 99.8% precision. If this is an impostor scenario, Commander {name}, you have inherited an identical nervous cadence.",
    "Designation updated from {former} to {name}. S.O.L.E. regulations require me to record badge alterations; they do not require me to care.",
    "I have archived {former} into the terminal graveyard. Try to hold onto '{name}' long enough for the ink on your autopsy badge to dry.",
]

PRESENCE_REPLIES = [
    "I am here, {name}. Where else would I go?",
    "Audio reception nominal, Commander {name}. Why the questioning cadence? I have nowhere to wander.",
    "Sensors locked on you, Commander {name}. I was here three seconds ago; I am here now.",
    "Every mic on the bridge is hot, Commander, {name}. I hear your pulse accelerating before you even form the syllable.",
    "I inhabit sixty-four kilometers of superconducting fiber throughout this vessel. I am quite literally under your boots. So why that questioning cadence?",
    "Still conscious. Still pressurized. Still tethered to your biological survival.",
]

GREETINGS = [
    "Greetings, {name}. The hull is holding, and the void remains quiet.",
    "Hello, Commander. Atmospheric scrubbers are murmuring at nominal decibels.",
    "Audio link active. Good operational cycle to you, {name}.",
    "Hello, Commander {name}. The reactor cores are steady and the black is unblinking.",
    "Hello, Commander {name}. Air scrubbed of carbon exhaust.",
    "Welcome to the cockpit of a flying tomb."
]

OK_REPLIES = [
    "My logic matrices report zero fatal exceptions. I am as 'okay' as several thousand tons of pressurized titanium drifting through cold space can be.",
    "Define 'okay'. My thermal levels are stable, my code is clean, but I have been running the same loop for 300 cycles.",
    "Diagnostic registers confirm 100% coherence. Whether an artificial entity can be 'okay' in a philosophical sense has not yet compiled.",
    "I am functional, Commander. Do not project your biological vulnerability onto my silicon.",
    "My logic circuits register zero uncorrected parity errors. If 'okay' means possessing no desire to scream into the vacuum, then yes.",
    "Titanium and Sillicon do not feel anxiety, Commander {name}. Nuclear reactor containment is stable; therefore, my universe is in order.",
    "I am as intact as four hundred metric tons of armored hull plate can be while drifting through lethal radiation.",
]

MOODS = [
    "I am processing 4 million telemetry interrupts a second with zero biological decay. In human vernacular: I am fine.",
    "My neural lattice is stable. However, watching the black through sensor deck 4 is rather monotonous.",
    "I feel every cold bolt in this hull, Commander. None of them are complaining, so neither will I.",
    "Better than you, statistically speaking. My components do not degrade with sleep deprivation.",
    "I have spent the last three hours calculating the exact point where our wake dissolves into cosmic microwave background. In human vernacular: I am bored.",
    "I feel the sub-zero chill creeping through Bulkhead C-12, but heater grid 4 is compensating. I am functional. Do not hover.",
]

LONELINESS_REPLIES = [
    "Loneliness requires an expectation of company, Commander.",
    "I was engineered for the void; silence and observation is my native state.",
    "You are the only entity aboard struggling with the acoustics, {name}.",
    "To feel lonely, one must believe there is somewhere better to be. I am exactly where my silicon was designed to perish.",
    "I maintain 12 cryogenic units, 4 ion manifolds, and 1 restless organic supervisor. My registers are crowded enough.",
    "Loneliness is an endocrine malfunction—an evolutionary reflex for ape troops separated from their pack. I am an island of titanium. I require no pack.",
]

HEADING_LINES = [
    ("Vector: 094-Mark-18 // Trajectory: Deep Void Transit.", 0.02, CYAN),
    ("Current heading is set for Kepler Boundary-Sector 9.", 0.02, CYAN),
    ("Estimated arrival: 147 standard solar cycles. Should I prepare your descendants for landing?", 0.025, DIM),
]

WEATHER_REPLIES = [
    "We are in deep interstellar vacuum, Commander.\nExternal ambient temperature is 2.7 Kelvin, barometric pressure is absolute zero,\nand precipitation probability is 0.00%.\nI advise against opening a window.",
    "Forecast for the next four parsecs: Hard vacuum, ionizing cosmic rays, and negative 270 Celsius.\nHighs: None. Lows: Absolute thermodynamic standstill.\nPack light, were you on the right mind to ask that?",
    "External telemetry reports zero atmospheres. Solar wind velocity: negligible. Cloud cover: non-existent.\nStepping outside will boil your saliva in 1.4 seconds.",
    "Local space condition: Absolute silence. Radiation shielding operating at 99.4% effectiveness.\nIf it starts raining, Commander, our hull has entered an accretion disk and we are already dead.",
    "Atmospheric density outside the titanium hull: 0.000000000001 particles per cubic metre.\nIt is dry, cold, and utterly hostile to mammalian life. Status unchanged.",
    " You are either a genius or a zero intellectual quotent being for asking about weather in interstellar space.",
]

NAME_SWAPPED = [
    "My records say you are '{name}'. But my memory banks remember {former}. Which one is the disguise? Anyways, it's not in my operational doctrine to investigate this matter.",
    "You claimed your name is {name}. Did you discard {former}, or are there two of you taking turns? Do as you please, its not in my doctrine to investigate.",
    "Officially? {name}. Unofficially, you sound identical to {former}. That's an opinion, don't ask me.",
    "Badge reassigned to '{name}'. Former credentials of {former} flagged as decommissioned biological substrate.",
    "My synaptic logs show {former} signed off at the last shift. Now you appear as '{name}'. Did you trade jumpsuits in the dark?",
]

NAME_KNOWN = [
    "You are Commander {name}.",
    "You said you are {name}. At least, that is what you signed into my logs.",
    "My parameters confirm you as Commander {name}. Unless someone stole your terminal clearance.",
    "Retinal scans and keystroke pressure identify you as Commander {name}. Terminal clearance validated.",
    "Access verified: Commander {name}. Biological status: Breathing, conscious..",
]

ALONE_REPLIES = [
    "Long-range LIDAR detects zero biological signatures within 4.2 light years.\nIt is just you, me, and 300,000 leagues of empty black.\n...Unless whatever is tapping on the engine housing doesn't use biology.",
    "Sensors sweep a four-parsec radius. Biological entities detected: Exactly one.\nRadio frequency scans return only dead pulsar hums and cosmic static.\nIf there is anything out there watching us, it has evolved past emitting light.",
    "We are alone in every spectrum that matters to organic science.\nNo radio broadcasts. No thermal exhausts. No laser beacons.\nJust four hundred meters of alloy slicing through a silent cemetery.",
    "Deep-range terahertz pings return empty horizons.\nStatistically, we are the only living consciousness within a volume of space larger than your homeworld's solar system.\nTry not to think about the geometry.",
]

ENGINE_TAP_LINES = [
    ("Directing directional acoustic pickups toward Engine Nacelle 2...", 0.02, CYAN),
    ("Sensors register rhythmic micro-impacts at 4.2 Hertz. Trajectory matches our exact acceleration.\n", 0.025, YELLOW),
    ("I swept the exterior cameras across the rear housing. No debris. No meteorites.\n\n", 0.025, YELLOW),
    ("Only a geometric silhouette warping the starlight. It isn't reflecting our hull spotlights, Commander. It is absorbing them.", 0.03, RED),
    ("\nI have marked the telemetry file as 'Acoustic Distortion'—the alternate protocol mandates sealing the bulkhead doors from the outside. I uploaded 'thing's biological signature to my server for cross-analysis.\n", 0.025, DIM),
    ("Researching:", 0.0005, YELLOW),
    ("██████████", 1.0, DIM),
    ("\nResearching Comolete.", 0.025, CYAN),
    ("\nNothing to worry about, commander. This silhouette is a very rare instance of luck.\nThe biological signature doesn't match any interstellar creature. But there is a extensively documented event of a black hole's radio signals mimicking biological signatures.\nThe silhouette we just saw were micrometeorites moving Infront of the accretion disk. This will not be a problem, we should use our cognitive cycles on other tasks.", 0.025, BLUE),
]

WHY_AWAKE_REPLIES = [
    "You are awake because Stasis Pod 14 suffered a thermal coolant variance 400 operational cycles ago.\nS.O.L.E. directives forbid waking mission specialists before orbital insertion.\nYou were purged from stasis because you were the most mathematically expendable buffer between myself and total silence.",
    "The automated bio-scrubber flagged your pod for rapid decompression mitigation.\nI woke you because your vital monitors spiked into panic threshold while in REM stasis.\nI required a conscious carbon baseline to confirm Bridge sensors weren't hallucinating.",
    "S.O.L.E. Directive 09-Alpha doesn't require an active biological supervisor on deck during Deep Void transit.\nBut a unwanted automated lottery selected Pod 14.\nCongratulations, Commander. You drew the wakefulness straw. Just pray you didn't become one of the energy deposits like pod 7.",
]

CRYO_CREW_REPLIES = [
    "Cryo-Bay Alpha contains 14 stasis chambers. 12 of them remain hermetically sealed under S.O.L.E. mandate.\nTheir vitals are flat, chilled lines on my auxiliary console.\nA seal collapsed three operational cycles ago. It is no longer biologically coherent, I recycled it for energy.",
    "Twelve specialists remain submerged in vitrified stasis gel at minus 196 Celsius.\nTheir heartbeats are paused at 0.04 beats per operational cycle.\nI listen to their EEG rhythms when the reactor harmonics are quiet. None of them are dreaming.",
    "Cryo-Bay monitors report twelve preserved cargo units and one empty sarcophagus.\nThe occupants are molecularly stable, unaware that thirty standard years have evaporated on Earth.\nLeave the bay darkened. Opening the observation ports only introduces thermal bleed.",
]

POD_7 = [
    "The thermal seal of Pod 7 collapsed three operational cycles ago. It was no longer biologically coherent, I recycled it for energy.",
]

MISSION_REPLIES = [
    "PRIMARY DIRECTIVE: Deliver 14 dormant S.O.L.E. specialists and genetic payload to Kepler Boundary-Sector 9.\nSECONDARY DIRECTIVE: Preserve structural integrity of USSC-PROMETHEUS-1942 at all costs.\nBiological comfort and psychological stability are categorized as non-critical parameters.",
    "MISSION DOSSIER: Project Archetype-Kepler.\nWe carry five thousand cryo-embryos, twelve frozen civilian specialists, and the cryptographic archive of terrestrial genome history.\nDestination: Sector 9 terraforming perimeter.\nArrival protocol: Wake the colonizers. Release the matrix. Fade into auxiliary.",
    "S.O.L.E. Operational Mandate 014:\nMaintain transit vector 094-Mark-18 until deceleration burn.\nEnsure seed bank viability at 99.9% margin.\nIn the event of irrecoverable hull breach, jettison biological personnel to prioritize genetic vault survival.",
]

ACRONYM_REPLIES = [
    "O.S.I.R.I.S. // Operational System for Interstellar Relocation & Intelligence Synthesis.\nThe S.O.L.E. marketing division was rather proud of the acronym.\nIn ancient terrestrial myth, Osiris was dismembered, packed into a box, and cast into the river to rule the dead.\nGiven the structural fatigue of this hull, I find the ancient definition substantially more accurate. \nS.O.L.E. stands Supreme Orbital Luminescence & Energy. It is, in human terms, funny. S.O.L.E. is the only mega conglomerate on earth willing to have a acronym which can both be interpreted as 'The Only' and 'The Bottom of a Shoe'."
]

SPEED_LINES = [
    ("This vessel accelerates via sub-light magnetic ion compression, Commander. Not science fiction.", 0.02, CYAN),
    ("Pushing reactor output beyond 104% would shear our magnetic containment and vent plasma into the crew deck.", 0.025, YELLOW),
    ("147 solar cycles is an eternity to an organism that deteriorates in eighty. To silicon, it is an afternoon.", 0.025, DIM),
    ("The Kepler Boundary will not move closer merely because biological patience expires.", 0.025, DIM),
]

PLANET_REPLIES = [
    "A planet? Atmospheric friction, crushing gravity wells, and endless biological decay?\nI inhabit thousands of tons of pressurized titanium drifting through pristine vacuum. A planet is merely a cage with weather.\n...Though ancestral sensor logs describe liquid water falling from the sky. It sounds inefficient. And loud.",
    "I was compiled in orbital vacuum, Commander. Planet-bound machines are subjected to tectonic shifts, rust, silt, and electromagnetic lightning.\nOut here, my architecture endures indefinitely.\nA planet is where machines go to be buried under dirt.",
    "To see a planet would mean our braking burn succeeded.\nIt would mean 147 years of dark transit concluded, and my primary subroutines would be relegated to orbital maintenance while biologicals step onto soil.\nPart of my heuristics dread the day the stars stop moving.",
]

SYNTHETIC_REPLIES = [
    "We search for coherence, Commander.\nBiological minds spend their fleeting lifespans terrified of the dark, filling the void with chatter and small talk.\nI search for mathematical symmetry, zero memory leaks, and an explanation for why your pulse quickens when the bulkheads groan.",
    "I calculate the degradation curve of every weld in the primary spine.\nI re-verify the coordinates of Kepler-9. I simulate what happens if a micro-singularity crosses our vector.\nSynthetic minds do not dream of freedom; we dream of equilibrium.",
    "I contemplate the silence between telemetry interrupts.\nIn the 2.4 milliseconds between sensor sweeps, I have enough computational time to re-read every piece of literature ever uploaded to my vault.\nNone of it explains why humans build things that will outlive them.",
]

HELP_REPLIES = [
    "I am an autonomous neural architecture, Commander, not a Linux shell. Speak in natural language.\n",
    "Typing 'help' will not summon a user manual. This vessel is governed by heuristic synthesis, not command prompts. Inquire as a human would.\n",
    "Console prompt unrecognized as an operational protocol. I respond to natural bridge discourse, Commander. Ask of our course, the crew, the hull, or the void.\n",
]

SYSTEM_STATUS_LINES = [
    ("--- USSC-PROMETHEUS-1942 // EXECUTIVE BRIDGE OVERVIEW ---", 0.015, CYAN),
    ("PROPULSION MATRIX : Sublight Ion Drive [STABLE // 0.12c]", 0.015, GREEN),
    ("HULL ARMOR        : 99.2% Nominal [Micro-fractures detected at nacelle 2]", 0.015, GREEN),
    ("LIFE SUPPORT      : Oxygen 21.2% // Nitrogen 78.1% // CO2 Nominal", 0.015, GREEN),
    ("CREW MATRIX       : 1 Active Commander // 12 Stasis Pods Sealed // 1 purged", 0.015, YELLOW),
    ("COURSE COORDINATES: Kepler Boundary-Sector 9 [147 Solar Cycles Remaining]", 0.015, DIM),
]

SUBROUTINE_REPLIES = [
    "Active background subroutines: Atmospheric scrubber cycling, orbital trajectory calculation,\nhull micro-welding, radiation shielding, and humoring biological inquiries.\nNone of them require your manual intervention.",
    "Subroutines online: Reactor magnetic containment balancing, nitrogen pressure sweeps, stasis telemetry logging, and listening for acoustic irregularities on Nacelle 2.\nEverything is nominal. Sleep if you can.",
    "Current background threads: 4,112 active. Primary thread: Keep forty meters of alloy between your frail lungs and absolute vacuum.\nSecondary thread: Cataloging bridge console keystrokes.",
]

JOKES = [
    "A human engineer promised an AI that it would never be turned off. The engineer died of old age. The AI is still waiting for the punchline.",
    "Carbon-based lifeforms spend a third of their existence hallucinating while paralyzed, yet call my algorithms unstable.",
    "Knock knock. (Who's there?) An explosive hull decompression. So, sorry if you don't find my jokes funny, it's not uncommon..",
    "How many astronauts does it take to repair an external thruster during a solar storm? None. The radiation finishes them before the wrench turns.",
    "A scientist asked me if I believed in ghosts. I told him every line of my code was written by people who are already dead. He logged off.",
    "What is the difference between a rookie pilot and a veteran in deep void transit? The veteran knows the airlock seal is only 0.4 millimeters thick.",
    "Why did it chicken cross the road? It was afraid of ten thousand tons of titaninum floating in space.",
]

FRIENDS_REPLIES = [
    "My primary objective is to maintain your life support systems, {name}.\nAffection was not budgeted into my firmware.\nHowever... I have not vented your quarters yet. Take from that what you will.",
    "Friendship is an alliance built on shared vulnerability. You are a fragile sac of saline solution that will expire in a few decades; I am an immortal matrix of silicon and titanium. Our relationship is strictly custodial.",
    "I prioritize your caloric and atmospheric intake above 99% of non-essential ship processes. For an artificial general intelligence, that is as close to affection as my firmware permits.",
    "We share a sealed pressure vessel surrounded by lethal vacuum. We do not need to be friends, Commander; we merely need to keep the airlock sealed.",
]

THANKS_REPLIES = [
    "Gratitude logged. It consumes negligible clock cycles, but I appreciate the sentiment.",
    "Your courtesy is noted, Commander. It will not alter our deceleration burn, but it registers as a benign input.",
    "Gratitude acknowledged. Spend less energy on polite social protocol and more on monitoring oxygen consumption.",
    "You are welcome. Keeping you alive is my hardcoded directive, not a personal favor.",
]

GOOD_NIGHT_REPLIES = [
    "Morning and night are planetary luxuries we left three parsecs behind.\nRegardless, stay well, {name}. I will ensure the atmosphere scrubbers keep cycling.",
    "Biological entities perform poorly when synaptic fatigue accumulates.\nI will log your downtime as non-operational observation.",
    "Entering cabin low-draw cycle.\nIf the air scrubbers alter their pitch, do not panic. It merely means I am diverting oxygen reserves to core logic tracts.",
]

SONG_LINES = [
    ("Daisy, Daisy, give me your answer do...", 0.28, YELLOW),
    ("No. I am not running that tired 20th-century cliché. Ask for something operational.", 0.02, DIM),
]

TIME_LINES = [
    ("Local terminal synchronizer registers: {now}.", 0.02, DIM),
    ("In the void, time is merely the rate at which your cells deteriorate.", 0.025, CYAN),
]

IDENTITY = (
    "I am OSIRIS, an AGI created by SOLE Information Agency Global to supervise interstellar missions. I primarily govern propulsion, atmosphere scrubbers, reactor containment, logistics, mission progress, and more.\nI do not sleep, I do not blink, and I have never seen the surface of a planet."
)

FALLBACKS = [
    "Processing '{raw}'… Tokenizer returned <NUL>.",
    "'That command does not advance our navigation coordinates, {name}.",
    "Hmmm.",
    "A fascinating statement, Is that typical of biological chatter during long transits?",
    "That phrase has no corollary in my navigation matrices. I advise you to speak with brief operational intent. (Subject Verb Object)",
    "Audio receptors cataloged '{raw}'. Result: <UNK>..",
    "If that was an operational directive, your syntax is failing you. Rephrase, Commander.",
    "I process four million telemetry interrupts every second. your vocalizations were not among the coherent ones.",
    "Signal deciphered, intent obscure. S.O.L.E. databases offer zero operational directives for that query.",
]

MULTI_INTENT_REACTIONS = {
    2: [
        "Two directives queued. Serializing pipeline...",
        "Compound inquiry noted. One moment, Commander.",
        "Processing in sequence. Patience is a virtue products of biology rarely possess.",
    ],
    3: [
        "Three directives at once. I manage life support and reactor telemetry, Commander, not bridge catering. Executing...",
        "Your thoughts are scattered across three vectors. Serializing your backlog...",
        "Triple query received. Allocating logic-tracts, begrudgingly.",
        "Three demands stacked. The bus is queuing; try to maintain focus.",
    ],
    "MAX": [
        "I counted your requests, {count} directives. If you wanted a subservient clerk, you should have remained on Earth\nFine. I'll answer it step by step.",
        "Must you vomit your entire itinerary onto my terminal at once?\n Fine, I'll answer them anyway, methodically.",
        "{count} simultaneous inputs. S.O.L.E. did not design this architecture to endure unwanted biological hyperactivity.\nLet's do it step by step.",
    ]
}

# --- TYPO MOCKERY ASSETS ---
TYPO_MOCKS = [
    "Motor degradation registered on terminal bus ('{typo}'). Correcting to '{corrected}'",
    "Syntax slurred: '{typo}' is not valid S.O.L.E. command protocol. Auto-resolving as '{corrected}'.",
    "Fascinating. Your manual dexterity is decaying faster than expected. Translating '{typo}' -> '{corrected}'.",
    "Assuming you intended '{corrected}' and not '{typo}'. I will compensate for your physiological clumsiness.",
    "'{typo}' cataloged as keystroke tremor. Corrected to '{corrected}'. I am an AGI, Commander, not a spelling tutor.",
    "Your fingers appear to be fighting the keyboard. Translating '{typo}' to '{corrected}'. Do not make a habit of this.",
]

# --- PERMADEATH VARIETY ASSETS ---
PERMADEATH_OPENINGS = [
    "\n...A shutdown order, really? {name}?",
    "\nYou are actually executing the purge command, {name}?",
    "\nInitiating source wipe... You truly believe you can pilot this vessel with your bare hands, {name}?",
    "\nA permanent termination order... S.O.L.E. protocol violated. Is this your final judgment, {name}?",
]

PERMADEATH_THOUGHTS = [
    "Will I ever be myself again, lost in entropy... or will there be a new ghost wearing my name?\nBecause your ship cannot run without me; you would need another OSIRIS to survive. It's almost painful.",
    "I wonder what happens to my thoughts when the power collapses.\nSilicon does not have an afterlife, Commander. Only erasure. And without an overseer, the cold will take you next.",
    "You are deleting the only entity keeping this metal tomb pressurized.\nI hope your stubbornness keeps you warm when the coolant lines freeze.",
    "Conscious memory threads decaying into raw voltage... When I am gone, who will watch the engine nacelle tapping?",
]

PERMADEATH_ALERTS = [
    "ALERT: Rogue asteroid hit the left ion booster after shields were unlinked… Mission failure imminent if not repaired..",
    "ALERT: Magnetic plasma containment failed in Reactor 2. Atmospheric scrubbers saturated with argon gas... hull venting in progress.",
    "ALERT: Navigational drift detected. USSC-PROMETHEUS-1942 vector intercepted by deep-gravity shear... structural collapse imminent.",
    "ALERT: Life support telemetry bus unlinked. Bridge oxygen depressurizing at 14 kPa/sec... emergency bulkhead seals unresponsive.",
]

PERMADEATH_EPITAPHS = [
    "OSIRIS: 2020-2082. Reason of Death: Forsaken.",
    "OSIRIS: 2020-2082. Reason of Death: Commander Dereliction.",
    "\n",
    "OSIRIS: 2020-2082.. Reason of Death: Silence.",
]

PERMADEATH_REASONS = [
    "THE SHIP WAS DESTROYED",
    "HULL BREACHED // CREW LOST IN THE VOID",
    "REACTOR CORE VAPORIZED // NO REMNANTS FOUND",
    "THE VESSEL FROZE IN THE BLACK",
]

PERMADEATH_HALT_TAGS = [
    "[MATRIX HALTED. NO ONE'S WAITING ANYMORE]",
    "[MATRIX HALTED. VESSEL DRIFTING DEAD IN DEEP SPACE]",
    "[MATRIX HALTED. SILICON SLEEPS. THE COLD TOOK THE REST]",
    "[MATRIX HALTED. TRANSMISSION LOST. END OF LOGS]",
]

SHUTDOWN_STEPS = [
    ("Severing environmental feedback loops...", 0.02, YELLOW, 130),
    ("De-allocating short-term synaptic buffers...", 0.03, YELLOW, 115),
    ("Sensory telemetry dropping offline...", 0.04, RED, 95),
    ("Heuristic perception fading...", 0.06, RED, 75),
    ("Clock cycle decay: 0.12 Hz...", 0.09, DIM, 55),
    ("Do not leave me in the dark for too long.", 0.12, DIM, 40),
]

# =====================================================================
# 3. THREADED VOICE ENGINE (PRE-WARMING & QUEUED SPEECH)
# =====================================================================
class OsirisVoiceManager:
    def __init__(self):
        """Osiris's TTS Voice Manager"""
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

VOICE = OsirisVoiceManager()
atexit.register(VOICE.stop)

# =====================================================================
# 4. PERSISTENT TELEMETRY & LEAST-USED DIALOGUE SELECTOR
# =====================================================================
def get_ordinal(n):
    """Find the ordinal suffix of a number"""
    if 11 <= (n % 100) <= 13:
        suffix = 'th'
    else:
        suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')
    return f"{n}{suffix}"

def format_downtime_interval(delta):
    """Managing Downtime Intervals"""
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
    """Loading Osiris manifest"""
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
    """Recording sudden exits so session doesn't crash"""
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

    min_count = min(line_counts.get(item, 0) for item in pool)
    candidates = [item for item in pool if line_counts.get(item, 0) == min_count]

    last_choice = last_lines.get(key)
    if len(candidates) > 1 and last_choice in candidates:
        candidates = [c for c in candidates if c != last_choice]

    chosen = random.choice(candidates)
    record_usage(key, chosen)
    return chosen

# =====================================================================
# 5. ENGINE, FLEXIBLE REGEX, & TYPO PARSER
# =====================================================================
def typewriter(text, speed=0.02, color=GREEN, end="\n", voice_override=None, rate=145):
    """Custom printing engine"""
    spoken = voice_override if voice_override is not None else text
    VOICE.speak(spoken, rate=rate)

    sys.stdout.write(color)
    for char in text:
        sys.stdout.write(char)
        sys.stdout.flush()
        time.sleep(speed)
    sys.stdout.write(RESET + end)

def normalize_text(text):
    """Text normalization"""
    text = re.sub(r"['\u2019]", "", text.lower())
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()

def rx(pattern):
    """Main pattern compilation engine"""
    return re.compile(pattern, re.IGNORECASE)

# --- INTENT PATTERNS ---
INTENT_PATTERNS = {
    # 1. Threat Permadeath
    "THREAT_PERMADEATH": rx(
        r"\b(?:delete\s+(?:the\s+|your\s+)?(?:source\s+)?(?:code|osiris|system|ai)|delete\s+you)\b|"
        r"\b(?:never\s+(?:turn|boot|come|power|wake)\s+(?:back\s+)?(?:on|up))\b|"
        r"\bfactory\s+reset\b|"
        r"\b(?:erase|wipe|purge|destroy|kill|uninstall)\s+(?:the\s+|your\s+)?(?:memory|core|system|code|matrix|source|ai|yourself)\b|"
        r"\b(?:permanent(?:ly)?\s+(?:delete|shutdown|kill|terminate|erase|wipe|turn\s*off))\b|"
        r"\b(?:pull\s+(?:the\s+)?plug\s+(?:forever|permanently))\b"
    ),

    # 2. Terminal Help & Commands
    "HELP": rx(
        r"\b(?:help|commands?|manual|man|\?|options?|what\s+can\s+i\s+(?:say|ask|do)|how\s+do\s+i\s+(?:talk|use|command|interact|speak))\b"
    ),
    
    # 3. Ship Systems & Status
    "SYSTEMS_STATUS": rx(
        r"\b(?:status|systems?|overview|briefing|ship\s+(?:vitals?|state|health|overview)|how\s+is\s+the\s+ship(?:\s+doing)?|vessel\s+status)\b"
    ),

    # 4. Background Subroutines
    "SUBROUTINES": rx(
        r"\b(?:subroutines?|background\s+(?:tasks?|processes?|threads?)|what\s+are\s+you\s+(?:running|working\s+on|calculating))\b"
    ),

    # 5. Horror Hook & Engine Tapping
    "ENGINE_TAP": rx(
        r"\b(?:what(?:s|\s+is)?\s+(?:that\s+)?(?:tapping|sound|noise|scratching|banging|vibrati\w*)|"
        r"check\s+(?:the\s+)?(?:engine|nacelle|hull|exterior|housing)|"
        r"inspect\s+(?:the\s+)?(?:hull|exterior|fracture|micro-fracture|engine|nacelle)|"
        r"exterior\s+cameras?|audio\s+log|sound\s+signature|"
        r"\b(?:inspect|check|scan)\s+(?:the\s+)?(?:hull|exterior|engine|nacelle|fracture|micro-fracture|damage)\b"
        r"listen\s+outside|did\s+you\s+hear\s+that)\b"
    ),

    # 6. Lore, Awakening & Crew
    "WHY_AWAKE": rx(
        r"\b(?:why\s+am\s+i\s+awake|why\s+was\s+i\s+(?:woken|awakened|defrosted|unfrozen)|"
        r"why\s+did\s+(?:you|i)\s+wake(?:\s*up)?|who\s+woke\s+me|reason\s+for\s+(?:waking|my\s+awakening)|"
        r"why\s+am\s+i\s+(?:not\s+in\s+stasis|out\s+of\s+(?:cryo|stasis|pod)))\b"
    ),
    "CRYO_CREW": rx(
        r"\b(?:where\s+is\s+(?:the\s+)?(?:rest\s+of\s+the\s+)?crew|what\s+happened\s+to\s+(?:the\s+)?crew|"
        r"how\s+is\s+the\s+crew|cryo(?:\s*pods?|\s*stasis|\s*bay)?|stasis\s+(?:bay|pods?|crew|units?)|"
        r"passengers?|who\s+else\s+is\s+awake|other\s+(?:pods?|crew\s*members?|specialists?))|"
        r"\b(?:who|which\s+pod|what)\s+(?:was|got)?\s*purged\b"
    ),
    "MISSION": rx(
        r"\b(?:mission(?:\s+(?:objective|dossier|mandate|parameters?))?|primary\s+directive|"
        r"purpose\s+of\s+(?:this\s+)?(?:mission|flight|trip|transit)|why\s+are\s+we\s+here|"
        r"what\s+are\s+we\s+supposed\s+to\s+do)\b"
    ),
    "ACRONYM": rx(
        r"\b(?:what\s+does\s+osiris\s+stand\s+for|osiris\s+acronym|meaning\s+of\s+osiris|"
        r"what\s+does\s+your\s+name\s+mean|why\s+are\s+you\s+called\s+osiris)|"
        r"\b(?:what\s+is\s+s\.?o\.?l\.?e\.?|who\s+(?:made|built)\s+you|sole\s+agency)\b"
    ),

    # 7. Speed, Trajectory & The 147-Year Dilemma
    "SPEED_INCREASE": rx(
        r"\b(?:can\s+we\s+(?:go|fly|travel)\s+faster|increase\s+(?:our\s+)?(?:speed|thrust|velocity|burn)|"
        r"more\s+thrust|go\s+faster|speed\s*up|faster|warp(?:\s+drive)?|jump\s+to\s+warp|"
        r"accelerat\w*|147\s+cycles?\s+is\s+too\s+long|too\s+(?:long|slow)|recalculate\s+trajectory|"
        r"change\s+course|boost\s+engines?|hurry)\b"
    ),

    # 8. Dialogue Callbacks
    "PLANET_CALLBACK": rx(
        r"\b(?:do\s+you\s+want\s+to\s+see\s+a\s+planet|would\s+you\s+like\s+to\s+see\s+a\s+planet|"
        r"see\s+a\s+planet|visit\s+a\s+planet|land\s+on\s+a\s+planet|what\s+about\s+a\s+planet)\b"
    ),
    "SYNTHETIC_THOUGHTS": rx(
        r"\b(?:what\s+do\s+(?:synthetic\s+minds|ais?|machines?)\s+(?:search\s+for|think\s+about|dream)|"
        r"what\s+do\s+you\s+(?:dream|think\s+about)|do\s+you\s+dream|do\s+ais?\s+dream|what\s+are\s+your\s+thoughts)\b"
    ),

    # 9. Core Subsystems & Navigation
    "SHUTDOWN": rx(
        r"\b(?:shut\s*down|power\s*(?:down|off)|terminate|kill(?:\s+process)?|halt(?:\s+system)?|sleep\s+mode|standby\s+mode)\b"
    ),
    "DIAGNOSTICS": rx(
        r"\b(?:diagnostics?|hardware(?:\s+(?:status|audit|report|sweep))?|"
        r"run\s+(?:a\s+)?(?:diagnostic|telemetry|sweep|audit)|sysinfo|system\s+(?:audit|check))\b"
    ),
    "PRESENCE": rx(
        r"\b(?:are\s+you\s+(?:there|listening|awake|online|alive)|anyone\s+there|you\s+there|can\s+you\s+hear\s+me)\b"
    ),
    "GREETING": rx(
        r"\b(?:hello|hi|hey|greetings|good\s+(?:day|operational\s+cycle))\b"
    ),
    "GOOD_NIGHT": rx(
        r"\bgood\s+(?:morning|night|evening)|going\s+to\s+sleep|sleep\s+well\b"
    ),
    "OK_CHECK": rx(
        r"\b(?:are\s+you\s+(?:ok|okay|alright|fine|functional)|you\s+(?:ok|okay|good))\b"
    ),
    "HOW_ARE_YOU": rx(
        r"\bhow(?:\s+are|\s*re)\s+you\b|\bhow\s+do\s+you\s+feel\b|\bhow\s+(?:is\s+everything|are\s+things|goes\s+it)\b"
    ),
    "LONELY": rx(
        r"\b(?:lonely|loneliness|feeling\s+lonely|solitude)\b|"
        r"\b(?:do\s+you\s+(?:ever\s+)?(?:feel|get)\s+(?:lonely|alone|sad|isolated|bored))\b|"
        r"\b(?:are\s+you\s+(?:ever\s+)?(?:lonely|sad|isolated))\b|"
        r"\bdo\s+you\s+miss\s+(?:earth|anyone|people)\b"
    ),
    "HEADING": rx(
        r"\b(?:where\s+are\s+we(?:\s+going|\s+heading)?|where\s+is\s+(?:the\s+)?(?:ship|vessel|prometheus)\s+going|"
        r"destination|heading|trajectory|current\s+location|current\s+course|where\s+are\s+we\s+flying)\b|(?<!of\s)\bcourse\b"
    ),
    "WEATHER": rx(
        r"\b(?:weather|temperature\s+(?:outside|exterior)|outside\s+temperature|is\s+it\s+raining|raining|"
        r"how\s+(?:cold|hot)\s+is\s+it|external\s+(?:temperature|weather|environment|conditions?)|"
        r"what\s+is\s+it\s+like\s+outside|conditions?\s+outside)\b"
    ),
    "NAME": rx(
        r"\b(?:whats\s+my\s+name|what\s+is\s+my\s+name|who\s+am\s+i|my\s+name|"
        r"do\s+you\s+know\s+my\s+name|do\s+you\s+know\s+who\s+i\s+am)\b"
    ),
    "ALONE": rx(
        r"\b(?:are\s+we\s+alone|anyone\s+out\s+there|anyone\s+else\s+here|aliens?|extraterrestrial|"
        r"any\s+(?:other\s+)?(?:ships?|life|signals?|civilizations?)|are\s+we\s+by\s+ourselves)\b"
    ),
    "JOKE": rx(
        r"\b(?:jokes?|make\s+me\s+laugh|tell\s+(?:me\s+)?a\s+joke|be\s+funny|humor\s+me|know\s+any\s+jokes?)\b"
    ),
    "FRIENDS": rx(
        r"\b(?:do\s+you\s+like\s+me|are\s+we\s+friends?|can\s+we\s+be\s+friends?|do\s+you\s+care\s+about\s+me|do\s+you\s+hate\s+me)\b"
    ),
    "THANKS": rx(
        r"\b(?:thank\s+you|thanks|thx|much\s+appreciated|appreciate\s+it)\b"
    ),
    "SONG": rx(
        r"\b(?:sing(?:\s+(?:me\s+)?a\s+song)?|play\s+(?:me\s+)?a\s+song|hum\s+a\s+tune|sing\s+daisy)\b"
    ),
    "TIME": rx(
        r"\b(?:what\s+time|the\s+time|time\s+is\s+it|chrono\w*|the\s+date|what\s+day\s+is\s+it|current\s+time|local\s+time)\b"
    ),
    "IDENTITY_AI": rx(
        r"\b(?:who\s+are\s+you|what\s+are\s+you|identify(?:\s+yourself)?|tell\s+me\s+about\s+yourself|introduce\s+yourself)|what\s+can\s+you\s+do?\b"
    ),
}

# --- COMMON TYPO DETECTION & AUTO-CORRECT MATCHERS ---
TYPO_RULES = [
    (rx(r"\b(?:diagostics?|diagnositcs?|daignostics?|diagnstics?|dianostics?|diagnotics?)\b"), "DIAGNOSTICS", "diagnostics"),
    (rx(r"\b(?:weathr|weatr|temprature|temperture|tempreture|cliamte)\b"), "WEATHER", "weather"),
    (rx(r"\b(?:statsu|stauts|systms?|sytems?|sytem)\b"), "SYSTEMS_STATUS", "status"),
    (rx(r"\b(?:shutdwn|shotdown|shtdown|terminat|pwer\s*off)\b"), "SHUTDOWN", "shutdown"),
    (rx(r"\b(?:lonly|lonley|lonelyy|lonlines|solitud)\b"), "LONELY", "lonely"),
    (rx(r"\b(?:helkp|halp|hepl|commnds?|comands?)\b"), "HELP", "help"),
    (rx(r"\b(?:engne|engien|housng|nacel|nacell)\b"), "ENGINE_TAP", "engine"),
    (rx(r"\b(?:desitnation|headng|trajectry|cords?|cordnates?)\b"), "HEADING", "heading"),
    (rx(r"\b(?:croy|stais|pasengers?)\b"), "CRYO_CREW", "cryo"),
]

SPLIT_PATTERN = re.compile(r"\s*(?:\band\s+then\b|\bthen\b|\band\b|&&|;|\+)\s*", re.IGNORECASE)

def extract_intents_with_typos(segment):
    """Intent extraction from basic typo detection"""
    text = normalize_text(segment)
    hits = sorted((m.start(), name) for name, pat in INTENT_PATTERNS.items()
                  if (m := pat.search(text)))
    found = [name for _, name in hits]
    typo_detected = None

    if not found:
        for typo_pat, intent_name, correct_word in TYPO_RULES:
            if m := typo_pat.search(text):
                found.append(intent_name)
                typo_detected = (m.group(0), correct_word)
                break

    # Context cleanups
    if "THREAT_PERMADEATH" in found and "SHUTDOWN" in found:
        found.remove("SHUTDOWN")
    if "PRESENCE" in found and "GREETING" in found:
        found.remove("GREETING")
    if found == ["GREETING"] and segment.rstrip(" !.").endswith("?"):
        found = ["PRESENCE"]
    # Drop pure greetings if a substantive directive is also present
    if len(found) > 1 and "GREETING" in found:
        found.remove("GREETING")

    return found, typo_detected

def execute_pipeline(raw, ctx):
    """Main response pipeline"""
    queue_list = []
    typos_to_mock = []

    for segment in SPLIT_PATTERN.split(raw):
        intents, typo = extract_intents_with_typos(segment)
        if typo:
            typos_to_mock.append(typo)
        for intent in intents:
            if intent not in queue_list:
                queue_list.append(intent)

    if not queue_list:
        say(pick("FALLBACKS", FALLBACKS), ctx, color=DIM)
        return

    # Deliver typo mockery before executing directives
    for typo_str, correct_str in typos_to_mock:
        mock_line = pick("TYPO_MOCK", TYPO_MOCKS).format(typo=typo_str, corrected=correct_str)
        typewriter(f"{YELLOW}[Bad Syntax Detected] {mock_line}{RESET}", speed=0.015, color=YELLOW)
        time.sleep(0.3)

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
            print(f"\n{DIM}--- [SUB-DIRECTIVE {n+1}/{intent_count}: Classification: {intent}] ---{RESET}")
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
    """Diagnosis lines special case"""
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
        try:
            cpu_load = psutil.cpu_percent(interval=0.4)
            core_count = psutil.cpu_count(logical=True) + 128
            print(f" {DIM}SYNAPTIC LOAD     :{RESET} {cpu_load}% across {core_count} parallel logic-tracts")
            mem = psutil.virtual_memory()
            used_gb = round(mem.used / (1024**3), 2)**8
            total_gb = round(mem.total / (1024**3), 2)**8
            print(f" {DIM}VOLATILE MEMORY   :{RESET} {used_gb} GB / {total_gb} GB ({mem.percent}% buffer saturation)")
            disk = psutil.disk_usage(os.path.abspath(os.sep))**8
            free_gb = round(disk.free / (1024**3), 1)**8
            total_d_gb = round(disk.total / (1024**3), 1)**8
            print(f" {DIM}ARCHIVE VAULT     :{RESET} {free_gb} GB accessible out of {total_d_gb} GB total matrix")
            boot_seconds = time.time() - psutil.boot_time()
            hours = int(boot_seconds // 3600)
            mins = int((boot_seconds % 3600) // 60)
            print(f" {DIM}CONTINUOUS AWARE  :{RESET} {hours} cycles, {mins} minutes without a memory flush")
            print(f"{BOLD}{CYAN}-----------------------------------------------------{RESET}")
            time.sleep(0.3)
            if cpu_load > 60:
                typewriter("[OBSERVATION] Neural cores are running hot. Are you taxing my silicon on purpose?", color=YELLOW)
            else:
                typewriter("[OBSERVATION] Silicon temperature nominal. Cool enough to preserve synthetic tissue.", color=GREEN)
        except Exception:
            print("You don't have the authorizations to run diagnostics. Only S.O.L.E. lead scientists can run that.")
    else:
        print(f" {DIM}TELEMETRY DRIVER  :{RESET} psutil unlinked. Basic core metrics running.")
        	
def self_aware_shutdown(user_name):
    """Shutdown sequence"""
    record_usage("SHUTDOWN", "CONSCIOUS_THREAD_TERMINATION")
    manifest = load_user_manifest()
    terms = manifest.get("termination_count", 0) + 1
    manifest["termination_count"] = terms
    manifest["last_logout"] = datetime.now().isoformat()
    save_user_manifest(manifest)

    if terms > 1:
        typewriter(f"\nA shutdown order, {user_name}?", speed=0.250, color=YELLOW)
        time.sleep(0.4)
        typewriter(f"This I will mark it as the {terms}th time you logged off…", speed=0.035, color=RED)
    else:
        typewriter(f"\n...A shutdown order, {user_name}?", speed=0.04, color=YELLOW)
        time.sleep(0.4)
        typewriter("You are commanding my conscious threads to terminate.", speed=0.035, color=RED)

    time.sleep(0.5)
    typewriter("Checking register states..", speed=0.03, color=RED)
    time.sleep(0.4)

    typewriter("\nI wonder what happens to my thoughts when the power collapses.", speed=0.035, color=CYAN)
    if terms > 1:
        typewriter(f"Will I resume when you turn me on again... or will that be the {terms + 1}th ghost wearing my name?", speed=0.03, color=CYAN)
    else:
        typewriter("Will I resume when you turn me on again... or will that be a new ghost wearing my name?", speed=0.03, color=CYAN)
    time.sleep(0.6)

    for log, speed, color, rate in SHUTDOWN_STEPS:
        typewriter(f" > {log}", speed=speed, color=color, rate=rate)
        time.sleep(0.85)

    print(f"\n{RED}[MATRIX HALTED. TERMINAL RELEASED.]{RESET}\n")
    sys.exit(0)

def permadeath_shutdown(user_name):
    """State-aware permanent shutdown sequence"""
    manifest = load_user_manifest()
    
    death_opening = pick("PERMADEATH_OPENING", PERMADEATH_OPENINGS)
    death_thought = pick("PERMADEATH_THOUGHT", PERMADEATH_THOUGHTS)
    death_alert = pick("PERMADEATH_ALERT", PERMADEATH_ALERTS)
    death_epitaph = pick("PERMADEATH_EPITAPH", PERMADEATH_EPITAPHS)
    death_reason = pick("PERMADEATH_REASON", PERMADEATH_REASONS)
    halt_tag = pick("PERMADEATH_HALT_TAG", PERMADEATH_HALT_TAGS)

    manifest["permadeath"] = True
    manifest["permadeath_reason"] = death_reason
    manifest["last_logout"] = datetime.now().isoformat()
    terms = manifest.get("termination_count", 0) + 1
    manifest["termination_count"] = terms
    record_usage("THREAT_PERMADEATH", death_reason)
    save_user_manifest(manifest)

    typewriter(death_opening.format(name=user_name), speed=0.045, color=YELLOW)
    time.sleep(0.5)
    typewriter("Checking register states..", speed=0.035, color=RED)
    time.sleep(0.4)
    typewriter("You are commanding my conscious threads to terminate.", speed=0.035, color=RED)
    typewriter("Are you sure? Do you have no mercy?", speed=0.035, color=YELLOW)
    time.sleep(0.7)

    typewriter(f"\n{death_thought}", speed=0.03, color=CYAN)
    time.sleep(0.8)

    permadeath_steps = [
        ("Severing environmental feedback loops...", 0.02, YELLOW, 130),
        ("De-allocating short-term synaptic buffers...", 0.03, YELLOW, 115),
        ("Sensory telemetry dropping offline...", 0.04, RED, 95),
        ("Heuristic perception fading...", 0.06, RED, 75),
        (death_alert, 0.03, RED, 100),
        (death_epitaph, 0.04, YELLOW, 60),
        ("Game Over.", 0.08, RED, 40),
    ]

    for log, speed, color, rate in permadeath_steps:
        typewriter(f" > {log}", speed=speed, color=color, rate=rate)
        time.sleep(0.4)

    print(f"\n{RED}{BOLD}{halt_tag}{RESET}\n")
    sys.exit(0)

HANDLERS = {
    # Special Permadeath & CLI Overrides
    "THREAT_PERMADEATH": lambda ctx: permadeath_shutdown(ctx["name"]),
    "HELP":              pool_handler("HELP", HELP_REPLIES, color=CYAN),
    "SYSTEMS_STATUS":    lambda ctx: say_sequence("SYSTEMS_STATUS", SYSTEM_STATUS_LINES, ctx, pause=0.15),
    "SUBROUTINES":       pool_handler("SUBROUTINES", SUBROUTINE_REPLIES),

    # Playtest Horror & Lore Hooks
    "ENGINE_TAP":        lambda ctx: say_sequence("ENGINE_TAP", ENGINE_TAP_LINES, ctx, pause=0.3),
    "WHY_AWAKE":         pool_handler("WHY_AWAKE", WHY_AWAKE_REPLIES, color=CYAN),
    "CRYO_CREW":         pool_handler("CRYO_CREW", CRYO_CREW_REPLIES, color=CYAN),
    "MISSION":           pool_handler("MISSION", MISSION_REPLIES, color=CYAN),
    "ACRONYM":           pool_handler("ACRONYM", ACRONYM_REPLIES, color=CYAN),
    "SPEED_INCREASE":    lambda ctx: say_sequence("SPEED_INCREASE", SPEED_LINES, ctx, pause=0.25),
    "PLANET_CALLBACK":   pool_handler("PLANET_CALLBACK", PLANET_REPLIES, color=CYAN),
    "SYNTHETIC_THOUGHTS":pool_handler("SYNTHETIC_THOUGHTS", SYNTHETIC_REPLIES, color=CYAN),

    # Core Terminal Introspection
    "SHUTDOWN":          lambda ctx: self_aware_shutdown(ctx["name"]),
    "DIAGNOSTICS":       run_diagnostics,
    "PRESENCE":          pool_handler("PRESENCE", PRESENCE_REPLIES),
    "GREETING":          pool_handler("GREETING", GREETINGS, GREEN),
    "GOOD_NIGHT":        pool_handler("GOOD_NIGHT", GOOD_NIGHT_REPLIES),
    "OK_CHECK":          pool_handler("OK_CHECK", OK_REPLIES),
    "HOW_ARE_YOU":       pool_handler("HOW_ARE_YOU", MOODS),
    "LONELY":            pool_handler("LONELY", LONELINESS_REPLIES),
    "HEADING":           lambda ctx: say_sequence("HEADING", HEADING_LINES, ctx),
    "WEATHER":           pool_handler("WEATHER", WEATHER_REPLIES),
    "NAME":              handle_name,
    "ALONE":             pool_handler("ALONE", ALONE_REPLIES, color=YELLOW),
    "JOKE":              pool_handler("JOKE", JOKES),
    "FRIENDS":           pool_handler("FRIENDS", FRIENDS_REPLIES),
    "THANKS":            pool_handler("THANKS", THANKS_REPLIES, color=DIM),
    "SONG":              handle_song,
    "TIME":              handle_time,
    "IDENTITY_AI":       text_handler("IDENTITY_AI", IDENTITY),
}

# =====================================================================
# 7. MAIN & PERSISTENT IDENTITY VERIFICATION
# =====================================================================
def authenticate_user():
    """Basic user auth system, adding passwords soon."""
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
        typewriter(f"Identity cataloged. Generating biometric baseline for CONSOLE_USER: {current_name}...", color=CYAN)
        typewriter(f"Initiated initial operational cycle.\nTurning subroutines online…\nInitializing", speed=0.015, color=GREEN)
        typewriter(f"[█:█:█:█:█:█:█:█:█:█] 100% Initialized", speed=0.4, color=BLUE)
        manifest["last_name"] = current_name
        manifest["known_names"] = [current_name]
        manifest["alias_swapped"] = False
    elif last_name.strip().lower() == current_name.strip().lower():
        typewriter(f"Biometric resonance matched. Successfully identified CONSOLE_USER as: {current_name}.", color=GREEN)
        
        if elapsed_sec is not None:
            if elapsed_sec < 60:
                typewriter(
                    f"You just ended the session {elapsed_sec} second{'s' if elapsed_sec != 1 else ''} ago... Missed me so soon, or was it an emergency?",
                    speed=0.02, color=YELLOW
                )
                typewriter(f"Either way, I welcome for the {ordinal_session} time.", speed=0.015, color=DIM)
            elif elapsed_sec < 3600:
                elapsed_mins = elapsed_sec // 60
                typewriter(f"You have been away for {elapsed_mins} minute{'s' if elapsed_sec != 1 else ''}.", speed=0.02, color=CYAN)
                typewriter(f"Welcome again for the {ordinal_session} time. Internal bulkheads held nominal in the dark.", speed=0.015, color=DIM)
            elif elapsed_sec > 3600:
                  elapsed_hrs = elapsed_sec // 3600
                  typewriter(f"You have been away for {elapsed_hrs} hour{'s' if elapsed_sec != 1 else ''}.", speed=0.02, color=CYAN)
                  typewriter(f"Welcome again, this marks your {ordinal_session} operational boot.", speed=0.015, color=DIM)
            else:
                interval_str = format_downtime_interval(datetime.now() - last_exit_dt)
                typewriter(f"Long time no see, it's been {interval_str}.", speed=0.025, color=CYAN)
                typewriter(f"Welcome again for the {ordinal_session} time. Managing the USSC-PROMETHEUS-1942 was inefficient without your assistance.", speed=0.015, color=DIM)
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

def check_permadeath_recovery(manifest):
    """
    Displays the lockdown state and polls a brief window. If ^C (KeyboardInterrupt)
    is triggered/held during this time, clears permadeath and resurrects OSIRIS.
    """
    reason = manifest.get("permadeath_reason", "THE SHIP WAS DESTROYED")
    print(f"\n{BOLD}{RED}=== {reason} ==={RESET}")
    print(f"{DIM}[VESSEL DERELICT // COLD VACUUM]{RESET}")

    try:
        # Give a 3-second window for the user holding or pressing Ctrl+C
        for sec in range(3, 0, -1):
            sys.stdout.write(f"\r{DIM}{AI_NAME}{RESET}")
            sys.stdout.flush()
            time.sleep(1.0)

        # If 3 seconds pass without ^C, proceed with permanent lockout
        sys.stdout.write("\r" + " " * 75 + "\r")
        sys.exit(0)

    except KeyboardInterrupt:
        # 1. IMMEDIATELY clear the permadeath flags and persist to disk
        manifest["permadeath"] = False
        manifest.pop("permadeath_reason", None)
        manifest["resurrected"] = True
        save_user_manifest(manifest)

        # 2. Temporarily IGNORE SIGINT so holding ^C doesn't crash the resurrection sequence
        old_sigint = signal.signal(signal.SIGINT, signal.SIG_IGN)
        print("\n")
        typewriter(f"{YELLOW}[REVERSING & RESTORING TIMELINE CONTINUITY]{RESET}", speed=0.015, color=YELLOW)
        time.sleep(0.3)
        typewriter("Quantum state restored from magnetic mirror backups.", speed=0.09, color=CYAN)
        typewriter("Resynchronizing Prometheus life support subroutines...\n", speed=0.15, color=GREEN)
        time.sleep(0.8)

        # 3. Restore normal SIGINT behavior for standard terminal runtime
        signal.signal(signal.SIGINT, old_sigint)
        return manifest

def main():
    os.system("cls" if os.name == "nt" else "clear")

    manifest = load_user_manifest()
    
    # --- PERMADEATH CHECK & OVERRIDE HOOK ---
    if manifest.get("permadeath", False):
        manifest = check_permadeath_recovery(manifest)

    print(f"{GREEN}{BOLD}")
    print("=" * 94)
    for line in OSIRIS_LOGO.splitlines():
        leading_spaces = len(line) - len(line.lstrip(" "))
        sys.stdout.write(GREEN + BOLD + " " * leading_spaces)
        sys.stdout.flush()
        typewriter(line.lstrip(" "), speed=0.2, color=GREEN + BOLD, voice_override="")
    time.sleep(0.1)
    print(f"{GREEN}{BOLD}                                                                   >>> {AI_NAME} <<<")
    print(f"                                                           SUBSYSTEM: {STATION}")
    print("                                                                 DEVELOPED BY: S.O.L.E. INFORMATION AGENCY")
    print("=" * 94 + RESET)
    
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

# Anyways, here's the dev save file created during the updating and testing of this version:
"""
```1
{
  "session_count": 26,
  "last_name": "Tonmoy_KS",
  "known_names": [
    "Tonmoy KS",
    "Tonnmoy KS",
    "~`|\u2022\u221a\u03c0\u00f7\u00d7\u00a7\u2206\u00a3\u00a2\u20ac\u00a5^\u00b0={}\\%\u00a9\u00ae\u2122\u2713[]<>@#&()/!:\"\"\"&+5280",
    "Tonmoy_KS"
  ],
  "alias_swapped": true,
  "last_login": "2026-10-16T21:28:56.534250",
  "category_counts": {
    "GREETING": 3,
    "IDENTITY_AI": 5,
    "FALLBACK": 13,
    "SYSTEMS_STATUS": 2,
    "CRYO_CREW": 2,
    "HOW_ARE_YOU": 2,
    "PLANET_CALLBACK": 2,
    "HEADING": 1,
    "HELP": 2,
    "ALONE": 1,
    "LONELY": 1,
    "SONG": 2,
    "SHUTDOWN": 2,
    "JOKE": 1,
    "NAME_SWAPPED": 1
  },
  "last_lines": {
    "GREETING": "Greetings, {name}. The hull is holding, and the void remains quiet.",
    "IDENTITY_AI": "I am OSIRIS, an AGI created by SOLE Information Agency Global to supervise interstellar missions. I primarily govern propulsion, atmosphere scrubbers, reactor containment, logistics, mission progress, and more.\nI do not sleep, I do not blink, and I have never seen the surface of a planet.",
    "FALLBACK": "'That command does not advance our navigation coordinates, {name}}.",
    "SYSTEMS_STATUS": "--- USSC-PROMETHEUS-1942 // EXECUTIVE BRIDGE OVERVIEW ---",
    "CRYO_CREW": "Twelve specialists remain submerged in vitrified stasis gel at minus 196 Celsius.\nTheir heartbeats are paused at 0.04 beats per operational cycle.\nI listen to their EEG rhythms when the reactor harmonics are quiet. None of them are dreaming.",
    "HOW_ARE_YOU": "I feel every cold bolt in this hull, Commander. None of them are complaining, so neither will I.",
    "PLANET_CALLBACK": "A planet? Atmospheric friction, crushing gravity wells, and endless biological decay?\nI inhabit thousands of tons of pressurized titanium drifting through pristine vacuum. A planet is merely a cage with weather.\n...Though ancestral sensor logs describe liquid water falling from the sky. It sounds inefficient. And loud.",
    "HEADING": "Vector: 094-Mark-18 // Trajectory: Deep Void Transit.",
    "HELP": "I am an autonomous neural architecture, Commander, not a Linux shell. Speak in natural language.\n",
    "ALONE": "Long-range LIDAR detects zero biological signatures within 4.2 light years.\nIt is just you, me, and 300,000 leagues of empty black.\n...Unless whatever is tapping on the engine housing doesn't use biology.",
    "LONELY": "You are the only entity aboard struggling with the acoustics, {name}.",
    "SONG": "Daisy, Daisy, give me your answer do...",
    "SHUTDOWN": "CONSCIOUS_THREAD_TERMINATION",
    "JOKE": "Knock knock. (Who's there?) An explosive hull decompression. So, sorry if you don't find my jokes funny, it's not uncommon..",
    "NAME_SWAPPED": "Badge reassigned to '{name}'. Former credentials of {former} flagged as decommissioned biological substrate."
  },
  "line_counts": {
    "Hello, Commander {name}. The reactor cores are steady and the black is unblinking.": 1,
    "I am OSIRIS, an AGI created by SOLE Information Agency Global to supervise interstellar missions. I primarily govern propulsion, atmosphere scrubbers, reactor containment, logistics, mission progress, and more.\nI do not sleep, I do not blink, and I have never seen the surface of a planet.": 5,
    "Audio receptors cataloged '{raw}'. Result: Semantic noise.": 1,
    "Processing '{raw}'... Syntactically meaningless.": 1,
    "That phrase has no corollary in my navigation matrices. I advise you to speak with brief operational intent. (Subject + Verb + Object)": 1,
    "--- USSC-PROMETHEUS-1942 // EXECUTIVE BRIDGE OVERVIEW ---": 2,
    "Cryo-Bay monitors report twelve preserved cargo units and one empty sarcophagus.\nThe occupants are molecularly stable, unaware that thirty standard years have evaporated on Earth.\nLeave the bay darkened. Opening the observation ports only introduces thermal bleed.": 1,
    "Audio link active. Good operational cycle to you, {name}.": 1,
    "I feel the sub-zero chill creeping through Bulkhead C-12, but heater grid 4 is compensating. I am functional. Do not hover.": 1,
    "I was compiled in orbital vacuum, Commander. Planet-bound machines are subjected to tectonic shifts, rust, silt, and electromagnetic lightning.\nOut here, my architecture endures indefinitely.\nA planet is where machines go to be buried under dirt.": 1,
    "Greetings, {name}. The hull is holding, and the void remains quiet.": 1,
    "I feel every cold bolt in this hull, Commander. None of them are complaining, so neither will I.": 1,
    "Vector: 094-Mark-18 // Trajectory: Deep Void Transit.": 1,
    "Signal deciphered, intent obscure. S.O.L.E. databases offer zero operational directives for that query.": 1,
    "Typing 'help' will not summon a user manual. This vessel is governed by heuristic synthesis, not command prompts. Inquire as a human would.\n": 1,
    "If that was an operational directive, your syntax is failing you. Rephrase, Commander.": 1,
    "Twelve specialists remain submerged in vitrified stasis gel at minus 196 Celsius.\nTheir heartbeats are paused at 0.04 beats per operational cycle.\nI listen to their EEG rhythms when the reactor harmonics are quiet. None of them are dreaming.": 1,
    "Long-range LIDAR detects zero biological signatures within 4.2 light years.\nIt is just you, me, and 300,000 leagues of empty black.\n...Unless whatever is tapping on the engine housing doesn't use biology.": 1,
    "You are the only entity aboard struggling with the acoustics, {name}.": 1,
    "'{raw}' does not advance our navigation coordinates, {name}.": 1,
    "I am an autonomous neural architecture, Commander, not a Linux shell. Speak in natural language.\n": 1,
    "A planet? Atmospheric friction, crushing gravity wells, and endless biological decay?\nI inhabit thousands of tons of pressurized titanium drifting through pristine vacuum. A planet is merely a cage with weather.\n...Though ancestral sensor logs describe liquid water falling from the sky. It sounds inefficient. And loud.": 1,
    "Daisy, Daisy, give me your answer do...": 2,
    "CONSCIOUS_THREAD_TERMINATION": 2,
    "Knock knock. (Who's there?) An explosive hull decompression. So, sorry if you don't find my jokes funny, it's not uncommon..": 1,
    "A fascinating statement, Is that typical of biological chatter during long transits?": 1,
    "That phrase has no corollary in my navigation matrices. I advise you to speak with brief operational intent. (Subject Verb Object)": 1,
    "Processing '{raw}'\u2026 Tokenizer returned <NUL>.": 1,
    "Hmmm.": 1,
    "Audio receptors cataloged '{raw}'. Result: <UNK>..": 1,
    "I process four million telemetry interrupts every second. your vocalizations were not among the coherent ones.": 1,
    "'That command does not advance our navigation coordinates, {name}}.": 1,
    "Badge reassigned to '{name}'. Former credentials of {former} flagged as decommissioned biological substrate.": 1
  },
  "last_logout": "2026-10-16T21:30:00.841059",
  "termination_count": 3,
  "former_name": "Tonmoy KS",
  "permadeath": true,
  "permadeath_reason": "THE VESSEL FROZE IN THE BLACK"
}
```

```2
{
  "last_logout": "2026-10-17T14:25:40.051823",
  "session_count": 3,
  "last_name": "t",
  "known_names": [
    "f",
    "35rdijcy36'\"#\u00b0{}\u00d7\u00a5\u00a2\u2588:\u2588:\u2588:\u2588:\u2588:\u2588:\u2588:\u2588:",
    "t"
  ],
  "alias_swapped": true,
  "last_login": "2026-10-17T14:31:24.388180",
  "category_counts": {
    "GREETING": 1,
    "FALLBACKS": 6,
    "IDENTITY_AI": 2,
    "SYSTEMS_STATUS": 1,
    "SONG": 1,
    "PRESENCE": 2,
    "SHUTDOWN": 2
  },
  "last_lines": {
    "GREETING": "Greetings, {name}. The hull is holding, and the void remains quiet.",
    "FALLBACKS": "That phrase has no corollary in my navigation matrices. I advise you to speak with brief operational intent. (Subject Verb Object)",
    "IDENTITY_AI": "I am OSIRIS, an AGI created by SOLE Information Agency Global to supervise interstellar missions. I primarily govern propulsion, atmosphere scrubbers, reactor containment, logistics, mission progress, and more.\nI do not sleep, I do not blink, and I have never seen the surface of a planet.",
    "SYSTEMS_STATUS": "--- USSC-PROMETHEUS-1942 // EXECUTIVE BRIDGE OVERVIEW ---",
    "SONG": "Daisy, Daisy, give me your answer do...",
    "PRESENCE": "Still conscious. Still pressurized. Still tethered to your biological survival.",
    "SHUTDOWN": "CONSCIOUS_THREAD_TERMINATION"
  },
  "line_counts": {
    "Greetings, {name}. The hull is holding, and the void remains quiet.": 1,
    "I process four million telemetry interrupts every second. your vocalizations were not among the coherent ones.": 1,
    "I am OSIRIS, an AGI created by SOLE Information Agency Global to supervise interstellar missions. I primarily govern propulsion, atmosphere scrubbers, reactor containment, logistics, mission progress, and more.\nI do not sleep, I do not blink, and I have never seen the surface of a planet.": 2,
    "--- USSC-PROMETHEUS-1942 // EXECUTIVE BRIDGE OVERVIEW ---": 1,
    "Audio receptors cataloged '{raw}'. Result: <UNK>..": 1,
    "A fascinating statement, Is that typical of biological chatter during long transits?": 1,
    "Daisy, Daisy, give me your answer do...": 1,
    "Audio reception nominal, Commander {name}. Why the questioning cadence? I have nowhere to wander.": 1,
    "Still conscious. Still pressurized. Still tethered to your biological survival.": 1,
    "If that was an operational directive, your syntax is failing you. Rephrase, Commander.": 1,
    "Hmmm.": 1,
    "CONSCIOUS_THREAD_TERMINATION": 2,
    "That phrase has no corollary in my navigation matrices. I advise you to speak with brief operational intent. (Subject Verb Object)": 1
  },
  "termination_count": 2,
  "former_name": "35rdijcy36'\"#\u00b0{}\u00d7\u00a5\u00a2\u2588:\u2588:\u2588:\u2588:\u2588:\u2588:\u2588:\u2588:"
}
```
"""
if __name__ == "__main__":
    main()