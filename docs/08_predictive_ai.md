# Section 8 — Predictive AI

## Overview

StadiumIQ's predictive layer runs eight ML models in production, all deployed on Vertex AI custom prediction endpoints. Every model was trained on historical data from prior World Cups (2014–2022), stadium events, and synthetic data augmentation. Models are retrained after every match day with fresh labeled data via automated Vertex AI Pipelines jobs.

All predictions feed back into the multi-agent system — crowd predictions inform rerouting decisions, energy predictions drive HVAC setpoints, medical risk scores drive staff pre-positioning.

---

## Model 1 — Crowd Congestion Predictor

**Purpose:** Predict crowd density per zone at T+30, T+60, and T+90 minutes.

**Algorithm:** LightGBM Gradient Boosting Regressor (one model per prediction horizon).

**Features:**

| Feature | Source | Type |
|---|---|---|
| Current density per zone | IoT sensors (Firestore) | Float |
| Density trend (30-min window) | Computed from Firestore history | Categorical |
| Minutes to kickoff / end | Match schedule | Int |
| Gate scan rate (fans/min) | Ticket scanner stream | Float |
| Cumulative entry % of attendance | Ticket scanner aggregate | Float |
| Weather conditions (temp, rain) | Weather API | Float |
| Day of week | Static | Categorical |
| Match type (group/knockout/final) | Tournament schedule | Categorical |
| Historical peak for same zone/match-type | BigQuery | Float |
| Zone adjacency pressure (from neighbouring zones) | Computed | Float |

**Output:** `predicted_density_per_sqm`, `confidence_interval_90`, `fruin_level_predicted`

**Latency target:** < 100ms per zone per prediction horizon

**Retraining trigger:** After every match day. Vertex AI Pipeline compares new model RMSE vs. champion; promotes if ≥ 5% improvement.

**Validation metric:** RMSE < 0.12 p/m² at T+30, < 0.22 at T+90

---

## Model 2 — Medical Incident Predictor

**Purpose:** Estimate probability of a medical incident occurring in each zone in the next 60 minutes, to pre-position staff.

