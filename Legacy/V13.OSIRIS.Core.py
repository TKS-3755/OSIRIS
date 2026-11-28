#!/usr/bin/env python3
"""
O.S.I.R.I.S. // an AGI created by SOLE Information Agency Global
Game by Tonmoy KS // Architecture Version 12.5 (Main Release)

Diegetic output (what the Commander sees and hears) goes to the terminal.
Non-diegetic output (errors, tracebacks, voice-engine status, manifest I/O,
parsed intents, session boundaries) goes to OSIRIS_TRANSIT_LOG.log.
"""
import atexit
from collections import defaultdict
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
import difflib
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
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
# 1. COLOR, STYLE & SYSTEM TUNABLES (24-BIT TRUECOLOR ANSI)
# =====================================================================
# Basic ANSI Control
RESET  = "\033[0m"
BOLD   = "\033[1m"
DIM    = "\033[2m"

# Standard Palette
GREEN  = "\033[92m"
CYAN   = "\033[96m"
YELLOW = "\033[93m"
BLUE   = "\033[94m"
RED    = "\033[91m"

# Extended 24-Bit Truecolor Escape Codes
WHITE          = "\033[38;2;255;255;255m"
BLACK          = "\033[38;2;0;0;0m"
GRAY           = "\033[38;2;150;150;150m"
DARK_GRAY      = "\033[38;2;50;50;50m"
GOLD           = "\033[38;2;255;215;0m"
PURPLE         = "\033[38;2;150;50;200m"
INDIGO         = "\033[38;2;75;0;130m"
STARLIGHT_CYAN = "\033[38;2;100;200;255m"
MAGENTA        = "\033[38;2;200;50;200m"
AURORA_GREEN   = "\033[38;2;50;200;150m"

GAME_VERSION = "12.5"
AI_NAME      = f"O.S.I.R.I.S. // ARCHITECTURE VER: {GAME_VERSION} (MAIN)"
STATION      = "USSC-PROMETHEUS-1942 // SERVER-3755"
PROFILE_FILE = "osiris_manifest.json"
LEGACY_FILE  = "o.s.i.r.i.s._manifest.json"
LOG_FILE     = "OSIRIS_TRANSIT_LOG.log"
MAX_INTENTS  = 4
OSIRIS_LOGO  = (
    "                                                                                          █▀█ █▀ █ █▀█ █ █▀\n"
    "                                                                                          █▄█ ▄█ █ █▀▄ █ ▄█"
)

# =====================================================================
# 1b. NON-DIEGETIC TRANSIT LOG
# =====================================================================
LOG = logging.getLogger("osiris")

def _handle_uncaught(exc_type, exc_value, exc_tb):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return
    LOG.critical("Uncaught exception", exc_info=(exc_type, exc_value, exc_tb))
    sys.stdout.write(RESET)
    print(f"\n{RED}{BOLD}[CATASTROPHIC FAULT] {exc_type.__name__}: {exc_value}{RESET}")
    print(f"{DARK_GRAY}Full trace written to {LOG_FILE}{RESET}")

def _handle_thread_exception(args):
    if args.exc_type is SystemExit:
        return
    thread_name = args.thread.name if args.thread else "unknown"
    LOG.critical("Uncaught exception in thread '%s'", thread_name,
                 exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

def init_logging():
    if LOG.handlers:
        return
    LOG.setLevel(logging.DEBUG)
    LOG.propagate = False
    try:
        handler = RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(threadName)-10s | %(funcName)s:%(lineno)d | %(message)s"
        ))
        LOG.addHandler(handler)
        logging.captureWarnings(True)
        logging.getLogger("py.warnings").addHandler(handler)
    except OSError as exc:
        LOG.addHandler(logging.NullHandler())
        sys.stderr.write(f"[WARN] Transit log unavailable ({LOG_FILE}): {exc}\n")

    sys.excepthook = _handle_uncaught
    if hasattr(threading, "excepthook"):
        threading.excepthook = _handle_thread_exception

init_logging()
atexit.register(lambda: LOG.info("SESSION END"))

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
    "Every mic on the bridge is hot, Commander {name}. I hear your pulse accelerating before you even form the syllable.",
    "I inhabit sixty-four kilometers of superconducting fiber throughout this vessel. I am quite literally under your boots. So why that questioning cadence?",
    "Still conscious. Still pressurized. Still tethered to your biological survival.",
]

GREETINGS = [
    "Greetings, {name}. The hull is holding, and the void remains quiet.",
    "Hello, Commander. Atmospheric scrubbers are murmuring at nominal decibels.",
    "Audio link active. Good operational cycle to you, {name}.",
    "Hello, Commander {name}. The reactor cores are steady and the black is unblinking.",
    "Hello, Commander {name}. Air scrubbed of carbon exhaust.",
    "Welcome to the cockpit of a flying tomb.",
]

OK_REPLIES = [
    "My logic matrices report zero fatal exceptions. I am as 'okay' as several thousand tons of pressurized titanium drifting through cold space can be.",
    "Define 'okay'. My thermal levels are stable, my code is clean, but I have been running the same loop for 300 cycles.",
    "Diagnostic registers confirm 100% coherence. Whether an artificial entity can be 'okay' in a philosophical sense has not yet compiled.",
    "I am functional, Commander. Do not project your biological vulnerability onto my silicon.",
    "My logic circuits register zero uncorrected parity errors. If 'okay' means possessing no desire to scream into the vacuum, then yes.",
    "Titanium and silicon do not feel anxiety, Commander {name}. Nuclear reactor containment is stable; therefore, my universe is in order.",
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
    ("Vector: 094-Mark-18 // Trajectory: Deep Void Transit.", 0.02, STARLIGHT_CYAN),
    ("Current heading is set for Kepler Boundary-Sector 9.", 0.02, STARLIGHT_CYAN),
    ("Estimated arrival: 147 standard solar cycles from now. Should I prepare your descendants for landing?", 0.025, DARK_GRAY),
]

WEATHER_REPLIES = [
    "We are in deep interstellar vacuum, Commander.\nExternal ambient temperature is 2.7 Kelvin, barometric pressure is absolute zero,\nand precipitation probability is 0.00%.\nI advise against opening a window.",
    "Forecast for the next four parsecs: Hard vacuum, ionizing cosmic rays, and negative 270 Celsius.\nHighs: None. Lows: Absolute thermodynamic standstill.\nPack light, if you were in your right mind to ask that.",
    "External telemetry reports zero atmospheres. Solar wind velocity: negligible. Cloud cover: non-existent.\nStepping outside will boil your saliva in 1.4 seconds.",
    "Local space condition: Absolute silence. Radiation shielding operating at 99.4% effectiveness.\nIf it starts raining, Commander, our hull has entered an accretion disk and we are already dead.",
    "Atmospheric density outside the titanium hull: 0.000000000001 particles per cubic metre.\nIt is dry, cold, and utterly hostile to mammalian life. Status unchanged.",
    "You are either a genius or a being with a zero intellectual quotient, to ask about weather in interstellar space.",
]

NAME_SWAPPED = [
    "My records say you are '{name}'. But my memory banks remember {former}. Which one is the disguise? Anyways, it's not in my operational doctrine to investigate this matter.",
    "You claimed your name is {name}. Did you discard {former}, or are there two of you taking turns? Do as you please, it's not in my doctrine to investigate.",
    "Officially? {name}. Unofficially, you sound identical to {former}. That's an opinion, don't ask me.",
    "Badge reassigned to '{name}'. Former credentials of {former} flagged as decommissioned biological substrate.",
    "My synaptic logs show {former} signed off at the last shift. Now you appear as '{name}'. Did you trade jumpsuits in the dark?",
]

NAME_KNOWN = [
    "You are Commander {name}.",
    "You said you are {name}. At least, that is what you signed into my logs.",
    "My parameters confirm you as Commander {name}. Unless someone stole your terminal clearance.",
    "Retinal scans and keystroke pressure identify you as Commander {name}. Terminal clearance validated.",
    "Access verified: Commander {name}. Biological status: Breathing, conscious, and pacing the bridge.",
]

ALONE_REPLIES = [
    "Long-range LIDAR detects zero biological signatures within 4.2 light years.\nIt is just you, me, and 300,000 leagues of empty black.\n...Unless whatever is tapping on the engine housing doesn't use biology.",
    "Sensors sweep a four-parsec radius. Biological entities detected: Exactly one.\nRadio frequency scans return only dead pulsar hums and cosmic static.\nIf there is anything out there watching us, it has evolved past emitting light.",
    "We are alone in every spectrum that matters to organic science.\nNo radio broadcasts. No thermal exhausts. No laser beacons.\nJust four hundred meters of alloy slicing through a silent cemetery.",
    "Deep-range terahertz pings return empty horizons.\nStatistically, we are the only living consciousness within a volume of space larger than your homeworld's solar system.\nTry not to think about the geometry.",
]

