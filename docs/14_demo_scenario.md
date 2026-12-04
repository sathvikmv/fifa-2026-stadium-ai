# Section 14 — Demo Scenario: 5-Minute Walkthrough

## Scene: AT&T Stadium, Dallas, Texas
## Match: Brazil vs Mexico — FIFA World Cup 2026, Group C, Match Day 1
## Time: 90 minutes before kickoff (17:30 local, 22:30 UTC)

---

## Minute 0:00 — The Fan Arrives

**Maria** is a Brazil fan from São Paulo. She just landed at Dallas/Fort Worth and is heading to AT&T Stadium for her first ever World Cup match. She has the StadiumIQ Fan App installed from the QR code on her ticket.

**[Fan App — Home Screen]**

Maria opens the app. ARIA detects her language from her phone locale and greets her in Portuguese:

> **ARIA:** *"Olá Maria! Bem-vinda ao FIFA World Cup 2026 em Dallas! O jogo Brasil vs México começa em 90 minutos. Está preparada? 🇧🇷"*
> *(Hello Maria! Welcome to FIFA World Cup 2026 in Dallas! The Brazil vs Mexico match starts in 90 minutes. Ready?)*

The home screen shows:
- Weather: 29°C, partly cloudy, low heat risk
- Live match countdown: 1h 30m to kickoff
- Suggested first action: "Find parking near your section"

---

## Minute 0:45 — Parking Guidance

Maria hasn't parked yet. She taps "Parking" in the quick actions.

**[Fan App — Navigate Screen, Parking section]**

ARIA checks real-time parking availability:

> **ARIA:** *"Lote B tem 516 vagas disponíveis (41% cheio) e fica a 9 minutos a pé do seu portão. O Lote A está quase cheio (89%). Recomendo o Lote B — ainda tem bastante espaço e o preço é R$150. Quer que eu abra o GPS para lá?"*

Maria taps yes. Google Maps opens with navigation to Lot B. Lot B sensors update in real time — by the time she arrives, it's at 67% capacity. The app reflects this live.

---

## Minute 1:00 — ARIA Navigates to the Seat

Maria is through the parking lot and approaching the stadium. She asks ARIA:

> **Maria:** "Como chego ao meu assento? Seção 214, fila G."

**[Fan App — Chat Screen]**

ARIA calls `get_navigation_route("Gate C, Level 1", "Section 214 Row G")`, retrieves the indoor map RAG result, checks that Escalator E-3 is operational (IoT sensor: ✓), and checks live gate queue (GATE_C: 3.5 min wait):

> **ARIA:** *"Ótimo! Entre pelo Portão C (fila de 3-4 minutos agora — a mais curta). Depois da catraca, vire à direita e siga 45 metros até a escada rolante E-3. Suba para o Nível 2. Siga as placas verdes para Seções 200–250 — seu assento fica 80 metros à esquerda. A caminhada toda leva cerca de 5 minutos. 🟢"*

Suggested actions appear:
- "Onde fica o banheiro mais perto?"
- "O que tem para comer perto da Seção 214?"
- "Ver o mapa do estádio"

---

## Minute 1:45 — Congestion Detected

**[Command Center — Crowd Intelligence Agent]**

At 18:15 local time, the IoT sensor at Zone 7 (Corridor D-West, between Gates B and C) reads **1.18 p/m²** (Fruin Level D). The Crowd Intelligence Agent's 90-minute predictor has flagged this corridor reaching Level E within 25 minutes if the current trend continues.

```
CrowdIntelligenceAgent.evaluate_zone("dallas_att", "ZONE_07", 1.18)
→ fruin_level: D
→ action: activate_rerouting
→ PubSubService.publish_agent_alert(severity="WARNING", ...)
```

**[Command Center — Alert Panel]**
A new WARNING alert appears: *"Zone D corridor approaching Level D — 1.18 p/m². Rerouting recommended."*

**[Fan App — Push notification to 8,400 fans near Zone 7]**

ARIA sends a calm, friendly rerouting notification:

> *"📍 AT&T Stadium update: The main East concourse is getting a little busy right now. For a quicker route, head to Level 1 via the North corridor — just 60m away with a 2-minute walk. Staff in yellow vests are there to help. ⚽"*

The Command Center Crowd Heatmap updates live — Zone 7 tile shifts from yellow (Level C) to orange (Level D).

**Operator action:** The Venue Director reviews the situation in the Command Center and taps "Generate Executive Brief" in the AI Copilot panel.

> **AI Copilot:** *"STADIUMIQ EXECUTIVE BRIEF | Dallas AT&T | 22:17 UTC — STATUS: ELEVATED | Attendance: 47,200 / 68,000 (69%) — ACTIVE ALERTS (1): Zone 7 corridor density Level D — rerouting activated. ARIA has notified 8,400 nearby fans. Crowd Agent predicts Zone 7 returning to Level C in 18 minutes if rerouting holds. No other hotspots. Medical: zero active incidents. Security: all zones NORMAL. Transport: Metro Line 2 at 61% capacity. AI RECOMMENDATION: Open Gate E as secondary overflow entry to reduce Gate C pressure — estimated 12% Zone 7 density reduction within 10 minutes."*

The Venue Director opens Gate E.

---

## Minute 2:30 — Medical Emergency

