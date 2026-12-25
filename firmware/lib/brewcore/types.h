// Plain data shared by the controller, the ESP32 shell and the simulator.
#pragma once
#include <cstdint>

namespace cofbot {

enum State : int32_t { kIdle, kCheck, kHeat, kGrind, kTemper, kPour, kWait, kDrain, kDone, kFault };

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
  kCupFull         // the last brew's cup was never lifted off
};

struct Settings {
  float dose_g;       // target dose
  float ratio;        // g water per g coffee
  float temp_c;       // loop temperature to start brewing
  float cup_limit_g;  // most beverage the cup can take
  int32_t use_grinder;
};

struct Inputs {
  uint32_t ms;
  float bed_g;  // dripper scale, absolute
  float cup_g;  // cup scale, absolute
  float water_c;
  float plug_w;
  float grind_a;
  int32_t bed_ok, cup_ok, water_ok, plug_ok, plug_on, lid_closed;
  int32_t start, stop;  // edge events
};

struct Outputs {
  float servo_left_us, servo_right_us;
  float pump;     // 0..1
  float grinder;  // -1..1
  int32_t shutter_open, heat, beep;
  int32_t state, fault, slow_drain;
  float poured_g, target_g, dose_g, flow_gps, nozzle_x, nozzle_y;
};

}  // namespace cofbot