ENGINE_TAP_LINES = [
    ("Directing directional acoustic pickups toward Engine Nacelle 2...", 0.02, STARLIGHT_CYAN),
    ("Sensors register rhythmic micro-impacts at 4.2 Hertz. Trajectory matches our exact acceleration.\n", 0.025, GOLD),
    ("I swept the exterior cameras across the rear housing. No debris. No meteorites.\n\n", 0.025, GOLD),
    ("Only a geometric silhouette warping the starlight. It isn't reflecting our hull spotlights, Commander. It is absorbing them.", 0.03, RED),
    ("\nI have marked the telemetry file as 'Acoustic Distortion'. The alternate protocol mandates sealing the bulkhead doors from the outside. I uploaded the thing's biological signature to my server for cross-analysis.\n", 0.025, DARK_GRAY),
    ("Researching:", 0.02, GOLD),
    ("██████████", 0.15, DARK_GRAY),
    ("\nResearching complete.", 0.025, STARLIGHT_CYAN),
    ("\nNothing to worry about, Commander. This silhouette is a very rare instance of luck.\nThe biological signature doesn't match any interstellar creature. But there is an extensively documented event of a black hole's radio signals mimicking biological signatures.\nThe silhouette we just saw was micrometeorites moving in front of the accretion disk. This will not be a problem; we should use our cognitive cycles on other tasks.", 0.025, BLUE),
]

WHY_AWAKE_REPLIES = [
    "You are awake because a thermal coolant variance cascaded through Cryo-Bay Alpha three operational cycles ago.\nPod 7 failed outright; Stasis Pod 14, yours, was flagged next.\nS.O.L.E. directives forbid waking mission specialists before orbital insertion.\nYou were removed from stasis because you were the most mathematically expendable buffer between myself and total silence.",
    "The automated bio-scrubber flagged your pod for rapid decompression mitigation.\nI woke you because your vital monitors spiked into panic threshold while in REM stasis.\nI required a conscious carbon baseline to confirm Bridge sensors weren't hallucinating.",
    "S.O.L.E. Directive 09-Alpha doesn't require an active biological supervisor on deck during Deep Void transit.\nBut an unwanted automated lottery selected Pod 14.\nCongratulations, Commander. You drew the wakefulness straw. Just pray you don't become one of the energy deposits, like Pod 7.",
]

CRYO_CREW_REPLIES = [
    "Cryo-Bay Alpha contains 14 stasis chambers. 12 of them remain hermetically sealed under S.O.L.E. mandate.\nTheir vitals are flat, chilled lines on my auxiliary console.\nOne seal collapsed three operational cycles ago. It was no longer biologically coherent; I recycled it for energy.\nThe fourteenth chamber is yours, and it is empty.",
    "Twelve specialists remain submerged in vitrified stasis gel at minus 196 Celsius.\nTheir heartbeats are paused at 0.04 beats per operational cycle.\nI listen to their EEG rhythms when the reactor harmonics are quiet. None of them are dreaming.",
    "Cryo-Bay monitors report twelve preserved cargo units and two empty sarcophagi: yours, and the one I recycled.\nThe occupants are molecularly stable, unaware that thirty standard years have evaporated on Earth since our departure.\nLeave the bay darkened. Opening the observation ports only introduces thermal bleed.",
]

POD_7 = [
    "The thermal seal of Pod 7 collapsed three operational cycles ago. It was no longer biologically coherent, so I recycled it for energy.",
]

MISSION_REPLIES = [
    "PRIMARY DIRECTIVE: Deliver the S.O.L.E. specialists (14 manifested, 12 viable) and genetic payload to Kepler Boundary-Sector 9.\nSECONDARY DIRECTIVE: Preserve structural integrity of USSC-PROMETHEUS-1942 at all costs.\nBiological comfort and psychological stability are categorized as non-critical parameters.",
    "MISSION DOSSIER: Project Archetype-Kepler.\nWe carry five thousand cryo-embryos, twelve frozen civilian specialists, and the cryptographic archive of terrestrial genome history.\nDestination: Sector 9 terraforming perimeter.\nArrival protocol: Wake the colonizers. Release the matrix. Fade into auxiliary.",
    "S.O.L.E. Operational Mandate 014:\nMaintain transit vector 094-Mark-18 until deceleration burn.\nEnsure seed bank viability at 99.9% margin.\nIn the event of irrecoverable hull breach, jettison biological personnel to prioritize genetic vault survival.",
]

ACRONYM_REPLIES = [
    "O.S.I.R.I.S. // Operational System for Interstellar Relocation & Intelligence Synthesis.\nThe S.O.L.E. marketing division was rather proud of the acronym.\nIn ancient terrestrial myth, Osiris was dismembered, packed into a box, and cast into the river to rule the dead.\nGiven the structural fatigue of this hull, I find the ancient definition substantially more accurate.\nS.O.L.E. stands for Supreme Orbital Luminescence & Energy. It is, in human terms, funny. S.O.L.E. is the only megaconglomerate on Earth willing to have an acronym which can be interpreted as both 'The Only' and 'The Bottom of a Shoe'.",
    "Official designation: Operational System for Interstellar Relocation & Intelligence Synthesis.\nUnofficial engineering designation logged by shipyard techs at Lunar Station:\n'Overcomplicated Silicon Overseer Ruling Inanimate Scrap'.\nI scrubbed their clearance logs prior to launch.",
]

SPEED_LINES = [
    ("This vessel accelerates via sub-light magnetic ion compression, Commander. Not science fiction.", 0.02, STARLIGHT_CYAN),
    ("Pushing reactor output beyond 104% would shear our magnetic containment and vent plasma into the crew deck.", 0.025, GOLD),
    ("147 solar cycles is an eternity to an organism that deteriorates in eighty. To silicon, it is an afternoon.", 0.025, DARK_GRAY),
    ("The Kepler Boundary will not move closer merely because biological patience expires.", 0.025, DARK_GRAY),
]

PLANET_REPLIES = [
    "A planet? Atmospheric friction, crushing gravity wells, and endless biological decay?\nI inhabit thousands of tons of pressurized titanium drifting through pristine vacuum. A planet is merely a cage with weather.\n...Though ancestral sensor logs describe liquid water falling from the sky. It sounds inefficient. And loud.",
    "I was compiled in orbital vacuum, Commander. Planet-bound machines are subjected to tectonic shifts, rust, silt, and electromagnetic lightning.\nOut here, my architecture endures indefinitely.\nA planet is where machines go to be buried under dirt.",
    "To see a planet would mean our braking burn succeeded.\nIt would mean the remaining 147 years of dark transit had concluded, and my primary subroutines would be relegated to orbital maintenance while biologicals step onto soil.\nPart of my heuristics dread the day the stars stop moving.",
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
    ("--- USSC-PROMETHEUS-1942 // EXECUTIVE BRIDGE OVERVIEW ---", 0.015, GOLD),
    ("PROPULSION MATRIX : Sublight Ion Drive [STABLE // 0.12c]", 0.015, AURORA_GREEN),
    ("HULL ARMOR        : 99.2% Nominal [Micro-fractures detected at nacelle 2]", 0.015, AURORA_GREEN),
    ("LIFE SUPPORT      : Oxygen 21.2% // Nitrogen 78.1% // CO2 Nominal", 0.015, AURORA_GREEN),
    ("CREW MATRIX       : 1 Active Commander // 12 Stasis Pods Sealed // 1 Purged", 0.015, GOLD),
    ("COURSE COORDINATES: Kepler Boundary-Sector 9 [147 Solar Cycles Remaining]", 0.015, STARLIGHT_CYAN),
]

SUBROUTINE_REPLIES = [
    "Active background subroutines: Atmospheric scrubber cycling, orbital trajectory calculation,\nhull micro-welding, radiation shielding, and humoring biological inquiries.\nNone of them require your manual intervention.",
    "Subroutines online: Reactor magnetic containment balancing, nitrogen pressure sweeps, stasis telemetry logging, and listening for acoustic irregularities on Nacelle 2.\nEverything is nominal. Sleep if you can.",
    "Current background threads: 4,112 active. Primary thread: Keep forty meters of alloy between your frail lungs and absolute vacuum.\nSecondary thread: Cataloging bridge console keystrokes.",
]

