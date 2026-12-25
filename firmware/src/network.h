// Smart plug and web page. Runs on core 0 so slow Wi-Fi never delays control.
#pragma once
#include <types.h>

struct PlugStatus {
  bool ok, on;
  float watts;
};

void networkBegin();
struct Kit {
  bool grinder, milk, whisk;
};
void networkPublish(const cofbot::Outputs& out, bool armed, int chosen);  // called every control tick
PlugStatus networkPlug();
bool networkTakeStart(cofbot::Settings& s);  // one validated remote start request
bool networkTakeStop();
bool networkTakeNext();
bool networkTakeChoice(int& drink);  // selects what the machine's own button will make
void networkSetKit(const Kit& k);
bool networkTakeKit(Kit& k);
