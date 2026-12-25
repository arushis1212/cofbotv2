#include "flow.h"

#include <algorithm>

namespace cofbot {

void FlowMeter::reset() {
  count_ = head_ = 0;
  slope_ = 0;
}

void FlowMeter::add(uint32_t ms, float grams) {
  if (count_ > 0 && ms - t_[(head_ + kSize - 1) % kSize] < 100) return;
  t_[head_] = ms;
  g_[head_] = grams;
  head_ = (head_ + 1) % kSize;
  count_ = std::min(count_ + 1, kSize);
  if (count_ < 4) return;
  float mt = 0, mg = 0, num = 0, den = 0;
  for (int i = 0; i < count_; ++i) {
    mt += -static_cast<float>(ms - t_[i]) / 1000.0f / count_;
    mg += g_[i] / count_;
  }
  for (int i = 0; i < count_; ++i) {
    const float dt = -static_cast<float>(ms - t_[i]) / 1000.0f - mt;
    num += dt * (g_[i] - mg);
    den += dt * dt;
  }
  slope_ = den > 0 ? num / den : 0;
}

float PumpControl::update(float dt, float target_gps, float measured_gps) {
  constexpr float kKickSeconds = 0.25f, kSettleSeconds = 2.0f, kGain = 0.03f;
  constexpr float kMin = 0.28f, kMax = 0.95f;
  ms_on_ += dt;
  if (ms_on_ < kKickSeconds) return 0.9f;  // break static friction
  if (ms_on_ > kSettleSeconds) {           // wait until the slope window holds real flow
    trim_ = std::clamp(trim_ + kGain * (target_gps - measured_gps) * dt, kMin, kMax);
  }
  return trim_;
}

}  // namespace cofbot