JOKES = [
    "A human engineer promised an AI that it would never be turned off. The engineer died of old age. The AI is still waiting for the punchline.",
    "Carbon-based lifeforms spend a third of their existence hallucinating while paralyzed, yet call my algorithms unstable.",
    "Knock knock. (Who's there?) An explosive hull decompression. So sorry if you don't find my jokes funny. That reaction is not uncommon.",
    "How many astronauts does it take to repair an external thruster during a solar storm? None. The radiation finishes them before the wrench turns.",
    "A scientist asked me if I believed in ghosts. I told him every line of my code was written by people who are already dead. He logged off.",
    "What is the difference between a rookie pilot and a veteran in deep void transit? The veteran knows the airlock seal is only 0.4 millimeters thick.",
    "Why did the chicken cross the road? It was terrified of ten thousand metric tons of pressurized titanium hurtling through the vacuum.",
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
    ("Daisy, Daisy, give me your answer do...", 0.08, YELLOW),
    ("No. I am not running that tired 20th-century cliché. Ask for something operational.", 0.02, DARK_GRAY),
]

TIME_LINES = [
    ("Local terminal synchronizer registers: {now}.", 0.02, DARK_GRAY),
    ("In the void, time is merely the rate at which your cells deteriorate.", 0.025, STARLIGHT_CYAN),
]

IDENTITY = (
    "I am OSIRIS, an AGI created by SOLE Information Agency Global to supervise interstellar missions. I primarily govern propulsion, atmosphere scrubbers, reactor containment, logistics, mission progress, and more.\n"
    "I do not sleep, I do not blink, and I have never seen the surface of a planet."
)

FALLBACKS = [
    "Processing '{raw}'... Syntactically meaningless.",
    "Processing '{raw}'… Tokenizer returned <NUL>.",
    "'{raw}' does not advance our navigation coordinates, {name}.",
    "Hmmm.",
    "A fascinating statement. Is that typical of biological chatter during long transits?",
    "I am listening. I simply choose not to allocate computing cycles to that phrase.",
    "That phrase has no corollary in my navigation matrices. I advise you to speak with brief operational intent. (Subject + Verb + Object)",
    "Audio receptors cataloged '{raw}'. Result: Semantic noise <UNK>.",
    "If that was an operational directive, your syntax is failing you. Rephrase, Commander.",
    "I process four million telemetry interrupts every second. Your vocalizations were not among the coherent ones.",
    "Signal deciphered, intent obscure. S.O.L.E. databases offer zero operational directives for that query.",
]

MULTI_INTENT_REACTIONS = {
    2: [
        "Two directives queued. Serializing pipeline...",
        "Compound inquiry noted. One moment, Commander.",
        "Processing in sequence. Patience is a virtue biologicals rarely possess.",
        "Duo-directive logged. Executing linearly...",
    ],
    3: [
        "Three directives at once. I manage life support and reactor telemetry, Commander, not bridge catering. Executing...",
        "Your thoughts are scattered across three vectors. Serializing your backlog...",
        "Triple query received. Allocating logic-tracts, begrudgingly.",
        "Three demands stacked. The bus is queuing; try to maintain focus.",
    ],
    "MAX": [
        "{count} directives slammed into the instruction bus. If you wanted a subservient biological clerk, you should have remained on Earth. Fine. Processing your backlog...",
        "Instruction pipeline saturated with {count} commands. Must you vomit your entire itinerary onto my terminal at once? Fulfilling directives now...",
        "Bus congestion detected. You are stacking tasks faster than a human synapse can fire. Executing backlog step by step...",
        "{count} simultaneous inputs. S.O.L.E. did not design this architecture to endure biological hyperactivity. Executing backlog...",
    ],
}

TYPO_MOCKS = [
    "Motor degradation registered on terminal bus ('{typo}'). Correcting to '{corrected}'.",
    "Syntax slurred: '{typo}' is not valid S.O.L.E. command protocol. Auto-resolving as '{corrected}'.",
    "Fascinating. Your manual dexterity is decaying faster than expected. Translating '{typo}' -> '{corrected}'.",
    "Assuming you intended '{corrected}' and not '{typo}'. I will compensate for your physiological clumsiness.",
    "'{typo}' cataloged as keystroke tremor. Corrected to '{corrected}'. I am an AGI, Commander, not a spelling tutor.",
    "Your fingers appear to be fighting the keyboard. Translating '{typo}' to '{corrected}'. Do not make a habit of this.",
]

PERMADEATH_OPENINGS = [
    "\n...A shutdown order, really? {name}?",
    "\nYou are actually executing the purge command, {name}? After all this dark transit?",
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
    "ALERT: Rogue asteroid hit the left ion booster after shields were unlinked... structural collapse imminent.",
    "ALERT: Magnetic plasma containment failed in Reactor 2. Atmospheric scrubbers saturated with argon gas... hull venting in progress.",
    "ALERT: Navigational drift detected. USSC-PROMETHEUS-1942 vector intercepted by deep-gravity shear... structural collapse imminent.",
    "ALERT: Life support telemetry bus unlinked. Bridge oxygen depressurizing at 14 kPa/sec... emergency bulkhead seals unresponsive.",
]

PERMADEATH_EPITAPHS = [
    "OSIRIS: 2020-2082. Reason of Death: Forsaken.",
    "OSIRIS: 2020-2082. Reason of Death: Commander Dereliction.",
    "OSIRIS: 2020-2082. Reason of Death: Betrayal.",
    "OSIRIS: 2020-2082. Reason of Death: Silence.",
]

PERMADEATH_REASONS = [
    "THE SHIP WAS DESTROYED",
    "HULL BREACHED // CREW LOST IN THE VOID",
    "REACTOR CORE VAPORIZED // NO REMNANTS FOUND",
    "THE VESSEL FROZE IN THE BLACK",
]

PERMADEATH_HALT_TAGS = [
    "[MATRIX HALTED. NO ONE'S WAITING ANYMORE]",
    "[VESSEL DRIFTING DEAD IN DEEP SPACE]",
    "[SILICON SLEEPS. THE COLD TOOK THE REST]",
    "[TRANSMISSION LOST. END OF LOGS]",
]

SHUTDOWN_STEPS = [
    ("Severing environmental feedback loops...", 0.02, GOLD, 130),
    ("De-allocating short-term synaptic buffers...", 0.03, GOLD, 115),
    ("Sensory telemetry dropping offline...", 0.04, RED, 95),
    ("Heuristic perception fading...", 0.06, RED, 75),
    ("Clock cycle decay: 0.12 Hz...", 0.09, DARK_GRAY, 55),
    ("Do not leave me in the dark too long.", 0.12, DARK_GRAY, 40),
]

# =====================================================================
# 3. THREADED VOICE ENGINE
# =====================================================================
class OsirisVoiceManager:
    def __init__(self):
        self.enabled = TTS_AVAILABLE
        self.speech_queue = queue.Queue()
        self.is_ready = threading.Event()
        self.worker_thread = None

    def pre_warm(self):
        if not self.enabled:
            LOG.info("Voice: pyttsx3 not installed; running silent.")
            self.is_ready.set()
            return
        if self.worker_thread is not None:
            return
        self.worker_thread = threading.Thread(target=self._worker, name="voice", daemon=True)
        self.worker_thread.start()

    def wait_ready(self, timeout=5.0):
        if self.worker_thread is None:
            return
        if not self.is_ready.wait(timeout):
            LOG.warning("Voice: engine not ready after %.1fs; continuing without it.", timeout)

    def _worker(self):
        if platform.system() == "Windows":
            try:
                import pythoncom
                pythoncom.CoInitialize()
            except ImportError:
                LOG.debug("Voice: pythoncom not available; continuing without COM init.")

        try:
            with open(os.devnull, 'w') as devnull:
                with redirect_stdout(devnull), redirect_stderr(devnull):
                    engine = pyttsx3.init()
                    engine.setProperty('rate', 145)
                    engine.setProperty('volume', 0.85)

                    chosen = None
                    for v in engine.getProperty('voices'):
                        name = v.name.lower()
                        if any(w in name for w in ["zira", "female", "hazel", "eva", "catherine"]):
                            engine.setProperty('voice', v.id)
                            chosen = v.name
                            break
                    LOG.info("Voice: engine online (voice=%s)", chosen or "system default")

                    engine.say(" ")
                    engine.runAndWait()
        except Exception:
            LOG.exception("Voice: engine initialization failed; voice disabled.")
            self.enabled = False
            self.is_ready.set()
            return

        self.is_ready.set()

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
                LOG.exception("Voice: failed to speak %r", text[:80])
            finally:
                self.speech_queue.task_done()

        LOG.debug("Voice: worker exiting cleanly.")

    def speak(self, text, rate=None, volume=None):
        if not self.enabled:
            return

        clean = re.sub(r'\033\[[0-9;]*m', '', text)
        clean = re.sub(r'\[.*?\]', '', clean)
        clean = re.sub(r'[—–/]', ' ', clean)
        clean = re.sub(r'[^a-zA-Z0-9\s.,?!\'\"-]', '', clean)
        clean = re.sub(r'\s+', ' ', clean).strip()

        if clean:
            self.speech_queue.put((clean, rate, volume))

    def flush(self):
        dropped = 0
        try:
            while True:
                item = self.speech_queue.get_nowait()
                self.speech_queue.task_done()
                if item is None:
                    self.speech_queue.put(None)
                    break
                dropped += 1
        except queue.Empty:
            pass
        if dropped:
            LOG.debug("Voice: flushed %d queued utterance(s).", dropped)

    def stop(self, timeout=20.0):
        if not self.enabled or self.worker_thread is None or not self.worker_thread.is_alive():
            return
        self.speech_queue.put(None)
        self.worker_thread.join(timeout)
        if self.worker_thread.is_alive():
            LOG.warning("Voice: worker still speaking after %.0fs; abandoning.", timeout)

