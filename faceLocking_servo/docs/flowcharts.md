# Flowchart Codes

## Recognize -> Track -> Command Pipeline

```mermaid
flowchart TD
    A["Start vision node"] --> B["Open external USB camera (index 1)"]
    B --> C["Read frame"]
    C --> D["Detect faces with Haar + MediaPipe 5-point landmarks"]
    D --> E{"Any face detected?"}
    E -- "No" --> F["Publish NO_FACE"]
    F --> G["ESP8266 enters search sweep"]
    G --> C
    E -- "Yes" --> H["Align each detected face to 112x112"]
    H --> I["Generate ArcFace embedding"]
    I --> J["Compare embedding with stored Love template"]
    J --> K{"Love accepted above threshold?"}
    K -- "No" --> L["Ignore non-target faces"]
    L --> F
    K -- "Yes" --> M["Lock target: Love"]
    M --> N["Stop searching other faces"]
    N --> O["Track only Love across frames"]
    O --> P["Log identity, similarity, timestamp, and action"]
    P --> Q["Publish dashboard JSON"]
    Q --> R["Publish servo command CENTERED"]
    R --> S["ESP8266 holds lock position"]
    S --> C
```

## MQTT and Servo Control Flow

```mermaid
flowchart LR
    A["PC vision_node.py"] --> B["MQTT broker 157.173.101.159"]
    B --> C["Dashboard backend subscribes to facelock/love213/dashboard/movement"]
    B --> D["ESP8266 subscribes to facelock/love213/servo/movement"]
    C --> E["WebSocket dashboard update"]
    D --> F{"Command received"}
    F -- "CENTERED" --> G["Face is locked: stop search sweep and hold position"]
    F -- "NO_FACE or OUT_OF_FRAME" --> H["Love lost: start search/re-acquisition sweep"]
    F -- "MOVE_LEFT or MOVE_RIGHT" --> I["Search/re-acquisition direction command"]
    G --> J["Publish servo heartbeat"]
    H --> J
    I --> J
```
