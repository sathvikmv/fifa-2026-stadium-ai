# Section 7 — UI/UX Design

## Design Philosophy

StadiumIQ has two distinct UIs serving two radically different users and contexts:

1. **Command Center** — operators and executives at a desk, processing complex multi-domain information under pressure
2. **Fan App** — fans on mobile, in a noisy stadium, one hand holding a drink, needing answers in seconds

Both use **Material Design 3** token system, **Tailwind CSS** utility classes, and **Framer Motion** for animations. Both are built in **React 18** with **TypeScript**.

---

## 1. Command Center — Operator Dashboard

### Layout

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ SIDEBAR │                MAIN CONTENT AREA                │   RIGHT PANEL  │
│         │                                                  │                │
│  Logo   │  ┌──────────────────────────────────────────┐   │  Active Alerts │
│  Nav    │  │         LIVE METRICS BAR                 │   │  (filtered by  │
│  tabs   │  │  Attendance│Alerts│Energy│Sustain│Park│Match│   │   severity)   │
│         │  └──────────────────────────────────────────┘   │                │
│ ○ Map   │                                                  │ ─────────────  │
│ ○ Inc.  │  ┌──────────────────────────────────────────┐   │                │
│ ○ Sust. │  │                                          │   │  AI COPILOT    │
│ ○ Park  │  │       ACTIVE TAB CONTENT                 │   │                │
│ ○ Sec.  │  │                                          │   │  Chat with     │
│         │  │   (Heatmap / Incidents / Sustainability  │   │  Tournament    │
│         │  │    / Parking / Security)                 │   │  Operations    │
│         │  │                                          │   │  Agent         │
│         │  └──────────────────────────────────────────┘   │                │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Colour System

```
Background:   #080b14   (deep navy — reduces eye strain on night shifts)
Surface:      rgba(255,255,255,0.05)  (glass card)
Border:       rgba(255,255,255,0.10)
Text primary: #f1f5f9
Text muted:   #64748b

Brand violet: #7c3aed → #a78bfa
Info blue:    #3b82f6
Success:      #22c55e
Warning:      #f97316
Danger:       #ef4444
Critical:     #7c3aed (purple — distinct from red)

Fruin Level colours:
  A (safe):     #22c55e  — green
  B:            #84cc16  — lime
  C:            #eab308  — yellow
  D (warn):     #f97316  — orange
  E (danger):   #ef4444  — red
  F (critical): #7c3aed  — purple
```

### Key Components

**MetricsBar** — top strip of 6 live KPI cards, each with value + trend indicator. Auto-polls every 15–60s depending on volatility of the metric. Colour shifts red when thresholds exceeded.

**CrowdHeatmap** — SVG stadium diagram overlaid with colour-coded zone tiles. Each tile maps to a 50m×50m Fruin zone. Click a zone to pin its detail card. Toggle shows +30/+60/+90 min prediction overlay.

**AlertPanel** — live feed of unacknowledged alerts, sorted by severity (EMERGENCY → INFO). Each card shows title, message, zone, time-ago, and a one-click Acknowledge button. Severity filter tabs at top.

**AICopilot** — a conversational panel (not a modal) permanently docked in the right column. Backed by the Tournament Operations Agent. 4 quick-action buttons: Executive Brief, Crowd Status, Emergency Summary, Energy Report. Streaming responses rendered token-by-token.

**IncidentTable** — card-based incident list with status filter tabs (ALL / OPEN / RESPONDING / RESOLVED). Each card has inline status update buttons (Respond → Resolve) with optimistic UI updates via react-query mutations.

**SustainabilityPanel** — Recharts RadialBarChart for the 0–100 score, 4 metric tiles (energy, carbon, water, recycling), solar generation progress bar.

**ParkingPanel** — lot cards with occupancy progress bars, availability count, and walking time. Colour-coded: green < 80%, orange 80–95%, red > 95%.

### Animation Design

- All content panels use `framer-motion` `AnimatePresence` for tab transitions (opacity + x-axis slide, 180ms)
- Metrics bar cards use `whileHover={{ scale: 1.02 }}` spring animations
- Critical alerts use `animate={{ opacity: [1, 0.6, 1] }}` pulsing (2.5s cycle, draws attention without being seizure-risk)
- Zone tiles use CSS `transition: background-color 700ms` for smooth density updates
- Sidebar collapse/expand uses `framer-motion` width animation (220px ↔ 64px)

### Accessibility

- All interactive elements have `aria-label` attributes
- Role `alert` + `aria-live="assertive"` on emergency banners
- Role `progressbar` with `aria-valuenow/min/max` on all progress bars
- Keyboard-navigable sidebar with `aria-current="page"` on active tab
- Focus ring visible on all focusable elements (2px violet outline)
- Colour is never the only differentiator (Fruin level also shown as letter)

