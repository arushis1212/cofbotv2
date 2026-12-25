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
constexpr int kChServo[] = {0, 1, 2, 3}, kChPump = 4, kChWhisk = 5, kChFwd = 6, kChRev = 7;  // channel pairs share a timer
constexpr float kShutterOpenUs = 950, kShutterClosedUs = 2050;  // shaft-down: shorter swings it out to the right
constexpr float kValveOpenUs = 2450, kValveClosedUs = 1500;  // closed is the crank's dead centre
constexpr uint32_t kValveHoldMs = 700;  // then stop driving it: the crank stays put by itself

Scale bedScale(kBedDt, kBedSck), cupScale(kCupDt, kCupSck);
OneWire wire(kProbe);
DallasTemperature probe(&wire);
Preferences flash;
cofbot::Machine machine;
cofbot::Outputs out{};
float waterC = NAN, ampsPerVolt = 8.5f;
uint32_t probeAsked = 0, probeSeen = 0;
cofbot::Panel panel;
constexpr uint32_t kChoiceLifeMs = 10UL * 60 * 1000;
cofbot::Drink chosen = cofbot::kPourOver, started = cofbot::kPourOver;  // `chosen` is for the next press only
uint32_t chosenAt = 0;
int32_t valveWas = -1;  // -1 forces the valve servo to be driven again
uint32_t valveMoved = 0;
Kit kit{};
cofbot::Outputs bench{};  // serial test commands, honoured only while idle
uint32_t benchStart = 0, benchMs = 0;

void writeServo(int ch, float us) { ledcWrite(ch, static_cast<uint32_t>(us * kServoHz * (1 << kServoBits) / 1e6f)); }
void writeDuty(int ch, float d) { ledcWrite(ch, static_cast<uint32_t>(constrain(d, 0.0f, 1.0f) * 255)); }

