// C interface used by the Python test bench.
#include "machine.h"
#include "plug.h"

extern "C" {
void* cofbot_new(const cofbot::Settings* s) { return s ? new cofbot::Machine(*s) : new cofbot::Machine(); }
void cofbot_free(void* m) { delete static_cast<cofbot::Machine*>(m); }
void cofbot_step(void* m, const cofbot::Inputs* in, cofbot::Outputs* out) { *out = static_cast<cofbot::Machine*>(m)->step(*in); }
int cofbot_configure(void* m, const cofbot::Settings* s) { return static_cast<cofbot::Machine*>(m)->configure(*s); }
int cofbot_solve(float x, float y, float* l, float* r) {
  const cofbot::ServoPair s = cofbot::solveArm({x, y});
  *l = s.left_us;
  *r = s.right_us;
  return s.ok;
}
int cofbot_valid(const cofbot::Settings* s) { return cofbot::validSettings(*s); }
void cofbot_drink(int drink, int auto_milk, int auto_whisk, cofbot::Settings* out) {
  *out = cofbot::drinkSettings(static_cast<cofbot::Drink>(drink), auto_milk != 0, auto_whisk != 0);
}
void* cofbot_plug_new() { return new cofbot::PlugLease(); }
void cofbot_plug_free(void* p) { delete static_cast<cofbot::PlugLease*>(p); }
int cofbot_plug_update(void* p, uint32_t ms, int want, int reported_on) {
  return static_cast<cofbot::PlugLease*>(p)->update(ms, want != 0, reported_on != 0);
}
void* cofbot_panel_new() { return new cofbot::Panel(); }
void cofbot_panel_free(void* p) { delete static_cast<cofbot::Panel*>(p); }
void cofbot_panel_update(void* p, const cofbot::PanelIn* in, cofbot::PanelOut* out) { *out = static_cast<cofbot::Panel*>(p)->update(*in); }
}
