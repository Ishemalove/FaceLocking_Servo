"""
vision_node.py
Simulated Vision Node for Distributed Vision-Control System.
Tracks face and publishes movement commands via MQTT.
Private topics:
- facelock/love213/dashboard/movement
- facelock/love213/servo/movement
"""

import time
import argparse
import cv2
import json
import numpy as np
import paho.mqtt.client as mqtt
from pathlib import Path
import sys
import base64
import csv

# Add src to path if needed
sys.path.append(str(Path(__file__).parent.parent))

# Import Face Locking modules
from src.haar_5pt import Haar5ptDetector
from src.recognize import ArcFaceEmbedderONNX, FaceDBMatcher, load_db_npz
from src.face_locking import FaceLockSystem

# Configuration
DEFAULT_BROKER = "157.173.101.159" 
PORT = 1883
PRIVATE_NAMESPACE = "facelock/love213"
TEAM_ID = "team213"
TOPIC_DASHBOARD_MOVEMENT = f"{PRIVATE_NAMESPACE}/dashboard/movement"
TOPIC_SERVO_MOVEMENT = f"{PRIVATE_NAMESPACE}/servo/movement"
TOPIC_HEARTBEAT = f"{PRIVATE_NAMESPACE}/vision/heartbeat"
PUBLISH_INTERVAL = 0.18
SMOOTH_ALPHA = 0.35
LEFT_THRESHOLD = 0.38
RIGHT_THRESHOLD = 0.62

