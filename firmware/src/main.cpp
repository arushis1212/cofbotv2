// ESP32 shell: reads pins, calls the tested brew core, writes pins.
#include <Arduino.h>
#include <DallasTemperature.h>
#include <OneWire.h>
#include <Preferences.h>
#include <config.gen.h>
#include <esp_task_wdt.h>
#include <machine.h>

#include "network.h"
#include "pins.h"
#include "scale.h"

namespace {

constexpr uint32_t kTickMs = 50, kProbeMs = 250;
constexpr int kServoHz = 50, kServoBits = 16, kMotorHz = 20000, kMotorBits = 8, kPumpHz = 1000;
constexpr int kChTone = 8;  // the core's default is channel 0, which would steal the servo timer
constexpr int kChServo[] = {0, 1, 2}, kChPump = 4, kChFwd = 6, kChRev = 7;  // channel pairs share a timer
constexpr float kShutterOpenUs = 2050, kShutterClosedUs = 950;

Scale bedScale(kBedDt, kBedSck), cupScale(kCupDt, kCupSck);
OneWire wire(kProbe);
DallasTemperature probe(&wire);
Preferences flash;
cofbot::Machine machine;
cofbot::Outputs out{};
float waterC = NAN, ampsPerVolt = 8.5f;
uint32_t probeAsked = 0, probeSeen = 0;
cofbot::Panel panel;

void writeServo(int ch, float us) { ledcWrite(ch, static_cast<uint32_t>(us * kServoHz * (1 << kServoBits) / 1e6f)); }
void writeDuty(int ch, float d) { ledcWrite(ch, static_cast<uint32_t>(constrain(d, 0.0f, 1.0f) * 255)); }

void motorsOff() {
  for (int pin : {kPump, kGrindFwd, kGrindRev, kBuzzer}) {
    pinMode(pin, OUTPUT);
    digitalWrite(pin, LOW);
  }
}

void attach(int pin, int ch, int hz, int bits) {
  ledcSetup(ch, hz, bits);
  ledcAttachPin(pin, ch);
}

void readProbe() {
  if (millis() - probeAsked < kProbeMs) return;
  const float c = probe.getTempCByIndex(0);
  // -127 means unplugged. Exactly 85.0 is the chip's power-on value, but also a
  // real temperature, so believe it only when the last reading was close.
  const bool powerOnValue = c == 85.0f && !(fabsf(waterC - 85.0f) < 5.0f);
  if (c > -100 && !powerOnValue) {
    waterC = c;
    probeSeen = millis();
  }
  probe.requestTemperatures();
  probeAsked = millis();
}

bool idle() { return out.state == cofbot::kIdle || out.state == cofbot::kDone || out.state == cofbot::kFault; }

// Bench commands, accepted only while idle:
//   zero | cal bed 200 | cal cup 200 | dripper | show
void readSerial() {
  static String buffer;
  bool complete = false;
  while (Serial.available() && !complete) {  // never wait for the rest of a line
    const char c = Serial.read();
    if (c == '\n') complete = true;
    else if (buffer.length() < 40) buffer += c;
  }
  if (!complete) return;
  String line = buffer;
  buffer = "";
  line.trim();
  if (!idle()) return void(Serial.println("busy"));
  if (line == "zero") {
    bedScale.offset = bedScale.raw();
    cupScale.offset = cupScale.raw();
  } else if (line.startsWith("cal bed ") || line.startsWith("cal cup ")) {
    Scale& s = line[4] == 'b' ? bedScale : cupScale;
    const float grams = line.substring(8).toFloat();
    if (grams < 50) return void(Serial.println("use a reference of 50 g or more"));
    s.countsPerGram = (s.raw() - s.offset) / grams;
  } else if (line == "dripper") {  // empty dripper and a paper filter in place
    bedScale.offset = bedScale.raw() - cofbot::kDripperMass * bedScale.countsPerGram;
  } else if (line != "show") {
    return void(Serial.println("zero | cal bed G | cal cup G | dripper | show"));
  }
  flash.putFloat("bo", bedScale.offset);
  flash.putFloat("bg", bedScale.countsPerGram);
  flash.putFloat("co", cupScale.offset);
  flash.putFloat("cg", cupScale.countsPerGram);
  Serial.printf("bed %.1f g  cup %.1f g  water %.1f C  fault %d\n", bedScale.grams(), cupScale.grams(), waterC, static_cast<int>(out.fault));
}

cofbot::Inputs gather() {
  cofbot::Inputs in{};
  const PlugStatus plug = networkPlug();
  in.ms = millis();
  in.bed_g = bedScale.grams();
  in.cup_g = cupScale.grams();
  in.bed_ok = bedScale.ok();
  in.cup_ok = cupScale.ok();
  in.water_c = waterC;
  in.water_ok = probeSeen != 0 && millis() - probeSeen < 1500;
  in.plug_ok = plug.ok;
  in.plug_on = plug.on;
  in.plug_w = plug.watts;
  in.grind_a = analogReadMilliVolts(kGrindSense) / 1000.0f * ampsPerVolt;
  in.lid_closed = digitalRead(kLid) == LOW;
  return in;
}

void apply() {
  writeServo(kChServo[0], out.servo_left_us);
  writeServo(kChServo[1], out.servo_right_us);
  writeServo(kChServo[2], out.shutter_open ? kShutterOpenUs : kShutterClosedUs);
  writeDuty(kChPump, out.pump);
  writeDuty(kChFwd, out.grinder > 0 ? out.grinder : 0);
  writeDuty(kChRev, out.grinder < 0 ? -out.grinder : 0);
  if (out.beep) tone(kBuzzer, out.state == cofbot::kDone ? 1800 : 500, 400);
}

}  // namespace