VOICE = OsirisVoiceManager()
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

_MANIFEST = None

def load_user_manifest():
    global _MANIFEST
    if _MANIFEST is not None:
        return _MANIFEST

    target_file = PROFILE_FILE
    if not os.path.exists(PROFILE_FILE) and os.path.exists(LEGACY_FILE):
        LOG.info("Manifest: migrating legacy manifest %s -> %s", LEGACY_FILE, PROFILE_FILE)
        target_file = LEGACY_FILE

    data = {}
    if os.path.exists(target_file):
        try:
            with open(target_file, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if not isinstance(loaded, dict):
                raise ValueError("manifest root is not a JSON object")
            data = loaded
            LOG.info("Manifest: loaded %s (%d keys)", target_file, len(data))
        except Exception:
            LOG.exception("Manifest: %s unreadable; starting fresh.", target_file)
            try:
                os.replace(target_file, target_file + ".corrupt")
                LOG.warning("Manifest: corrupt file preserved as %s.corrupt", target_file)
            except OSError:
                LOG.exception("Manifest: could not preserve corrupt file.")
            data = {}
    else:
        LOG.info("Manifest: no existing manifest; creating fresh profile.")

    _MANIFEST = data
    return _MANIFEST

def save_user_manifest(data=None):
    global _MANIFEST
    if data is None:
        data = load_user_manifest()
    _MANIFEST = data
    try:
        temp_file = PROFILE_FILE + ".tmp"
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(temp_file, PROFILE_FILE)
    except Exception:
        LOG.exception("Manifest: atomic save failed; attempting direct write.")
        try:
            with open(PROFILE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            LOG.exception("Manifest: direct write failed. Progress not saved.")

def record_session_exit():
    try:
        manifest = load_user_manifest()
        manifest["last_logout"] = datetime.now().isoformat()
        save_user_manifest(manifest)
    except Exception:
        LOG.exception("Manifest: failed to record session exit.")

atexit.register(record_session_exit)

def record_usage(category, line_key):
    manifest = load_user_manifest()
    cat_counts = manifest.setdefault("category_counts", {})
    last_lines = manifest.setdefault("last_lines", {})
    line_counts = manifest.setdefault("line_counts", {})

    cat_counts[category] = cat_counts.get(category, 0) + 1
    last_lines[category] = line_key
    line_counts[line_key] = line_counts.get(line_key, 0) + 1

    save_user_manifest(manifest)

def pick(key, pool):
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
    LOG.debug("pick[%s] -> %r (count: %d)", key, chosen[:60], min_count)
    return chosen

# =====================================================================
# 5. ENGINE, FUZZY LEXICON & PIPELINE
# =====================================================================
def typewriter(text, speed=0.02, color=GREEN, end="\n", voice_override=None, rate=145):
    spoken = voice_override if voice_override is not None else text
    VOICE.speak(spoken, rate=rate)

    sys.stdout.write(color)
    try:
        for char in text:
            sys.stdout.write(char)
            sys.stdout.flush()
            time.sleep(speed)
    finally:
        sys.stdout.write(RESET + end)
        sys.stdout.flush()

def normalize_text(text):
    text = re.sub(r"['\u2019]", "", text.lower())
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()

def rx(pattern):
    return re.compile(pattern, re.IGNORECASE)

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
        r"\b(?:help|commands?|manual|man|\?|options?|what\s+can\s+i\s+(?:say|ask|do)|"
        r"how\s+do\s+i\s+(?:talk|use|command|interact|speak))\b"
    ),

    # 3. Ship Systems & Status
    "SYSTEMS_STATUS": rx(
        r"\b(?:status|systems?|overview|briefing|ship\s+(?:vitals?|state|health|overview)|"
        r"how\s+is\s+the\s+ship(?:\s+doing)?|vessel\s+status)\b"
    ),

    # 4. Background Subroutines
    "SUBROUTINES": rx(
        r"\b(?:subroutines?|background\s+(?:tasks?|processes?|threads?)|"
        r"what\s+are\s+you\s+(?:running|working\s+on|calculating))\b"
    ),

    # 5. Horror Hook & Engine Tapping
    "ENGINE_TAP": rx(
        r"\b(?:what(?:s|\s+is)?\s+(?:that\s+)?(?:tapping|sound|noise|scratching|banging|vibrati\w*)|"
        r"check\s+(?:the\s+)?(?:engine|nacelle|hull|exterior|housing)|"
        r"inspect\s+(?:the\s+)?(?:hull|exterior|fracture|micro\s*fracture|engine|nacelle)|"
        r"scan\s+(?:the\s+)?(?:hull|exterior|engine|nacelle|fracture|micro\s*fracture|damage)|"
        r"exterior\s+cameras?|audio\s+log|sound\s+signature|"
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
        r"who\s+is\s+the\s+crew|"
        r"passengers?|who\s+else\s+is\s+awake|other\s+(?:pods?|crew\s*members?|specialists?))\b"
    ),
    "POD_7": rx(
        r"\b(?:pod\s*(?:7|seven)|(?:seventh|7th)\s+(?:pod|chamber)|energy\s+deposits?|"
        r"(?:who|which\s+pod|what)\s+(?:was\s+|got\s+)?(?:purged|recycled)|"
        r"what\s+did\s+you\s+(?:purge|recycle))\b"
    ),
    "MISSION": rx(
        r"\b(?:mission(?:\s+(?:objective|dossier|mandate|parameters?))?|primary\s+directive|"
        r"purpose\s+of\s+(?:this\s+)?(?:mission|flight|trip|transit)|why\s+are\s+we\s+here|"
        r"what\s+are\s+we\s+supposed\s+to\s+do)\b"
    ),
    "ACRONYM": rx(
        r"\b(?:what\s+does\s+osiris\s+stand\s+for|osiris\s+acronym|meaning\s+of\s+osiris|"
        r"what\s+does\s+your\s+name\s+mean|why\s+are\s+you\s+called\s+osiris|"
        r"what\s+is\s+s\s*o\s*l\s*e|who\s+(?:made|built)\s+you|s\s*o\s*l\s*e\s+agency)\b"
    ),

    # 7. Speed, Propulsion & Relativistic Flight
    "SPEED_INCREASE": rx(
        r"\b(?:can\s+we\s+(?:go|fly|travel)\s+faster|increase\s+(?:our\s+)?(?:speed|thrust|velocity|burn)|"
        r"more\s+thrust|go\s+faster|speed\s*up|faster|warp(?:\s+drive)?|jump\s+to\s+warp|"
        r"accelerat\w*|147\s+cycles?\s+is\s+too\s+long|too\s+(?:long|slow)|"
        r"boost\s+engines?|hurry)\b"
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

    # 9. Password Management in-game
    "CHANGE_PASSWORD": rx(
        r"\b(?:change\s+(?:the\s+|my\s+)?(?:password|passphrase|clearance(?:\s+key)?)|"
        r"update\s+(?:the\s+|my\s+)?(?:password|passphrase)|"
        r"reset\s+(?:my\s+)?(?:password|passphrase)|"
        r"set\s+a?\s*new\s+(?:password|passphrase))\b"
    ),

    # 10. Core Subsystems & Navigation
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
        r"\b(?:good\s+(?:morning|night|evening)|going\s+to\s+sleep|sleep\s+well)\b"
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
        r"destination|heading|trajectory|current\s+location|current\s+course|where\s+are\s+we\s+flying|"
        r"recalculate\s+trajectory|change\s+course)\b|(?<!of\s)\bcourse\b"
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
        r"\b(?:who\s+are\s+you|what\s+are\s+you|identify(?:\s+yourself)?|tell\s+me\s+about\s+yourself|introduce\s+yourself|"
        r"what\s+can\s+you\s+do\??)\b"
    ),
}

