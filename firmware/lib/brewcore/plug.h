// Dead-man lease for the kettle's smart plug.
//
// The plug is only ever told "on, and switch yourself off in kLeaseSeconds".
// While heat is wanted the lease is renewed early. If this controller crashes,
// loses Wi-Fi or loses power, no renewal arrives and the plug opens by itself.
#pragma once
#include <cstdint>

namespace cofbot {

class PlugLease {
 public:
  enum Action : int { kNothing = 0, kSendOn = 1, kSendOff = 2 };
  static constexpr uint32_t kLeaseSeconds = 15;
  static constexpr uint32_t kRenewMs = 5000;
  static constexpr uint32_t kOffRepeatMs = 2000;
  static constexpr int kOffRepeats = 3;

  // `reported_on` is the plug's own status, so a plug switched on by hand or by a
  // power cut is turned off again rather than ignored.
  Action update(uint32_t now, bool want, bool reported_on) {
    if (want) {
      off_left_ = kOffRepeats;
      if (!on_ || now - last_ >= kRenewMs) {
        on_ = true;
        last_ = now;
        return kSendOn;
      }
      return kNothing;
    }
    const bool more = off_left_ > 0 || reported_on;  // repeat: one packet may be lost
    if (more && (on_ || now - last_ >= kOffRepeatMs)) {
      on_ = false;
      last_ = now;
      if (off_left_ > 0) --off_left_;
      return kSendOff;
    }
    return kNothing;
  }

 private:
  bool on_ = false;
  int off_left_ = kOffRepeats;  // also sends "off" at boot
  uint32_t last_ = 0;
};

}  // namespace cofbot