class VisionNode:
    def __init__(self, broker, port, target_name):
        # MQTT Setup
        self.client = mqtt.Client(client_id="LOVE_FACELOCK_VISION_213")
        self.client.on_connect = self.on_connect
        self.client.connect(broker, port, 60)
        self.client.loop_start()
        
        # Face Recognition & Locking Setup
        print("Initializing Face Recognition...")
        self.det = Haar5ptDetector(min_size=(70, 70))
        self.embedder = ArcFaceEmbedderONNX(input_size=(112, 112))
        
        # Load Database
        db_path = Path(__file__).parent.parent / "data/db/face_db.npz"
        if not db_path.exists():
            print(f"ERROR: Face DB not found at {db_path}. Run enroll.py first!")
            sys.exit(1)
            
        db = load_db_npz(db_path)
        if target_name not in db:
            print(f"WARNING: Target '{target_name}' not in database. Available: {list(db.keys())}")
        
        self.matcher = FaceDBMatcher(db, dist_thresh=0.60)
        self.system = FaceLockSystem(target_name, self.matcher, self.det)
        
        self.running = True
        self.last_heartbeat = 0
        self.last_publish_time = 0
        self.dashboard_topic = TOPIC_DASHBOARD_MOVEMENT
        self.servo_topic = TOPIC_SERVO_MOVEMENT
        self.snapshot_sent = False  # Track if we've sent the face snapshot
        self.latest_face_image_b64 = None
        self.smoothed_cx_norm = None
        self.evidence_log = Path(
            f"{self.system.target_name}_mqtt_evidence_{time.strftime('%Y%m%d%H%M%S')}.csv"
        )
        self._init_evidence_log()

    def _init_evidence_log(self):
        with open(self.evidence_log, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "timestamp",
                "target",
                "status",
                "confidence",
                "locked",
                "dashboard_topic",
                "servo_topic",
                "servo_command",
                "face_image_sent",
            ])

    def on_connect(self, client, userdata, flags, rc):
        print(f"Connected to MQTT Broker with result code {rc}")
        self.publish_heartbeat()

    def publish_movement(self, status, confidence=1.0, target=None, locked=False, face_image=None):
        timestamp = time.time()
        payload = {
            "status": status,
            "confidence": confidence,
            "target": target,
            "locked": locked,
            "timestamp": timestamp
        }
        
        # Add face image if available
        if face_image is not None:
            _, buffer = cv2.imencode('.jpg', face_image, [cv2.IMWRITE_JPEG_QUALITY, 70])
            self.latest_face_image_b64 = base64.b64encode(buffer).decode('utf-8')

        if locked and self.latest_face_image_b64:
            payload["face_image"] = self.latest_face_image_b64
        
        self.client.publish(self.dashboard_topic, json.dumps(payload))
        self.client.publish(self.servo_topic, status)
        with open(self.evidence_log, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                timestamp,
                target,
                status,
                f"{confidence:.4f}",
                locked,
                self.dashboard_topic,
                self.servo_topic,
                status,
                face_image is not None,
            ])
        print(f"Published: {status} (servo + dashboard, image: {'yes' if face_image is not None else 'no'})")

    def publish_heartbeat(self):
        payload = {
            "node": "pc_vision",
            "status": "ONLINE",
            "timestamp": time.time()
        }
        self.client.publish(TOPIC_HEARTBEAT, json.dumps(payload))

    def run(self):
        cap = cv2.VideoCapture(1) # Use external camera
        if not cap.isOpened():
             cap = cv2.VideoCapture(1)
        
        print(f"Vision Node Started. Tracking target: {self.system.target_name}")
        print(f"Publishing dashboard JSON to {TOPIC_DASHBOARD_MOVEMENT}")
        print(f"Publishing servo commands to {TOPIC_SERVO_MOVEMENT}")
        
        while self.running:
            ret, frame = cap.read()
            if not ret: break
            
            # Flip for mirror effect
            frame = cv2.flip(frame, 1)
            H, W = frame.shape[:2]
            
            # Process Frame using FaceLockSystem
            # Note: process_frame now returns (vis_frame, target_face_obj)
            vis, target_face = self.system.process_frame(frame, self.embedder)
            
            status = "NO_FACE"
            face_crop = None
            
            if target_face:
                # Target is found and locked
                f = target_face
                
                # Extract face crop for dashboard (only if not sent yet)
                if not self.snapshot_sent or self.latest_face_image_b64 is None:
                    x1, y1, x2, y2 = int(f.x1), int(f.y1), int(f.x2), int(f.y2)
                    # Add padding
                    pad = 20
                    x1 = max(0, x1 - pad)
                    y1 = max(0, y1 - pad)
                    x2 = min(W, x2 + pad)
                    y2 = min(H, y2 + pad)
                    face_crop = frame[y1:y2, x1:x2]
                    self.snapshot_sent = True  # Mark as sent
                    print("📸 Face snapshot captured and will be sent")
                
                # Follow only the locked target. Other faces are ignored by
                # FaceLockSystem before this point.
                cx = (f.x1 + f.x2) / 2.0
                cx_norm = cx / W
                if self.smoothed_cx_norm is None:
                    self.smoothed_cx_norm = cx_norm
                else:
                    self.smoothed_cx_norm = (
                        SMOOTH_ALPHA * cx_norm
                        + (1.0 - SMOOTH_ALPHA) * self.smoothed_cx_norm
                    )

                if self.smoothed_cx_norm < LEFT_THRESHOLD:
                    status = "MOVE_LEFT"
                elif self.smoothed_cx_norm > RIGHT_THRESHOLD:
                    status = "MOVE_RIGHT"
                else:
                    status = "CENTERED"
            else:
                # No face detected - reset snapshot flag
                self.smoothed_cx_norm = None
                if self.snapshot_sent:
                    self.snapshot_sent = False
                    print("🔓 Target lost - snapshot flag reset")
            
            # --- RATE LIMITING ---
            current_time = time.time()
            if current_time - self.last_publish_time >= PUBLISH_INTERVAL:
                is_locked = (status != "NO_FACE")
                self.publish_movement(
                    status,
                    confidence=1.0 if is_locked else 0.0,
                    target=self.system.target_name,
                    locked=is_locked,
                    face_image=face_crop,
                )
                self.last_publish_time = current_time
            
            # Heartbeat every 5s
            if time.time() - self.last_heartbeat > 5:
                self.publish_heartbeat()
                self.last_heartbeat = time.time()
            
            cv2.imshow("Vision Node (Locked)", vis)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        
        cap.release()
        cv2.destroyAllWindows()
        self.client.loop_stop()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--broker", type=str, default=DEFAULT_BROKER, help="MQTT Broker Address")
    parser.add_argument("--name", type=str, default="andrew", help="Target name to lock onto")
    args = parser.parse_args()

    node = VisionNode(args.broker, PORT, args.name)
    node.run()
