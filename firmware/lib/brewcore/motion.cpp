#include "motion.h"

#include <cmath>

#include "config.gen.h"

namespace cofbot {
namespace {

constexpr float kPi = 3.14159265f;

float wrap(float a) {
  while (a > kPi) a -= 2 * kPi;
  while (a < -kPi) a += 2 * kPi;
  return a;
}

bool solveSide(Point p, float pivot_x, float side, float center, float& us) {
  const float dx = p.x - pivot_x, dy = p.y - kServoY;
  const float reach = std::sqrt(dx * dx + dy * dy);
  if (reach < 1e-3f) return false;
  const float c = (kProximal * kProximal + reach * reach - kDistal * kDistal) / (2 * kProximal * reach);
  if (!(c >= -1.0f && c <= 1.0f)) return false;  // also rejects NaN
  const float angle = std::atan2(dy, dx) + side * std::acos(c);
  // The servos hang shaft-down, so a longer pulse turns them clockwise from above.
  us = 1500.0f + kServoDirection * wrap(angle - center) * kUsPerRad;
  return us >= kServoUsMin && us <= kServoUsMax;
}

}  // namespace

ServoPair solveArm(Point p) {
  ServoPair out{1500.0f, 1500.0f, false};
  float l = 0, r = 0;
  if (solveSide(p, -kServoSpacing / 2, -1.0f, kCenterLeft, l) && solveSide(p, kServoSpacing / 2, 1.0f, kCenterRight, r)) {
    out = {l, r, true};
  }
  return out;
}

Point spiralPoint(float phase, float radius) {
  constexpr float kTurns = 3.0f;
  const float p = phase - std::floor(phase);
  const float r = radius * std::sqrt(p < 0.5f ? 2 * p : 2 * (1 - p));
  const float a = 2 * kPi * kTurns * phase;
  return {r * std::cos(a), r * std::sin(a)};
}

Point stepToward(Point from, Point to, float max_step) {
  const float dx = to.x - from.x, dy = to.y - from.y;
  const float d = std::sqrt(dx * dx + dy * dy);
  if (d <= max_step) return to;
  return {from.x + dx / d * max_step, from.y + dy / d * max_step};
}

}  // namespace cofbot
