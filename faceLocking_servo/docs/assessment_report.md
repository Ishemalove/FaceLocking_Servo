# Assessment Implementation Report

## Project Interpretation

This system is an AI-powered single-speaker camera control prototype. The system first enrolls the authorized speaker, `Love`, and stores a reusable facial embedding template. During operation, the PC vision node detects all visible faces but accepts only the enrolled identity. Once `Love` is recognized, the system enters a locked state and stops searching for other people. Other faces may appear in the frame, but they are ignored for control purposes.

The servo behavior is based on the lock state. While the speaker is not locked or has disappeared, the ESP8266 can perform a left/right search sweep to re-acquire the enrolled speaker. When `Love` is locked, the PC publishes `CENTERED`, and the ESP8266 stops the search sweep and holds the current servo position. This prevents the motor from chasing other faces after the correct speaker is found.

## Requirement Coverage

| Requirement | Implementation |
| --- | --- |
| Enroll one speaker | `src/enroll.py` captures aligned face samples and stores a mean ArcFace embedding in `data/db/face_db.npz`. |
| Recognize only authorized speaker | `src/face_locking.py` compares each detected face against the stored database and locks only when the matched name equals the requested target. |
| Ignore other faces | Non-target accepted identities are labeled visually but are not selected as the target face. |
| Track/re-acquire speaker | `FaceLockSystem` keeps the lock state, logs `LOCK_LOST`, and returns to searching until the same target appears again. |
| MQTT publishing | `src/vision_node.py` publishes dashboard JSON and servo commands using private `facelock/love213` topics. |
| ESP8266 motor control | `esp8266/vision_servo/vision_servo.ino` subscribes to the private servo movement topic and controls the servo on D5/GPIO14. |
| Stop searching after lock | `CENTERED` disables ESP8266 search mode and refreshes the face-detection watchdog. |
| Evidence logging | `Love_history_*.txt` records lock/action history, and `Love_mqtt_evidence_*.csv` records MQTT command evidence. |
| Dashboard monitoring | `dashboard/index.html` shows lock state, target, confidence, command, face snapshot, and event log. |
| Hardware safety notes | `docs/validation_evidence.md` documents servo power, common ground, signal pin, and mounting safety. |

## Demo Script

1. Power the ESP8266 and servo. Confirm the serial monitor prints the private subscription topic:
   `facelock/love213/servo/movement`.
2. Start the dashboard backend:
   `npm start -- --name Love`
3. Open the dashboard:
   `http://localhost:9313/`
4. Start the PC vision node:
   `python src/vision_node.py --broker 157.173.101.159 --name Love`
5. Stand in front of the external camera. The dashboard should show `LOCKED` and the servo command should be `CENTERED`.
6. Add another person into the frame. The system should remain locked on `Love` and ignore the other face.
7. Move out of frame or cover the face. The system should log `LOCK_LOST`, publish `NO_FACE`, and the ESP8266 should resume search mode.
8. Return to the camera frame. The system should log `LOCK_ACQUIRED` again and publish `CENTERED`.
9. Save evidence: dashboard screenshot, ESP8266 serial monitor screenshot, `Love_history_*.txt`, and `Love_mqtt_evidence_*.csv`.

## Evidence Files To Submit

| Evidence | Location |
| --- | --- |
| Enrollment metadata | `data/db/face_db.json` |
| Face lock/action history | `Love_history_*.txt` |
| MQTT command evidence | `Love_mqtt_evidence_*.csv` |
| Flowchart code | `docs/flowcharts.md` |
| Validation checklist | `docs/validation_evidence.md` |
| ESP8266 firmware | `esp8266/vision_servo/vision_servo.ino` |
| PC vision node | `src/vision_node.py` |