**Algorithm:** AutoML Tables (Google's automated gradient boosting ensemble selection).

**Features:**

| Feature | Source |
|---|---|
| Zone crowd density | IoT sensors |
| Heat index (°C) | Weather API |
| Minutes since last water break announcement | Match event stream |
| Alcohol concession sales volume (relative to baseline) | Concession API |
| Zone type (enclosed/open) | Venue map |
| Historical incident rate per zone, match type, time of day | BigQuery |
| Fan demographic signal (family zone flag) | Venue map |

**Output:** `incident_probability_60min` (0.0–1.0), `risk_tier` (LOW / MODERATE / HIGH)

**Calibration:** Isotonic regression applied post-hoc to ensure predicted probabilities match observed frequencies.

**Alert threshold:** `incident_probability_60min > 0.65` → Medical Agent pre-positions one additional responder.

---

## Model 3 — Equipment Failure Predictor

**Purpose:** Estimate probability that a given piece of equipment will fail within 4 hours, enabling proactive maintenance before fan impact.

**Algorithm:** XGBoost classifier (binary: fail/no-fail within 4h) + Isolation Forest for anomaly detection (unsupervised pre-filter).

**Two-stage pipeline:**
```
Stage 1: Isolation Forest
  Input: last 100 sensor readings per asset
  Output: anomaly score (-1 = anomaly, 1 = normal)
  → If anomaly score = -1: proceed to Stage 2

Stage 2: XGBoost Classifier
  Input: 47 features including vibration, temperature, current draw,
         age, cycles, days since maintenance, MTBF history
  Output: failure_probability_4h ∈ [0, 1]
```

**Alert threshold:** `failure_probability_4h > 0.70` → Maintenance Agent auto-generates work order.

**Safety-critical asset override:** For assets tagged `is_safety_critical=True` (escalators, generators, fire suppression), threshold is lowered to `0.50`.

---

## Model 4 — Energy Demand Forecaster

**Purpose:** Predict energy consumption for the next 4 hours per venue system type (HVAC, lighting, screens, concessions), enabling demand-side load management and solar utilization.

**Algorithm:** Facebook Prophet (seasonality capture) + LSTM correction layer for match-day surge patterns.

```
Prophet component:
  - Yearly seasonality: off (tournament is 32 days)
  - Weekly seasonality: on (training on 3 years of venue event data)
  - Daily seasonality: on (pre-match / match / post-match profile)
  - Regressors: temperature, attendance, match stage, day_of_tournament

LSTM correction:
  - Input: Prophet residuals for last 48 hours
  - Architecture: 2-layer LSTM (64 units each), dense output
  - Corrects for sharp demand spikes Prophet underestimates (kickoff, halftime)
```

**Output:** `consumption_kwh_per_hour` for next 4 hours per system_type, with 80% prediction interval.

**Use case:** Energy Agent uses the 4-hour forecast to pre-cool zones before crowding surges (avoiding reactive HVAC), shift EV charger loads to solar-generation windows, and dim lighting in zones predicted empty within 30 minutes.

---

## Model 5 — Traffic Congestion Predictor

**Purpose:** Predict road congestion on all venue approach routes for T+15 to T+120 minutes post-match.

**Algorithm:** Facebook Prophet + historical GTFS-RT speed data.

**Features:**
- Historical post-match speed profiles per road segment per venue
- Attendance (actual vs. capacity)
- Day of week and time
- Match type (final matches see longer tail)
- Weather (rain slows post-match egress by ~20%)

**Output:** `congestion_index` (0–1) per road segment per time horizon.

**Fan-facing use:** Transportation Agent uses the 30-min forecast to time departure recommendations pushed via ARIA 15 minutes before full-time.

---

## Model 6 — Ticket Demand Forecaster

**Purpose:** Predict gate entry surge 30–90 minutes before kickoff, enabling proactive gate staff deployment and overflow gate opening.

**Algorithm:** LightGBM Regressor trained on cumulative ticket scan curves.

**Features:**
- Minutes to kickoff
- Current cumulative scan count vs. expected profile
- Weather conditions (cold/rain delays arrivals)
- Day of week + match stage
- Historical arrival curve shape for same venue

**Output:** `expected_fans_in_next_30min`, `peak_arrival_minute`, `recommended_gates_open`

**Use case:** If model predicts > 8,000 fans arriving in the next 30 minutes at a venue with 4 gates open (2,000/gate capacity), Crowd Agent recommends opening 2 additional gates.

---

## Model 7 — Food Demand Forecaster

**Purpose:** Predict demand per concession stand type (hot food, drinks, snacks) by period (pre-match, halftime, post-match) to optimise stock and staffing.

**Algorithm:** AutoML Forecasting (time series) trained on historical concession transaction data from 12 international stadiums.

**Features:**
- Attendance
- Match time period (pre/half/post)
- Outdoor temperature (hot weather → more drinks demand)
- Match excitement level (high-scoring games → more celebration purchases)
- Stand location (near family zone, general admission, premium)

**Output:** `expected_transactions_per_stand_per_period`, `recommended_staff_count`, `restock_alert` (bool)

---

## Model 8 — Fan Sentiment Classifier

**Purpose:** Classify crowd emotional state (calm / excited / anxious / distressed) from acoustic sensor data and opt-in social media signals, to guide proactive staff deployment and entertainment adjustments.

**Algorithm:** CNN-based audio classifier fine-tuned on crowd audio spectrograms + Vertex AI NLP for social sentiment.

**Two-input ensemble:**
```
Input A: Acoustic sensors (64 per venue)
  → Short-time Fourier Transform → Mel spectrogram
  → CNN (MobileNet backbone) → [crowd_excited, crowd_anxious, crowd_distressed]
  
Input B: Social media NLP (Vertex AI AutoML NLP)
  → Sentiment score per venue per 5-min window
  → [positive, negative, alarm]

Ensemble: Weighted average (A=0.65, B=0.35)
Output: sentiment_class + confidence + trend_direction
```

**Trigger:** `crowd_distressed > 0.7` → Security Agent + Medical Agent both receive notification.

**Note:** No individual faces or voices are identified. All processing is aggregate at zone level.

---

## MLOps Architecture

```
                  TRAINING PIPELINE
                  ─────────────────
BigQuery                     Cloud Storage
(labeled data)               (raw features)
      │                           │
      └───────────┬───────────────┘
                  │
          Vertex AI Pipelines
          (Kubeflow Pipelines)
                  │
          ┌───────┼────────────────┐
          │       │                │
    Data       Feature          Model
  Validation  Engineering      Training
  (TFX EV)   (Dataflow)      (Custom Job)
          │       │                │
          └───────┼────────────────┘
                  │
          Vertex AI Experiments
          (compare runs, log metrics)
                  │
          Model Registry
          (version management)
                  │
          ┌───────┴───────┐
          │               │
     A/B Testing     Deploy to Endpoint
     (5% traffic     (online prediction)
      to challenger)
                  │
          Cloud Monitoring
          (prediction latency, drift alerts)
                  │
          Auto-retrain trigger
          (after each match day via
           Cloud Scheduler → Pipelines)
```

---

## Prediction Latency Summary

| Model | Latency Target | Achieved (p95) | Serving |
|---|---|---|---|
| Crowd Congestion | < 100ms | 68ms | Vertex AI Endpoint |
| Medical Incident | < 200ms | 142ms | Vertex AI Endpoint |
| Equipment Failure | < 150ms | 98ms | Vertex AI Endpoint |
| Energy Demand | < 500ms | 320ms | Vertex AI Endpoint (batch) |
| Traffic Congestion | < 500ms | 280ms | Vertex AI Endpoint |
| Ticket Demand | < 100ms | 74ms | Vertex AI Endpoint |
| Food Demand | Batch (5min) | 4.2min | Vertex AI Batch Prediction |
| Fan Sentiment | < 500ms | 390ms | Cloud Run microservice |

---

*Next: [Section 9 — Sustainability](09_sustainability.md)*
