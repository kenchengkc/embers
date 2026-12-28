import os
from ultralytics import YOLO
import cv2
from tracking import Inventory
from FurniturePriceEstimator import FurniturePriceEstimator
from supabase import create_client, Client
import uuid
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Supabase configuration
SUPABASE_URL = os.environ.get("NEXT_PUBLIC_SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Missing Supabase credentials. Please check your .env file.")

supabase: Client = create_client(
    SUPABASE_URL,
    SUPABASE_KEY
)


def process_video(video_path, job_id, db, show_display=False):
    """Process a walkthrough headlessly. Keep show_display for existing callers."""
    price_estimator = FurniturePriceEstimator()
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError("Could not open video. Check the URL and video format.")

    # Load YOLO model
    model = YOLO('yolo11l.pt')

    # Get video properties
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    frame_skip = 2  # Process every 2nd frame
    new_fps = fps / frame_skip

    print(f"Original video: {width}x{height}, {fps} FPS, {total_frames} frames")
    print(f"Processing at: {new_fps:.1f} FPS (every {frame_skip} frames)")

    inventory = Inventory()
    confidence_threshold = 0.55
    iou_threshold = 0.45
    best_snapshots = {}
    item_metadata = {}

    # Process the video
    frame_count = 0
    processed_count = 0
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        frame_count += 1

        # Skip frames to speed up processing
        if (frame_count - 1) % frame_skip != 0:
            continue

        processed_count += 1

        # Display progress
        if total_frames > 0 and processed_count % 10 == 0:
            progress = (frame_count / total_frames) * 100
            print(f"Processing: {progress:.1f}% (frame {frame_count}/{total_frames})")

        results = model.track(
            frame,
            persist=True,
            conf=confidence_threshold,
            iou=iou_threshold,
            verbose=False,
            imgsz=640
        )

        # Current frame's tracked objects
        current_tracks = set()

        # Get the boxes and track IDs
        if results[0].boxes is not None and hasattr(results[0].boxes, 'id') and results[0].boxes.id is not None:
            boxes = results[0].boxes.xyxy.cpu().numpy().astype(int)
            track_ids = results[0].boxes.id.cpu().numpy().astype(int)
            cls_ids = results[0].boxes.cls.cpu().numpy().astype(int)
            confs = results[0].boxes.conf.cpu().numpy()

            # Get class names
            class_names = results[0].names

            # Process each detection
            for box, track_id, cls_id, conf in zip(boxes, track_ids, cls_ids, confs):
                class_name = class_names[cls_id]

                if class_name == "person":
                    continue
                current_tracks.add(track_id)
                item = inventory.observe(track_id, class_name)
                if not item:
                    continue
                label, ordinal = item
                item_id = f"{label}_{ordinal}"
                if item_id not in item_metadata:
                    item_metadata[item_id] = {
                        "class": label,
                        "track_id": int(track_id),
                        "confidence": float(conf),
                        "first_seen_frame": frame_count,
                        "snapshot_path": None,
                        "estimated_value": None
                    }

                if conf < confidence_threshold:
                    continue
                if track_id not in best_snapshots or conf > best_snapshots[track_id]["conf"]:
                    # Extract the object region with a small margin
                    x1, y1, x2, y2 = box
                    # Add margin (10% of width/height)
                    margin_x = int((x2 - x1) * 0.1)
                    margin_y = int((y2 - y1) * 0.1)
                    # Ensure coordinates are within frame boundaries
                    x1_margin = max(0, x1 - margin_x)
                    y1_margin = max(0, y1 - margin_y)
                    x2_margin = min(width, x2 + margin_x)
                    y2_margin = min(height, y2 + margin_y)

                    # Extract the object snapshot
                    object_snapshot = frame[y1_margin:y2_margin, x1_margin:x2_margin].copy()

                    # Only proceed if the snapshot is not empty
                    if object_snapshot.size > 0:
                        # Update best snapshot for this track
                        best_snapshots[track_id] = {
                            "conf": conf,
                            "snapshot": object_snapshot,
                            "frame_number": frame_count
                        }

        inventory.finish_frame(current_tracks)

    cap.release()

    # Each upload and valuation use exactly the same JPEG.
    for track_id, snapshot in best_snapshots.items():
        label, ordinal = inventory.confirmed[track_id]
        item_id = f"{label}_{ordinal}"
        try:
            encoded, buffer = cv2.imencode(".jpg", snapshot["snapshot"])
            if not encoded:
                raise ValueError("Failed to encode snapshot")
            image_bytes = buffer.tobytes()
            public_url = upload_snapshot_to_supabase(
                image_bytes, label, track_id, snapshot["conf"],
                snapshot["frame_number"], ordinal, job_id
            )
        except Exception as exc:
            print(f"Error uploading {item_id}: {exc}")
            continue

        try:
            name, price = price_estimator.analyze_item_with_gemini(image_bytes)
        except Exception as exc:
            print(f"Error estimating price for {item_id}: {exc}")
            name, price = label, None

        item_metadata[item_id].update({
            "public_url": public_url,
            "best_confidence": float(snapshot["conf"]),
            "snapshot_frame": int(snapshot["frame_number"]),
            "estimated_name": name,
            "estimated_price": price,
        })

    results = {key: item for key, item in item_metadata.items() if item.get("public_url")}
    total_value = sum(float(item["estimated_price"] or 0) for item in results.values())
    db.complete_job(job_id, total_value, len(results), results)


def upload_snapshot_to_supabase(file_data, class_name, track_id, conf, frame_number, item_count, job_id):
    """Upload a JPEG to Supabase storage and return the public URL."""
    unique_prefix = f"{int(datetime.now().timestamp())}-{uuid.uuid4().hex[:7]}"
    snapshot_filename = f"{class_name}_{item_count}_id{track_id}_conf{conf:.2f}_frame{frame_number}.jpg"
    unique_filename = f"{unique_prefix}-{snapshot_filename}"
    file_path = f"{datetime.now():%Y%m%d}/{unique_filename}"

    bucket = supabase.storage.from_("file-upload")
    bucket.upload(file_path, file_data, {"cache-control": "3600", "content-type": "image/jpeg"})
    public_url = bucket.get_public_url(file_path)
    supabase.table("file_uploads").insert({
        'user_id': "66274d9c-6ece-4eeb-a8ed-19051a8a2103",  # Placeholder user ID
        "file_name": unique_filename,
        "original_name": snapshot_filename,
        "file_size": len(file_data),
        "file_type": "image/jpeg",
        "file_path": file_path,
        "public_url": public_url,
        "data_type": "photo",
        "job_id": job_id
    }).execute()
    return public_url
