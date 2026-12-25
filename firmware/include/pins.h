// ESP32 DevKit wiring. Strapping pins (0, 2, 5, 12, 15) are left alone.
#pragma once

constexpr int kBedDt = 16, kBedSck = 17;    // HX711 under the dripper
constexpr int kCupDt = 18, kCupSck = 19;    // HX711 under the cup
constexpr int kProbe = 4;                   // DS18B20, 4.7k pull-up to 3V3
constexpr int kServoLeft = 25, kServoRight = 26, kServoShutter = 27;
constexpr int kPump = 32;                   // logic-level MOSFET, 10k pull-down
constexpr int kGrindFwd = 22, kGrindRev = 23;  // BTS7960 RPWM / LPWM, 10k pull-downs
constexpr int kGrindSense = 34;             // BTS7960 R_IS + L_IS
constexpr int kLid = 33;                    // lid microswitch to GND; also breaks BTS7960 enable
constexpr int kButton = 13;                 // to GND
constexpr int kBuzzer = 14;
