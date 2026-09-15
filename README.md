# Embers

**AI-assisted home inventory and replacement-value estimation from a walkthrough video.**

Embers turns a short home walkthrough into a structured inventory of detected belongings. The pipeline tracks objects across video frames with YOLO, keeps the best crop for each item, enriches detections with multimodal valuation, stores the resulting inventory in Supabase, and exposes the data through a web interface and voice assistant.

![Embers demo](https://github.com/user-attachments/assets/5ea1ce92-ccce-4c1d-b5ba-1c59a04c6a4c)

## What it does

1. **Processes a walkthrough video** frame-by-frame with OpenCV.
2. **Detects and tracks household objects** using Ultralytics YOLO 11.
3. **Deduplicates detections across frames** using persistent track IDs, minimum-frame thresholds, IoU-aware tracking, and class voting.
4. **Selects a high-confidence snapshot** for each tracked item rather than saving every detection.
5. **Estimates replacement value** from item imagery and metadata using Gemini-based multimodal analysis.
6. **Persists inventory data and media references** in Supabase.
7. **Supports natural-language/voice access** to the resulting inventory.

The goal is to reduce the friction of documenting possessions before a fire, theft, or other loss event.

## Technical highlights

### Multi-frame object tracking

A single object can appear in dozens of video frames. Counting raw detections would dramatically overestimate inventory size, so Embers maintains a track history for each object and only promotes detections that persist for multiple frames. The implementation records class votes, confidence, bounding-box history, and misses for each track before treating it as an inventory item.

### Best-frame extraction

For each persistent object track, Embers retains the highest-confidence crop observed so far. Crops include a small bounding-box margin so downstream multimodal models receive more visual context than the raw detector box alone.

### Multimodal valuation

Detected item crops are passed to a valuation layer that uses Gemini to infer item characteristics and estimate replacement value. The inventory therefore combines conventional computer vision for localization/tracking with a multimodal model for richer semantic interpretation.

### Structured persistence

Supabase is used for application data and storage references. The backend separates inventory records from media locations so detections, valuation metadata, and stored snapshots can be queried independently.

## Architecture

```mermaid
flowchart LR
    VIDEO[Walkthrough video] --> CV[OpenCV frame pipeline]
    CV --> YOLO[YOLO 11 detection + tracking]
    YOLO --> TRACK[Track history + deduplication]
    TRACK --> SNAP[Best item snapshots]
    SNAP --> GEMINI[Gemini multimodal valuation]
    GEMINI --> DB[(Supabase)]
    DB --> WEB[Web inventory]
    DB --> VOICE[Voice assistant]
```

## Repository structure

```text
embers/
├── backend/
│   ├── app.py                     # video processing, tracking, snapshots
│   ├── api.py                     # backend API surface
│   ├── FurniturePriceEstimator.py # multimodal valuation
│   ├── VoiceAgent.py              # voice interaction workflow
│   ├── InsuranceVoiceFlow.py      # inventory/insurance voice flow
│   ├── InventoryUploader.py       # inventory persistence
│   ├── FileUploader.py            # media upload helpers
│   └── supaDB.py                  # Supabase integration
├── frontend/                      # user-facing web application
├── requirements.txt
└── README.md
```

## Stack

- **Computer vision:** Python, OpenCV, Ultralytics YOLO 11
- **AI:** Google Gemini multimodal models
- **Backend:** Python
- **Data/storage:** Supabase
- **Frontend:** JavaScript/TypeScript web application
- **Voice:** speech/voice interaction pipeline backed by the inventory service

## Running locally

The backend expects Supabase credentials through environment variables, including:

```text
NEXT_PUBLIC_SUPABASE_URL
SUPABASE_SERVICE_ROLE_KEY
```

Install the Python dependencies and run the relevant backend entry point from `backend/`.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

Model/API credentials required by the valuation and voice components must also be configured locally. Do not commit secrets.

## Project status

Embers is a prototype. The repository demonstrates the end-to-end workflow—video ingestion, persistent object tracking, snapshot extraction, multimodal valuation, database persistence, and voice interaction—but it should not be treated as an insurance appraisal system or as a production-grade valuation service.

## Future work

- Post-event video comparison for missing/damaged-item detection
- Exportable inventory and claim-support reports
- More rigorous valuation evaluation and confidence intervals
- Mobile capture workflow
- Stronger object re-identification across long occlusions and camera revisits
- Automated test coverage for the computer-vision and persistence pipeline
