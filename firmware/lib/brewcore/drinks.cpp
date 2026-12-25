// Iced drinks: recipes, guided adding, whisk and milk valve.
#include <algorithm>
#include <cmath>

#include "config.gen.h"
#include "machine.h"

namespace cofbot {
namespace {

constexpr float kNearGrams = 20.0f;        // warn this close to the target
constexpr float kWhiskPower = 0.6f;        // 5 V supply, 3 V motor
constexpr float kValveLeadSeconds = 0.9f;  // milk still in the tube plus servo travel
constexpr float kNoMilkSeconds = 12.0f;
constexpr float kSettleSeconds = 4.0f;
constexpr float kLeakGrams = 10.0f;
constexpr float kAskLimitSeconds = 600.0f;
constexpr float kJarPresentGrams = 60.0f;
constexpr float kLidGrams = 40.0f;         // the whisk lid weighs well over this
constexpr float kWaterTestDose = 15.0f;    // stands in for coffee: 240 g of water

}  // namespace

Settings drinkSettings(Drink d, bool auto_milk, bool auto_whisk) {
  Settings s = defaultSettings();
  s.drink = d;
  s.auto_milk = auto_milk;
  s.auto_whisk = auto_whisk;
  if (d == kCerealLatte) {
    s.dose_g = kLatteDose;
    s.ratio = kLatteWater / kLatteDose;
    s.temp_c = std::min(kLatteTemp, kTargetTemp);
    s.cup_limit_g = 140;
    s.ice_g = kLatteIce;
    s.milk_g = kLatteMilk;
  } else if (d == kMatchaLatte) {
    s.shot_g = kMatchaWater;
    s.temp_c = kMatchaTemp;
    s.cup_limit_g = 90;
    s.ice_g = kMatchaIce;
    s.milk_g = kMatchaMilk;
    s.use_grinder = 0;
  } else if (d == kWaterTest) {
    s.dose_g = kWaterTestDose;
    s.use_grinder = 0;
  }
  return s;
}

// Stop and wait for a person. Everything hot, moving or flowing is off.
void Machine::ask(Prompt p, State then) {
  prompt_ = p;
  after_ask_ = then;
  enter(kAsk);
  out_.beep = kBeepAsk;
}

void Machine::waitForPress(const Inputs& in) {
  if (inState() > kAskLimitSeconds) return fail(kTimeout);
  if (!in.next) return;
  const bool jar_back = in.cup_g > kJarPresentGrams;
  const bool lid_still_on = prompt_ == kLiftLid && in.cup_g > lidded_cup_ - kLidGrams;
  const bool dripper_wrong = prompt_ == kFitDripper && !checkDripper(in);
  if ((!jar_back && prompt_ != kAddColdWater) || lid_still_on || dripper_wrong) {  // not ready yet: say so and keep waiting
    out_.beep = kBeepAsk;
    return;
  }
  prompt_ = kNoPrompt;
  tare(in);
  if (after_ask_ == kHeat) return startHeating(in);
  beginAdding();
  enter(after_ask_);
}

void Machine::beginAdding() {
  add_base_ = cup_;
  add_still_ = now_;
  last_add_ = 0;
  near_beeped_ = reached_ = false;
}

// Beeps a person towards a target weight. True once it has been reached.
// Pressing says "that is enough", so an early press never ruins a drink.
bool Machine::guidedAdd(const Inputs& in, float target) {
  const float left = target - (cup_ - add_base_);
  out_.remaining_g = std::max(left, 0.0f);
  if (reached_) return elapsedSince(reached_at_) > 2.0f;  // let the last cube settle
  if (left <= 0 || in.next) {
    reached_ = true;
    reached_at_ = now_;
    out_.beep = kBeepReached;
  } else if (left < kNearGrams && !near_beeped_) {
    near_beeped_ = true;
    out_.beep = kBeepNear;
  }
  if (inState() > kAskLimitSeconds) fail(kTimeout);
  return false;
}

void Machine::ice(const Inputs& in) {
  prompt_ = kAddIce;
  if (!guidedAdd(in, cfg_.ice_g)) return;
  prompt_ = kNoPrompt;
  if (cfg_.drink == kMatchaLatte) return enter(kDone);  // ice goes in last, on cold milk
  cup_used_ = true;  // a restart must not add ice twice
  tare(in);
  ask(kFitDripper, kHeat);
}

void Machine::whisk() {
  const float t = inState();
  if (t > kMatchaWhiskSeconds + 1.0f) return ask(kLiftLid, kMilk);  // 1 s to spin down
  // Ramp up so the liquid starts turning before it can be thrown about.
  if (t < kMatchaWhiskSeconds) out_.whisk = kWhiskPower * std::min(0.35f + t * 0.25f, 1.0f);
}

void Machine::milk(const Inputs& in) {
  if (!cfg_.auto_milk) {
    prompt_ = kAddMilk;
    if (guidedAdd(in, cfg_.milk_g)) afterMilk();
    return;
  }
  const float added = cup_ - add_base_;
  out_.remaining_g = std::max(cfg_.milk_g - added, 0.0f);
  if (!reached_) {
    if (added + drip_.gps() * kValveLeadSeconds >= cfg_.milk_g) {
      reached_ = true;
      reached_at_ = now_;
      return;
    }
    out_.valve_open = 1;
    if (added > last_add_ + 1.0f) {
      last_add_ = added;
      add_still_ = now_;
    }
    if (elapsedSince(add_still_) > kNoMilkSeconds) fail(kNoMilk);
    return;
  }
  if (elapsedSince(reached_at_) < kSettleSeconds) {
    closed_at_g_ = cup_;
    return;
  }
  // Still rising, or well past the target: the valve did not close.
  if (cup_ > closed_at_g_ + kLeakGrams || added > cfg_.milk_g + kLeakGrams) return fail(kValveLeak);
  if (elapsedSince(reached_at_) > 2 * kSettleSeconds) afterMilk();  // watched for a drip: none
}

void Machine::afterMilk() {
  prompt_ = kNoPrompt;
  if (cfg_.drink == kCerealLatte) return enter(kDone);
  beginAdding();
  enter(kIce);
}

// Hot part finished: go on to whisking or milk, or finish.
void Machine::afterBrew() {
  if (cfg_.drink == kPourOver || cfg_.drink == kWaterTest) return enter(kDone);
  lidded_cup_ = cup_;
  beginAdding();
  if (cfg_.drink == kCerealLatte) return enter(kMilk);
  if (cfg_.auto_whisk) return enter(kWhisk);
  ask(kWhiskByHand, kMilk);
}

bool Machine::waitingForPerson() const {
  return state_ == kAsk || state_ == kIce || (state_ == kMilk && !cfg_.auto_milk);
}

// The whisk lid carries a fixed funnel; otherwise the empty dripper is the funnel.
Point Machine::aim() const {
  if (cfg_.drink != kMatchaLatte) return spiralPoint(phase_, 22.0f);  // 22 mm keeps the jet off the paper wall
  return cfg_.auto_whisk ? Point{kFunnelX, kFunnelY} : Point{0, 0};
}

float Machine::pourGoal() const {
  if (cfg_.drink == kMatchaLatte) return cfg_.shot_g;
  const float water = dose_ * cfg_.ratio, bloom = dose_ * kBloomRatio;
  return stage_ == 0 ? bloom : bloom + (water - bloom) * stage_ / pulses();
}

int Machine::pulses() const {
  if (cfg_.drink == kMatchaLatte) return 0;
  return cfg_.drink == kCerealLatte ? kLattePulses : kPulses;
}

}  // namespace cofbot
