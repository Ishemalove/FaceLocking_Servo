#include <ESP8266WiFi.h>
#include <PubSubClient.h>
#include <Servo.h>

// ================= WIFI =================
const char* ssid = "EdNet";
const char* password = "Huawei@123";

// ================= MQTT =================
const char* mqtt_server = "157.173.101.159";
const int mqtt_port = 1883;

// Unique client id and private topics so other teams cannot move this servo.
const char* client_id = "LOVE_FACELOCK_ESP8266_213";
const char* topic_movement  = "facelock/love213/servo/movement";
const char* topic_heartbeat = "facelock/love213/servo/heartbeat";
const char* topic_status    = "facelock/love213/servo/status";

// ================= SERVO =================
Servo myServo;
const int servoPin = 14;
int currentAngle = 90;
const int TRACK_STEP = 2;

// ================= SEARCH MODE =================
bool isSearching = true;
unsigned long lastSweepTime = 0;
int sweepStep = 2;

// ================= WATCHDOG =================
unsigned long lastFaceDetectTime = 0;
const unsigned long FACE_TIMEOUT = 2000;
unsigned long lastCommandTime = 0;
unsigned long lastTrackMoveTime = 0;
const unsigned long COMMAND_TIMEOUT = 3000;
const unsigned long TRACK_MOVE_INTERVAL = 140;

// ================= MQTT CLIENT =================
WiFiClient espClient;
PubSubClient client(espClient);

void setup_wifi() {
  delay(100);
  Serial.println();
  Serial.println("Connecting to WiFi...");

  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("WiFi connected!");
  Serial.print("IP Address: ");
  Serial.println(WiFi.localIP());
}

void setServoAngle(int angle) {
  if (angle < 0) angle = 0;
  if (angle > 180) angle = 180;

  currentAngle = angle;
  myServo.write(currentAngle);
}

void moveServo(int delta) {
  setServoAngle(currentAngle + delta);
}

void callback(char* topic, byte* payload, unsigned int length) {
  String message = "";

  for (unsigned int i = 0; i < length; i++) {
    message += (char)payload[i];
  }

  message.trim();

  Serial.println();
  Serial.print("Topic: ");
  Serial.println(topic);
  Serial.print("Message: ");
  Serial.println(message);

  if (String(topic) != topic_movement) {
    Serial.println("Ignored: wrong topic");
    return;
  }

  lastCommandTime = millis();

  if (message == "MOVE_LEFT") {
    isSearching = false;
    lastFaceDetectTime = millis();
    if (millis() - lastTrackMoveTime >= TRACK_MOVE_INTERVAL) {
      moveServo(-TRACK_STEP);
      lastTrackMoveTime = millis();
    }
  }
  else if (message == "MOVE_RIGHT") {
    isSearching = false;
    lastFaceDetectTime = millis();
    if (millis() - lastTrackMoveTime >= TRACK_MOVE_INTERVAL) {
      moveServo(TRACK_STEP);
      lastTrackMoveTime = millis();
    }
  }
  else if (message == "CENTERED") {
    isSearching = false;
    lastFaceDetectTime = millis();
    // Locked on Love: hold current servo position.
  }
  else if (message == "NO_FACE") {
    isSearching = true;
  }
  else if (message == "OUT_OF_FRAME") {
    isSearching = true;
  }
  else if (message.startsWith("ANGLE:")) {
    isSearching = false;
    lastFaceDetectTime = millis();

    int angle = message.substring(6).toInt();
    setServoAngle(angle);
  }
  else {
    Serial.println("Unknown command");
  }
}

void reconnect() {
  while (!client.connected()) {
    Serial.print("Connecting to MQTT... ");

    if (client.connect(client_id)) {
      Serial.println("connected!");

      client.subscribe(topic_movement);
      client.publish(topic_status, "ESP8266_CONNECTED");

      Serial.print("Subscribed to: ");
      Serial.println(topic_movement);
    }
    else {
      Serial.print("failed, rc=");
      Serial.print(client.state());
      Serial.println(" retrying in 5 seconds...");
      delay(5000);
    }
  }
}

void setup() {
  Serial.begin(115200);

  myServo.attach(servoPin);
  setServoAngle(90);

  setup_wifi();

  client.setServer(mqtt_server, mqtt_port);
  client.setCallback(callback);
}

void loop() {
  if (!client.connected()) {
    reconnect();
  }

  client.loop();

  unsigned long now = millis();

  if (lastCommandTime > 0 && now - lastCommandTime > COMMAND_TIMEOUT) {
    if (isSearching) {
      Serial.println("MQTT commands stopped. Holding servo position.");
    }
    isSearching = false;
  }

  if (isSearching && now - lastSweepTime > 30) {
    lastSweepTime = now;

    currentAngle += sweepStep;

    if (currentAngle >= 180) {
      currentAngle = 180;
      sweepStep = -2;
    }
    else if (currentAngle <= 0) {
      currentAngle = 0;
      sweepStep = 2;
    }

    myServo.write(currentAngle);
  }

  static unsigned long lastHeartbeat = 0;

  if (now - lastHeartbeat > 5000) {
    lastHeartbeat = now;

    String heartbeat = "{\"device\":\"LOVE_FACELOCK_ESP8266_213\",\"status\":\"ONLINE\",\"angle\":";
    heartbeat += currentAngle;
    heartbeat += "}";

    client.publish(topic_heartbeat, heartbeat.c_str());
  }
}
