# Validation and Evidence Checklist

## Implemented Evidence

| Requirement | Evidence in project |
| --- | --- |
| Speaker enrollment | `data/db/face_db.json` shows `Love` enrolled with 47 samples. |
| Single-speaker lock | `src/face_locking.py` accepts only the requested target name and labels other identities separately. |
| MQTT publishing | `src/vision_node.py` publishes dashboard JSON and servo commands on private `facelock/love213` topics. |
| ESP8266 subscriber | `esp8266/vision_servo/vision_servo.ino` subscribes to `facelock/love213/servo/movement`. |
| Servo hold on lock | `CENTERED` stops searching for other faces and holds the current servo lock position. |
| Re-acquisition | `FaceLockSystem` records `LOCK_LOST` and returns to searching until Love is found again. |
| Operational logs | `Love_history_*.txt` records lock and action events. `Love_mqtt_evidence_*.csv` records MQTT command evidence. |

## Demonstration Tests To Record

| Test | Expected result | Evidence to save |
| --- | --- | --- |
| Start system with Love visible | Dashboard shows `LOCKED`, servo command is `CENTERED`, search stops. | Screenshot of dashboard and CSV rows. |
| Other face appears | System ignores the other face and remains locked on Love. | Video or screenshot plus history log. |
| Love leaves/face blocked | System publishes `NO_FACE`, ESP8266 search/re-acquisition sweep starts. | Serial monitor output and CSV rows. |
| Love returns | System logs `LOCK_ACQUIRED` again, stops searching, and publishes `CENTERED`. | History log and dashboard screenshot. |
| MQTT privacy | ESP8266 receives only `facelock/love213/servo/movement`. | Serial monitor showing subscribed topic. |

## Wiring and Safety Notes

| Item | Required practice |
| --- | --- |
| Servo signal | D5 / GPIO14 from ESP8266 to servo signal wire. |
| Servo power | Use a stable 5V supply suitable for the servo current. |
| Ground | ESP8266 GND and servo power GND must be connected together. |
| USB camera | Use external camera index `1` in the Python scripts. |
| Mechanical mount | Secure servo in the base slot and avoid loose camera movement. |
| Motion safety | Search/re-acquisition sweep uses small steps and `CENTERED` holds the lock position after Love is found. |
