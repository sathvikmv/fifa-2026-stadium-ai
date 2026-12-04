# Section 2 — AI Features: Gemini-Powered Intelligent Assistant

## Overview

At the heart of StadiumIQ is **ARIA** — *Adaptive Real-time Intelligence Assistant* — a Gemini 2.5 Pro-powered conversational agent available to every fan and operator across all 16 FIFA World Cup 2026 venues. ARIA is not a scripted chatbot. It is a fully grounded, multimodal, context-aware AI that understands who you are, where you are, what is happening around you right now, and what you need next.

ARIA is accessible via:
- **Fan Mobile App** (iOS & Android — Flutter)
- **Stadium Kiosks** (touchscreen + voice)
- **WhatsApp & SMS** (for low-bandwidth fans)
- **Web browser** (Progressive Web App)
- **Operator Command Center** (embedded co-pilot panel)

---

## Feature 1 — Stadium Navigation

### What It Does
ARIA provides turn-by-turn indoor and outdoor navigation for all 16 venues, powered by Google Maps Platform Indoor Maps and a custom stadium graph model ingested into Vertex AI Vector Search.

### How It Works
- Fan asks: *"How do I get to Section 214 Row G from Gate 7?"*
- ARIA queries the stadium graph RAG (exits, corridors, escalators, accessibility routes).
- Returns step-by-step directions with estimated walking time, crowd density on each path, and alternative routes if congestion is detected.
- Directions update dynamically if a gate closes or a path becomes congested mid-journey.

### Technical Detail
- Indoor positioning via BLE beacons + Google Maps Indoor SDK
- Corridor occupancy from IoT crowd counters fed into Pub/Sub → Firestore
- RAG over venue floor plans stored as vector embeddings in Vertex AI Vector Search
- Real-time re-routing triggered when occupancy threshold exceeds 80%

---

## Feature 2 — Multilingual Conversations (50+ Languages)

### What It Does
ARIA communicates natively in 50+ languages including Arabic, Mandarin, Portuguese, Spanish, French, German, Japanese, Korean, Hindi, Swahili, and more — with zero degradation in response quality or tone.

### How It Works
- Language auto-detected from the first message using Gemini's built-in language identification.
- All downstream RAG retrieval, response generation, and follow-up questions happen in the detected language.
- Stadium announcements and push notifications translated on the fly.
- Staff communication bridge: operator types in English → fan receives response in their native language, and vice versa.

### Technical Detail
- Gemini 2.5 Pro native multilingual generation — no separate translation model needed
- Language preference stored in Firebase Auth user profile
- Locale-aware date, time, currency, and measurement formatting
- Fallback to Google Cloud Translation API for rare dialects

---

## Feature 3 — Live Q&A

### What It Does
ARIA answers any question about the current match, tournament, or venue in real time — grounded in live data, not training knowledge alone.

### Sample Questions ARIA Handles
- *"What's the current score?"* → Live match data from FIFA Data API
- *"Who just scored that goal?"* → Lineup + event stream
- *"When does the next match at this stadium start?"* → Tournament schedule RAG
- *"Is my section covered if it rains?"* → Venue specification RAG
- *"What are the VAR rules for offside in this tournament?"* → FIFA rulebook RAG
- *"How long is the halftime break?"* → Live broadcast timeline

### Technical Detail
- Grounding via Vertex AI Grounding with Google Search for live match facts
- Tournament schedule and rules stored in Vertex AI Search corpus
- Match event stream ingested via Pub/Sub from FIFA's official data feed
- Response latency target: < 1.2 seconds end-to-end

---

## Feature 4 — Match Information & Personalized Recommendations

### What It Does
ARIA delivers a personalized match-day experience based on the fan's profile, history, seat location, dietary preferences, and behavior patterns.

### Personalization Examples
| Fan Profile Signal | ARIA Action |
|---|---|
| Supports Brazil | Proactively shares Brazil lineup, formation, pre-match stats |
| Vegetarian (from profile) | Only recommends plant-based concession stands nearby |
| Section 102 seat | Recommends nearest restroom, food stand, and fan zone for that section |
| Arrived 90 mins early | Suggests stadium tour, fan experience zones, merchandise locations |
| Repeat attendee | Remembers preferences from previous matches, skips onboarding |
| Family with children | Highlights family zones, quiet areas, child-friendly facilities |

### Technical Detail
- Fan preference profile stored in Firestore, updated after each interaction
- Recommendation engine: Vertex AI Recommendations API + collaborative filtering
- Seat-aware context injected into every Gemini prompt via system instructions
- Gemini long-context window (1M tokens) maintains full session history within a match day

---

## Feature 5 — Emergency Guidance

### What It Does
In any emergency — fire, medical incident, security threat, crowd crush, severe weather — ARIA becomes an emergency guide, providing calm, authoritative, step-by-step instructions tailored to the fan's exact location.

### Emergency Response Flow
1. Emergency declared by operator or auto-detected by sensor fusion
2. ARIA receives emergency context broadcast via Pub/Sub
3. Fan's current location retrieved from last BLE beacon ping
4. Gemini generates location-specific evacuation instructions grounded in the Emergency Procedures RAG corpus
5. Instructions pushed to fan's device, stadium kiosk display, and broadcast over smart speakers
6. ARIA continues guiding fan step-by-step until they reach a safe zone, updating if routes change

### Technical Detail
- Emergency RAG corpus: venue-specific evacuation plans, assembly point coordinates, emergency contact numbers
- Location-specific prompt injection: *"Fan is at Corridor B, Level 3, Gate 12 side. Nearest safe exit is..."*
- Response generated in fan's language in < 800ms
- Integration with stadium PA system via Cloud Pub/Sub → audio broadcast pipeline