void setup() {
  motorsOff();  // first, before anything can block
  Serial.begin(115200);
  pinMode(kButton, INPUT_PULLUP);
  pinMode(kLid, INPUT_PULLUP);
  bedScale.begin();
  cupScale.begin();
  flash.begin("cofbot");
  bedScale.offset = flash.getFloat("bo", 0);
  bedScale.countsPerGram = flash.getFloat("bg", 1000);
  cupScale.offset = flash.getFloat("co", 0);
  cupScale.countsPerGram = flash.getFloat("cg", 1000);
  probe.begin();
  probe.setResolution(10);
  probe.setWaitForConversion(false);
  attach(kServoLeft, kChServo[0], kServoHz, kServoBits);
  attach(kServoRight, kChServo[1], kServoHz, kServoBits);
  attach(kServoShutter, kChServo[2], kServoHz, kServoBits);
  attach(kPump, kChPump, kPumpHz, kMotorBits);
  attach(kGrindFwd, kChFwd, kMotorHz, kMotorBits);
  attach(kGrindRev, kChRev, kMotorHz, kMotorBits);
  setToneChannel(kChTone);
  networkBegin();
  esp_task_wdt_init(3, true);  // a hung loop reboots; pull-downs hold the motors off
  esp_task_wdt_add(nullptr);
}

void loop() {
  static uint32_t next = millis();
  bedScale.poll();
  cupScale.poll();
  readProbe();
  if (static_cast<int32_t>(millis() - next) < 0) return;
  next = millis() + kTickMs;
  esp_task_wdt_reset();

  readSerial();
  cofbot::Settings remote;
  cofbot::PanelIn events{};
  events.ms = millis();
  events.button = digitalRead(kButton) == LOW;
  events.web_stop = networkTakeStop();
  events.web_start = networkTakeStart(remote);
  events.state = out.state;
  const cofbot::PanelOut panelOut = panel.update(events);
  bool start = panelOut.start;
  if (start) start = machine.configure(panelOut.remote ? remote : cofbot::defaultSettings());
  cofbot::Inputs in = gather();
  in.start = start;
  in.stop = panelOut.stop;
  out = machine.step(in);
  apply();
  networkPublish(out, panelOut.armed);
}