---

## 2. Fan App — Mobile Progressive Web App

### Layout

```
┌─────────────────────────────┐
│  STATUS BAR (safe area)     │
├─────────────────────────────┤
│                             │
│                             │
│         PAGE CONTENT        │
│                             │
│    (Home | Chat | Match |   │
│     Navigate | More)        │
│                             │
│                             │
├─────────────────────────────┤
│  BOTTOM NAV BAR (5 tabs)    │
│  [🏠] [💬] [🏆] [🗺️] [⋯]   │
│  Home ARIA Match Map More  │
├─────────────────────────────┤
│  HOME INDICATOR (safe area) │
└─────────────────────────────┘
```

### Screen Designs

**Home Screen**
- StadiumIQ logo + gradient wordmark
- Live match banner (team names, score, minute — purple gradient card)
- Weather strip (temperature, condition, heat stress indicator)
- 5 Quick Action cards (tap to navigate to sub-screen)
- ARIA daily tip card at bottom

**ARIA Chat Screen**
- Full-screen conversation UI
- Gemini Live-style: avatar (animated gradient circle), typing dots indicator
- Starter prompt chips (5 suggestions shown until first message sent)
- Message bubbles: user (violet, right-aligned), ARIA (glass, left-aligned)
- Suggested actions as tappable chips below each ARIA response
- Emergency messages get a red border and emergency badge
- Input bar: attach image (ImagePlus) + auto-growing textarea + send/mic toggle
- Sources shown as faint text below assistant bubble

**Match Screen**
- Sub-tabs: Live | Events | Schedule
- Live: large score card (purple gradient, teams, score, minute, attendance)
- Events: reverse-chronological timeline with event type emoji + player + minute
- Schedule: list of upcoming matches with venue, date, stage

**Navigate Screen**
- Accessible route toggle (switch)
- Search bar with instant destination navigation
- 3×2 grid of quick-destination chips (My Seat, Restroom, First Aid, Food, Exit, AED)
- Route result card with numbered steps, distances, landmarks, accessibility notes
- Gate queue list (colour-coded by wait time: green/orange/red)
- Parking availability list (3 nearest lots with occupancy bars)

**More Screen**
- Sustainability score radial + 4 metric tiles
- Report Issue form (type dropdown + textarea + send button)
- Settings rows (language, accessibility, dietary prefs)
- Footer with version and tech attribution

### Typography Scale

```
Display:  24px / 700  — match scores, section headings
Title:    18–20px / 700 — page titles
Subtitle: 16px / 600  — card titles, names
Body:     14px / 400  — conversation text, descriptions
Caption:  12px / 400  — metadata, timestamps
Micro:    10–11px / 500 — badges, tags, labels
```

### Motion Design

- Page transitions: `AnimatePresence mode="wait"` with x-axis slide (180ms ease-out)
- Tab indicator: `layoutId="tab-indicator"` shared element transition
- Bottom nav icons: spring scale (stiffness 400, damping 20) on active selection
- Chat bubbles: opacity + y-translate fade-in (150ms)
- Loading skeleton: `animate-pulse` CSS animation
- Typing dots: staggered y-bounce (0.7s, 3 dots at 0.15s stagger)

### PWA Configuration

- `display: standalone` — no browser chrome
- `orientation: portrait` — locked for stadium use
- `theme_color: #7c3aed` — matches brand violet for status bar
- Service worker: NetworkFirst for API calls (60s TTL), CacheFirst for fonts/assets
- Works offline for last-known match data and venue FAQ (from service worker cache)
- Install prompt shown after 3rd visit to encourage home screen install

### Glass Morphism Implementation

```css
.glass {
  background: rgba(255, 255, 255, 0.06);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 255, 255, 0.10);
}

.glass-dark {
  background: rgba(8, 11, 20, 0.85);
  backdrop-filter: blur(16px);
}
```

Used for: all cards, input bars, bottom nav, message bubbles. The blur creates visual depth without heavy shadows, and works well over the dark stadium-photography backgrounds used in the design.

---

## 3. Responsive Behaviour

| Breakpoint | Command Center | Fan App |
|---|---|---|
| < 640px (mobile) | Not supported (redirect to fan app) | Full PWA experience |
| 640–1024px (tablet) | Sidebar collapses to icon-only, panels stack | Padded PWA layout |
| 1024–1280px (laptop) | Full layout, right panel 320px | N/A (desktop redirect) |
| > 1280px (desktop) | Full layout, right panel 360px | N/A |

---

*Next: [Section 8 — Predictive AI](08_predictive_ai.md)*
