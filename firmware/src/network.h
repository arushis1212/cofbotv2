// Smart plug and web page. Runs on core 0 so slow Wi-Fi never delays control.
#pragma once
#include <types.h>

struct PlugStatus {
  bool ok, on;
  float watts;
};

void networkBegin();
void networkPublish(const cofbot::Outputs& out, bool armed);  // called every control tick
PlugStatus networkPlug();
bool networkTakeStart(cofbot::Settings& s);  // one validated remote start request
bool networkTakeStop();