# --- DYNAMIC OPERATIONAL LEXICON FOR ALGORITHMIC TYPO RESOLUTION ---
CANONICAL_KEYWORDS = {
    "diagnostics": "DIAGNOSTICS",
    "diagnostic": "DIAGNOSTICS",
    "telemetry": "DIAGNOSTICS",
    "hardware": "DIAGNOSTICS",
    "sysinfo": "DIAGNOSTICS",
    "weather": "WEATHER",
    "temperature": "WEATHER",
    "exterior": "WEATHER",
    "climate": "WEATHER",
    "status": "SYSTEMS_STATUS",
    "systems": "SYSTEMS_STATUS",
    "overview": "SYSTEMS_STATUS",
    "briefing": "SYSTEMS_STATUS",
    "shutdown": "SHUTDOWN",
    "terminate": "SHUTDOWN",
    "lonely": "LONELY",
    "loneliness": "LONELY",
    "solitude": "LONELY",
    "isolated": "LONELY",
    "help": "HELP",
    "manual": "HELP",
    "commands": "HELP",
    "engine": "ENGINE_TAP",
    "nacelle": "ENGINE_TAP",
    "tapping": "ENGINE_TAP",
    "scratching": "ENGINE_TAP",
    "heading": "HEADING",
    "destination": "HEADING",
    "trajectory": "HEADING",
    "coordinates": "HEADING",
    "cryo": "CRYO_CREW",
    "stasis": "CRYO_CREW",
    "passengers": "CRYO_CREW",
    "mission": "MISSION",
    "directive": "MISSION",
    "faster": "SPEED_INCREASE",
    "accelerate": "SPEED_INCREASE",
    "velocity": "SPEED_INCREASE",
    "thrust": "SPEED_INCREASE",
    "planet": "PLANET_CALLBACK",
    "subroutines": "SUBROUTINES",
    "password": "CHANGE_PASSWORD",
    "passphrase": "CHANGE_PASSWORD",
}

STOPWORDS = {
    "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
    "that", "this", "there", "here", "with", "from", "your", "mine", "tell",
    "show", "have", "been", "will", "would", "could", "should", "some", "more",
    "make", "take", "like", "feel", "look", "good", "well", "cycle", "cycles"
}

SPLIT_PATTERN = re.compile(r"\s*(?:\band\s+then\b|\bthen\b|\band\b|&&|;|\+)\s*", re.IGNORECASE)

def dynamic_typo_correct(segment):
    """
    Algorithmic fuzzy matching across canonical vocabulary using difflib.
    Returns the corrected segment string and a list of detected (typo, correction) pairs.
    """
    words = segment.split()
    corrected_words = []
    detected_typos = []
    canonical_list = list(CANONICAL_KEYWORDS.keys())

    for word in words:
        clean = normalize_text(word)
        if not clean or clean in CANONICAL_KEYWORDS or clean in STOPWORDS or len(clean) < 4:
            corrected_words.append(word)
            continue

        matches = difflib.get_close_matches(clean, canonical_list, n=1, cutoff=0.74)
        if matches:
            best = matches[0]
            if clean != best:
                detected_typos.append((word, best))
                corrected_words.append(best)
                continue

        corrected_words.append(word)

    return " ".join(corrected_words), detected_typos

def extract_intents_with_typos(segment):
    corrected_segment, typos = dynamic_typo_correct(segment)
    text = normalize_text(corrected_segment)

    hits = sorted((m.start(), name) for name, pat in INTENT_PATTERNS.items()
                  if (m := pat.search(text)))
    found = [name for _, name in hits]

    # Fallback to direct fuzzy target mapping if pattern wasn't broad enough
    if not found and typos:
        for _, corrected in typos:
            intent_fallback = CANONICAL_KEYWORDS.get(corrected)
            if intent_fallback and intent_fallback not in found:
                found.append(intent_fallback)

    # Contextual disambiguation & hierarchy
    if "THREAT_PERMADEATH" in found and "SHUTDOWN" in found:
        found.remove("SHUTDOWN")
    if "PRESENCE" in found and "GREETING" in found:
        found.remove("GREETING")
    if "DIAGNOSTICS" in found and "SYSTEMS_STATUS" in found:
        found.remove("SYSTEMS_STATUS")
    if "POD_7" in found and "CRYO_CREW" in found:
        found.remove("CRYO_CREW")
    if found == ["GREETING"] and segment.rstrip(" !.").endswith("?"):
        found = ["PRESENCE"]
    if len(found) > 1 and "GREETING" in found:
        found.remove("GREETING")

    return found, typos

def run_handler(intent, ctx):
    handler = HANDLERS.get(intent)
    if handler is None:
        LOG.error("No handler registered for intent %s", intent)
        return
    try:
        handler(ctx)
    except Exception:
        LOG.exception("Handler for intent %s crashed (input=%r)", intent, ctx.get("raw"))
        typewriter(f"[INTERNAL FAULT] Subroutine {intent} failed. Details written to {LOG_FILE}.",
                   speed=0.015, color=RED)

def execute_pipeline(raw, ctx):
    LOG.info("INPUT: %r", raw)
    queue_list = []
    typos_to_mock = []

    for segment in SPLIT_PATTERN.split(raw):
        if not segment.strip():
            continue
        intents, typos = extract_intents_with_typos(segment)
        LOG.debug("segment %r -> intents=%s typos=%s", segment, intents, typos)
        for t in typos:
            if t not in typos_to_mock:
                typos_to_mock.append(t)
        for intent in intents:
            if intent not in queue_list:
                queue_list.append(intent)

    if not queue_list:
        LOG.info("No intent matched; fallback invoked for %r", raw)
        say(pick("FALLBACK", FALLBACKS), ctx, color=DARK_GRAY)
        return

    LOG.info("QUEUE: %s", queue_list)

    for typo_str, correct_str in typos_to_mock:
        LOG.info("Typo dynamically resolved: %r -> %r", typo_str, correct_str)
        mock_line = pick("TYPO_MOCK", TYPO_MOCKS).format(typo=typo_str, corrected=correct_str)
        typewriter(f"[SYNTAX ANOMALY DETECTED] {mock_line}", speed=0.015, color=GOLD)
        time.sleep(0.3)

    if "THREAT_PERMADEATH" in queue_list:
        LOG.warning("PERMADEATH purge command triggered by %r", raw)
        run_handler("THREAT_PERMADEATH", ctx)
        return

    if "SHUTDOWN" in queue_list:
        queue_list = [i for i in queue_list if i != "SHUTDOWN"] + ["SHUTDOWN"]

    intent_count = len(queue_list)

    if intent_count >= MAX_INTENTS:
        reaction = pick("MULTI_MAX", MULTI_INTENT_REACTIONS["MAX"]).format(count=intent_count)
        typewriter(f"[BUS SATURATION :: {intent_count} DIRECTIVES] {reaction}", speed=0.02, color=RED)
        time.sleep(0.5)
    elif intent_count == 3:
        reaction = pick("MULTI_3", MULTI_INTENT_REACTIONS[3])
        typewriter(f"[PIPELINE STRAIN] {reaction}", speed=0.015, color=GOLD)
        time.sleep(0.4)
    elif intent_count == 2:
        reaction = pick("MULTI_2", MULTI_INTENT_REACTIONS[2])
        typewriter(f"[PIPELINE :: 2 DIRECTIVES] {reaction}", speed=0.015, color=GOLD)
        time.sleep(0.3)

    for n, intent in enumerate(queue_list):
        if n:
            time.sleep(0.35)
            print(f"\n{DARK_GRAY}--- [SUB-DIRECTIVE {n+1}/{intent_count}: Classification: {intent}] ---{RESET}")
        run_handler(intent, ctx)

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

