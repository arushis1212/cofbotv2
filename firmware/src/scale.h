// Minimal non-blocking HX711 reader (channel A, gain 128).
#pragma once
#include <Arduino.h>

class Scale {
 public:
  Scale(int dt, int sck) : dt_(dt), sck_(sck) {}

  void begin() {
    pinMode(sck_, OUTPUT);
    digitalWrite(sck_, LOW);
    pinMode(dt_, INPUT_PULLUP);  // an unplugged board reads "not ready", not zero
  }

  void poll() {
    if (digitalRead(dt_) == HIGH) return;
    uint32_t v = 0;
    portDISABLE_INTERRUPTS();  // SCK high for over 60 us would power the chip down
    for (int i = 0; i < 25; ++i) {
      digitalWrite(sck_, HIGH);
      delayMicroseconds(1);
      if (i < 24) v = (v << 1) | digitalRead(dt_);
      digitalWrite(sck_, LOW);
      delayMicroseconds(1);
    }
    portENABLE_INTERRUPTS();
    const bool rail = v == 0x7FFFFF || v == 0x800000 || v == 0xFFFFFF;  // broken bridge wire
    if (rail) return;
    raw_ = static_cast<int32_t>(v << 8) >> 8;
    last_ms_ = millis();
    seen_ = true;
  }

  bool ok() const { return seen_ && millis() - last_ms_ < 500; }
  float grams() const { return (raw_ - offset) / countsPerGram; }
  int32_t raw() const { return raw_; }

  float offset = 0, countsPerGram = 1000;  // loaded from flash

 private:
  int dt_, sck_;
  int32_t raw_ = 0;
  uint32_t last_ms_ = 0;
  bool seen_ = false;
};
