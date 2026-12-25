// Five-bar inverse kinematics and pour paths.
#pragma once

namespace cofbot {

struct Point {
  float x, y;
};
struct ServoPair {
  float left_us, right_us;
  bool ok;
};

ServoPair solveArm(Point p);
Point spiralPoint(float phase, float radius);
Point stepToward(Point from, Point to, float max_step);

}  // namespace cofbot
