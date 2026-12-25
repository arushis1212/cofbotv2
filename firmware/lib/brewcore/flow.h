// Weight-based flow estimate and pump control.
#pragma once
#include <cstdint>

namespace cofbot {

// Least-squares slope of the last ~1.6 s of total weight.
class FlowMeter {
 public:
  void reset();
  void add(uint32_t ms, float grams);
  float gps() const { return slope_; }

 private:
  static constexpr int kSize = 16;
  uint32_t t_[kSize] = {};
  float g_[kSize] = {};
  int count_ = 0, head_ = 0;
  float slope_ = 0;
};

// Feed-forward plus integral control of pump duty.
class PumpControl {
 public:
  void reset() { ms_on_ = 0; }
  float update(float dt, float target_gps, float measured_gps);

 private:
  float trim_ = 0.52f;  // learned duty, kept between pulses
  float ms_on_ = 0;
};

}  // namespace cofbot
