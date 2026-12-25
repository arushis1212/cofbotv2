// Turns the physical button and web requests into start/stop events.
//
//  * Any press while running stops at once, on the press, not the release.
//  * Short press when ready: start. Hold 2 s when ready: allow ONE remote start.
//  * Any stop, and any fault, cancels that permission.
//  * Only the physical button can clear a fault: someone has to look.
#pragma once
#include <cstdint>

#include "types.h"

namespace cofbot {

struct PanelIn {
  uint32_t ms;
  int32_t button, web_start, web_stop;
  int32_t state;  // State
};
struct PanelOut {
  int32_t start, stop, remote, armed;
};

class Panel {
 public:
  static constexpr uint32_t kDebounceMs = 40, kHoldMs = 2000, kArmLifeMs = 12UL * 3600 * 1000;

  PanelOut update(const PanelIn& in) {
    PanelOut out{};
    const bool ready = in.state == kIdle || in.state == kDone;
    const bool pressed = in.button && !was_down_, released = !in.button && was_down_;
    was_down_ = in.button;
    if (pressed) {
      down_since_ = in.ms;
      used_ = !ready;  // this press stops or clears; it must not also start
      if (!ready) out.stop = 1;
    }
    if (in.button && !used_ && ready && in.ms - down_since_ >= kHoldMs) {
      armed_ = used_ = true;
      armed_at_ = in.ms;
    }
    if (released && !used_ && ready && in.ms - down_since_ >= kDebounceMs) out.start = 1;
    if (in.web_stop) {
      armed_ = false;
      if (in.state != kFault) out.stop = 1;
    }
    if (out.stop || in.state == kFault || in.ms - armed_at_ >= kArmLifeMs) armed_ = false;
    if (in.web_start && armed_ && ready && !out.start && !out.stop) out.start = out.remote = 1;
    if (out.stop) out.start = out.remote = 0;
    if (out.start) armed_ = false;
    out.armed = armed_;
    return out;
  }

 private:
  bool was_down_ = false, used_ = false, armed_ = false;
  uint32_t down_since_ = 0, armed_at_ = 0;
};

}  // namespace cofbot
