#include "network.h"

#include <Arduino.h>
#include <HTTPClient.h>
#include <WebServer.h>
#include <WiFi.h>
#include <machine.h>
#include <plug.h>

#include "secrets.h"

namespace {

constexpr uint32_t kControlSilenceMs = 1000, kPollMs = 1000, kReplyMaxAgeMs = 5000;
const char* const kStates[] = {"idle", "check", "heat", "grind", "temper", "pour", "wait", "drain", "done", "fault",
                               "ask", "ice", "whisk", "milk"};
const char* const kFaults[] = {"none", "scale", "dripper missing, not emptied, or far too much coffee", "no cup", "cup or dripper moved", "temperature probe",
                               "plug offline", "kettle switched off", "not heating", "too hot", "grinder jam", "out of beans",
                               "grinder lid open", "no water flow", "overflow", "timeout", "stopped",
                               "cup still full from the last brew",
                               "no milk arriving: bottle empty or tube blocked", "milk valve did not close: lift the bottle off",
                               "take the dripper off first"};
const char* const kDrinks[] = {"Coffee", "Iced cereal milk latte", "Iced lavender matcha latte", "Water test"};
const char* const kPrompts[] = {"", "Add ice until the long beep. It carries on by itself",
                                "Put the dripper on with a paper filter, plus 20 g of coffee if you grind by hand. Then press.",
                                "The kettle is too hot for matcha. Pour in a glass of cold water, then press.",
                                "Take the jar and whisk for 20 seconds. Put it back, then press.",
                                "Take the whisk lid off the jar. Put the jar back, then press.", "Pour milk until the long beep. It carries on by itself",
                                "Ready! Put the milk away and wash the bottle and tube now."};

portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
cofbot::Outputs latest{};
bool armed = false, startWanted = false, stopWanted = false, nextWanted = false, kitChanged = false;
int chosenNow = 0, choiceWanted = -1;
Kit kitNow{};
cofbot::Settings wanted{};
uint32_t publishedMs = 0, replyMs = 0;
PlugStatus plug{false, false, 0};
WebServer server(80);

const char kPage[] PROGMEM = R"HTML(<!doctype html><meta name=viewport content="width=device-width"><title>Cofbot</title>
<style>body{font:18px system-ui;max-width:27rem;margin:1.5rem auto;padding:0 1rem;color:#222}button{font:inherit;padding:.8rem 1rem;margin:.3rem 0;width:100%;border:1px solid #999;border-radius:.6rem;background:#fff}
button.on{background:#dcebd2;border-color:#5b8a3c}#stop{background:#b3261e;color:#fff;border:0}#next{background:#2b6cb0;color:#fff;border:0}
input[type=number]{font:inherit;width:5rem}label{display:block;margin:.5rem 0}#big{font-size:1.5rem;min-height:4.5rem;margin:1rem 0}details{margin:1rem 0}</style>
<h1>Cofbot</h1><div id=big role=status>Connecting...</div>
<button id=next hidden onclick="go('next')">Done, carry on</button>
<div id=pick><button onclick="go('choose?drink=0')">Coffee</button><button onclick="go('choose?drink=1')">Iced cereal milk latte</button>
<button onclick="go('choose?drink=2')">Iced lavender matcha latte</button></div>
<button id=stop onclick="go('stop')">Stop</button><p id=m role=status></p>
<details><summary>Test run with plain water</summary><p>Runs everything except coffee. Empty dripper with a paper filter, empty cup.</p>
<button onclick="go('choose?drink=3')">Choose the water test</button></details>
<details><summary>Start plain coffee from here</summary><p>First hold the button on the machine for 2 seconds.</p>
<label>Coffee <input id=dose type=number value=20 min=8 max=25 step=.5> g</label>
<label>Water per gram <input id=ratio type=number value=16 min=10 max=20 step=.5></label>
<label>Temperature <input id=temp type=number value=95 min=80 max=96> C</label>
<button onclick="go('start?dose='+$('dose').value+'&ratio='+$('ratio').value+'&temp='+$('temp').value)">Brew now</button></details>
<details><summary>What is fitted to this robot</summary><label><input id=g type=checkbox> Grinder</label><label><input id=k type=checkbox> Milk bracket</label>
<label><input id=w type=checkbox> Whisk lid</label><button onclick="go('kit?g='+ +$('g').checked+'&m='+ +$('k').checked+'&w='+ +$('w').checked)">Save</button></details>
<script>const $=i=>document.getElementById(i);let kit=0;
async function go(a){try{const r=await fetch('/'+a,{method:'POST',headers:{'X-Cofbot':'1'}});$('m').textContent=await r.text()}catch(e){$('m').textContent='No reply from Cofbot.'}}
const words={idle:'Ready',check:'Checking the cup',heat:'Heating water',grind:'Grinding',temper:'Getting ready to pour',pour:'Pouring',wait:'Letting it soak',drain:'Draining',done:'Done',fault:'Stopped',ice:'',whisk:'Whisking',milk:'Adding milk',ask:''};
setInterval(async()=>{try{const j=await(await fetch('/status')).json();let t=words[j.state];
if(j.state=='fault')t='Stopped: '+j.fault+'. Fix it, then press the button on the machine.';else if(j.prompt)t=j.prompt;else if(j.state=='idle')t='Ready for: '+j.drink+'. Press the button on the machine.';
else if(j.state=='pour')t+=` ${j.poured.toFixed(0)} of ${j.target.toFixed(0)} g`;if(j.left>0)t+=` (${j.left.toFixed(0)} g to go)`;if(j.slow_drain&&j.state=='done')t+=' It drained slowly: grind coarser next time.';
$('big').textContent=t;$('next').hidden=!j.waiting;$('pick').hidden=!(j.state=='idle'||j.state=='done');
document.querySelectorAll('#pick button').forEach((b,i)=>b.className=i==j.choice?'on':'');if(!kit){kit=1;$('g').checked=j.kit&1;$('k').checked=j.kit&2;$('w').checked=j.kit&4}}
catch(e){$('big').textContent='Offline'}},700)</script>)HTML";

String plugUrl(const char* call) { return String("http://") + PLUG_HOST + "/rpc/" + call; }

bool get(const String& url, String* body) {
  HTTPClient http;
  http.setConnectTimeout(800);
  http.setTimeout(800);
  if (!http.begin(url)) return false;
  const bool good = http.GET() == 200;
  if (good && body) *body = http.getString();
  http.end();
  return good;
}

void pollPlug() {
  String body;
  if (!get(plugUrl("Switch.GetStatus?id=0"), &body)) return;
  const int at = body.indexOf("\"apower\":");
  const bool on = body.indexOf("\"output\":true") >= 0;
  portENTER_CRITICAL(&mux);
  plug.on = on;
  plug.watts = at >= 0 ? body.substring(at + 9).toFloat() : 0;
  replyMs = millis();
  portEXIT_CRITICAL(&mux);
}

bool heatWanted() {
  portENTER_CRITICAL(&mux);
  // If the control loop has gone quiet, stop renewing: the plug then times out.
  const bool want = latest.heat && millis() - publishedMs < kControlSilenceMs;
  portEXIT_CRITICAL(&mux);
  return want;
}

// A custom header forces a CORS preflight, so other web pages cannot post here.
bool fromOurPage() {
  if (server.header("X-Cofbot") == "1") return true;
  server.send(403, "text/plain", "Forbidden");
  return false;
}

void handleStart() {
  if (!fromOurPage()) return;
  cofbot::Settings s = cofbot::defaultSettings();
  if (server.hasArg("dose")) s.dose_g = server.arg("dose").toFloat();
  if (server.hasArg("ratio")) s.ratio = server.arg("ratio").toFloat();
  if (server.hasArg("temp")) s.temp_c = server.arg("temp").toFloat();
  if (!cofbot::validSettings(s)) return server.send(400, "text/plain", "Those settings are outside the safe range.");
  bool accepted = false;
  portENTER_CRITICAL(&mux);
  if (armed) {
    wanted = s;
    startWanted = accepted = true;
  }
  portEXIT_CRITICAL(&mux);
  if (accepted) return server.send(200, "text/plain", "Starting.");
  server.send(409, "text/plain", "Load water, coffee and a cup, then hold the button on the machine for 2 seconds.");
}

void handleStop() {
  if (!fromOurPage()) return;
  portENTER_CRITICAL(&mux);
  stopWanted = true;
  startWanted = false;
  portEXIT_CRITICAL(&mux);
  server.send(200, "text/plain", "Stopping.");
}

void handleNext() {
  if (!fromOurPage()) return;
  portENTER_CRITICAL(&mux);
  nextWanted = latest.waiting;
  portEXIT_CRITICAL(&mux);
  server.send(200, "text/plain", "");
}

bool settled(int32_t state) { return state == cofbot::kIdle || state == cofbot::kDone; }

void handleChoose() {
  if (!fromOurPage()) return;
  const long drink = server.hasArg("drink") ? server.arg("drink").toInt() : -1;
  if (drink < cofbot::kPourOver || drink > cofbot::kWaterTest) return server.send(400, "text/plain", "Unknown drink.");
  portENTER_CRITICAL(&mux);
  const bool ok = settled(latest.state);
  if (ok) choiceWanted = drink;
  portEXIT_CRITICAL(&mux);
  server.send(ok ? 200 : 409, "text/plain", ok ? "Now press the button on the machine." : "Wait until this drink is finished.");
}

void handleKit() {
  if (!fromOurPage()) return;
  const Kit asked = {server.arg("g") == "1", server.arg("m") == "1", server.arg("w") == "1"};  // before the lock: this allocates
  portENTER_CRITICAL(&mux);
  const bool ok = settled(latest.state);
  if (ok) {
    kitNow = asked;
    kitChanged = true;
  }
  portEXIT_CRITICAL(&mux);
  server.send(ok ? 200 : 409, "text/plain", ok ? "Saved." : "Wait until this drink is finished.");
}

void handleStatus() {
  portENTER_CRITICAL(&mux);
  const cofbot::Outputs o = latest;
  const bool a = armed;
  const Kit k = kitNow;
  const int choice = chosenNow;
  portEXIT_CRITICAL(&mux);
  char text[640];
  snprintf(text, sizeof text,
           "{\"state\":\"%s\",\"fault\":\"%s\",\"prompt\":\"%s\",\"drink\":\"%s\",\"choice\":%d,\"poured\":%.1f,\"target\":%.1f,\"left\":%.0f,"
           "\"dose\":%.2f,\"flow\":%.2f,\"slow_drain\":%s,\"armed\":%s,\"waiting\":%s,\"kit\":%d}",
           kStates[o.state], kFaults[o.fault], kPrompts[o.prompt], kDrinks[choice], choice, o.poured_g, o.target_g, o.remaining_g, o.dose_g,
           o.flow_gps, o.slow_drain ? "true" : "false", a ? "true" : "false", o.waiting ? "true" : "false", k.grinder + 2 * k.milk + 4 * k.whisk);
  server.send(200, "application/json", text);
}

void networkTask(void*) {
  cofbot::PlugLease lease;
  uint32_t polled = 0;
  bool serving = false;
  for (;;) {
    if (WiFi.status() == WL_CONNECTED) {
      if (!serving) {
        server.begin();
        serving = true;
      }
      const auto action = lease.update(millis(), heatWanted(), networkPlug().ok && networkPlug().on);
      if (action == cofbot::PlugLease::kSendOn) {
        char call[64];
        snprintf(call, sizeof call, "Switch.Set?id=0&on=true&toggle_after=%u", static_cast<unsigned>(cofbot::PlugLease::kLeaseSeconds));
        get(plugUrl(call), nullptr);
      } else if (action == cofbot::PlugLease::kSendOff) {
        get(plugUrl("Switch.Set?id=0&on=false"), nullptr);
      }
      if (millis() - polled > kPollMs) {
        polled = millis();
        pollPlug();
      }
      server.handleClient();
    }
    vTaskDelay(pdMS_TO_TICKS(20));
  }
}

}  // namespace

void networkBegin() {
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  static const char* headers[] = {"X-Cofbot"};
  server.collectHeaders(headers, 1);
  server.on("/", HTTP_GET, [] { server.send_P(200, "text/html", kPage); });
  server.on("/status", HTTP_GET, handleStatus);
  server.on("/start", HTTP_POST, handleStart);
  server.on("/stop", HTTP_POST, handleStop);
  server.on("/next", HTTP_POST, handleNext);
  server.on("/choose", HTTP_POST, handleChoose);
  server.on("/kit", HTTP_POST, handleKit);
  xTaskCreatePinnedToCore(networkTask, "network", 8192, nullptr, 1, nullptr, 0);
}

void networkPublish(const cofbot::Outputs& out, bool isArmed, int chosen) {
  portENTER_CRITICAL(&mux);
  latest = out;
  armed = isArmed;
  chosenNow = chosen;
  publishedMs = millis();
  portEXIT_CRITICAL(&mux);
}

PlugStatus networkPlug() {
  portENTER_CRITICAL(&mux);
  PlugStatus s = plug;
  s.ok = replyMs != 0 && millis() - replyMs < kReplyMaxAgeMs;
  portEXIT_CRITICAL(&mux);
  return s;
}

bool networkTakeStart(cofbot::Settings& s) {
  portENTER_CRITICAL(&mux);
  const bool take = startWanted;
  if (take) s = wanted;
  startWanted = false;
  portEXIT_CRITICAL(&mux);
  return take;
}

bool networkTakeStop() {
  portENTER_CRITICAL(&mux);
  const bool take = stopWanted;
  stopWanted = false;
  portEXIT_CRITICAL(&mux);
  return take;
}

bool networkTakeNext() {
  portENTER_CRITICAL(&mux);
  const bool take = nextWanted;
  nextWanted = false;
  portEXIT_CRITICAL(&mux);
  return take;
}

bool networkTakeChoice(int& drink) {
  portENTER_CRITICAL(&mux);
  const bool take = choiceWanted >= 0;
  if (take) drink = choiceWanted;
  choiceWanted = -1;
  portEXIT_CRITICAL(&mux);
  return take;
}

void networkSetKit(const Kit& k) {
  portENTER_CRITICAL(&mux);
  kitNow = k;
  portEXIT_CRITICAL(&mux);
}

bool networkTakeKit(Kit& k) {
  portENTER_CRITICAL(&mux);
  const bool take = kitChanged;
  if (take) k = kitNow;
  kitChanged = false;
  portEXIT_CRITICAL(&mux);
  return take;
}
