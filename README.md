# Embers

Embers turns a walkthrough video into a home inventory. The hard part is
counting a chair once even when it appears in dozens of frames.

![Embers demo](https://github.com/user-attachments/assets/5ea1ce92-ccce-4c1d-b5ba-1c59a04c6a4c)

## From frames to items

[OpenCV and YOLO11](backend/app.py) process alternate frames. The detector
ignores people and passes persistent track IDs to the [inventory](backend/tracking.py).
Three observations confirm an item. A majority vote fixes its class and assigns
an item number, so an improved crop cannot accidentally replace another item’s
photo. Six consecutive misses clear the active votes.

For each confirmed track, Embers keeps the highest-confidence crop from
confirmation onward. It adds a 10% margin and encodes one JPEG for both
Supabase and the [Gemini price estimator](backend/FurniturePriceEstimator.py).
The [results page](frontend/src/app/results/page.tsx) shows the snapshots,
estimated prices and total. A [voice assistant](backend/VoiceAgent.py) can
answer questions about the inventory.

The tracker can count an object twice if the camera returns to it under a new
ID. Prices are model estimates and need independent verification before use in
an insurance claim.

## Check the tracking logic

These tests use only the Python standard library. They cover conflicting labels,
out-of-order track IDs and reappearance after an occlusion.

```sh
python -m unittest discover -s backend -v
```

## Run the prototype

Use a test project and non-sensitive footage. This single-user demo uses public
media URLs and a fixed demo user ID. The [upload client](frontend/src/components/fileUpload.tsx)
expects a Supabase Storage bucket named `file-upload` and a `file_uploads` table.
[Job persistence](backend/supaDB.py) expects a `job` table. The original database
schema and storage policies are external to this repository.

1. Set `NEXT_PUBLIC_SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` and
   `GEMINI_API_KEY` in `backend/.env`. Set `GEMINI_MODEL` to an available
   multimodal model. Voice also needs `OPENAI_API_KEY` and `ELEVEN_LABS_API_KEY`.
   The browser handles recording and playback. Flask passes audio in memory.
2. Set `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` in
   `frontend/.env.local`. Keep the service role key on the backend.
3. Start [Flask](backend/api.py) on port 8080. Run from `backend/` so YOLO
   finds the included `yolo11l.pt` weights.

```sh
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python api.py
```

In a second terminal, start Next.js from the repository root.

```sh
cd frontend
npm ci
npm run dev
```

Open [the upload page](http://localhost:3000/upload) and select a short MP4.
