#include <PulseSensorPlayground.h>

const int PULSE_PIN = 15  ; //pin that the heartbeat sensor is connected to
const int THRESHOLD = 550; //sensistivity of heartbeat sensor
const int SPEAKERTIME = 150; //amount of time the motor/speaker is on that produces the vibration
const int SPEAKERPIN = 18; //pin that speaker is connected to
const int SPEAKERPIN2 = 17; //pin that speaker is connected to


PulseSensorPlayground pulseSensor;
uint timeSinceLastHeartbeat;
uint timeSpeakerTurnedOn;
bool speakerOn;
bool sent0; //we have sent a 0 and nobody is using the sensor anymore


void setup() {
  Serial.begin(9600);

  analogReadResolution(10);
  pulseSensor.analogInput(PULSE_PIN);
  pulseSensor.setThreshold(THRESHOLD);

  pinMode(SPEAKERPIN, OUTPUT);   
  pinMode(SPEAKERPIN2, OUTPUT);   



  timeSinceLastHeartbeat = millis();
  timeSpeakerTurnedOn = millis();

  speakerOn = 0;
  sent0 = 0;
  
  pulseSensor.begin();

}

void loop() {
  if(pulseSensor.sawStartOfBeat())
  {
    sent0 = 0;
    timeSinceLastHeartbeat = millis();
    Serial.printf("%d %d\n",pulseSensor.getBeatsPerMinute(),pulseSensor.getInterBeatIntervalMs());
  }
  if (millis()-timeSinceLastHeartbeat > 3000 && !sent0) //3 seconds since last heartbeat
  {
    sent0 = 1;
    Serial.println(0);
  }
  if(Serial.read() == 'T')
  {
    if (speakerOn == 0) 
    {
      speakerOn = 1;
      timeSpeakerTurnedOn = millis();
      digitalWrite(SPEAKERPIN, HIGH);
      digitalWrite(SPEAKERPIN2, HIGH);
    }
  }
  if (speakerOn && millis()-timeSpeakerTurnedOn > SPEAKERTIME)
  {
    speakerOn = 0;
    digitalWrite(SPEAKERPIN, LOW);
    digitalWrite(SPEAKERPIN2, LOW);


  }

}