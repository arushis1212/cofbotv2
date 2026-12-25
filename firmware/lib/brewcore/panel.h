// Turns the physical button and web requests into start/stop events.
//
//  * Any press while running stops at once, on the press, not the release.
//  * Short press when ready: start. Hold 2 s when ready: allow ONE remote start.
//  * When a person is busy with ice, milk or the jar, a short press means "done,
//    go on" and a 2 s hold cancels. The robot itself is not moving or pouring then.
//  * Any stop, and any fault, cancels that permission.
//  * Only the physical button can clear a fault: someone has to look.
#pragma once
#include <cstdint>

#include "types.h"

namespace cofbot {

struct PanelIn {
  uint32_t ms;
  int32_t button, web_start, web_stop, web_next;
  int32_t state;    // State
  int32_t waiting;  // Outputs::waiting
};
struct PanelOut {
  int32_t start, stop, remote, armed, next;
};

class Panel {
 public:
  static constexpr uint32_t kDebounceMs = 40, kHoldMs = 2000, kArmLifeMs = 12UL * 3600 * 1000;

  PanelOut update(const PanelIn& in) {
    PanelOut out{};
    const bool ready = in.state == kIdle || in.state == kDone;
    const bool waiting = in.waiting;
    const bool pressed = in.button && !was_down_, released = !in.button && was_down_;
    was_down_ = in.button;
    if (pressed) {
      down_since_ = in.ms;
      used_ = !ready && !waiting;  // this press stops or clears; it must not also start
      if (used_) out.stop = 1;
    }
    if (in.button && !used_ && ready && in.ms - down_since_ >= kHoldMs) {
      armed_ = used_ = true;
      armed_at_ = in.ms;
    }
    if (in.button && !used_ && waiting && in.ms - down_since_ >= kHoldMs) {
      used_ = true;
      out.stop = 1;
    }
    if (waiting && !out.stop && (in.web_next || (released && !used_ && in.ms - down_since_ >= kDebounceMs))) out.next = 1;
    if (released && !used_ && ready && in.ms - down_since_ >= kDebounceMs) out.start = 1;
    if (in.web_stop) {
      armed_ = false;
      if (in.state != kFault) out.stop = 1;
    }
    if (out.stop || in.state == kFault || in.ms - armed_at_ >= kArmLifeMs) armed_ = false;
    if (in.web_start && armed_ && ready && !out.start && !out.stop) out.start = out.remote = 1;
    if (out.stop) out.start = out.remote = out.next = 0;
    if (out.start) armed_ = false;
    out.armed = armed_;
    return out;
  }

 private:
  bool was_down_ = false, used_ = false, armed_ = false;
  uint32_t down_since_ = 0, armed_at_ = 0;
};

}  // namespace cofbot
