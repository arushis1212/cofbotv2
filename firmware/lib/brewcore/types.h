// Plain data shared by the controller, the ESP32 shell and the simulator.
#pragma once
#include <cstdint>

namespace cofbot {

enum Drink : int32_t { kPourOver, kCerealLatte, kMatchaLatte, kWaterTest };  // kWaterTest: a full run, no coffee

enum State : int32_t {
  kIdle, kCheck, kHeat, kGrind, kTemper, kPour, kWait, kDrain, kDone, kFault,
  kAsk,    // waiting for the person: do what `prompt` says, then press
  kIce,    // person adds ice until the target weight
  kWhisk,
  kMilk    // valve or person adds milk until the target weight
};

enum Fault : int32_t {
  kNone,
  kScaleFault,     // a load cell stopped answering
  kNoDripper,      // dripper missing, or old grounds left in it
  kNoCup,          // no cup on the platform at the start
  kCupMoved,       // cup or dripper lifted mid-brew
  kTempFault,      // probe disconnected or implausible
  kPlugOffline,    // smart plug unreachable
  kKettleOff,      // plug is on but the kettle draws no power
  kNoHeat,         // power flows but the loop is not warming
  kOverTemp,       // water hotter than it can legitimately be
  kGrinderJam,
  kBeansEmpty,
  kLidOpen,        // grinder lid switch open
  kNoFlow,         // kettle empty, blocked tube or air lock
  kOverflow,       // more water than planned reached the scales
  kTimeout,
  kStopped,        // user pressed stop
  kCupFull,        // the last brew's cup was never lifted off
  kNoMilk,         // valve open but nothing arrives
  kValveLeak,      // valve closed but milk keeps arriving
  kWrongSetup      // dripper on when it must be off
};

enum Prompt : int32_t {
  kNoPrompt,
  kAddIce,
  kFitDripper,     // filter and dripper on, then press
  kAddColdWater,   // kettle is too hot for matcha: top it up, then press
  kWhiskByHand,    // take the jar, whisk 20 s, put it back, press
  kLiftLid,        // take the whisk lid off, put the jar back, press
  kAddMilk,        // pour until the long beep
  kWashUp          // ready; milk back in the fridge, wash bottle and tube
};

enum Beep : int32_t { kSilent, kBeepDone, kBeepFault, kBeepNear, kBeepReached, kBeepAsk };

struct Settings {
  float dose_g;       // target dose
  float ratio;        // g water per g coffee
  float temp_c;       // loop temperature to start brewing
  float cup_limit_g;  // most hot liquid the cup can take
  int32_t use_grinder;
  int32_t drink;       // Drink
  float shot_g;        // matcha: hot water
  float ice_g, milk_g;
  int32_t auto_milk;   // milk bracket fitted
  int32_t auto_whisk;  // whisk lid fitted
};

struct Inputs {
  uint32_t ms;
  float bed_g;  // dripper scale, absolute
  float cup_g;  // cup scale, absolute
  float water_c;
  float plug_w;
  float grind_a;
  int32_t bed_ok, cup_ok, water_ok, plug_ok, plug_on, lid_closed;
  int32_t start, stop, next;  // edge events
};

struct Outputs {
  float servo_left_us, servo_right_us;
  float pump;     // 0..1
  float grinder;  // -1..1
  float whisk;    // 0..1 of the 5 V supply
  int32_t shutter_open, valve_open, heat, beep;
  int32_t state, fault, slow_drain, prompt;
  int32_t waiting;  // a person is busy: a press means "go on", not "stop"
  float poured_g, target_g, dose_g, flow_gps, nozzle_x, nozzle_y;
  float remaining_g;  // for guided adding
};

}  // namespace cofbot