---

## Feature 6 — Accessibility Support

### What It Does
ARIA provides a fully inclusive experience for fans with disabilities — visual impairment, hearing impairment, mobility limitations, and cognitive accessibility needs.

### Accessibility Capabilities
- **Screen reader optimized** — all ARIA responses follow WCAG 2.2 AA structure
- **Audio descriptions** — ARIA narrates on-field action, crowd atmosphere, and stadium environment for visually impaired fans
- **Wheelchair routing** — dedicated accessible route graph overlay, real-time lift/elevator status
- **Sign language** — ARIA responses can trigger an AI-generated sign language avatar (ASL, BSL, LSE supported) via a partner rendering service
- **Simple language mode** — cognitive accessibility toggle simplifies vocabulary and sentence structure
- **Large text and high contrast** — UI adapts automatically based on device accessibility settings

### Technical Detail
- Accessible route data modeled as a separate graph layer in the venue's spatial model
- Elevator/lift status from IoT sensors in Firestore, refreshed every 30 seconds
- Sign language avatar rendering via partner API (SignAll integration)
- Audio description generation: Gemini prompt grounded in live match event stream + crowd sensor data

---

## Feature 7 — Voice Interaction

### What It Does
ARIA is fully voice-first, powered by Gemini Live API — enabling fully natural, uninterrupted spoken conversations with sub-second latency, including interruption handling, filler word removal, and dialect recognition.

### Voice Experience Design
- Fan holds phone up and says: *"Hey ARIA, where's the nearest restroom to my seat?"*
- No wake word required in kiosk mode — always-on ambient listening with privacy noise gate
- ARIA responds in natural spoken language, not robotic TTS
- Handles background noise (crowd roar, PA announcements) via adaptive noise suppression
- Supports whisper mode for medical/security sensitive conversations

### Technical Detail
- Gemini Live API: real-time bidirectional audio streaming
- Speech-to-text: Google Cloud Speech-to-Text v2 with stadium ambient noise model fine-tuning
- Text-to-speech: Google Cloud Text-to-Speech with WaveNet voices, per-language
- Voice activity detection with crowd noise filtering
- WebRTC-based audio pipeline in the Flutter mobile app

---

## Feature 8 — Image Understanding

### What It Does
Fans can send any image to ARIA and get an intelligent, grounded response — from wayfinding to lost property to food identification.

### Image Understanding Use Cases
| Image Sent | ARIA Response |
|---|---|
| Photo of a stadium sign | Identifies the sign, explains what it means, gives directions |
| Photo of a seat number tag | Confirms seat location, navigates fan to it |
| Photo of a food item | Identifies item, lists allergens, suggests similar options |
| Photo of a queue | Estimates queue length and wait time |
| Photo of lost property | Logs description, creates lost property report, nearest lost & found location |
| Photo of a player jersey | Identifies player, gives stats and match history |
| Photo of an injury | (Medical staff only) Preliminary triage assistance, first aid guidance |

### Technical Detail
- Gemini 2.5 Pro native multimodal image input — no separate Vision API call needed
- Images compressed client-side before upload, stored temporarily in Cloud Storage
- PII/face detection via Cloud Vision API to blur identifiable faces before processing
- Medical image use gated behind staff role verification (Firebase Auth custom claims)

---

## Feature 9 — Context-Aware Conversations

### What It Does
ARIA maintains rich, stateful context across an entire match day — remembering every prior interaction, understanding implicit references, and proactively surfacing relevant information without being asked.

### Context Awareness Examples
- *"Take me back to my seat"* — ARIA knows the fan's seat from their ticket without asking again
- *"Is it far?"* — ARIA understands "it" refers to the food stand mentioned two messages ago
- *"What time does it end?"* — ARIA knows "it" is the current match and responds with the expected full-time
- After halftime: ARIA proactively notifies fans still in concourse that second half starts in 4 minutes
- After a goal: ARIA sends a contextual celebration message if the fan supports the scoring team

### Technical Detail
- Gemini 2.5 Pro 1M-token context window: full conversation history passed on every turn
- Session state stored in Firestore, keyed by Firebase Auth UID + match_id
- Proactive notifications via Firebase Cloud Messaging (FCM) triggered by Cloud Pub/Sub match event stream
- Context injection template: system prompt includes current time, fan location, seat, team preference, last 10 interactions, and live venue status snapshot

---

## ARIA Capability Matrix

| Capability | Technology | Latency Target |
|---|---|---|
| Language detection | Gemini 2.5 Pro | < 100ms |
| RAG retrieval | Vertex AI Vector Search | < 200ms |
| Response generation | Gemini 2.5 Pro | < 800ms |
| Voice STT | Cloud Speech-to-Text v2 | < 300ms |
| Voice TTS | Cloud Text-to-Speech WaveNet | < 200ms |
| Image understanding | Gemini 2.5 Pro multimodal | < 1.5s |
| Live grounding | Vertex AI Grounding | < 400ms |
| Push notification | Firebase Cloud Messaging | < 500ms |
| **End-to-end voice round trip** | Full pipeline | **< 2.0s** |
| **End-to-end text round trip** | Full pipeline | **< 1.2s** |

---

## Privacy & Safety

- All conversations anonymized after 24 hours; raw audio deleted immediately after transcription
- Opt-in personalization — fans control what ARIA remembers
- Content safety filters on all Gemini outputs via Vertex AI Safety Filters
- No face recognition used for fan identification — BLE + ticket QR only
- GDPR, CCPA, and LGPD compliant data handling
- Child-safe mode automatically activated for accounts flagged as under-18

---

*Next: [Section 3 — AI Agents](03_ai_agents.md)*