void motorsOff() {
  for (int pin : {kPump, kGrindFwd, kGrindRev, kWhisk, kBuzzer}) {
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

constexpr const char* kHelp = "Setup: zero | cal bed G | cal cup G | dripper | show\n"
                              "Tests: arm center | arm funnel | valve open | valve closed | shutter open | shutter closed | whisk | pump | beep";

// Try one part for a few seconds. Returns false if the words mean nothing.
bool benchCommand(const String& line) {
  cofbot::Outputs o = out;
  o.pump = o.grinder = o.whisk = 0;
  o.heat = o.shutter_open = o.valve_open = o.beep = 0;
  uint32_t ms = 5000;
  if (line == "arm center" || line == "arm funnel") {
    const cofbot::ServoPair p = line == "arm center" ? cofbot::solveArm({0, 0}) : cofbot::solveArm({cofbot::kPurgeX, cofbot::kPurgeY});
    o.servo_left_us = p.left_us;
    o.servo_right_us = p.right_us;
    ms = 60000;
  } else if (line == "valve open" || line == "valve closed") {
    if (!kit.milk) return Serial.println("tick 'Milk bracket' on the web page first"), true;
    o.valve_open = line == "valve open";
    valveWas = -1;
    ms = 20000;
  } else if (line == "shutter open" || line == "shutter closed") {
    o.shutter_open = line == "shutter open";
  } else if (line == "whisk") {
    o.whisk = 0.4f;
    ms = 2000;
  } else if (line == "pump") {
    o.pump = 0.55f;  // the arm is parked over the return funnel
  } else if (line == "beep") {
    o.beep = cofbot::kBeepDone;
    ms = 50;
  } else {
    return false;
  }
  bench = o;
  benchStart = millis();
  benchMs = ms;
  return Serial.println("ok"), true;
}

bool benching() { return benchMs != 0 && out.state == cofbot::kIdle && millis() - benchStart < benchMs; }

// Setup and test commands, accepted only while idle. Type anything for help.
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
    if (out.state != cofbot::kIdle || !benchCommand(line)) Serial.println(kHelp);
    return;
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

void beeps(int count, int hz, int ms) {  // queued by the core's tone task, so this never blocks
  for (int i = 0; i < count; ++i) {
    tone(kBuzzer, hz, ms);
    tone(kBuzzer, 0, 90);
  }
}

void sound(int beep) {
  switch (beep) {
    case cofbot::kBeepDone: return beeps(2, 1800, 350);
    case cofbot::kBeepFault: return beeps(3, 500, 400);
    case cofbot::kBeepNear: return beeps(1, 1500, 90);
    case cofbot::kBeepReached: return beeps(1, 2200, 800);
    case cofbot::kBeepAsk: return beeps(2, 1200, 130);
    default: return;
  }
}

void driveValve(int32_t open) {
  if (open != valveWas) {
    valveWas = open;
    valveMoved = millis();
  }
  const bool drive = kit.milk && millis() - valveMoved < kValveHoldMs;
  if (drive) writeServo(kChServo[3], valveWas ? kValveOpenUs : kValveClosedUs);
  else ledcWrite(kChServo[3], 0);
}

// One to four slow, deep beeps name the drink. Nothing else sounds like this.
void announce(cofbot::Drink d) { beeps(d + 1, 900, 250); }

cofbot::Settings nextBrew() {
  cofbot::Settings s = cofbot::drinkSettings(chosen, kit.milk, kit.whisk);
  s.use_grinder = kit.grinder && (chosen == cofbot::kPourOver || chosen == cofbot::kCerealLatte);
  return s;
}

void loadKit() {
  kit = {flash.getBool("grinder", false), flash.getBool("milk", false), flash.getBool("whisk", false)};
  networkSetKit(kit);
}

void saveKit() {
  flash.putBool("grinder", kit.grinder);
  flash.putBool("milk", kit.milk);
  flash.putBool("whisk", kit.whisk);
}

void apply() {
  if (!benching()) benchMs = 0;
  const cofbot::Outputs& o = benchMs != 0 ? bench : out;
  writeServo(kChServo[0], o.servo_left_us);
  writeServo(kChServo[1], o.servo_right_us);
  writeServo(kChServo[2], o.shutter_open ? kShutterOpenUs : kShutterClosedUs);
  writeDuty(kChPump, o.pump);
  writeDuty(kChFwd, o.grinder > 0 ? o.grinder : 0);
  writeDuty(kChRev, o.grinder < 0 ? -o.grinder : 0);
  writeDuty(kChWhisk, o.whisk);
  driveValve(o.valve_open);
  sound(o.beep);
  bench.beep = 0;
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
  attach(kServoValve, kChServo[3], kServoHz, kServoBits);
  attach(kWhisk, kChWhisk, kPumpHz, kMotorBits);
  attach(kPump, kChPump, kPumpHz, kMotorBits);
  attach(kGrindFwd, kChFwd, kMotorHz, kMotorBits);
  attach(kGrindRev, kChRev, kMotorHz, kMotorBits);
  setToneChannel(kChTone);
  loadKit();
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
  events.web_next = networkTakeNext();
  events.state = out.state;
  events.waiting = out.waiting;
  int drink = 0;
  if (networkTakeChoice(drink) && idle()) {
    chosen = static_cast<cofbot::Drink>(drink);
    chosenAt = millis();
    announce(chosen);
  }
  if (events.web_stop || millis() - chosenAt > kChoiceLifeMs) chosen = cofbot::kPourOver;
  if (idle() && networkTakeKit(kit)) {
    saveKit();
    valveWas = -1;
  }
  const cofbot::PanelOut panelOut = panel.update(events);
  bool start = panelOut.start;
  if (start) {
    // A remote start is always plain coffee: milk must never sit waiting.
    if (panelOut.remote) remote.use_grinder = kit.grinder;
    start = machine.configure(panelOut.remote ? remote : nextBrew());
    started = panelOut.remote ? cofbot::kPourOver : chosen;
    if (start) announce(started);
    chosen = cofbot::kPourOver;
  }
  cofbot::Inputs in = gather();
  in.start = start;
  in.stop = panelOut.stop;
  in.next = panelOut.next;
  const int32_t before = out.state;
  out = machine.step(in);
  if (before == cofbot::kCheck && out.state == cofbot::kFault) {  // refused at the start: keep the choice
    chosen = started;
    chosenAt = millis();
  }
  apply();
  networkPublish(out, panelOut.armed, chosen);
}