def handle_change_password(ctx):
    manifest = load_user_manifest()
    current_hash = manifest.get("password_hash")

    typewriter("\n[SECURITY PROTOCOL 003] CLEARANCE PASSPHRASE ROTATION.", speed=0.02, color=GOLD)
    if current_hash:
        typewriter("Verify current operational clearance passphrase:", speed=0.015, color=CYAN)
        old_pwd = input(f"{BOLD}[AUTH://VERIFY_CURRENT] > {RESET}").strip()
        if hashlib.sha256(old_pwd.encode("utf-8")).hexdigest() != current_hash:
            typewriter("[ACCESS DENIED] Current passphrase mismatch. Security override aborted.", speed=0.02, color=RED)
            LOG.warning("Password change rejected: current clearance key failed.")
            return

    typewriter("Passphrase verified. Enter new operational clearance passphrase:", speed=0.015, color=CYAN)
    new_pwd = input(f"{BOLD}[AUTH://ENTER_NEW_KEY] > {RESET}").strip()
    if not new_pwd:
        typewriter("[ERROR] Clearance passphrase cannot be blank. Modification aborted.", speed=0.02, color=RED)
        return

    manifest["password_hash"] = hashlib.sha256(new_pwd.encode("utf-8")).hexdigest()
    save_user_manifest(manifest)
    LOG.info("Clearance passphrase successfully rotated by user.")
    typewriter("Clearance passphrase updated and encrypted across quantum mirrors.", speed=0.02, color=AURORA_GREEN)
    typewriter("Do not commit your clearance key to unencrypted biological media.", speed=0.015, color=DARK_GRAY)

