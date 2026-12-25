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
const char* const kStates[] = {"idle", "check", "heat", "grind", "temper", "pour", "wait", "drain", "done", "fault"};
const char* const kFaults[] = {"none", "scale", "dripper missing or not emptied", "no cup", "cup or dripper moved", "temperature probe",
                               "plug offline", "kettle switched off", "not heating", "too hot", "grinder jam", "out of beans",
                               "grinder lid open", "no water flow", "overflow", "timeout", "stopped",
                               "cup still full from the last brew"};

portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
cofbot::Outputs latest{};
bool armed = false, startWanted = false, stopWanted = false;
cofbot::Settings wanted{};
uint32_t publishedMs = 0, replyMs = 0;
PlugStatus plug{false, false, 0};
WebServer server(80);

const char kPage[] PROGMEM = R"HTML(<!doctype html><meta name=viewport content="width=device-width"><title>Cofbot</title>
<style>body{font:18px system-ui;max-width:26rem;margin:2rem auto;padding:0 1rem}button{font:inherit;padding:.6rem 1.2rem;margin:.3rem .3rem 0 0}
input{font:inherit;width:5rem}label{display:block;margin:.5rem 0}pre{background:#f3f1ec;padding:1rem;white-space:pre-wrap}</style>
<h1>Cofbot</h1><pre id=s>Connecting...</pre>
<label>Coffee <input id=dose type=number value=20 min=8 max=25 step=.5> g</label>
<label>Water per gram <input id=ratio type=number value=16 min=10 max=20 step=.5></label>
<label>Temperature <input id=temp type=number value=95 min=80 max=96> C</label>
<button onclick="go('start')">Brew</button><button onclick="go('stop')">Stop</button><p id=m></p>
<script>const $=i=>document.getElementById(i);
async function go(a){const q=a=='start'?`?dose=${$('dose').value}&ratio=${$('ratio').value}&temp=${$('temp').value}`:'';
try{const r=await fetch('/'+a+q,{method:'POST',headers:{'X-Cofbot':'1'}});$('m').textContent=await r.text()}catch(e){$('m').textContent='No reply from Cofbot.'}}
setInterval(async()=>{try{const j=await(await fetch('/status')).json();
$('s').textContent=`${j.state}${j.fault!='none'?': '+j.fault:''}\n${j.poured.toFixed(0)} / ${j.target.toFixed(0)} g water, ${j.dose.toFixed(1)} g coffee\n${j.armed?'Armed: ready for a remote start':'Hold the button for 2 s to allow one remote start'}`}
catch(e){$('s').textContent='Offline'}},1000)</script>)HTML";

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

void handleStatus() {
  portENTER_CRITICAL(&mux);
  const cofbot::Outputs o = latest;
  const bool a = armed;
  portEXIT_CRITICAL(&mux);
  char text[320];
  snprintf(text, sizeof text, "{\"state\":\"%s\",\"fault\":\"%s\",\"poured\":%.1f,\"target\":%.1f,\"dose\":%.2f,\"flow\":%.2f,\"slow_drain\":%s,\"armed\":%s}",
           kStates[o.state], kFaults[o.fault], o.poured_g, o.target_g, o.dose_g, o.flow_gps, o.slow_drain ? "true" : "false", a ? "true" : "false");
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
  xTaskCreatePinnedToCore(networkTask, "network", 8192, nullptr, 1, nullptr, 0);
}

void networkPublish(const cofbot::Outputs& out, bool isArmed) {
  portENTER_CRITICAL(&mux);
  latest = out;
  armed = isArmed;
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
