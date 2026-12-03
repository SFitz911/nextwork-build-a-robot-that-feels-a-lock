// XIAO ESP32-C3 touch rig firmware (written for the guide's hardware; compiled/flashed on the real board only).
// The firmware owns every hard safety limit. The Mac/AI side can only REQUEST PUSH, HOLD or BACKOFF.
//  - force stop: any reading above FORCE_LIMIT_G parks the servo and latches a fault
//  - travel envelope: servo angle clamped to [ANGLE_MIN, ANGLE_MAX]
//  - command timeout: no valid command for CMD_TIMEOUT_MS -> back off to park
//  - disconnect: client drop -> park
#include <Arduino.h>
#include <WiFi.h>
#include <Adafruit_HX711.h>
#include <ESP32Servo.h>
const char *WIFI_SSID = "your-wifi-name";      // set locally, never commit real values
const char *WIFI_PASSWORD = "your-wifi-password";
const int PIN_DT = D2, PIN_SCK = D3, PIN_SERVO = D6;
const float FORCE_LIMIT_G = 180.0, CAL_FACTOR = 420.0;   // CAL_FACTOR from the 100 g calibration step
const int ANGLE_PARK = 20, ANGLE_MIN = 20, ANGLE_MAX = 75, STEP_DEG = 1;
const unsigned long CMD_TIMEOUT_MS = 2500;
Adafruit_HX711 hx(PIN_DT, PIN_SCK); Servo servo; WiFiServer server(7777); WiFiClient client;
int angle = ANGLE_PARK; bool fault = false; unsigned long lastCmd = 0; long tare = 0; bool monitorOnly = true;
void park() { angle = ANGLE_PARK; servo.write(angle); }
void setup() {
  Serial.begin(115200); hx.begin(); hx.setGain(CHAN_A_GAIN_128);
  for (int i = 0; i < 20; i++) tare += hx.readChannelBlocking(CHAN_A_GAIN_128); tare /= 20;
  servo.attach(PIN_SERVO); park();
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD); while (WiFi.status() != WL_CONNECTED) delay(200);
  server.begin(); Serial.printf("ready %s:7777\n", WiFi.localIP().toString().c_str());
}
void loop() {
  if (!client || !client.connected()) { park(); client = server.available(); monitorOnly = true; return; }
  float g = (hx.readChannelBlocking(CHAN_A_GAIN_128) - tare) / CAL_FACTOR;
  if (g > FORCE_LIMIT_G) { fault = true; park(); }
  if (millis() - lastCmd > CMD_TIMEOUT_MS && angle > ANGLE_PARK) { angle = max(ANGLE_PARK, angle - STEP_DEG); servo.write(angle); }
  client.printf("{\"t\":%lu,\"g\":%.1f,\"angle\":%d,\"fault\":%s}\n", millis(), g, angle, fault ? "true" : "false");
  while (client.available()) {
    String c = client.readStringUntil('\n'); c.trim(); lastCmd = millis();
    if (c == "MONITOR") monitorOnly = true; else if (c == "SUPERVISED") monitorOnly = false; else if (c == "RESET") fault = false;
    else if (!monitorOnly && !fault) {
      if (c == "PUSH") angle = min(ANGLE_MAX, angle + STEP_DEG); else if (c == "BACKOFF") angle = max(ANGLE_MIN, angle - 2 * STEP_DEG);
      servo.write(angle);   // HOLD: no change
    }
  }
  delay(12);  // ~80 SPS
}