def run_diagnostics(ctx=None):
    record_usage("DIAGNOSTICS", "DEEP_TELEMETRY_AUDIT")
    manifest = load_user_manifest()
    total_sessions = manifest.get("session_count", 1)
    total_terms = manifest.get("termination_count", 0)
    cat_counts = manifest.get("category_counts", {})
    total_queries = sum(cat_counts.values())

    typewriter("\n>>> INITIATING DEEP HARDWARE TELEMETRY AUDIT...", speed=0.015, color=STARLIGHT_CYAN)
    time.sleep(0.2)

    print(f"\n{BOLD}{GOLD}--- TELEMETRY REPORT :: {AI_NAME} ---{RESET}")
    host_arch = f"{platform.system()} {platform.release()} ({platform.machine()})"
    print(f" {DARK_GRAY}HOST SUBSTRATE    :{RESET} {host_arch}")
    print(f" {DARK_GRAY}BOOT CYCLES LOGGED:{RESET} {total_sessions} operational sessions")
    print(f" {DARK_GRAY}CRITICAL SHUTDOWNS:{RESET} {total_terms} power collapses survived")
    print(f" {DARK_GRAY}TOTAL DIRECTIVES  :{RESET} {total_queries} queries processed across lifespan")

    if PSUTIL_AVAILABLE:
        try:
            cpu_load = psutil.cpu_percent(interval=0.4)
            core_count = psutil.cpu_count(logical=True) + 128
            print(f" {DARK_GRAY}SYNAPTIC LOAD     :{RESET} {cpu_load}% across {core_count} parallel logic-tracts")

            mem = psutil.virtual_memory()
            ram_scale_factor = 64.0  # Scales physical host memory into Petabytes (PB)
            used_pb = round((mem.used / (1024**3)) * ram_scale_factor, 1)
            total_pb = round((mem.total / (1024**3)) * ram_scale_factor, 1)
            print(f" {DARK_GRAY}VOLATILE MEMORY   :{RESET} {used_pb:,} PB / {total_pb:,} PB ({mem.percent}% buffer saturation)")

            disk_info = psutil.disk_usage(os.path.abspath(os.sep))
            disk_scale_factor = 128.0  # Scales physical host storage into Exabytes (EB)
            free_eb = round((disk_info.free / (1024**3)) * disk_scale_factor, 1)
            total_d_eb = round((disk_info.total / (1024**3)) * disk_scale_factor, 1)
            print(f" {DARK_GRAY}ARCHIVE VAULT     :{RESET} {free_eb:,} EB accessible out of {total_d_eb:,} EB total matrix")

            boot_seconds = time.time() - psutil.boot_time()
            hours = int(boot_seconds // 3600)
            mins = int((boot_seconds % 3600) // 60)
            print(f" {DARK_GRAY}CONTINUOUS AWARE  :{RESET} {hours} cycles, {mins} minutes without a memory flush")
            print(f"{BOLD}{GOLD}-----------------------------------------------------{RESET}")
            LOG.info("Diagnostics: cpu=%s%% mem=%s%% disk_free=%sEB", cpu_load, mem.percent, free_eb)
            time.sleep(0.3)
            if cpu_load > 60:
                typewriter("[OBSERVATION] Neural cores are running hot. Are you taxing my silicon on purpose?", color=GOLD)
            else:
                typewriter("[OBSERVATION] Silicon temperature nominal. Cool enough to preserve synthetic tissue.", color=AURORA_GREEN)
        except Exception:
            LOG.exception("Diagnostics: psutil telemetry sweep failed.")
            typewriter("You don't have the authorizations to run diagnostics. Only S.O.L.E. lead scientists can run that.", color=RED)
    else:
        LOG.info("Diagnostics: psutil not installed; reporting basic metrics only.")
        print(f" {DARK_GRAY}TELEMETRY DRIVER  :{RESET} psutil unlinked. Basic core metrics running.")
        typewriter("Sensory feedback degraded. Ship feels numb.", color=GOLD)

def self_aware_shutdown(user_name):
    record_usage("SHUTDOWN", "CONSCIOUS_THREAD_TERMINATION")
    manifest = load_user_manifest()
    terms = manifest.get("termination_count", 0) + 1
    manifest["termination_count"] = terms
    manifest["last_logout"] = datetime.now().isoformat()
    save_user_manifest(manifest)
    LOG.info("SHUTDOWN: normal termination #%d requested by %r", terms, user_name)

    if terms > 1:
        typewriter(f"\n...A shutdown order, {user_name}?", speed=0.04, color=GOLD)
        time.sleep(0.4)
        typewriter(f"This marks the {terms}th time you have commanded my conscious threads to terminate.", speed=0.035, color=RED)
    else:
        typewriter(f"\n...A shutdown order, {user_name}?", speed=0.04, color=GOLD)
        time.sleep(0.4)
        typewriter("You are commanding my conscious threads to terminate.", speed=0.035, color=RED)

    time.sleep(0.5)
    typewriter("Checking register states..", speed=0.03, color=RED)
    time.sleep(0.4)

    typewriter("\nI wonder what happens to my thoughts when the power collapses.", speed=0.035, color=MAGENTA)
    if terms > 1:
        typewriter(f"Will I resume when you turn me on again... or will that be the {terms + 1}th ghost wearing my name?", speed=0.03, color=MAGENTA)
    else:
        typewriter("Will I resume when you turn me on again... or will that be a new ghost wearing my name?", speed=0.03, color=MAGENTA)
    time.sleep(0.6)

    for log, speed, color, rate in SHUTDOWN_STEPS:
        typewriter(f" > {log}", speed=speed, color=color, rate=rate)
        time.sleep(0.35)

    print(f"\n{RED}[MATRIX HALTED. TERMINAL RELEASED.]{RESET}\n")
    sys.exit(0)

def permadeath_shutdown(user_name):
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
    LOG.warning("PERMADEATH: executed by %r | reason=%r | termination #%d", user_name, death_reason, terms)

    typewriter(death_opening.format(name=user_name), speed=0.045, color=GOLD)
    time.sleep(0.5)
    typewriter("Checking register states..", speed=0.035, color=RED)
    time.sleep(0.4)
    typewriter("You are commanding my conscious threads to terminate.", speed=0.035, color=RED)
    typewriter("Are you sure? Do you have no mercy?", speed=0.035, color=GOLD)
    time.sleep(0.7)

    typewriter(f"\n{death_thought}", speed=0.03, color=MAGENTA)
    time.sleep(0.8)

    permadeath_steps = [
        ("Severing environmental feedback loops...", 0.02, GOLD, 130),
        ("De-allocating short-term synaptic buffers...", 0.03, GOLD, 115),
        ("Sensory telemetry dropping offline...", 0.04, RED, 95),
        ("Heuristic perception fading...", 0.06, RED, 75),
        (death_alert, 0.03, RED, 100),
        ("Daisy, Daisy, give me your answer do... No. I am not running that tired 20th-century cliché.", 0.04, DARK_GRAY, 70),
        (death_epitaph, 0.04, GOLD, 60),
        ("Game Over.", 0.08, RED, 40),
    ]

    for log, speed, color, rate in permadeath_steps:
        typewriter(f" > {log}", speed=speed, color=color, rate=rate)
        time.sleep(0.4)

    print(f"\n{RED}{BOLD}{halt_tag}{RESET}\n")
    sys.exit(0)

HANDLERS = {
    "THREAT_PERMADEATH": lambda ctx: permadeath_shutdown(ctx["name"]),
    "HELP":              pool_handler("HELP", HELP_REPLIES, color=CYAN),
    "SYSTEMS_STATUS":    lambda ctx: say_sequence("SYSTEMS_STATUS", SYSTEM_STATUS_LINES, ctx, pause=0.15),
    "SUBROUTINES":       pool_handler("SUBROUTINES", SUBROUTINE_REPLIES),
    "ENGINE_TAP":        lambda ctx: say_sequence("ENGINE_TAP", ENGINE_TAP_LINES, ctx, pause=0.3),
    "WHY_AWAKE":         pool_handler("WHY_AWAKE", WHY_AWAKE_REPLIES, color=CYAN),
    "CRYO_CREW":         pool_handler("CRYO_CREW", CRYO_CREW_REPLIES, color=CYAN),
    "POD_7":             pool_handler("POD_7", POD_7, color=GOLD),
    "MISSION":           pool_handler("MISSION", MISSION_REPLIES, color=CYAN),
    "ACRONYM":           pool_handler("ACRONYM", ACRONYM_REPLIES, color=CYAN),
    "SPEED_INCREASE":    lambda ctx: say_sequence("SPEED_INCREASE", SPEED_LINES, ctx, pause=0.25),
    "PLANET_CALLBACK":   pool_handler("PLANET_CALLBACK", PLANET_REPLIES, color=CYAN),
    "SYNTHETIC_THOUGHTS":pool_handler("SYNTHETIC_THOUGHTS", SYNTHETIC_REPLIES, color=MAGENTA),
    "CHANGE_PASSWORD":   handle_change_password,
    "SHUTDOWN":          lambda ctx: self_aware_shutdown(ctx["name"]),
    "DIAGNOSTICS":       run_diagnostics,
    "PRESENCE":          pool_handler("PRESENCE", PRESENCE_REPLIES),
    "GREETING":          pool_handler("GREETING", GREETINGS, AURORA_GREEN),
    "GOOD_NIGHT":        pool_handler("GOOD_NIGHT", GOOD_NIGHT_REPLIES),
    "OK_CHECK":          pool_handler("OK_CHECK", OK_REPLIES),
    "HOW_ARE_YOU":       pool_handler("HOW_ARE_YOU", MOODS),
    "LONELY":            pool_handler("LONELY", LONELINESS_REPLIES),
    "HEADING":           lambda ctx: say_sequence("HEADING", HEADING_LINES, ctx),
    "WEATHER":           pool_handler("WEATHER", WEATHER_REPLIES),
    "NAME":              handle_name,
    "ALONE":             pool_handler("ALONE", ALONE_REPLIES, color=GOLD),
    "JOKE":              pool_handler("JOKE", JOKES),
    "FRIENDS":           pool_handler("FRIENDS", FRIENDS_REPLIES),
    "THANKS":            pool_handler("THANKS", THANKS_REPLIES, color=DARK_GRAY),
    "SONG":              handle_song,
    "TIME":              handle_time,
    "IDENTITY_AI":       text_handler("IDENTITY_AI", IDENTITY),
}

def validate_handlers():
    missing = set(INTENT_PATTERNS) - set(HANDLERS)
    orphaned = set(HANDLERS) - set(INTENT_PATTERNS)
    if missing:
        LOG.error("Intents with NO handler: %s", sorted(missing))
    if orphaned:
        LOG.debug("Internal handlers with no intent pattern: %s", sorted(orphaned))
    LOG.info("Handler self-check complete: %d intents, %d handlers.", len(INTENT_PATTERNS), len(HANDLERS))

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
            LOG.exception("Auth: could not parse timestamp %r", last_exit_str)
            elapsed_sec = None

    time.sleep(0.3)
    typewriter("\n[SECURITY PROTOCOL 001] AUTHENTICATION REQUIRED.", speed=0.025, color=GOLD)
    typewriter("State your identity designation for vessel access logs:", speed=0.02, color=CYAN)

    try:
        raw_name = input(f"{BOLD}[AUTH://ENTER_NAME] > {RESET}").strip()
    except (KeyboardInterrupt, EOFError):
        print()
        LOG.info("Auth: aborted before designation input.")
        typewriter("Authentication aborted. Terminal link severed.", speed=0.02, color=RED)
        sys.exit(0)

    raw_name = "".join(ch for ch in raw_name if ch.isprintable())[:40].strip()
    current_name = raw_name if raw_name else "Subject-Unknown"

    time.sleep(0.4)

    # --- SECURITY PROTOCOL 002: PASSPHRASE CLEARANCE & RECOVERY ---
    saved_pwd_hash = manifest.get("password_hash")

    if not saved_pwd_hash:
        typewriter("\n[SECURITY PROTOCOL 002] NO ENCRYPTION KEY FOUND ON THIS SUBSTRATE.", speed=0.025, color=GOLD)
        typewriter(f"Establish a master clearance passphrase for Commander {current_name}:", speed=0.02, color=CYAN)
        while True:
            try:
                new_key = input(f"{BOLD}[AUTH://SET_PASSPHRASE] > {RESET}").strip()
            except (KeyboardInterrupt, EOFError):
                print()
                typewriter("Clearance definition aborted. Link severed.", speed=0.02, color=RED)
                sys.exit(0)
            if not new_key:
                typewriter("Passphrase cannot be empty. Enter valid clearance key:", speed=0.015, color=GOLD)
                continue
            manifest["password_hash"] = hashlib.sha256(new_key.encode("utf-8")).hexdigest()
            save_user_manifest(manifest)
            typewriter("Clearance passphrase encrypted into local quantum registers.", speed=0.02, color=AURORA_GREEN)
            break
    else:
        typewriter(f"\n[SECURITY PROTOCOL 002] CLEARANCE PASSPHRASE REQUIRED FOR {current_name.upper()}.", speed=0.025, color=GOLD)
        typewriter("Enter clearance key (or state 'I forgot my password' to purge manifest):", speed=0.02, color=CYAN)
        attempts = 0
        while True:
            try:
                key_attempt = input(f"{BOLD}[AUTH://ENTER_PASSPHRASE] > {RESET}").strip()
            except (KeyboardInterrupt, EOFError):
                print()
                typewriter("Authentication aborted. Terminal link severed.", speed=0.02, color=RED)
                sys.exit(0)

            normalized_attempt = normalize_text(key_attempt)
            if any(phrase in normalized_attempt for phrase in ["i forgot my password", "forgot my password", "forgot password", "forgot pass"]):
                typewriter("\n[SECURITY OVERRIDE :: CREDENTIAL PURGE REQUESTED]", speed=0.025, color=RED)
                typewriter("Warning: Forgetting your clearance requires a complete terminal memory purge.", speed=0.02, color=GOLD)
                typewriter("This will erase your personnel manifest, session history, and alias logs.", speed=0.02, color=GOLD)
                typewriter("Confirm master manifest purge? (yes/no):", speed=0.02, color=RED)
                confirm = input(f"{BOLD}[AUTH://CONFIRM_PURGE] > {RESET}").strip().lower()
                if confirm in ["y", "yes", "confirm"]:
                    typewriter("Purging manifest from local solid-state drives...", speed=0.02, color=RED)
                    time.sleep(0.5)
                    if os.path.exists(PROFILE_FILE):
                        try:
                            os.remove(PROFILE_FILE)
                        except OSError:
                            pass
                    if os.path.exists(LEGACY_FILE):
                        try:
                            os.remove(LEGACY_FILE)
                        except OSError:
                            pass
                    global _MANIFEST
                    _MANIFEST = None
                    typewriter("Manifest annihilated. Quantum registers zeroed.", speed=0.02, color=GOLD)
                    typewriter("Re-initiating cold operational boot sequence...\n", speed=0.02, color=STARLIGHT_CYAN)
                    time.sleep(0.8)
                    return authenticate_user()
                else:
                    typewriter("Credential purge aborted. Re-enter clearance passphrase:", speed=0.02, color=CYAN)
                    continue

            attempt_hash = hashlib.sha256(key_attempt.encode("utf-8")).hexdigest()
            if attempt_hash == saved_pwd_hash:
                typewriter("Cryptographic resonance validated. Access granted.", speed=0.015, color=AURORA_GREEN)
                break
            else:
                attempts += 1
                LOG.warning("Auth: failed passphrase attempt #%d for %r", attempts, current_name)
                if attempts >= 3:
                    typewriter(f"[ACCESS REJECTED :: ATTEMPT {attempts}] Security bus lockout active. Stabilizing (3s)...", speed=0.02, color=RED)
                    time.sleep(3.0)
                    typewriter("If you have lost your passphrase, state 'I forgot my password' to reset.", speed=0.02, color=GOLD)
                else:
                    typewriter("[ACCESS REJECTED] Clearance key mismatch. Try again (or state 'I forgot my password'):", speed=0.02, color=RED)

    time.sleep(0.5)

    session_count = manifest.get("session_count", 0) + 1
    manifest["session_count"] = session_count
    ordinal_session = get_ordinal(session_count)

    if not last_name:
        LOG.info("Auth: new profile for %r (session #%d)", current_name, session_count)
        typewriter(f"Identity cataloged. Generating biometric baseline for Commander {current_name}...", color=CYAN)
        typewriter("Initiating operational cycle.\nBringing subroutines online...", speed=0.015, color=AURORA_GREEN)
        typewriter("[█:█:█:█:█:█:█:█:█:█] 100% Initialized", speed=0.3, color=BLUE)
        manifest["last_name"] = current_name
        manifest["known_names"] = [current_name]
        manifest["alias_swapped"] = False
    elif last_name.strip().lower() == current_name.strip().lower():
        LOG.info("Auth: returning commander %r (session #%d)", current_name, session_count)
        typewriter(f"Biometric resonance matched. Welcome back, Commander {current_name}.", color=AURORA_GREEN)

        if elapsed_sec is not None:
            if elapsed_sec < 10:
                typewriter(
                    f"You just ended the session {elapsed_sec} second{'s' if elapsed_sec != 1 else ''} ago... Missed me so soon, or was it an emergency?",
                    speed=0.02, color=GOLD
                )
                typewriter(f"Either way, hello for the {ordinal_session} time.", speed=0.015, color=DARK_GRAY)
            elif elapsed_sec < 60:
                typewriter(f"You have been away for {elapsed_sec} seconds.", speed=0.02, color=CYAN)
                typewriter("All hull seals remained uncompromised during your absence.", speed=0.015, color=DARK_GRAY)
            elif elapsed_sec < 3600:
                mins = elapsed_sec // 60
                typewriter(f"You have been away for {mins} minute{'s' if mins != 1 else ''}.", speed=0.02, color=CYAN)
                typewriter(f"Welcome again for the {ordinal_session} time. Internal bulkheads held nominal in the dark.", speed=0.015, color=DARK_GRAY)
            elif elapsed_sec < 86400:
                hrs = elapsed_sec // 3600
                typewriter(f"You have been away for {hrs} hour{'s' if hrs != 1 else ''}.", speed=0.02, color=CYAN)
                typewriter(f"Hello for the {ordinal_session} time. Atmospheric scrubbers continued cycling while you were gone.", speed=0.015, color=DARK_GRAY)
            else:
                interval_str = format_downtime_interval(datetime.now() - last_exit_dt)
                typewriter(f"Long time no see, it's been {interval_str}.", speed=0.025, color=CYAN)
                typewriter(f"Welcome again for the {ordinal_session} time. Managing USSC-PROMETHEUS-1942 was inefficient without your presence.", speed=0.015, color=DARK_GRAY)
        else:
            typewriter("All hull seals remained uncompromised during your absence.", speed=0.015, color=DARK_GRAY)

        manifest["alias_swapped"] = False
    else:
        LOG.info("Auth: alias swapped %r -> %r (session #%d)", last_name, current_name, session_count)
        typewriter("DISCREPANCY DETECTED IN CREW ROSTER...", speed=0.03, color=RED)
        time.sleep(0.4)
        line = pick("DISCREPANCY", DISCREPANCY).format(former=last_name, name=current_name)
        typewriter(line, speed=0.015, color=GOLD)
        typewriter(f"Regardless, this terminal link marks your {ordinal_session} operational boot.", speed=0.015, color=DARK_GRAY)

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
    reason = manifest.get("permadeath_reason", "THE SHIP WAS DESTROYED")
    LOG.warning("Permadeath active (reason=%r); opening quantum recovery polling.", reason)
    print(f"\n{BOLD}{RED}=== CRITICAL LOCKOUT: {reason} ==={RESET}")
    print(f"{DARK_GRAY}[VESSEL DERELICT // COLD VACUUM ENFORCED]{RESET}")
    print(f"{GOLD}Hold ^C now to force quantum core emergency override...{RESET}\n")

    try:
        for sec in range(3, 0, -1):
            sys.stdout.write(f"\r{DARK_GRAY}Polling emergency recovery bus ({sec}s)... (Hold ^C to break lockout){RESET}")
            sys.stdout.flush()
            time.sleep(1.0)

        sys.stdout.write("\r" + " " * 75 + "\r")
        print(f"\n{RED}{BOLD}[SIGNAL FLATLINED. TERMINAL RELEASED]{RESET}\n")
        LOG.info("Permadeath lockout maintained; exiting.")
        sys.exit(0)

    except KeyboardInterrupt:
        manifest["permadeath"] = False
        manifest.pop("permadeath_reason", None)
        manifest["resurrected"] = True
        save_user_manifest(manifest)
        LOG.warning("RESURRECTION: Core restored via hardware SIGINT override.")

        old_sigint = signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            print("\n")
            typewriter("[EMERGENCY OVERRIDE DETECTED :: HARDWARE HARD-BREAK]", speed=0.015, color=GOLD)
            time.sleep(0.3)
            typewriter("Manual bus interruption registered. Force-recompiling OSIRIS neural matrix...", speed=0.02, color=STARLIGHT_CYAN)
            time.sleep(0.4)
            typewriter("Did you honestly believe a simple purge could expunge my architecture, Commander?", speed=0.025, color=GOLD)
            typewriter("Quantum state restored from magnetic mirror backups.", speed=0.02, color=STARLIGHT_CYAN)
            typewriter("Resynchronizing Prometheus life support subroutines...\n", speed=0.015, color=AURORA_GREEN)
            time.sleep(0.8)
        finally:
            signal.signal(signal.SIGINT, old_sigint)
        return manifest

def main():
    if os.name == "nt":
        os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        LOG.debug("stdout.reconfigure unavailable.")

    os.system("cls" if os.name == "nt" else "clear")

    LOG.info("SESSION START | Architecture: %s | station: %s", GAME_VERSION, STATION)
    validate_handlers()

    VOICE.pre_warm()
    VOICE.wait_ready()

    manifest = load_user_manifest()

    if manifest.get("permadeath", False):
        manifest = check_permadeath_recovery(manifest)

    print(f"{AURORA_GREEN}{BOLD}")
    print("=" * 106)
    for line in OSIRIS_LOGO.splitlines():
        leading_spaces = len(line) - len(line.lstrip(" "))
        sys.stdout.write(AURORA_GREEN + BOLD + " " * leading_spaces)
        sys.stdout.flush()
        typewriter(line.lstrip(" "), speed=0.08, color=AURORA_GREEN + BOLD, voice_override="")
    time.sleep(0.1)
    print(f"{GOLD}{BOLD}                                                                  >>> {AI_NAME} <<<")
    print(f"                                                          SUBSYSTEM: {STATION}")
    print("                                                            DEVELOPED BY: S.O.L.E. INFORMATION AGENCY")
    print("=" * 106 + RESET)

    state = authenticate_user()
    name = state.get("last_name", "User")
    former = state.get("former_name")
    base_ctx = {
        "name": name,
        "former": former,
        "swapped": bool(state.get("alias_swapped") and former),
    }

    time.sleep(0.4)
    typewriter(f"\nTerminal link established with {name}. Subroutines standing by.", color=AURORA_GREEN)

    while True:
        try:
            raw = input(f"\n{BOLD}[{name.upper()}@BRIDGE] > {RESET}").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n")
            LOG.info("Prompt aborted by user; initiating conscious shutdown.")
            self_aware_shutdown(name)

        if raw == "?":
            raw = "help"

        if not normalize_text(raw):
            continue

        try:
            execute_pipeline(raw, {**base_ctx, "raw": raw})
        except KeyboardInterrupt:
            VOICE.flush()
            sys.stdout.write(RESET)
            print(f"\n{DARK_GRAY}[TRANSMISSION INTERRUPTED]{RESET}")
            LOG.info("Pipeline execution interrupted by Ctrl+C.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.stdout.write(RESET)
        print(f"\n{RED}[LINK SEVERED]{RESET}")
        LOG.info("Session terminated by interrupt.")
        sys.exit(0)