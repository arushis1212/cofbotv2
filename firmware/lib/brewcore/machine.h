// The brew state machine. Pure logic: no clocks, pins or network calls, so the
// exact same code runs on the ESP32 and against the simulated plant.
#pragma once
#include "flow.h"
#include "motion.h"
#include "panel.h"
#include "types.h"

namespace cofbot {

Settings defaultSettings();  // plain pour-over
Settings drinkSettings(Drink d, bool auto_milk, bool auto_whisk);
bool validSettings(const Settings& s);

class Machine {
 public:
  explicit Machine(const Settings& s = defaultSettings());
  Outputs step(const Inputs& in);
  bool configure(const Settings& s);  // only between brews; false if refused

 private:
  void enter(State s);
  void fail(Fault f);
  bool guard(const Inputs& in);
  void check(const Inputs& in);
  bool checkDripper(const Inputs& in);
  void startHeating(const Inputs& in);
  // Iced drinks (drinks.cpp)
  void ask(Prompt p, State then);
  void waitForPress(const Inputs& in);
  void beginAdding();
  bool guidedAdd(const Inputs& in, float target);
  bool waitingForPerson() const;
  void ice(const Inputs& in);
  void whisk();
  void milk(const Inputs& in);
  void afterMilk();
  void afterBrew();
  Point aim() const;
  float pourGoal() const;
  int pulses() const;
  void heat(const Inputs& in);
  void grind(const Inputs& in);
  void temper(const Inputs& in);
  void pour(float dt);
  void wait();
  void drain();
  void recirculate();
  void regulate(const Inputs& in, float dt);
  void moveArm(float dt, Point target);
  void tare(const Inputs& in);
  float poured() const { return total_ - tare_total_; }
  float bedWater() const { return bed_ - tare_bed_; }
  float elapsedSince(uint32_t t) const { return (now_ - t) / 1000.0f; }
  float inState() const { return elapsedSince(entered_); }

  Settings cfg_;
  State state_ = kIdle;
  Fault fault_ = kNone;
  Prompt prompt_ = kNoPrompt;
  State after_ask_ = kIdle;
  Outputs out_{};
  FlowMeter flow_, drip_;
  PumpControl pump_;
  Point nozzle_{0, 0}, goal_{0, 0};
  uint32_t now_ = 0, entered_ = 0, started_ = 0, heat_on_ = 0, ready_since_ = 0;
  uint32_t jam_since_ = 0, reverse_until_ = 0, low_flow_since_ = 0, bloom_start_ = 0, still_since_ = 0, dwell_start_ = 0, burst_start_ = 0, flush_start_ = 0;
  float bed_ = 0, cup_ = 0, total_ = 0, tare_bed_ = 0, tare_cup_ = 0, tare_total_ = 0;
  float dose_ = 0, last_grind_ = 0, heat_start_c_ = 0, water_c_ = 0, rate_c_ = 0, phase_ = 0, circulating_ms_ = 0;
  int stage_ = 0, jams_ = 0;
  bool heating_ = false, first_ = true, slow_drain_ = false, finishing_ = false, flushing_ = false;
  bool cup_used_ = false, was_recirculating_ = false, recirculating_ = false;
  bool heated_ = false, near_beeped_ = false, reached_ = false;
  float recirc_base_ = 0, lidded_cup_ = 0, add_base_ = 0, closed_at_g_ = 0, last_add_ = 0;
  uint32_t reached_at_ = 0, add_still_ = 0;
};

}  // namespace cofbot

// C interface used by the Python test bench.
extern "C" {
void* cofbot_new(const cofbot::Settings* s);
void cofbot_free(void* m);
void cofbot_step(void* m, const cofbot::Inputs* in, cofbot::Outputs* out);
int cofbot_solve(float x, float y, float* left_us, float* right_us);
void* cofbot_plug_new();
void cofbot_plug_free(void* p);
int cofbot_plug_update(void* p, uint32_t ms, int want, int reported_on);
void* cofbot_panel_new();
void cofbot_panel_free(void* p);
void cofbot_panel_update(void* p, const cofbot::PanelIn* in, cofbot::PanelOut* out);
int cofbot_configure(void* m, const cofbot::Settings* s);
int cofbot_valid(const cofbot::Settings* s);
void cofbot_drink(int drink, int auto_milk, int auto_whisk, cofbot::Settings* out);
}