**[Fan App — Maria's ARIA chat]**

An older fan near Maria has sat down suddenly and looks unwell. Maria speaks to ARIA:

> **Maria (voice):** "Ajuda, um homem aqui caiu mal, parece que está passando mal."

ARIA detects the emergency intent and immediately:

1. Calls `log_emergency(type="medical", description="Fan ill, collapsed", location="Section 214 Row G")`
2. Creates a Firestore incident document → Pub/Sub `agent-alerts` → Medical Agent
3. Calls `get_match_info` to confirm venue and zone
4. Returns to Maria in < 800ms:

> **ARIA:** *"Emergência registada. Primeiros socorros estão a caminho do seu lugar. AGORA: Peça às pessoas ao redor que recuem para dar espaço. Não mova a pessoa. O desfibrilhador (DEA) mais próximo está no final do corredor da Seção 214 — placa com coração vermelho. Estou aqui com você até a ajuda chegar. Tempo estimado: 2-3 minutos."*

**[Medical Agent]**
```
MedicalAgent receives alert:
→ Locates nearest first responder (FR-14, 180m away)
→ Dispatches FR-14 with turn-by-turn navigation to Section 214 Row G
→ Locates AED: AED-L2-S09 (35m from incident location)
→ Notifies all responders within 50m radius of AED location
→ Ambulance Bay 3: placed on standby
→ ARIA: feeds live calm guidance to Maria
```

**[Command Center — Incident Table]**
A new HIGH severity MEDICAL incident appears: *"Section 214 Row G — fan ill, responding."* Status changes from OPEN to RESPONDING within 47 seconds.

First responder arrives in 2 minutes 18 seconds. The fan recovers with first aid treatment. No ambulance required.

---

## Minute 3:30 — Security Receives Intelligence

**[Security Agent — Command Center]**

The social media monitoring pipeline flags a spike in mentions of a "confrontation near Gate B" in the last 8 minutes — 14 posts from 12 different accounts, including 2 with video. The Security Agent scores Gate B security risk as ELEVATED.

```
SecurityAgent.generate_threat_brief("dallas_att", incidents=[...])
→ "THREAT LEVEL: ELEVATED
   SUMMARY: Social media signals indicate a minor altercation near Gate B 
   entry point. No CCTV anomaly confirmed yet. 
   CONCERNS: Gate B area has 120-fan queue (18-min wait) — elevated tension risk.
   RECOMMENDATIONS: 
   1. Deploy 2 additional security personnel to Gate B immediately.
   2. CCTV camera 4B reviewed for last 5 minutes.
   3. Monitor for escalation — reassess in 5 minutes."
```

The Security Commander receives the brief on their tablet and dispatches two officers. CCTV review finds a minor verbal argument that has already self-resolved. Risk returns to NORMAL within 6 minutes.

---

## Minute 4:15 — Executive AI Summary

**[FIFA Tournament Director's tablet — Executive Portal]**

With 15 minutes to kickoff, the Tournament Operations Agent auto-generates the scheduled executive brief:

```
STADIUMIQ EXECUTIVE BRIEF | AT&T STADIUM DALLAS | 22:45 UTC
STATUS: NOMINAL
ATTENDANCE: 61,400 / 68,000 (90.3%)

ACTIVE ALERTS (0): All alerts resolved.

DOMAIN SUMMARIES:
  Transport: Metro Line 2 at 74% capacity. No delays. 
             4 shuttle buses active. Park & Ride 87% utilised.
  Energy: 2.1 MW consumed (89% of forecast). Solar: 18% of demand.
          Sustainability score: 74/100.
  Medical: 1 incident resolved (Section 214, fan recovered on-site).
           0 active medical cases.
  Security: All zones NORMAL. Gate B altercation self-resolved.
            1 additional patrol team deployed as precaution.
  Crowd: All zones Level C or below. Zone 7 back to Level B after 
         rerouting. Gate C queue: 3.5 min.

AI RECOMMENDATION:
  No immediate action required. Open bowl-side emergency water 
  distribution points — heat index has risen to 34°C since last brief.
  Recommend Medical Agent pre-positions one additional team in outdoor 
  fan zones as a precaution.

Next brief in 15 minutes. ⚽ Kickoff in 14 minutes.
```

---

## Minute 5:00 — Kickoff

All 68,000 fans are in their seats. Maria is waving her Brazil flag. ARIA sends her one final message before kickoff:

> **ARIA:** *"Aproveite o jogo, Maria! Brasil vai à frente! 🇧🇷⚽🏆 Se precisar de ajuda durante o jogo — alimentos, casa de banho, ou qualquer coisa — é só falar comigo."*

**Total StadiumIQ actions in 5 minutes:**
- 8,400 proactive fan rerouting notifications sent
- 1 medical emergency coordinated in < 3 minutes
- 1 security brief generated and acted on
- 2 executive operational briefs produced
- 47,200 fan interactions handled by ARIA across the venue
- Zero fan injuries, zero security incidents escalated

---

## Demo Presentation Tips

For a live hackathon demo:
1. Open Command Center at `localhost:3000` — show live heatmap, alert panel, AI Copilot
2. Open Fan App at `localhost:3001` — show ARIA chat in Portuguese
3. Trigger a crowd spike: `POST /api/v1/incidents` with type CROWD, severity HIGH
4. Watch Alert Panel update in real time
5. Ask the AI Copilot: *"Generate an executive brief for the current situation"*
6. Show the generated brief — complete, formatted, actionable
7. Ask ARIA in the fan app: *"There's someone unconscious near me!"*
8. Show the emergency response routing in the Command Center incident table

Total demo time: 3–5 minutes with the live stack running.

---

*Next: [Section 15 — Business Impact](15_business_impact.md)*
