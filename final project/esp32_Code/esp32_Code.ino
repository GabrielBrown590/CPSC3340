#include <PulseSensorPlayground.h>

const int PULSE_PIN = 16;
const int THRESHOLD = 550;
PulseSensorPlayground pulseSensor;

void setup() {
  Serial.begin(115200);
  analogReadResolution(10);
  pulseSensor.analogInput(PULSE_PIN);
  pulseSensor.setThreshold(THRESHOLD);
  if (!pulseSensor.begin()) {
    Serial.println("begin failed");
  }
  
}

void loop() {
  Serial.println(pulseSensor.getLatestSample());   // for tuning in the plotter
  Serial.print(pulseSensor.getLatestSample());
  Serial.print(" ");
  Serial.print(400);
  Serial.print(" ");
  Serial.println(700);
  delay(10);
}