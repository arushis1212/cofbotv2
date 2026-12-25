#include "machine.h"

#include <algorithm>
#include <cmath>

#include "config.gen.h"

namespace cofbot {
namespace {

const Point kPark{kPurgeX, kPurgeY};
constexpr float kArmSpeed = 90.0f;           // mm/s
constexpr float kArrivedMm = 3.0f;
constexpr float kSpiralSeconds = 6.0f;
constexpr float kRecircDuty = 0.55f;
constexpr float kPourLeadSeconds = 0.55f;    // water still arriving after pump-off
constexpr float kFlushSeconds = 5.0f;
constexpr float kDripSeconds = 1.5f;         // pump off, nozzle still over the bed
constexpr float kGrindLeadGrams = 0.35f;     // grounds still falling after stop
constexpr float kDripperTolerance = 25.0f;
constexpr float kMinCup = 60.0f, kMaxCup = 500.0f;  // an empty server passes, a full mug does not
constexpr float kMaxJarWithLid = 620.0f;
constexpr float kEmptyFork = 40.0f;          // whisk-lid drinks run without the dripper
constexpr float kTooHotC = 3.0f;             // over target: ask for cold water
constexpr float kLeastDose = 0.6f, kMostDose = 1.3f;  // pre-ground coffee, as a share of the recipe
constexpr float kRemovedGrams = 40.0f;
constexpr float kMisplacedGrams = 15.0f;     // recirculating water must not reach the scales
constexpr float kHeatLimitSeconds = 720.0f;
constexpr float kJamAmps = 4.7f;             // just under the 5 A supply limit
constexpr int kMaxJams = 4;
constexpr float kMinTemp = 1.0f, kMaxTemp = 108.0f;

bool elapsed(uint32_t now, uint32_t since, float seconds) { return now - since >= static_cast<uint32_t>(seconds * 1000); }

}  // namespace

Settings defaultSettings() { return {kDose, kRatio, kTargetTemp, 330.0f, 1, kPourOver, 0, 0, 0, 0, 0}; }

bool validSettings(const Settings& s) {
  // Written so that NaN fails every comparison.
  const bool cold_ok = s.ice_g >= 0 && s.ice_g <= 200 && s.milk_g >= 0 && s.milk_g <= 200;
  if (s.drink == kMatchaLatte) {
    return cold_ok && s.shot_g >= 30 && s.shot_g <= 100 && s.temp_c >= 70 && s.temp_c <= 90 && s.cup_limit_g >= s.shot_g && s.cup_limit_g <= 130;
  }
  if (s.drink == kCerealLatte) {
    return cold_ok && s.dose_g >= 12 && s.dose_g <= 22 && s.ratio >= 6 && s.ratio <= 9 && s.temp_c >= 80 && s.temp_c <= kTargetTemp + 1.0f &&
           s.cup_limit_g >= 100 && s.cup_limit_g <= 180;
  }
  return (s.drink == kPourOver || s.drink == kWaterTest) && s.dose_g >= 8 && s.dose_g <= 25 && s.ratio >= 10 && s.ratio <= 20 && s.temp_c >= 80 && s.temp_c <= kTargetTemp + 1.0f &&
         s.cup_limit_g >= 100 && s.cup_limit_g <= 600 && s.dose_g * (s.ratio - 2.0f) <= s.cup_limit_g;
}

Machine::Machine(const Settings& s) : cfg_(validSettings(s) ? s : defaultSettings()), nozzle_(kPark), goal_(kPark) {}

bool Machine::configure(const Settings& s) {
  if ((state_ != kIdle && state_ != kDone) || !validSettings(s)) return false;
  cfg_ = s;
  return true;
}

void Machine::enter(State s) {
  state_ = s;
  entered_ = now_;
  if (s == kDone) {
    out_.beep = kBeepDone;
    prompt_ = cfg_.drink == kCerealLatte || cfg_.drink == kMatchaLatte ? kWashUp : kNoPrompt;
  }
  if (s == kFault) out_.beep = kBeepFault;
  if (s == kIce || (s == kMilk && !cfg_.auto_milk)) out_.beep = kBeepAsk;
}

void Machine::fail(Fault f) {
  fault_ = f;
  enter(kFault);
}

void Machine::tare(const Inputs& in) {
  tare_bed_ = in.bed_g;
  tare_cup_ = in.cup_g;
  tare_total_ = in.bed_g + in.cup_g;
  bed_ = in.bed_g;
  cup_ = in.cup_g;
  total_ = tare_total_;
  flow_.reset();
  drip_.reset();
}

void Machine::moveArm(float dt, Point target) {
  goal_ = target;
  const Point next = stepToward(nozzle_, target, kArmSpeed * dt);
  const ServoPair s = solveArm(next);
  if (!s.ok) return;  // never command an unreachable pose
  nozzle_ = next;
  out_.servo_left_us = s.left_us;
  out_.servo_right_us = s.right_us;
}

// Checks that apply in every active state. Returns true if a fault was raised.
bool Machine::guard(const Inputs& in) {
  if (in.stop) return fail(kStopped), true;
  if (!in.bed_ok || !in.cup_ok || !std::isfinite(in.bed_g) || !std::isfinite(in.cup_g)) return fail(kScaleFault), true;
  if (!in.water_ok || !(in.water_c >= kMinTemp && in.water_c <= kMaxTemp)) return fail(kTempFault), true;
  // A kettle still hot from the last coffee is not a fault until we heat it further.
  const float ceiling = heated_ ? std::min(cfg_.temp_c + 7.0f, kBoilTemp + 1.5f) : kBoilTemp + 1.5f;
  if (in.water_c > ceiling) return fail(kOverTemp), true;
  if (elapsed(now_, started_, cfg_.drink == kPourOver || cfg_.drink == kWaterTest ? 25 * 60 : 45 * 60)) return fail(kTimeout), true;
  // While a person has the jar, or the whisk shakes it, weight means nothing.
  const bool settled = state_ != kCheck && state_ != kAsk && state_ != kWhisk;
  if (settled && (in.cup_g < tare_cup_ - kRemovedGrams || in.bed_g < tare_bed_ - kRemovedGrams)) return fail(kCupMoved), true;
  return false;
}

// Kettle -> pump -> nozzle -> funnel -> kettle. If the arm is not really over the
// funnel, the water lands on a scale and this stops it within a few seconds.
void Machine::recirculate() {
  if (!was_recirculating_) recirc_base_ = total_;
  recirculating_ = true;
  if (total_ > recirc_base_ + kMisplacedGrams) return fail(kOverflow);
  out_.pump = kRecircDuty;
}

// Keeps the kettle near target. The shell turns `heat` into a short lease on the
// smart plug, so silence from this code always ends with the kettle off.
void Machine::regulate(const Inputs& in, float dt) {
  constexpr float kLeadSeconds = 5.0f, kStored = 1.0f, kBand = 1.2f, kOffset = 0.4f;
  constexpr float kFreshSeconds = 3.0f, kFirstFreshSeconds = 12.0f;  // first run: fill the hose and warm the probe
  if (dt > 0) rate_c_ += (std::clamp((in.water_c - water_c_) / dt, -2.0f, 2.0f) - rate_c_) * std::min(dt / 4.0f, 1.0f);
  water_c_ = in.water_c;
  // Look ahead: probe lag shows up as a rate, and a hot element keeps giving
  // about kStored degrees after it is switched off.
  const float on_s = heating_ ? (now_ - burst_start_) / 1000.0f : 0.0f;
  const float ahead = in.water_c + std::max(rate_c_, 0.0f) * kLeadSeconds + kStored * std::min(on_s / 4.0f, 1.0f);
  // The probe sits in the loop, so it only sees the kettle while water moves.
  // With the pump stopped the reading is stale: never heat on it.
  if (out_.pump <= 0) circulating_ms_ = 0;
  circulating_ms_ += dt * 1000;
  if (circulating_ms_ < (heated_ ? kFreshSeconds : kFirstFreshSeconds) * 1000) {
    heating_ = false;
    rate_c_ = 0;
    return;
  }
  const bool want = heating_ ? ahead < cfg_.temp_c + kOffset : ahead < cfg_.temp_c + kOffset - kBand;
  if (want && !heating_) {
    heat_on_ = burst_start_ = now_;
    heat_start_c_ = in.water_c;
  }
  heating_ = want;
  heated_ = heated_ || want;
  out_.heat = want;
  if (!want) return;
  if (!in.plug_ok && elapsed(now_, heat_on_, 8)) return fail(kPlugOffline);
  if (in.plug_ok && in.plug_w < 100 && elapsed(now_, heat_on_, 12)) return fail(kKettleOff);
  if (elapsed(now_, heat_on_, 45)) {
    if (in.water_c - heat_start_c_ < 2.0f) return fail(kNoHeat);
    heat_on_ = now_;
    heat_start_c_ = in.water_c;
  }
}

// Is an empty dripper (plus any pre-ground coffee) on the fork?
bool Machine::checkDripper(const Inputs& in) {
  const bool preground = !cfg_.use_grinder && (cfg_.drink == kPourOver || cfg_.drink == kCerealLatte);
  const float allowed = kDripperTolerance + (preground ? cfg_.dose_g * 1.4f : 0.0f);
  if (in.bed_g < kDripperMass - kDripperTolerance || in.bed_g > kDripperMass + allowed) return false;
  if (cfg_.drink == kWaterTest) dose_ = cfg_.dose_g;
  if (!preground) return true;
  dose_ = in.bed_g - kDripperMass;  // weighed in the dripper
  return cfg_.drink == kPourOver || (dose_ >= cfg_.dose_g * kLeastDose && dose_ <= cfg_.dose_g * kMostDose);
}

void Machine::startHeating(const Inputs& in) {
  tare(in);
  heating_ = false;
  rate_c_ = 0;
  circulating_ms_ = 0;
  water_c_ = in.water_c;
  ready_since_ = now_;
  enter(kHeat);
}

void Machine::check(const Inputs& in) {
  if (inState() < 1.5f) return;
  const bool whisk_lid = cfg_.drink == kMatchaLatte && cfg_.auto_whisk;
  if (in.cup_g < kMinCup || in.cup_g > (whisk_lid ? kMaxJarWithLid : kMaxCup)) return fail(kNoCup);
  if (cup_used_) return fail(kCupFull);
  if (cfg_.drink == kCerealLatte) {  // ice first, then the dripper goes on over it
    if (in.bed_g > kEmptyFork) return fail(kWrongSetup);
    tare(in);
    beginAdding();
    return enter(kIce);
  }
  if (whisk_lid && in.bed_g > kEmptyFork) return fail(kWrongSetup);
  if (!whisk_lid && !checkDripper(in)) return fail(kNoDripper);
  if (cfg_.drink == kPourOver && !cfg_.use_grinder) {
    if (dose_ < cfg_.dose_g * kLeastDose) return fail(kBeansEmpty);
    if (dose_ > cfg_.dose_g * kMostDose) return fail(kNoDripper);  // old grounds, or far too much
  }
  startHeating(in);
}

void Machine::heat(const Inputs& in) {
  if (inState() > kHeatLimitSeconds) return fail(kTimeout);
  recirculate();
  if (state_ == kFault) return;
  const bool too_hot = cfg_.drink == kMatchaLatte && in.water_c > cfg_.temp_c + kTooHotC;
  if (too_hot && inState() > 12) return ask(kAddColdWater, kHeat);  // 12 s: long enough for a true reading
  const bool ready = in.water_c > cfg_.temp_c - 0.6f && !too_hot;
  if (!ready) ready_since_ = now_;
  if (ready && elapsed(now_, ready_since_, 4)) {
    jams_ = 0;
    last_grind_ = 0;
    jam_since_ = still_since_ = now_;
    reverse_until_ = now_;
    tare(in);
    enter(cfg_.use_grinder ? kGrind : kTemper);
  }
}

void Machine::grind(const Inputs& in) {
  out_.shutter_open = 1;
  if (!in.lid_closed) return fail(kLidOpen);
  if (inState() < 0.8f) return;  // let the shutter swing clear
  const float got = bedWater();
  if (got >= cfg_.dose_g - kGrindLeadGrams) {
    dose_ = cfg_.dose_g;
    out_.shutter_open = 1;
    return enter(kTemper);
  }
  if (static_cast<int32_t>(reverse_until_ - now_) > 0) {  // survives clock wrap
    out_.grinder = -0.8f;
    jam_since_ = now_;
    return;
  }
  out_.grinder = 1.0f;
  if (in.grind_a < kJamAmps) jam_since_ = now_;
  if (elapsed(now_, jam_since_, 0.35f)) {
    if (++jams_ > kMaxJams) return fail(kGrinderJam);
    reverse_until_ = now_ + 700;
    return;
  }
  if (got > last_grind_ + 0.25f) {
    last_grind_ = got;
    still_since_ = now_;
  }
  if (elapsed(now_, still_since_, 15)) {  // hopper ran out
    if (got < cfg_.dose_g * 0.6f) return fail(kBeansEmpty);
    dose_ = got;
    return enter(kTemper);
  }
}

void Machine::temper(const Inputs& in) {
  // Wait for the last grounds, weigh the true dose, close the shutter, then
  // flush hot water through the arm so the bloom starts at temperature.
  if (inState() < 1.6f) {
    out_.shutter_open = cfg_.use_grinder;
    return;
  }
  if (inState() < 2.0f) {
    if (cfg_.use_grinder) dose_ = std::max(bed_ - tare_bed_, 1.0f);
    return;
  }
  if (inState() > kHeatLimitSeconds) return fail(kTimeout);
  recirculate();
  if (state_ == kFault) return;
  const bool ready = in.water_c > cfg_.temp_c - 1.0f;
  if (!ready) ready_since_ = now_;
  if (inState() > 7 && ready && elapsed(now_, ready_since_, 3)) {
    tare(in);
    stage_ = 0;
    bloom_start_ = now_;
    enter(kPour);
  }
}

void Machine::pour(float dt) {
  const float goal = pourGoal();
  out_.target_g = goal;
  if (poured() > goal + 15 || cup_ - tare_cup_ > cfg_.cup_limit_g) return fail(kOverflow);
  const Point at = aim();
  const bool arrived = cfg_.drink == kMatchaLatte ? std::hypot(nozzle_.x - at.x, nozzle_.y - at.y) < kArrivedMm
                                                  : std::hypot(nozzle_.x, nozzle_.y) <= kPourRadiusMax;
  if (!arrived) {  // still travelling: keep the pump off
    phase_ = 0;
    pump_.reset();
    flow_.reset();
    low_flow_since_ = now_;
    return;
  }
  phase_ += dt / kSpiralSeconds;
  if (bedWater() > kMaxBedWater) return enter(kWait);
  if (finishing_ || poured() + flow_.gps() * kPourLeadSeconds >= goal) {
    if (!finishing_) dwell_start_ = now_;
    finishing_ = true;
    if (!elapsed(now_, dwell_start_, kDripSeconds)) return;  // let the jet die over the bed
    finishing_ = false;
    ++stage_;
    return enter(stage_ > pulses() ? kDrain : kWait);
  }
  cup_used_ = true;
  out_.pump = pump_.update(dt, kFlow, flow_.gps());
  if (flow_.gps() > 0.6f) low_flow_since_ = now_;
  if (elapsed(now_, low_flow_since_, 7)) return fail(kNoFlow);
}

void Machine::wait() {
  // Before each pour, push the cooled water in the arm tube back to the kettle.
  const float lead = kFlushSeconds + kDripSeconds;
  const float held = bedWater() - 2.0f * dose_;  // water beyond what the grounds soak up
  const bool rested = stage_ > 1 || elapsed(now_, bloom_start_, kBloomSeconds - lead);
  const bool parked = nozzle_.x == kPark.x && nozzle_.y == kPark.y;
  const bool overdue = inState() > 60.0f;
  if (!flushing_) {
    if (!parked || !rested || (held > 45.0f && !overdue)) return;
    slow_drain_ = slow_drain_ || overdue;
    flushing_ = true;
    flush_start_ = now_;
  }
  if (!elapsed(now_, flush_start_, kFlushSeconds)) {
    return recirculate();
  }
  flushing_ = false;
  enter(kPour);
}

void Machine::drain() {
  if (drip_.gps() > 0.25f || inState() < 4) still_since_ = now_;
  if (elapsed(now_, still_since_, 4)) return afterBrew();
  if (inState() > 150) {
    slow_drain_ = true;
    afterBrew();
  }
}

Outputs Machine::step(const Inputs& in) {
  const float dt = first_ ? 0.0f : std::min((in.ms - now_) / 1000.0f, 0.25f);
  now_ = in.ms;
  out_.pump = out_.grinder = out_.whisk = out_.remaining_g = 0;
  out_.shutter_open = out_.valve_open = out_.heat = out_.beep = 0;
  if (first_) {
    first_ = false;
    tare(in);
  }
  if (in.bed_ok && in.cup_ok && dt > 0) {
    const float a = std::min(dt / 0.25f, 1.0f);
    bed_ += (in.bed_g - bed_) * a;
    cup_ += (in.cup_g - cup_) * a;
    total_ = bed_ + cup_;
    flow_.add(now_, in.bed_g + in.cup_g);
    drip_.add(now_, in.cup_g);
  }

  const bool active = state_ != kIdle && state_ != kDone && state_ != kFault;
  recirculating_ = false;
  if (!active) {
    if (in.cup_ok && in.cup_g < kMinCup) cup_used_ = false;  // lifted off, so it was emptied or swapped
    if (state_ == kFault && in.stop) {
      fault_ = kNone;
      prompt_ = kNoPrompt;
      enter(kIdle);
    } else if (state_ != kFault && in.start) {
      started_ = now_;
      slow_drain_ = finishing_ = flushing_ = heated_ = false;
      prompt_ = kNoPrompt;
      dose_ = 0;
      ready_since_ = now_;
      enter(kCheck);
    }
  } else if (!guard(in)) {
    const bool hot = state_ == kHeat || state_ == kGrind || state_ == kTemper || state_ == kPour || state_ == kWait;
    const bool more = state_ != kPour || stage_ < pulses();
    switch (state_) {
      case kCheck: check(in); break;
      case kHeat: heat(in); break;
      case kGrind: grind(in); break;
      case kTemper: temper(in); break;
      case kPour: pour(dt); break;
      case kWait: wait(); break;
      case kDrain: drain(); break;
      case kAsk: waitForPress(in); break;
      case kIce: ice(in); break;
      case kWhisk: whisk(); break;
      case kMilk: milk(in); break;
      default: break;
    }
    if (hot && more && state_ != kFault) regulate(in, dt);
  }

  was_recirculating_ = recirculating_;

  if (state_ == kFault) {  // one place guarantees a safe output set
    out_.pump = out_.grinder = out_.whisk = 0;
    out_.heat = out_.shutter_open = out_.valve_open = 0;
    heating_ = false;
  }
  // At the start of each pour, stay over the funnel until the flush has stopped.
  const bool over_bed = state_ == kPour && inState() > kDripSeconds;
  moveArm(dt, over_bed ? aim() : kPark);

  out_.state = state_;
  out_.fault = fault_;
  out_.prompt = prompt_;
  out_.waiting = waitingForPerson();
  out_.slow_drain = slow_drain_;
  out_.poured_g = poured();
  out_.dose_g = dose_;
  out_.flow_gps = flow_.gps();
  out_.nozzle_x = nozzle_.x;
  out_.nozzle_y = nozzle_.y;
  return out_;
}

}  // namespace cofbot
