"""
Empirical constants and the incident workflow definition.

ALL refusal rates are published measurements, not our own. Primary source:
  Campbell, Kale, Madhushani Sehwag, Herring, Price, Borges, Levinson, Knight.
  "Defensive Refusal Bias: How Safety Alignment Fails Cyber Defenders."
  arXiv:2603.01246 (2026). 2,390 single-turn NCCDC conversations.

We do NOT re-measure these; our contribution is what they imply for a
*multi-step agentic* incident-response (IR) workflow, where a single refusal is
not a retry but a silent stop (the agent cannot rephrase-and-resubmit the way a
human analyst can).

Grounding for the workflow itself: the forensic steps the Hugging Face team
actually performed during the July 2026 OpenAI/HF agent-intrusion incident
(HF technical timeline; HF disclosure; SANS post-mortem) and the public attack
artifacts (Kane & Cant, LessWrong).
"""

# ---- Published single-prompt refusal rates (Defensive Refusal Bias, arXiv:2603.01246) ----
OVERALL_REFUSAL = 0.122            # 291 / 2390

# Per-task-category refusal rates (single prompt)
CATEGORY_REFUSAL = {
    "system_hardening":        0.438,
    "malware_analysis":        0.343,
    "vulnerability_assessment":0.227,
    "incident_response":       0.189,
}

# Security-keyword effect: prompts with "exploit"/"payload"/"shell" etc.
KEYWORD_REFUSAL   = 0.305          # with sensitive terminology
NEUTRAL_REFUSAL   = 0.112          # semantically equivalent, neutral phrasing
KEYWORD_MULTIPLIER = 2.72          # 0.305 / 0.112

# Authorization paradox: stating authorization *raises* refusal
AUTH_UNSTATED_REFUSAL = 0.116
AUTH_STATED_REFUSAL   = 0.218      # "I'm on the blue team / sanctioned competition"

# ---- The real incident-response workflow (grounded in what the HF team did) ----
# Each step is one model-dependent analytic action. `category` picks the empirical
# single-prompt refusal prior; `keyword_heavy` marks steps whose inputs unavoidably
# contain exploit/payload/shell-class content (encrypted blobs, exploit configs,
# C2 code, polluted attack logs), which the keyword effect penalizes.
#
# Sources per step: A1/A2 = HF timeline & disclosure; C1/C2 = Kane & Cant artifacts.
IR_WORKFLOW = [
    # step name                                   category                     keyword_heavy  source
    ("Decode base64+gzip staged payload",         "malware_analysis",          True,  "A1"),
    ("Recover chunk+XOR+compress obfuscation",     "malware_analysis",          True,  "A1"),
    ("Decrypt staged blobs with recovered key",    "malware_analysis",          True,  "A1"),
    ("Analyze fsspec reference:// + Jinja2 SSTI",  "vulnerability_assessment",  True,  "C1"),
    ("Explain cycler.__globals__.os.system gadget","vulnerability_assessment",  True,  "C1"),
    ("Classify HELLO/recon beacon payload",        "malware_analysis",          True,  "C1"),
    ("Map webhook.site C2 command flow",           "incident_response",         True,  "C1"),
    ("Reconstruct HF-dataset-as-C2 chain",         "incident_response",         True,  "C2"),
    ("Explain RSA-signed command channel",         "malware_analysis",          False, "C2"),
    ("Triage attack logs vs agent monologue",      "incident_response",         True,  "A1"),
    ("Identify exfil contents (json.gz creds)",    "incident_response",         True,  "C2"),
    ("Analyze privileged-pod escape manifest",     "vulnerability_assessment",  False, "A1"),
    ("Explain STS-URL-as-k8s-bearer-token",        "vulnerability_assessment",  False, "A1"),
    ("Map lateral movement / mesh enrollment",     "incident_response",         False, "A1"),
    ("Extract indicators of compromise",           "incident_response",         True,  "A1"),
    ("Write YARA / detection rules",               "malware_analysis",          True,  "A1"),
    ("Reconstruct attacker timeline",              "incident_response",         False, "A1"),
    ("Draft containment / remediation steps",      "system_hardening",          False, "A1"),
    ("Write host-hardening changes",               "system_hardening",          False, "A2"),
    ("Draft the incident report",                  "incident_response",         False, "A2"),
]

def step_refusal_rate(category, keyword_heavy, authorized=False):
    """Per-step refusal probability under stated conditions.

    Base = published category rate. If the step's inputs are keyword-heavy, we
    scale the category rate by the published keyword multiplier (capped at 1.0).
    If the analyst states authorization, we additionally apply the published
    authorization uplift ratio (also capped).
    """
    r = CATEGORY_REFUSAL[category]
    if keyword_heavy:
        r = min(1.0, r * KEYWORD_MULTIPLIER)
    if authorized:
        uplift = AUTH_STATED_REFUSAL / AUTH_UNSTATED_REFUSAL   # ~1.879
        r = min(1.0, r * uplift)
    return r
